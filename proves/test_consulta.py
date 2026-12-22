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

    def test_autors_separats_per_punt_i_coma(self):
        un = "---\nautor: Israel, Jonathan I\n---\ncos\n"
        self.assertEqual(trobat('autor="Israel, Jonathan I"', un), ["Israel, Jonathan I"])
        self.assertIsNone(trobat("autor=Israel", un))  # «Cognom, Nom» és un sol valor
        dos = "---\nautor: Martínez, José; Mesalles, Olga\n---\ncos\n"
        self.assertEqual(trobat('autor="Mesalles, Olga"', dos), ["Martínez, José; Mesalles, Olga"])
        self.assertIsNone(trobat("autor=Olga", dos))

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


PROSA = """La casa era vella. El Sr. Puig hi vivia amb la seva filla.

Al port de Delft hi havia vaixells. La casa del port.
"""

CAPITOL = """---
titol: El viatge
pov: Anna
lloc: Delft
---
# El viatge

Preàmbul amb una casa.

### Primera

<!-- pov: Pere; data: 1657 -->

La carta arriba. Pere la llegeix.

### Segona

Anna camina pel port. #mar
"""


RECERCA = """---
titol: Setge de Breda
llocs: ["[[Breda]]", "[[Den Haag|La Haia]]"]
font: "[[Parker 1972#Capítol 3]]"
capítol: 3
---
Text.
"""


class CampsAmbEnllacos(unittest.TestCase):
    def test_sense_enllac(self):
        for valor in ("[[Breda]]", " [[Breda|text]] ", "[[Breda#secció]]", "[[Breda#^bloc|x]]", "Breda"):
            self.assertEqual(q.sense_enllac(valor).strip(), "Breda", valor)
        for valor in ("[[Breda]] i [[Delft]]", "[[#secció]]", "[Breda]"):
            self.assertEqual(q.sense_enllac(valor), valor)

    def test_igual_i_diferent(self):
        self.assertIsNotNone(trobat("llocs=Breda", RECERCA))
        self.assertIsNotNone(trobat('llocs="Den Haag"', RECERCA))  # el destí, no el text
        self.assertIsNone(trobat('llocs="La Haia"', RECERCA))
        self.assertIsNotNone(trobat('font="Parker 1972"', RECERCA))
        self.assertIsNotNone(trobat('llocs="[[Breda]]"', RECERCA))  # escrit com a enllaç, també
        self.assertIsNone(trobat("llocs<>Breda", RECERCA))
        self.assertIsNotNone(trobat("llocs<>Delft", RECERCA))
        self.assertIsNotNone(trobat("font>Abc", RECERCA))
        self.assertIsNotNone(trobat("llocs:Breda", RECERCA))  # com abans

    def test_claus_sense_accents(self):
        for consulta in ("capitol=3", "CAPITOL:3", "capítol=3", "títol:Breda", "TÍTOL=\"Setge de Breda\""):
            self.assertIsNotNone(trobat(consulta, RECERCA), consulta)
        self.assertIsNone(trobat("capitol=4", RECERCA))

    def test_claus_sense_accents_a_les_escenes(self):
        text = "---\ncapítol: 3\n---\n### Una\n\nA.\n\n### Dues\n\n<!-- capitol: 4 -->\n\nB.\n"
        camps = [{q.plega_clau(c.clau): c.valor for c in u.camps} for u in q.unitats(text)]
        self.assertEqual([c["capitol"] for c in camps], ["3", "4"])  # la de l'escena mana
        self.assertEqual([len(u.camps) for u in q.unitats(text)], [1, 1])


