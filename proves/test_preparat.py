"""Els textos preparats un sol cop per a la cerca, les mencions i les etiquetes (§32)."""

import unittest

from noto.nucli import etiquetes as et
from noto.nucli.cerca import Opcions
from noto.nucli.document import Document, capcalera_de
from noto.nucli.enllacos import troba as troba_enllacos
from noto.nucli.marques import zones as calcula_zones
from noto.nucli.preparat import Preparat, Preparats

TEXTOS = [
    "",
    "sense capçalera\n#etiqueta i [[Enllaç]]\n",
    "---\ntags: [a, b/c]\nany: 1650\n---\n# Títol\n\n#cos `#codi` [[Nota#Secció|text]] [x](#no)\n",
    "---\r\ntitol: amb CRLF\r\n...\r\ncos #e\r\n",
    "---\nsense tancar\n#no és capçalera\n",
    "----\nno és capçalera\n",
    "---",
    "---\n---\n#buida\n",
    "#al principi\n<!-- #comentari -->\n```\n#bloc\n```\n#final",
]


class CapcaleraDe(unittest.TestCase):
    def test_la_mateixa_que_document(self):
        for text in TEXTOS:
            with self.subTest(text=text):
                self.assertEqual(capcalera_de(text).text(), Document.de_text(text).capcalera.text())


class PreparatTest(unittest.TestCase):
    def test_com_calcular_ho_a_part(self):
        for text in TEXTOS:
            with self.subTest(text=text):
                p = Preparat(text)
                document = Document.de_text(text)
                self.assertEqual(p.desplacament, document.desplacament)
                self.assertEqual(list(p.zones), list(calcula_zones(document.cos)))
                self.assertEqual(p.enllacos, troba_enllacos(document.cos))
                desp = document.desplacament
                antigues = et.de_capcalera(document) + [
                    et.Etiqueta(e.nom, e.inici + desp, e.fi + desp) for e in et.del_cos(document.cos)]
                self.assertEqual(et.de_preparat(p), antigues)

    def test_el_plegat_es_comparteix(self):
        p = Preparat("Un Pou")
        c = p.cercador()
        self.assertIs(p.cercador(), c)
        self.assertIs(p.cercador(Opcions(paraula=True)).plegat, c.plegat)
        self.assertIsNot(p.cercador(Opcions(majuscules=True)).plegat, c.plegat)
        self.assertEqual(c.troba("pou"), [(3, 6)])

    def test_preparats(self):
        pr = Preparats()
        a = pr.de("a", "text")
        self.assertIs(pr.de("a", "text"), a)
        self.assertTrue(pr.te("a", "text"))
        self.assertIsNot(pr.de("a", "altre"), a)
        pr.de("b", "b")
        pr.oblida(["b"])
        self.assertEqual(len(pr), 1)
        pr.oblida()
        self.assertEqual(len(pr), 0)


if __name__ == "__main__":
    unittest.main()
