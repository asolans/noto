"""El resum del llibre (`01 - Format.md`, §37)."""

import tempfile
import unittest
from pathlib import Path

from noto.nucli import compilacio as comp
from noto.nucli import resum_pla
from noto.nucli.projecte import Projecte


class Resum(unittest.TestCase):
    def setUp(self):
        dir_ = tempfile.TemporaryDirectory()
        self.addCleanup(dir_.cleanup)
        self.arrel = Path(dir_.name) / "llibre"
        for relatiu, text in {
            "projecte.md": "---\ntitol: Prova\nidioma: es-ES\nautor: A\n---\n",
            "manuscrit/10-u.md": "---\ntitol: U\nsinopsi: \"# Primer *no* [[Anna|l'Anna]]. ¶ 1. Segon\"\n---\n\n"
                                 "### Una\n<!-- sinopsi: Va； torna ¶ - i prou -->\n\nText.\n\n### Dues\n\nText.\n",
            "manuscrit/20-dos.md": "---\ntitol: Dos\n---\n\nText.\n",
            "safata/tres.md": "---\ntitol: Apartat\nsinopsi: Fora\n---\n",
        }.items():
            (self.arrel / relatiu).parent.mkdir(parents=True, exist_ok=True)
            (self.arrel / relatiu).write_text(text, encoding="utf-8", newline="")
        self.p = Projecte.obre(self.arrel)

    def test_text(self):
        r = resum_pla.fes(self.p)
        self.assertEqual(r.capitols, 2)
        self.assertEqual(r.text, (
            '---\ntitle: "Prova"\nsubtitle: "Resumen"\nauthor: "A"\nlang: "es-ES"\n---\n\n'
            "# 1. U\n\n\\# Primer \\*no\\* l'Anna.\n\n1\\. Segon\n\n"
            "## Una\n\nVa; torna\n\n\\- i prou\n\n## Dues\n\n# 2. Dos\n"))

    def test_sense_escenes(self):
        text = resum_pla.fes(self.p, escenes=False).text
        self.assertNotIn("## ", text)
        self.assertIn("1\\. Segon\n\n# 2. Dos\n", text)

    @unittest.skipUnless(comp.pandoc(), "cal pandoc")
    def test_els_signes_surten_tal_com_s_han_escrit(self):
        desti = self.arrel.parent / "r.html"
        comp.exporta(resum_pla.fes(self.p), desti)
        text = " ".join(desti.read_text(encoding="utf-8").replace("’", "'").split())
        self.assertIn("<p># Primer *no* l'Anna.</p>", text)
        self.assertIn("<p>1. Segon</p>", text)
        self.assertIn("<p>- i prou</p>", text)


if __name__ == "__main__":
    unittest.main()
