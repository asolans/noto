import re
import unittest
from datetime import datetime, timedelta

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
        self.assertEqual(b.name, "n.20261120-120001.md")  # el segon següent: Fàbula no llegeix «-2»
        self.assertEqual(versions.llista(self.projecte, "notes/n.md"), [a, b])

    def test_no_en_fa_cap_d_identica_a_la_darrera(self):
        a = versions.desa(self.projecte, "notes/n.md", b"u", datetime(2026, 11, 20, 12, 0, 0))
        self.assertEqual(versions.desa(self.projecte, "notes/n.md", b"u", datetime(2026, 11, 21, 9, 0, 0)), a)
        self.assertEqual(len(versions.llista(self.projecte, "notes/n.md")), 1)

    def test_n_hi_ha_com_a_molt_vint(self):
        for i in range(versions.MAXIM + 3):
            versions.desa(self.projecte, "notes/n.md", str(i).encode(), datetime(2026, 11, 20, 12, 0, i))
        queden = versions.llista(self.projecte, "notes/n.md")
        self.assertEqual(len(queden), versions.MAXIM)
        self.assertEqual(queden[0].read_bytes(), b"3")
        paperera = sorted(p.name for p in (self.projecte / ".paperera").iterdir() if "versio-" in p.name)
        self.assertEqual(len(paperera), 3)
        self.assertRegex(paperera[0], r"^\d{8}-\d{6}-versio-n\.20261120-120000\.md$")

    def test_versions_i_recuperar_conserva_l_id(self):
        versions.desa(self.projecte, "notes/n.md", "---\nid: e0000001\n---\nu dos\n".encode(), datetime(2026, 11, 20, 12))
        versions.desa(self.projecte, "notes/n.md", b"un dos tres\n", datetime(2026, 11, 21, 12))
        vs = versions.versions(self.projecte, "notes/n.md")
        self.assertEqual([v.moment.day for v in vs], [21, 20])
        self.assertEqual([v.paraules for v in vs], [3, 2])
        actual = "---\nid: abcdef12\ntitol: N\n---\nara\n"
        self.assertEqual(versions.per_recuperar(actual, "---\nid: e0000001\n---\nu dos\n"),
                         "---\nid: abcdef12\n---\nu dos\n")
        self.assertIn("id: abcdef12", versions.per_recuperar(actual, "sense capçalera\n"))
        self.assertEqual(versions.per_recuperar("sense id\n", "x\n"), "x\n")

    def test_llegeix_les_de_fabula(self):
        carpeta = self.projecte / ".versions" / "manuscrit"
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "10-x.20261101-080000.md").write_bytes(b"de Fabula\n")
        (carpeta / "10-x.20261101-080000.md.bak").write_bytes(b"no\n")
        (carpeta / "10-xy.20261101-080000.md").write_bytes(b"un altre\n")
        self.assertEqual([p.name for p in versions.llista(self.projecte, "manuscrit/10-x.md")],
                         ["10-x.20261101-080000.md"])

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
        c.cami.write_text("extern\n", encoding="utf-8", newline="\n")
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

    def test_una_cada_hora_mentre_s_escriu(self):
        from unittest import mock

        c = Projecte.obre(self.projecte).capitols[0]
        abans = versions.llista(self.projecte, c.relatiu)
        inici = 1_800_000_000.0

        def escriu(text, segons):
            c.document.cos += text
            with mock.patch("noto.nucli.projecte.time.time", return_value=inici + segons):
                c.desa()

        def noves():
            return [p for p in versions.llista(self.projecte, c.relatiu, c.id) if p not in abans]

        escriu("un\n", 0)  # l'estat d'abans de començar
        quantes = len(noves())
        escriu("dos\n", 1800)
        escriu("tres\n", 3599)
        self.assertEqual(len(noves()), quantes)
        escriu("quatre\n", 3600)  # el que hi havia al disc: fins a «tres»
        self.assertEqual(len(noves()), quantes + 1)
        self.assertTrue(noves()[-1].read_text(encoding="utf-8").endswith("dos\ntres\n"))
        escriu("cinc\n", 7199)  # l'hora torna a comptar des d'aquesta
        self.assertEqual(len(noves()), quantes + 1)

    def test_recarrega_sense_canvis_no_fa_instantania(self):
        c = Projecte.obre(self.projecte).capitols[0]
        abans = versions.llista(self.projecte, c.relatiu)
        c.cami.write_bytes(b"un altre\n")
        self.assertIsNone(c.recarrega())
        self.assertEqual(versions.llista(self.projecte, c.relatiu), abans)


