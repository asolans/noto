"""Portar una nota del vault al projecte (`01 - Format.md`, §22)."""

import unittest

from noto.nucli import portar
from noto.nucli.projecte import MANUSCRIT, Projecte

from .base import AmbCopia

NOTA = (
    "---\n"
    "aliases: [Bàrbara]\n"
    "tags: [\"#dona\", partera]\n"
    "cssclass: ample\n"
    "---\n"
    "# Barentsdr van der Maes, Barbertje\n"
    "\n"
    "Esposa de [[Carelsz, Pieter]]. Vegeu [[Purmerend|el seu poble]] i [[Llibre#Capítol 2]].\n"
    "\n"
    "![[retrat.jpg|300]]\n"
    "\n"
    "Exerceix de partera ![[fitxa-parteres]] (font: [catàleg](Fonts/cataleg.md), [web](https://rkd.nl)).\n"
    "\n"
    "`[[no és un enllaç]]` ![vista](Imatges/delft.png)\n"
)


class Proposta(unittest.TestCase):
    def test_grup_per_la_carpeta(self):
        self.assertEqual(portar.grup_proposat("Persones/Rembrandt.md"), "personatges")
        self.assertEqual(portar.grup_proposat("Llocs/Delft.md"), "llocs")
        self.assertEqual(portar.grup_proposat("Llocs/Països Baixos/Delft.md"), "llocs")
        self.assertEqual(portar.grup_proposat("Obra/La cadernera.md"), "notes")
        self.assertEqual(portar.grup_proposat("Nota solta.md"), "notes")
        # Una carpeta que es diu com un grup del projecte, aquell grup (sense accents ni majúscules).
        self.assertEqual(portar.grup_proposat("Objectes/Clau.md", ["objectes"]), "objectes")
        self.assertEqual(portar.grup_proposat("Idees/X.md"), "idees")
        self.assertEqual(portar.grup_proposat("Recerca/X.md", ["recerca"]), "notes")

    def test_titol(self):
        self.assertEqual(portar.titol_proposat("Barentsdr van der Maes, Barbertje"), "Barbertje Barentsdr van der Maes")
        self.assertEqual(portar.titol_proposat("Delft"), "Delft")
        self.assertEqual(portar.titol_proposat("Gran tro, El"), "El Gran tro")
        self.assertEqual(portar.titol_proposat("Un, dos, tres"), "Un, dos, tres")  # més d'una coma
        self.assertEqual(portar.titol_proposat("Coma al final,"), "Coma al final,")


class Text(unittest.TestCase):
    def test_sense_enllacos_ni_imatges(self):
        cos, alies, etiquetes = portar.text_portat(NOTA, "Barentsdr van der Maes, Barbertje", "Barbertje")
        self.assertEqual(cos, (
            "Esposa de Carelsz, Pieter. Vegeu el seu poble i Llibre.\n"
            "\n"
            "(imatge: retrat.jpg)\n"
            "\n"
            "Exerceix de partera fitxa-parteres (font: catàleg, [web](https://rkd.nl)).\n"
            "\n"
            "`[[no és un enllaç]]` (imatge: delft.png)"
        ))
        self.assertEqual(alies, ["Bàrbara"])
        self.assertEqual(etiquetes, ["dona", "partera"])

    def test_el_titol_es_queda_si_no_es_el_nom(self):
        cos, _a, _e = portar.text_portat("# Una altra cosa\n\nText.\n", "Nota", "Nota")
        self.assertEqual(cos, "# Una altra cosa\n\nText.")

    def test_codi_intacte(self):
        text = "```\n![[foto.png]] [[a]]\n```\n"
        self.assertEqual(portar.sense_enllacos(text), text)


class DatesDeVida(unittest.TestCase):
    def test_claus_i_valors(self):
        d = portar.dates_de_vida
        self.assertEqual(d("---\nBorn: 1915-07-20\nDeath: \"[[1936-08-15]]\"\n---\nx"),
                         {"naixement": "1915-07-20", "mort": "1936-08-15"})
        # L'hora se'n va; una clau sense data es deixa i es mira la següent.
        self.assertEqual(d("---\nDefunció: 1936-08-15T10:00\nnaixement: Londres, 1890\nbirth: 1890\n---\n"),
                         {"naixement": "1890", "mort": "1936-08-15"})
        self.assertEqual(d("---\nData de naixement: 1915-07\n---\n"), {"naixement": "1915-07"})
        self.assertEqual(d("---\nmort: 1936-02-30\n---\n"), {})  # no és cap dia
        self.assertEqual(d("Sense capçalera\n"), {})


