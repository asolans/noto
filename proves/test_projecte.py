import io
import os
import shutil
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from noto import cli
from noto.nucli import fitxer
from noto.nucli.projecte import CapitolTancat, NoEsProjecte, Projecte

from .base import FABULA_LOREM, AmbCopia
from .eines import genera_llibre_gran


class Lectura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Projecte.obre(FABULA_LOREM)

    def capitol(self, nom):
        return next(c for c in self.p.capitols if c.cami.name == nom)

    def test_dades_del_projecte(self):
        self.assertEqual(self.p.titol, "Lorem ipsum")
        self.assertEqual(self.p.objectiu, 80000)
        self.assertEqual(self.p.estats, ["esborrany", "revisat", "final"])
        self.assertEqual(self.p.errors, [])

    def test_ordre_natural_i_fitxers_ignorats(self):
        self.assertEqual(
            [c.cami.name for c in self.p.capitols],
            ["5-proleg.md", "10-lorem-ipsum.md", "20-dolor-sit.md", "30-consectetur.md", "40-sense-capcalera.md"],
        )
        self.assertEqual(list(self.p.grups), ["personatges", "llocs", "notes", "recerca"])
        self.assertEqual([f.cami.name for f in self.p.grups["personatges"]], ["anna-puig.md", "neus-roig.md"])

    def test_titols(self):
        self.assertEqual(self.capitol("20-dolor-sit.md").titol, "Dolor: sit amet")
        # Verificat amb Fàbula: el `#` del cos fa de títol, el `##` no.
        self.assertEqual(self.capitol("30-consectetur.md").titol, "consectetur")
        self.assertEqual(self.capitol("40-sense-capcalera.md").titol, "sense capcalera")
        self.assertEqual(self.p.grups["personatges"][0].titol, "Anna Puig")
        self.assertEqual(self.p.grups["notes"][0].titol, "Idees")
        self.assertEqual(self.p.grups["personatges"][1].titol, "Neus Roig")

    def test_estats_i_tancat(self):
        self.assertTrue(self.capitol("20-dolor-sit.md").tancat)
        self.assertFalse(self.capitol("10-lorem-ipsum.md").tancat)
        self.assertFalse(self.p.estat_conegut(self.capitol("30-consectetur.md").estat))
        self.assertIsNone(self.capitol("40-sense-capcalera.md").id)

    def test_escenes_i_herencia(self):
        c = self.capitol("10-lorem-ipsum.md")
        una, dues = c.escenes
        self.assertEqual(c.valor_escena(una, "pov"), "Neus")
        self.assertEqual(c.valor_escena(dues, "pov"), "Anna")  # del capítol
        self.assertEqual(c.valor_escena(dues, "personatges"), ["Anna", "Neus"])
        self.assertEqual(c.valor_escena(una, "lloc"), "El pou")
        self.assertEqual(c.valor_escena(dues, "lloc"), "Mas Roig")

    def test_recompte(self):
        self.assertEqual([c.paraules for c in self.p.capitols], [21, 68, 31, 42, 12])
        c = self.capitol("30-consectetur.md")
        self.assertEqual(c.paraules, 9 + sum(c.paraules_escena(e) for e in c.escenes))
        self.assertEqual(self.p.paraules, 174)

    def test_resolucio_d_enllacos(self):
        def r(desti):
            e = self.p.resol(desti)
            return e and e.relatiu

        self.assertEqual(r("Anna Puig"), "personatges/anna-puig.md")  # títol del nom
        self.assertEqual(r("La Puig"), "personatges/anna-puig.md")  # àlies
        self.assertEqual(r("aigua subterrania"), "recerca/aigua-subterrania.md")  # accents
        self.assertEqual(r("Pou vell"), "llocs/el-pou.md")  # aliases d'Obsidian
        self.assertEqual(r("mas-roig"), "llocs/mas-roig.md")  # nom de fitxer
        self.assertEqual(r("llocs/mas-roig.md"), "llocs/mas-roig.md")
        self.assertIsNone(r("Inexistent"))

    def test_enllacos_trencats(self):
        self.assertEqual(
            [(e.relatiu, l.desti) for e, l in self.p.enllacos_trencats()],
            [("manuscrit/30-consectetur.md", "Inexistent")],
        )

    def test_diari(self):
        self.assertEqual([d.paraules for d in self.p.diari], [120, 54])
        self.assertEqual(self.p.diari[-1].final, self.p.paraules)

    def test_no_es_projecte(self):
        with self.assertRaises(NoEsProjecte):
            Projecte.obre(FABULA_LOREM / "manuscrit")


