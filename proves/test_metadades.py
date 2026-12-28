import unittest

from noto.nucli import metadades as md
from noto.nucli.document import Document
from noto.nucli.escenes import analitza
from noto.nucli.gestio import CalDesar
from noto.nucli.projecte import CapitolTancat, Projecte

from .base import FABULA_LOREM, AmbCopia


def llegeix(nom):
    return Document.de_text((FABULA_LOREM / "manuscrit" / nom).read_bytes().decode())


def linies_diferents(a: str, b: str):
    la, lb = a.splitlines(keepends=True), b.splitlines(keepends=True)
    return [l for l in la if l not in lb], [l for l in lb if l not in la]


class Capitol(unittest.TestCase):
    def test_canvia_una_clau_i_res_mes(self):
        doc = llegeix("10-lorem-ipsum.md")
        abans = doc.text()
        self.assertTrue(md.posa_capitol(doc, "pov", "Neus"))
        self.assertEqual(linies_diferents(abans, doc.text()), (["pov: Anna\n"], ["pov: Neus\n"]))
        self.assertFalse(md.posa_capitol(doc, "pov", "  Neus "))

    def test_buidar_la_treu(self):
        doc = llegeix("10-lorem-ipsum.md")
        abans = doc.text()
        md.posa_capitol(doc, "lloc", "")
        self.assertEqual(linies_diferents(abans, doc.text()), (["lloc: Mas Roig\n"], []))
        self.assertFalse(md.posa_capitol(doc, "lloc", ""))

    def test_clau_nova_al_final_de_la_capcalera(self):
        doc = llegeix("40-sense-capcalera.md")
        md.posa_capitol(doc, "estat", "esborrany")
        self.assertTrue(doc.text().startswith("---\nestat: esborrany\n---\n"))

    def test_llista_conserva_l_estil(self):
        doc = llegeix("10-lorem-ipsum.md")
        md.posa_capitol(doc, "personatges", "Anna, Neus, Pere")
        self.assertIn("personatges: [Anna, Neus, Pere]\n", doc.text())
        self.assertEqual(md.valor_capitol(doc, "personatges"), ["Anna", "Neus", "Pere"])
        doc = llegeix("20-dolor-sit.md")  # en bloc i amb CRLF
        md.posa_capitol(doc, "personatges", ["Anna"])
        self.assertIn("personatges:\r\n  - Anna\r\netiquetes", doc.text())

    def test_valors_amb_cometes_i_sinopsi_en_una_linia(self):
        doc = llegeix("10-lorem-ipsum.md")
        md.posa_capitol(doc, "sinopsi", "Arriba: troba\nel pou  tapat. ")
        self.assertIn('sinopsi: "Arriba: troba ¶ el pou tapat."\n', doc.text())
        self.assertEqual(md.valor_capitol(doc, "sinopsi"), "Arriba: troba ¶ el pou tapat.")

    def test_valida(self):
        doc = llegeix("10-lorem-ipsum.md")
        abans = doc.text()
        for camp, valor in (("data", "18/07/36"), ("data", "1936-13"), ("objectiu", "molt"), ("objectiu", "0"),
                            ("titol", "x"), ("id", "x")):
            with self.assertRaises(md.ValorNoValid, msg=(camp, valor)):
                md.posa_capitol(doc, camp, valor)
        self.assertEqual(doc.text(), abans)
        md.posa_capitol(doc, "data", "1936-07")
        md.posa_capitol(doc, "objectiu", "05000")
        self.assertIn("data: 1936-07\n", doc.text())
        # Una altra forma de data s'escriu a la del fitxer (§5 bis).
        md.posa_capitol(doc, "data", "18/07/1936")
        self.assertIn("data: 1936-07-18\n", doc.text())
        md.posa_capitol(doc, "data", "juliol de 1936")
        self.assertIn("data: 1936-07\n", doc.text())
        self.assertIn("objectiu: 5000\n", doc.text())

    def test_tancat(self):
        doc = llegeix("10-lorem-ipsum.md")
        self.assertTrue(md.posa_capitol(doc, "tancat", True))
        self.assertIn("objectiu: 4000\ntancat: si\n---", doc.text())
        self.assertTrue(md.valor_capitol(doc, "tancat"))
        self.assertTrue(md.posa_capitol(doc, "tancat", False))
        self.assertEqual(doc.text(), llegeix("10-lorem-ipsum.md").text())
        doc = llegeix("20-dolor-sit.md")
        md.posa_capitol(doc, "tancat", False)
        self.assertNotIn("tancat", doc.text())
        self.assertIn("extra:\r\n  niat: no s'interpreta", doc.text())  # el que no s'interpreta, igual


