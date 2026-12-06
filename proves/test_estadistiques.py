import os
import unittest
from datetime import date

from noto.nucli import estadistiques as est
from noto.nucli.projecte import DiaDiari, Projecte

from .base import AmbCopia

AVUI = date(2026, 11, 22)
DIARI = [
    DiaDiari("2026-11-15", 1000, 1500),  # 500
    DiaDiari("2026-11-18", 1500, 1400),  # -100
    DiaDiari("2026-11-20", 1400, 2000),  # 600
    DiaDiari("2026-11-21", 2000, 2300),  # 300
    DiaDiari("no-és-data", 0, 99),
]


class Diari(unittest.TestCase):
    def test_dies_omple_els_buits(self):
        ds = est.dies(DIARI, AVUI)
        self.assertEqual(ds[0].data, date(2026, 11, 15))
        self.assertEqual(ds[-1].data, AVUI)
        self.assertEqual(len(ds), 8)
        self.assertEqual([d.paraules for d in ds], [500, 0, 0, -100, 0, 600, 300, 0])
        self.assertEqual([d.apuntat for d in ds][:2], [True, False])

    def test_darrers(self):
        ds = est.dies(DIARI, AVUI, 3)
        self.assertEqual([d.data.day for d in ds], [20, 21, 22])
        self.assertEqual(est.dies([], AVUI), [])
        self.assertEqual(len(est.dies([], AVUI, 30)), 30)

    def test_resum(self):
        r = est.resum(DIARI, AVUI)
        self.assertEqual(r.dies_escrits, 3)
        self.assertEqual(r.total, 1300)
        self.assertEqual(r.mitjana, round(1400 / 3))
        self.assertEqual(r.millor.data, date(2026, 11, 20))
        self.assertEqual(r.ratxa, 2)  # ahir i abans d'ahir; avui encara pot venir
        self.assertEqual(r.darrers_7, 800)
        self.assertEqual(r.darrers_30, 1300)
        self.assertEqual(est.resum(DIARI, date(2026, 11, 25)).ratxa, 0)

    def test_dates_repetides_se_sumen(self):
        ds = est.dies([DiaDiari("2026-11-21", 0, 100), DiaDiari("2026-11-21", 100, 150)], AVUI)
        self.assertEqual(ds[0].paraules, 150)


class Previsio(unittest.TestCase):
    def test_ritme_com_fabula(self):
        # 500 + 600 + 300 de més en 8 dies de calendari (des del 15): el -100 no resta.
        self.assertEqual(est.ritme(DIARI, AVUI), 175)
        self.assertEqual(est.ritme([], AVUI), 0)
        vell = [DiaDiari("2026-01-01", 0, 100), DiaDiari("2026-11-22", 100, 400)]
        self.assertEqual(est.ritme(vell, AVUI), 10)  # finestra de 30 dies

    def test_data_limit(self):
        self.assertEqual(est.data_limit("2026-11-25"), date(2026, 11, 25))
        self.assertEqual(est.data_limit("2027-02"), date(2027, 2, 28))
        self.assertEqual(est.data_limit("2026"), date(2026, 12, 31))
        for dolent in ("2026-13", "2026-02-30", "aviat", "", None):
            self.assertIsNone(est.data_limit(dolent))

    def test_previsio(self):
        p = est.previsio(3000, 2300, "2026-11-25", DIARI, AVUI)
        self.assertEqual((p.falten, p.ritme, p.dies_per_acabar), (700, 175, 4))
        self.assertEqual(p.final_previst, date(2026, 11, 26))
        self.assertEqual((p.dies_queden, p.per_dia), (4, 175))  # el 22, 23, 24 i 25
        self.assertIs(p.a_temps, False)
        self.assertEqual((p.avui, p.toquen_avui), (0, 175))

    def test_les_d_avui_no_baixen_mentre_s_escriu(self):
        diari = DIARI + [DiaDiari("2026-11-22", 2300, 2400)]
        p = est.previsio(3000, 2400, "2026-11-25", diari, AVUI)
        self.assertEqual((p.falten, p.per_dia), (600, 150))
        self.assertEqual((p.avui, p.toquen_avui), (100, 175))

    def test_casos_limit(self):
        self.assertIsNone(est.previsio(None, 100, "2026-12-01", DIARI, AVUI))
        self.assertIsNone(est.previsio(0, 100, None, DIARI, AVUI))
        assolit = est.previsio(2000, 2300, "2026-11-25", DIARI, AVUI)
        self.assertTrue(assolit.assolit)
        self.assertEqual((assolit.dies_per_acabar, assolit.per_dia), (0, 0))
        vencuda = est.previsio(3000, 2300, "2026-11-21", DIARI, AVUI)
        self.assertTrue(vencuda.vencuda)
        self.assertIsNone(vencuda.per_dia)
        self.assertIsNone(vencuda.a_temps)
        avui = est.previsio(3000, 2300, "2026-11-22", DIARI, AVUI)
        self.assertEqual((avui.dies_queden, avui.per_dia), (1, 700))
        sense_ritme = est.previsio(3000, 2300, None, [], AVUI)
        self.assertIsNone(sense_ritme.dies_per_acabar)
        self.assertIsNone(sense_ritme.final_previst)
        self.assertIsNone(sense_ritme.toquen_avui)


class Manuscrit(AmbCopia):
    def test_capitols_i_estats(self):
        p = Projecte.obre(self.projecte)
        files = est.capitols(p)
        self.assertEqual([f.titol for f in files], [c.titol for c in p.capitols])
        self.assertEqual(sum(f.paraules for f in files), p.paraules)
        estats = est.estats(p)
        self.assertEqual([e.estat for e in estats][: len(p.estats)], p.estats)
        self.assertEqual(sum(e.capitols for e in estats), len(p.capitols))
        self.assertEqual(sum(e.paraules for e in estats), p.paraules)
        lorem = next(f for f in files if f.titol == "Lorem ipsum")
        self.assertEqual(lorem.objectiu, 4000)