class Escriptura(AmbCopia):
    def test_obrir_i_desar_no_canvia_res(self):
        abans = {p: p.read_bytes() for p in self.projecte.rglob("*") if p.is_file()}
        p = Projecte.obre(self.projecte)
        for e in p.elements():
            e.desa()
        despres = {p: p.read_bytes() for p in self.projecte.rglob("*") if p.is_file()}
        self.assertEqual(abans, despres)

    def test_canviar_estat_toca_una_linia(self):
        p = Projecte.obre(self.projecte)
        c = p.capitols[1]
        original = c.cami.read_bytes()
        c.capcalera.posa("estat", "final")
        c.desa()
        self.assertEqual(c.cami.read_bytes(), original.replace(b"estat: revisat", b"estat: final"))
        self.assertEqual(Projecte.obre(self.projecte).capitols[1].id, "c3f09a1e")

    def test_crlf_i_tancat(self):
        p = Projecte.obre(self.projecte)
        c = p.capitols[2]
        c.capcalera.posa("estat", "revisat")
        with self.assertRaises(CapitolTancat):
            c.desa()
        c.desa(permet_tancat=True)
        dades = c.cami.read_bytes()
        self.assertIn(b"estat: revisat\r\n", dades)
        self.assertNotIn(b"\n", dades.replace(b"\r\n", b""))

    def test_tancat_nomes_amb_si(self):
        from noto.nucli.document import Document
        from noto.nucli.projecte import Capitol

        c = Projecte.obre(self.projecte).capitols[0]
        for valor, tancat in [("si", True), ("sí", False), ("Si", False), ("true", False), ("no", False)]:
            c.document = Document.de_text(f"---\ntancat: {valor}\n---\n")
            self.assertEqual(c.tancat, tancat, valor)

    def test_conflicte_extern(self):
        p = Projecte.obre(self.projecte)
        c = p.capitols[0]
        c.cami.write_text("Un altre programa hi ha escrit.\n", encoding="utf-8", newline="\n")
        c.capcalera.posa("estat", "revisat")
        with self.assertRaises(fitxer.ConflicteExtern):
            c.desa()

    def test_fabula_no_es_toca(self):
        fabula = self.projecte / ".fabula"
        abans = {p.name: p.read_bytes() for p in fabula.iterdir()}
        p = Projecte.obre(self.projecte)
        for e in p.elements():
            e.capcalera.posa("revisio", "1")
            e.desa(**({"permet_tancat": True} if hasattr(e, "tancat") else {}))
        self.assertEqual({p.name: p.read_bytes() for p in fabula.iterdir()}, abans)

    @unittest.skipUnless(hasattr(os, "symlink"), "sense enllaços simbòlics")
    def test_enllac_simbolic_s_ignora(self):
        desti = self.projecte / "manuscrit" / "99-enllac.md"
        try:
            desti.symlink_to(self.projecte / "manuscrit" / "5-proleg.md")
        except OSError:
            self.skipTest("no es poden crear enllaços simbòlics")
        p = Projecte.obre(self.projecte)
        self.assertNotIn("99-enllac.md", [c.cami.name for c in p.capitols])

    def test_fitxer_que_no_es_utf8(self):
        (self.projecte / "notes" / "latin1.md").write_bytes("caf\xe9\n".encode("latin-1"))
        p = Projecte.obre(self.projecte)
        self.assertEqual([e.relatiu for e in p.errors], ["notes/latin1.md"])


