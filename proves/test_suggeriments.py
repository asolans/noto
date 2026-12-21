"""Suggeriments d'enllaços en escriure `[[` (`01 - Format.md`, §6 ter)."""

import unittest

from noto.nucli.suggeriments import APROXIMAT, COMENCA, CONTE, PARAULA, Context, _grup, context, filtra, suggeriment


def noms(llista):
    return [s.nom for s in llista]


class Context_(unittest.TestCase):
    def test_despres_de_doble_claudator(self):
        self.assertEqual(context("Vegeu [[Mar", 11), Context(8, 11, "Mar", False))
        self.assertEqual(context("Vegeu [[]] i", 8), Context(8, 8, "", True))
        # el que hi ha entre el cursor i `]]` també es reemplaça
        self.assertEqual(context("[[Marxa]]", 4), Context(2, 7, "Ma", True))

    def test_amb_seccio_o_text_es_canvia_nomes_el_nom(self):
        self.assertEqual(context("[[Mar|text]]", 5), Context(2, 5, "Mar", True, True))
        self.assertEqual(context("[[Mar#Títol]]", 4), Context(2, 5, "Ma", True, True))

    def test_fora_d_un_enllac(self):
        self.assertIsNone(context("Sense res", 5))
        self.assertIsNone(context("[[Mar]] i", 9))  # ja tancat
        self.assertIsNone(context("[[Mar|te", 8))  # s'escriu el text visible
        self.assertIsNone(context("[[Mar#Tí", 8))  # s'escriu la secció


class Filtra(unittest.TestCase):
    def setUp(self):
        self.c = [
            suggeriment("Amargura", "Llocs", ("p", "a")),
            suggeriment("Maria", "Personatges", ("p", "m")),
            suggeriment("Josep Maria", "Personatges", ("p", "j")),
            suggeriment("Marc", "Fonts", ("v", "Fonts/Marc.md")),
            suggeriment("Capítol 10", "Manuscrit", ("p", "c10")),
            suggeriment("Capítol 2", "Manuscrit", ("p", "c2")),
            suggeriment("La Mari", "Personatges", ("p", "m"), alies_de="Maria"),
        ]

    def test_grups(self):
        self.assertEqual(_grup("maria", "mar"), COMENCA)
        self.assertEqual(_grup("josep maria", "mar"), PARAULA)
        self.assertEqual(_grup("amargura", "mar"), CONTE)
        self.assertEqual(_grup("josep maria", "jmr"), APROXIMAT)
        self.assertIsNone(_grup("maria", "x"))

    def test_sense_text_primer_els_recents_i_despres_alfabetic(self):
        recents = [("p", "j"), ("v", "no-hi-es"), ("p", "a"), ("p", "j")]
        self.assertEqual(noms(filtra(self.c, "", recents)),
                         ["Josep Maria", "Amargura", "Capítol 2", "Capítol 10", "Marc", "Maria"])  # sense àlies

    def test_amb_text_per_grups_i_alfabetic_dins_de_cada_grup(self):
        self.assertEqual(noms(filtra(self.c, "mar", [("p", "a")])),
                         ["Marc", "Maria", "Josep Maria", "La Mari", "Amargura"])

    def test_sense_majuscules_ni_accents(self):
        self.assertEqual(noms(filtra(self.c, "CAPITOL 1")), ["Capítol 10"])

    def test_amb_la_carpeta(self):
        self.assertEqual(noms(filtra(self.c, "fonts/ma")), ["Marc"])

    def test_maxim(self):
        self.assertEqual(len(filtra(self.c, "", maxim=2)), 2)


if __name__ == "__main__":
    unittest.main()
