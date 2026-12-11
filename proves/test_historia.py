import unittest
from datetime import date

from noto.nucli import cronologia as cr
from noto.nucli import historia as h
from noto.nucli.projecte import Projecte

from .base import AmbCopia, FABULA_LOREM


class ProjecteDeProva(unittest.TestCase):
    def setUp(self):
        self.p = Projecte.obre(FABULA_LOREM)
        self.h = h.Historia(self.p)
        self.us = self.h.unitats

    def test_unitats_amb_herencia(self):
        self.assertEqual(len(self.us), 7)  # com la línia temporal
        consectetur = self.us[2]  # «Consectetur» no diu pov: el pren del capítol
        self.assertEqual((consectetur.pov, consectetur.lloc, consectetur.data), ("Anna", "Mas Roig", "1936-07-18"))
        self.assertEqual(consectetur.nom, "Lorem ipsum › Consectetur")
        self.assertEqual(self.us[0].nom, "Pròleg")
        self.assertEqual(sum(u.paraules for u in self.us), self.p.paraules - 9)  # sense el preàmbul de «consectetur»
        self.assertEqual(self.h.cobertura(), h.Cobertura(7, 3, 2, 3, 3))

    def test_personatges(self):
        files = {f.nom: f for f in self.h.personatges()}
        self.assertEqual(list(files), ["Anna Puig", "Neus Roig"])  # els àlies van a la fitxa
        anna = files["Anna Puig"]
        self.assertEqual((anna.escenes, anna.capitols, anna.pov, anna.paraules_pov), (4, 3, 2, 48))
        self.assertEqual(anna.primer.nom, "Lorem ipsum › Dolor sit amet")
        self.assertEqual(anna.darrer.nom, "consectetur › Quis autem")
        self.assertEqual(anna.absencia, 1)  # «Ut enim», entre «Sed ut perspiciatis» i «Quis autem»
        self.assertEqual(files["Neus Roig"].absencia, 0)

    def test_llocs(self):
        files = self.h.llocs()
        self.assertEqual([(f.nom, f.escenes, f.paraules) for f in files], [("El pou", 1, 41), ("Mas Roig", 1, 27)])
        self.assertEqual(files[0].qui, ("Anna Puig", "Neus Roig"))

    def test_temps(self):
        t = self.h.temps()
        self.assertEqual((t.datades, t.no_valides), (3, 0))
        self.assertEqual(t.primera.data, "1936-07-18")
        self.assertEqual(t.darrera.data, "1936-08")
        self.assertEqual(t.dies, 14 + 31)  # del 18 de juliol al 31 d'agost
        self.assertEqual([u.nom for u in t.salts], ["Lorem ipsum › Consectetur"])
        # El salt enrere no és cap el·lipsi: es compta des del 19 de juliol.
        self.assertEqual([(e.abans.data, e.despres.data, e.dies) for e in t.elipsis], [("1936-07-19", "1936-08", 12)])
        self.assertTrue(t.per_mes)
        self.assertEqual(t.periodes, (h.Periode("1936-07", 2, 68), h.Periode("1936-08", 1, 21)))

    def test_mencions(self):
        files = {f.nom: f for f in self.h.personatges() + self.h.llocs()}
        # Anna: l'enllaç del pròleg, «Anna» a «Consectetur» i a «Quis autem»; Mas Roig, l'enllaç amb secció.
        self.assertEqual((files["Anna Puig"].mencions, files["Anna Puig"].escenes_mencio), (3, 3))
        self.assertEqual(files["Neus Roig"].mencions, 2)  # l'enllaç amb text i «la Neus»
        self.assertEqual(files["Mas Roig"].mencions, 1)
        self.assertEqual(files["El pou"].mencions, 1)

    def test_discrepancies(self):
        vist = [(d.unitat.nom, d.nom, d.tipus, d.heretat) for d in self.h.discrepancies()]
        self.assertEqual(vist, [
            ("Lorem ipsum › Dolor sit amet", "Anna Puig", h.SENSE_MENCIO, True),
            ("Lorem ipsum › Consectetur", "Neus Roig", h.SENSE_MENCIO, False),  # l'Anna n'és el POV
            ("Dolor: sit amet › Sed ut perspiciatis", "Anna Puig", h.SENSE_MENCIO, True),
            ("Dolor: sit amet › Sed ut perspiciatis", "Neus Roig", h.SENSE_MENCIO, True),
        ])  # «la Neus» de «Quis autem» és una sola menció: no n'hi ha prou per avisar

    def test_coincidencies_i_franja(self):
        self.assertEqual(self.h.coincidencies(), [h.Parella("Anna Puig", "Neus Roig", 3)])
        self.assertEqual([t.pov for t in self.h.franja_pov()],
                         ["", "Neus Roig", "Anna Puig", "", "", "Anna Puig", ""])  # l'àlies es veu amb el títol


