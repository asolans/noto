"""Carpetes dinàmiques: els documents agrupats pel valor d'un camp (`01 - Format.md`, §16 ter)."""

import contextlib
import io
import unittest

from noto import cli
from noto.nucli import carpetes as cr
from noto.nucli import cerca_projecte as cp
from noto.nucli import consulta as q
from noto.nucli.projecte import Capitol, Projecte

from .base import AmbCopia


def noms(carpetes):
    return [(c.nom, c.total) for c in carpetes]


def claus(c):
    return [(e.clau, e.escena) for e in c.entrades]


class Agrupa(unittest.TestCase):
    def setUp(self):
        self.textos = [
            ("a", "---\nautor: Puig\nany: 1900\nllocs: [Delft, Amsterdam]\n---\n"),
            ("b", "---\nautor: puig\nany: 1650\nllocs: Delft; Leiden\n---\n"),
            ("c", "---\nautor: Àlvarez\nany: 1650-03-02\n---\n"),
            ("d", "---\nautor: Àlvarez\nany: 1650-07\n---\n"),
            ("e", "sense capçalera"),
            ("f", "---\nautor: \"\"\n---\n"),
        ]

    def test_per_valor(self):
        r = cr.agrupa(self.textos, "AUTOR")
        # Sense distingir majúscules (el nom, com s'escriu més sovint); els textos, alfabèticament.
        self.assertEqual([c.nom.casefold() for c in r[:2]], ["àlvarez", "puig"])
        self.assertEqual([c.total for c in r], [2, 2, 2])
        self.assertEqual(r[0].consulta, "AUTOR=Àlvarez")
        self.assertTrue(r[-1].sense_valor)
        self.assertEqual(r[-1].consulta, "NOT AUTOR:*")
        self.assertEqual(claus(r[-1]), [("e", None), ("f", None)])

    def test_llistes(self):
        r = cr.agrupa(self.textos, "llocs")
        self.assertEqual(noms(r), [("Amsterdam", 1), ("Delft", 2), ("Leiden", 1), ("(sense valor)", 4)])

    def test_dates_per_anys_i_mesos(self):
        r = cr.agrupa(self.textos, "any")
        self.assertEqual(noms(r), [("1650", 3), ("1900", 1), ("(sense valor)", 2)])
        anys = r[0]
        self.assertEqual(claus(anys), [("b", None)])  # un any sencer, a la carpeta de l'any
        self.assertEqual([(f.nom, f.consulta, claus(f)) for f in anys.filles],
                         [("1650-03", "any=1650-03", [("c", None)]), ("1650-07", "any=1650-07", [("d", None)])])
        self.assertEqual(anys.consulta, "any=1650")

    def test_autors_amb_coma(self):
        # «Cognom, Nom» és un sol valor; diversos, separats per «;».
        r = cr.agrupa([("a", "---\nautor: Israel, Jonathan I\n---\n"),
                       ("b", "---\nautor: Martínez, José; Mesalles, Olga\n---\n")], "autor")
        self.assertEqual(noms(r), [("Israel, Jonathan I", 1), ("Martínez, José", 1), ("Mesalles, Olga", 1)])
        self.assertEqual(r[2].consulta, 'autor="Mesalles, Olga"')

    def test_personatges_per_comes(self):
        # Fàbula escriu els personatges separats per comes.
        r = cr.agrupa([("a", "---\npersonatges: Anna, Pere\n---\n")], "personatges")
        self.assertEqual(noms(r), [("Anna", 1), ("Pere", 1)])

    def test_per_nombre(self):
        r = cr.agrupa(self.textos, "llocs", ordre=cr.PER_NOMBRE)
        self.assertEqual(noms(r)[0], ("Delft", 2))
        self.assertEqual(r[-1].nom, "(sense valor)")

    def test_cometes_a_la_consulta(self):
        r = cr.agrupa([("a", "---\nlloc: Sant Joan\n---\n"), ("b", "---\nlloc: OR\n---\n")], "lloc")
        self.assertEqual([c.consulta for c in r], ['lloc="OR"', 'lloc="Sant Joan"'])

    def test_claus(self):
        self.assertEqual(cr.claus(self.textos)[:2], [("any", 4), ("autor", 4)])  # un valor buit no hi compta

    def test_enllacos(self):
        textos = [("a", '---\nllocs: ["[[Breda]]", "[[Den Haag|La Haia]]"]\n---\n'),
                  ("b", '---\nllocs: ["[[Breda#Setge]]"]\n---\n'),
                  ("c", "---\nllocs: Breda\n---\n")]
        r = cr.agrupa(textos, "llocs")
        self.assertEqual(noms(r), [("Breda", 3), ("Den Haag", 1)])
        self.assertEqual([c.consulta for c in r], ["llocs=Breda", 'llocs="Den Haag"'])
        # La consulta de cada carpeta troba els seus documents.
        for c in r:
            arbre = q.analitza(c.consulta)
            trobats = [k for k, t in textos if q.avalua(arbre, k, t) is not None]
            self.assertEqual(trobats, [e.clau for e in c.entrades], c.nom)

    def test_claus_sense_accents(self):
        textos = [("a", "---\ncapítol: 1\n---\n"), ("b", "---\ncapitol: 2\n---\n"),
                  ("c", "---\ncapítol: 2\n---\n")]
        self.assertEqual(cr.claus(textos), [("capítol", 3)])  # una sola clau, com s'escriu més sovint
        r = cr.agrupa(textos, "CAPITOL")
        self.assertEqual(noms(r), [("1", 1), ("2", 2)])
        for c in r:
            arbre = q.analitza(c.consulta)
            self.assertEqual([k for k, t in textos if q.avalua(arbre, k, t) is not None],
                             [e.clau for e in c.entrades])

    def test_index(self):
        index = cr.Index()
        cr.agrupa(self.textos, "autor", index=index)
        text = "---\nautor: Nou\n---\n"
        r = cr.agrupa([("a", text)], "autor", index=index)
        self.assertEqual(noms(r), [("Nou", 1)])
        index.oblida(["a"])
        self.assertEqual({k[0] for k in index._cau}, {"a"})


