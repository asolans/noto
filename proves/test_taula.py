"""Taula de resultats: consulta i camps en columnes (`01 - Format.md`, §16 quater)."""

import contextlib
import io
import unittest

from noto import cli
from noto.nucli import cerca_projecte as cp
from noto.nucli import taula as tl
from noto.nucli.projecte import Projecte

from .base import AmbCopia

TEXTOS = [
    ("a", "---\ntipus: fet\ndata: 1 d'octubre de 1657\nllocs: [\"[[Leiden]]\", Delft]\n---\nUna carta.\n"),
    ("b", "---\ntipus: fet\ndata: 1650\nllocs: Leiden\nautor: Puig, Joan; Roig, Pere\n---\n"),
    ("c", "---\ntipus: font\ndata: 1650-03\n---\nUna carta.\n"),
    ("d", "sense capçalera"),
]


def claus(files):
    return [f.entrada.clau for f in files]


class Taula(unittest.TestCase):
    def test_consulta_i_columnes(self):
        t = tl.fes(TEXTOS, "tipus=fet AND llocs=Leiden", ["Data", "llocs", "autor"])
        self.assertIsNone(t.error)
        self.assertEqual([(f.entrada.clau, f.valors) for f in t.files], [
            ("a", ["1 d'octubre de 1657", "Leiden; Delft", ""]),
            ("b", ["1650", "Leiden", "Puig, Joan; Roig, Pere"])])

    def test_sense_consulta_hi_son_tots(self):
        self.assertEqual(claus(tl.fes(TEXTOS, " ", []).files), ["a", "b", "c", "d"])

    def test_un_text_tambe_es_una_consulta(self):
        self.assertEqual(claus(tl.fes(TEXTOS, "una carta", []).files), ["a", "c"])

    def test_not(self):  # hi encaixa sense marcar-hi res
        self.assertEqual(claus(tl.fes(TEXTOS, "NOT tipus:*", ["tipus"]).files), ["d"])

    def test_consulta_que_no_s_enten(self):
        t = tl.fes(TEXTOS, "(tipus=fet", ["data"])
        self.assertTrue(t.error)
        self.assertEqual(t.files, [])

    def test_ordena(self):
        t = tl.fes(TEXTOS, "", ["data", "tipus"])
        self.assertEqual(claus(tl.ordena(t, None)), ["a", "b", "c", "d"])
        # Les dates, pel valor; les que no en tenen, sempre al final.
        self.assertEqual(claus(tl.ordena(t, "DATA")), ["b", "c", "a", "d"])
        self.assertEqual(claus(tl.ordena(t, "data", True)), ["a", "c", "b", "d"])
        self.assertEqual(claus(tl.ordena(t, tl.TITOL, True)), ["d", "c", "b", "a"])
        self.assertEqual(claus(tl.ordena(t, "tipus", True)), ["c", "a", "b", "d"])
        self.assertEqual(claus(tl.ordena(t, "no hi és")), ["a", "b", "c", "d"])

    def test_columnes_repetides_i_proposades(self):
        self.assertEqual(tl.sense_repetir(["Capítol", " ", "data", "capitol "]), ["Capítol", "data"])
        self.assertEqual(tl.proposa([("titol", 9), ("id", 9), ("a", 5), ("b", 4), ("c", 3), ("d", 2), ("e", 1)]),
                         ["a", "b", "c", "d"])

    def test_desades(self):
        t = tl.TaulaDesada("Fets", "tipus=fet", ["data", "llocs"], cp.VAULT, False, "data", True)
        self.assertEqual(tl.TaulaDesada.de_dict(t.a_dict()), t)
        self.assertEqual(tl.llegeix_desades([t.a_dict(), {"nom": "FETS", "consulta": "", "columnes": []}, 3,
                                             {"nom": "x", "consulta": "", "columnes": "data"}]), [t])
        a_carpeta = tl.TaulaDesada("x", "", [], "carpeta:Fonts/sub")
        self.assertEqual(tl.TaulaDesada.de_dict(a_carpeta.a_dict()), a_carpeta)
        self.assertEqual(tl.TaulaDesada.de_dict({**a_carpeta.a_dict(), "ambit": "carpeta:"}).ambit, cp.TOT)
        rara = tl.TaulaDesada.de_dict({"nom": "x", "consulta": "", "columnes": ["a", 2], "ambit": "?", "ordre": 3})
        self.assertEqual((rara.columnes, rara.ambit, rara.ordre), (["a"], cp.TOT, None))


class TaulaDelProjecte(AmbCopia):
    def test_per_escenes(self):
        textos = cp.textos(Projecte.obre(self.projecte), cp.MANUSCRIT)
        t = tl.fes(textos, "pov=Anna", ["pov"], escenes=True)
        # Les mateixes escenes que troba la consulta, una fila cadascuna.
        self.assertTrue(t.files)
        self.assertTrue(all(f.valors == ["Anna"] for f in t.files))
        self.assertTrue(all(f.entrada.posicio is not None and " › " in f.titol for f in t.files))
        totes = tl.fes(textos, "", ["pov"], escenes=True)
        self.assertEqual([f.titol for f in t.files], [f.titol for f in totes.files if f.valors == ["Anna"]])

    def cli(self, *args):
        sortida = io.StringIO()
        with contextlib.redirect_stdout(sortida), contextlib.redirect_stderr(io.StringIO()):
            codi = cli.main(["taula", str(self.projecte), *args])
        return codi, sortida.getvalue().splitlines()

    def test_ordre_taula(self):
        codi, linies = self.cli("estat", "pov", "--ambit", "manuscrit", "-c", "estat:*", "-o", "estat")
        self.assertEqual(codi, 0)
        self.assertEqual(linies[0].split("\t")[1:], ["estat", "pov"])
        estats = [l.split("\t")[1] for l in linies[1:]]
        self.assertEqual(estats, sorted(estats))
        self.assertEqual(self.cli("-c", "(estat=final")[0], 2)
        self.assertEqual(self.cli("-c", "estat=inexistent")[0], 1)


if __name__ == "__main__":
    unittest.main()