def nota(id_, text):
    return (f"---\nid: {id_}\n---\n" if id_ else "") + text + "\n"


class Aclarida(unittest.TestCase):
    """En passar del límit, com més antigues, menys (`01 - Format.md`, §9)."""

    ARA = datetime(2026, 12, 24, 18)

    def queden(self, moments, maxim=versions.MAXIM):
        fora = set(versions.sobreres(moments, maxim))
        return [m for n, m in enumerate(moments) if n not in fora]

    def test_amb_lloc_no_se_n_treu_cap(self):
        self.assertEqual(versions.sobreres([self.ARA - timedelta(days=400 - n) for n in range(50)]), [])

    def test_primer_les_repetides_del_dia_mes_antic(self):
        dies = [self.ARA - timedelta(days=d, hours=h) for d in (10, 5, 0) for h in (3, 2, 1)]
        self.assertEqual(versions.sobreres(dies, 8), [0])
        self.assertEqual(versions.sobreres(dies, 5), [0, 1, 3, 4])  # la 2 i la 5, les últimes del dia

    def test_mesos_de_feina(self):
        """Quatre hores cada dia, durant mig any, amb una versió cada hora."""
        vives = []
        inici = datetime(2026, 1, 5, 15)
        for dia in range(180):
            for hora in range(4):
                vives = self.queden([*vives, inici + timedelta(days=dia, hours=hora)])
                self.assertLessEqual(len(vives), versions.MAXIM)
        avui = vives[-1].date()
        dies = [(avui - m.date()).days for m in vives]
        self.assertEqual((dies.count(0), dies.count(1)), (4, 4))
        self.assertEqual(sorted({d for d in dies if d < 30}), list(range(30)))  # cap dia sense
        self.assertGreater(max(dies), 85)
        velles = [m for m, d in zip(vives, dies) if d >= 30]
        self.assertEqual(len({m.isocalendar()[:2] for m in velles}), len(velles))  # una per setmana

    def test_una_tongada_no_fa_fora_les_antigues(self):
        velles = [self.ARA - timedelta(weeks=20 - n) for n in range(10)]
        vives = list(velles)
        for n in range(200):
            vives = self.queden([*vives, self.ARA + timedelta(minutes=n)])
        self.assertEqual(vives[:10], velles)
        self.assertEqual(len(vives), versions.MAXIM)
        self.assertEqual(vives[-1], self.ARA + timedelta(minutes=199))

    def test_la_darrera_es_queda_sempre(self):
        self.assertEqual(self.queden([self.ARA - timedelta(weeks=9 - n) for n in range(10)], 1), [self.ARA])


