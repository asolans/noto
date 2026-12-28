import unittest

from noto.nucli import escenes_ops as eo
from noto.nucli.document import Document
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


class Cap:
    """Prou de capítol per a les operacions entre fitxers."""

    def __init__(self, text: str):
        self.document = Document.de_text(text)

    @property
    def capcalera(self):
        return self.document.capcalera

    @property
    def titol(self):
        return self.capcalera.text_de("titol")


U = "---\ntitol: U\npov: Anna\nlloc: Casa\n---\n\n# U\n\n### A\n\nUn.\n\n### B\n<!-- lloc: Port -->\n\nDos.\n"
D = "---\ntitol: D\npov: Anna\n---\n\n# D\n\nIntro.\n\n### C\n\nTres.\n"


class MouACapitol(unittest.TestCase):
    def test_al_final_amb_l_heretat_explicit(self):
        u, d = Cap(U), Cap(D)
        r = eo.mou_a_capitol(u, 0, d)
        self.assertEqual(r[u], "---\ntitol: U\npov: Anna\nlloc: Casa\n---\n\n# U\n\n### B\n<!-- lloc: Port -->\n\nDos.\n")
        # el POV és el mateix als dos capítols: no cal escriure'l; el lloc, sí
        self.assertTrue(r[d].endswith("Tres.\n\n### A\n<!-- lloc: Casa -->\n\nUn.\n"), r[d])

    def test_l_ultima_i_al_principi(self):
        u, d = Cap(U), Cap(D)
        r = eo.mou_a_capitol(u, 1, d, al_principi=True)
        self.assertTrue(r[u].endswith("Un.\n"), r[u])
        self.assertIn("Intro.\n\n### B\n<!-- lloc: Port -->\n\nDos.\n\n### C", r[d])

    def test_a_un_capitol_buit_i_amb_crlf(self):
        u, buit = Cap(U.replace("\n", "\r\n")), Cap("---\ntitol: E\n---\n")
        r = eo.mou_a_capitol(u, 1, buit)
        self.assertEqual(r[buit], "---\ntitol: E\n---\n\n### B\n<!-- lloc: Port; pov: Anna -->\n\nDos.\n")
        self.assertTrue(r[u].endswith("\r\n\r\nUn.\r\n"), r[u])
        sense = Cap("")
        self.assertEqual(eo.mou_a_capitol(Cap(U), 0, sense)[sense], "### A\n<!-- pov: Anna; lloc: Casa -->\n\nUn.\n")

    def test_el_mateix_capitol(self):
        u = Cap(U)
        with self.assertRaises(eo.NoEsPot):
            eo.mou_a_capitol(u, 0, u)


class DivideixCapitol(unittest.TestCase):
    def test_les_escenes_al_nou(self):
        u = Cap(U.replace("titol: U\n", "id: u1\ntitol: U\nsinopsi: S\n"))
        vell, nou = eo.divideix_capitol(u, 1, "Nou", "n2")
        self.assertTrue(vell.endswith("### A\n\nUn.\n"), vell)
        self.assertEqual(nou, "---\nid: n2\ntitol: Nou\npov: Anna\nlloc: Casa\n---\n\n# Nou\n\n### B\n<!-- lloc: Port -->\n\nDos.\n")

    def test_no_s_hi_endu_tot(self):
        with self.assertRaises(eo.NoEsPot):
            eo.divideix_capitol(Cap(U), 0, "Nou", "n2")
        vell, _nou = eo.divideix_capitol(Cap(D), 0, "Nou", "n2")
        self.assertTrue(vell.endswith("# D\n\nIntro.\n"), vell)


class Uneix(unittest.TestCase):
    def test_el_preambul_es_torna_escena(self):
        u, d = Cap(U), Cap(D)
        text = eo.uneix(u, d)
        self.assertTrue(text.endswith("Dos.\n\n### D\n\nIntro.\n\n### C\n\nTres.\n"), text)
        # al revés, les escenes de U heretaven un lloc que D no té
        text = eo.uneix(d, u)
        self.assertTrue(text.endswith("Tres.\n\n### A\n<!-- lloc: Casa -->\n\nUn.\n\n### B\n<!-- lloc: Port -->\n\nDos.\n"), text)

    def test_buit(self):
        with self.assertRaises(eo.NoEsPot):
            eo.uneix(Cap(U), Cap("---\ntitol: E\n---\n\n# E\n"))


