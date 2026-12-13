import unittest

from noto.nucli import cerca_projecte as cp
from noto.nucli import compilacio as comp
from noto.nucli import etiquetes as et

from .test_compilacio import AmbProjecte


def noms(text):
    return [(e.nom, e.capcalera) for e in et.troba(text)]


class Troba(unittest.TestCase):
    """Les etiquetes del cos i de la capçalera, amb les regles de Phileas (§30)."""

    def test_cos(self):
        text = ("#Delft al principi, #1348 no, #1348a sí, #segle_xiv i #tema/pesta.\n"
                "Ni [[nota#secció]], ni http://x.org/#frag, ni `#codi`, ni (#parentesi), ni «#cometes».\n"
                "<!-- #comentari --> %% #nota %% [un #enllaç](http://x) #català·la\n"
                "# Títol\n## #dins-del-titol\n```\n#bloc\n```\n")
        self.assertEqual([n for n, _c in noms(text)],
                         ["Delft", "1348a", "segle_xiv", "tema/pesta", "català·la", "dins-del-titol"])
        e = et.troba(text)[0]
        self.assertEqual(text[e.inici:e.fi], "#Delft")

    def test_signes_que_tallen(self):
        self.assertEqual([n for n, _c in noms("Va a #Delft, i a #Leiden. I #Haia… i #Gouda’s\n")],
                         ["Delft", "Leiden", "Haia", "Gouda"])

    def test_capcalera(self):
        text = ("---\ntags: -Delft -Habitatge -Taller\netiquetes: [vestimenta, '#capell']\n"
                "tag:\n  - un\n  - dos, tres\ntitol: '#no'\n---\nCos amb #Delft.\n")
        self.assertEqual(noms(text), [
            ("Delft", True), ("Habitatge", True), ("Taller", True), ("vestimenta", True), ("capell", True),
            ("un", True), ("dos", True), ("tres", True), ("Delft", False)])
        for e in et.troba(text):
            self.assertEqual(text[e.inici:e.fi].lstrip("#"), e.nom)

    def test_valor(self):
        self.assertEqual(et.de_valor("a, b c"), ["a", "b", "c"])
        self.assertEqual(et.de_valor(["#a", "-b", "1348"]), ["a", "b"])
        self.assertEqual(et.de_valor(None), [])

    def test_coincideix(self):
        self.assertTrue(et.coincideix("Tema", "tema"))
        self.assertTrue(et.coincideix("tema/pesta", "#Tema"))
        self.assertFalse(et.coincideix("temari", "tema"))
        self.assertFalse(et.coincideix("tema", "tema/pesta"))
        self.assertFalse(et.coincideix("tema", ""))


class Recompte(unittest.TestCase):
    def test_arbre_i_formes(self):
        idx = et.Index()
        textos = [("a", "#Delft i #Delft i #tema/pesta\n"), ("b", "---\ntags: [delft]\n---\n#tema/llana #zeta\n")]
        r = idx.recompte(textos)
        self.assertEqual(r["delft"].nom, "Delft")  # la forma que surt més
        self.assertEqual((r["delft"].total, r["delft"].documents), (3, 2))
        arbre = et.arbre(r)
        self.assertEqual([n.cami for n in arbre], ["Delft", "tema", "zeta"])
        tema = arbre[1]
        self.assertEqual((tema.propi, tema.total, tema.documents), (0, 2, 2))
        self.assertEqual([f.nom for f in tema.fills], ["llana", "pesta"])
        per_freq = et.ordena(arbre, et.FREQUENCIA)
        self.assertEqual([n.cami for n in per_freq], ["Delft", "tema", "zeta"])
        self.assertEqual([n.cami for n in et.filtra(arbre, "pes")], ["tema"])
        self.assertEqual([f.cami for f in et.filtra(arbre, "pes")[0].fills], ["tema/pesta"])
        self.assertEqual([n.cami for n in et.filtra(arbre, "#DÈLFT")], ["Delft"])

    def test_cau(self):
        idx = et.Index()
        text = "#a\n"
        primer = idx.de("x", text)
        self.assertIs(idx.de("x", text), primer)
        self.assertIsNot(idx.de("x", "#b\n"), primer)
        idx.oblida(["y"])
        self.assertEqual(idx._cau, {})


class Cerca(unittest.TestCase):
    """`tag:` a la cerca a tot el projecte (§16)."""

    def test_consulta(self):
        self.assertEqual(et.consulta("tag:Delft"), "Delft")
        self.assertEqual(et.consulta(" TAG: #Delft "), "Delft")
        self.assertEqual(et.consulta("tag:"), "")
        self.assertIsNone(et.consulta("Delft"))

    def test_cerca(self):
        textos = [("a", "---\ntags: [Tema]\n---\nUn #tema/pesta i un tema.\n"), ("b", "Res de #temari.\n")]
        r = cp.cerca(textos, "tag:tema")
        self.assertEqual(r.total, 2)
        self.assertEqual([c.trobat for c in r.documents[0].coincidencies], ["Tema", "#tema/pesta"])
        self.assertEqual(r.documents[0].coincidencies[1].linia, 4)
        self.assertEqual(cp.rangs(textos[0][1], "tag:tema"), [(11, 15), (24, 35)])
        self.assertEqual(cp.cerca(textos, "tag:").total, 0)

    def test_no_se_substitueix(self):
        self.assertEqual(cp.substitueix_text("#a\n", "tag:a", cp.Opcions(), "b"), ("#a\n", 0))


class Compila(AmbProjecte):
    TEXT = "Va a #Delft avui.\n#viatge #habitatge\n#nota al principi.\n\nAmb `#codi`.\n"

    def cos(self, text, **opcions):
        opcions.setdefault("paragrafs", comp.PARAGRAFS_LINIA)
        return super().cos(text, **opcions)

    def test_per_defecte_sense_signe(self):
        self.assertEqual(self.cos(self.TEXT),
                         "Va a Delft avui.\n\nviatge habitatge\n\nnota al principi.\n\nAmb `#codi`.")

    def test_tal_com_son(self):
        self.assertIn("Va a #Delft avui.", self.cos(self.TEXT, etiquetes=et.CONSERVA))

    def test_fora(self):
        self.assertEqual(self.cos(self.TEXT, etiquetes=et.TREU), "Va a avui.\n\nal principi.\n\nAmb `#codi`.")

    def test_perfil(self):
        format_, o = comp.perfil_de_dict({"etiquetes": "treu"})
        self.assertEqual(o.etiquetes, et.TREU)
        self.assertEqual(comp.perfil_de_dict({"etiquetes": "no"})[1].etiquetes, et.SIGNE)
        self.assertEqual(comp.perfil_a_dict("md", comp.Opcions())["etiquetes"], et.SIGNE)

    def test_nota(self):
        p = self.capitols("x\n")
        text = "---\ntags: [a]\n---\nUna #idea.\n"
        self.assertEqual(comp.compila_nota(p.capitols[0], text, titol=False), "Una #idea.")
        self.assertEqual(comp.compila_nota(p.capitols[0], text, titol=False, etiquetes=et.SIGNE), "Una idea.")


if __name__ == "__main__":
    unittest.main()