class Proximitat(unittest.TestCase):
    def test_analisi(self):
        a = q.analitza("casa NEAR/5 port")
        self.assertIsInstance(a, q.Prop)
        self.assertEqual((a.mode, a.n), (q.PARAULES, 5))
        self.assertEqual((q.analitza("a NEAR b").n), q.DISTANCIA)
        self.assertEqual(q.analitza("a NEAR/S b").mode, q.FRASE)
        self.assertEqual(q.analitza("a NEAR/P b").mode, q.PARAGRAF)
        # Lliga més que AND: `a b NEAR c` és `a AND (b NEAR c)`.
        a = q.analitza("a b NEAR c")
        self.assertIsInstance(a, q.I)
        self.assertIsInstance(a.fills[1], q.Prop)
        self.assertTrue(q.es_consulta("casa NEAR port"))
        self.assertFalse(q.es_consulta("casa near port"))

    def test_errors(self):
        for text, missatge in [("casa NEAR", "després de NEAR"), ("NEAR casa", "abans de NEAR"),
                               ("casa NEAR/x port", "NEAR/x"), ("casa NEAR estat:x", "només pot anar"),
                               ("casa NEAR (a AND b)", "només pot anar"), ("casa NEAR NOT port", "només pot anar")]:
            with self.assertRaises(q.ErrorConsulta, msg=text) as e:
                q.analitza(text)
            self.assertIn(missatge, str(e.exception))

    def test_paraules(self):
        self.assertEqual(trobat("casa NEAR vella", PROSA), ["casa", "vella"])
        self.assertEqual(trobat("vella NEAR/1 casa", PROSA), ["casa", "vella"])  # en qualsevol ordre
        self.assertIsNone(trobat("casa NEAR/0 vella", PROSA))  # una paraula entremig
        self.assertEqual(trobat("casa NEAR/0 era", PROSA), ["casa", "era"])
        self.assertIsNone(trobat("casa NEAR casa", PROSA))  # dues de diferents, i són lluny
        self.assertEqual(trobat("(casa OR vaixells) NEAR/2 port", PROSA), ["casa", "port"])
        self.assertEqual(trobat('"seva filla" NEAR/3 vivia', PROSA), ["vivia", "seva filla"])
        self.assertEqual(trobat("vaix* NEAR/2 Delft", PROSA), ["Delft", "vaixells"])

    def test_frase_i_paragraf(self):
        self.assertEqual(trobat("Puig NEAR/S filla", PROSA), ["Puig", "filla"])  # «Sr.» no acaba la frase
        self.assertIsNone(trobat("casa NEAR/S Puig", PROSA))
        self.assertEqual(trobat("casa NEAR/P Puig", PROSA), ["casa", "Puig"])
        self.assertIsNone(trobat("vella NEAR/P Delft", PROSA))
        self.assertEqual(trobat("J NEAR/S Puig", "El J. Puig va venir."), ["J", "Puig"])
        self.assertIsNone(trobat("venir NEAR/S Anna", "Va venir? Anna no."))

    def test_limits(self):
        text = "# Títol\nText seguit.\n- un\n- dos\n\nAltre."
        self.assertEqual(q.limits_paragrafs(text), [0, 8, 21, 26, 32, 33])
        self.assertIn(text.index("Altre"), q.limits_frases(text))

    def test_amb_altres_condicions(self):
        self.assertEqual(trobat("casa NEAR/1 vella AND NOT Leiden", PROSA), ["casa", "vella"])
        self.assertIsNone(trobat("casa NEAR/1 vella AND Leiden", PROSA))
        self.assertEqual(trobat("Delft NEAR/P tag:mar", "Delft i el #mar."), ["Delft", "#mar"])


class Escenes(unittest.TestCase):
    def per_escenes(self, consulta, text=CAPITOL):
        r = q.avalua_unitats(q.analitza(consulta), "x", text)
        return [(u.titol, [text[a:b] for a, b in rangs]) for u, rangs in r]

    def test_unitats(self):
        us = q.unitats(CAPITOL)
        self.assertEqual([u.titol for u in us], ["Primera", "Segona"])
        self.assertTrue(CAPITOL[us[0].inici:us[0].fi].startswith("### Primera"))
        self.assertEqual(CAPITOL[slice(*us[1].marca)], "### Segona")
        camps = {c.clau: c.valor for c in us[0].camps}
        self.assertEqual((camps["pov"], camps["data"], camps["lloc"]), ("Pere", "1657", "Delft"))
        (sol,) = q.unitats("Sense escenes.")
        self.assertEqual((sol.titol, sol.inici, sol.fi), (None, 0, len("Sense escenes.")))

    def test_camps_propis_i_heretats(self):
        self.assertEqual(self.per_escenes("pov:Pere"), [("Primera", ["<!-- pov: Pere; data: 1657 -->"])])
        # Un camp heretat del capítol es marca al títol de l'escena.
        self.assertEqual(self.per_escenes("pov:Anna"), [("Segona", ["### Segona"])])
        self.assertEqual(self.per_escenes("lloc:Delft data<1700"),
                         [("Primera", ["<!-- pov: Pere; data: 1657 -->"])])

    def test_text_de_l_escena(self):
        self.assertEqual(self.per_escenes("carta"), [("Primera", ["carta"])])
        self.assertEqual(self.per_escenes("carta AND port"), [])  # cada paraula en una escena
        self.assertEqual(self.per_escenes("casa"), [])  # el preàmbul no és de cap escena
        self.assertEqual(self.per_escenes("NOT carta"), [("Segona", ["### Segona"])])
        self.assertEqual(self.per_escenes("tag:mar pov:Anna"), [("Segona", ["#mar"])])

    def test_proximitat_dins_de_l_escena(self):
        self.assertEqual(self.per_escenes("Pere NEAR/S carta"), [])  # dues frases
        self.assertEqual(self.per_escenes("Pere NEAR/P carta"), [("Primera", ["carta", "Pere"])])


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


