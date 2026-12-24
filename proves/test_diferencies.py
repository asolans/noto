import random
import unittest
from unittest import mock

from noto.nucli import diferencies as df
from noto.nucli.diferencies import AFEGIT, IGUAL, TRET, Tram, diferencies


def costats(trams):
    return ("".join(t.text for t in trams if t.tipus != AFEGIT), "".join(t.text for t in trams if t.tipus != TRET))


class Diferencies(unittest.TestCase):
    def test_paraules_dins_d_un_paragraf(self):
        trams = diferencies("La Neus obre la porta.\n\nPlou.\n", "La Neus tanca la porta gran.\n\nPlou.\n")
        self.assertEqual(trams, [
            Tram(IGUAL, "La Neus "), Tram(TRET, "obre"), Tram(AFEGIT, "tanca"), Tram(IGUAL, " la porta"),
            Tram(AFEGIT, " gran"), Tram(IGUAL, ".\n\nPlou.\n")])
        self.assertEqual(df.canvis(trams), 2)

    def test_paraules_seguides_son_un_sol_canvi(self):
        trams = diferencies("A la casa vella del pou hi plou.\n", "A la torre nova del pou hi plou.\n")
        self.assertEqual(df.canvis(trams), 1)
        self.assertIn(Tram(TRET, "casa vella"), trams)

    def test_un_paragraf_refet_surt_sencer(self):
        self.assertEqual(diferencies("Hola, que tal.\n", "Res a veure amb allò.\n"),
                         [Tram(TRET, "Hola, que tal.\n"), Tram(AFEGIT, "Res a veure amb allò.\n")])

    def test_un_paragraf_nou_no_desaparella_els_altres(self):
        trams = diferencies("Un dos.\n\nTres quatre.\n", "Un dos.\n\nNou aquí.\n\nTres i quatre.\n")
        self.assertEqual([t.text for t in trams if t.tipus != IGUAL], ["Nou aquí.\n\n", " i"])

    def test_iguals_i_buits(self):
        self.assertEqual(df.canvis(diferencies("a\n", "a\n")), 0)
        self.assertEqual(diferencies("", ""), [])
        self.assertEqual(diferencies("", "a"), [Tram(AFEGIT, "a")])

    def test_mai_no_es_perd_text(self):
        """Els trams refan sempre els dos textos, també quan el tros es parteix per àncores."""
        atzar = random.Random(7)

        def text():
            return "".join(atzar.choice(["a ", "b ", "c", "Neus ", "\n", "\n\n", ". ", "é", " "])
                           for _ in range(atzar.randint(0, 40)))

        for cost in (df.MAX_COST, 20):
            with mock.patch.object(df, "MAX_COST", cost):
                for _ in range(500):
                    vell = text()
                    nou = atzar.choice([text(), vell[:10] + text() + vell[10:]])
                    self.assertEqual(costats(diferencies(vell, nou)), (vell, nou))

    def test_un_document_llarg_tot_retocat(self):
        """Un canvi a cada paràgraf d'un text llarg: es troben tots, i cap de més."""
        paragrafs = [" ".join(f"mot{n}x{k} de la" for k in range(40)) for n in range(120)]
        vell = "\n\n".join(paragrafs)
        nou = "\n\n".join(p.replace("x20 de la", "x20 d'una", 1) for p in paragrafs)
        trams = diferencies(vell, nou)
        self.assertEqual(df.canvis(trams), 120)
        self.assertEqual({t.text for t in trams if t.tipus == TRET}, {"de la"})


if __name__ == "__main__":
    unittest.main()
