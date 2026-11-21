import unittest

from noto.nucli import anotacions as an
from noto.nucli import marques
from noto.nucli.compilacio import _RE_CRITIC, _accepta


def aplica(m: an.Marca, abans="", despres=""):
    """El text amb el cursor (`|`) o la selecció (`[ ]`) on queda."""
    t = m.text
    if m.inici == m.fi:
        return abans + t[: m.inici] + "|" + t[m.inici:] + despres
    return abans + t[: m.inici] + "[" + t[m.inici : m.fi] + "]" + t[m.fi:] + despres


class ProvaMarques(unittest.TestCase):
    def test_sense_seleccio_el_cursor_queda_a_dins(self):
        self.assertEqual(aplica(an.marca(an.AFEGIT)), "{++|++}")
        self.assertEqual(aplica(an.marca(an.TRET)), "{--|--}")
        self.assertEqual(aplica(an.marca(an.RESSALT)), "{==|==}")
        self.assertEqual(aplica(an.marca(an.COMENTARI)), "{>>|<<}")
        self.assertEqual(aplica(an.marca(an.SUBSTITUCIO)), "{~~|~>~~}")
        self.assertEqual(aplica(an.marca(an.NOTA)), "%%|%%")

    def test_amb_seleccio(self):
        self.assertEqual(aplica(an.marca(an.AFEGIT, "molt")), "{++molt++}|")
        self.assertEqual(aplica(an.marca(an.TRET, "molt")), "{--molt--}|")
        self.assertEqual(aplica(an.marca(an.RESSALT, "molt")), "{==molt==}|")
        self.assertEqual(aplica(an.marca(an.NOTA, "molt")), "%%molt%%|")
        # el nou s'escriu just després de la fletxa
        self.assertEqual(aplica(an.marca(an.SUBSTITUCIO, "vell")), "{~~vell~>|~~}")
        # el comentari, sobre el text ressaltat
        self.assertEqual(aplica(an.marca(an.COMENTARI, "Anna")), "{==Anna==}{>>|<<}")

    def test_todo_i_dubte_amb_espais(self):
        self.assertEqual(aplica(an.marca(an.TODO, abans="a"), "a"), "a TODO |")
        self.assertEqual(aplica(an.marca(an.TODO, abans=" "), "a "), "a TODO |")
        self.assertEqual(aplica(an.marca(an.TODO, "la data", " ", "."), "a ", "."), "a TODO la data|.")
        self.assertEqual(aplica(an.marca(an.DUBTE, abans="a"), "Lleida"), "Lleida [?]|")
        self.assertEqual(aplica(an.marca(an.DUBTE, abans=" ", despres="x"), "a ", "x"), "a [?] |x")
        self.assertEqual(aplica(an.marca(an.DUBTE, "1923", " ", ","), "el ", ","), "el 1923 [?]|,")
        self.assertEqual(aplica(an.marca(an.DUBTE)), "[?]|")  # a l'inici del paràgraf

    def test_no_passa_d_un_paragraf_a_un_altre(self):
        with self.assertRaises(an.MarcaImpossible):
            an.marca(an.AFEGIT, "un\n\ndos")
        self.assertEqual(an.marca(an.AFEGIT, "un\ndos").text, "{++un\ndos++}")  # un salt dins del paràgraf
        with self.assertRaises(ValueError):
            an.marca("no-n'hi-ha")

    def test_la_compilacio_les_enten(self):
        for tipus, seleccio, esperat in (
            (an.AFEGIT, "nou", "Text nou."),
            (an.TRET, "vell", "Text ."),
            (an.RESSALT, "seu", "Text seu."),
            (an.COMENTARI, "seu", "Text seu."),
            (an.SUBSTITUCIO, "vell", "Text ."),  # el nou encara no s'ha escrit
        ):
            text = "Text " + an.marca(tipus, seleccio, " ", ".").text + "."
            self.assertEqual(_RE_CRITIC.sub(_accepta, text), esperat, tipus)
        # la nota és una zona que no és prosa (no es compila ni es compta)
        text = "Text " + an.marca(an.NOTA, "privat", " ", ".").text + "."
        self.assertEqual([z.tipus for z in marques.zones(text)], [marques.NOTA])


if __name__ == "__main__":
    unittest.main()
