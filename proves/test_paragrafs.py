"""Paràgrafs separats amb una línia buida, com Phileas (`01 - Format.md`, §4 bis)."""

import unittest

from noto.nucli import paragrafs as pg
from noto.nucli.gestio import CalDesar
from noto.nucli.projecte import CapitolTancat, Projecte

from .base import AmbCopia


class Tipus(unittest.TestCase):
    def test_tipus_de_linia(self):
        linies = ["---", "titol: x", "---", "# T", "Text.", "- a", "1. b", "> c", "| d |", "<!-- e -->",
                  "    codi", "```", "x", "", "```", "===", "Vers  ", "Vers\\", "#etiqueta", ""]
        tipus = pg.tipus_de(linies)
        self.assertEqual([pg.base(t) for t in tipus], [
            pg.META, pg.META, pg.META, pg.TITOL, pg.TEXT, pg.LLISTA, pg.LLISTA, pg.CITA, pg.TAULA, pg.HTML,
            pg.SAGNAT, pg.OBRE_CODI, pg.CODI, pg.CODI, pg.TANCA_CODI, pg.SUBRATLLAT, pg.TEXT, pg.TEXT,
            pg.TEXT, pg.BUIDA])
        self.assertTrue(tipus[16] & pg.SALT_DUR and tipus[17] & pg.SALT_DUR)
        # «---» només obre la capçalera a la primera línia
        self.assertEqual(pg.base(pg.tipus_de(["Text.", "---"])[1]), pg.SUBRATLLAT)

    def test_unides(self):
        t = lambda l: pg.tipus(l, pg.Estat(comencat=True))
        self.assertTrue(pg.unides(t("- a"), t("- b")))
        self.assertTrue(pg.unides(t("> a"), t("> b")))
        self.assertTrue(pg.unides(t("| a |"), t("| b |")))
        self.assertTrue(pg.unides(t("Vers  "), t("continua")))
        self.assertTrue(pg.unides(t("Títol"), t("====")))
        self.assertFalse(pg.unides(t("Un."), t("Dos.")))
        self.assertFalse(pg.unides(t("- a"), t("Text.")))
        self.assertFalse(pg.unides(t("# T"), t("Text.")))


class Separa(unittest.TestCase):
    def test_separa(self):
        text = ("---\ntitol: x\n---\n# T\nUn.\nDos.\n### Escena\n<!-- pov: A -->\nText.\n- a\n- b\n"
                "> c\n> d\n```\nx\ny\n```\nVers  \ncontinua\n[^1]: n\n[^2]: m\n")
        esperat = ("---\ntitol: x\n---\n\n# T\n\nUn.\n\nDos.\n\n### Escena\n<!-- pov: A -->\n\nText.\n\n- a\n- b\n\n"
                   "> c\n> d\n\n```\nx\ny\n```\n\nVers  \ncontinua\n\n[^1]: n\n\n[^2]: m\n")
        self.assertEqual(pg.separa(text), esperat)
        self.assertEqual(pg.separa(esperat), esperat)  # ja separat: no canvia
        self.assertFalse(pg.cal_separar(esperat))
        self.assertEqual(pg.separa("Un.\r\nDos.\r\n"), "Un.\r\n\r\nDos.\r\n")

    def test_tallat_a_ma(self):
        self.assertTrue(pg.tallat_a_ma("Lorem ipsum dolor sit amet, consectetur\nadipiscing elit, sed do eiusmod\n"
                                       "tempor incididunt.\n\nUt enim ad minim veniam, quis\n[[nostrud]] exercitation.\n"))
        self.assertFalse(pg.tallat_a_ma("Un paràgraf sencer.\nUn altre, que acaba «així».\nI un tercer?\n"))
        self.assertTrue(pg.acaba_frase("diu: «Ja ho veurem.»"))
        self.assertTrue(pg.acaba_frase("{>>Revisar.<<}"))
        self.assertFalse(pg.acaba_frase("una frase que [[continua]]"))