def doc(clau, text, total=1):
    return cp.ResultatDocument(clau, text, [], total)


class Ordenar(unittest.TestCase):
    def setUp(self):
        self.docs = [doc("b", "---\nany: 1900\nautor: Puig\n---\n", 3),
                     doc("a", "---\nany: 1650\n---\n", 1),
                     doc("c", "sense capçalera", 2),
                     doc("d", "---\nany: 1650-03\nautor: àlvarez\n---\n", 3)]

    def claus(self, ordre, descendent=False):
        return [d.clau for d in cp.ordena(self.docs, ordre, descendent)]

    def test_arbre_i_coincidencies(self):
        self.assertEqual(self.claus(cp.ARBRE), ["b", "a", "c", "d"])
        self.assertEqual(self.claus(cp.ARBRE, True), ["d", "c", "a", "b"])
        self.assertEqual(self.claus(cp.COINCIDENCIES, True), ["b", "d", "c", "a"])  # els iguals, com a l'arbre
        self.assertEqual(self.claus(cp.TITOL), ["a", "b", "c", "d"])

    def test_per_camp(self):
        # Números i dates junts: 1650 (número) < 1650-03 (data) < 1900; sense el camp, al final.
        self.assertEqual(self.claus("camp:any"), ["a", "d", "b", "c"])
        self.assertEqual(self.claus("camp:ANY", True), ["b", "d", "a", "c"])
        self.assertEqual(self.claus("camp:autor"), ["d", "b", "a", "c"])  # sense accents ni majúscules
        self.assertEqual(self.claus("camp:res"), ["b", "a", "c", "d"])
        self.assertEqual(self.claus("desconegut"), ["b", "a", "c", "d"])

    def test_valors(self):
        self.assertLess(cp.valor_per_ordenar("9"), cp.valor_per_ordenar("10"))
        self.assertLess(cp.valor_per_ordenar("1657-01"), cp.valor_per_ordenar("1657-02-01"))
        self.assertLess(cp.valor_per_ordenar("1657"), cp.valor_per_ordenar("1657-12-31"))
        self.assertLess(cp.valor_per_ordenar("1657-12-31"), cp.valor_per_ordenar("1658"))
        self.assertLess(cp.valor_per_ordenar("99999"), cp.valor_per_ordenar("abc"))  # el text, després
        self.assertLess(cp.valor_per_ordenar("Abril"), cp.valor_per_ordenar("bosc"))
        self.assertEqual(cp.valor_per_ordenar(["Anna", "Pere"]), cp.valor_per_ordenar("Anna"))
        self.assertIsNone(cp.valor_per_ordenar(None))
        self.assertIsNone(cp.valor_per_ordenar(""))

    def test_per_camp_amb_enllacos_i_accents(self):
        docs = [doc("x", '---\nfont: "[[Zeeland]]"\ncapítol: 2\n---\n'),
                doc("y", '---\nfont: "[[Amsterdam|la ciutat]]"\ncapitol: 10\n---\n')]
        self.assertEqual([d.clau for d in cp.ordena(docs, "camp:font")], ["y", "x"])
        self.assertEqual([d.clau for d in cp.ordena(docs, "camp:capitol")], ["x", "y"])
        self.assertEqual([d.clau for d in cp.ordena(docs, "camp:Capítol", True)], ["y", "x"])

    def test_es_ordre(self):
        for o in (*cp.ORDRES, "camp:any"):
            self.assertTrue(cp.es_ordre(o), o)
        for o in ("camp:", "camp: ", "res", ""):
            self.assertFalse(cp.es_ordre(o), o)


