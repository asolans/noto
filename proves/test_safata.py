"""La safata i els moviments del Pla (`01 - Format.md`, §37)."""

import tempfile
import unittest
from pathlib import Path

from noto.nucli import cessio, gestio, safata as sf, versions
from noto.nucli import escenes_ops as eo
from noto.nucli.projecte import Capitol, Projecte

A = "---\nid: aaaaaaaa\ntitol: U\npov: Anna\n---\n\n### Una\n\nText u.\n\n### Dues\n\nText dos.\n\n### Tres\n\nText tres.\n"
B = "---\nid: bbbbbbbb\ntitol: Dos\n---\n\n### Quatre\n\nText quatre. [[U#Una]]\n"
C = "---\nid: cccccccc\ntitol: Tres\n---\n\nSense escenes.\n"


class Base(unittest.TestCase):
    def setUp(self):
        dir_ = tempfile.TemporaryDirectory()
        self.addCleanup(dir_.cleanup)
        self.arrel = Path(dir_.name) / "llibre"
        (self.arrel / "manuscrit").mkdir(parents=True)
        self.escriu("projecte.md", "---\ntitol: Prova\nidioma: es\n---\n")
        for nom, text in (("10-u.md", A), ("20-dos.md", B), ("30-tres.md", C)):
            self.escriu("manuscrit/" + nom, text)
        self.p = Projecte.obre(self.arrel)

    def escriu(self, relatiu, text):
        (self.arrel / relatiu).write_text(text, encoding="utf-8", newline="")

    def disc(self):
        return {f.relative_to(self.arrel).as_posix(): f.read_bytes() for f in self.arrel.rglob("*.md")
                if not f.relative_to(self.arrel).parts[0].startswith(".")}

    def fes(self, accio):
        abans = sf.estat(self.p)
        accio()
        return sf.moviment(self.p, "prova", abans)

    def escriu_textos(self, textos):
        for e, t in textos.items():
            e.document = sf.Document.de_text(t)
            e.desa()


class Safata(Base):
    def test_aparta_i_torna_amb_el_mateix_text_i_les_instantanies(self):
        u = self.p.capitols[0]
        versions.desa(self.arrel, u.relatiu, b"---\nid: aaaaaaaa\n---\nvell\n")
        f = sf.aparta(self.p, u)
        self.assertEqual(f.relatiu, "safata/u.md")
        self.assertEqual(self.disc()["safata/u.md"].decode(), A)
        self.assertEqual([c.titol for c in self.p.capitols], ["Dos", "Tres"])
        self.assertEqual(sf.capitols(self.p), [f])
        self.assertEqual(len(versions.llista(self.arrel, f.relatiu)), 1)
        rellegit = Projecte.obre(self.arrel)
        self.assertEqual([x.titol for x in sf.capitols(rellegit)], ["U"])
        self.assertEqual(rellegit.paraules, self.p.paraules)
        c = sf.torna(self.p, f, 1)
        self.assertIsInstance(c, Capitol)
        self.assertEqual([x.titol for x in self.p.capitols], ["Dos", "U", "Tres"])
        self.assertEqual([x.titol for x in Projecte.obre(self.arrel).capitols], ["Dos", "U", "Tres"])
        self.assertEqual(len(versions.llista(self.arrel, c.relatiu)), 1)

    def test_no_en_trepitja_cap(self):
        (self.arrel / "safata").mkdir()
        self.escriu("safata/u.md", "un altre")
        self.p = Projecte.obre(self.arrel)
        self.assertEqual(sf.aparta(self.p, self.p.capitols[0]).relatiu, "safata/u-2.md")
        self.assertEqual(self.disc()["safata/u.md"], b"un altre")

    def test_soltes_es_crea_un_cop_en_l_idioma_del_projecte(self):
        self.assertIsNone(sf.soltes(self.p))
        f = sf.soltes(self.p, crea=True)
        self.assertEqual(f.titol, "Escenas sueltas")
        self.assertIs(sf.soltes(self.p, crea=True), f)
        self.assertEqual(sf.capitols(self.p), [])

    def test_escena_a_la_safata_porta_el_que_heretava(self):
        f = sf.soltes(self.p, crea=True)
        self.escriu_textos(eo.mou_a_capitol(self.p.capitols[0], 1, f))
        self.assertIn("### Dues\n<!-- pov: Anna -->\n\nText dos.\n", self.disc()["safata/escenes-soltes.md"].decode())
        self.assertNotIn("Dues", self.disc()["manuscrit/10-u.md"].decode())

    def test_cedit_no_es_mou(self):
        cessio.cedeix(self.p.capitols[0].cami)
        self.addCleanup(cessio.cedeix, None)
        abans = self.disc()
        with self.assertRaises(cessio.DocumentCedit):
            sf.aparta(self.p, self.p.capitols[0])
        self.assertEqual(self.disc(), abans)


