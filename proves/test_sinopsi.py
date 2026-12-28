import unittest

from noto.nucli import metadades as md
from noto.nucli import sinopsi as sn
from noto.nucli.document import Document
from noto.nucli.escenes import analitza

TEXT = "Arriba al mas; no l'espera ningú.\n\n  Troba   el pou.\n"


class Sinopsi(unittest.TestCase):
    def test_capitol(self):
        doc = Document.de_text("---\ntitol: U\n---\n\nText\n")
        md.posa_capitol(doc, "sinopsi", TEXT)
        self.assertIn("\nsinopsi: Arriba al mas; no l'espera ningú. ¶ Troba el pou.\n", doc.text())
        rellegit = Document.de_text(doc.text()).capcalera.text_de("sinopsi")
        self.assertEqual(sn.per_mostrar(rellegit), "Arriba al mas; no l'espera ningú.\nTroba el pou.")
        self.assertFalse(md.posa_capitol(doc, "sinopsi", TEXT))

    def test_escena(self):
        cos = "### Una\n<!-- pov: Anna; estat: revisat -->\nText\n"
        nou = md.posa_escena(cos, analitza(cos).escenes[0], "sinopsi", TEXT)
        self.assertIn("<!-- pov: Anna; estat: revisat; sinopsi: Arriba al mas； no l'espera ningú. ¶ Troba el pou. -->\n", nou)
        escena = analitza(nou).escenes[0]
        self.assertEqual(escena.metadades["estat"], "revisat")
        self.assertEqual(sn.per_mostrar(escena.metadades["sinopsi"], escena=True),
                         "Arriba al mas; no l'espera ningú.\nTroba el pou.")
        self.assertEqual(md.posa_escena(nou, escena, "sinopsi", TEXT), nou)
        # Un altre camp no toca la sinopsi, i els altres camps continuen sense admetre el «;».
        self.assertIn("¶ Troba el pou. -->", md.posa_escena(nou, escena, "pov", "Neus"))
        with self.assertRaises(md.ValorNoValid):
            md.posa_escena(nou, escena, "lloc", "a; b")

    def test_una_fletxa_no_tanca_el_comentari(self):
        cos = "### Una\nText\n"
        nou = md.posa_escena(cos, analitza(cos).escenes[0], "sinopsi", "Va --> torna")
        self.assertIn("<!-- sinopsi: Va → torna -->\n", nou)

    def test_formes(self):
        for escena in (False, True):
            desat = sn.per_desar(TEXT, escena)
            self.assertEqual(sn.per_desar(desat, escena), desat)
            self.assertEqual(sn.per_desar(sn.en_una_linia(desat, escena), escena), desat)
            self.assertEqual(sn.per_desar(" \n ¶ \r\n", escena), "")
        self.assertEqual(sn.per_mostrar(None), "")
        self.assertEqual(sn.per_mostrar("Una de sempre"), "Una de sempre")
