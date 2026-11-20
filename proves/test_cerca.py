import time
import unittest

from noto.nucli.cerca import Cercador, Opcions, substitueix, troba


def trossos(text, consulta, **opcions):
    return [text[a:b] for a, b in troba(text, consulta, Opcions(**opcions))]


class Cerca(unittest.TestCase):
    def test_sense_majuscules_ni_accents_per_defecte(self):
        text = "Cafè, CAFE i cafe. Àngel i angel."
        self.assertEqual(trossos(text, "cafe"), ["Cafè", "CAFE", "cafe"])
        self.assertEqual(trossos(text, "ÀNGEL"), ["Àngel", "angel"])

    def test_distingeix(self):
        text = "Cafè, CAFE i cafe."
        self.assertEqual(trossos(text, "cafe", accents=True), ["CAFE", "cafe"])
        self.assertEqual(trossos(text, "cafe", majuscules=True), ["cafe"])
        self.assertEqual(trossos(text, "Cafe", majuscules=True), ["Cafè"])
        self.assertEqual(trossos(text, "cafè", majuscules=True, accents=True), [])

    def test_tipografia(self):
        # La tipografia automàtica ha posat ’ « » i espais no separables.
        text = "Va dir «hola» a l’Anna."
        self.assertEqual(trossos(text, "l'anna"), ["l’Anna"])
        self.assertEqual(trossos(text, '"hola"', majuscules=True, accents=True), ["«hola»"])
        self.assertEqual(trossos(text, "dir «"), ["dir «"])

    def test_paraula_sencera(self):
        text = "Ell i ella, l'ell, col·legi, cel·la"
        self.assertEqual(trossos(text, "ell", paraula=True), ["Ell", "ell"])
        self.assertEqual(trossos(text, "col", paraula=True), [])  # col·legi és una paraula
        self.assertEqual(trossos(text, "ella", paraula=True), ["ella"])
        # una coincidència que no és sencera no amaga la següent, encavalcada
        self.assertEqual(trossos("aaa a", "a", paraula=True), ["a"])

    def test_no_s_encavalquen(self):
        self.assertEqual(troba("aaaa", "aa"), [(0, 2), (2, 4)])

    def test_posicions_quan_canvia_la_llargada(self):
        # Accent combinat escrit a part (NFD, com alguns fitxers de macOS) i ß → ss.
        text = "cafè i Straße"
        self.assertEqual(trossos(text, "cafe"), ["cafè"])
        self.assertEqual(trossos(text, "strasse"), ["Straße"])
        self.assertEqual(trossos(text, "i"), ["i"])

    def test_punts_suspensius_i_lligadures(self):
        # «…» no es desfà en tres punts (les posicions es mantenen) i İ, ﬁ, ß van pel camí lent.
        from noto.nucli.cerca import plega
        self.assertIsNone(plega("Era… al pou", Opcions())[1])
        self.assertEqual(trossos("Era… al pou", "pou"), ["pou"])
        self.assertEqual(trossos("İstanbul, ﬁ", "istanbul"), ["İstanbul"])
        self.assertEqual(trossos("la ﬁ del pou", "pou"), ["pou"])

    def test_buit(self):
        self.assertEqual(troba("text", ""), [])
        self.assertEqual(troba("", "x"), [])
        self.assertEqual(troba("text", "́"), [])  # es plega en no res

    def test_substitueix(self):
        text = "Cafè i cafe"
        self.assertEqual(substitueix(text, troba(text, "cafe"), "te"), "te i te")
        self.assertEqual(substitueix(text, [], "te"), text)

    def test_llibre_gran(self):
        # P8: cercar mentre s'escriu a la barra ha de ser immediat en un llibre gran.
        text = ("La casa del pou era al capdamunt del turó, i l’Àngel hi pujava. " * 13_000)
        inici = time.perf_counter()
        c = Cercador(text)
        n = len(c.troba("angel"))
        temps = time.perf_counter() - inici
        self.assertEqual(n, 13_000)
        self.assertLess(temps, 0.5, f"{temps:.2f} s")


if __name__ == "__main__":
    unittest.main()
