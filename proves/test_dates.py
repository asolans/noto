"""Dates escrites a mà (`01 - Format.md`, §5 bis)."""

import unittest

from noto.nucli import dates


class Iso(unittest.TestCase):
    def test_formes_que_s_entenen(self):
        for text, esperat in (
                ("1657", "1657"), ("1657-10", "1657-10"), ("1657-10-01", "1657-10-01"),
                ("01-10-1657", "1657-10-01"), ("1/10/1657", "1657-10-01"), ("1.10.1657", "1657-10-01"),
                (" 01 / 10 / 1657 ", "1657-10-01"), ("10/1657", "1657-10"), ("10-1657", "1657-10"),
                ("1657/10/01", "1657-10-01"), ("1657-1-1", "1657-01-01"),
                ("1 d'octubre de 1657", "1657-10-01"), ("1r d’octubre del 1657", "1657-10-01"),
                ("1.º de octubre de 1657", "1657-10-01"), ("1 de Octubre de 1657", "1657-10-01"),
                ("12 de març de 1657", "1657-03-12"), ("12 de marzo de 1657", "1657-03-12"),
                ("octubre de 1657", "1657-10"), ("Oct. 1657", "1657-10"), ("setiembre 1936", "1936-09"),
                ("29/02/2024", "2024-02-29")):
            self.assertEqual(dates.iso(text), esperat, text)

    def test_formes_que_no(self):
        # Sense l'any sencer no se sap el segle; el dia ha d'existir.
        for text in ("30-02-1657", "29/02/1900", "01-10-57", "estiu de 1936", "13/13/1657", "0000", "", "1 de ventós de 1793",
                     "10-01", "1657-10-01-02"):
            self.assertIsNone(dates.iso(text), text)

    def test_del_fitxer(self):
        self.assertTrue(dates.es_del_fitxer("1657-10-01"))
        self.assertTrue(dates.es_del_fitxer("1657"))
        self.assertFalse(dates.es_del_fitxer("01-10-1657"))
        self.assertFalse(dates.es_del_fitxer("1657-1-1"))
        self.assertFalse(dates.es_del_fitxer("1657-02-30"))


if __name__ == "__main__":
    unittest.main()