class LiniaDOrdres(unittest.TestCase):
    def executa(self, *args):
        sortida = io.StringIO()
        with redirect_stdout(sortida):
            codi = cli.main(list(args))
        return codi, sortida.getvalue()

    def test_resum(self):
        codi, text = self.executa("resum", "-e", str(FABULA_LOREM))
        self.assertEqual(codi, 0)
        self.assertIn("Lorem ipsum — Autoria de prova", text)
        self.assertIn("174 paraules", text)
        self.assertIn("[[Inexistent]]", text)
        self.assertIn("Anna Puig  4 escenes · POV a 2 (48 paraules)", text)
        self.assertIn("Temps: de 1936-07-18 a 1936-08 (45 dies)", text)

    def test_resum_avisa_de_les_incoherencies(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        copia = Path(tmp.name) / "p"
        shutil.copytree(FABULA_LOREM, copia)
        cami = copia / "personatges" / "anna-puig.md"
        cami.write_text(cami.read_text(encoding="utf-8").replace("---\n", "---\nmort: 1936-07-01\n", 1),
                        encoding="utf-8", newline="")
        _codi, text = self.executa("resum", str(copia))
        self.assertIn("Anna Puig surt després de morir (1936-07-01): Lorem ipsum › Dolor sit amet", text)

    def test_comprova(self):
        codi, text = self.executa("comprova", str(FABULA_LOREM))
        self.assertEqual(codi, 0)
        self.assertIn("0 amb diferències", text)


class LlibreGran(AmbCopia):
    """P13: el nucli ha de ser àgil amb un llibre de més de 150.000 paraules."""

    def test_rendiment(self):
        arrel = self.tmp / "gran"
        generades = genera_llibre_gran.genera(arrel, 160_000)
        inici = time.perf_counter()
        p = Projecte.obre(arrel)
        total = p.paraules
        temps = time.perf_counter() - inici
        self.assertEqual(total, generades)
        self.assertLess(temps, 5.0, f"{temps:.2f} s")


if __name__ == "__main__":
    unittest.main()


class Diari(AmbCopia):
    def setUp(self):
        super().setUp()
        self.cami = self.projecte / ".fabula" / "diari.csv"
        self.p = Projecte.obre(self.projecte)

    def escriu(self, paraules):
        c = self.p.capitols[0]
        c.document = c.document.__class__.de_text(c.document.text() + " ".join(["mot"] * paraules) + "\n")

    def test_dia_nou(self):
        self.escriu(6)
        self.assertTrue(self.p.apunta_diari("2026-11-20", 0))
        self.assertEqual(self.cami.read_bytes(), b"2026-11-18,0,120\n2026-11-19,120,174\n2026-11-20,174,180\n")
        self.assertEqual(self.p.diari[-1].paraules, 6)

    def test_el_mateix_dia_nomes_canvia_el_final(self):
        self.escriu(6)
        self.p.apunta_diari("2026-11-20", 0)
        self.escriu(4)
        self.assertTrue(self.p.apunta_diari("2026-11-20", 0))
        self.assertEqual(self.cami.read_bytes().splitlines()[-1], b"2026-11-20,174,184")
        self.assertEqual(len(self.p.diari), 3)
        self.assertFalse(self.p.apunta_diari("2026-11-20", 0))  # sense canvis, no s'hi escriu

    def test_dia_sense_feina_no_s_apunta(self):
        abans = self.cami.read_bytes()
        self.assertFalse(self.p.apunta_diari("2026-11-20", 0))
        self.assertEqual(self.cami.read_bytes(), abans)

    def test_crlf_i_sense_salt_final(self):
        self.cami.write_bytes(b"2026-11-19,120,174\r\n2026-11-19x\r\n2026-11-19,120,170")
        self.escriu(1)
        self.p.apunta_diari("2026-11-19", 0)
        self.assertEqual(self.cami.read_bytes(), b"2026-11-19,120,174\r\n2026-11-19x\r\n2026-11-19,120,175")
        self.escriu(1)
        self.p.apunta_diari("2026-11-20", 0)
        self.assertEqual(
            self.cami.read_bytes(), b"2026-11-19,120,174\r\n2026-11-19x\r\n2026-11-19,120,175\r\n2026-11-20,175,176\r\n"
        )

    def test_un_dia_posterior_no_es_toca(self):
        self.cami.write_bytes(b"2026-11-25,0,10\n")
        self.escriu(3)
        self.assertFalse(self.p.apunta_diari("2026-11-20", 0))
        self.assertEqual(self.cami.read_bytes(), b"2026-11-25,0,10\n")

    def test_diari_nou(self):
        import shutil

        shutil.rmtree(self.cami.parent)
        self.escriu(2)
        self.assertTrue(self.p.apunta_diari("2026-11-20", 174))
        self.assertEqual(self.cami.read_bytes(), b"2026-11-20,174,176\n")

    def test_inici_del_dia(self):
        self.assertEqual(self.p.inici_del_dia("2026-11-19", 0), 120)
        self.assertEqual(self.p.inici_del_dia("2026-11-20", 0), 174)
        self.assertEqual(self.p.inici_del_dia("2026-11-01", 50), 50)
