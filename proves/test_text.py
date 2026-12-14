"""Escenes, enllaços, recompte i noms."""

import tempfile
import unittest
from pathlib import Path

from noto.nucli import escenes, noms
from noto.nucli.enllacos import pagina, troba
from noto.nucli.recompte import compta


class Escenes(unittest.TestCase):
    def test_escenes_i_metadades(self):
        cos = (
            "# Capítol\n\nPreàmbul.\n\n"
            "### Una\n<!-- pov: Anna; data: 1936 -->\n\nText.\n\n"
            "```\n### no\n```\n"
            "#### tampoc\n"
            "### Dues\n<!-- això no -->\n"
            "### Tres\n\n<!-- pov: separat del títol -->\n"
            "### Quatre\n\n\n<!-- pov: lluny del títol -->\n"
        )
        e = escenes.analitza(cos)
        self.assertEqual(e.titol, "Capítol")
        self.assertIsNone(escenes.analitza("## Segon nivell\n\nText.\n").titol)
        self.assertEqual(escenes.analitza("```\n# codi\n```\n# Bo\n").titol, "Bo")
        self.assertEqual([x.titol for x in e.escenes], ["Una", "Dues", "Tres", "Quatre"])
        self.assertEqual(e.escenes[0].metadades, {"pov": "Anna", "data": "1936"})
        self.assertIsNone(e.escenes[1].metadades)
        # Una línia buida entremig és la separació: Fàbula les hi llegeix i Phileas les desa així.
        self.assertEqual(e.escenes[2].metadades, {"pov": "separat del títol"})
        self.assertIsNone(e.escenes[3].metadades)
        self.assertEqual(cos[: e.preambul_fi], "# Capítol\n\nPreàmbul.\n\n")
        self.assertEqual(e.escenes[0].fi, e.escenes[1].inici)
        self.assertEqual(e.escenes[-1].fi, len(cos))

    def test_metadades_parcials_no_valen(self):
        self.assertIsNone(escenes.llegeix_metadades("<!-- pov: Anna; sense dos punts -->"))
        self.assertEqual(escenes.llegeix_metadades("<!-- estat: final; -->"), {"estat": "final"})
        self.assertIsNone(escenes.llegeix_metadades("<!--  -->"))

    def test_dates(self):
        for d in ("1936", "1936-07", "1936-07-18"):
            self.assertTrue(escenes.data_valida(d), d)
        for d in ("1936-13", "36-07-18", "18/07/1936", "1936-07-32"):
            self.assertFalse(escenes.data_valida(d), d)


class Enllacos(unittest.TestCase):
    def test_formes(self):
        ls = troba("[[a]] [[b|text]] [[c#Secció]] [[d#^bloc]] ![[e.png]] [[#local]]")
        self.assertEqual(
            [(l.desti, l.seccio, l.text, l.adjunt) for l in ls],
            [
                ("a", None, None, False),
                ("b", None, "text", False),
                ("c", "Secció", None, False),
                ("d", "^bloc", None, False),
                ("e.png", None, None, True),
                ("", "local", None, False),
            ],
        )

    def test_exclusions(self):
        cos = "`[[codi]]` <!-- [[comentari]] --> %%[[nota]]%%\n```\n[[bloc]]\n```\n[[sí]]\n"
        self.assertEqual([l.desti for l in troba(cos)], ["sí"])


class PaginaDUnPdf(unittest.TestCase):
    def test_page_n(self):
        self.assertEqual(troba("[[Llibre.pdf#page=25|p. 12]]")[0].seccio, "page=25")
        self.assertEqual(pagina("page=25"), 24)
        self.assertEqual(pagina(" page = 1 "), 0)
        self.assertEqual(pagina("page=3&zoom=50"), 2)
        for no in (None, "", "page=0", "page=", "page=x", "Capítol", "^bloc", "pages=2"):
            self.assertIsNone(pagina(no), no)


