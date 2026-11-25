"""El vault de recerca (`01 - Format.md`, §19)."""

import tempfile
import unittest
from pathlib import Path

from noto.nucli import vault


class Vault(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def fitxer(self, relatiu: str, text: str = "") -> Path:
        cami = self.arrel / relatiu
        cami.parent.mkdir(parents=True, exist_ok=True)
        cami.write_text(text, encoding="utf-8", newline="\n")
        return cami

    def test_tipus_per_extensio(self):
        self.assertEqual(vault.tipus_de("a.md"), vault.NOTA)
        self.assertEqual(vault.tipus_de("A.PDF"), vault.PDF)
        self.assertEqual(vault.tipus_de("b.docx"), vault.OFFICE)
        self.assertEqual(vault.tipus_de("c.odt"), vault.OFFICE)
        self.assertEqual(vault.tipus_de("d.JPeG"), vault.IMATGE)
        self.assertIsNone(vault.tipus_de("e.canvas"))
        self.assertIsNone(vault.tipus_de("sense-extensio"))

    def test_llista_carpetes_primer_i_en_ordre_natural(self):
        for nom in ("10 nota.md", "2 nota.md", "Article.pdf", "foto.png", "dades.xyz", ".amagat.md"):
            self.fitxer(nom)
        self.fitxer("Zeta/x.md")
        self.fitxer("alfa/y.md")
        self.fitxer(".obsidian/app.json")
        self.fitxer(".trash/z.md")
        entrades = vault.llista(self.arrel)
        self.assertEqual(
            [e.cami.name for e in entrades],
            ["alfa", "Zeta", "2 nota.md", "10 nota.md", "Article.pdf", "foto.png"],
        )
        self.assertTrue(entrades[0].carpeta)
        self.assertEqual(entrades[2].nom, "2 nota")  # les notes, sense `.md`
        self.assertEqual(entrades[4].nom, "Article.pdf")

    def test_carpeta_que_no_hi_es(self):
        self.assertEqual(vault.llista(self.arrel / "no-hi-és"), [])


if __name__ == "__main__":
    unittest.main()
