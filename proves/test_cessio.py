"""El document cedit a la Pi no el canvia res del nucli (`01 - Format.md`, §29)."""

import tempfile
import unittest
from pathlib import Path

from noto.nucli import cessio, fitxer, paperera, reanomena
from noto.nucli import vault as vlt


class Cessio(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.addCleanup(cessio.cedeix, None)
        self.arrel = Path(t.name)
        self.carpeta, self.desti = self.arrel / "Fonts", self.arrel / "Altres"
        self.carpeta.mkdir()
        self.desti.mkdir()
        self.nota, self.altra = self.carpeta / "nota.md", self.carpeta / "altra.md"
        for c in (self.nota, self.altra):
            c.write_text("Text.\n", encoding="utf-8", newline="\n")
        cessio.cedeix(self.nota)

    def test_no_es_desa_ni_es_mou_ni_es_retira(self):
        empremta = fitxer.empremta_actual(self.nota)
        for fes in (
            lambda: fitxer.desa(self.nota, "x", empremta=empremta),
            lambda: paperera.retira(self.arrel, "Fonts/nota.md"),
            lambda: vlt.mou(self.arrel, self.nota, self.desti),
            lambda: vlt.mou(self.arrel, self.carpeta, self.desti),  # la carpeta que el té a dins
            lambda: vlt.a_trash(self.arrel, self.carpeta),
            lambda: reanomena.reanomena(self.arrel, [("Fonts/altra.md", "Fonts/b.md"), ("Fonts/nota.md", "Fonts/c.md")]),
        ):
            with self.assertRaises(cessio.DocumentCedit):
                fes()
        self.assertEqual(sorted(p.name for p in self.carpeta.iterdir()), ["altra.md", "nota.md"])
        with self.assertRaises(vlt.MouEnPart):
            vlt.mou_diversos([(self.nota, self.desti / "nota.md")])
        self.assertEqual(self.nota.read_text(encoding="utf-8"), "Text.\n")

    def test_els_altres_i_el_que_arriba_de_la_pi(self):
        fitxer.desa(self.altra, "x", empremta=fitxer.empremta_actual(self.altra))
        with cessio.permet():
            fitxer.desa(self.nota, "De la Pi.\n", empremta=fitxer.empremta_actual(self.nota))
        self.assertTrue(cessio.es_cedit(self.nota))
        cessio.cedeix(None)
        self.assertEqual(vlt.mou(self.arrel, self.nota, self.desti), self.desti / "nota.md")


if __name__ == "__main__":
    unittest.main()
