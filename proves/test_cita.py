"""Cita a la nota des d'un PDF (`01 - Format.md`, §19)."""

import unittest

from noto.nucli import cita


class Cita(unittest.TestCase):
    def test_paragrafs(self):
        self.assertEqual(cita.paragrafs("Primera  linia\nsegona\n\nAltre\n"), ["Primera linia segona", "Altre"])
        self.assertEqual(cita.paragrafs("\n \n"), [])

    def test_referencia(self):
        self.assertEqual(cita.referencia("Fonts/Llibre.pdf", "Llibre", 63, "47"),
                         "[[Fonts/Llibre.pdf#page=63|Llibre, p. 47]]")
        self.assertEqual(cita.referencia("Llibre.pdf", "Llibre", 2, "2", "3"), "[[Llibre.pdf#page=2|Llibre, p. 2-3]]")
        self.assertEqual(cita.referencia("Llibre.pdf", "Llibre", 2, "xii", "xii"), "[[Llibre.pdf#page=2|Llibre, p. xii]]")

    def test_referencia_llibre(self):
        self.assertEqual(cita.referencia_llibre("Fonts/Llibre.epub", "Llibre", "Capítol III"),
                         "[[Fonts/Llibre.epub#Capítol III|Llibre, «Capítol III»]]")
        self.assertEqual(cita.referencia_llibre("L.epub", "L", "1: El [port] | 2"), "[[L.epub#1 El port 2|L, «1 El port 2»]]")
        self.assertEqual(cita.referencia_llibre("L.epub", "L", None), "[[L.epub|L]]")
        self.assertEqual(cita.referencia_llibre("L.epub", "L", " # "), "[[L.epub|L]]")

    def test_bloc(self):
        self.assertEqual(cita.bloc("Un\ndos\n\nTres", "[[r]]"), "> Un dos\n>\n> Tres\n>\n> — [[r]]")
        self.assertEqual(cita.bloc("  \n", "[[r]]"), "")

    def test_insercio(self):
        def posa(text, pos):
            on, nou = cita.insercio(text, pos, "C")
            return text[:on] + nou + text[on:]
        self.assertEqual(posa("", 0), "C\n")
        self.assertEqual(posa("A", 1), "A\n\nC\n")
        self.assertEqual(posa("A\n", 0), "A\n\nC\n")
        self.assertEqual(posa("Aa\n\nB", 1), "Aa\n\nC\n\nB")  # no parteix el paràgraf
        self.assertEqual(posa("A\nB", 0), "A\n\nC\n\nB")
        self.assertEqual(posa("A\n\nB", 2), "A\n\nC\n\nB")  # a la línia buida


if __name__ == "__main__":
    unittest.main()