class AlProjecte(AmbCopia):
    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def test_escenes_amb_herencia(self):
        r = cr.agrupa(cp.textos(self.p, cp.MANUSCRIT), "pov", escenes=True,
                      es_capitol=lambda c: isinstance(c, Capitol))
        self.assertEqual(noms(r)[:2], [("Anna", 2), ("Neus", 1)])
        self.assertEqual([(e.clau.relatiu, e.escena) for e in r[0].entrades],
                         [("manuscrit/10-lorem-ipsum.md", "Consectetur"), ("manuscrit/30-consectetur.md", "Quis autem")])
        self.assertTrue(all(e.posicio is not None for e in r[0].entrades))


class LiniaDOrdres(AmbCopia):
    def executa(self, *args):
        sortida, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortida), contextlib.redirect_stderr(errors):
            codi = cli.main(["agrupa", *map(str, args)])
        return codi, sortida.getvalue(), errors.getvalue()

    def test_agrupa(self):
        codi, sortida, _e = self.executa(self.projecte, "estat")
        self.assertEqual(codi, 0)
        self.assertIn("final (2)\n    manuscrit/5-proleg.md\n    manuscrit/20-dolor-sit.md\n", sortida)
        self.assertIn("(sense valor) (7)", sortida)

    def test_camps(self):
        codi, sortida, _e = self.executa(self.projecte)
        self.assertEqual(codi, 0)
        self.assertIn("estat\t4\n", sortida)

    def test_consulta(self):
        codi, sortida, _e = self.executa(self.projecte, "estat", "-c", "estat=final")
        self.assertEqual(sortida, "final (2)\n    manuscrit/5-proleg.md\n    manuscrit/20-dolor-sit.md\n")
        codi, _s, errors = self.executa(self.projecte, "estat", "-c", "a AND (")
        self.assertEqual(codi, 2)
        codi, _s, _e = self.executa(self.projecte, "inexistent")
        self.assertEqual(codi, 1)


if __name__ == "__main__":
    unittest.main()
