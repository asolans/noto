import unittest

from noto.nucli import dades_projecte as dp
from noto.nucli import versions
from noto.nucli.gestio import CalDesar
from noto.nucli.metadades import ValorNoValid
from noto.nucli.projecte import CapitolTancat, Projecte

from .base import AmbCopia


def capitol(p, nom):
    return next(c for c in p.capitols if c.cami.name == nom)


class Camps(unittest.TestCase):
    def test_normalitza(self):
        self.assertEqual(dp.normalitza("sinopsi", " Una\nhistòria  de pous. "), "Una ¶ història de pous.")
        self.assertEqual(dp.normalitza("objectiu", "080000"), "80000")
        self.assertEqual(dp.normalitza("idioma", "en-GB"), "en-GB")
        self.assertEqual(dp.normalitza("autor", "  "), "")
        self.assertEqual(dp.normalitza("data-limit", "30/06/2027"), "2027-06-30")
        for camp, valor in (("titol", " "), ("objectiu", "molt"), ("objectiu", "0"), ("idioma", "català"),
                            ("data-limit", "30/06/27"), ("estats", "x"), ("id", "x")):
            with self.subTest(camp=camp, valor=valor), self.assertRaises(ValorNoValid):
                dp.normalitza(camp, valor)

    def test_estats(self):
        self.assertEqual(dp.normalitza_estats([" a  b ", "", "c"]), ["a b", "c"])
        for dolents in (["a", "a"], ["a, b"], ["a;b"], ["a-->"], ["[a]"], [], [" "]):
            with self.subTest(dolents=dolents), self.assertRaises(ValorNoValid):
                dp.normalitza_estats(dolents)


class Desa(AmbCopia):
    def test_canvia_nomes_les_linies_dels_camps(self):
        p = Projecte.obre(self.projecte)
        abans = (self.projecte / "projecte.md").read_text(encoding="utf-8")
        self.assertEqual(dp.aplica(p, {"titol": "La casa del pou", "autor": "", "subtitol": "Novel·la: primera part",
                                       "idioma": "ca"}), [])
        ara = (self.projecte / "projecte.md").read_text(encoding="utf-8")
        self.assertEqual(
            ara,
            abans.replace("titol: Lorem ipsum\n", "titol: La casa del pou\n")
            .replace("autor: Autoria de prova\n", "")
            .replace("clau-desconeguda: es conserva tal com és\n",
                     'clau-desconeguda: es conserva tal com és\nsubtitol: "Novel·la: primera part"\n'),
        )
        p = Projecte.obre(self.projecte)
        self.assertEqual((p.titol, p.autor, p.subtitol), ("La casa del pou", None, "Novel·la: primera part"))
        self.assertEqual(len(versions.llista(self.projecte, "projecte.md")), 1)  # P4

    def test_sense_canvis_no_s_escriu_res(self):
        p = Projecte.obre(self.projecte)
        dades = (self.projecte / "projecte.md").read_bytes()
        dp.aplica(p, dp.valors(p), p.estats)
        self.assertEqual((self.projecte / "projecte.md").read_bytes(), dades)
        self.assertEqual(versions.llista(self.projecte, "projecte.md"), [])

    def test_un_valor_no_valid_no_escriu_res(self):
        p = Projecte.obre(self.projecte)
        dades = (self.projecte / "projecte.md").read_bytes()
        with self.assertRaises(ValorNoValid):
            dp.aplica(p, {"titol": "Nou", "objectiu": "molt"})
        self.assertEqual((self.projecte / "projecte.md").read_bytes(), dades)


