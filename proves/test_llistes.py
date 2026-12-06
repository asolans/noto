import unittest

from noto.nucli import llistes


class Llistes(unittest.TestCase):
    def test_marca(self):
        m = llistes.marca("  3) text")
        self.assertEqual((m.sagnat, m.numero, m.signe, m.llargada), ("  ", 3, ")", 5))
        self.assertEqual(llistes.marca("- [x] fet").casella, "[x] ")
        for no in ("text", "-text", "1.text", "1.- x", "#1. x", "1234567890. x"):
            self.assertIsNone(llistes.marca(no), no)

    def test_retorn_continua(self):
        casos = [
            ("- a", 3, "\n- "),
            ("* a", 3, "\n* "),
            ("1. a", 4, "\n2. "),
            ("9) a", 4, "\n10) "),
            ("   2.  a", 8, "\n   3.  "),
            ("- [x] fet", 9, "\n- [ ] "),
            ("1. [ ] a", 8, "\n2. [ ] "),
            ("- abc", 3, "\n- "),  # al mig: la resta va a l'element nou
        ]
        for linia, pos, esperat in casos:
            r = llistes.retorn(linia, pos)
            self.assertEqual((r.acaba, r.insereix), (False, esperat), linia)

    def test_retorn_acaba_o_res(self):
        self.assertTrue(llistes.retorn("- ", 2).acaba)
        self.assertTrue(llistes.retorn("3.  ", 4).acaba)
        self.assertTrue(llistes.retorn("- [ ] ", 6).acaba)
        self.assertIsNone(llistes.retorn("- a", 1))  # dins de la marca
        self.assertIsNone(llistes.retorn("Text", 4))

    def test_renumera(self):
        anterior = llistes.marca("2. ")
        linies = ["2. b", "   sagnat", "   1. dins", "3. c", "4. d", "", "6. e"]
        self.assertEqual(llistes.renumera(anterior, linies), [(0, 3, "3. "), (3, 3, "4. "), (4, 3, "5. ")])
        # s'atura al primer que ja és bo, a un altre signe o a una línia que no és de la llista
        self.assertEqual(llistes.renumera(anterior, ["3. b", "9. c"]), [])
        self.assertEqual(llistes.renumera(anterior, ["2) b"]), [])
        self.assertEqual(llistes.renumera(anterior, ["Text", "2. b"]), [])
        self.assertEqual(llistes.renumera(llistes.marca("- "), ["- b"]), [])

    def test_normalitza(self):
        self.assertEqual(llistes.normalitza("1.- "), llistes.Normalitzacio(4, "1. "))
        self.assertEqual(llistes.normalitza("12- "), llistes.Normalitzacio(4, "12. "))
        self.assertEqual(llistes.normalitza("  3- "), llistes.Normalitzacio(3, "3. "))
        for no in ("1.-", "1. ", "a- ", "Text 1- ", "1.- x ", "1-- "):
            self.assertIsNone(llistes.normalitza(no), no)


if __name__ == "__main__":
    unittest.main()