class CanviaTitol(unittest.TestCase):
    def test_nomes_canvia_el_titol(self):
        for salt in ("\n", "\r\n"):
            text = salt.join(("---", "titol: U", "---", "", "### Una ##", "<!-- pov: Anna -->", "Text", "", "### Dues"))
            nou = eo.canvia_titol(text, 0, " Altra  cosa ")
            self.assertEqual(nou, text.replace("### Una ##", "### Altra cosa ##"))
            self.assertEqual(eo.canvia_titol(text, 1, "Fi"), text.replace("### Dues", "### Fi"))
        for index, titol in ((0, " "), (2, "x")):
            with self.assertRaises(eo.NoEsPot):
                eo.canvia_titol(text, index, titol)


if __name__ == "__main__":
    unittest.main()


class Fals:
    """Un element amb camí, títol i text, per resoldre enllaços sense projecte."""

    def __init__(self, tija, titol):
        from pathlib import Path
        self.cami = Path(f"/p/manuscrit/{tija}.md")
        self.titol = titol


class ReescriuEnllacos(unittest.TestCase):
    def setUp(self):
        self.u, self.d, self.f = Fals("10-u", "U"), Fals("20-d", "D"), Fals("anna", "Anna")
        noms = {"u": self.u, "10-u": self.u, "d": self.d, "20-d": self.d, "anna": self.f}
        self.resol = lambda desti: noms.get(desti.strip().lower())
        self.t = eo.Trasllat(self.u, self.d, {"b"})

    def r(self, text, propi, rangs=()):
        return eo.reescriu_enllacos(text, propi, self.t, self.resol, rangs)

    def test_d_una_fitxa(self):
        text = "---\ntitol: Anna\n---\n[[U#B]], [[10-u#B|aquí]], [[U#A]], ![[U#B]] i [[U#^bloc]].\n"
        nou, n = self.r(text, self.f)
        self.assertEqual(nou, "---\ntitol: Anna\n---\n[[D#B]], [[20-d#B|aquí]], [[U#A]], ![[D#B]] i [[U#^bloc]].\n")
        self.assertEqual(n, 3)

    def test_dins_del_capitol_d_origen(self):
        text = "### A\n\n[[#B]] i [[#A]].\n\n### B\n\n[[#A]] i [[#B]].\n"
        rangs = eo.rangs_d_escenes(text, 1, 2)
        nou, n = self.r(text, self.u, rangs)
        # Al que es queda, [[#B]] porta a D; a la que se'n va, [[#A]] porta a U i [[#B]] no canvia.
        self.assertEqual(nou, "### A\n\n[[D#B]] i [[#A]].\n\n### B\n\n[[U#A]] i [[#B]].\n")
        self.assertEqual(n, 2)

    def test_en_unir(self):
        t = eo.Trasllat(self.u, self.d, None, seccio_del_capitol="U")
        text = "[[U]], [[U|el primer]], [[U#B]] i [[d#X]].\n"
        nou, n = eo.reescriu_enllacos(text, self.f, t, self.resol)
        self.assertEqual(nou, "[[D#U]], [[D#U|el primer]], [[D#B]] i [[d#X]].\n")
        sense = eo.Trasllat(self.u, self.d, None)
        self.assertEqual(eo.reescriu_enllacos("[[U]]\n", self.f, sense, self.resol)[0], "[[D]]\n")

    def test_capitol_nou(self):
        nou = eo.NouCapitol("Segona part")
        t = eo.Trasllat(self.u, nou, {"b"})
        self.assertEqual(eo.reescriu_enllacos("[[u#B]]\n", self.f, t, self.resol)[0], "[[Segona part#B]]\n")