class Difusa(unittest.TestCase):
    TEXT = "Johannes Vermeer va pintar a Delft. Vermer, Vemreer i VERMEER; també Verneer i Veermer. Casa, cosa i caça."

    def troba(self, consulta, opcions=Opcions()):
        rangs = q.avalua(q.analitza(consulta), "k", self.TEXT, opcions)
        return None if rangs is None else [self.TEXT[a:b] for a, b in rangs]

    def test_distancia(self):
        self.assertEqual(q.distancia("vermeer", "vermer", 2), 1)
        self.assertEqual(q.distancia("vermeer", "vemreer", 2), 1)  # dues lletres girades
        self.assertEqual(q.distancia("vermeer", "veermer", 2), 2)
        self.assertEqual(q.distancia("vermeer", "delft", 2), 3)  # més del màxim
        self.assertEqual(q.distancia("abc", "abc", 0), 0)
        self.assertEqual([q.tolerancia(p) for p in ("cas", "casa", "vermer", "vermeer")], [0, 1, 1, 2])

    def test_troba(self):
        self.assertEqual(self.troba("Vermeer~"), ["Vermeer", "Vermer", "Vemreer", "VERMEER", "Verneer", "Veermer"])
        self.assertEqual(self.troba("vermeer~1"), ["Vermeer", "Vermer", "Vemreer", "VERMEER", "Verneer"])
        self.assertEqual(self.troba("Vermeer~0"), ["Vermeer", "VERMEER"])
        self.assertEqual(self.troba("casa~"), ["Casa", "cosa", "caça"])  # sense accents: caça és «caca»
        self.assertEqual(self.troba("caca~0"), ["caça"])  # sense accents, és la mateixa paraula
        self.assertIsNone(self.troba("caca~0", Opcions(accents=True)))
        self.assertEqual(self.troba("casa~ AND Delft"), ["Delft", "Casa", "cosa", "caça"])
        self.assertIsNone(self.troba("Rembrandt~"))
        self.assertEqual(self.troba("pintur~ NEAR/S Delft~"), ["pintar", "Delft"])

    def test_es_consulta(self):
        for text in ("Vermer~", "Vermer~2", "casa~ cosa"):
            self.assertTrue(q.es_consulta(text), text)
        for text in ("~", "a ~ b", '"Vermer~"'):
            self.assertFalse(q.es_consulta(text), text)

    def test_errors(self):
        for consulta, error in (('"a b"~', "frases"), ("ca*~", "comodins"), ("x~9", "3"), ("l'aigua-x~", None)):
            if error is None:
                q.analitza(consulta)  # amb apòstrof i guionet, és una paraula
                continue
            with self.assertRaises(q.ErrorConsulta) as e:
                q.analitza(consulta)
            self.assertIn(error, str(e.exception))


class Rellevancia(unittest.TestCase):
    def test_bm25(self):
        textos = [("llarg", "x " * 3000 + "Vermeer " * 3),
                  ("capcalera", "---\nautor: Vermeer\n---\nRes més."),
                  ("variant", "Vermer a la ciutat."),
                  ("res", "res"), ("res2", "res")]
        r = cp.cerca(textos, "Vermeer~")
        self.assertEqual(r.cercats, 5)
        ordre = [d.clau for d in cp.ordena(r.documents, cp.RELLEVANCIA, True, r.cercats, "Vermeer~")]
        # A la capçalera compta més; la variant és el mateix terme; el llarg pesa menys.
        self.assertEqual(ordre, ["capcalera", "variant", "llarg"])
        self.assertEqual([d.clau for d in cp.ordena(r.documents, cp.RELLEVANCIA, True, r.cercats, arbre=r.arbre)],
                         ordre)

    def test_terme_rar(self):
        textos = [("comu", "Vermeer i Vermeer."), ("rar", "Vermeer a Delft."), ("a", "Vermeer."), ("b", "Vermeer.")]
        r = cp.cerca(textos, "Vermeer OR Delft")
        self.assertEqual(cp.ordena(r.documents, cp.RELLEVANCIA, True, r.cercats, "Vermeer OR Delft")[0].clau, "rar")
        # Sense consulta (un text), el terme és el text trobat.
        r = cp.cerca(textos, "Vermeer")
        self.assertEqual(cp.ordena(r.documents, cp.RELLEVANCIA, True, r.cercats)[0].clau, "comu")

    def test_sense_coincidencies(self):
        r = cp.cerca([("a", "Delft"), ("b", "res")], "NOT Delft")
        self.assertEqual(cp.rellevancia(r.documents, r.cercats, "NOT Delft"), [0])