class Casos(AmbCopia):
    def escriu(self, text):
        (self.projecte / "manuscrit" / "40-sense-capcalera.md").write_text(text, encoding="utf-8", newline="")
        return Projecte.obre(self.projecte)

    def test_noms_sense_fitxa_fitxes_sense_us_i_accents(self):
        p = self.escriu("# S\n\n### A\n<!-- pov: Joan; personatges: joan, NEUS; lloc: el pou -->\n\nx\n\n"
                        "### B\n<!-- pov: Joan; lloc: Cala Fosca -->\n\ny\n")
        files = {f.nom: f for f in h.Historia(p).personatges()}
        self.assertEqual(files["Joan"].fitxa, None)
        self.assertEqual((files["Joan"].escenes, files["Joan"].pov), (2, 2))  # POV i personatge alhora compten un cop
        self.assertEqual(files["Neus Roig"].escenes, 4)
        llocs = {f.nom: f for f in h.Historia(p).llocs()}
        self.assertEqual(llocs["El pou"].escenes, 2)  # sense majúscules
        self.assertIsNone(llocs["Cala Fosca"].fitxa)
        self.assertEqual(llocs["El pou"].qui, ("Neus Roig", "Anna Puig", "Joan"))
        (self.projecte / "personatges" / "pere.md").write_text("---\ntitol: Pere\n---\n", encoding="utf-8", newline="")
        files = h.Historia(Projecte.obre(self.projecte)).personatges()
        self.assertEqual((files[-1].nom, files[-1].escenes, files[-1].primer), ("Pere", 0, None))

    def test_historia_llarga_per_anys_i_dates_no_valides(self):
        p = self.escriu("# S\n\n### A\n<!-- data: 1940 -->\n\nx\n\n### B\n<!-- data: 1936-02-30 -->\n\ny\n")
        t = h.Historia(p).temps()
        self.assertEqual(t.no_valides, 1)
        self.assertFalse(t.per_mes)
        self.assertEqual([x.nom for x in t.periodes], ["1936", "1940"])
        self.assertEqual(t.elipsis[0].dies, (date(1940, 1, 1) - date(1936, 8, 31)).days - 1)

    def test_text_de_l_editor_i_avis_de_menció(self):
        p = Projecte.obre(self.projecte)
        consectetur = next(c for c in p.capitols if c.cami.name == "30-consectetur.md")
        text = consectetur.document.text().replace("L'Anna i la Neus", "L'Anna, la Neus, en Joan i la Neus")
        hi = h.Historia(p, [(consectetur, text)])
        avisos = [(d.unitat.nom, d.nom, d.tipus, d.mencions) for d in hi.discrepancies() if d.tipus == h.SENSE_METADADA]
        self.assertEqual(avisos, [("consectetur › Quis autem", "Neus Roig", h.SENSE_METADADA, 2)])
        self.assertIs(hi.unitats[-2].capitol, consectetur)  # el del model, encara que s'analitzi el text
        self.assertNotIn("Joan", consectetur.document.text())  # el model no canvia
        trios = h.Historia(p, [(consectetur, text.replace("### Quis autem", "### Quis autem\n\nx\n\n### Nova"))])
        self.assertEqual(len(trios.unitats), 8)

    def fitxa(self, nom, afegit):
        cami = self.projecte / "personatges" / nom
        text = cami.read_text(encoding="utf-8")
        cami.write_text(text.replace("---\n", "---\n" + afegit, 1), encoding="utf-8", newline="")

    def test_edat_i_vida(self):
        self.fitxa("anna-puig.md", "naixement: 1915-07-20\nmort: 1936-08-15\n")
        p = self.escriu("# S\n\n### A\n<!-- data: 1936-09-02; personatges: Anna -->\n\nx\n\n"
                        "### B\n<!-- data: 1915; personatges: Anna -->\n\ny\n")
        hi = h.Historia(p)
        anna = next(f for f in hi.personatges() if f.nom == "Anna Puig")
        self.assertEqual(anna.edat, (0, 21))  # de 1915 (encara no o just nascuda) a l'agost de 1936
        vist = [(d.unitat.nom, d.tipus, d.data) for d in hi.incoherencies()]
        # El mes d'agost de «Quis autem» inclou el 15: no avisa. Tot el 1915 tampoc és abans de néixer.
        self.assertEqual(vist, [("S › A", h.DESPRES_DE_MORIR, "1936-08-15")])
        self.assertEqual(h.anys(cr.interval("1915-07-20")[0], cr.interval("1936-07-19")[0]), 20)

    def test_edat_en_una_data(self):
        self.fitxa("anna-puig.md", "naixement: 1915-07-20\nmort: 1936-08-15\n")
        self.fitxa("neus-roig.md", "naixement: 1920\n")
        hi = h.Historia(Projecte.obre(self.projecte))

        def edats(data):
            return [(e.nom, e.estat, e.edat) for e in hi.edats_en(data)]

        self.assertEqual(edats("1936-07-19"), [("Anna Puig", h.VIU, (20, 20)), ("Neus Roig", h.VIU, (15, 16))])
        self.assertEqual(edats("19/07/1936"), edats("1936-07-19"))  # les formes de §5 bis
        # Tot el 1936: abans o després de l'aniversari; la Neus, de 15 a 16 anys.
        self.assertEqual(edats("1936")[1], ("Neus Roig", h.VIU, (15, 16)))
        self.assertEqual(edats("1940"), [("Anna Puig", h.MORT_JA, (21, 21)), ("Neus Roig", h.VIU, (19, 20))])
        self.assertEqual(edats("1918"), [("Anna Puig", h.VIU, (2, 3)), ("Neus Roig", h.NO_NASCUT, None)])
        self.assertEqual(edats("1920-01")[1], ("Neus Roig", h.VIU, (0, 0)))  # pot ser que no hagi nascut
        self.assertIsNone(hi.edats_en("demà"))
        self.assertIsNone(hi.edats_en(""))
        self.assertEqual(hi.data_inicial(), "1936-07-18")

    def test_abans_de_neixer_i_data_de_fitxa_no_valida(self):
        self.fitxa("anna-puig.md", "naixement: 1937\n")
        self.fitxa("neus-roig.md", "mort: a la guerra\n")
        vist = [(d.unitat.nom if d.unitat else None, d.nom, d.tipus) for d in h.Historia(Projecte.obre(self.projecte)).incoherencies()]
        self.assertEqual(vist, [
            ("Lorem ipsum › Dolor sit amet", "Anna Puig", h.ABANS_DE_NEIXER),
            ("Lorem ipsum › Consectetur", "Anna Puig", h.ABANS_DE_NEIXER),
            ("consectetur › Quis autem", "Anna Puig", h.ABANS_DE_NEIXER),
            (None, "Neus Roig", h.DATA_FITXA),
        ])

    def test_dos_llocs_el_mateix_dia(self):
        p = self.escriu("# S\n\n### A\n<!-- data: 1936-07-19; lloc: Mas Roig; personatges: Neus -->\n\nx\n\n"
                        "### B\n<!-- data: 1936-07-19; lloc: pou vell; personatges: Neus -->\n\ny\n\n"
                        "### C\n<!-- data: 1936-07; lloc: Cala Fosca; personatges: Neus -->\n\nz\n")
        vist = [(d.unitat.nom, d.nom, d.lloc, d.altra.nom, d.altre_lloc) for d in h.Historia(p).incoherencies()]
        # «Dolor sit amet» és el 19 a El pou; «B» hi torna (pel seu àlies); «C» no és d'un dia exacte.
        self.assertEqual(vist, [("S › A", "Neus Roig", "Mas Roig", "Lorem ipsum › Dolor sit amet", "El pou")])

    def test_dates_que_fabula_no_entén(self):
        p = self.escriu("---\ndata: juliol de 1936\n---\n# S\n\n### A\n<!-- data: 19/07/1936 -->\n\nx\n\n"
                        "### B\n\ny\n\n### C\n<!-- data: l'estiu -->\n\nz\n")
        hi = h.Historia(p)
        vist = [(d.unitat.nom, d.tipus, d.data, d.forma, d.heretat) for d in hi.incoherencies()
                if d.tipus in (h.FORMAT_DATA, h.DATA_NO_VALIDA)]
        self.assertEqual(vist, [
            ("S › A", h.FORMAT_DATA, "juliol de 1936", "1936-07", True),  # la del capítol, una vegada
            ("S › A", h.FORMAT_DATA, "19/07/1936", "1936-07-19", False),
            ("S › C", h.DATA_NO_VALIDA, "l'estiu", "", False),
        ])
        # Noto les fa servir igualment: B hereta el juliol del capítol.
        self.assertEqual(hi.temps().no_valides, 1)

    def test_sense_dates(self):
        hi = h.Historia(Projecte.obre(self.projecte))
        hi.unitats = [u for u in hi.unitats if not u.data]
        buit = hi.temps()
        self.assertEqual((buit.datades, buit.primera, buit.elipsis, buit.periodes), (0, None, (), ()))


if __name__ == "__main__":
    unittest.main()
