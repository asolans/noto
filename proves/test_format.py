import unittest

from noto.nucli.format import CURSIVA, NEGRETA, commuta


def aplica(linia, inici, fi, signe):
    c = commuta(linia, inici, fi, signe)
    nova = linia[:c.inici] + c.text + linia[c.fi:]
    return nova, nova[c.sel_inici:c.sel_fi]


class Format(unittest.TestCase):
    def test_posa_i_treu(self):
        casos = [
            (("un dos tres", 3, 6, NEGRETA), ("un **dos** tres", "dos")),
            (("un **dos** tres", 5, 8, NEGRETA), ("un dos tres", "dos")),  # el text, sense els **
            (("un **dos** tres", 3, 10, NEGRETA), ("un dos tres", "dos")),  # amb els ** seleccionats
            (("un dos tres", 3, 6, CURSIVA), ("un *dos* tres", "dos")),
            (("un *dos* tres", 4, 7, NEGRETA), ("un ***dos*** tres", "dos")),
            (("un ***dos*** tres", 6, 9, CURSIVA), ("un **dos** tres", "dos")),
            (("un ***dos*** tres", 6, 9, NEGRETA), ("un *dos* tres", "dos")),
            (("un **dos** tres", 5, 8, CURSIVA), ("un ***dos*** tres", "dos")),  # ** no és cursiva
            (("un dos ", 3, 7, NEGRETA), ("un **dos** ", "dos")),  # els espais, a fora
        ]
        for entrada, esperat in casos:
            self.assertEqual(aplica(*entrada), esperat, entrada)

    def test_sense_seleccio(self):
        self.assertEqual(aplica("un dos", 4, 4, CURSIVA), ("un *dos*", "dos"))  # la paraula
        self.assertEqual(aplica("l’avi diu", 2, 2, NEGRETA), ("**l’avi** diu", "l’avi"))
        nova, _sel = aplica("un ", 3, 3, NEGRETA)
        self.assertEqual(nova, "un ****")
        self.assertEqual(commuta("un ", 3, 3, NEGRETA).sel_inici, 5)  # el cursor, al mig


if __name__ == "__main__":
    unittest.main()
