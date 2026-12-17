"""Consultes de la cerca a tot el projecte i al vault (`01 - Format.md`, §16 bis)."""

import contextlib
import io
import unittest

from noto import cli
from noto.nucli import cerca_projecte as cp
from noto.nucli import consulta as q
from noto.nucli.cerca import Opcions

from .base import AmbCopia

FITXA = """---
titol: Anna Puig
data: 1657-10-01
personatges: [Anna, Pere Vidal]
pagines: 120
estat: esborrany
tags: [delft]
---
L’Anna va a casa amb en Pere. #viatge
"""


def trobat(consulta, text=FITXA, opcions=Opcions()):
    """El text de cada coincidència, o None si el document no hi encaixa."""
    rangs = q.avalua(q.analitza(consulta), "x", text, opcions)
    return None if rangs is None else [text[a:b] for a, b in rangs]


class Deteccio(unittest.TestCase):
    def test_cerques_de_sempre_no_son_consultes(self):
        for text in ("l'Anna va", "què?", "Nota: res", "http://exemple.cat", "10:30", "pre-guerra",
                     "tag:delft", "and or not", '"cas*"', "(nota)", "-ment", "**", "a - b"):
            self.assertFalse(q.es_consulta(text), text)

    def test_consultes(self):
        for text in ("Anna AND Pere", "Anna OR Pere", "NOT Pere", "cas*", "*ment", "c?sa", "estat:esborrany",
                     "estat:*", "data>=1657", "pagines<100", 'lloc:"Sant Joan"', "tag:a tag:b", "-tag:a",
                     "-estat:", "(Anna OR Pere)", "Delft -Amsterdam", '"una frase" -res'):
            self.assertTrue(q.es_consulta(text), text)
        self.assertFalse(q.es_consulta("(Anna o Pere)"))


class Analisi(unittest.TestCase):
    def test_precedencia(self):
        a = q.analitza("a OR b c NOT d")  # NOT, després AND (també implícit), després OR
        self.assertIsInstance(a, q.O)
        self.assertEqual(a.fills[0].text, "a")
        b = a.fills[1]
        self.assertIsInstance(b, q.I)
        self.assertEqual([type(f) for f in b.fills], [q.Terme, q.Terme, q.No])

    def test_parentesis_i_negacio(self):
        a = q.analitza("-(a OR b) c")
        self.assertIsInstance(a, q.I)
        self.assertIsInstance(a.fills[0], q.No)
        self.assertIsInstance(a.fills[0].fill, q.O)

    def test_frases_camps_i_etiquetes(self):
        self.assertEqual(q.analitza('"a b"').text, "a b")
        self.assertTrue(q.analitza("«a b»").frase)
        c = q.analitza('lloc:"Sant Joan"')
        self.assertEqual((c.clau, c.op, c.valor, c.frase), ("lloc", ":", "Sant Joan", True))
        c = q.analitza("data>=1657")
        self.assertEqual((c.clau, c.op, c.valor), ("data", ">=", "1657"))
        self.assertEqual(q.analitza("TAG:#Delft").nom, "Delft")

    def test_errors(self):
        for text, missatge in [("", "buida"), ("a AND", "després de AND"), ("OR a", "abans de OR"),
                               ("(a", "parèntesi de tancament"), ("a)", "Sobra"), ("()", "buits"),
                               ("NOT", "després de NOT")]:
            with self.assertRaises(q.ErrorConsulta, msg=text) as e:
                q.analitza(text)
            self.assertIn(missatge, str(e.exception))