class SegueixenElDocument(AmbCopia):
    """Al projecte, per l'`id:`; al vault, movent-les (`01 - Format.md`, §9 i §19)."""

    def desa(self, arrel, relatiu, text, hora, id_=None):
        return versions.desa(arrel, relatiu, nota(id_, text).encode(), datetime(2026, 12, 1, hora))

    def test_en_reordenar_un_capitol(self):
        from noto.nucli import gestio

        p = Projecte.obre(self.projecte)
        c, id_ = p.capitols[0], p.capitols[0].id
        feta = versions.desa(self.projecte, c.relatiu, c.cami.read_bytes())
        vell = c.relatiu
        abans = versions.llista(self.projecte, vell, id_)
        self.assertTrue(gestio.mou_capitol(p, c, 2))
        self.assertNotEqual(c.relatiu, vell)
        self.assertEqual(versions.llista(self.projecte, c.relatiu, id_), abans)
        self.assertIn(feta, [v.cami for v in versions.versions(self.projecte, c.relatiu, id_)])
        # Continua sense repetir la darrera, encara que ara el nom sigui un altre.
        self.assertEqual(versions.desa(self.projecte, c.relatiu, c.cami.read_bytes()), abans[-1])

    def test_les_d_un_altre_document_amb_el_mateix_nom_no_hi_surten(self):
        a = self.desa(self.projecte, "notes/10-x.md", "de l'a", 9, "a1111111")
        b = self.desa(self.projecte, "notes/20-x.md", "del b", 10, "b2222222")
        antiga = self.desa(self.projecte, "notes/20-x.md", "sense id", 8)
        # S'han intercanviat el nom; la que no té `id:` va amb el nom.
        self.assertEqual(versions.llista(self.projecte, "notes/20-x.md", "a1111111"), [antiga, a])
        self.assertEqual(versions.llista(self.projecte, "notes/10-x.md", "b2222222"), [b])

    def test_la_poda_es_per_document(self):
        for hora in range(3):
            self.desa(self.projecte, "notes/vell.md", f"v{hora}", hora, "a1111111")
        self.desa(self.projecte, "notes/altre.md", "un altre", 0, "b2222222")
        for hora in range(3, 5):
            self.desa(self.projecte, "notes/nou.md", f"v{hora}", hora, "a1111111")
        tretes = versions.poda(self.projecte, "notes/nou.md", "a1111111", maxim=3)
        self.assertEqual([t.name.split("-", 2)[2][:11] for t in tretes], ["versio-vell"] * 2)
        self.assertEqual(len(versions.llista(self.projecte, "notes/nou.md", "a1111111")), 3)
        self.assertEqual(len(versions.llista(self.projecte, "notes/altre.md", "b2222222")), 1)

    def vault(self):
        v = self.tmp / "vault"
        (v / "Fonts/Sub").mkdir(parents=True)
        return v

    def test_al_vault_l_id_no_compta(self):
        """Una plantilla pot haver escampat el mateix `id:` a moltes notes."""
        v = self.vault()
        self.desa(v, "A.md", "a", 9, "a1111111")
        b = self.desa(v, "B.md", "b", 9, "a1111111")
        self.assertEqual(versions.llista(v, "B.md", "a1111111"), [b])

    def test_mou_una_nota(self):
        v = self.vault()
        self.desa(v, "Idea.md", "u", 9)
        self.desa(v, "Idea.md", "dos", 10)
        altra = self.desa(v, "Idea bona.md", "no es mou", 9)
        self.desa(v, "Fonts/Nota.md", "ja hi era", 9)
        (v / "Fonts/Nota.md").write_text("dos\n", encoding="utf-8", newline="")
        versions.mou(v, "Idea.md", "Fonts/Nota.md")
        self.assertEqual(versions.llista(v, "Idea.md"), [])
        self.assertTrue(altra.exists())
        # Cap de sobreescrita: la que tenia la mateixa hora, el segon següent.
        self.assertEqual([p.read_text(encoding="utf-8") for p in versions.llista(v, "Fonts/Nota.md")],
                         ["ja hi era\n", "u\n", "dos\n"])

    def test_mou_una_carpeta(self):
        v = self.vault()
        self.desa(v, "Fonts/A.md", "a", 9)
        self.desa(v, "Fonts/Sub/B.md", "b", 9)
        (v / "Arxiu").mkdir()
        (v / "Fonts").rename(v / "Arxiu/Fonts")
        versions.mou(v, "Fonts", "Arxiu/Fonts")
        self.assertEqual(len(versions.llista(v, "Arxiu/Fonts/A.md")), 1)
        self.assertEqual(len(versions.llista(v, "Arxiu/Fonts/Sub/B.md")), 1)
        self.assertFalse((v / ".versions/Fonts").exists())  # buida
        versions.mou(v, "Fonts/cap", "Arxiu/cap.pdf")  # res a moure


class Recuperacio(AmbCopia):
    def test_desa_llegeix_i_ignora_el_que_no_entén(self):
        from noto.nucli.recuperacio import Recuperacio as R

        r = R(self.tmp / "recuperacio")
        r.desa(self.projecte, "manuscrit/10-x.md", "Hola\r\n«món»\n", "abc", datetime(2026, 11, 20, 10, 0))
        r.desa(self.tmp / "un-altre", "manuscrit/10-x.md", "no és d'aquest projecte", None)
        (r.carpeta / "trencat.json").write_text("{a mitges", encoding="utf-8", newline="\n")
        (r.carpeta / "vell.json").write_text('{"versio": 0}', encoding="utf-8", newline="\n")
        [p] = r.pendents(self.projecte)
        self.assertEqual((p.relatiu, p.text, p.resum_disc), ("manuscrit/10-x.md", "Hola\r\n«món»\n", "abc"))
        r.esborra(self.projecte, "manuscrit/10-x.md")
        self.assertEqual(r.pendents(self.projecte), [])
        self.assertEqual(len(r.pendents(self.tmp / "un-altre")), 1)
