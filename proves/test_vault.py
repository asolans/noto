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


class IndexDelVault(unittest.TestCase):
    """Els enllaços dins del vault, com a Obsidian (§19)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)
        for relatiu in ("Nota.md", "A/Nota.md", "A/B/Altra.md", "C/Altra.md", "C/Article.pdf",
                        "Fonts/sub/Llibre.md", ".obsidian/Amagada.md", "dades.xyz"):
            cami = self.arrel / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text("", encoding="utf-8", newline="\n")
        self.index = vault.Index(self.arrel)

    def tearDown(self):
        self._tmp.cleanup()

    def resol(self, desti, origen=None):
        cami = self.index.resol(desti, self.arrel / origen if origen else None)
        return cami.relative_to(self.arrel).as_posix() if cami else None

    def test_pel_cami(self):
        self.assertEqual(self.resol("A/Nota"), "A/Nota.md")
        self.assertEqual(self.resol("a/nota.md"), "A/Nota.md")  # sense distingir majúscules
        self.assertEqual(self.resol("Nota"), "Nota.md")  # des de l'arrel
        self.assertEqual(self.resol("Nota", "A/B/Altra.md"), "Nota.md")
        self.assertEqual(self.resol("../Nota", "A/B/Altra.md"), "A/Nota.md")  # relatiu a la nota
        self.assertEqual(self.resol("B/Altra", "A/Nota.md"), "A/B/Altra.md")

    def test_pel_nom_el_mes_proper(self):
        self.assertEqual(self.resol("Llibre"), "Fonts/sub/Llibre.md")
        self.assertEqual(self.resol("sub/Llibre"), "Fonts/sub/Llibre.md")  # el final del camí
        self.assertEqual(self.resol("Altra", "C/x.md"), "C/Altra.md")
        self.assertEqual(self.resol("Altra", "A/x.md"), "A/B/Altra.md")
        self.assertEqual(self.resol("Altra"), "C/Altra.md")  # el més curt

    def test_altres_formats_i_el_que_no_hi_es(self):
        self.assertEqual(self.resol("Article.pdf"), "C/Article.pdf")
        self.assertIsNone(self.resol("Article"))  # no és Article.md
        self.assertIsNone(self.resol("Amagada"))
        self.assertIsNone(self.resol("dades.xyz"))
        self.assertIsNone(self.resol(""))

    def test_un_fitxer_nou_es_troba(self):
        self.assertIsNone(self.resol("Nova"))
        (self.arrel / "Nova.md").write_text("", encoding="utf-8", newline="\n")
        self.assertEqual(self.resol("Nova"), "Nova.md")


class EnllacALaColumna(unittest.TestCase):
    def test_columna(self):
        from noto.nucli.enllacos import a_la_columna
        linia = "Veure [[Nota|text]] i ![[foto.png]]."
        self.assertEqual(a_la_columna(linia, 8).desti, "Nota")
        self.assertEqual(a_la_columna(linia, 19).desti, "Nota")  # just després del ]]
        self.assertIsNone(a_la_columna(linia, 19, fins_al_final=False))
        self.assertTrue(a_la_columna(linia, 24).adjunt)
        self.assertIsNone(a_la_columna(linia, 2))
