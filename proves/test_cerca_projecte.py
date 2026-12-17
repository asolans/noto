import contextlib
import io
import os
import time
import unittest

from noto import cli
from noto.nucli import cerca_projecte as cp
from noto.nucli.cerca import Opcions
from noto.nucli.projecte import Projecte

from .base import AmbCopia


class Nucli(unittest.TestCase):
    def test_context_i_linia(self):
        text = "primera línia\nL’Anna va obrir la porta.\nfi"
        r = cp.cerca([("a", text)], "l'anna")
        self.assertEqual(r.total, 1)
        (doc,) = r.documents
        (c,) = doc.coincidencies
        self.assertEqual((c.abans, c.trobat, c.despres, c.linia), ("", "L’Anna", " va obrir la porta.", 2))
        self.assertEqual(text[c.inici:c.fi], "L’Anna")

    def test_context_llarg_es_retalla(self):
        text = "x" * 100 + " cafè " + "y" * 100
        (c,) = cp.cerca([("a", text)], "cafe").documents[0].coincidencies
        self.assertTrue(c.abans.startswith("…") and c.despres.endswith("…"))
        self.assertLessEqual(len(c.abans), cp.CONTEXT + 1)
        self.assertEqual(c.trobat, "cafè")

    def test_documents_sense_coincidencies_no_hi_son(self):
        r = cp.cerca([("a", "res"), ("b", "un pou"), ("c", "un altre pou i un pou")], "pou")
        self.assertEqual([d.clau for d in r.documents], ["b", "c"])
        self.assertEqual([d.total for d in r.documents], [1, 2])
        self.assertEqual(r.total, 3)

    def test_maxim_compta_totes(self):
        r = cp.cerca([("a", "de " * 30), ("b", "de " * 30)], "de", maxim=40)
        self.assertEqual(r.total, 60)
        self.assertEqual([len(d.coincidencies) for d in r.documents], [30, 10])
        self.assertTrue(r.retallat)
        # Un cop arribat al màxim, els altres documents hi són sense context, però hi compten.
        r = cp.cerca([("a", "de " * 30), ("b", "de " * 30), ("c", "de de")], "de", maxim=40)
        self.assertEqual([len(d.coincidencies) for d in r.documents], [30, 10, 0])
        self.assertEqual([d.total for d in r.documents], [30, 30, 2])

    def test_opcions(self):
        textos = [("a", "Pou, pouet i POU.")]
        self.assertEqual(cp.cerca(textos, "pou").total, 3)
        self.assertEqual(cp.cerca(textos, "pou", Opcions(paraula=True)).total, 2)
        self.assertEqual(cp.cerca(textos, "pou", Opcions(majuscules=True)).total, 1)

    def test_buida(self):
        self.assertEqual(cp.cerca([("a", "text")], "").total, 0)

    def test_memoria_cau(self):
        cerca = cp.CercaProjecte()
        text = "un pou"
        cerca.cerca([("a", text)], "pou")
        primer = cerca._cercador("a", text, cp.Opcions())
        cerca.cerca([("a", text)], "un")
        self.assertIs(cerca._cercador("a", text, cp.Opcions()), primer)  # el mateix text: no es torna a plegar
        cerca.cerca([("a", "un pou nou")], "pou")
        self.assertIsNot(cerca._cercador("a", "un pou nou", cp.Opcions()), primer)
        cerca.oblida(["b"])
        self.assertEqual(len(cerca.preparats), 0)

    def test_preparats_compartits(self):
        """Amb els preparats d'un altre (§32), el plegat es comparteix i `oblida` no els toca."""
        from noto.nucli.preparat import Preparats
        preparats = Preparats()
        cerca = cp.CercaProjecte(preparats)
        cerca.cerca([("a", "un pou")], "pou")
        cercador = cerca._cercador("a", "un pou", cp.Opcions())
        self.assertIs(preparats.de("a", "un pou").cercador(), cercador)
        # Només canvia «paraula»: el text plegat és el mateix objecte.
        self.assertIs(cerca._cercador("a", "un pou", cp.Opcions(paraula=True)).plegat, cercador.plegat)
        cerca.oblida(["b"])
        self.assertEqual(len(preparats), 1)


