import unittest

from noto.nucli.capcalera import ClauNoInterpretada, enllacos_entre_cometes, formata
from noto.nucli.document import Document


def doc(text: str) -> Document:
    return Document.de_text(text)


class Lectura(unittest.TestCase):
    def test_textos_i_cometes(self):
        c = doc('---\na: hola\nb: "x: y"\nc: \'l\'\'Anna\'\nd:\ne: "cometa \\" i \\\\"\n---\n').capcalera
        self.assertEqual(c.get("a"), "hola")
        self.assertEqual(c.get("b"), "x: y")
        self.assertEqual(c.get("c"), "l'Anna")
        self.assertEqual(c.get("d"), "")
        self.assertEqual(c.get("e"), 'cometa " i \\')

    def test_llistes(self):
        c = doc("---\na: [x, 'y, z', \"w\"]\nb:\n  - u\n  - v\nc:\n- p\nd: []\n---\n").capcalera
        self.assertEqual(c.get("a"), ["x", "y, z", "w"])
        self.assertEqual(c.get("b"), ["u", "v"])
        self.assertEqual(c.get("c"), ["p"])
        self.assertEqual(c.get("d"), [])
        self.assertEqual(doc("---\np: [l'Anna, x\"y]\n---\n").capcalera.get("p"), ["l'Anna", 'x"y'])
        self.assertEqual(c.entrada("b").estil, "bloc")
        self.assertEqual(c.entrada("a").estil, "en-linia")

    def test_enllacos_sense_cometes(self):
        """Els enllaços d'Obsidian es llegeixen encara que no portin les cometes de YAML (§2)."""
        def valor(v):
            return doc(f"---\na: {v}\n---\n").capcalera.get("a")

        dos = ["[[Breda]]", "[[Camí Espanyol]]"]
        for v in ("[[Breda]][[Camí Espanyol]]", "[[Breda]], [[Camí Espanyol]]", "[[Breda]]; [[Camí Espanyol]]",
                  "[[Breda]] [[Camí Espanyol]]  # nota", "[[[Breda]], [[Camí Espanyol]]]",
                  '["[[Breda]]", [[Camí Espanyol]]]', '"[[Breda]]", "[[Camí Espanyol]]"'):
            self.assertEqual(valor(v), dos, v)
        self.assertEqual(valor("[[Nassau, Maurits van|Maurici]]"), "[[Nassau, Maurits van|Maurici]]")
        self.assertEqual(valor("[[[Breda]]]"), ["[[Breda]]"])
        for v in ("[[A]] i [[B]]", "[[a, b], [c]]", "[[A]", "[x, [[A]]]"):
            self.assertIsNone(valor(v), v)
        c = doc("---\na:\n  - [[A]]\n  - x\nb: [[A]][[B]] # c\n---\n").capcalera
        self.assertEqual(c.get("a"), ["[[A]]", "x"])
        self.assertEqual(doc('---\na: "[[Nassau, Maurits van]]"\n---\n').capcalera.llista("a"),
                         ["[[Nassau, Maurits van]]"])
        c.posa("b", ["[[A]]"])  # en canviar-la, ja amb cometes, i el comentari es conserva
        self.assertIn('b: ["[[A]]"] # c\n', c.text())

    def test_enllacos_entre_cometes(self):
        def linia(l, *abans):
            linies = ["---\n", *(a + "\n" for a in abans), l + "\n", "---\n"]
            return enllacos_entre_cometes(linies, len(abans) + 1)

        self.assertEqual(linia("llocs: [[A]][[B]]"), 'llocs: ["[[A]]", "[[B]]"]')
        self.assertEqual(linia("font: [[A|a]]  # x"), 'font: "[[A|a]]"  # x')
        self.assertEqual(linia("  - [[A]]", "llocs:"), '  - "[[A]]"')
        for no in ('llocs: ["[[A]]"]', 'font: "[[A]]"', "rol: governador de [[A]]", "a: [x, [[A]]]", "a: b"):
            self.assertIsNone(linia(no), no)
        self.assertIsNone(linia("  - [[A]]", "text: |"))  # un text de diverses línies no es toca

    def test_comentaris(self):
        c = doc("---\n# sol\na: valor  # comentari\nb: [x]   # altre\n---\n").capcalera
        self.assertEqual(c.claus(), ["a", "b"])
        self.assertEqual(c.get("a"), "valor")
        self.assertEqual(c.get("b"), ["x"])

    def test_estructures_no_interpretades(self):
        c = doc("---\na:\n  b: c\nd: |\n  text\ne: {x: 1}\nf: [a, [b]]\ng: ok\n---\n").capcalera
        for clau in "adef":
            self.assertFalse(c.entrada(clau).interpretada, clau)
            self.assertIsNone(c.get(clau))
        self.assertEqual(c.get("g"), "ok")
        self.assertEqual(c.cru("a"), "a:\n  b: c\n")

    def test_valors_com_a_text_i_llista(self):
        c = doc("---\np: Anna, Neus\nq: [Anna, Neus]\n---\n").capcalera
        self.assertEqual(c.llista("p"), ["Anna", "Neus"])
        self.assertEqual(c.text_de("q"), "Anna, Neus")
        self.assertEqual(c.llista("res"), [])

    def test_sense_capcalera(self):
        for text in ("Text\n", "---\nsense tancar\n", "--- \na: b\n---\n", "---", ""):
            d = doc(text)
            self.assertFalse(d.capcalera.existeix, repr(text))
            self.assertEqual(d.cos, text)

    def test_tancament_amb_punts(self):
        d = doc("---\na: b\n...\ncos\n")
        self.assertEqual(d.capcalera.get("a"), "b")
        self.assertEqual(d.cos, "cos\n")