class Estats(AmbCopia):
    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def test_pla(self):
        pla = dp.planifica(self.p, ["primer", "corregit", "final"], {"esborrany": "primer", "revisat": "corregit"})
        self.assertEqual(pla.noms, {"esborrany": "primer", "revisat": "corregit"})
        self.assertEqual([c.cami.name for c in pla.fitxers], ["10-lorem-ipsum.md", "20-dolor-sit.md"])
        self.assertEqual([c.cami.name for c in pla.tancats], ["20-dolor-sit.md"])
        self.assertEqual(pla.trets, {})
        pla = dp.planifica(self.p, ["esborrany", "revisat"])
        self.assertEqual({e: [(u.element.cami.name, u.escena) for u in us] for e, us in pla.trets.items()},
                         {"final": [("5-proleg.md", None), ("20-dolor-sit.md", None)]})
        self.assertEqual(pla.fitxers, [])
        with self.assertRaises(ValorNoValid):
            dp.planifica(self.p, ["a"], {"no-hi-és": "a"})
        with self.assertRaises(ValorNoValid):
            dp.planifica(self.p, ["a"], {"revisat": "b"})

    def test_canvi_de_nom_es_propaga(self):
        cami = self.projecte / "manuscrit" / "10-lorem-ipsum.md"
        abans = cami.read_text(encoding="utf-8")
        instantanies = len(versions.llista(self.projecte, "manuscrit/10-lorem-ipsum.md"))
        canviats = dp.aplica(self.p, estats=["esborrany", "corregit", "final"], noms={"revisat": "corregit"},
                             permet_tancat=True)
        self.assertEqual([c.cami.name for c in canviats], ["10-lorem-ipsum.md", "20-dolor-sit.md"])
        self.assertEqual(cami.read_text(encoding="utf-8"), abans.replace("estat: revisat\n", "estat: corregit\n"))
        dolor = (self.projecte / "manuscrit" / "20-dolor-sit.md").read_bytes()
        self.assertIn(b"<!-- estat: corregit -->\r\n", dolor)
        self.assertIn(b"estat: final\r\n", dolor)
        p = Projecte.obre(self.projecte)
        self.assertEqual(p.estats, ["esborrany", "corregit", "final"])
        self.assertEqual(len(versions.llista(self.projecte, "manuscrit/10-lorem-ipsum.md")), instantanies + 1)

    def test_intercanvi(self):
        cami = self.projecte / "manuscrit" / "10-lorem-ipsum.md"
        abans = cami.read_text(encoding="utf-8")
        dp.aplica(self.p, estats=["revisat", "esborrany", "final"],
                  noms={"revisat": "esborrany", "esborrany": "revisat"}, permet_tancat=True)
        self.assertEqual(
            cami.read_text(encoding="utf-8"),
            abans.replace("estat: revisat\n", "estat: esborrany\n").replace("estat: esborrany -->", "estat: revisat -->"),
        )

    def test_capitol_tancat_sense_permis(self):
        dades = {c.cami.name: c.cami.read_bytes() for c in self.p.capitols}
        projecte = (self.projecte / "projecte.md").read_bytes()
        with self.assertRaises(CapitolTancat):
            dp.aplica(self.p, {"titol": "Nou"}, ["esborrany", "corregit", "final"], {"revisat": "corregit"})
        self.assertEqual({c.cami.name: c.cami.read_bytes() for c in self.p.capitols}, dades)
        self.assertEqual((self.projecte / "projecte.md").read_bytes(), projecte)

    def test_capitol_amb_canvis_sense_desar(self):
        c = capitol(self.p, "10-lorem-ipsum.md")
        c.document.cos += "més\n"
        with self.assertRaises(CalDesar):
            dp.aplica(self.p, estats=["esborrany", "corregit", "final"], noms={"revisat": "corregit"},
                      permet_tancat=True)

    def test_treure_un_estat_no_toca_els_capitols(self):
        dades = {c.cami.name: c.cami.read_bytes() for c in self.p.capitols}
        self.assertEqual(dp.aplica(self.p, estats=["esborrany", "revisat"]), [])
        self.assertEqual({c.cami.name: c.cami.read_bytes() for c in self.p.capitols}, dades)
        self.assertEqual(Projecte.obre(self.projecte).estats, ["esborrany", "revisat"])

    def test_la_llista_no_pot_quedar_buida(self):
        # Sense `estats:`, Fàbula faria servir els de fàbrica.
        dades = (self.projecte / "projecte.md").read_bytes()
        with self.assertRaises(ValorNoValid):
            dp.aplica(self.p, estats=[])
        self.assertEqual((self.projecte / "projecte.md").read_bytes(), dades)

    def test_tambe_a_les_fitxes(self):
        cami = self.projecte / "personatges" / "anna-puig.md"
        cami.write_bytes(cami.read_bytes().replace(b"tipus: personatge\n", b"tipus: personatge\nestat: revisat\n", 1))
        p = Projecte.obre(self.projecte)
        pla = dp.planifica(p, ["esborrany", "corregit", "final"], {"revisat": "corregit"})
        self.assertIn("personatges/anna-puig.md", [e.relatiu for e in pla.fitxers])
        dp.aplica(p, estats=pla.estats, noms=pla.noms, permet_tancat=True)
        self.assertIn(b"tipus: personatge\nestat: corregit\n", cami.read_bytes())


if __name__ == "__main__":
    unittest.main()
