"""Llibres EPUB al panell de consulta (`01 - Format.md`, §19)."""

import tempfile
import unittest
import zipfile
from pathlib import Path

from noto.nucli import epub

from .base import escriu_epub


class Obre(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_els_documents_en_l_ordre_de_lectura(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ["<h1>U</h1><p>Primer</p>", "<h1>Dos</h1><p>Segon</p>"]))
        self.assertLess(llibre.html.index("Primer"), llibre.html.index("Segon"))
        self.assertIn("<h1>U</h1>", llibre.html)
        self.assertNotIn("Cap 1", llibre.html)  # el <title> del <head>, no
        self.assertNotIn("color", llibre.html)  # ni el CSS

    def test_opf_a_l_arrel(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ["<p>Hola</p>"], opf="content.opf"))
        self.assertIn("Hola", llibre.html)

    def test_imatges_del_zip(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ['<p><img src="img/foto%20u.png" alt="Una"/></p>'],
                                       imatges={"img/foto u.png": b"PNG"}))
        self.assertEqual(llibre.imatges, ["OEBPS/img/foto u.png"])
        self.assertIn('<img src="noto-epub:0" alt="Una"/>', llibre.html)
        self.assertEqual(llibre.imatge(0), b"PNG")
        self.assertIsNone(llibre.imatge(1))

    def test_imatge_d_un_svg(self):
        cos = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
               '<image xlink:href="coberta.png"/></svg>')
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", [cos], imatges={"coberta.png": b"x"}))
        self.assertEqual(llibre.imatges, ["OEBPS/coberta.png"])

    def test_no_es_un_zip(self):
        (self.tmp / "l.epub").write_bytes(b"no")
        with self.assertRaises(epub.NoEsPotLlegir):
            epub.obre(self.tmp / "l.epub")

    def test_sense_container(self):
        with zipfile.ZipFile(self.tmp / "l.epub", "w") as z:
            z.writestr("mimetype", "application/epub+zip")
        with self.assertRaises(epub.NoEsPotLlegir):
            epub.obre(self.tmp / "l.epub")

    def test_xifrat_no_es_llegeix(self):
        with self.assertRaises(epub.NoEsPotLlegir):
            epub.obre(escriu_epub(self.tmp / "l.epub", ["<p>x</p>"], xifrats=("OEBPS/cap1.xhtml",)))

    def test_un_tipus_de_lletra_ofuscat_si(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ["<p>x</p>"], xifrats=("OEBPS/fonts/a.otf",)))
        self.assertIn("x", llibre.html)


class Neteja(unittest.TestCase):
    def neteja(self, text, imatges=None):
        return epub.neteja(text, "OEBPS", [] if imatges is None else imatges)

    def test_nomes_l_estructura(self):
        self.assertEqual(self.neteja('<p class="x" style="color:red">Un <em>dos</em> '
                                     '<span class="y">tres</span> <a href="n.xhtml#1">4</a></p>'),
                         "<p>Un <em>dos</em> tres 4</p>")

    def test_es_treu_amb_el_contingut(self):
        self.assertEqual(self.neteja("<p>a<script>alert(1)</script>b</p><style>p{}</style>"), "<p>ab</p>")

    def test_equivalents(self):
        self.assertEqual(self.neteja("<section><figcaption>Peu</figcaption><del>x</del></section>"),
                         "<div><p>Peu</p><s>x</s></div>")

    def test_tanca_el_que_queda_obert(self):
        self.assertEqual(self.neteja("<div><p>a<em>b</div>c"), "<div><p>a<em>b</em></p></div>c")

    def test_autotancats(self):
        self.assertEqual(self.neteja('<p>a<br/>b</p><p/><hr/><title/>'), "<p>a<br/>b</p><p></p><hr/>")

    def test_entitats_i_escapament(self):
        self.assertEqual(self.neteja("<p>a&amp;b &lt;c&gt; &#8212;</p>"), "<p>a&amp;b &lt;c&gt; —</p>")

    def test_atributs_de_taula(self):
        self.assertEqual(self.neteja('<table><tr><td colspan="2" width="9">x</td></tr></table>'),
                         '<table><tr><td colspan="2">x</td></tr></table>')

    def test_imatges_de_fora_no(self):
        imatges = []
        self.assertEqual(self.neteja('<img src="http://x/y.png"/><img src="data:image/png;base64,AA"/>', imatges), "")
        self.assertEqual(imatges, [])

    def test_mateixa_imatge_un_sol_cop(self):
        imatges = []
        self.neteja('<img src="../i/a.png"/><img src="../i/a.png"/>', imatges)
        self.assertEqual(imatges, ["i/a.png"])


class Codificacio(unittest.TestCase):
    def test_utf8_amb_bom(self):
        self.assertEqual(epub._text("﻿à".encode("utf-8")), "à")

    def test_declarada(self):
        self.assertEqual(epub._text('<?xml version="1.0" encoding="iso-8859-1"?>à'.encode("latin-1"))[-1], "à")


if __name__ == "__main__":
    unittest.main()
