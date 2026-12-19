"""Retall a la nota: nom, número i format (`noto/nucli/retall.py`, `01 - Format.md`, §19)."""

from pathlib import Path
import tempfile
import unittest

from noto.nucli import retall


class TestRetall(unittest.TestCase):
    def test_nom_base(self):
        self.assertEqual(retall.nom_base("Article: no sé què (2024)"), "articlenoseque2024")
        self.assertEqual(retall.nom_base("L·lull i l'àlgebra"), "llullilalgebra")
        self.assertEqual(retall.nom_base("《》"), "imatge")
        self.assertEqual(len(retall.nom_base("a" * 100)), retall.LLARGADA_NOM)

    def test_carpeta_i_numero(self):
        with tempfile.TemporaryDirectory() as d:
            arrel = Path(d)
            self.assertEqual(retall.carpeta(arrel), arrel / "Imatges")
            self.assertEqual(retall.seguent(arrel / "Imatges", "article"), 1)  # encara no hi és
            (arrel / "imatges").mkdir()
            carpeta = retall.carpeta(arrel)
            self.assertEqual(carpeta, arrel / "imatges")  # la que ja hi ha, en minúscules
            for nom in ("article_1.png", "Article_7.JPG", "article_x.png", "articles_9.png", "article_3"):
                (carpeta / nom).write_bytes(b"")
            self.assertEqual(retall.seguent(carpeta, "article"), 8)
            self.assertEqual(retall.nom_fitxer(carpeta, "Article", "jpg"), carpeta / "article_8.jpg")

    def test_format_i_bloc(self):
        self.assertEqual(retall.tria_format(1000, 900), "png")  # text: el PNG no pesa més
        self.assertEqual(retall.tria_format(2000, 1000), "png")
        self.assertEqual(retall.tria_format(9000, 1000), "jpg")  # una foto
        self.assertEqual(retall.bloc("[[Imatges/a_1.png]]", "[[A.pdf#page=2|A, p. 2]]"),
                         "![[Imatges/a_1.png]]\n— [[A.pdf#page=2|A, p. 2]]")


if __name__ == "__main__":
    unittest.main()
