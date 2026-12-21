"""Suggeriments d'enllaços en escriure `[[` (`01 - Format.md`, §6 ter)."""

import unittest

from noto.nucli import seccions
from noto.nucli.suggeriments import (
    APROXIMAT, BLOC, COMENCA, CONTE, PARAULA, SECCIO, Context, _grup, context, filtra, suggeriment,
)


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
        self.assertIsNone(context("[[Mar#A#B", 9))  # niat: no
        self.assertIsNone(context("[[##Tí", 6))  # a tot arreu: no
        self.assertIsNone(context("[[^^bl", 6))

    def test_titol_i_bloc(self):
        self.assertEqual(context("[[Mar#Tí", 8), Context(6, 8, "Tí", False, False, SECCIO, "Mar"))
        self.assertEqual(context("[[#Tí]]", 5), Context(3, 5, "Tí", True, False, SECCIO, ""))
        self.assertEqual(context("[[Mar#^ab|t]]", 9), Context(7, 9, "ab", True, True, BLOC, "Mar"))
        self.assertEqual(context("[[#^]]", 4), Context(4, 4, "", True, False, BLOC, ""))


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


class TitolsIBlocs(unittest.TestCase):
    TEXT = ("---\ntitol: x\n---\n\n# Primer\n\nUn paràgraf. ^abc\n\n## Segon [nota]\n\n"
            "```\n# no\n```\n\nUna llista\nde dues línies\n^de-dues\n\n### Tercer\n")

    def test_titols(self):
        self.assertEqual([(n, t) for _p, n, t in seccions.titols(self.TEXT)],
                         [(1, "Primer"), (2, "Segon [nota]"), (3, "Tercer")])
        self.assertEqual(seccions.per_enllac("Segon [nota] | a#b"), "Segon nota a b")

    def test_blocs(self):
        blocs = seccions.blocs(self.TEXT)
        self.assertEqual([(i, t) for _p, i, t in blocs], [("abc", "Un paràgraf."), ("de-dues", "Una llista de dues línies")])
        for p, i, _t in blocs:
            self.assertEqual(seccions.posicio(self.TEXT, "^" + i), p)

    def test_en_l_ordre_del_text(self):
        c = [suggeriment("Primer", "", ("s", 1)), suggeriment("Segon", "", ("s", 2)),
             suggeriment("Tercer apartat", "", ("s", 3)), suggeriment("Apartat", "", ("s", 4))]
        self.assertEqual(noms(filtra(c, "", alfabetic=False)), ["Primer", "Segon", "Tercer apartat", "Apartat"])
        # amb text, per grups i en l'ordre del text dins de cada grup
        self.assertEqual(noms(filtra(c, "apa", alfabetic=False)), ["Apartat", "Tercer apartat"])
