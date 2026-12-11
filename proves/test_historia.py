import unittest
from datetime import date

from noto.nucli import historia as h
from noto.nucli.projecte import Projecte

from .base import AmbCopia, FABULA_LOREM


class ProjecteDeProva(unittest.TestCase):
    def setUp(self):
        self.p = Projecte.obre(FABULA_LOREM)
        self.us = h.unitats(self.p)

    def test_unitats_amb_herencia(self):
        self.assertEqual(len(self.us), 7)  # com la línia temporal
        consectetur = self.us[2]  # «Consectetur» no diu pov: el pren del capítol
        self.assertEqual((consectetur.pov, consectetur.lloc, consectetur.data), ("Anna", "Mas Roig", "1936-07-18"))
        self.assertEqual(consectetur.nom, "Lorem ipsum › Consectetur")
        self.assertEqual(self.us[0].nom, "Pròleg")
        self.assertEqual(sum(u.paraules for u in self.us), self.p.paraules - 9)  # sense el preàmbul de «consectetur»
        self.assertEqual(h.cobertura(self.us), h.Cobertura(7, 3, 2, 3, 3))

    def test_personatges(self):
        files = {f.nom: f for f in h.personatges(self.p, self.us)}
        self.assertEqual(list(files), ["Anna Puig", "Neus Roig"])  # els àlies van a la fitxa
        anna = files["Anna Puig"]
        self.assertEqual((anna.escenes, anna.capitols, anna.pov, anna.paraules_pov), (4, 3, 2, 48))
        self.assertEqual(anna.primer.nom, "Lorem ipsum › Dolor sit amet")
        self.assertEqual(anna.darrer.nom, "consectetur › Quis autem")
        self.assertEqual(anna.absencia, 1)  # «Ut enim», entre «Sed ut perspiciatis» i «Quis autem»
        self.assertEqual(files["Neus Roig"].absencia, 0)

    def test_llocs(self):
        files = h.llocs(self.p, self.us)
        self.assertEqual([(f.nom, f.escenes, f.paraules) for f in files], [("El pou", 1, 41), ("Mas Roig", 1, 27)])
        self.assertEqual(files[0].qui, ("Anna Puig", "Neus Roig"))

    def test_temps(self):
        t = h.temps(self.p, self.us)
        self.assertEqual((t.datades, t.no_valides), (3, 0))
        self.assertEqual(t.primera.data, "1936-07-18")
        self.assertEqual(t.darrera.data, "1936-08")
        self.assertEqual(t.dies, 14 + 31)  # del 18 de juliol al 31 d'agost
        self.assertEqual([u.nom for u in t.salts], ["Lorem ipsum › Consectetur"])
        # El salt enrere no és cap el·lipsi: es compta des del 19 de juliol.
        self.assertEqual([(e.abans.data, e.despres.data, e.dies) for e in t.elipsis], [("1936-07-19", "1936-08", 12)])
        self.assertTrue(t.per_mes)
        self.assertEqual(t.periodes, (h.Periode("1936-07", 2, 68), h.Periode("1936-08", 1, 21)))


class Casos(AmbCopia):
    def escriu(self, text):
        (self.projecte / "manuscrit" / "40-sense-capcalera.md").write_text(text, encoding="utf-8", newline="")
        return Projecte.obre(self.projecte)

    def test_noms_sense_fitxa_fitxes_sense_us_i_accents(self):
        p = self.escriu("# S\n\n### A\n<!-- pov: Joan; personatges: joan, NEUS; lloc: el pou -->\n\nx\n\n"
                        "### B\n<!-- pov: Joan; lloc: Cala Fosca -->\n\ny\n")
        files = {f.nom: f for f in h.personatges(p)}
        self.assertEqual(files["Joan"].fitxa, None)
        self.assertEqual((files["Joan"].escenes, files["Joan"].pov), (2, 2))  # POV i personatge alhora compten un cop
        self.assertEqual(files["Neus Roig"].escenes, 4)
        llocs = {f.nom: f for f in h.llocs(p)}
        self.assertEqual(llocs["El pou"].escenes, 2)  # sense majúscules
        self.assertIsNone(llocs["Cala Fosca"].fitxa)
        self.assertEqual(llocs["El pou"].qui, ("Neus Roig", "Anna Puig", "Joan"))
        (self.projecte / "personatges" / "pere.md").write_text("---\ntitol: Pere\n---\n", encoding="utf-8", newline="")
        files = h.personatges(Projecte.obre(self.projecte))
        self.assertEqual((files[-1].nom, files[-1].escenes, files[-1].primer), ("Pere", 0, None))

    def test_historia_llarga_per_anys_i_dates_no_valides(self):
        p = self.escriu("# S\n\n### A\n<!-- data: 1940 -->\n\nx\n\n### B\n<!-- data: 1936-02-30 -->\n\ny\n")
        t = h.temps(p)
        self.assertEqual(t.no_valides, 1)
        self.assertFalse(t.per_mes)
        self.assertEqual([x.nom for x in t.periodes], ["1936", "1940"])
        self.assertEqual(t.elipsis[0].dies, (date(1940, 1, 1) - date(1936, 8, 31)).days - 1)

    def test_sense_dates(self):
        p = Projecte.obre(self.projecte)
        buit = h.temps(p, [u for u in h.unitats(p) if not u.data])
        self.assertEqual((buit.datades, buit.primera, buit.elipsis, buit.periodes), (0, None, (), ()))


if __name__ == "__main__":
    unittest.main()
