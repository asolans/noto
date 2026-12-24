"""Els valors suggerits als camps de la capçalera (`noto/nucli/valors.py`; `01 - Format.md`, §6 quater)."""

import unittest

from noto.nucli.camps import de_capcalera
from noto.nucli.capcalera import Capcalera
from noto.nucli.valors import camp, camp_escena, d_estats, proposa, text_per_escriure, tram_estat


def nota(*linies):
    return de_capcalera(Capcalera(["---\n", *(l + "\n" for l in linies), "---\n"]))


def al_camp(linia, columna=None, seguent=None):
    linies = ["---\n", linia + "\n"] + ([seguent + "\n"] if seguent else []) + ["tipus: fet\n", "---\n"]
    return camp(linies, 1, len(linia) if columna is None else columna)


class OnEsElCursor(unittest.TestCase):
    def test_el_valor(self):
        c = al_camp("certesa: segura", 12)
        self.assertEqual((c.clau, c.inici, c.fi, c.escrit, c.valor, c.tipus),
                         ("certesa", 8, 15, "seg", "segura", "fet"))

    def test_buit_i_amb_cometes(self):
        for linia in ("abast:", "abast: ", 'abast: ""', 'abast: "'):
            c = al_camp(linia)
            self.assertEqual((c.inici, c.escrit, c.valor), (6, "", ""), linia)
        self.assertEqual(al_camp('estat: "per l').escrit, "per l")

    def test_el_comentari_es_conserva(self):
        self.assertEqual(al_camp("certesa: segura # vist", 10).fi, 15)
        self.assertIsNone(al_camp("certesa: segura # vist"))
        self.assertEqual(al_camp("certesa: # vist", 8).fi, 8)

    def test_on_no_n_hi_ha(self):
        self.assertIsNone(al_camp("certesa: segura", 3))  # la clau
        for linia in ("llocs: []", "llocs: [a, b]", "tags: a", "aliases:", 'font: "[[Llibre]]"', "font: [[Lli",
                      "text: |", "# comentari"):
            self.assertIsNone(al_camp(linia), linia)
        self.assertIsNone(al_camp("llocs:", seguent="- Delft"))
        self.assertIsNone(al_camp("llocs:", seguent="  - Delft"))
        self.assertIsNone(camp(["---\n", "a: b\n", "---\n"], 2, 3))

    def test_la_darrera_clau(self):  # el `---` de sota no és un element d'una llista
        self.assertIsNotNone(camp(["---\n", "a: b\n", "---\n"], 1, 4))


class QuinsValors(unittest.TestCase):
    def noms(self, notes, clau, tipus=""):
        s, tancat = proposa(notes, clau, tipus)
        return [x.nom for x in s], tancat

    def test_del_mateix_tipus_els_mes_usats_primer(self):
        notes = [nota("tipus: font", "estat: llegida")] * 2 + [nota("tipus: font", "estat: consultada")] * 3 \
            + [nota("tipus: pregunta", "estat: oberta")] * 4
        self.assertEqual(self.noms(notes, "estat", "font"), (["consultada", "llegida"], True))
        self.assertEqual(self.noms(notes, "Estat", "Pregunta"), (["oberta"], True))
        self.assertEqual(self.noms(notes, "tipus", "font"), (["font", "pregunta"], True))
        # cap nota d'aquest tipus: els de totes
        self.assertEqual(self.noms(notes, "estat", "tema")[0], ["oberta", "consultada", "llegida"])
        self.assertEqual([s.detall for s in proposa(notes, "estat", "font")[0]], ["3", "2"])

    def test_la_mateixa_paraula_un_sol_cop(self):
        notes = [nota("c: Segura"), nota("c: segura"), nota("c: segura")]
        self.assertEqual(self.noms(notes, "c"), (["segura"], True))

    def test_oberts(self):
        self.assertFalse(self.noms([nota(f"titol: T{i}") for i in range(5)], "titol")[1])
        self.assertEqual(self.noms([nota("data: 1654-10-12")] * 5, "data"), ([], False))
        self.assertEqual(self.noms([nota('font: "[[A]]"')] * 5, "font"), ([], False))
        self.assertEqual(self.noms([nota("llocs: [a]")] * 5, "llocs"), ([], False))
        self.assertEqual(self.noms([], "x"), ([], False))
        self.assertTrue(self.noms([nota("prioritat: 1"), nota("prioritat: 2"), nota("prioritat: 2"),
                                   nota("prioritat: 1")], "prioritat")[1])

    def test_el_que_s_escriu(self):
        self.assertEqual(text_per_escriure("per llegir"), " per llegir")
        self.assertEqual(text_per_escriure("a: b"), ' "a: b"')
        self.assertEqual(text_per_escriure("no", escena=True), " no")  # el comentari no és YAML


class Estats(unittest.TestCase):
    """L'estat dels documents del projecte: de la seva llista."""

    ESCENA = "<!-- pov: Neus; estat: a mitges; lloc: El pou -->"

    def test_el_comentari_d_una_escena(self):
        inici = self.ESCENA.index("a mitges")
        c = camp_escena(self.ESCENA, inici + 3)
        self.assertEqual((c.clau, c.escrit, c.valor, self.ESCENA[c.inici:c.fi]), ("estat", "a m", "a mitges", " a mitges"))
        self.assertIsNone(camp_escena(self.ESCENA, inici - 8))  # la clau
        self.assertIsNone(camp_escena("<!-- un comentari -->", 8))
        buit = "<!-- estat: -->"
        c = camp_escena(buit, buit.index(" -->"))
        self.assertEqual((c.valor, c.inici, c.fi), ("", 11, 11))

    def test_on_es_l_estat(self):
        for linia, escena, valor in (("estat: final  # vist", False, "final"), ('estat: "a mitges"', False, "a mitges"),
                                     (self.ESCENA, True, "a mitges")):
            inici, fi, v = tram_estat(linia, escena)
            self.assertEqual((v, linia[inici:fi].strip('"')), (valor, valor))
        self.assertIsNone(tram_estat("estat:"))
        self.assertIsNone(tram_estat("estats: [a, b]"))
        self.assertIsNone(tram_estat("<!-- pov: Neus -->", True))

    def test_en_l_ordre_del_projecte(self):
        self.assertEqual([s.valor for s in d_estats(["revisat", "esborrany"])], ["revisat", "esborrany"])


if __name__ == "__main__":
    unittest.main()
