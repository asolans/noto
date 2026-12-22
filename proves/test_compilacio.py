import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock
from dataclasses import replace
from pathlib import Path

from noto import cli
from noto.nucli import compilacio as comp
from noto.nucli.projecte import Projecte

from .base import FABULA_LOREM


class AmbProjecte(unittest.TestCase):
    """Un projecte mínim, amb els capítols que escriu cada prova."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.arrel = self.tmp / "llibre"
        (self.arrel / "manuscrit").mkdir(parents=True)
        (self.arrel / "projecte.md").write_text(
            '---\ntitol: "El llibre: primera part"\nautor: Anna\nidioma: ca\n---\n', encoding="utf-8", newline="\n")

    def tearDown(self):
        self._tmp.cleanup()

    def capitols(self, *textos):
        for i, t in enumerate(textos, 1):
            (self.arrel / "manuscrit" / f"{i}0-c{i}.md").write_text(t, encoding="utf-8", newline="")
        return Projecte.obre(self.arrel)

    def cos(self, text, **opcions):
        """El capítol compilat, sense el títol."""
        p = self.capitols(text)
        opcions.setdefault("titols_capitol", False)
        return comp.compila_capitol(p.capitols[0], comp.Opcions(**opcions))


class Capitol(AmbProjecte):
    def test_treu_yaml_titol_i_metadades(self):
        p = self.capitols(
            "---\ntitol: El pou\nestat: revisat\n---\n\n# El pou\n\n"
            "### Arribada\n<!-- pov: Anna; lloc: Mas -->\nL'Anna arriba.\n"
        )
        self.assertEqual(comp.compila_capitol(p.capitols[0]), "# El pou\n\nL'Anna arriba.")

    def test_el_titol_del_model(self):
        self.assertTrue(comp.compila_capitol(self.capitols("Text.\n").capitols[0]).startswith("# c1\n\n"))

    def test_escenes_separador(self):
        text = "Preàmbul.\n### A\nU.\n### B\nDos.\n"
        self.assertEqual(self.cos(text), "Preàmbul.\n\n* * *\n\nU.\n\n* * *\n\nDos.")

    def test_la_primera_escena_sense_preambul_no_porta_separador(self):
        self.assertEqual(self.cos("### A\nU.\n### B\nDos.\n"), "U.\n\n* * *\n\nDos.")

    def test_una_escena_buida_no_dobla_el_separador(self):
        self.assertEqual(self.cos("### A\nU.\n### B\n### C\nDos.\n"), "U.\n\n* * *\n\nDos.")

    def test_escenes_titols_i_res(self):
        text = "### A [[Anna|L'Anna]]\nU.\n### B\nDos.\n"
        self.assertEqual(self.cos(text, escenes=comp.ESCENES_TITOLS), "## A L'Anna\n\nU.\n\n## B\n\nDos.")
        self.assertEqual(self.cos(text, escenes=comp.ESCENES_RES), "U.\n\nDos.")

    def test_enllacos_en_text(self):
        self.assertEqual(self.cos("Hi ha [[Anna Puig|l'Anna]] i [[el pou#Fons]] i [[Neus]].\n"),
                         "Hi ha l'Anna i el pou i Neus.")

    def test_adjunt_es_treu_i_s_avisa(self):
        p = self.capitols("Abans ![[foto.png]] després.\n")
        r = comp.compila(p)
        self.assertIn("Abans després.", r.text)
        self.assertEqual([(a.tipus, a.linia) for a in r.avisos], [("adjunt", 1)])

    def test_marques_de_revisio_acceptades(self):
        self.assertEqual(
            self.cos("Un {++dos++} {--tres--} {~~quatre~>cinc~~}{>>comentari<<} {==sis==}.\n"),
            "Un dos cinc sis.",
        )

    def test_una_marca_no_passa_d_un_paragraf_a_un_altre(self):
        self.assertEqual(self.cos("U {++a.\n\nb++} dos.\n", paragrafs=comp.PARAGRAFS_MARKDOWN),
                         "U {++a.\n\nb++} dos.")

    def test_notes_i_comentaris(self):
        self.assertEqual(self.cos("Un %%nota%% dos.\n<!-- tot sol -->\nTres <!-- x --> quatre.\n"),
                         "Un dos.\n\nTres quatre.")

    def test_el_codi_no_es_toca(self):
        text = "Un `[[a]] {++b++}` dos.\n```\n### no\n[[c]]\n%%d%%\n```\nTres.\n"
        self.assertEqual(self.cos(text), "Un `[[a]] {++b++}` dos.\n\n```\n### no\n[[c]]\n%%d%%\n```\n\nTres.")

    def test_cada_linia_un_paragraf(self):
        self.assertEqual(self.cos("U.\nDos.\n\n\n\nTres.\n"), "U.\n\nDos.\n\nTres.")

    def test_llistes_taules_i_cites(self):
        text = "Llista:\n- a\n- b\n  continua\n| x | y |\n|---|---|\n> u\n> dos\n"
        self.assertEqual(
            self.cos(text, paragrafs=comp.PARAGRAFS_LINIA),
            "Llista:\n\n- a\n- b\n  continua\n\n| x | y |\n|---|---|\n\n> u\n>\n> dos",
        )

    def test_markdown_deixa_les_linies(self):
        self.assertEqual(self.cos("u\ndos.\n", paragrafs=comp.PARAGRAFS_MARKDOWN), "u\ndos.")

    def test_automatic(self):
        # Paràgrafs tallats a mitja frase: Markdown estricte.
        self.assertEqual(self.cos("Una frase\nque continua.\n\nUna altra\nque també.\n"),
                         "Una frase\nque continua.\n\nUna altra\nque també.")
        # Una línia per paràgraf: l'estil de l'editor.
        self.assertEqual(self.cos("Una frase.\nUna altra.\n— Diu.\n"), "Una frase.\n\nUna altra.\n\n— Diu.")

    def test_conserva_el_salt_dur(self):
        self.assertEqual(self.cos("vers u  \nvers dos\n", paragrafs=comp.PARAGRAFS_MARKDOWN), "vers u  \nvers dos")

    def test_salts_de_windows(self):
        self.assertEqual(self.cos("---\r\ntitol: X\r\n---\r\nU.\r\nDos.\r\n"), "U.\n\nDos.")

    def test_todo_i_dubtes(self):
        p = self.capitols("U TODO.\nDos [?] tres.\n%%TODO no%%\n```\nTODO sí\n```\n")
        r = comp.compila(p)
        self.assertEqual([(a.tipus, a.linia) for a in r.avisos], [("todo", 1), ("todo", 5), ("dubte", 2)])
        self.assertIn("U TODO.", r.text)
        self.assertIn("Dos [?] tres.", r.text)
        self.assertEqual(r.compte("todo"), 2)


class Projecte_(AmbProjecte):
    def test_capcalera_de_pandoc(self):
        r = comp.compila(self.capitols("U.\n", "Dos.\n"))
        self.assertEqual(
            r.text,
            '---\ntitle: "El llibre: primera part"\nauthor: "Anna"\nlang: "ca"\n---\n\n'
            "# c1\n\nU.\n\n# c2\n\nDos.\n",
        )
        self.assertEqual(r.capitols, 2)

    def test_subtitol(self):
        (self.arrel / "projecte.md").write_text("---\ntitol: El llibre\nsubtitol: Novel·la\n---\n", encoding="utf-8", newline="\n")
        r = comp.compila(self.capitols("U.\n"))
        self.assertTrue(r.text.startswith('---\ntitle: "El llibre"\nsubtitle: "Novel·la"\n---\n'))

    def test_notes_al_peu_numerades_per_a_tot_el_llibre(self):
        p = self.capitols("A[^1].\n\n[^1]: u\n", "B[^1] C[^x] `[^1]`.\n\n[^1]: dos\n[^x]: tres\n")
        text = comp.compila(p).text
        self.assertIn("A[^1].\n\n[^1]: u", text)
        self.assertIn("B[^2] C[^3] `[^1]`.\n\n[^2]: dos\n\n[^3]: tres", text)

    def test_no_toca_cap_fitxer(self):
        abans = {c: c.read_bytes() for c in FABULA_LOREM.rglob("*") if c.is_file()}
        comp.compila(Projecte.obre(FABULA_LOREM))
        self.assertEqual(abans, {c: c.read_bytes() for c in FABULA_LOREM.rglob("*") if c.is_file()})

    def test_fabula_lorem(self):
        r = comp.compila(Projecte.obre(FABULA_LOREM))
        self.assertNotIn("[[", r.text.replace("[[Això no és un enllaç]]", "").replace("`[[tampoc]]`", ""))
        self.assertNotIn("<!--", r.text)
        self.assertNotIn("%%", r.text)
        self.assertNotIn("{++", r.text)
        self.assertIn("### això no és una escena", r.text)  # dins del codi
        self.assertIn("aliquam.", r.text)
        self.assertNotIn("aliqua~>", r.text)

    def test_exporta_markdown(self):
        r = comp.compila(self.capitols("U.\n"))
        desti = comp.exporta(r, self.tmp / "sortida.md")
        self.assertEqual(desti.read_text(encoding="utf-8"), r.text)
        comp.exporta(r, desti)  # es pot tornar a escriure
        with self.assertRaises(comp.ErrorExportacio):
            comp.exporta(r, desti, sobreescriu=False)
        with self.assertRaises(comp.ErrorExportacio):
            comp.exporta(r, self.tmp / "sortida.xyz")

    @unittest.skipIf(comp.pandoc() is None, "pandoc no hi és")
    def test_exporta_amb_pandoc(self):
        r = comp.compila(Projecte.obre(FABULA_LOREM))
        for ext in ("docx", "odt", "epub", "html"):
            desti = comp.exporta(r, self.tmp / f"sortida.{ext}")
            self.assertGreater(desti.stat().st_size, 0)
        html = (self.tmp / "sortida.html").read_text(encoding="utf-8")
        self.assertIn("<hr", html)  # el separador d'escenes
        self.assertIn('lang="ca"', html)

    def test_estil_de_les_taules_amb_typst(self):
        """Un sol document amb Typst: pandoc rep l'estil fix de les taules; amb un altre motor, no."""
        r = comp.compila_document(Projecte.obre(FABULA_LOREM).capitols[0])
        rebut = []

        def run(ordre, **_):
            estil = ordre[ordre.index("--include-in-header") + 1] if "--include-in-header" in ordre else None
            rebut.append((ordre[ordre.index("--pdf-engine") + 1],
                          Path(estil).read_text(encoding="utf-8") if estil else None))
            return mock.Mock(returncode=0, stderr=b"")

        with mock.patch.object(comp, "pandoc", return_value="pandoc"), \
                mock.patch.object(comp.subprocess, "run", run):
            comp.exporta(r, self.tmp / "a.pdf", motor="/opt/noto/typst/typst")
            comp.exporta(r, self.tmp / "b.pdf", motor="lualatex")
        self.assertEqual(rebut[0], ("/opt/noto/typst/typst", comp.ESTIL_TAULES_TYPST))
        self.assertEqual(rebut[1], ("lualatex", None))

    def test_aspecte_del_pdf(self):
        """El manuscrit porta l'aspecte triat i les paraules; un sol document, cap (l'estil senzill)."""
        p = Projecte.obre(FABULA_LOREM)
        r = comp.compila(p, comp.Opcions(pdf=comp.PDF_LLIBRE_A5))
        self.assertEqual(r.pdf, comp.PDF_LLIBRE_A5)
        self.assertGreater(r.paraules, 50)
        self.assertIsNone(comp.compila_document(p.capitols[0]).pdf)
        tmp = Path(self.tmp)
        llibre = comp._opcions_typst(r, tmp)
        self.assertEqual(llibre[:2], ["--template", str(comp._PLANTILLES_TYPST / "llibre.typst")])
        self.assertIn("format-pagina=a5", llibre)
        enviar = comp._opcions_typst(replace(r, pdf=comp.PDF_ENVIAR, paraules=84_321), tmp)
        self.assertEqual(enviar[1], str(comp._PLANTILLES_TYPST / "enviar.typst"))
        self.assertIn("paraules=84.000", enviar)
        senzill = comp._opcions_typst(replace(r, pdf=None), tmp)
        self.assertEqual(senzill[0], "--include-in-header")
        for plantilla in ("llibre.typst", "enviar.typst"):
            self.assertTrue((comp._PLANTILLES_TYPST / plantilla).is_file())
        self.assertEqual([comp._paraules_rodones(n) for n in (0, 37, 1_249, 9_960, 123_456)],
                         ["0", "100", "1.200", "10.000", "123.000"])
        self.assertEqual(comp.perfil_de_dict({"pdf": "rar"})[1].pdf, comp.PDF_LLIBRE_15X23)
        self.assertEqual(comp.perfil_de_dict({"pdf": comp.PDF_ENVIAR})[1].pdf, comp.PDF_ENVIAR)

    @unittest.skipIf(comp.pandoc() is None or comp.typst() is None, "cal pandoc i Typst")
    def test_pdf_amb_typst(self):
        """Els quatre aspectes i l'estil senzill, de debò."""
        p = Projecte.obre(FABULA_LOREM)
        for pdf in comp.PDFS:
            desti = comp.exporta(comp.compila(p, comp.Opcions(pdf=pdf, salt_de_pagina=True)),
                                 self.tmp / f"{pdf}.pdf")
            self.assertTrue(desti.read_bytes().startswith(b"%PDF"), pdf)
        desti = comp.exporta(comp.compila_document(p.capitols[0]), self.tmp / "document.pdf")
        self.assertTrue(desti.read_bytes().startswith(b"%PDF"))

    def test_epub(self):
        """El full d'estil sempre; el manuscrit, també la coberta del projecte i un identificador
        que no canvia; un sol document, ni coberta ni identificador."""
        import shutil
        arrel = self.tmp / "copia-epub"
        shutil.copytree(FABULA_LOREM, arrel)
        p = Projecte.obre(arrel)
        r = comp.compila(p)
        with mock.patch.object(comp, "typst", return_value=None):
            sense = comp._opcions_epub(r, self.tmp)
            self.assertEqual(sense[:4], ["--css", str(comp.ESTIL_EPUB), "--toc-depth", "1"])
            self.assertNotIn("--epub-cover-image", sense)  # ni imatge ni Typst
            (arrel / "coberta.png").write_bytes(b"png")
            amb = comp._opcions_epub(r, self.tmp)
        self.assertEqual(amb[amb.index("--epub-cover-image") + 1], str(arrel / "coberta.png"))
        ident = amb[amb.index("--metadata") + 1]
        self.assertTrue(ident.startswith("identifier=urn:uuid:"))
        self.assertEqual(ident, comp._opcions_epub(comp.compila(Projecte.obre(arrel)), self.tmp)[5])
        triada = self.tmp / "portada.gif"
        triada.write_bytes(b"gif")
        with mock.patch.object(comp, "typst", return_value=None):
            self.assertEqual(comp.coberta_epub(p, self.tmp, triada), triada)
            self.assertEqual(comp.coberta_epub(p, self.tmp, self.tmp / "no.png"), arrel / "coberta.png")
            webp = self.tmp / "portada.webp"
            webp.write_bytes(b"webp")
            self.assertEqual(comp.coberta_epub(p, self.tmp, webp), arrel / "coberta.png")  # la fa PNG la interfície
        document = comp._opcions_epub(comp.compila_document(p.capitols[0], projecte=p), self.tmp)
        self.assertEqual(document, ["--css", str(comp.ESTIL_EPUB), "--toc-depth", "1"])
        self.assertTrue(comp.ESTIL_EPUB.is_file())

    @unittest.skipIf(comp.typst() is None, "cal Typst")
    def test_coberta_tipografica(self):
        p = Projecte.obre(FABULA_LOREM)
        coberta = comp.coberta_epub(p, self.tmp)
        self.assertEqual(coberta.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    @unittest.skipIf(comp.pandoc() is None, "pandoc no hi és")
    def test_epub_amb_pandoc(self):
        import zipfile
        p = Projecte.obre(FABULA_LOREM)
        with mock.patch.object(comp, "typst", return_value=None):
            desti = comp.exporta(comp.compila(p), self.tmp / "llibre.epub")
        with zipfile.ZipFile(desti) as z:
            noms = z.namelist()
            css = next(z.read(n) for n in noms if n.endswith(".css")).decode("utf-8")
            opf = next(z.read(n) for n in noms if n.endswith(".opf")).decode("utf-8")
        self.assertIn("text-indent: 1.3em", css)
        self.assertIn(comp.identificador_epub(p), opf)

    def test_motor_pdf(self):
        self.assertEqual(comp.motor_pdf(lambda m: None), None)
        self.assertEqual(comp.motor_pdf(lambda m: m if m in ("pdflatex", "typst") else None), "typst")
        self.assertEqual(comp.motor_pdf(lambda m: m if m in ("pdflatex", "tectonic") else None), "pdflatex")
        self.assertEqual(comp.motor_pdf(lambda m: m if m in ("xelatex", "pdflatex") else None), "xelatex")

    @unittest.skipIf(comp.pandoc() is None, "pandoc no hi és")
    def test_pdf_sense_motor(self):
        """Sense motor de PDF, pandoc fa HTML i `pdf_de_html` el desa; sense aquesta funció, no es pot."""
        r = comp.compila(Projecte.obre(FABULA_LOREM), comp.Opcions(salt_de_pagina=True))
        with self.assertRaises(comp.ErrorExportacio):
            comp.exporta(r, self.tmp / "sortida.pdf", motor=None)
        rebut = {}

        def pdf_de_html(html, desti):
            rebut["html"] = html
            Path(desti).write_bytes(b"%PDF")

        desti = comp.exporta(r, self.tmp / "sortida.pdf", motor=None, pdf_de_html=pdf_de_html)
        self.assertEqual(desti.read_bytes(), b"%PDF")
        self.assertIn('<h1 class="title">Lorem ipsum</h1>', rebut["html"])
        self.assertIn('lang="ca"', rebut["html"])
        self.assertIn("page-break-before: always", rebut["html"])
        self.assertNotIn("<style", rebut["html"])

    def test_linia_d_ordres_coberta(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["compila", str(FABULA_LOREM), "-o", str(self.tmp / "l.md"),
                                       "--coberta", str(self.tmp / "no.jpg")]), 2)
        self.assertIn("--coberta", err.getvalue())

    def test_linia_d_ordres(self):
        self.capitols("U TODO.\n")
        desti = self.tmp / "sortida.md"
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["compila", str(self.arrel), "-o", str(desti), "--escenes", "titols"]), 0)
            self.assertEqual(cli.main(["compila", str(self.tmp / "no")]), 2)
        self.assertIn("# c1\n\nU TODO.", desti.read_text(encoding="utf-8"))
        self.assertIn("manuscrit/10-c1.md:1: TODO: U TODO.", err.getvalue())


    def test_tria_capitols(self):
        p = self.capitols("U.\n", "Dos.\n", "Tres.\n", "Quatre.\n")
        noms = lambda cs: [c.cami.stem for c in cs]  # noqa: E731
        self.assertEqual(noms(comp.tria_capitols(p.capitols, "3,1-2")), ["10-c1", "20-c2", "30-c3"])
        self.assertEqual(noms(comp.tria_capitols(p.capitols, "3-")), ["30-c3", "40-c4"])
        self.assertEqual(noms(comp.tria_capitols(p.capitols, " 2 , 2")), ["20-c2"])
        for dolent in ("", "0", "5", "3-2", "a"):
            with self.assertRaises(ValueError):
                comp.tria_capitols(p.capitols, dolent)
        r = comp.compila(p, comp.Opcions(), comp.tria_capitols(p.capitols, "2,4"))
        self.assertEqual(r.capitols, 2)
        self.assertNotIn("U.", r.text)
        self.assertIn("Dos.", r.text)
        err = io.StringIO()
        desti = self.tmp / "dos.md"
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["compila", str(self.arrel), "-o", str(desti), "--capitols", "2"]), 0)
            self.assertEqual(cli.main(["compila", str(self.arrel), "--capitols", "9"]), 2)
            self.assertEqual(cli.main(["compila", str(self.arrel), "-o", str(self.tmp / "salt.md"),
                                       "--salt-de-pagina"]), 0)
        self.assertEqual((self.tmp / "salt.md").read_text(encoding="utf-8").count(comp.SALT_DE_PAGINA), 3)
        self.assertNotIn("Tres.", desti.read_text(encoding="utf-8"))

    def test_salt_de_pagina_entre_capitols(self):
        p = self.capitols("U.\n", "Dos.\n", "Tres.\n")
        r = comp.compila(p, comp.Opcions(salt_de_pagina=True))
        self.assertTrue(r.salts_de_pagina)
        self.assertEqual(r.text.count(comp.SALT_DE_PAGINA), 2)  # entre capítols, no abans del primer
        self.assertLess(r.text.index("U."), r.text.index(comp.SALT_DE_PAGINA))
        self.assertFalse(comp.compila(p).salts_de_pagina)
        self.assertNotIn("openxml", comp.compila(p).text)
        un = comp.compila(p, comp.Opcions(salt_de_pagina=True), p.capitols[:1])
        self.assertFalse(un.salts_de_pagina)  # un sol capítol: cap salt

    @unittest.skipIf(comp.pandoc() is None, "pandoc no hi és")
    def test_salt_de_pagina_amb_pandoc(self):
        import zipfile
        r = comp.compila(self.capitols("U.\n", "Dos.\n"), comp.Opcions(salt_de_pagina=True))
        docx = comp.exporta(r, self.tmp / "s.docx")
        with zipfile.ZipFile(docx) as z:
            self.assertEqual(z.read("word/document.xml").decode("utf-8").count('w:type="page"'), 1)
        odt = comp.exporta(r, self.tmp / "s.odt")
        with zipfile.ZipFile(odt) as z:
            self.assertEqual(z.namelist()[0], "mimetype")
            self.assertIn('text:style-name="Pagebreak"', z.read("content.xml").decode("utf-8"))
            self.assertIn('style:name="Pagebreak"', z.read("styles.xml").decode("utf-8"))
            self.assertIn('fo:break-after="page"', z.read("styles.xml").decode("utf-8"))
        html = comp.exporta(r, self.tmp / "s.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("break-before: page"), 1)
        self.assertNotIn("w:br", html)  # els blocs dels altres formats no hi surten
        self.assertNotIn("newpage", html)


class PandocDelPaquet(unittest.TestCase):
    """El paquet de Windows porta pandoc a `pandoc/`, al costat de l'executable."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self._originals = (getattr(sys, "frozen", None), sys.executable)

    def tearDown(self):
        frozen, sys.executable = self._originals
        if frozen is None:
            del sys.frozen
        else:
            sys.frozen = frozen
        self._tmp.cleanup()

    def test_el_del_paquet_te_prioritat(self):
        propi = self.dir / "pandoc" / ("pandoc.exe" if os.name == "nt" else "pandoc")
        propi.parent.mkdir()
        propi.write_bytes(b"")
        sys.frozen, sys.executable = True, str(self.dir / "noto.exe")
        self.assertEqual(comp.pandoc(), str(propi))

    def test_sense_el_del_paquet_el_del_sistema(self):
        sys.frozen, sys.executable = True, str(self.dir / "noto.exe")
        import shutil
        self.assertEqual(comp.pandoc(), shutil.which("pandoc"))

    def test_typst_del_paquet(self):
        """Typst, a `typst/`: al costat de l'executable (Windows) o del codi (`.deb`)."""
        propi = self.dir / "typst" / ("typst.exe" if os.name == "nt" else "typst")
        propi.parent.mkdir()
        propi.write_bytes(b"")
        sys.frozen, sys.executable = True, str(self.dir / "noto.exe")
        # A Windows, el temporal pot ser un nom curt (RUNNER~1): es compara el fitxer, no el text.
        self.assertTrue(os.path.samefile(comp.typst(), propi))
        self.assertTrue(os.path.samefile(comp.motor_pdf(), propi))
        sys.frozen = False
        with mock.patch.object(comp, "__file__", str(self.dir / "noto" / "nucli" / "compilacio.py")):
            self.assertTrue(os.path.samefile(comp.typst(), propi))


if __name__ == "__main__":
    unittest.main()


class Document(AmbProjecte):
    def test_un_capitol_amb_el_titol_a_les_metadades(self):
        p = self.capitols("---\ntitol: El pou\n---\n\n# El pou\n\nText[^a].\n\n[^a]: Nota.\n", "Un altre.\n")
        r = comp.compila_document(p.capitols[0], comp.Opcions(), p)
        self.assertEqual(r.text, '---\ntitle: "El pou"\nauthor: "Anna"\nlang: "ca"\n---\n\nText[^1].\n\n[^1]: Nota.\n')

    def test_una_fitxa(self):
        p = self.capitols("Text.\n")
        (self.arrel / "llocs").mkdir()
        (self.arrel / "llocs" / "mas.md").write_text(
            "---\ntitol: El mas\n---\nVa ser de l'[[Anna Puig|Anna]].%% x %%\n![[foto.png]]\n",
            encoding="utf-8", newline="\n")
        p = Projecte.obre(self.arrel)
        mas = next(f for f in p.fitxes if f.cami.name == "mas.md")
        r = comp.compila_document(mas, comp.Opcions(), p)
        self.assertEqual(r.text, '---\ntitle: "El mas"\nauthor: "Anna"\nlang: "ca"\n---\n\n'
                                 "Va ser de l'Anna.\n\n(imatge: foto.png)\n")



class PerRevisar(AmbProjecte):
    TEXT = "Un {++dos++} {~~tres~>quatre~~}{>>per què?<<} %%nota TODO%% cinc.\n<!-- x -->\n"

    def test_per_defecte_es_treuen(self):
        self.assertEqual(self.cos(self.TEXT), "Un dos quatre cinc.")

    def test_es_conserven(self):
        self.assertEqual(self.cos(self.TEXT, conserva_marques=True),
                         "Un {++dos++} {~~tres~>quatre~~}{>>per què?<<} cinc.")
        self.assertEqual(self.cos(self.TEXT, conserva_notes=True), "Un dos quatre %%nota TODO%% cinc.")
        p = self.capitols(self.TEXT)
        r = comp.compila(p, comp.Opcions(conserva_marques=True, conserva_notes=True))
        self.assertTrue(r.marques)
        self.assertEqual(r.compte("todo"), 0)  # el de la nota, no

    def test_en_una_fitxa(self):
        p = self.capitols("Text.\n")
        (self.arrel / "llocs").mkdir()
        (self.arrel / "llocs" / "mas.md").write_text("---\ntitol: El mas\n---\nUn {++a++} %%b%%.\n",
                                                     encoding="utf-8", newline="\n")
        mas = next(f for f in Projecte.obre(self.arrel).fitxes if f.cami.name == "mas.md")
        r = comp.compila_document(mas, comp.Opcions(conserva_marques=True, conserva_notes=True), p)
        self.assertTrue(r.text.endswith("Un {++a++} %%b%%.\n"))
        self.assertTrue(r.marques)

    @unittest.skipIf(comp.pandoc() is None, "pandoc no hi és")
    def test_pandoc_no_les_ratlla(self):
        p = self.capitols("Un {~~a~>b~~} i ~~c~~.\n")
        r = comp.compila(p, comp.Opcions(conserva_marques=True))
        html = comp.exporta(r, self.tmp / "s.html").read_text(encoding="utf-8")
        self.assertIn("{~~a~&gt;b~~}", html)
        self.assertNotIn("<del>", html)

    def test_linia_d_ordres(self):
        self.capitols(self.TEXT)
        sortida = io.StringIO()
        with contextlib.redirect_stdout(sortida), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["compila", str(self.arrel), "--conserva-marques", "--conserva-notes"]), 0)
        self.assertIn("{++dos++}", sortida.getvalue())
        self.assertIn("%%nota TODO%%", sortida.getvalue())


