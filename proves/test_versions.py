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


class CanvisExterns(AmbCopia):
    """P3 i P4: quan el fitxer canvia al disc, es tria quina versió queda i l'altra no es perd."""

    def setUp(self):
        super().setUp()
        self.c = Projecte.obre(self.projecte).capitols[0]
        self.original = self.c.cami.read_bytes()
        self.c.capcalera.posa("estat", "revisat")
        self.c.cami.write_bytes(b"extern\n")

    def noves(self, abans):
        return {p.read_bytes() for p in set(versions.llista(self.projecte, self.c.relatiu)) - abans}

    def test_sobreescriu_desa_la_del_disc(self):
        abans = set(versions.llista(self.projecte, self.c.relatiu))
        self.c.desa(sobreescriu=True)
        self.assertIn(b"estat: revisat", self.c.cami.read_bytes())
        self.assertEqual(self.noves(abans), {b"extern\n", self.original})
        self.assertFalse(self.c.ha_canviat_al_disc())

    def test_sobreescriu_un_fitxer_desaparegut(self):
        self.c.cami.unlink()
        self.c.desa(sobreescriu=True)
        self.assertIn(b"estat: revisat", self.c.cami.read_bytes())

    def test_recarrega_desa_els_canvis(self):
        abans = set(versions.llista(self.projecte, self.c.relatiu))
        guardats = self.c.recarrega()
        self.assertEqual(self.c.document.text(), "extern\n")
        self.assertFalse(self.c.modificat)
        self.assertIn(b"estat: revisat", guardats.read_bytes())
        self.assertEqual(self.noves(abans), {guardats.read_bytes()})
        # El primer desat després de recarregar fa una instantània de la versió externa.
        self.c.capcalera.posa("estat", "final")
        self.c.desa()
        self.assertIn(b"extern\n", self.noves(abans))

    def test_recarrega_sense_canvis_no_fa_instantania(self):
        c = Projecte.obre(self.projecte).capitols[0]
        abans = versions.llista(self.projecte, c.relatiu)
        c.cami.write_bytes(b"un altre\n")
        self.assertIsNone(c.recarrega())
        self.assertEqual(versions.llista(self.projecte, c.relatiu), abans)


class Recuperacio(AmbCopia):
    def test_desa_llegeix_i_ignora_el_que_no_entén(self):
        from noto.nucli.recuperacio import Recuperacio as R

        r = R(self.tmp / "recuperacio")
        r.desa(self.projecte, "manuscrit/10-x.md", "Hola\r\n«món»\n", "abc", datetime(2026, 11, 20, 10, 0))
        r.desa(self.tmp / "un-altre", "manuscrit/10-x.md", "no és d'aquest projecte", None)
        (r.carpeta / "trencat.json").write_text("{a mitges", encoding="utf-8")
        (r.carpeta / "vell.json").write_text('{"versio": 0}', encoding="utf-8")
        [p] = r.pendents(self.projecte)
        self.assertEqual((p.relatiu, p.text, p.resum_disc), ("manuscrit/10-x.md", "Hola\r\n«món»\n", "abc"))
        r.esborra(self.projecte, "manuscrit/10-x.md")
        self.assertEqual(r.pendents(self.projecte), [])
        self.assertEqual(len(r.pendents(self.tmp / "un-altre")), 1)
