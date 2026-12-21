"""Cita a la nota des d'un PDF (`01 - Format.md`, §19)."""

import unittest

from noto.nucli import cita
from noto.nucli.enllacos import pagina, troba


class Cita(unittest.TestCase):
    def test_paragrafs(self):
        self.assertEqual(cita.paragrafs("Primera  linia\nsegona\n\nAltre\n"), ["Primera linia segona", "Altre"])
        self.assertEqual(cita.paragrafs("\n \n"), [])

    def test_referencia(self):
        self.assertEqual(cita.referencia("Fonts/Llibre.pdf", "Llibre", 63, "47"),
                         "[[Fonts/Llibre.pdf#page=63|Llibre, p. 47]]")
        self.assertEqual(cita.referencia("Llibre.pdf", "Llibre", 2, "2", "3"), "[[Llibre.pdf#page=2|Llibre, p. 2-3]]")
        self.assertEqual(cita.referencia("Llibre.pdf", "Llibre", 2, "xii", "xii"), "[[Llibre.pdf#page=2|Llibre, p. xii]]")

    def test_ancora(self):
        self.assertEqual(cita.ancora("  u dos\ntres  "), ("u dos tres", ""))
        self.assertEqual(cita.ancora("1 2 3 4 5 6 7 8"), ("1 2 3 4 5 6 7 8", ""))
        self.assertEqual(cita.ancora("1 2 3 4 5 6 7 8 9"), ("1 2 3 4", "6 7 8 9"))
        self.assertIsNone(cita.ancora(" \n"))
        self.assertEqual(cita.referencia("L.pdf", "L", 3, "3", ancora=("El rei", "de Lleida")),
                         "[[L.pdf#page=3&text=El rei,de Lleida|L, p. 3]]")
        # El que l'enllaç no pot portar (i els separadors), codificat; i es torna a llegir igual.
        estrany = "a,b & c=d | [e] #f ^g 50% l’àvia"
        ref = cita.referencia("L.pdf", "L", 1, "1", ancora=(estrany, "fi"))
        self.assertEqual(ref, "[[L.pdf#page=1&text=a%2Cb %26 c%3Dd %7C %5Be%5D %23f %5Eg 50%25 l’àvia,fi|L, p. 1]]")
        trobat = troba(ref)[0]
        self.assertEqual((trobat.desti, pagina(trobat.seccio)), ("L.pdf", 0))
        self.assertEqual(cita.llegeix_ancora(trobat.seccio), (estrany, "fi"))

    def test_enllac_en_linia(self):
        self.assertEqual(cita.referencia("L.pdf", "L", 3, "3", ancora=("El rei", ""), text="vegeu"),
                         "[[L.pdf#page=3&text=El rei|vegeu]]")
        self.assertTrue(cita.es_text_d_enllac("vegeu això"))
        for text in ("", "  ", "a|b", "a]b", "[a", "a\nb", "a\u2029b"):
            self.assertFalse(cita.es_text_d_enllac(text), repr(text))
        self.assertEqual([cita.espai_davant(c) for c in ("", " ", "\n", "a", ".", "(", "«")],
                         ["", "", "", " ", " ", "", ""])

    def test_llegeix_ancora(self):
        self.assertEqual(cita.llegeix_ancora("page=3&text=El  rei"), ("El rei", ""))
        self.assertEqual(cita.llegeix_ancora("page=3&selection=1,2,3,4&text=a,b"), ("a", "b"))
        for seccio in (None, "", "page=3", "page=3&text=", "page=3&selection=1,2,3,4", "text=a"):
            self.assertIsNone(cita.llegeix_ancora(seccio), seccio)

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