class Avaluacio(unittest.TestCase):
    def test_booleans(self):
        self.assertEqual(trobat("casa AND pere"), ["Pere", "casa", "Pere"])
        self.assertIsNone(trobat("casa AND NOT pere"))
        self.assertIsNone(trobat("casa -pere"))
        self.assertEqual(trobat("Joan OR casa"), ["casa"])
        self.assertEqual(trobat("(Joan OR Pere) AND casa"), ["Pere", "casa", "Pere"])
        self.assertEqual(trobat("NOT Joan"), [])  # hi encaixa, sense res per marcar

    def test_regles_de_la_cerca(self):
        self.assertEqual(trobat("l'anna AND casa"), ["L’Anna", "casa"])  # tipografia i majúscules
        self.assertIsNone(trobat("anna AND casa", opcions=Opcions(majuscules=True)))
        self.assertIsNone(trobat("cas AND pere", opcions=Opcions(paraula=True)))

    def test_comodins(self):
        self.assertEqual(trobat("cas*"), ["casa"])
        self.assertEqual(trobat("c?sa"), ["casa"])
        self.assertEqual(trobat("*iatge"), ["viatge"])
        self.assertIsNone(trobat("c?s"))  # la paraula sencera
        self.assertEqual(trobat("caf* OR cafè", "Un cafè, cafeteria."), ["cafè", "cafeteria"])

    def test_frase_literal(self):
        self.assertEqual(trobat('"amb en Pere" AND casa'), ["casa", "amb en Pere"])
        self.assertIsNone(trobat('"cas*" AND casa'))

    def test_camps(self):
        self.assertEqual(trobat("estat:esborr"), ["esborrany"])
        self.assertEqual(trobat("ESTAT:Esborrany"), ["esborrany"])
        self.assertEqual(trobat("estat:*"), ["esborrany"])
        self.assertIsNone(trobat("resum:*"))
        self.assertEqual(trobat("NOT resum:"), [])
        self.assertEqual(trobat("estat:esb*"), ["esborrany"])  # amb comodins, el valor sencer
        self.assertIsNone(trobat("estat:esb?"))
        self.assertEqual(trobat("personatges:vidal"), ["[Anna, Pere Vidal]"])
        self.assertEqual(trobat("personatges=anna"), ["[Anna, Pere Vidal]"])
        self.assertIsNone(trobat("personatges=pere"))
        self.assertEqual(trobat('personatges="Pere Vidal"'), ["[Anna, Pere Vidal]"])
        self.assertEqual(trobat("titol<>Anna Puig"), ["Anna Puig"])  # `titol<>Anna` i «Puig»
        self.assertIsNone(trobat('titol<>"Anna Puig"'))
        self.assertEqual(trobat("estat<>final"), ["esborrany"])
        self.assertIsNone(trobat("resum<>res"))  # sense la clau, no es compara

    def test_llista_amb_comes_en_un_text(self):
        text = "---\npersonatges: Anna, Pere\n---\ncos\n"
        self.assertEqual(trobat("personatges=pere", text), ["Anna, Pere"])

    def test_numeros(self):
        self.assertEqual(trobat("pagines>99,5"), ["120"])
        self.assertEqual(trobat("pagines>=120"), ["120"])
        self.assertIsNone(trobat("pagines<100"))
        self.assertEqual(trobat("pagines=120.0"), ["120"])
        self.assertIsNone(trobat("estat>3"))  # un text no és un número

    def test_dates(self):
        self.assertEqual(trobat("data>=1657"), ["1657-10-01"])
        self.assertIsNone(trobat("data>1657"))  # després de tot l'any
        self.assertEqual(trobat("data<1658"), ["1657-10-01"])
        self.assertEqual(trobat("data=1657"), ["1657-10-01"])
        self.assertEqual(trobat("data=1657-10"), ["1657-10-01"])
        self.assertEqual(trobat("data>=01/09/1657"), ["1657-10-01"])
        self.assertEqual(trobat("data<1-11-1657"), ["1657-10-01"])
        # Una data imprecisa només compleix el que és segur.
        imprecisa = "---\ndata: 1657\n---\n"
        self.assertIsNone(trobat("data>1657-06-01", imprecisa))
        self.assertIsNone(trobat("data<1657-06-01", imprecisa))
        self.assertEqual(trobat("data>=1657-01-01", imprecisa), ["1657"])

    def test_etiquetes(self):
        self.assertEqual(trobat("tag:viatge AND tag:delft"), ["delft", "#viatge"])
        self.assertIsNone(trobat("tag:viatge -tag:delft"))
        self.assertEqual(trobat("tag:*", "Res de #res."), ["#res"])
        self.assertIsNone(trobat("tag:* AND res", "Sense cap."))

    def test_document_sense_capcalera(self):
        self.assertIsNone(trobat("estat:*", "Només text."))
        self.assertEqual(trobat("NOT estat:* text", "Només text."), ["text"])

    def test_clau_amb_valor_a_sota(self):
        text = "---\npersonatges:\n  - Anna\n  - Pere\n---\ncos\n"
        self.assertEqual(trobat("personatges:pere", text), ["personatges"])


class AlProjecte(unittest.TestCase):
    def test_cerca_amb_consulta(self):
        textos = [("a", FITXA), ("b", "Una casa sense ningú."), ("c", "Res.")]
        r = cp.cerca(textos, "casa NOT Pere")
        self.assertEqual([d.clau for d in r.documents], ["b"])
        r = cp.cerca(textos, "NOT casa")
        self.assertEqual([(d.clau, d.total) for d in r.documents], [("c", 0)])
        self.assertEqual(r.total, 0)

    def test_error(self):
        r = cp.cerca([("a", FITXA)], "casa AND")
        self.assertEqual(r.documents, [])
        self.assertIn("AND", r.error)

    def test_rangs_i_literal(self):
        self.assertEqual(cp.rangs(FITXA, "Joan OR casa"), [(FITXA.index("casa"), FITXA.index("casa") + 4)])
        self.assertEqual(cp.rangs(FITXA, "casa AND Joan"), [])
        self.assertTrue(cp.es_literal("casa"))
        self.assertFalse(cp.es_literal("tag:x"))
        self.assertFalse(cp.es_literal("casa AND Pere"))
        self.assertEqual(cp.substitueix_text(FITXA, "cas*", Opcions(), "pis"), (FITXA, 0))


class LiniaDOrdres(AmbCopia):
    def executa(self, *args):
        sortida, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortida), contextlib.redirect_stderr(errors):
            codi = cli.main(["cerca", *map(str, args)])
        return codi, sortida.getvalue(), errors.getvalue()

    def test_consulta_al_projecte(self):
        codi, sortida, _e = self.executa(self.projecte, "pov:anna")
        self.assertEqual(codi, 0)
        self.assertIn("manuscrit/10-lorem-ipsum.md:5: pov: Anna", sortida)
        codi, _s, errors = self.executa(self.projecte, "anna AND (")
        self.assertEqual(codi, 2)
        self.assertIn("parèntesi", errors)

    def test_vault(self):
        vault = self.tmp / "vault"
        (vault / "Fonts").mkdir(parents=True)
        (vault / "Fonts/Llibre.md").write_text("---\nany: 1650\n---\nUn llibre.\n", encoding="utf-8", newline="\n")
        (vault / "Idea.md").write_text("Una idea.\n", encoding="utf-8", newline="\n")
        codi, sortida, _e = self.executa("--vault", vault, "any<1700")
        self.assertEqual((codi, sortida), (0, "Fonts/Llibre.md:2: any: 1650\n"))
        codi, sortida, _e = self.executa("--vault", vault, "NOT any:*")
        self.assertEqual((codi, sortida), (0, "Idea.md\n"))
        self.assertEqual(self.executa("--vault", vault, "res-de-res")[0], 1)
        self.assertEqual(self.executa("--vault", self.tmp / "no-hi-és", "x")[0], 2)


if __name__ == "__main__":
    unittest.main()
