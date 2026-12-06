import unittest

from noto.nucli import escenes_ops as eo
from noto.nucli.escenes import analitza

TEXT = ("---\ntitol: X\n---\n\n# X\n\nPreàmbul.\n\n### A\n<!-- pov: Anna -->\n\nUn.\n\nDos.\n\n"
        "### B\n\nTres.\n")


def titols(text: str) -> list[str]:
    return [e.titol for e in analitza(text).escenes]


class Nova(unittest.TestCase):
    def test_despres_de_l_escena_del_cursor(self):
        r = eo.nova(TEXT, TEXT.index("Un."), "Nova")
        self.assertEqual(titols(r.text), ["A", "Nova", "B"])
        self.assertIn("Dos.\n\n### Nova\n\n\n\n### B", r.text)
        self.assertTrue(r.text[r.cursor:].startswith("\n\n### B"))  # la línia on escriure

    def test_al_final_i_des_del_preambul(self):
        r = eo.nova(TEXT, TEXT.index("Tres"), "Final")
        self.assertTrue(r.text.endswith("Tres.\n\n### Final\n\n"))
        self.assertEqual(r.cursor, len(r.text))
        r = eo.nova(TEXT, TEXT.index("Preàmbul"), "Primera")
        self.assertEqual(titols(r.text), ["Primera", "A", "B"])

    def test_capitol_sense_escenes_ni_salt_final(self):
        self.assertEqual(eo.nova("Text.", 0, "N").text, "Text.\n\n### N\n\n")
        self.assertEqual(eo.nova("", 0, "N").text, "### N\n\n")

    def test_cal_un_titol(self):
        with self.assertRaises(eo.NoEsPot):
            eo.nova(TEXT, 0, "   ")
        self.assertIn("### Dos espais\n", eo.nova(TEXT, 0, " Dos   espais ").text)


class Divideix(unittest.TestCase):
    def test_davant_del_paragraf(self):
        r = eo.divideix(TEXT, TEXT.index("Dos") + 2, "Mig")
        self.assertIn("Un.\n\n### Mig\n\nDos.", r.text)
        self.assertTrue(r.text[r.cursor:].startswith("Dos."))
        self.assertEqual(eo.divideix(TEXT, TEXT.index("Preàmbul"), "P").text.count("### P\n\nPreàmbul."), 1)

    def test_paragraf_de_diverses_linies(self):
        text = "### A\n\nU.\n\nDues\nlínies.\n"
        self.assertEqual(eo.divideix(text, text.index("línies"), "B").text, "### A\n\nU.\n\n### B\n\nDues\nlínies.\n")

    def test_on_no_es_pot(self):
        llista = TEXT.replace("Dos.", "- u\n- dos")
        codi = TEXT.replace("Dos.", "```\ncodi\n```")
        for text, pos in ((TEXT, TEXT.index("Un.")),  # el primer paràgraf de l'escena
                          (TEXT, TEXT.index("# X")),  # el títol del capítol
                          (TEXT, 3),  # la capçalera
                          (TEXT, TEXT.index("\n\nDos") + 1),  # una línia buida
                          (llista, llista.index("dos")), (codi, codi.index("codi"))):
            with self.assertRaises(eo.NoEsPot, msg=repr(text[pos:pos + 10])):
                eo.divideix(text, pos, "x")


class Mou(unittest.TestCase):
    def test_intercanvia_i_torna(self):
        r = eo.mou(TEXT, 0, 1)
        self.assertEqual(titols(r.text), ["B", "A"])
        self.assertTrue(r.text.endswith("### A\n<!-- pov: Anna -->\n\nUn.\n\nDos.\n"))
        self.assertTrue(r.text[r.cursor:].startswith("### A"))
        self.assertEqual(eo.mou(r.text, 1, -1).text, TEXT)

    def test_posa_la_separacio_que_falta(self):
        text = "### A\nU.\n### B\nD."
        self.assertEqual(eo.mou(text, 1, -1).text, "### B\nD.\n\n### A\nU.")

    def test_als_extrems(self):
        for index, pas in ((0, -1), (1, 1), (5, 1)):
            with self.assertRaises(eo.NoEsPot):
                eo.mou(TEXT, index, pas)


if __name__ == "__main__":
    unittest.main()
