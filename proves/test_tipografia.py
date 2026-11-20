import unittest

from noto.nucli.tipografia import Substitucio, substitucio


def escriu(text: str) -> str:
    """Simula escriure `text` caràcter a caràcter amb la tipografia activa."""
    linia = ""
    for c in text:
        linia += c
        s = substitucio(linia)
        if s is not None:
            linia = linia[: -s.llargada] + s.text
    return linia


class Tipografia(unittest.TestCase):
    def casos(self, casos):
        for entrada, esperat in casos:
            self.assertEqual(escriu(entrada), esperat, repr(entrada))

    def test_cometes(self):
        self.casos([
            ('Va dir "hola".', "Va dir «hola»."),
            ('"Sí"', "«Sí»"),
            ('("entre")', "(«entre»)"),
            ('Ella: "No."', "Ella: «No.»"),
        ])

    def test_apostrof(self):
        self.casos([
            ("l'Anna i d'aigua", "l’Anna i d’aigua"),
            ("digues-m'ho", "digues-m’ho"),
            ("'cita'", "‘cita’"),
        ])

    def test_punts_suspensius(self):
        self.casos([("I doncs...", "I doncs…"), ("....", "…."), ("a.b", "a.b")])

    def test_guio_llarg(self):
        self.casos([
            ("--Hola --va dir--.", "—Hola —va dir—."),
            ("Un -- dos", "Un — dos"),
            ("---", "---"),
            ("|---|", "|---|"),
            ("{--tret--}", "{--tret--}"),
            ("<!-- nota -->", "<!-- nota -->"),
            ("- llista", "- llista"),
        ])

    def test_contextos_literals(self):
        self.casos([
            ('`codi "x" ...`', '`codi "x" ...`'),
            ("[[l'Anna]]", "[[l'Anna]]"),
            ("[[l'Anna]] i l'Anna", "[[l'Anna]] i l’Anna"),
            ('<!-- "x" -->', '<!-- "x" -->'),
            ("https://example.com/a--b...", "https://example.com/a--b..."),
            ("[text](http://x.cat/l'a)", "[text](http://x.cat/l'a)"),
        ])

    def test_resultat(self):
        self.assertEqual(substitucio('a "'), Substitucio(1, "«"))
        self.assertIsNone(substitucio("a"))
        self.assertIsNone(substitucio(""))


if __name__ == "__main__":
    unittest.main()
