"""Escenes, enllaços, recompte i noms."""

import tempfile
import unittest
from pathlib import Path

from noto.nucli import escenes, noms
from noto.nucli.enllacos import troba
from noto.nucli.recompte import compta


class Escenes(unittest.TestCase):
    def test_escenes_i_metadades(self):
        cos = (
            "# Capítol\n\nPreàmbul.\n\n"
            "### Una\n<!-- pov: Anna; data: 1936 -->\n\nText.\n\n"
            "```\n### no\n```\n"
            "#### tampoc\n"
            "### Dues\n<!-- això no -->\n"
            "### Tres\n\n<!-- pov: lluny del títol -->\n"
        )
        e = escenes.analitza(cos)
        self.assertEqual(e.titol, "Capítol")
        self.assertEqual([x.titol for x in e.escenes], ["Una", "Dues", "Tres"])
        self.assertEqual(e.escenes[0].metadades, {"pov": "Anna", "data": "1936"})
        self.assertIsNone(e.escenes[1].metadades)
        self.assertIsNone(e.escenes[2].metadades)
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


class Recompte(unittest.TestCase):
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
            ("snake_case 1936-07-18", 3),
        ])

    def test_el_que_no_compta(self):
        self.casos([
            ("# Títol\n\nText aquí.", 2),
            ("### Escena\n<!-- pov: Anna -->\nText.", 1),
            ("Text %%nota llarga%% final.", 2),
            ("Abans\n```\ncodi molt llarg\n```\ndesprés", 2),
            ("Text[^1] amb nota.\n\n[^1]: La nota compta.", 6),
            ("Un\n\n---\n\ndos", 2),
        ])

    def test_enllacos_i_marques(self):
        self.casos([
            ("Veu [[Anna Puig|la germana]] ara.", 4),
            ("Al [[Mas Roig#Història]].", 3),
            ("Imatge ![[foto.png]] aquí.", 2),
            ("[text visible](https://example.com/a-b-c)", 2),
            ("Vegeu https://example.com/a/b/c ara.", 3),
            ("ut {++afegit++} {--tret del tot--} {~~vell~>nou~~} {>>comentari llarg<<} {==ressalt==}", 4),
            ("#etiqueta/niada i #altra", 3),
        ])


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

    def test_nou_id(self):
        i = noms.nou_id(["aaaaaaaa"])
        self.assertRegex(i, r"^[0-9a-f]{8}$")
        self.assertEqual(noms.treu_prefix("10-el-pou"), "el-pou")


if __name__ == "__main__":
    unittest.main()
