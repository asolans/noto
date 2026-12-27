"""Canviar l'estat, la data i la prioritat d'una tasca (`01 - Format.md`, §34)."""

import unittest
from datetime import date

from noto.nucli import canvia_tasca as ct
from noto.nucli import tasques as tq

AVUI = date(2026, 12, 27)
NOU = date(2027, 1, 5)


class Estat(unittest.TestCase):
    def test_feta_i_tornar_enrere(self):
        for linia in ("- [ ] a", "  * [ ] a #x 📅 2026-12-20", "> 1. [ ] a  b ⏫", "- [ ] a 📅 2026-12-20 ^bloc-1"):
            feta = ct.posa_estat(linia, tq.FETA, AVUI)
            self.assertIn("[x]", feta)
            self.assertEqual(ct.llegeix(feta).feta, AVUI)
            self.assertEqual(ct.llegeix(feta).venciment, ct.llegeix(linia).venciment)
            self.assertEqual(ct.posa_estat(feta, tq.PER_FER, AVUI), linia)
        self.assertEqual(ct.posa_estat("- [ ] a 📅 2026-12-20 ^b1", tq.FETA, AVUI), "- [x] a 📅 2026-12-20 ✅ 2026-12-27 ^b1")

    def test_altres_estats(self):
        self.assertEqual(ct.posa_estat("- [ ] a", tq.COMENCADA, AVUI), "- [/] a")
        self.assertEqual(ct.posa_estat("- [x] a ✅ 2026-12-01", tq.CANCELADA, AVUI), "- [-] a ❌ 2026-12-27")
        self.assertEqual(ct.posa_estat("- [ ] a ✅ 2026-12-01", tq.FETA, AVUI), "- [x] a ✅ 2026-12-01")
        self.assertEqual(ct.posa_estat("- [X] a", tq.FETA, AVUI), "- [X] a")
        self.assertEqual(ct.posa_estat("res", tq.FETA, AVUI), "res")

    def test_un_signe_de_la_descripcio_no_es_toca(self):
        linia = "- [x] el ✅ 2020-01-01 vell ✅ 2026-12-01"
        self.assertEqual(ct.posa_estat(linia, tq.PER_FER, AVUI), "- [ ] el ✅ 2020-01-01 vell")


class Dates(unittest.TestCase):
    def test_posa(self):
        for linia, esperada in (
                ("- [ ] a", "- [ ] a 📅 2027-01-05"),
                ("- [ ] a 📅 2026-12-20 #x ⏫", "- [ ] a 📅 2027-01-05 #x ⏫"),
                ("- [ ] a 📆2026-12-20", "- [ ] a 📆2027-01-05"),
                ("- [ ] a 📅 2026-02-30", "- [ ] a 📅 2027-01-05"),
                ("- [ ] el 📅 2020-01-01 vell 📅 2026-12-20", "- [ ] el 📅 2020-01-01 vell 📅 2027-01-05"),
                ("- [ ] a ^b", "- [ ] a 📅 2027-01-05 ^b")):
            self.assertEqual(ct.posa_data(linia, "venciment", NOU), esperada)
        self.assertEqual(ct.posa_data("- [ ] a ⏳ 2026-12-20", "programada", NOU), "- [ ] a ⏳ 2027-01-05")

    def test_treu(self):
        self.assertEqual(ct.treu_data("- [ ] a 📅 2026-12-20 ⏫", "venciment"), "- [ ] a ⏫")
        self.assertEqual(ct.treu_data("- [ ] a 📅 2026-12-20 📅 2026-12-21", "venciment"), "- [ ] a")
        self.assertEqual(ct.treu_data("- [ ] a 📅 2026-02-30", "venciment"), "- [ ] a")

    def test_quina_s_ajorna(self):
        for linia, camp in (("- [ ] a", "venciment"), ("- [ ] a ⏳ 2026-12-20", "programada"),
                            ("- [ ] a ⏳ 2026-12-20 📅 2026-12-21", "venciment"), ("- [ ] a ⏳ 2026-02-30", "programada")):
            self.assertEqual(ct.camp_per_ajornar(ct.llegeix(linia)), camp)


class Prioritat(unittest.TestCase):
    def test_prioritat(self):
        self.assertEqual(ct.posa_prioritat("- [ ] a 📅 2026-12-20", tq.ALTA), "- [ ] a 📅 2026-12-20 ⏫")
        self.assertEqual(ct.posa_prioritat("- [ ] a ⏫ 📅 2026-12-20", tq.BAIXA), "- [ ] a 🔽 📅 2026-12-20")
        self.assertEqual(ct.posa_prioritat("- [ ] a ⏫ 📅 2026-12-20", tq.NORMAL), "- [ ] a 📅 2026-12-20")
        self.assertEqual(ct.posa_prioritat("- [ ] puja ⏫ ara 🔽", tq.NORMAL), "- [ ] puja ⏫ ara")


class AlText(unittest.TestCase):
    def test_nomes_la_seva_linia(self):
        text = "a\n- [ ] x\n\n- [ ] y\n"
        tasca = tq.troba(text)[1]
        feta = lambda l: ct.posa_estat(l, tq.FETA, AVUI)  # noqa: E731
        self.assertEqual(ct.canvia("nou\n" + text, tasca, feta), ("nou\na\n- [ ] x\n\n- [x] y ✅ 2026-12-27\n", 1))
        self.assertEqual(ct.canvia("- [ ] z", tasca, feta), ("- [ ] z", 0))


if __name__ == "__main__":
    unittest.main()
