"""Aplicar una plantilla a una fitxa oberta (`01 - Format.md`, §19 quater)."""

import unittest

from noto.nucli.aplica_plantilla import aplica

PERSONA = """---
tipus: persona
naixement:
tags: []
---

# Carel

*Qui és, en una línia.*

## Biografia

## Com era

### Aspecte

## Fonts
"""


class Capcalera(unittest.TestCase):
    def test_se_substitueix_i_conserva_els_lligams(self):
        r = aplica("---\ntipus: nota\nid: ab12\nnaixement: 1622\naliases: [C, F]\nbuida:\n"
                   "origen: \"Persones/Carel.md\"\n---\n\n# Carel\n", PERSONA, "Carel")
        self.assertTrue(r.text.startswith(
            "---\nid: ab12\ntipus: persona\nnaixement:\ntags: []\norigen: \"Persones/Carel.md\"\n---\n\n# Carel\n"))
        self.assertEqual(r.perduts, [("tipus", "nota"), ("naixement", "1622"), ("aliases", "C, F")])

    def test_si_no_n_hi_havia_s_hi_posa(self):
        r = aplica("# Carel\n\nText.\n", PERSONA, "Carel")
        self.assertTrue(r.text.startswith("---\ntipus: persona\nnaixement:\ntags: []\n---\n\n# Carel\n\nText.\n"))
        self.assertEqual(r.perduts, [])

    def test_una_plantilla_sense_capcalera_no_la_treu(self):
        r = aplica("---\na: 1\n---\nText\n", "## Fonts\n", "Carel")
        self.assertEqual(r.text, "---\na: 1\n---\nText\n\n## Fonts\n")

    def test_les_claus_que_no_s_interpreten_tambe_s_avisen(self):
        r = aplica("---\nx: {a: 1}\n---\n", PERSONA, "Carel")
        self.assertEqual(r.perduts, [("x", "{a: 1}")])

    def test_el_titol_que_nomes_era_a_la_capcalera(self):
        r = aplica("---\ntitol: Carel F.\n---\nText\n", "---\ntipus: x\n---\n\n## A\n", "Carel F.", posa_titol=True)
        self.assertIn("titol: Carel F.\n", r.text)
        self.assertEqual(r.perduts, [])


class Cos(unittest.TestCase):
    def cos(self, text, plantilla=PERSONA, titol="Carel"):
        r = aplica(text, plantilla, titol)
        self.assertEqual(aplica(r.text, plantilla, titol).text, r.text)  # dues vegades, el mateix
        for linia in text.splitlines():
            self.assertIn(linia, r.text.splitlines())  # no es perd res
        return r.text.split("---\n", 2)[2].lstrip("\n") if plantilla.startswith("---") else r.text

    def test_buida(self):
        self.assertEqual(self.cos(""), PERSONA.split("---\n", 2)[2].lstrip("\n"))

    def test_les_seccions_que_falten_al_seu_lloc(self):
        self.assertEqual(
            self.cos("# Carel Fabritius\n\nPintor.\n\n## Propi\n\nMeu.\n\n## Com era\n\nAlt.\n\n### Ulls\n\nBlaus.\n"),
            "# Carel Fabritius\n\nPintor.\n\n## Biografia\n\n## Propi\n\nMeu.\n\n## Com era\n\nAlt.\n\n"
            "### Aspecte\n\n### Ulls\n\nBlaus.\n\n## Fonts\n")

    def test_text_sense_titols(self):
        self.assertEqual(self.cos("Un text.\n\nDos.\n"),
                         "# Carel\n\nUn text.\n\nDos.\n\n## Biografia\n\n## Com era\n\n### Aspecte\n\n## Fonts\n")

    def test_seccions_sense_titol_del_document(self):
        self.assertEqual(self.cos("Un text.\n\n## fonts\n\nParker\n"),
                         "# Carel\n\nUn text.\n\n## Biografia\n\n## Com era\n\n### Aspecte\n\n## fonts\n\nParker\n")

    def test_seccio_buida_agafa_el_text_de_la_plantilla(self):
        self.assertIn("# Carel\n\n*Qui és, en una línia.*\n\n## Bio", self.cos("# Carel\n\n## Biografia\n\nVa néixer.\n"))
        self.assertNotIn("Qui és", self.cos("# Carel\n\nPintor.\n"))

    def test_noms_repetits_dins_de_pares_diferents(self):
        p = "## A\n\n### Notes\n\n## B\n\n### Notes\n"
        self.assertEqual(self.cos("## B\n\n### Notes\n\nx\n", p), "## A\n\n### Notes\n\n## B\n\n### Notes\n\nx\n")

    def test_plantilla_sense_seccions(self):
        self.assertEqual(self.cos("Text", "- [ ] Revisar\n"), "Text\n\n- [ ] Revisar\n")

    def test_codi_i_ratlla_al_comencament(self):
        self.cos("```\n# Carel\n```\n")
        self.cos("# Carel\n\n---\n\nX\n\n---\n")
        self.assertIn("Capítol\n===\n\nText", self.cos("Capítol\n===\n\nText"))

    def test_ja_te_tot(self):
        t = PERSONA.replace("## Fonts\n", "## Fonts\n\nParker")
        self.assertEqual(aplica(t, PERSONA, "Carel").text, t)


if __name__ == "__main__":
    unittest.main()