class MouA(Base):
    def test_a_un_punt_concret(self):
        u, dos, tres = self.p.capitols
        nou = eo.mou_a_capitol(dos, 0, u, posicio=1)[u]
        self.assertIn("Text u.\n\n### Quatre\n\nText quatre. [[U#Una]]\n\n### Dues\n", nou)
        self.assertTrue(eo.mou_a_capitol(u, 0, dos, posicio=9)[dos].endswith("### Una\n<!-- pov: Anna -->\n\nText u.\n"))
        self.assertIn("Sense escenes.\n\n### Una\n", eo.mou_a_capitol(u, 0, tres, posicio=0)[tres])

    def test_dins_del_capitol(self):
        def ordre(text):
            return [e.titol for e in eo._estructura(text)[1]]
        self.assertEqual(ordre(eo.mou_dins(A, 0, 2).text), ["Dues", "Tres", "Una"])
        self.assertEqual(ordre(eo.mou_dins(A, 2, 0).text), ["Tres", "Una", "Dues"])
        self.assertEqual(eo.mou_dins(eo.mou_dins(A, 0, 2).text, 2, 0).text, A)
        with self.assertRaises(eo.NoEsPot):
            eo.mou_dins(A, 1, 1)


class Desfer(Base):
    def comprova_anada_i_tornada(self, accio):
        abans = self.disc()
        m = self.fes(accio)
        despres = self.disc()
        self.assertNotEqual(abans, despres)
        for _i in range(2):
            sf.aplica(self.p, m)
            self.assertEqual(self.disc(), abans)
            self.assertEqual([c.relatiu for c in self.p.capitols], [c.relatiu for c in Projecte.obre(self.arrel).capitols])
            sf.aplica(self.p, m, refes=True)
            self.assertEqual(self.disc(), despres)
            self.assertEqual([c.relatiu for c in self.p.capitols], [c.relatiu for c in Projecte.obre(self.arrel).capitols])

    def test_capitols(self):
        self.comprova_anada_i_tornada(lambda: gestio.mou_capitol(self.p, self.p.capitols[0], 2))

    def test_apartar_i_tornar(self):
        self.comprova_anada_i_tornada(lambda: sf.aparta(self.p, self.p.capitols[1]))
        self.comprova_anada_i_tornada(lambda: sf.torna(self.p, sf.capitols(self.p)[0], 1))

    def test_escena(self):
        u, dos, _t = self.p.capitols
        self.comprova_anada_i_tornada(lambda: self.escriu_textos(eo.mou_a_capitol(u, 1, dos, posicio=0)))

    def test_si_el_text_ha_canviat_no_es_toca_res(self):
        u, dos, _t = self.p.capitols
        m = self.fes(lambda: self.escriu_textos(eo.mou_a_capitol(u, 1, dos)))
        for fora in (True, False):
            with self.subTest(fora=fora):
                if fora:  # un altre programa
                    self.escriu(u.relatiu, "un altre text")
                else:
                    u.recarrega()
                abans = self.disc()
                with self.assertRaises(sf.NoEsPotDesfer):
                    sf.aplica(self.p, m)
                self.assertEqual(self.disc(), abans)

    def test_un_que_nomes_s_ha_mogut_conserva_el_text_nou(self):
        u = self.p.capitols[0]
        m = self.fes(lambda: gestio.mou_capitol(self.p, u, 2))
        u.capcalera.posa("sinopsi", "Escrita després")
        u.desa()
        sf.aplica(self.p, m)
        self.assertIs(self.p.capitols[0], u)
        self.assertIn(b"sinopsi: Escrita despr", self.disc()["manuscrit/10-u.md"])

    def test_nom_ocupat(self):
        m = self.fes(lambda: sf.aparta(self.p, self.p.capitols[0]))
        self.escriu("manuscrit/10-u.md", "un altre")
        with self.assertRaises(sf.NoEsPotDesfer):
            sf.aplica(self.p, m)
        self.assertEqual(self.disc()["manuscrit/10-u.md"], b"un altre")

    def test_res_a_desfer(self):
        self.assertIsNone(self.fes(lambda: None))


if __name__ == "__main__":
    unittest.main()
