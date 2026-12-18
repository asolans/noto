import tempfile
import unittest
from pathlib import Path

from noto.nucli import lectura
from noto.nucli.projecte import Projecte


class AmbProjecte(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name) / "llibre"
        (self.arrel / "manuscrit").mkdir(parents=True)
        (self.arrel / "personatges").mkdir()
        (self.arrel / "projecte.md").write_text("---\ntitol: Llibre\n---\n", encoding="utf-8", newline="\n")
        (self.arrel / "manuscrit" / "10-pou.md").write_text(
            "---\ntitol: El pou\n---\n\nVell.\n", encoding="utf-8", newline="\n")
        (self.arrel / "personatges" / "anna.md").write_text(
            "---\ntitol: Anna Puig\n---\nVella.\n", encoding="utf-8", newline="\n")
        self.projecte = Projecte.obre(self.arrel)

    def tearDown(self):
        self._tmp.cleanup()

    @property
    def capitol(self):
        return self.projecte.capitols[0]

    @property
    def fitxa(self):
        return next(e for e in self.projecte.fitxes if e.relatiu == "personatges/anna.md")


class Capitol(AmbProjecte):
    def test_com_quedara_compilat(self):
        text = ("---\ntitol: El pou\n---\n\n### Arribada\n<!-- pov: Anna -->\n"
                "L'[[Anna Puig|Anna]] arriba{++ tard++}.%% revisar %%\n### Nit\nDorm.\n")
        l = lectura.prepara(self.capitol, text)
        self.assertEqual(l.text, "# El pou\n\nL'Anna arriba tard.\n\n* * *\n\nDorm.")
        self.assertEqual(l.enllacos, [])

    def test_no_toca_el_model(self):
        lectura.prepara(self.capitol, "---\ntitol: El pou\n---\nNou.\n")
        self.assertEqual(self.capitol.document.cos.strip(), "Vell.")

    def test_notes_al_final(self):
        l = lectura.prepara(self.capitol, "---\ntitol: El pou\n---\nText[^a] i més[^b].\n\n[^b]: Segona.\n[^a]: Primera.\n")
        self.assertEqual(l.text, "# El pou\n\nText<sup>1</sup> i més<sup>2</sup>.\n\n* * *\n\n1. Primera.\n2. Segona.")


class Nota(AmbProjecte):
    def test_enllacos_que_es_poden_seguir(self):
        l = lectura.prepara(self.fitxa, "---\ntitol: Anna Puig\n---\nViu al [[el pou#Fons|pou]] i [[Mas]].\n")
        self.assertEqual(l.text, f"# Anna Puig\n\nViu al [pou]({lectura.ESQUEMA}:0) i [Mas]({lectura.ESQUEMA}:1).")
        self.assertEqual([(e.desti, e.seccio) for e in l.enllacos], [("el pou", "Fons"), ("Mas", None)])

    def test_no_dobla_el_titol(self):
        l = lectura.prepara(self.fitxa, "# Anna\n\nText.\n")
        self.assertEqual(l.text, "# Anna\n\nText.")

    def test_imatges_comentaris_i_revisio(self):
        text = "Una {~~vella~>nova~~} foto:<!-- x -->\n\n![[carpeta/foto.png|300]]\n\n%% per a mi %%\n"
        self.assertEqual(lectura.prepara(self.fitxa, text).text,
                         "# Anna Puig\n\nUna nova foto:\n\n(imatge: foto.png)")

    def test_el_codi_no_es_toca(self):
        l = lectura.prepara(self.fitxa, "# A\n\n`[[no]] {++x++}`\n\n```\n%% tampoc %%\n```\n")
        self.assertEqual(l.text, "# A\n\n`[[no]] {++x++}`\n\n```\n%% tampoc %%\n```")
        self.assertEqual(l.enllacos, [])

    def test_cada_linia_un_paragraf(self):
        self.assertEqual(lectura.prepara(self.fitxa, "# A\nU.\nDos.\n").text, "# A\n\nU.\n\nDos.")

    def test_caracters_especials_del_text_visible(self):
        l = lectura.prepara(self.fitxa, "# A\n\n[[x|*b*]]\n")
        self.assertIn(r"[\*b\*]", l.text)


class Imatges(AmbProjecte):
    def resol(self, desti):
        return Path("/imatges") / desti if desti.endswith(".png") else None

    def test_al_capitol(self):
        text = "---\ntitol: El pou\n---\nAbans ![[a.png|300]] i ![[doc.pdf]] i ![[b.png#x]].\n"
        l = lectura.prepara(self.capitol, text, self.resol)
        self.assertEqual(l.text, f"# El pou\n\nAbans ![a.png]({lectura.ESQUEMA_IMATGE}:0) i i .")
        self.assertEqual(l.imatges, [(Path("/imatges/a.png"), "300")])

    def test_a_la_nota(self):
        l = lectura.prepara(self.fitxa, "![[a.png]] ![[no.jpg]]\n", self.resol)
        self.assertEqual(l.text, f"# Anna Puig\n\n![a.png]({lectura.ESQUEMA_IMATGE}:0) (imatge: no.jpg)")
        self.assertEqual(lectura.prepara(self.fitxa, "![[a.png]]\n").imatges, [])  # sense resoldre


class NotesAlFinal(unittest.TestCase):
    def test_sense_definicions_no_canvia(self):
        self.assertEqual(lectura.notes_al_final("Text[^1]."), "Text[^1].")

    def test_paragrafs_de_la_nota(self):
        text = "A[^1].\n\n[^1]: U.\n\n    Dos.\n"
        self.assertEqual(lectura.notes_al_final(text), "A<sup>1</sup>.\n\n* * *\n\n1. U.\n\n   Dos.")

    def test_nota_citada_dues_vegades(self):
        self.assertEqual(lectura.notes_al_final("A[^x] B[^x].\n\n[^x]: N.\n"),
                         "A<sup>1</sup> B<sup>1</sup>.\n\n* * *\n\n1. N.")


if __name__ == "__main__":
    unittest.main()


class ImatgesMarkdownALaLectura(unittest.TestCase):
    def test_les_que_es_troben(self):
        trobades = {"https://x.org/la_foto%20gran.png?u=1": "XARXA", "img/foto.png": "FITXER"}
        imatges, enllacos = [], {}
        text = ("Una [![](https://x.org/la_foto%20gran.png?u=1)](https://p.org/a_(b)) i ![Foto|200](img/foto.png).\n\n"
                "`![](img/foto.png)` i ![](falta.png)\n\n```\n![](img/foto.png)\n```\n")
        nou = lectura.imatges_markdown(text, trobades.get, imatges, enllacos)
        self.assertEqual(imatges, [("XARXA", None), ("FITXER", "200")])
        # Sense text, el nom del fitxer, sense signes de Markdown: Qt no mostra una imatge sense
        # text, i un text escapat el parteix i la repeteix.
        self.assertIn("Una [![la foto gran.png](noto-imatge:0)](https://p.org/a_(b)) i ![Foto](noto-imatge:1).", nou)
        self.assertEqual(enllacos, {0: "https://p.org/a_(b)"})  # Qt el perd: la vista l'hi torna
        self.assertIn("`![](img/foto.png)` i ![](falta.png)", nou)  # el codi i les que falten, igual
        self.assertIn("```\n![](img/foto.png)\n```", nou)
