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


class Seccions(unittest.TestCase):
    TEXT = (
        "---\ntitol: x\n# no és una capçalera\n---\n"
        "# Fonts\n\nIntro.\n\n## Arxius: municipals\n\nText llarg\namb dues línies ^bloc-1\n\n"
        "```\n# Codi\n```\n\n# Altres\n\n## Arxius municipals\n\n- a\n- b\n\n^llista\n"
    )

    def posicio(self, seccio):
        from noto.nucli import seccions
        return seccions.posicio(self.TEXT, seccio)

    def test_capcaleres(self):
        t = self.TEXT
        self.assertEqual(self.posicio("Fonts"), t.index("# Fonts"))
        self.assertEqual(self.posicio("arxius MUNICIPALS"), t.index("## Arxius:"))  # sense : ni majúscules
        self.assertEqual(self.posicio("Altres#Arxius municipals"), t.index("## Arxius municipals"))
        self.assertEqual(self.posicio("No hi és#Altres"), t.index("# Altres"))  # com a mínim, la darrera
        self.assertIsNone(self.posicio("Codi"))
        self.assertIsNone(self.posicio("no és una capçalera"))
        self.assertIsNone(self.posicio("Res"))

    def test_blocs(self):
        t = self.TEXT
        self.assertEqual(self.posicio("^bloc-1"), t.index("Text llarg"))
        self.assertEqual(self.posicio("^llista"), t.index("- a"))  # l'id sol: el bloc d'abans
        self.assertIsNone(self.posicio("^cap"))


class TextosDelVault(unittest.TestCase):
    def test_es_llegeixen_un_cop_i_quan_canvien(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            arrel = Path(tmp)
            (arrel / "a").mkdir()
            (arrel / "a/Una.md").write_text("u", encoding="utf-8", newline="\n")
            (arrel / "Dues.md").write_bytes(b"\xef\xbb\xbfd\r\nd")
            (arrel / "Mala.md").write_bytes(b"\xff\xfe")
            (arrel / "foto.png").write_bytes(b"x")
            textos = vault.Textos(arrel)
            self.assertEqual([(c.name, t) for c, t in textos.textos()], [("Una.md", "u"), ("Dues.md", "d\nd")])  # pel camí: a/Una abans de Dues
            (arrel / "a/Una.md").write_text("canviada", encoding="utf-8", newline="\n")
            os.utime(arrel / "a/Una.md", ns=(1, 1))
            self.assertEqual(dict((c.name, t) for c, t in textos.textos())["Una.md"], "canviada")
            (arrel / "Dues.md").unlink()
            self.assertEqual([c.name for c, _t in textos.textos()], ["Una.md"])
