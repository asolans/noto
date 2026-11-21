import unittest

from noto.nucli import notes_peu as np


def aplica(text: str, ins: np.Insercio) -> str:
    """El text nou amb el cursor (`|`) on queda."""
    for pos, tros in ins.trossos:
        text = text[:pos] + tros + text[pos:]
    return text[: ins.cursor] + "|" + text[ins.cursor:]


def salta(text: str) -> str:
    """Salta des del cursor (`|`) i torna el text amb el cursor nou."""
    pos = text.index("|")
    text = text.replace("|", "")
    s = np.salta(text, pos)
    if s is None:
        return None
    if s.insercio is not None:
        return aplica(text, s.insercio)
    return text[: s.posicio] + "|" + text[s.posicio:]


class ProvaInsereix(unittest.TestCase):
    def test_primera_nota(self):
        t = "Un paràgraf.\n"
        self.assertEqual(aplica(t, np.insereix(t, 11)), "Un paràgraf[^1].\n\n[^1]: |\n")

    def test_sense_salt_final_i_text_buit(self):
        self.assertEqual(aplica("Hola", np.insereix("Hola", 4)), "Hola[^1]\n\n[^1]: |\n")
        self.assertEqual(aplica("", np.insereix("", 0)), "[^1]\n\n[^1]: |\n")

    def test_seguent_numero_i_definicions_juntes(self):
        t = "A.[^1] B.[^3]\n\n[^1]: u\n[^3]: tres\n"
        self.assertEqual(aplica(t, np.insereix(t, 3)), "A.[^1][^4] B.[^3]\n\n[^1]: u\n[^3]: tres\n[^4]: |\n")

    def test_les_etiquetes_amb_nom_no_compten(self):
        t = "A[^nota].\n\n[^nota]: x\n"
        self.assertEqual(np.etiqueta_nova(t), "1")

    def test_cursor_a_les_linies_buides_del_final(self):
        t = "Text.\n\n\n"
        self.assertEqual(aplica(t, np.insereix(t, len(t))), "Text.[^1]\n\n[^1]: |\n\n\n")

    def test_despres_dun_paragraf_sagnat_cal_linia_buida(self):
        t = "A[^1].\n\n[^1]: u\n\n    dos\n"
        self.assertEqual(aplica(t, np.insereix(t, 1)), "A[^2][^1].\n\n[^1]: u\n\n    dos\n\n[^2]: |\n")


class ProvaSalta(unittest.TestCase):
    T = "Abans[^1] i després[^2].\n\nMés text.\n\n[^1]: La primera.\n[^2]: La segona\ncontinua.\n\n    I un altre paràgraf.\n"

    def test_de_la_marca_a_la_nota(self):
        r = salta(self.T.replace("[^1]", "[^|1]", 1))
        self.assertTrue(r.endswith("[^1]: |La primera.\n[^2]: La segona\ncontinua.\n\n    I un altre paràgraf.\n"))
        # just després de la marca també
        r = salta(self.T.replace("[^2]", "[^2]|", 1))
        self.assertIn("[^2]: |La segona", r)

    def test_de_la_nota_al_text(self):
        for cursor in ("La se|gona", "conti|nua", "I un| altre", "[^|2]: La"):
            with self.subTest(cursor):
                t = self.T.replace(cursor.replace("|", ""), cursor, 1)
                self.assertTrue(salta(t).startswith("Abans[^1] i després[^2]|."))

    def test_fora_de_cap_nota(self):
        self.assertIsNone(salta(self.T.replace("Més", "M|és")))
        self.assertIsNone(salta("Text sense notes|.\n"))

    def test_nota_que_no_es_cita(self):
        self.assertIsNone(salta("Text.\n\n[^1]: sola|\n"))

    def test_marca_sense_nota_la_crea(self):
        self.assertEqual(salta("Text[^5|].\n"), "Text[^5].\n\n[^5]: |\n")

    def test_codi_no_compta(self):
        t = "`[^1]` i ara|\n\n```\n[^2]: no\n```\n"
        self.assertEqual(np.marques(t.replace("|", "")), [])
        self.assertEqual(np.definicions(t.replace("|", "")), [])

    def test_la_definicio_no_es_una_marca(self):
        t = "A[^1].\n\n[^1]: x\n"
        self.assertEqual([m.inici for m in np.marques(t)], [1])

    def test_fabula_lorem(self):
        from .base import FABULA_LOREM
        t = (FABULA_LOREM / "manuscrit" / "10-lorem-ipsum.md").read_text(encoding="utf-8")
        pos = t.index("[^1]") + 2
        d = np.salta(t, pos).posicio
        self.assertTrue(t[d:].startswith("Excepteur"))
        self.assertEqual(np.salta(t, d + 3).posicio, pos + 2)


class ProvaRenumera(unittest.TestCase):
    def test_despres_de_treure_una_nota_del_mig(self):
        t = "A[^1] B[^3] C[^4].\n\n[^1]: u\n[^3]: tres\n[^4]: quatre\n"
        self.assertEqual(np.renumera(t), "A[^1] B[^2] C[^3].\n\n[^1]: u\n[^2]: tres\n[^3]: quatre\n")

    def test_per_ordre_d_aparicio_i_definicions_ordenades(self):
        t = "A[^2] B[^1].\n\n[^1]: u\n\n[^2]: dos\n\n    segon paràgraf\n"
        self.assertEqual(np.renumera(t), "A[^1] B[^2].\n\n[^1]: dos\n\n    segon paràgraf\n\n[^2]: u\n")

    def test_noms_cites_repetides_i_sense_cita(self):
        t = "A[^5] B[^font] C[^5] D[^9].\n\n[^5]: x\n[^font]: f\n[^9]: y\n[^7]: sola\n"
        self.assertEqual(np.renumera(t), "A[^1] B[^font] C[^1] D[^2].\n\n[^1]: x\n[^font]: f\n[^2]: y\n[^3]: sola\n")

    def test_definicions_escampades_no_es_mouen(self):
        t = "A[^2].\n\n[^2]: dos\n\nB[^1].\n\n[^1]: u\n"
        self.assertEqual(np.renumera(t), "A[^1].\n\n[^1]: dos\n\nB[^2].\n\n[^2]: u\n")

    def test_ja_en_ordre(self):
        t = "A[^1].\n\n[^1]: u\n"
        self.assertEqual(np.renumera(t), t)


if __name__ == "__main__":
    unittest.main()
