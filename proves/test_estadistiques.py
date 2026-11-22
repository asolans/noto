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
