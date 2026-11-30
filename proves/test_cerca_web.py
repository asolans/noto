"""Cerca a Internet el text seleccionat (`01 - Format.md`, §23)."""

import unittest

from noto.nucli import cerca_web as cw


class CercaWeb(unittest.TestCase):
    def test_els_de_fabrica_son_valids(self):
        cercadors = cw.llegeix(cw.CERCADORS_PER_DEFECTE)
        self.assertEqual(len(cercadors), len(cw.CERCADORS_PER_DEFECTE.splitlines()))
        self.assertEqual(cercadors[0].nom, "DuckDuckGo")

    def test_llegeix_en_ordre_i_deixa_estar_el_que_no_s_enten(self):
        text = "\n".join((
            "# un comentari",
            "  Zeta = https://z.example/?q=%s  ",
            "",
            "Sense marca = https://a.example/",
            "Sense lloc = https:///?q=%s",
            "Fitxer = file:///tmp/%s",
            "sense igual https://b.example/?q=%s",
            " = https://c.example/?q=%s",
            "Alfa = https://a.example/cerca?q=%s&lang=ca",
            "zeta = https://repetit.example/?q=%s",
        ))
        self.assertEqual(cw.llegeix(text), [
            cw.Cercador("Zeta", "https://z.example/?q=%s"),
            cw.Cercador("Alfa", "https://a.example/cerca?q=%s&lang=ca"),
        ])

    def test_l_adreca_porta_el_text_codificat(self):
        c = cw.Cercador("Prova", "https://x.example/?q=%s&l=ca")
        self.assertEqual(c.url("l'àvia  & el  nét?"), "https://x.example/?q=l%27%C3%A0via%20%26%20el%20n%C3%A9t%3F&l=ca")

    def test_consulta(self):
        self.assertEqual(cw.consulta("  una\n\ncita llarga\t"), "una cita llarga")
        self.assertEqual(cw.consulta(" \n "), "")
        llarg = "paraula " * 100
        tallat = cw.consulta(llarg)
        self.assertLessEqual(len(tallat), cw.LLARGADA_MAXIMA)
        self.assertTrue(tallat.endswith("paraula"))
        self.assertEqual(len(cw.consulta("x" * 400)), cw.LLARGADA_MAXIMA)


if __name__ == "__main__":
    unittest.main()
