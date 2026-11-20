import re
from datetime import datetime

from noto.nucli import fitxer, versions
from noto.nucli.projecte import Projecte

from .base import AmbCopia


class Instantanies(AmbCopia):
    def test_nom_com_fabula(self):
        cami = versions.desa(self.projecte, "manuscrit/10-x.md", b"a\n", datetime(2026, 11, 20, 13, 59, 48))
        self.assertEqual(cami, self.projecte / ".versions" / "manuscrit" / "10-x.20261120-135948.md")
        self.assertEqual(cami.read_bytes(), b"a\n")

    def test_no_sobreescriu(self):
        moment = datetime(2026, 11, 20, 12, 0, 0)
        a = versions.desa(self.projecte, "notes/n.md", b"u", moment)
        self.assertEqual(versions.desa(self.projecte, "notes/n.md", b"u", moment), a)
        b = versions.desa(self.projecte, "notes/n.md", b"dos", moment)
        self.assertEqual(b.name, "n.20261120-120000-2.md")
        self.assertEqual(versions.llista(self.projecte, "notes/n.md"), [a, b])

    def test_una_per_sessio_amb_els_bytes_originals(self):
        p = Projecte.obre(self.projecte)
        c = next(c for c in p.capitols if c.cami.name == "20-dolor-sit.md")  # CRLF
        original = c.cami.read_bytes()
        abans = set(versions.llista(self.projecte, c.relatiu))
        for estat in ("revisat", "final", "esborrany"):
            c.capcalera.posa("estat", estat)
            c.desa(permet_tancat=True)
        noves = set(versions.llista(self.projecte, c.relatiu)) - abans
        self.assertEqual(len(noves), 1)
        nova = noves.pop()
        self.assertRegex(nova.name, r"^20-dolor-sit\.\d{8}-\d{6}\.md$")
        self.assertEqual(nova.read_bytes(), original)

    def test_sense_canvis_no_hi_ha_instantania(self):
        p = Projecte.obre(self.projecte)
        abans = sorted((self.projecte / ".versions").rglob("*"))
        for e in p.elements():
            e.desa()
        self.assertEqual(sorted((self.projecte / ".versions").rglob("*")), abans)

    def test_conflicte_no_fa_instantania(self):
        p = Projecte.obre(self.projecte)
        c = p.capitols[0]
        c.cami.write_text("extern\n", encoding="utf-8")
        c.capcalera.posa("estat", "revisat")
        abans = versions.llista(self.projecte, c.relatiu)
        with self.assertRaises(fitxer.ConflicteExtern):
            c.desa()
        self.assertEqual(versions.llista(self.projecte, c.relatiu), abans)
