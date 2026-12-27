"""Les plantilles de la recerca (`01 - Format.md`, §19 bis)."""

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from noto.nucli import plantilles_vault as pv

ARA = datetime(2026, 12, 22, 9, 5, 7)  # un dimarts


class Carpeta(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self._tmp.name)
        (self.vault / ".obsidian").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def escriu(self, relatiu, dades):
        cami = self.vault / relatiu
        cami.parent.mkdir(parents=True, exist_ok=True)
        cami.write_text(json.dumps(dades), encoding="utf-8", newline="\n")

    def test_la_d_obsidian(self):
        self.assertIsNone(pv.carpeta_obsidian(self.vault))
        self.escriu(".obsidian/templates.json", {"folder": "/Plantilles/"})
        self.assertEqual(pv.carpeta_obsidian(self.vault), "Plantilles")
        self.assertIsNone(pv.carpeta(self.vault, None))  # encara no hi és
        (self.vault / "Plantilles").mkdir()
        self.assertEqual(pv.carpeta(self.vault, None), self.vault / "Plantilles")

    def test_la_de_templater_si_no_n_hi_ha_d_altra(self):
        self.escriu(".obsidian/plugins/templater-obsidian/data.json", {"templates_folder": "Meta\\Templater"})
        self.assertEqual(pv.carpeta_obsidian(self.vault), "Meta/Templater")
        self.escriu(".obsidian/templates.json", {"folder": "Plantilles"})
        self.assertEqual(pv.carpeta_obsidian(self.vault), "Plantilles")

    def test_la_triada_mana(self):
        self.escriu(".obsidian/templates.json", {"folder": "Plantilles"})
        for c in ("Plantilles", "Meves", ".amagada"):
            (self.vault / c).mkdir()
        self.assertEqual(pv.carpeta(self.vault, "Meves"), self.vault / "Meves")
        self.assertIsNone(pv.carpeta(self.vault, ""))  # cap
        self.assertIsNone(pv.carpeta(self.vault, ".amagada"))
        self.assertIsNone(pv.carpeta(self.vault, "../fora"))

    def test_llista(self):
        c = self.vault / "Plantilles"
        for relatiu in ("Persona.md", "Font.md", "Llibres/Article.md", "Llibres/Llibre.md", ".amagada.md",
                        "imatge.png", ".git/x.md"):
            (c / relatiu).parent.mkdir(parents=True, exist_ok=True)
            (c / relatiu).write_text("", encoding="utf-8")
        self.assertEqual([(p.parts, p.nom) for p in pv.llista(c)], [
            ((), "Font"), ((), "Persona"), (("Llibres",), "Article"), (("Llibres",), "Llibre")])
        self.assertEqual(pv.llista(None), [])

    def test_es_dins(self):
        c = self.vault / "Plantilles"
        self.assertTrue(pv.es_dins(c / "a.md", c))
        self.assertTrue(pv.es_dins(c / "sub/a.md", c))
        self.assertFalse(pv.es_dins(self.vault / "Plantilles velles/a.md", c))
        self.assertFalse(pv.es_dins(c / "a.md", None))

    def test_formats(self):
        self.assertEqual(pv.formats(self.vault), ("YYYY-MM-DD", "HH:mm"))
        self.escriu(".obsidian/templates.json", {"dateFormat": "DD/MM/YYYY", "timeFormat": ""})
        self.assertEqual(pv.formats(self.vault), ("DD/MM/YYYY", "HH:mm"))


class Aplica(unittest.TestCase):
    def test_marques_d_obsidian_i_de_noto(self):
        text = "# {{title}}\n\n{{date}} {{time}} · {{titol}} · {{data}} · {{date:dddd D [de] MMMM}} · {{time:h:mm a}}\n"
        self.assertEqual(pv.aplica(text, "Delft", ARA),
                         "# Delft\n\n2026-12-22 09:05 · Delft · 2026-12-22 · dimarts 22 de desembre · 9:05 am\n")

    def test_formats_del_vault(self):
        self.assertEqual(pv.aplica("{{date}} {{time}}", "x", ARA, "DD.MM.YY", "HH[h]mm"), "22.12.26 09h05")

    def test_llengua(self):
        self.assertEqual(pv.aplica("{{date:dddd, MMMM Do}}", "x", ARA, llengua="en"), "Tuesday, December 22nd")
        self.assertEqual(pv.aplica("{{date:ddd D MMM}}", "x", ARA, llengua="es"), "mar. 22 dic.")

    def test_el_titol_a_la_capcalera_va_entre_cometes_si_cal(self):
        text = "---\ntitle: {{title}}\naliases:\n  - {{title}}\nnota: Sobre {{title}}\n---\n\n# {{title}}\n"
        self.assertEqual(pv.aplica(text, "Delft: la ciutat", ARA),
                         '---\ntitle: "Delft: la ciutat"\naliases:\n  - "Delft: la ciutat"\n'
                         "nota: Sobre Delft: la ciutat\n---\n\n# Delft: la ciutat\n")
        self.assertEqual(pv.aplica(text, "Delft", ARA).splitlines()[1], "title: Delft")

    def test_templater_no_s_executa(self):
        text = "<% tp.file.title %>\n{{nom_desconegut}}\r\n"
        self.assertEqual(pv.aplica(text, "x", ARA), text)

    def test_salts_de_linia_de_windows(self):
        self.assertEqual(pv.aplica("---\r\ntitol: {{title}}\r\n---\r\n# {{title}}\r\n", "A: b", ARA),
                         '---\r\ntitol: "A: b"\r\n---\r\n# A: b\r\n')


class NomDeLaNotaDiaria(unittest.TestCase):
    ARA = datetime(2027, 1, 5, 9)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = Path(tmp.name)
        self.p = self.v / "Plantilles" / "Dia.md"

    def nom(self, text):
        return pv.nom_proposat(self.v, self.p, text, self.ARA)

    def obsidian(self, dades):
        (self.v / ".obsidian").mkdir(exist_ok=True)
        (self.v / ".obsidian/daily-notes.json").write_text(json.dumps(dades), encoding="utf-8")

    def test_pel_tipus(self):
        self.assertEqual(self.nom("---\ntipus: diari\ndia: {{date:YYYY-MM-DD}}\n---\n"), "2027-01-05")
        for altra in ("", "# Dia\n", "---\ntipus: fet\n---\n"):
            self.assertEqual(self.nom(altra), "")

    def test_per_obsidian(self):
        self.obsidian({"template": "Plantilles/Dia", "format": "DD-MM-YYYY"})
        self.assertEqual(self.nom("# Dia\n"), "05-01-2027")
        self.obsidian({"template": "Plantilles/Altra.md", "format": ""})
        self.assertEqual(self.nom("# Dia\n"), "")
        self.assertEqual(self.nom("---\ntipus: diari\n---\n"), "2027-01-05")


if __name__ == "__main__":
    unittest.main()
