import unittest

from noto.nucli.format import (CURSIVA, NEGRETA, SALTA, commuta, embolcall, enllac, es_adreca, es_url,
                               enllacos_md, esborra_parell_enllac, tecla_enllac, url_a)


def aplica(linia, inici, fi, signe):
    c = commuta(linia, inici, fi, signe)
    nova = linia[:c.inici] + c.text + linia[c.fi:]
    return nova, nova[c.sel_inici:c.sel_fi]


class Format(unittest.TestCase):
    def test_posa_i_treu(self):
        casos = [
            (("un dos tres", 3, 6, NEGRETA), ("un **dos** tres", "dos")),
            (("un **dos** tres", 5, 8, NEGRETA), ("un dos tres", "dos")),  # el text, sense els **
            (("un **dos** tres", 3, 10, NEGRETA), ("un dos tres", "dos")),  # amb els ** seleccionats
            (("un dos tres", 3, 6, CURSIVA), ("un *dos* tres", "dos")),
            (("un *dos* tres", 4, 7, NEGRETA), ("un ***dos*** tres", "dos")),
            (("un ***dos*** tres", 6, 9, CURSIVA), ("un **dos** tres", "dos")),
            (("un ***dos*** tres", 6, 9, NEGRETA), ("un *dos* tres", "dos")),
            (("un **dos** tres", 5, 8, CURSIVA), ("un ***dos*** tres", "dos")),  # ** no és cursiva
            (("un dos ", 3, 7, NEGRETA), ("un **dos** ", "dos")),  # els espais, a fora
        ]
        for entrada, esperat in casos:
            self.assertEqual(aplica(*entrada), esperat, entrada)

    def test_sense_seleccio(self):
        self.assertEqual(aplica("un dos", 4, 4, CURSIVA), ("un *dos*", "dos"))  # la paraula
        self.assertEqual(aplica("l’avi diu", 2, 2, NEGRETA), ("**l’avi** diu", "l’avi"))
        nova, _sel = aplica("un ", 3, 3, NEGRETA)
        self.assertEqual(nova, "un ****")
        self.assertEqual(commuta("un ", 3, 3, NEGRETA).sel_inici, 5)  # el cursor, al mig


    def test_embolcall(self):
        self.assertEqual(embolcall("*"), ("*", "*"))
        self.assertEqual(embolcall("["), ("[", "]"))
        self.assertEqual(embolcall('"'), ('"', '"'))
        self.assertEqual(embolcall('"', tipografia=True), ("«", "»"))
        self.assertIsNone(embolcall("a"))

    def test_enllac_que_es_tanca(self):
        self.assertEqual(tecla_enllac("vegeu [", "", "["), "[]]")
        self.assertIsNone(tecla_enllac("vegeu [[", "", "["))  # el tercer, no
        self.assertIsNone(tecla_enllac("vegeu [", "]", "["))  # ja hi és
        self.assertIsNone(tecla_enllac("vegeu ", "", "["))
        self.assertEqual(tecla_enllac("[[nom", "]]", "]"), SALTA)
        self.assertIsNone(tecla_enllac("[[nom]] i", "]", "]"))  # no hi ha cap enllaç obert
        self.assertTrue(esborra_parell_enllac("a [[", "]] b"))
        self.assertFalse(esborra_parell_enllac("a [[x", "]]"))

    def test_url(self):
        for si in ("https://exemple.cat/a?b=1", "http://x.y", "mailto:a@b.cat", "  https://x.cat \n"):
            self.assertTrue(es_url(si), si)
        for no in ("exemple.cat", "https://x.cat i més", "text", "https://"):
            self.assertFalse(es_url(no), no)
        self.assertEqual(enllac("Noto", "https://x.cat\n"), "[Noto](https://x.cat)")

    def test_adreca_a_la_columna(self):
        linia = ('Mira [la web](https://ex.org/a_(b) "t") i (https://x.cat/p). o <mailto:a@b.cat> '
                 '[[nota]] [doc](fitxer.md) www.x.cat')
        a = lambda tros, despres=0: url_a(linia, linia.index(tros) + despres)  # noqa: E731
        # Tot l'enllaç de Markdown, també el text i el títol; amb els parèntesis de dins.
        self.assertEqual(a("[la web"), "https://ex.org/a_(b)")
        self.assertEqual(a("web"), "https://ex.org/a_(b)")
        self.assertEqual(a('"t"'), "https://ex.org/a_(b)")
        # Una adreça tal com és: sense els parèntesis del voltant ni el punt del final.
        self.assertEqual(a("https://x.cat"), "https://x.cat/p")
        self.assertEqual(a("x.cat/p", 6), "https://x.cat/p")
        self.assertIsNone(a("x.cat/p", 7))  # el «)»
        self.assertIsNone(a("x.cat/p", 8))  # el «.»
        self.assertEqual(a("<mailto"), "mailto:a@b.cat")
        # Els que no són de fora, no.
        for no in ("Mira", "[[nota", "[doc", "fitxer", "www.x"):
            self.assertIsNone(a(no), no)
        self.assertEqual(url_a("[a](<https://x.cat/a b>)", 1), None)  # amb espais: no és una adreça
        self.assertEqual(url_a("[a](<https://x.cat>)", 1), "https://x.cat")
        self.assertTrue(es_adreca("HTTPS://X.CAT") and es_adreca("ftp://x.cat/f"))
        self.assertFalse(es_adreca("noto-enllac:0") or es_adreca("cap3.xhtml#n12") or es_adreca("https://"))

    def test_enllacos_que_es_pleguen(self):
        linia = ('De [Carlos V](https://es.wikipedia.org/wiki/Carlos_I "Carlos I de España") i '
                 '[Farnesio](https://es.wikipedia.org/wiki/A_\\(1635-1689\\) "A (1635)"), '
                 '[doc](fitxer.md), ![img](a.png), `[codi](x)`, [](buit) i [[nota]].')
        trams = enllacos_md(linia)
        self.assertEqual([linia[e.inici + 1:e.fi_text] for e in trams], ["Carlos V", "Farnesio", "doc"])
        for e in trams:
            self.assertEqual((linia[e.inici], linia[e.fi_text:e.fi_text + 2], linia[e.fi - 1]), ("[", "](", ")"))
        self.assertTrue(linia[trams[1].inici:trams[1].fi].endswith('"A (1635)")'))
        self.assertEqual(enllacos_md("Sense enllaços [ni] (res)."), [])


if __name__ == "__main__":
    unittest.main()
