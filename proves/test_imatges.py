"""Mida de les imatges `![[…]]` a l'editor (`01 - Format.md`, §6 bis)."""

import unittest

from noto.nucli.imatges import encaixa, esquerra, mida_demanada


class MidaDemanada(unittest.TestCase):
    def test_formes(self):
        self.assertEqual(mida_demanada("200"), (200, None))
        self.assertEqual(mida_demanada("200x100"), (200, 100))
        self.assertEqual(mida_demanada(" 200 x 100 "), (200, 100))
        self.assertEqual(mida_demanada(None), (None, None))
        self.assertEqual(mida_demanada("un retrat"), (None, None))
        self.assertEqual(mida_demanada("0"), (None, None))


class Encaixa(unittest.TestCase):
    def test_natural_si_hi_cap(self):
        self.assertEqual(encaixa((120, 80), (None, None), 470, 400), (120, 80))

    def test_mai_mes_ampla_que_la_columna(self):
        self.assertEqual(encaixa((2000, 600), (None, None), 470, 400), (470, 141))

    def test_mai_mes_alta_que_el_maxim(self):
        self.assertEqual(encaixa((400, 3000), (None, None), 470, 400), (53, 400))

    def test_amplada_demanada_pot_ampliar(self):
        self.assertEqual(encaixa((120, 80), (300, None), 470, 400), (300, 200))

    def test_amplada_demanada_dins_dels_marges(self):
        self.assertEqual(encaixa((120, 80), (900, None), 470, 400), (470, 313))

    def test_amplada_i_alcada_conserven_la_proporcio(self):
        self.assertEqual(encaixa((200, 100), (100, 100), 470, 400), (100, 50))

    def test_sense_lloc(self):
        self.assertIsNone(encaixa((0, 80), (None, None), 470, 400))
        self.assertIsNone(encaixa((120, 80), (None, None), 0, 400))


if __name__ == "__main__":
    unittest.main()


class Esquerra(unittest.TestCase):
    def test_centrada_si_es_mes_estreta(self):
        self.assertEqual(esquerra(470, 120), 175)

    def test_d_un_marge_a_l_altre_si_l_omple(self):
        self.assertEqual(esquerra(470, 470), 0)
        self.assertEqual(esquerra(470, 500), 0)  # mai abans del marge

