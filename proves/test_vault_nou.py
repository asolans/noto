"""Crear un vault de recerca nou (`01 - Format.md`, §19 ter)."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from noto.nucli import plantilles_vault as pv
from noto.nucli import consulta, etiquetes, manuals, revisio, vault_nou
from noto.nucli.document import Document


class Crea(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_estructura(self):
        v = vault_nou.crea(self.tmp / "nova", "Delft 1650")
        self.assertEqual(v, self.tmp / "nova" / "Delft 1650")
        self.assertEqual(sorted(p.name for p in v.iterdir()), [".obsidian", "Inbox", "Manuals", "Plantilles"])
        self.assertEqual(sorted(p.name for p in (v / ".obsidian").iterdir()), ["app.json", "templates.json"])
        self.assertEqual(json.loads((v / ".obsidian/templates.json").read_text(encoding="utf-8")),
                         {"folder": "Plantilles"})
        self.assertEqual([p.nom for p in pv.llista(pv.carpeta(v, None))],
                         ["Fet", "Font", "Lectura", "Lloc", "Persona"])

    def test_en_castella(self):
        v = vault_nou.crea(self.tmp, "Delft", "es-ES")
        self.assertEqual([p.nom for p in pv.llista(pv.carpeta(v, None))],
                         ["Fuente", "Hecho", "Lectura", "Lugar", "Persona"])
        self.assertEqual(pv.carpeta(v, None).name, "Plantillas")

    def test_un_idioma_sense_plantilles_es_el_catala(self):
        self.assertTrue((vault_nou.crea(self.tmp, "A", "de") / "Plantilles/Fet.md").is_file())
        self.assertTrue((vault_nou.crea(self.tmp, "B", None) / "Plantilles/Fet.md").is_file())

    def test_les_plantilles_s_omplen_i_tenen_les_mateixes_claus(self):
        claus = {}
        for ll in vault_nou.PLANTILLES:
            for p in pv.llista(vault_nou.CARPETA_DE_FABRICA / ll):
                text = pv.aplica(p.cami.read_text(encoding="utf-8"), "Breda: setge")
                self.assertNotIn("{{", text)
                self.assertIn("\n# Breda: setge\n", text)
                cap = Document.de_text(text).capcalera
                claus.setdefault(ll, {})[cap.text_de("tipus")] = [
                    linia.split(":")[0] for linia in text.split("---")[1].strip().splitlines()]
        self.assertEqual(claus["ca"], claus["es"])
        self.assertEqual(set(claus["ca"]), {"font", "lectura", "fet", "persona", "lloc"})

    def test_manuals(self):
        v = vault_nou.crea(self.tmp, "A", "ca", "| Desa | Ctrl+S |")
        self.assertEqual(sorted(p.name for p in (v / "Manuals").iterdir()),
                         ["Cerques i consultes.md", "Manual de Noto.md", "Recerca amb plantilles.md"])
        general = (v / "Manuals/Manual de Noto.md").read_text(encoding="utf-8")
        self.assertIn("| Desa | Ctrl+S |", general)
        self.assertNotIn("{{dreceres}}", general)
        self.assertEqual(Document.de_text(general).capcalera.text_de("tipus"), "manual")
        e = vault_nou.crea(self.tmp, "B", "es")
        self.assertEqual(sorted(p.name for p in (e / "Manuales").iterdir()),
                         ["Búsquedas y consultas.md", "Investigación con plantillas.md", "Manual de Noto.md"])

    def test_el_de_consultes_es_tot_l_apartat_i_prou(self):
        for ll, dins, fora in (("ca", ("### Consultes", "### Carpetes dinàmiques", "### Taula de resultats"), "## Outliner"),
                               ("es", ("### Consultas", "### Carpetas dinámicas", "### Tabla de resultados"), "## Outliner")):
            text = list(manuals.tots(ll).values())[1]
            for t in dins:
                self.assertIn(f"\n{t}\n", text)
            self.assertNotIn(f"\n{fora}\n", text)
            self.assertIn("noto taula --vault", text)  # fins al final

    def test_els_manuals_no_fan_soroll(self):
        """Els exemples van en codi: ni etiquetes ni marques al vault."""
        for ll in vault_nou.PLANTILLES:
            for nom, text in manuals.tots(ll).items():
                with self.subTest(ll=ll, nom=nom):
                    self.assertEqual(etiquetes.troba(text), [])
                    self.assertEqual(revisio.troba(text, vault=True), [])

    def test_el_de_plantilles_diu_els_camps_i_les_consultes_bons(self):
        for ll in vault_nou.PLANTILLES:
            text = list(manuals.tots(ll).values())[2]
            for p in pv.llista(vault_nou.CARPETA_DE_FABRICA / ll):
                claus = [li.split(":")[0] for li in p.cami.read_text(encoding="utf-8").split("---")[1].strip().splitlines()]
                fila = next(li for li in text.splitlines() if li.startswith(f"| {p.nom} |"))
                self.assertEqual(re.findall(r"`(\w+)`", fila)[1:], [c for c in claus if c not in ("tipus", "creada", "tags")])
            consultes = re.findall(r"^\|[^|]+\| `([^`]+[=:][^`]+)` \|$", text, re.M)
            self.assertEqual(len(consultes), 7)
            for c in consultes:
                self.assertTrue(consulta.es_consulta(c), c)
                consulta.analitza(c)

    def test_mai_dins_d_una_carpeta_que_ja_hi_era(self):
        (self.tmp / "delft").mkdir()
        v = vault_nou.crea(self.tmp, "Delft")
        self.assertEqual(v.name, "Delft-2")
        self.assertEqual(list((self.tmp / "delft").iterdir()), [])

    def test_nom_dolent(self):
        for nom in ("", "  ", "a/b", "..", ".amagat", "què?"):
            with self.assertRaises(ValueError):
                vault_nou.crea(self.tmp, nom)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_si_falla_no_en_queda_res(self):
        with mock.patch.object(vault_nou.fitxer, "desa", side_effect=OSError("ple")):
            with self.assertRaises(OSError):
                vault_nou.crea(self.tmp, "Delft")
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_nom_proposat(self):
        self.assertEqual(vault_nou.nom_proposat("Delft: 1650?"), "Delft 1650 - recerca")
        self.assertEqual(vault_nou.nom_proposat("???"), "Recerca")


if __name__ == "__main__":
    unittest.main()
