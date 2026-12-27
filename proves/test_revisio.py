import unittest

from noto.nucli import revisio as rv

TEXT = (
    "---\ntitol: x\nnota: TODO no compta\n---\n"
    "El gat {++negre ++}dorm {--molt --}poc. {~~ahir~>avui~~} {==ressalt==}{>>i ara?<<} TODO revisar\n"
    "Una dada [?] i %%nota TODO%% `{++codi++}` <!-- {--no--} --> {>>sol<<} {==groc==}.\n"
)


def resolt(text, tipus, accepta=True):
    m = next(m for m in rv.troba(text) if m.tipus == tipus)
    return rv.aplica(text, [rv.resol(text, m, accepta)])


class Troba(unittest.TestCase):
    def test_tipus_i_ordre(self):
        ms = rv.troba(TEXT)
        self.assertEqual([m.tipus for m in ms], [
            "afegit", "tret", "substitucio", "comentari", "todo", "dubte", "nota", "comentari", "ressalt"])
        self.assertEqual([m.linia for m in ms], [5, 5, 5, 5, 5, 6, 6, 6, 6])
        subst = ms[2]
        self.assertEqual((subst.text, subst.nou), ("ahir", "avui"))
        comentari = ms[3]
        self.assertEqual((comentari.text, comentari.sobre), ("i ara?", "ressalt"))
        self.assertEqual(ms[4].text, "revisar")
        self.assertEqual(ms[5].text, "Una dada")
        self.assertEqual(ms[6].text, "nota TODO")
        for m in ms:
            self.assertEqual(TEXT[m.inici], "{" if m.tipus in ("afegit", "tret", "substitucio", "comentari", "ressalt")
                             else TEXT[m.inici])

    def test_ni_capcalera_ni_codi_ni_comentaris(self):
        self.assertEqual(rv.troba("---\ntitol: TODO\n---\n`TODO` <!-- [?] -->\n```\n{++a++}\n```\n"), [])

    def test_no_passa_de_paragraf(self):
        self.assertEqual(rv.troba("{++a\n\nb++}"), [])
        self.assertEqual(len(rv.troba("{++a\nb++}")), 1)

    def test_al_vault_nomes_les_per_a_mi(self):
        """Al vault de recerca, la revisió no compta: només les marques per a mi (§17)."""
        text = "Un {++afegit++} i {==ressalt==}{>>i TODO<<} %%nota%% TODO mirar i una dada [?].\n"
        self.assertEqual([m.tipus for m in rv.troba(text, vault=True)], ["nota", "todo", "dubte"])
        self.assertEqual(len(rv.troba(text)), 5)

    def test_a_la_posicio(self):
        ms = rv.troba("ab {++cd++} ef")
        self.assertIsNone(rv.a_la_posicio(ms, 1))
        self.assertIs(rv.a_la_posicio(ms, 3), ms[0])
        self.assertIs(rv.a_la_posicio(ms, 11), ms[0])  # just al final


class Resol(unittest.TestCase):
    def test_revisio(self):
        t = "El gat {++negre ++}dorm."
        self.assertEqual(resolt(t, "afegit"), "El gat negre dorm.")
        self.assertEqual(resolt(t, "afegit", False), "El gat dorm.")
        t = "Dorm {--molt --}poc."
        self.assertEqual(resolt(t, "tret"), "Dorm poc.")
        self.assertEqual(resolt(t, "tret", False), "Dorm molt poc.")
        t = "Va ser {~~ahir~>avui~~}."
        self.assertEqual(resolt(t, "substitucio"), "Va ser avui.")
        self.assertEqual(resolt(t, "substitucio", False), "Va ser ahir.")

    def test_espais(self):
        self.assertEqual(resolt("El gat {++negre++} dorm.", "afegit", False), "El gat dorm.")
        self.assertEqual(resolt("Dorm {--molt--}.", "tret"), "Dorm.")
        self.assertEqual(resolt("{--Ja--} dorm.", "tret"), "dorm.")

    def test_comentaris_i_ressalt_deixen_el_text(self):
        self.assertEqual(resolt("Un {==gat==}{>>quin?<<} negre.", "comentari"), "Un gat negre.")
        self.assertEqual(resolt("Un gat {>>quin?<<} negre.", "comentari"), "Un gat negre.")
        self.assertEqual(resolt("Un {==gat==} negre.", "ressalt", False), "Un gat negre.")

    def test_per_a_mi(self):
        self.assertEqual(resolt("Una dada [?] i prou.", "dubte"), "Una dada i prou.")
        self.assertEqual(resolt("Fi %%nota%% ara.", "nota"), "Fi ara.")
        self.assertEqual(resolt("TODO revisar\n", "todo"), "revisar\n")
        self.assertEqual(resolt("Text. TODO\n", "todo"), "Text.\n")

    def test_dubte_en_una_llista(self):
        """`- [?] …` és un dubte sobre l'element, no una tasca: es llista amb el que diu."""
        for linia, text in (("- [?] Era a Delft?", "Era a Delft?"), ("  1. [?] Any", "Any"), ("> * [?] Cita", "Cita"),
                            ("- [?]", ""), ("- Era a Delft [?]", "- Era a Delft")):
            self.assertEqual([(m.tipus, m.text) for m in rv.troba(linia + "\n", vault=True)], [("dubte", text)], linia)
        self.assertEqual(resolt("- [?] Era a Delft?\n", "dubte"), "- Era a Delft?\n")

    def test_totes(self):
        t = "A {++b ++}c {--d --}e {~~f~>g~~} {>>h<<} TODO\n"
        ms = rv.troba(t)
        self.assertEqual(rv.resol_totes(t, ms), "A b c e g {>>h<<} TODO\n")
        self.assertEqual(rv.resol_totes(t, ms, False), "A c d e f {>>h<<} TODO\n")
        self.assertEqual(rv.resol_totes("x {++a++} {++b++} y", rv.troba("x {++a++} {++b++} y"), False), "x y")