class Perfils(unittest.TestCase):
    def test_anada_i_tornada(self):
        o = comp.Opcions(escenes=comp.ESCENES_TITOLS, salt_de_pagina=True, conserva_notes=True)
        dades = comp.perfil_a_dict("docx", o)
        self.assertEqual(comp.perfil_de_dict(dades), ("docx", o))
        text = comp.escriu_perfils({"Editorial": dades})
        self.assertEqual(comp.llegeix_perfils(text), {"Editorial": dades})

    def test_el_que_falta_o_no_s_enten(self):
        self.assertEqual(comp.perfil_de_dict({"format": "docx", "escenes": "cap", "salt_de_pagina": "si"}),
                         ("docx", comp.Opcions()))
        self.assertEqual(comp.perfil_de_dict({"format": "docx"}, te_pandoc=False)[0], "md")
        self.assertEqual(comp.perfil_de_dict({"format": "xyz"})[0], "md")
        self.assertEqual(comp.perfil_de_dict(None), ("md", comp.Opcions()))

    def test_ordre_i_desats_dolents(self):
        text = comp.escriu_perfils({"zeta": {}, "Alfa": {}, "beta": {}})
        self.assertEqual(list(comp.llegeix_perfils(text)), ["Alfa", "beta", "zeta"])
        for dolent in ("", "no és json", "[1, 2]", None):
            self.assertEqual(comp.llegeix_perfils(dolent), {})
        self.assertEqual(comp.llegeix_perfils('{"a": 1, " ": {}, "b": {}}'), {"b": {}})