class AmbProjecte(AmbCopia):
    def test_ordre_i_ambit(self):
        p = Projecte.obre(self.projecte)
        r = cp.cerca(cp.textos(p), "anna")
        noms = [d.clau.relatiu for d in r.documents]
        capitols = [c.relatiu for c in p.capitols]
        self.assertEqual(noms[: len([n for n in noms if n.startswith("manuscrit/")])],
                         [c for c in capitols if c in noms])
        self.assertIn("personatges/anna-puig.md", noms)
        self.assertTrue(all(n.startswith("manuscrit/") for n in
                            (d.clau.relatiu for d in cp.cerca(cp.textos(p, cp.MANUSCRIT), "anna").documents)))
        self.assertFalse(any(d.clau.relatiu.startswith("manuscrit/") for d in
                             cp.cerca(cp.textos(p, cp.FITXES), "anna").documents))

    def test_substitueix_al_fitxer(self):
        p = Projecte.obre(self.projecte)
        mas = next(f for f in p.fitxes if f.relatiu == "llocs/mas-roig.md")
        crlf = b"\r\n" in mas.cami.read_bytes()
        self.assertEqual(cp.substitueix_element(mas, "PERSPICIATIS", Opcions(), "vista"), 1)
        dades = mas.cami.read_bytes()
        self.assertIn(b"vista", dades)
        self.assertEqual(b"\r\n" in dades, crlf)  # els salts del fitxer no canvien
        self.assertTrue(any((self.projecte / ".versions").rglob("mas-roig*")))  # P4
        self.assertEqual(cp.substitueix_element(mas, "perspiciatis", Opcions(), "vista"), 0)
        tancat = next(c for c in p.capitols if c.relatiu == "manuscrit/20-dolor-sit.md")
        with self.assertRaises(cp.NoEsPotSubstituir):
            cp.substitueix_element(tancat, "perspiciatis", Opcions(), "x")
        self.assertEqual(cp.substitueix_text("a b a", "a", Opcions(), "c"), ("c b c", 2))

    def test_crlf_es_cerca_amb_salts_de_editor(self):
        p = Projecte.obre(self.projecte)
        textos = dict((e.relatiu, t) for e, t in cp.textos(p))
        self.assertNotIn("\r", textos["manuscrit/20-dolor-sit.md"])

    def test_text_obert_i_canvis_al_disc(self):
        p = Projecte.obre(self.projecte)
        obert = p.capitols[0]
        self.assertEqual(cp.cerca(cp.textos(p, obert=obert, text_obert="un mot nou: xilòfon"), "xilofon").total, 1)
        # Un altre capítol, canviat per un altre programa: es torna a llegir.
        altre = p.capitols[1]
        cami = altre.cami
        cami.write_bytes(cami.read_bytes() + b"\nzumzum\n")
        st = os.stat(cami)
        os.utime(cami, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
        r = cp.cerca(cp.textos(p), "zumzum")
        self.assertEqual([d.clau for d in r.documents], [altre])
        self.assertIn("zumzum", altre.document.text())

    def test_cli(self):
        sortida, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortida), contextlib.redirect_stderr(errors):
            codi = cli.main(["cerca", str(self.projecte), "anna", "--ambit", "fitxes"])
        self.assertEqual(codi, 0)
        self.assertIn("personatges/anna-puig.md:8: # Anna Puig", sortida.getvalue())
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["cerca", str(self.projecte), "no-hi-és-enlloc"]), 1)


class Rendiment(unittest.TestCase):
    def test_llibre_gran(self):
        """160.000 paraules en 50 capítols: menys de 0,3 s la primera vegada (en sol trigar 0,02)."""
        paraula = "la casa del pou era al capdamunt del turó i l’Anna hi anava ".split()
        textos = [(i, " ".join(paraula[j % len(paraula)] for j in range(3200)) + "\n") for i in range(50)]
        t = time.perf_counter()
        r = cp.cerca(textos, "l'anna")
        self.assertLess(time.perf_counter() - t, 0.3)
        self.assertEqual(r.total, 50 * (3200 // len(paraula)))