class Porta(AmbCopia):
    ORIGEN = "Persones/Barentsdr van der Maes, Barbertje.md"

    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def text(self, element):
        return element.cami.read_text(encoding="utf-8")

    def test_naixement_i_mort(self):
        nota = NOTA.replace("cssclass: ample\n", "born: 1610-03-02\nmort: 1667\n")
        f = portar.porta(self.p, "personatges", "Barbertje", nota, "Barbertje", self.ORIGEN)
        cap = f.capcalera
        self.assertEqual((cap.text_de("naixement"), cap.text_de("mort")), ("1610-03-02", "1667"))
        self.assertIn("naixement: 1610-03-02\nmort: 1667\ntags:", self.text(f))  # al lloc de la plantilla
        # A un altre grup no hi van; i amb una plantilla del projecte que no les té, al final.
        lloc = portar.porta(self.p, "llocs", "Delft", nota, "Delft", "Llocs/Delft.md")
        self.assertIsNone(lloc.capcalera.text_de("naixement"))
        (self.projecte / "plantilles" / "personatge.md").write_text(
            "---\ntipus: personatge\n---\n\n# {{titol}}\n", encoding="utf-8", newline="")
        f = portar.porta(self.p, "personatges", "Altra", nota, "Altra", "Persones/Altra.md")
        self.assertRegex(self.text(f), r"origen: Persones/Altra.md\nnaixement: 1610-03-02\nmort: 1667\n---")

    def test_fitxa_de_personatge(self):
        f = portar.porta(self.p, "personatges", "Barbertje Barentsdr", NOTA,
                         "Barentsdr van der Maes, Barbertje", self.ORIGEN, avui="2026-11-30")
        self.assertEqual(f.cami, self.projecte / "personatges" / "barbertje-barentsdr.md")
        self.assertIn(f, self.p.grups["personatges"])
        id_ = f.capcalera.text_de("id")
        self.assertEqual(self.text(f), (
            "---\n"
            f"id: {id_}\n"
            "tipus: personatge\n"
            "alies: [Bàrbara]\n"
            "naixement:\n"  # la plantilla les porta buides
            "mort:\n"
            "tags: [dona, partera]\n"
            f"origen: {self.ORIGEN}\n"
            "---\n"
            "\n"
            "# Barbertje Barentsdr\n"
            "\n"
            "## Aparença\n"
            "\n"
            "## Caràcter\n"
            "\n"
            "## Història\n"
            "\n"
            "## Relacions\n"
            "\n"
            "Esposa de Carelsz, Pieter. Vegeu el seu poble i Llibre.\n"
            "\n"
            "(imatge: retrat.jpg)\n"
            "\n"
            "Exerceix de partera fitxa-parteres (font: catàleg, [web](https://rkd.nl)).\n"
            "\n"
            "`[[no és un enllaç]]` (imatge: delft.png)\n"
        ))
        self.assertIs(portar.ja_portada(self.p, self.ORIGEN), f)
        self.assertIsNone(portar.ja_portada(self.p, "Persones/Una altra.md"))
        self.assertIs(portar.mateix_titol(self.p, "personatges", " barbertje  BARENTSDR "), f)

    def test_grup_nou(self):
        f = portar.porta(self.p, "objectes", "Clau", "Una clau.\n", "Clau", "Objectes/Clau.md")
        self.assertTrue((self.projecte / "objectes").is_dir())
        self.assertEqual(f.capcalera.text_de("tipus"), "objecte")
        self.assertTrue(self.text(f).endswith("# Clau\n\nUna clau.\n"))

    def test_capitol(self):
        abans = len(self.p.capitols)
        c = portar.porta(self.p, MANUSCRIT, "La ronda", "Text del [[capítol]].\n", "La ronda", "Obra/La ronda.md")
        self.assertEqual(len(self.p.capitols), abans + 1)
        self.assertIs(self.p.capitols[-1], c)
        self.assertEqual(c.capcalera.text_de("origen"), "Obra/La ronda.md")
        self.assertEqual(c.titol, "La ronda")
        self.assertTrue(self.text(c).endswith("---\n\nText del capítol.\n"))

    def test_afegir_a_una_fitxa(self):
        actual = "---\nid: a1b2c3d4\n---\r\n\r\n# Anna\r\n\r\nEra.\r\n\r\n"
        self.assertEqual(portar.amb_el_text_afegit(actual, "# Anna\n\nI [[Neus]].\n", "Anna", "Anna"),
                         "---\nid: a1b2c3d4\n---\r\n\r\n# Anna\r\n\r\nEra.\r\n\r\nI Neus.\r\n")
        self.assertEqual(portar.amb_el_text_afegit("X\n", "", "Anna", "Anna"), "X\n")

    def test_origen_i_portades(self):
        f = portar.porta(self.p, "personatges", "Pere", "Text.\n", "Pere", "Persones/Pere.md")
        self.assertEqual(portar.origen_de(f), "Persones/Pere.md")
        self.assertEqual(portar.portades(self.p, "Persones/Pere.md"), [f])
        for valor in ("Breda", "/etc/nota.md", "../fora.md", "a\\b.md", ""):  # de l'usuari, o fora del vault
            f.capcalera.posa("origen", valor)
            self.assertIsNone(portar.origen_de(f), valor)

    def test_posa_origen(self):
        f = portar.porta(self.p, "personatges", "Pere", "Text.\n", "Pere", "Persones/Pere.md")
        abans = self.text(f)
        portar.posa_origen(f, "Gent/Pere.md")
        self.assertEqual(self.text(f), abans.replace("Persones/Pere.md", "Gent/Pere.md"))


class Origen(unittest.TestCase):
    def test_trasllada(self):
        t = portar.trasllada_origen
        self.assertEqual(t("A/x.md", [("A/x.md", "B/y.md")]), "B/y.md")
        self.assertEqual(t("A/b/x.md", [("A", "C/A")]), "C/A/b/x.md")
        self.assertIsNone(t("AB/x.md", [("A", "C")]))
        self.assertIsNone(t("A/x.md", []))

    def test_proposa(self):
        p = portar.proposa_origen
        self.assertEqual(p("A/x.md", ["B/X.md", "B/xx.md"]), "B/X.md")
        self.assertIsNone(p("A/x.md", ["B/x.md", "C/x.md"]))
        self.assertIsNone(p("A/x.md", ["B/y.md"]))


if __name__ == "__main__":
    unittest.main()
