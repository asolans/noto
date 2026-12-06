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

    def test_cites(self):
        self.assertEqual(llistes.retorn("> a", 3).insereix, "\n> ")
        self.assertEqual(llistes.retorn(">> a", 4).insereix, "\n>> ")
        self.assertEqual(llistes.retorn("> 1. a", 6).insereix, "\n> 2. ")
        self.assertEqual(llistes.retorn("> ", 2), llistes.Retorn(acaba=True, linia=""))
        self.assertEqual(llistes.retorn("> - ", 4), llistes.Retorn(acaba=True, linia="> "))
        self.assertIsNone(llistes.retorn("> a", 1))

    def test_treu_marca(self):
        self.assertEqual(llistes.treu_marca("- a", 2), (0, 2))
        self.assertEqual(llistes.treu_marca("  3. a", 5), (0, 5))
        self.assertEqual(llistes.treu_marca("> a", 2), (0, 2))
        self.assertEqual(llistes.treu_marca("> - a", 4), (2, 4))
        for linia, pos in (("- a", 3), ("- a", 1), ("Text", 0), ("> a", 3)):
            self.assertIsNone(llistes.treu_marca(linia, pos), (linia, pos))

    def test_sagna(self):
        casos = [
            (["1. a", "2. b", "3. c"], 1, False, ["1. a", "   1. b", "2. c"]),
            (["1. a", "   1. x", "2. b", "3. c"], 2, False, ["1. a", "   1. x", "   2. b", "2. c"]),
            (["- a", "- b", "  - c"], 1, False, ["- a", "  - b", "    - c"]),  # amb els de dins
            (["1. a", "   1. b", "   2. c", "2. d"], 1, True, ["1. a", "2. b", "   1. c", "3. d"]),
            (["- a", "  - b"], 1, True, ["- a", "- b"]),
        ]
        for linies, i, enrere, esperat in casos:
            self.assertEqual(llistes.sagna(linies, i, enrere), esperat, (linies, i, enrere))
        self.assertIsNone(llistes.sagna(["- a"], 0))  # no hi ha anterior
        self.assertIsNone(llistes.sagna(["- a", "  - b"], 1))  # ja és dins
        self.assertIsNone(llistes.sagna(["- a"], 0, True))  # ja és a fora
        self.assertIsNone(llistes.sagna(["Text"], 0))

    def test_normalitza(self):
        self.assertEqual(llistes.normalitza("1.- "), llistes.Normalitzacio(4, "1. "))
        self.assertEqual(llistes.normalitza("12- "), llistes.Normalitzacio(4, "12. "))
        self.assertEqual(llistes.normalitza("  3- "), llistes.Normalitzacio(3, "3. "))
        for no in ("1.-", "1. ", "a- ", "Text 1- ", "1.- x ", "1-- "):
            self.assertIsNone(llistes.normalitza(no), no)


if __name__ == "__main__":
    unittest.main()