class Recompte(unittest.TestCase):
    """La regla de Fàbula (`01 - Format.md`, §7)."""

    def casos(self, casos):
        for text, esperat in casos:
            self.assertEqual(compta(text), esperat, repr(text))

    def test_paraules(self):
        self.casos([
            ("", 0),
            ("Una dues tres.", 3),
            ("L'Anna i la Neus, per-què no?", 6),
            ("Col·lecció d’aigua", 2),
            ("Diàleg — amb guió llarg… i «cometes».", 6),
            ("snake_case 1936-07-18", 2),
            ("— · … ***", 0),
        ])

    def test_el_que_no_compta(self):
        self.casos([
            ("# Títol\n\nText aquí.", 2),
            ("### Escena\n<!-- pov: Anna -->\nText.", 1),
            ("Text <!-- comentari\nllarg --> final.", 2),
            ("Un\n\n---\n\ndos", 2),
            ("#etiqueta no és un títol", 5),
        ])

    def test_tot_la_resta_compta(self):
        self.casos([
            ("Text %%nota llarga%% final.", 4),
            ("Abans\n```\n# no és títol\n```\ndesprés", 5),
            ("Text[^1] amb nota.\n\n[^1]: La nota compta.", 7),
            ("Veu [[Anna Puig|la germana]] ara.", 5),
            ("Imatge ![[foto.png]] aquí.", 3),
            ("ut {++afegit++} {--tret del tot--} {~~vell~>nou~~} {>>comentari llarg<<} {==ressalt==}", 9),
            ("#etiqueta/niada i #altra", 3),
        ])

    def test_recomptes_verificats_amb_fabula(self):
        from noto.nucli.projecte import Projecte
        from .base import FABULA_LOREM

        p = Projecte.obre(FABULA_LOREM)
        fabula = {
            "5-proleg.md": (21, []),
            "10-lorem-ipsum.md": (68, [41, 27]),
            "20-dolor-sit.md": (31, [31]),
            "30-consectetur.md": (42, [12, 21]),
            "40-sense-capcalera.md": (12, []),
        }
        for c in p.capitols:
            total, escenes_ = fabula[c.cami.name]
            self.assertEqual(c.paraules, total, c.relatiu)
            self.assertEqual([c.paraules_escena(e) for e in c.escenes], escenes_, c.relatiu)


class Noms(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(noms.slug("Anna Puig"), "anna-puig")
        self.assertEqual(noms.slug("Col·lecció d'Àngels"), "colleccio-d-angels")
        self.assertEqual(noms.slug("  ¿¡!?  "), "sense-titol")
        self.assertEqual(noms.slug("El pou: 1936"), "el-pou-1936")

    def test_normalitza(self):
        self.assertEqual(noms.normalitza("Aigua  Subterrània"), noms.normalitza("aigua subterrania"))

    def test_ordre_natural(self):
        noms_ = ["10-b.md", "2-a.md", "1-z.md", "B.md", "a.md"]
        self.assertEqual(sorted(noms_, key=noms.ordre_natural), ["1-z.md", "2-a.md", "10-b.md", "a.md", "B.md"])

    def test_nom_lliure(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.assertEqual(noms.nom_lliure(d, "x").name, "x.md")
            (d / "X.md").touch()
            (d / "x-2.md").touch()
            self.assertEqual(noms.nom_lliure(d, "x").name, "x-3.md")

    def test_titol_de_nom(self):
        self.assertEqual(noms.titol_de_nom("40-sense-capcalera"), "sense capcalera")
        self.assertEqual(noms.titol_de_nom("30-consectetur"), "consectetur")
        self.assertEqual(noms.titol_de_nom("El_pou vell"), "El pou vell")
        self.assertEqual(noms.titol_de_nom("10-"), "10-")

    def test_nou_id(self):
        i = noms.nou_id(["aaaaaaaa"])
        self.assertRegex(i, r"^[0-9a-f]{8}$")
        self.assertEqual(noms.treu_prefix("10-el-pou"), "el-pou")


if __name__ == "__main__":
    unittest.main()
