"""Punts de llibre dels PDF (`01 - Format.md`, §38)."""

import unittest
from pathlib import Path

from noto.nucli import punts as pl


class Punts(unittest.TestCase):
    def test_es_llegeix_el_que_es_desa(self):
        p = pl.nou("Fonts/Llibre.pdf", True, 62, 0.123456, " El  gremi ", "47", ("El gremi de", "Sant Lluc"))
        self.assertEqual(p.a_dict(), {"fitxer": "Fonts/Llibre.pdf", "vault": True, "pagina": 62, "dins": 0.1235,
                                      "nom": "El gremi", "etiqueta": "47", "ancora": ["El gremi de", "Sant Lluc"]})
        self.assertEqual(pl.de_dict(p.a_dict()), p)
        curt = pl.nou("a.pdf", False, 0, 7)
        self.assertEqual((curt.dins, curt.num, pl.de_dict(curt.a_dict())), (1.0, "1", curt))

    def test_el_que_no_s_enten_se_salta(self):
        be = {"fitxer": "a.pdf", "pagina": 2}
        self.assertEqual(pl.llegeix([be, be, None, {}, {"fitxer": "a.pdf", "pagina": -1},
                                     {"fitxer": "a.pdf", "pagina": True}, {"pagina": 1}]), [pl.nou("a.pdf", False, 2, 0)])
        self.assertEqual(pl.llegeix({"a": 1}), [])
        estrany = pl.de_dict({"fitxer": "a.pdf", "pagina": 1, "dins": "x", "nom": 3, "ancora": ["", "b"]})
        self.assertEqual(estrany, pl.nou("a.pdf", False, 1, 0))

    def test_nom(self):
        self.assertEqual(pl.nom_de_text(" El  gremi\nde Delft "), "El gremi de Delft")
        llarg = pl.nom_de_text("paraula " * 20)
        self.assertLessEqual(len(llarg), pl.MAX_NOM + 1)
        self.assertTrue(llarg.endswith("paraula…"))
        self.assertEqual(pl.nom_de_text("x" * 100), "x" * pl.MAX_NOM + "…")

    def test_agrupa_i_mateix_lloc(self):
        a2, a1, b = pl.nou("Z/a.pdf", True, 5, 0.1), pl.nou("Z/a.pdf", True, 1, 0.9), pl.nou("A/B.pdf", True, 0, 0)
        fora = pl.nou("Z/a.pdf", False, 0, 0)
        self.assertEqual(pl.agrupa([a2, b, a1, fora]),
                         [("Z/a.pdf", False, [fora]), ("Z/a.pdf", True, [a1, a2]), ("A/B.pdf", True, [b])])
        self.assertEqual(pl.al_mateix_lloc([a1, a2], pl.nou("Z/a.pdf", True, 5, 0.103)), a2)
        self.assertIsNone(pl.al_mateix_lloc([a1, a2], pl.nou("Z/a.pdf", True, 5, 0.12)))
        self.assertIsNone(pl.al_mateix_lloc([a2], pl.nou("Z/a.pdf", False, 5, 0.1)))

    def test_camins(self):
        projecte, vault = Path("/x/Llibre").absolute(), Path("/x/vault").absolute()
        for cami in (vault / "Fonts/a.pdf", projecte / "recerca/b.pdf", vault.parent / "c.pdf"):
            fitxer, del_vault = pl.referencia(cami, projecte, vault)
            p = pl.nou(fitxer, del_vault, 0, 0)
            self.assertEqual(pl.cami(p, projecte, vault), cami)
        self.assertIsNone(pl.cami(pl.nou("a.pdf", True, 0, 0), projecte, None))

    def test_trasllada_nomes_els_del_vault(self):
        dades = [{"fitxer": "a.pdf", "vault": True, "extra": 1}, {"fitxer": "a.pdf"}, "x"]
        self.assertTrue(pl.trasllada(dades, lambda r: "b/" + r))
        self.assertEqual(dades, [{"fitxer": "b/a.pdf", "vault": True, "extra": 1}, {"fitxer": "a.pdf"}, "x"])
        self.assertFalse(pl.trasllada(dades, lambda r: r))
        self.assertFalse(pl.trasllada(None, str.upper))


if __name__ == "__main__":
    unittest.main()