class Escriptura(unittest.TestCase):
    def test_canvia_nomes_la_linia(self):
        text = "---\n# c\nb: 1\nestat: esborrany   # nota\nz: [x, y]\nn:\n  m: 2\n---\nCos\n"
        d = doc(text)
        d.capcalera.posa("estat", "revisat")
        self.assertEqual(
            d.text(), text.replace("estat: esborrany   # nota", "estat: revisat   # nota")
        )

    def test_mateix_valor_no_canvia_res(self):
        text = "---\na:    x\nb: [ u ,v ]\n---\n"
        d = doc(text)
        d.capcalera.posa("a", "x")
        d.capcalera.posa("b", ["u", "v"])
        self.assertEqual(d.text(), text)

    def test_llista_conserva_estil(self):
        d = doc("---\na: [x]\nb:\n    - x\nc: 1\n---\n")
        d.capcalera.posa("a", ["x", "y"])
        d.capcalera.posa("b", ["x", "y: z"])
        self.assertEqual(d.text(), '---\na: [x, y]\nb:\n    - x\n    - "y: z"\nc: 1\n---\n')

    def test_afegeix_al_final(self):
        d = doc("---\na: 1\n---\nCos\n")
        d.capcalera.posa("nova", "valor")
        self.assertEqual(d.text(), "---\na: 1\nnova: valor\n---\nCos\n")

    def test_crea_capcalera(self):
        d = doc("Cos\n")
        d.capcalera.posa("id", "abc")
        self.assertEqual(d.text(), "---\nid: abc\n---\nCos\n")
        self.assertEqual(Document.de_text(d.text()).capcalera.get("id"), "abc")

    def test_crlf(self):
        d = doc("---\r\na: 1\r\n---\r\nCos\r\n")
        d.capcalera.posa("a", "2")
        d.capcalera.posa("b", ["x"])
        self.assertEqual(d.text(), "---\r\na: 2\r\nb: [x]\r\n---\r\nCos\r\n")

    def test_treu(self):
        d = doc("---\na: 1\nb:\n  - x\n  - y\nc: 3\n---\n")
        d.capcalera.treu("b")
        self.assertEqual(d.text(), "---\na: 1\nc: 3\n---\n")

    def test_no_toca_el_que_no_interpreta(self):
        d = doc("---\na:\n  b: c\n---\n")
        with self.assertRaises(ClauNoInterpretada):
            d.capcalera.posa("a", "x")

    def test_text_a_llista_i_al_reves(self):
        d = doc("---\na: x\nb:\n  - u\n---\n")
        d.capcalera.posa("a", ["x", "y"])
        d.capcalera.posa("b", "u")
        self.assertEqual(d.text(), "---\na: [x, y]\nb: u\n---\n")

    def test_cometes_quan_cal(self):
        self.assertEqual(formata("Anna"), "Anna")
        self.assertEqual(formata("L'Anna arriba."), "L'Anna arriba.")
        self.assertEqual(formata("Dolor: sit"), '"Dolor: sit"')
        self.assertEqual(formata("#no"), '"#no"')
        self.assertEqual(formata(""), '""')
        self.assertEqual(formata(" x"), '" x"')
        self.assertEqual(formata("a, b", en_llista=True), '"a, b"')
        self.assertEqual(formata('di "hola"'), 'di "hola"')
        self.assertEqual(formata('"hola"'), '"\\"hola\\""')

    def test_ida_i_tornada_dels_valors(self):
        for valor in ["x: y", "#a", " sp ", 'q"q', "a\\b", "- x", "[x]", "l'Anna", "línia\nnova"]:
            d = doc("---\na: 1\n---\n")
            d.capcalera.posa("a", valor)
            d.capcalera.posa("l", [valor, "b"])
            relegit = Document.de_text(d.text()).capcalera
            self.assertEqual(relegit.get("a"), valor, valor)
            self.assertEqual(relegit.get("l"), [valor, "b"], valor)


if __name__ == "__main__":
    unittest.main()