class Projecte_(AmbCopia):
    def test_planifica_i_aplica(self):
        p = Projecte(self.projecte)
        pla = pg.planifica(p)
        self.assertEqual([e.relatiu for e in pla.canvien], ["manuscrit/20-dolor-sit.md"])
        self.assertEqual(sorted(e.relatiu for e in pla.tallats),
                         ["manuscrit/10-lorem-ipsum.md", "manuscrit/30-consectetur.md", "manuscrit/5-proleg.md"])
        cap = pla.canvien[0]
        abans = cap.cami.read_bytes()
        self.assertEqual(pla.tancats, [cap])  # el capítol de prova és tancat
        with self.assertRaises(CapitolTancat):
            pg.aplica(p)
        self.assertEqual(cap.cami.read_bytes(), abans)
        canviats = pg.aplica(p, permet_tancat=True)
        self.assertEqual(canviats, [cap])
        text = cap.cami.read_text(encoding="utf-8")
        self.assertIn("voluptatem.\n\n[[Mas Roig#Història]]", text)
        self.assertEqual(cap.instantania.read_bytes(), abans)  # P4
        self.assertEqual(pg.planifica(Projecte(self.projecte)).canvien, [])
        for e in Projecte(self.projecte).elements():  # els tallats a mà no s'han tocat
            if e.relatiu in [t.relatiu for t in pla.tallats]:
                self.assertFalse(e.document.text().count("\n\n\n"))

    def test_no_amb_canvis_sense_desar(self):
        p = Projecte(self.projecte)
        cap = p.capitols[0]
        cap.document = type(cap.document).de_text(cap.document.text() + "x")
        with self.assertRaises(CalDesar):
            pg.aplica(p, permet_tancat=True)


class MouParagraf(unittest.TestCase):
    T = "---\ntitol: X\n---\n\nU.\n\nDos.\n\nTres.\n"

    def test_intercanvia_i_les_separacions_es_queden(self):
        p = self.T.index("Dos") + 2
        nou, a, b = pg.mou(self.T, p, p, -1)
        self.assertEqual(nou, "---\ntitol: X\n---\n\nDos.\n\nU.\n\nTres.\n")
        self.assertEqual((a, b), (nou.index("Dos") + 2,) * 2)  # el mateix lloc del paràgraf
        self.assertEqual(pg.mou(nou, a, b, 1)[0], self.T)
        text = "A.\nB.\n\nC.\n"  # una línia per paràgraf: el salt de línia també es queda
        self.assertEqual(pg.mou(text, 0, 0, 1)[0], "B.\nA.\n\nC.\n")

    def test_als_extrems_i_la_capcalera(self):
        self.assertIsNone(pg.mou(self.T, self.T.index("U."), self.T.index("U."), -1))
        self.assertIsNone(pg.mou(self.T, self.T.index("Tres"), self.T.index("Tres"), 1))
        self.assertIsNone(pg.mou(self.T, 2, 2, 1))  # a la capçalera
        self.assertIsNone(pg.mou(self.T, self.T.index("\n\nDos") + 1, self.T.index("\n\nDos") + 1, 1))

    def test_amb_seleccio(self):
        a, b = self.T.index("U."), self.T.index("Dos") + 1
        nou, x, y = pg.mou(self.T, a, b, 1)
        self.assertEqual(nou, "---\ntitol: X\n---\n\nTres.\n\nU.\n\nDos.\n")
        self.assertEqual(nou[x:y], "U.\n\nDos.")  # seleccionats, per tornar-los a moure
        # Una selecció de línies senceres acaba a l'inici de la següent: aquesta no hi compta.
        nou = pg.mou(self.T, self.T.index("U."), self.T.index("Dos"), 1)[0]
        self.assertTrue(nou.endswith("\n\nDos.\n\nU.\n\nTres.\n"))

    def test_blocs(self):
        text = "- a\n- b\n    segueix\n\n```\nx\n\ny\n```\n\n### E\n<!-- pov: A -->\n\n> c\n> d\n"
        trossos = [text[a:b] for a, b in pg.blocs(text)]
        self.assertEqual(trossos, ["- a", "- b\n    segueix", "```\nx\n\ny\n```", "### E\n<!-- pov: A -->", "> c\n> d"])
        self.assertEqual(pg.mou(text, 0, 0, 1)[0][:22], "- b\n    segueix\n- a\n\n`")


if __name__ == "__main__":
    unittest.main()
