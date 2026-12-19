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
        self.assertIn('<h1><a name="d0-t0"></a>U</h1>', llibre.html)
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


class EnllacosIIndex(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_ancores_i_enllacos_interns(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", [
            '<p>Text<sup><a href="cap2.xhtml#n1" id="r1">1</a></sup> <a href="#final">avall</a></p>'
            '<p id="final">Fi</p>',
            '<p id="n1"><a href="cap1.xhtml#r1">1</a> La nota.</p><p><a href="cap2.xhtml">inici</a></p>']))
        h = llibre.html
        self.assertIn('<div><a name="d0"></a>', h)
        self.assertIn('<div><a name="d1"></a>', h)
        self.assertIn('<a name="d0-r1"></a><a href="#d1-n1">1</a>', h)
        self.assertIn('<a href="#d0-final">avall</a>', h)
        self.assertIn('<p><a name="d0-final"></a>Fi</p>', h)
        self.assertIn('<a href="#d0-r1">1</a>', h)
        self.assertIn('<a href="#d1">inici</a>', h)

    def test_enllacos_de_fora_si_i_altres_no(self):
        h = epub.neteja('<p><a href="https://x.cat/?a=1&amp;b=2">web</a> <a href="javascript:x()">js</a> '
                        '<a href="altre.xhtml">fora</a> <a href="mailto:a@b.cat">c</a></p>', "OEBPS", [])
        self.assertEqual(h, '<p><a href="https://x.cat/?a=1&amp;b=2">web</a> js fora '
                            '<a href="mailto:a@b.cat">c</a></p>')

    def test_id_amb_caracters_estranys(self):
        self.assertEqual(epub.neteja('<p id="a b&quot;c">x</p>', "", [], "d2"),
                         '<p><a name="d2-a_b_c"></a>x</p>')

    def test_index_del_nav(self):
        nav = ('<nav epub:type="landmarks"><ol><li><a href="cap2.xhtml">No</a></li></ol></nav>'
               '<nav epub:type="toc"><ol><li><a href="cap1.xhtml">U</a><ol>'
               '<li><a href="cap1.xhtml#s1">  U.1 \n bis </a></li></ol></li>'
               '<li><a href="cap2.xhtml">Dos</a></li><li><a href="fora.xhtml">Fora</a></li>'
               '<li><span>Sense enllaç</span></li></ol></nav>')
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ['<h1>U</h1><p id="s1">x</p>', "<p>y</p>"], nav=nav))
        self.assertEqual(llibre.index, [epub.Entrada("U", 0, "d0"), epub.Entrada("U.1 bis", 1, "d0-s1"),
                                        epub.Entrada("Dos", 0, "d1")])

    def test_index_del_ncx(self):
        ncx = ('<navPoint id="a"><navLabel><text>U</text></navLabel><content src="cap1.xhtml"/>'
               '<navPoint id="b"><navLabel><text>U.1</text></navLabel><content src="cap1.xhtml#s1"/></navPoint>'
               '</navPoint><navPoint id="c"><navLabel><text>Dos</text></navLabel><content src="cap2.xhtml"/>'
               '</navPoint>')
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ['<p id="s1">x</p>', "<p>y</p>"], ncx=ncx))
        self.assertEqual(llibre.index, [epub.Entrada("U", 0, "d0"), epub.Entrada("U.1", 1, "d0-s1"),
                                        epub.Entrada("Dos", 0, "d1")])

    def test_sense_index_els_titols(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ["<h1>Primer <em>capítol</em></h1><h3>No</h3>",
                                                             "<h2>Segon</h2><h1></h1>"]))
        self.assertEqual(llibre.index, [epub.Entrada("Primer capítol", 0, "d0-t0"), epub.Entrada("Segon", 1, "d1-t0")])
        self.assertIn('<h2><a name="d1-t0"></a>Segon</h2>', llibre.html)


class Codificacio(unittest.TestCase):
    def test_utf8_amb_bom(self):
        self.assertEqual(epub._text("﻿à".encode("utf-8")), "à")

    def test_declarada(self):
        self.assertEqual(epub._text('<?xml version="1.0" encoding="iso-8859-1"?>à'.encode("latin-1"))[-1], "à")


