"""Temes de colors de l'usuari: colors, contrast i fitxers (`01 - Format.md`, §33)."""

import json
import tempfile
import unittest
from pathlib import Path

from noto.nucli import temes_propis as tp

COLORS = {"fons": "#101010", "text": "#e0e0e0", "fons_panells": "#202020", "text_panells": "#dddddd",
          "seleccio": "#335577", "text_seleccio": "#ffffff", "enllac": "#80b0f0"}


class TemesPropis(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name) / "temes"

    def text(self, **canvis):
        return json.dumps({**json.loads(tp.exporta(tp.Tema("Nit", COLORS))), **canvis})

    def test_contrast(self):
        self.assertAlmostEqual(tp.contrast("#000000", "#ffffff"), 21)
        self.assertAlmostEqual(tp.contrast("#123456", "#123456"), 1)
        self.assertEqual(tp.poc_contrast(COLORS), [])
        dolents = tp.poc_contrast({**COLORS, "text": "#303030"})
        self.assertEqual([d[:2] for d in dolents], [("text", "fons")])

    def test_paleta_sencera(self):
        colors, desactivats = tp.paleta(COLORS)
        self.assertEqual(colors["Base"], "#101010")
        self.assertEqual(colors["ButtonText"], "#dddddd")
        self.assertTrue(all(tp.es_color(c) for c in [*colors.values(), *desactivats.values()]))

    def test_anada_i_tornada(self):
        tema = tp.Tema("Nit d'estiu · 1", COLORS, {"titol": "#ffffff"})
        cami = tp.cami_nou(self.carpeta, tema.nom)
        self.assertEqual(cami.name, "tema-nit-d-estiu-1.json")
        tp.escriu(cami, tema)
        self.assertNotIn(b"\r", cami.read_bytes())
        self.assertEqual(tp.llegeix_carpeta(self.carpeta), ({"tema-nit-d-estiu-1": tema}, []))
        self.assertEqual(tp.cami_nou(self.carpeta, tema.nom).name, "tema-nit-d-estiu-1-2.json")
        self.assertEqual(tp.cami_nou(self.carpeta, "con").name, "tema-con.json")  # reservat a Windows

    def test_no_es_un_tema(self):
        for text in ("", "[]", "{", '{"tipus": "noto-taules"}', self.text(versio=2), self.text(versio="1"),
                     self.text(nom="  "), self.text(nom=3), self.text(colors=[]),
                     self.text(colors={**COLORS, "text": "red"}), self.text(colors={**COLORS, "text": "#fff"}),
                     self.text(colors={"fons": "#000000"}), "[" * 100000):
            with self.assertRaises(tp.NoEsUnTema, msg=text[:80]):
                tp.importa(text)

    def test_nomes_se_n_llegeixen_els_colors(self):
        tema = tp.importa(self.text(nom=" Nit \n clara ", estil="x{}", editor={"titol": "url(x)", "codi": "#ABCDEF", "x": "#000000"},
                                    colors={**COLORS, "text": "#E0E0E0", "altre": "#000000"}))
        self.assertEqual(tema, tp.Tema("Nit clara", COLORS, {"codi": "#abcdef"}))

    def test_el_fons_grafic_es_facultatiu(self):
        llis = tp.Tema("Nit", COLORS)
        self.assertFalse(llis.grafic)
        self.assertNotIn("fons_grafic", json.loads(tp.exporta(llis)))
        self.assertEqual(tp.importa(tp.exporta(llis)), llis)
        q, r = tp.Pauta("#2b3e62", 30, 45, "verjurat"), tp.Resplendor("#5ec4d6", 17)
        for grafic in (tp.FonsGrafic(q), tp.FonsGrafic(None, r), tp.FonsGrafic(q, r)):
            tema = tp.Tema("Nit", COLORS, {}, grafic)
            self.assertTrue(tema.grafic)
            self.assertEqual(tp.importa(tp.exporta(tema)), tema)

    def test_un_fons_grafic_mal_escrit_no_fa_perdre_el_tema(self):
        for dolent in (3, None, [], {}, {"pauta": 1}, {"pauta": {"mida": 20}},
                       {"resplendor": {"color": "red"}}):
            self.assertEqual(tp.importa(self.text(fons_grafic=dolent)), tp.Tema("Nit", COLORS), dolent)
        tema = tp.importa(self.text(fons_grafic={
            "pauta": {"color": "#ABCDEF", "mida": 0, "tipus": ["x"], "intensitat": float("inf")},
            "resplendor": {"color": "#abcdef", "intensitat": float("nan")}}))
        self.assertEqual(tema.grafic, tp.FonsGrafic(
            tp.Pauta("#abcdef", tp.PAS_MINIM, tp.INTENSITAT_MAXIMA), tp.Resplendor("#abcdef", tp.INTENSITAT)))

    def test_la_quadricula_de_la_0_23_4(self):
        tema = tp.importa(self.text(fons_grafic={"quadricula": {"color": "#abcdef", "mida": 30, "intensitat": 20}}))
        self.assertEqual(tema.grafic, tp.FonsGrafic(tp.Pauta("#abcdef", 30, 20, tp.QUADRICULA)))

    def test_els_temes_del_repositori(self):
        """Els de `temes/obsidian/`: tots s'importen, es llegeixen bé i tenen un nom diferent."""
        carpeta = Path(__file__).resolve().parents[1] / "temes" / "obsidian"
        temes, dolents = tp.llegeix_carpeta(carpeta)
        self.assertEqual(dolents, [])
        self.assertGreater(len(temes), 40)
        self.assertEqual(len({t.nom for t in temes.values()}), len(temes))
        for tema in temes.values():
            self.assertEqual(tp.poc_contrast(tema.colors, tema.grafic), [], tema.nom)
            nivells = [c for c in (f"titol{n}" for n in range(1, 7)) if c in tema.editor]
            self.assertIn(len(nivells), (0, 6), tema.nom)  # tots o cap
            for clau in ["titol", *nivells]:
                self.assertGreaterEqual(tp.contrast(tema.editor[clau], tema.colors["fons"]), 3, (tema.nom, clau))

    def test_contrast_amb_resplendor(self):
        colors = {**COLORS, "text": "#808080"}
        self.assertEqual(tp.poc_contrast(colors), [])
        fluix = tp.poc_contrast(colors, tp.FonsGrafic(resplendor=tp.Resplendor("#ffffff", 30)))
        self.assertEqual([d[:2] for d in fluix], [("text", "fons")])

    def test_un_fitxer_dolent_no_amaga_els_altres(self):
        self.assertEqual(tp.llegeix_carpeta(self.carpeta), ({}, []))  # la carpeta encara no hi és
        tp.escriu(self.carpeta / "a.json", tp.Tema("Tema 10", COLORS))
        tp.escriu(self.carpeta / "b.json", tp.Tema("Tema 2", COLORS))
        (self.carpeta / "c.json").write_text("{", encoding="utf-8", newline="")
        (self.carpeta / "d.json").write_bytes(b"\xff\xfe")
        (self.carpeta / "notes.txt").write_text("x", encoding="utf-8", newline="")
        propis, dolents = tp.llegeix_carpeta(self.carpeta)
        self.assertEqual([t.nom for t in propis.values()], ["Tema 2", "Tema 10"])
        self.assertEqual(dolents, ["c.json", "d.json"])

    def test_nom_lliure(self):
        self.assertEqual(tp.nom_lliure("Nit", ["Dia"]), "Nit")
        self.assertEqual(tp.nom_lliure("Nit", ["nit", "Nit (2)"]), "Nit (3)")
        llarg = "x" * tp.NOM_MAXIM
        self.assertEqual(len(tp.nom_lliure(llarg, [llarg])), tp.NOM_MAXIM)


if __name__ == "__main__":
    unittest.main()
