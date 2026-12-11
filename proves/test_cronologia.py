import unittest
from datetime import date

from noto.nucli import cronologia as cr
from noto.nucli.projecte import Projecte

from .base import AmbCopia, FABULA_LOREM


class Interval(unittest.TestCase):
    def test_formes(self):
        dia = date(1936, 7, 19).toordinal()
        self.assertEqual(cr.interval("1936-07-19"), (dia, dia))
        self.assertEqual(cr.interval("1936-07"), (date(1936, 7, 1).toordinal(), date(1936, 7, 31).toordinal()))
        self.assertEqual(cr.interval("1936"), (date(1936, 1, 1).toordinal(), date(1936, 12, 31).toordinal()))
        self.assertEqual(cr.interval("2024-02")[1], date(2024, 2, 29).toordinal())  # any de traspàs
        for dolenta in ("1936-02-30", "1936-13", "0000", "estiu", "19-07-36", ""):
            self.assertIsNone(cr.interval(dolenta), dolenta)
        # Les altres formes que entén Noto (§5 bis), que Fàbula no.
        for altra in ("1936-7-19", "19-07-1936", "19/7/1936", "19 de juliol de 1936"):
            self.assertEqual(cr.interval(altra), (dia, dia), altra)


class Moments(unittest.TestCase):
    def test_projecte_de_prova(self):
        ms = cr.moments(Projecte.obre(FABULA_LOREM))
        vist = [(m.capitol.titol, m.escena, m.data, m.heretada, m.salt_enrere) for m in ms]
        self.assertEqual(vist, [
            ("Lorem ipsum", 1, "1936-07-18", True, True),  # del capítol; el text hi arriba després del 19
            ("Lorem ipsum", 0, "1936-07-19", False, False),
            ("consectetur", 1, "1936-08", False, False),
            ("Pròleg", None, "", False, False),  # sense data, en l'ordre del text
            ("Dolor: sit amet", 0, "", False, False),
            ("consectetur", 0, "", False, False),
            ("sense capcalera", None, "", False, False),
        ])
        self.assertEqual(cr.resum(ms), cr.Resum(3, 4, 0, 1))


class Ordre(AmbCopia):
    def test_el_mes_va_despres_del_seu_primer_dia_i_les_no_valides_al_final(self):
        cami = self.projecte / "manuscrit" / "40-sense-capcalera.md"
        cami.write_text("# Sense\n\n### A\n<!-- data: 1936-07 -->\n\nx\n\n### B\n<!-- data: 1936-07-01 -->\n\ny\n\n"
                        "### C\n<!-- data: 1936-02-30 -->\n\nz\n", encoding="utf-8", newline="")
        p = Projecte.obre(self.projecte)
        ms = [m for m in cr.moments(p) if m.capitol.cami == cami]
        self.assertEqual([m.escena for m in ms], [1, 0, 2])
        self.assertTrue(ms[-1].no_valida)
        self.assertFalse(ms[-1].datat)
        # El capítol d'abans (consectetur) ja és a l'agost: totes dues tornen enrere.
        self.assertTrue(ms[0].salt_enrere and ms[1].salt_enrere)


if __name__ == "__main__":
    unittest.main()