if __name__ == "__main__":
    unittest.main()


class PaginaHtml(unittest.TestCase):
    """Una pàgina HTML, com un llibre d'un sol document."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def pagina(self, cos: str, nom: str = "pagina.html", cap: str = "") -> Path:
        cami = self.tmp / nom
        cami.write_text(f"<!DOCTYPE html><html><head><title>Títol</title>{cap}"
                        "<style>p {color: red}</style><script>alert(1)</script></head>"
                        f"<body>{cos}</body></html>", encoding="utf-8", newline="\n")
        return cami

    def test_nomes_l_estructura(self):
        llibre = epub.obre_html(self.pagina('<h1 class="x">Hola</h1><p style="color:red">Un <b>dos</b></p>'))
        self.assertIn('<a name="d0"></a>', llibre.html)
        self.assertIn("<p>Un <b>dos</b></p>", llibre.html)
        for fora in ("Títol", "color", "alert"):
            self.assertNotIn(fora, llibre.html)
        self.assertEqual(llibre.index, [epub.Entrada("Hola", 0, "d0-t0")])

    def test_enllacos_interns_amb_id_i_amb_name(self):
        llibre = epub.obre_html(self.pagina(
            '<p><a href="#n1">1</a> <a href="pagina.html#n2">2</a> <a href="altra.html">3</a> '
            '<a href="https://exemple.cat/">web</a></p><p id="n1">U</p><p><a name="n2"></a>Dos</p>'))
        self.assertIn('<a href="#d0-n1">1</a>', llibre.html)
        self.assertIn('<a href="#d0-n2">2</a>', llibre.html)
        self.assertNotIn("altra.html", llibre.html)  # a un altre fitxer: només el text
        self.assertIn('<a href="https://exemple.cat/">web</a>', llibre.html)
        self.assertIn('<a name="d0-n1"></a>', llibre.html)
        self.assertIn('<a name="d0-n2"></a>', llibre.html)

    def test_imatges_del_costat_i_de_dins(self):
        (self.tmp / "img").mkdir()
        (self.tmp / "img/foto u.png").write_bytes(b"PNG")
        llibre = epub.obre_html(self.pagina(
            '<p><img src="img/foto%20u.png"/><img src="data:image/png;base64,UE5H"/>'
            '<img src="https://exemple.cat/a.png"/><img src="img/no.png"/></p>'))
        self.assertEqual(llibre.imatges, ["img/foto u.png", "data:image/png;base64,UE5H",
                                          "https://exemple.cat/a.png", "img/no.png"])
        self.assertEqual(llibre.imatge(0), b"PNG")
        self.assertEqual(llibre.imatge(1), b"PNG")
        self.assertIsNone(llibre.imatge(3))

    def test_imatges_de_la_xarxa_s_apunten_pero_no_es_llegeixen(self):
        llibre = epub.obre_html(self.pagina(
            '<p><img src="https://exemple.cat/a.png"/><img src="//cdn.exemple.cat/b.png"/>'
            '<img src="data:image/gif;base64,R0lG" data-src="HTTPS://exemple.cat/c.png"/></p>'))
        self.assertEqual(llibre.imatges, ["https://exemple.cat/a.png", "https://cdn.exemple.cat/b.png",
                                          "https://exemple.cat/c.png"])
        self.assertIsNone(llibre.imatge(0))  # la llegeix la interfície, si les imatges es veuen
        self.assertTrue(epub.es_de_la_xarxa(llibre.imatges[2]))

    def test_en_un_epub_les_de_la_xarxa_no(self):
        llibre = epub.obre(escriu_epub(self.tmp / "l.epub", ['<p><img src="https://exemple.cat/a.png"/></p>']))
        self.assertEqual(llibre.imatges, [])

    def test_codificacio_declarada(self):
        cami = self.tmp / "vella.htm"
        cami.write_bytes('<html><head><meta charset="windows-1252"></head><body><p>Caràcter</p></body></html>'
                         .encode("cp1252"))
        self.assertIn("Caràcter", epub.obre_html(cami).html)

    def test_no_hi_es(self):
        with self.assertRaises(epub.NoEsPotLlegir):
            epub.obre_html(self.tmp / "no.html")