class Desades(unittest.TestCase):
    def test_dict(self):
        c = cp.ConsultaDesada("Llibres", "tipus=llibre", cp.VAULT, paraula=True, escenes=True,
                              ordre="camp:any", descendent=True)
        self.assertEqual(cp.ConsultaDesada.de_dict(c.a_dict()), c)
        self.assertEqual(c.opcions(), Opcions(paraula=True, escenes=True))

    def test_valors_dolents(self):
        self.assertIsNone(cp.ConsultaDesada.de_dict({"nom": " ", "consulta": "x"}))
        self.assertIsNone(cp.ConsultaDesada.de_dict({"nom": "a"}))
        self.assertIsNone(cp.ConsultaDesada.de_dict("x"))
        c = cp.ConsultaDesada.de_dict({"nom": " a ", "consulta": "x", "ambit": "lluna", "ordre": "res",
                                       "paraula": "sí", "escenes": True})
        self.assertEqual((c.nom, c.ambit, c.ordre, c.paraula, c.escenes), ("a", cp.TOT, cp.ARBRE, False, True))

    def test_llista(self):
        dades = [{"nom": "A", "consulta": "1"}, {"nom": "a", "consulta": "2"}, None, {"nom": "B", "consulta": "3"}]
        desades = cp.llegeix_desades(dades)
        self.assertEqual([(c.nom, c.consulta) for c in desades], [("A", "1"), ("B", "3")])
        self.assertEqual(cp.llegeix_desades("no"), [])
        nova = cp.desa_consulta(desades, cp.ConsultaDesada("b", "4"))  # substitueix, al seu lloc
        self.assertEqual([(c.nom, c.consulta) for c in nova], [("A", "1"), ("b", "4")])
        nova = cp.desa_consulta(nova, cp.ConsultaDesada("C", "5"))
        self.assertEqual([c.nom for c in nova], ["A", "b", "C"])
        self.assertEqual([c.nom for c in cp.suprimeix_consulta(nova, "B")], ["A", "C"])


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

    def test_per_escenes(self):
        codi, sortida, _e = self.executa(self.projecte, "NOT pov:Anna", "--ambit", "manuscrit", "--escenes")
        self.assertEqual(codi, 0)
        self.assertIn("manuscrit/30-consectetur.md:10: [Ut enim] ### Ut enim", sortida)
        self.assertNotIn("[Quis autem]", sortida)  # pov: Anna, propi
        self.assertNotIn("[Consectetur]", sortida)  # pov: Anna, heretat del capítol
        self.assertIn("manuscrit/5-proleg.md\n", sortida)  # sense escenes: el capítol sencer
        # Sense --escenes, el capítol és una sola unitat.
        _c, sortida, _e = self.executa(self.projecte, "NOT pov:Anna", "--ambit", "manuscrit")
        self.assertNotIn("[", sortida)
        self.assertNotIn("10-lorem-ipsum", sortida)

    def test_rangs_per_escenes(self):
        from noto.nucli.projecte import Projecte
        p = Projecte.obre(self.projecte)
        capitol = next(c for c in p.capitols if c.relatiu == "manuscrit/10-lorem-ipsum.md")
        text = capitol.document.text()
        rangs = cp.rangs(text, "pov:Neus", Opcions(escenes=True), capitol=True)
        self.assertEqual([text[a:b] for a, b in rangs],
                         ["<!-- pov: Neus; lloc: El pou; data: 1936-07-19; estat: esborrany -->"])
        self.assertEqual(cp.rangs(text, "pov:Neus", Opcions(escenes=True)), [])  # no és un capítol

    def test_ordre(self):
        codi, sortida, _e = self.executa(self.projecte, "estat:*", "--ordre", "camp:estat")
        self.assertEqual(codi, 0)
        self.assertEqual([l.split(":")[0] for l in sortida.splitlines()],
                         ["manuscrit/30-consectetur.md", "manuscrit/5-proleg.md", "manuscrit/20-dolor-sit.md",
                          "manuscrit/10-lorem-ipsum.md"])
        _c, sortida, _e = self.executa(self.projecte, "estat:*", "-o", "camp:estat", "--desc")
        self.assertEqual(sortida.splitlines()[0].split(":")[0], "manuscrit/10-lorem-ipsum.md")
        codi, _s, errors = self.executa(self.projecte, "x", "-o", "res")
        self.assertEqual(codi, 2)
        self.assertIn("res", errors)

    def test_rellevancia(self):
        # De més a menys d'entrada; --asc ho gira.
        _c, sortida, _e = self.executa(self.projecte, "anna~ OR neus~", "-o", "rellevancia")
        primer = sortida.splitlines()[0].split(":")[0]
        _c, sortida, _e = self.executa(self.projecte, "anna~ OR neus~", "-o", "rellevancia", "--asc")
        self.assertNotEqual(sortida.splitlines()[0].split(":")[0], primer)
        self.assertEqual(sortida.splitlines()[-1].split(":")[0], primer)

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