class Escena(unittest.TestCase):
    def escenes(self, doc):
        return analitza(doc.cos).escenes

    def test_canvia_un_camp_existent(self):
        doc = llegeix("10-lorem-ipsum.md")
        una = self.escenes(doc)[0]
        cos = md.posa_escena(doc.cos, una, "pov", "Anna")
        self.assertEqual(linies_diferents(doc.cos, cos), (
            ["<!-- pov: Neus; lloc: El pou; data: 1936-07-19; estat: esborrany -->\n"],
            ["<!-- pov: Anna; lloc: El pou; data: 1936-07-19; estat: esborrany -->\n"],
        ))

    def test_camp_nou_al_final_i_buidar(self):
        doc = llegeix("10-lorem-ipsum.md")
        dues = self.escenes(doc)[1]
        cos = md.posa_escena(doc.cos, dues, "pov", "Neus")
        self.assertIn("<!-- personatges: Anna, Neus; sinopsi: Una escena sense pov propi; pov: Neus -->\n", cos)
        dues = analitza(cos).escenes[1]
        cos = md.posa_escena(cos, dues, "sinopsi", "")
        self.assertIn("<!-- personatges: Anna, Neus; pov: Neus -->\n", cos)

    def test_buidar_tots_els_camps_treu_la_linia(self):
        doc = llegeix("20-dolor-sit.md")
        escena = self.escenes(doc)[0]
        cos = md.posa_escena(doc.cos, escena, "estat", "", doc.salt)
        self.assertIn("### Sed ut perspiciatis\r\n\r\nSed ut", cos)

    def test_escena_sense_metadades(self):
        doc = llegeix("30-consectetur.md")
        sense = [e for e in self.escenes(doc) if e.metadades is None]
        self.assertTrue(sense)
        e = sense[0]
        cos = md.posa_escena(doc.cos, e, "lloc", "El pou", doc.salt)
        titol = doc.cos[e.inici:doc.cos.index("\n", e.inici) + 1]
        self.assertIn(titol + "<!-- lloc: El pou -->" + ("\r\n" if titol.endswith("\r\n") else "\n"), cos)
        self.assertEqual(md.posa_escena(doc.cos, e, "lloc", ""), doc.cos)
        nova = analitza(cos).escenes[self.escenes(doc).index(e)]
        self.assertEqual(nova.metadades, {"lloc": "El pou"})

    def test_titol_a_l_ultima_linia(self):
        cos = "Text\n\n### Final"
        e = analitza(cos).escenes[0]
        self.assertEqual(md.posa_escena(cos, e, "pov", "Anna"), "Text\n\n### Final\n<!-- pov: Anna -->")

    def test_valida(self):
        doc = llegeix("10-lorem-ipsum.md")
        una = self.escenes(doc)[0]
        for camp, valor in (("pov", "a; b"), ("sinopsi", "fi -->"), ("data", "ahir"), ("tancat", True), ("id", "x")):
            with self.assertRaises(md.ValorNoValid, msg=(camp, valor)):
                md.posa_escena(doc.cos, una, camp, valor)
        cos = md.posa_escena(doc.cos, una, "personatges", ["Anna", " Neus "])
        self.assertIn("personatges: Anna, Neus -->", cos)


if __name__ == "__main__":
    unittest.main()


class AlDisc(AmbCopia):
    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def capitol(self, nom):
        return next(c for c in self.p.capitols if c.cami.name == nom)

    def test_capitol_i_escena(self):
        c = self.capitol("10-lorem-ipsum.md")
        abans = c.cami.read_bytes()
        carpeta = self.projecte / ".versions" / "manuscrit"
        ja_hi_eren = set(carpeta.glob("10-lorem-ipsum.*"))
        self.assertTrue(md.aplica(self.projecte, c, None, "pov", "Neus"))
        self.assertIn(b"pov: Neus\n", c.cami.read_bytes())
        self.assertEqual(c.capcalera.text_de("pov"), "Neus")
        self.assertTrue(md.aplica(self.projecte, c, 1, "lloc", "El pou"))
        self.assertIn(b"sinopsi: Una escena sense pov propi; lloc: El pou -->", c.cami.read_bytes())
        self.assertFalse(md.aplica(self.projecte, c, 1, "lloc", "El pou"))
        # Una sola instantània: la del primer desat, amb l'original.
        noves = set(carpeta.glob("10-lorem-ipsum.*")) - ja_hi_eren
        self.assertEqual([i.read_bytes() for i in noves], [abans])
        with self.assertRaises(md.ValorNoValid):
            md.aplica(self.projecte, c, 7, "lloc", "x")

    def test_tancat(self):
        c = self.capitol("20-dolor-sit.md")
        abans = c.cami.read_bytes()
        with self.assertRaises(CapitolTancat):
            md.aplica(self.projecte, c, None, "pov", "Anna")
        with self.assertRaises(CapitolTancat):
            md.aplica(self.projecte, c, None, "tancat", False)
        self.assertEqual(c.cami.read_bytes(), abans)
        self.assertTrue(md.aplica(self.projecte, c, None, "tancat", False, permet_tancat=True))
        self.assertFalse(c.tancat)
        self.assertTrue(md.aplica(self.projecte, c, None, "tancat", True))  # tancar no demana permís
        self.assertTrue(c.tancat)

    def test_canvis_sense_desar_i_canvis_al_disc(self):
        c = self.capitol("10-lorem-ipsum.md")
        c.document.cos += "x"
        with self.assertRaises(CalDesar):
            md.aplica(self.projecte, c, None, "pov", "Neus")
        c.document = Document.de_text(c.original)
        c.cami.write_text(c.cami.read_text(encoding="utf-8").replace("Mas Roig", "Can Roig"), encoding="utf-8", newline="\n")  # un altre programa
        md.aplica(self.projecte, c, None, "pov", "Neus")
        text = c.cami.read_text(encoding="utf-8")
        self.assertIn("lloc: Can Roig\n", text)  # no es perd el canvi extern
        self.assertIn("pov: Neus\n", text)
