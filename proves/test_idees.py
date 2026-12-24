import tempfile
import unittest
from pathlib import Path

from noto.nucli import gestio, idees
from noto.nucli.projecte import Projecte

from .base import AmbCopia


class Idees(AmbCopia):
    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def text(self, fitxa):
        return fitxa.cami.read_text(encoding="utf-8")

    def test_idea_amb_tot(self):
        f = idees.nova_idea(self.p, idees.Idea(
            text="Que el pare menteixi.\nI ningú no ho sàpiga.", cita="Va dir: «mai»\n\ni se'n va anar",
            font="Diari de 1923",
            etiquetes=["pare", " ", "#mentida"]), avui="2026-11-27")
        self.assertEqual(f.cami, self.projecte / "idees" / "que-el-pare-menteixi.md")
        self.assertEqual(f.grup, "idees")
        self.assertIn(f, self.p.grups["idees"])
        id_ = f.capcalera.text_de("id")
        self.assertEqual(self.text(f), (
            "---\n"
            f"id: {id_}\n"
            "tipus: idea\n"
            "creada: 2026-11-27\n"
            'font: "[[Diari de 1923]]"\n'
            "utilitzada: no\n"
            'tags: [pare, "#mentida"]\n'
            "---\n"
            "\n"
            "# Que el pare menteixi\n"
            "\n"
            "Que el pare menteixi.\n"
            "I ningú no ho sàpiga.\n"
            "\n"
            "> Va dir: «mai»\n"
            ">\n"
            "> i se'n va anar\n"
        ))

    def test_sense_cita_ni_text_no_queden_espais(self):
        f = idees.nova_idea(self.p, idees.Idea(titol="Només el títol"), avui="2026-11-27")
        text = self.text(f)
        self.assertNotIn("{{", text)
        self.assertTrue(text.endswith("---\n\n# Només el títol\n\n"), text)
        self.assertIn("font:\n", text)  # els camps buits hi són, per omplir-los després

    def test_una_fitxa_nova_al_grup_tampoc_deixa_espais(self):
        f = gestio.nova_fitxa(self.p, "idees", "A mà")
        self.assertNotIn("{{", self.text(f))
        self.assertIn("tipus: idea\n", self.text(f))

    def test_sense_titol_es_fa_amb_el_principi(self):
        f = idees.nova_idea(self.p, idees.Idea(text="## Una **idea** molt llarga que no s'acaba mai, de debò que no"))
        self.assertIn("\n# Una idea molt llarga que no s'acaba mai\n", self.text(f))
        f = idees.nova_idea(self.p, idees.Idea(cita="Només la cita."))
        self.assertIn("\n# Només la cita\n", self.text(f))
        with self.assertRaises(ValueError):
            idees.nova_idea(self.p, idees.Idea(text="  \n "))

    def test_mana_la_plantilla_del_projecte(self):
        (self.projecte / "plantilles" / "idea.md").write_text(
            "---\ntipus: idea\nfont:\netiquetes: [idea]\n---\n\n# {{titol}}\n\nPer a: \n",
            encoding="utf-8", newline="\n")
        f = idees.nova_idea(self.p, idees.Idea(
            titol="T", text="El text", cita="La cita", font="F", etiquetes=["nova", "idea"]))
        text = self.text(f)
        self.assertIn('font: "[[F]]"\n', text)
        self.assertIn("etiquetes: [idea, nova]\n", text)
        self.assertNotIn("utilitzada", text)  # la plantilla no en té: no s'hi afegeix
        # Sense {{cita}} ni {{text}}, van al final.
        self.assertTrue(text.endswith("# T\n\nPer a: \n\nEl text\n\n> La cita\n"), text)

    def test_les_plantilles_de_fabrica_fan_servir_tags(self):
        """La clau del vault i d'Obsidian, no `etiquetes` (`00 - Principis.md`, 2026-12-23)."""
        for grup in ("personatges", "llocs", "notes", "idees"):
            for idioma in ("ca", "es"):
                with self.subTest(grup=grup, idioma=idioma):
                    text = gestio.plantilla_de_fabrica(grup, idioma)
                    self.assertIn("\ntags: []\n", text)
                    self.assertNotIn("etiquetes:", text)
                    self.assertNotIn("\ndata:", text)  # `data` és temps històric; el dia de creació, `creada`

    def test_la_plantilla_de_fabrica_s_edita_al_projecte(self):
        cami = gestio.prepara_plantilla(self.p, "idees")
        self.assertEqual(cami, self.projecte / "plantilles" / "idea.md")
        self.assertIn("utilitzada: no", cami.read_text(encoding="utf-8"))

    def test_projecte_nou_sense_carpeta_d_idees(self):
        with tempfile.TemporaryDirectory() as d:
            arrel = gestio.crea_projecte(Path(d), "Prova")
            self.assertFalse((arrel / "idees").exists())
            self.assertTrue((arrel / "notes").is_dir())

    def test_enllac_i_cita(self):
        self.assertEqual(idees.enllac("a [b] | c"), "[[a b c]]")
        self.assertEqual(idees.enllac("  "), "")
        sencer = "[[a.pdf#page=3&text=x,y|a, p. 1]]"
        self.assertEqual(idees.enllac(sencer), sencer)
        self.assertEqual(idees.enllac_a_seccio("N", "Què: [res] #1"), "[[N#Què res 1]]")
        self.assertEqual([idees.font_visible(f) for f in (sencer, "[[N#S]]", "[[N]]", "N", "")],
                         ["a, p. 1", "N › S", "N", "N", ""])
        self.assertEqual(idees.cita("a\u2029b\n"), "> a\n> b")
        self.assertEqual(idees.cita("\n\n"), "")

    def test_seccio(self):
        text = "---\ntitol: T\n---\n\n# T\n\nAbans\n\n## Primera\n\nDins\n\n```\n# no\n```\n\nEncara\n"
        self.assertEqual(idees.seccio_a(text, text.index("Abans"), "T"), "")
        self.assertEqual(idees.seccio_a(text, text.index("Abans")), "T")
        self.assertEqual(idees.seccio_a(text, text.index("Dins"), "T"), "Primera")
        self.assertEqual(idees.seccio_a(text, text.index("Encara"), "T"), "Primera")
        self.assertEqual(idees.seccio_a("Res\n", 1), "")


if __name__ == "__main__":
    unittest.main()
