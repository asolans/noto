import unittest
from pathlib import Path

from noto.nucli import mencions as mn


class Troba(unittest.TestCase):
    """Enllaços que porten al document i mencions sense enllaç (§28)."""

    def setUp(self):
        self.objectiu = "anna"
        self.desti = {"Anna": "anna", "Anna Puig": "anna", "anna-puig": "anna", "Neus": "neus"}

    def troba(self, textos, noms=("Anna Puig", "Anna"), m=None, **kw):
        m = m or mn.Mencions()
        return m.troba(self.objectiu, mn.noms(noms[0], noms[1:]), textos,
                       lambda d: d in self.desti, lambda d, _f: self.desti.get(d), **kw)

    def test_enllacos_i_mencions(self):
        textos = [
            ("anna", "---\ntitol: Anna Puig\n---\nJo, l'Anna.\n"),  # l'objectiu no compta
            ("c1", "---\npov: Anna\n---\n# U\n\nL'[[Anna]] i la [[Neus]]. Anna Puig riu; ANNA calla.\n"),
            ("c2", "Res.\n<!-- Anna -->\n`Anna`\n[[anna-puig|la noia]]\n"),
        ]
        r = self.troba(textos)
        self.assertEqual([(x.font, x.context.trobat) for x in r.enllacos],
                         [("c1", "[[Anna]]"), ("c2", "[[anna-puig|la noia]]")])
        # Ni la capçalera, ni dins d'un enllaç, ni el comentari ni el codi; «Anna Puig» abans que «Anna».
        self.assertEqual([(x.font, x.context.trobat) for x in r.sense_enllac],
                         [("c1", "Anna Puig"), ("c1", "ANNA")])
        primera = r.sense_enllac[0]
        self.assertEqual(textos[1][1][primera.inici:primera.fi], "Anna Puig")
        self.assertEqual(primera.context.linia, 6)
        self.assertEqual((r.total_enllacos, r.total_sense_enllac), (2, 2))

    def test_enllacos_de_la_capcalera(self):
        textos = [
            ("c1", '---\nfont: "[[Anna]]"\nllocs: [[Neus]][[anna-puig]]\npersones:\n  - "[[Anna#Vida|ella]]"\n'
                   "# altre: [[Anna]]\npov: Anna\n---\nI al cos, [[Anna]].\n"),
            ("c2", '---\r\nfont: "[[Anna]]"\r\n---\r\ncos\r\n'),
        ]
        r = self.troba(textos)
        # En l'ordre del text; ni el comentari de l'YAML ni el nom sense claudàtors.
        self.assertEqual([(x.font, x.context.trobat) for x in r.enllacos],
                         [("c1", "[[Anna]]"), ("c1", "[[anna-puig]]"), ("c1", "[[Anna#Vida|ella]]"),
                          ("c1", "[[Anna]]"), ("c2", "[[Anna]]")])
        for x in r.enllacos:
            self.assertEqual(dict(textos)[x.font][x.inici:x.fi], x.context.trobat)
        self.assertEqual([x.context.linia for x in r.enllacos], [2, 3, 5, 9, 2])
        self.assertEqual(r.sense_enllac, [])

    def test_accents_i_paraules_senceres(self):
        r = self.troba([("c", "Ànna, Annabel i anna.\n")])
        self.assertEqual([x.context.trobat for x in r.sense_enllac], ["Ànna", "anna"])

    def test_dos_objectius_alhora_es_recorden(self):
        """Una fitxa i la nota d'on ve: anant de l'un a l'altre, no es torna a mirar cada text."""
        m, fets = mn.Mencions(), []
        de_la_font = m._de_la_font
        m._de_la_font = lambda p, font, objectiu, *a: fets.append(objectiu) or de_la_font(p, font, objectiu, *a)
        for objectiu in ("anna", "neus", "anna", "neus", "pere", "neus"):
            m.troba(objectiu, [], [("c", "[[Anna]] [[Neus]]")], lambda d: True, lambda d, _f: self.desti.get(d))
        self.assertEqual(fets, ["anna", "neus", "pere"])

    def test_el_filtre_estalvia_resoldre(self):
        resolts = []
        mn.Mencions().troba("anna", [], [("c", "[[Neus]] [[Anna]] [[Anna]] [[Altre]]")],
                            lambda d: d.startswith("A"), lambda d, f: resolts.append(d) or self.desti.get(d))
        self.assertEqual(resolts, ["Anna", "Altre"])  # un cop per destí i font; Neus, gens

    def test_maxim(self):
        r = self.troba([("c", "Anna. " * 5)], maxim=3)
        self.assertEqual((len(r.sense_enllac), r.total_sense_enllac), (3, 5))

    def test_memoria_cau(self):
        m = mn.Mencions()
        text = "Anna.\n"
        self.troba([("c", text)], m=m)
        preparat = m._cau["c"]
        self.troba([("c", text)], m=m)
        self.assertIs(m._cau["c"], preparat)
        self.troba([("c", "Anna i Anna.\n")], m=m)
        self.assertIsNot(m._cau["c"], preparat)
        m.oblida([])
        self.assertEqual(m._cau, {})

    def test_fonts_del_vault(self):
        p = Path("/v/Persones/Anna.md")
        r = mn.Mencions().troba(p, ["Anna"], [(Path("/v/x.md"), "Diu [[Anna]] i Anna.")],
                                lambda d: True, lambda d, f: p if d == "Anna" else None)
        self.assertEqual((len(r.enllacos), len(r.sense_enllac)), (1, 1))


class Converteix(unittest.TestCase):
    def test_enllac_per(self):
        porta = {"Anna": True, "anna-puig": True}.get
        self.assertEqual(mn.enllac_per("Anna", ["Anna Puig", "anna-puig"], lambda c: bool(porta(c))), "[[Anna]]")
        self.assertEqual(mn.enllac_per("ANNETA", ["Anna Puig", "anna-puig"], lambda c: bool(porta(c))),
                         "[[anna-puig|ANNETA]]")
        self.assertIsNone(mn.enllac_per("x", ["y"], lambda c: False))

    def test_enllaca(self):
        text = "Anna i Anna."
        nou, n = mn.enllaca(text, [(0, 4, "Anna", "[[Anna]]"), (7, 11, "Anna", "[[Anna]]"), (2, 4, "xx", "?")])
        self.assertEqual((nou, n), ("[[Anna]] i [[Anna]].", 2))  # la que ja no hi diu el mateix, no


if __name__ == "__main__":
    unittest.main()
