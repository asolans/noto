"""Taula de resultats: consulta i camps en columnes (`01 - Format.md`, §16 quater)."""

import contextlib
import io
import json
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
        t = tl.TaulaDesada("Fets", "tipus=fet", ["data", "llocs"], cp.VAULT, False, "data", True,
                           {tl.TITOL: 300, "data": 90})
        self.assertEqual(tl.TaulaDesada.de_dict(t.a_dict()), t)
        self.assertEqual(tl.llegeix_desades([t.a_dict(), {"nom": "FETS", "consulta": "", "columnes": []}, 3,
                                             {"nom": "x", "consulta": "", "columnes": "data"}]), [t])
        a_carpeta = tl.TaulaDesada("x", "", [], "carpeta:Fonts/sub")
        self.assertEqual(tl.TaulaDesada.de_dict(a_carpeta.a_dict()), a_carpeta)
        self.assertEqual(tl.TaulaDesada.de_dict({**a_carpeta.a_dict(), "ambit": "carpeta:"}).ambit, cp.TOT)
        rara = tl.TaulaDesada.de_dict({"nom": "x", "consulta": "", "columnes": ["a", 2], "ambit": "?", "ordre": 3})
        self.assertEqual((rara.columnes, rara.ambit, rara.ordre), (["a"], cp.TOT, None))
        self.assertEqual(rara.amplades, {})  # les taules d'abans no en tenen
        for dolentes, bones in ((3, {}), ({"a": 80, "b": "80", "c": 0, "d": True, "e": 10 ** 12, "f": 9.5}, {"a": 80})):
            self.assertEqual(tl.TaulaDesada.de_dict({**t.a_dict(), "amplades": dolentes}).amplades, bones)

    def test_seccions(self):
        for nom, net in (("/Biografies/Fabritius, Carel", "Biografies/Fabritius, Carel"),
                         ("Biografies/Fabritius, Carel", "Biografies/Fabritius, Carel"), ("Fets", "Fets"),
                         (" / Biografies // Carel / ", "Biografies/Carel"), ("/Carel", "Carel"), ("//", "")):
            self.assertEqual(cp.nom_desada(nom), net)
        self.assertEqual(cp.nom_proposat(" tag:lloc/delft "), "tag:lloc-delft")
        noms = ["Fonts", "Llocs/Delft/Explosió", "Biografies/Carel", "Fets", "biografies/Anna", "Àmbits/X"]
        taules = [tl.TaulaDesada(n, "", []) for n in noms]
        arrel = cp.arbre_desades(taules)
        self.assertEqual([s.nom for s in arrel.seccions], ["Àmbits", "Biografies", "Llocs"])
        self.assertEqual([n for n, _t in arrel.desades], ["Fonts", "Fets"])
        self.assertEqual(arrel.seccions[1].desades, [("Carel", taules[2]), ("Anna", taules[4])])
        self.assertEqual(arrel.seccions[2].seccions[0].desades, [("Explosió", taules[1])])
        self.assertEqual(cp.seccions_desades(taules), ["Àmbits/", "Biografies/", "Llocs/", "Llocs/Delft/"])
        # El nom porta la secció: s'exporta i s'importa amb ella.
        self.assertEqual(tl.importa(tl.exporta(taules)), (taules, 0))
        self.assertEqual([cp.nom_visible_desada(n) for n in noms[1:4]],
                         ["Llocs › Delft › Explosió", "Biografies › Carel", "Fets"])
        self.assertIsNone(tl.TaulaDesada.de_dict({"nom": "/", "consulta": "", "columnes": []}))
        self.assertEqual(cp.ConsultaDesada.de_dict({"nom": "/A//b", "consulta": "x"}).nom, "A/b")

    def test_exporta_i_importa(self):
        taules = [tl.TaulaDesada("Fets à Leiden", 'llocs="Leiden"', ["data", "llocs"], cp.VAULT, False, "data", True,
                                 {tl.TITOL: 300, "data": 90}),
                  tl.TaulaDesada("Fonts", "", ["autor"], "carpeta:Fonts/sub")]
        text = tl.exporta(taules)
        self.assertIn("à", text)
        self.assertEqual(tl.importa(text), (taules, 0))
        dades = json.loads(text)
        # A mà: sense columnes; el que no és vàlid o té el nom repetit es compta.
        dades["taules"] = [{"nom": "x", "consulta": "tipus=fet"}, {"nom": "X", "consulta": ""}, {"nom": "y"}, 3]
        self.assertEqual(tl.importa(json.dumps(dades)), ([tl.TaulaDesada("x", "tipus=fet", [])], 3))
        for dolent in ("", "{", "[]", "3", "[" * 100000, '{"taules": []}', json.dumps({**dades, "versio": 2}),
                       json.dumps({**dades, "versio": None}), json.dumps({**dades, "taules": []}),
                       json.dumps({**dades, "taules": {}})):
            with self.assertRaises(tl.NoSonTaules):
                tl.importa(dolent)

    def test_fusiona(self):
        a, b = tl.TaulaDesada("A", "tipus=fet", []), tl.TaulaDesada("B", "tipus=font", [])
        a2, c = tl.TaulaDesada("a", "tipus=lloc", []), tl.TaulaDesada("C", "", ["data"])
        self.assertEqual(tl.en_conflicte([a, b], [a2, b, c]), ["a"])
        self.assertEqual(tl.fusiona([a, b], [a2, b, c], True), [a2, b, c])
        amb_dues = tl.fusiona([a, b], [a2, b, c], False)
        self.assertEqual([(t.nom, t.consulta) for t in amb_dues],
                         [("A", "tipus=fet"), ("B", "tipus=font"), ("a (2)", "tipus=lloc"), ("C", "")])
        self.assertEqual(tl.fusiona(amb_dues, [a2, b, c], False), amb_dues)  # un altre cop: res de nou
        # El número no trepitja una altra del mateix fitxer.
        a_2 = tl.TaulaDesada("A (2)", "x", [])
        self.assertEqual([t.nom for t in tl.fusiona([a], [a2, a_2], False)], ["A", "a (3)", "A (2)"])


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
