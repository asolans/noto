import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from noto.nucli import gestio, reanomena
from noto.nucli.projecte import CapitolTancat, Projecte

from .base import AmbCopia


def noms(p):
    return [c.cami.name for c in p.capitols]


class ProjecteNou(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_crea(self):
        arrel = gestio.crea_projecte(self.tmp, "La casa del pou", "Anna", "ca", primer_capitol="Capítol 1")
        self.assertEqual(arrel, self.tmp / "la-casa-del-pou")
        self.assertEqual(
            (arrel / "projecte.md").read_text(encoding="utf-8"),
            "---\ntitol: La casa del pou\nautor: Anna\nidioma: ca\nestats: [esborrany, revisat, final]\n---\n",
        )
        p = Projecte.obre(arrel)
        self.assertEqual(p.titol, "La casa del pou")
        self.assertEqual(list(p.grups), ["personatges", "llocs", "notes", "recerca"])
        self.assertEqual(noms(p), ["10-capitol-1.md"])
        c = p.capitols[0]
        self.assertEqual(c.titol, "Capítol 1")
        self.assertEqual(c.estat, "esborrany")
        self.assertRegex(c.id, r"^[0-9a-f]{8}$")
        self.assertEqual(gestio.titol_de_projecte(arrel), "La casa del pou")

    def test_mai_dins_d_una_carpeta_que_ja_hi_era(self):
        (self.tmp / "pou").mkdir()
        (self.tmp / "pou" / "meu.txt").write_text("no es toca", encoding="utf-8", newline="\n")
        arrel = gestio.crea_projecte(self.tmp, "Pou", idioma=None)
        self.assertEqual(arrel.name, "pou-2")
        self.assertEqual((arrel / "projecte.md").read_text(encoding="utf-8"), "---\ntitol: Pou\nestats: [esborrany, revisat, final]\n---\n")
        self.assertEqual(os.listdir(self.tmp / "pou"), ["meu.txt"])

    def test_linia_d_ordres(self):
        import io
        from contextlib import redirect_stdout

        from noto import cli
        sortida = io.StringIO()
        with redirect_stdout(sortida):
            self.assertEqual(cli.main(["nou", str(self.tmp), "Pou", "--idioma", "es"]), 0)
        self.assertEqual(sortida.getvalue().strip(), str(self.tmp / "pou"))
        self.assertIn("idioma: es", (self.tmp / "pou" / "projecte.md").read_text(encoding="utf-8"))
        # Els estats i el primer capítol, en l'idioma del projecte (P12).
        projecte = Projecte.obre(self.tmp / "pou")
        self.assertEqual(projecte.estats, ["borrador", "revisado", "final"])
        capitol = projecte.capitols[0]
        self.assertEqual((capitol.cami.name, capitol.titol, capitol.estat), ("10-capitulo-1.md", "Capítulo 1", "borrador"))

    def test_estats_en_l_idioma_del_projecte(self):
        self.assertEqual(gestio.estats_de_fabrica("ca"), ["esborrany", "revisat", "final"])
        self.assertEqual(gestio.estats_de_fabrica("es-ES"), ["borrador", "revisado", "final"])
        # un idioma sense estats propis, o cap: els de Fàbula
        self.assertEqual(gestio.estats_de_fabrica("en-GB"), gestio.ESTATS_DE_FABRICA)
        self.assertEqual(gestio.estats_de_fabrica(None), gestio.ESTATS_DE_FABRICA)
        self.assertEqual(gestio.titol_primer_capitol("es"), "Capítulo 1")
        self.assertEqual(gestio.titol_primer_capitol("de"), "Capítol 1")
        # la llista de fàbrica no es pot canviar des de fora
        gestio.estats_de_fabrica("ca").append("x")
        self.assertEqual(gestio.ESTATS_DE_FABRICA, ["esborrany", "revisat", "final"])

    def test_titol_buit(self):
        with self.assertRaises(ValueError):
            gestio.crea_projecte(self.tmp, "  ")


class CopiaDelProjecte(AmbCopia):
    def bytes_(self, arrel):
        return {q.relative_to(arrel): q.read_bytes() for q in arrel.rglob("*") if q.is_file()}

    def test_copia_tot_i_canvia_nomes_el_titol(self):
        abans = self.bytes_(self.projecte)
        arrel = gestio.copia_projecte(self.projecte, self.tmp / "llibres", "La segona versió")
        self.assertEqual(arrel, self.tmp / "llibres" / "la-segona-versio")
        self.assertEqual(self.bytes_(self.projecte), abans)  # l'original no es toca
        copia = self.bytes_(arrel)
        projecte_md = Path("projecte.md")
        # Tot hi és (també .versions/, .paperera/ i .fabula/), igual, llevat del títol
        # i de la instantània de projecte.md que se'n fa abans de canviar-lo (P4).
        self.assertTrue(set(abans) <= set(copia))
        self.assertTrue(all(copia[k] == v for k, v in abans.items() if k != projecte_md))
        self.assertTrue(any(k.parts[0] == ".versions" for k in set(copia) - set(abans)))
        self.assertTrue(any(k.parts[0] == ".fabula" for k in abans))
        self.assertEqual(Projecte.obre(arrel).titol, "La segona versió")
        self.assertEqual(
            copia[projecte_md].decode().replace("titol: La segona versió", "titol: Lorem ipsum"),
            abans[projecte_md].decode(),
        )

    def test_mai_dins_d_una_carpeta_que_ja_hi_era_ni_del_projecte(self):
        primera = gestio.copia_projecte(self.projecte, self.tmp, "Lorem ipsum")
        segona = gestio.copia_projecte(self.projecte, self.tmp, "Lorem ipsum")
        self.assertEqual((primera.name, segona.name), ("lorem-ipsum", "lorem-ipsum-2"))
        with self.assertRaises(ValueError):
            gestio.copia_projecte(self.projecte, self.projecte / "copies", "Còpia")
        self.assertFalse((self.projecte / "copies").exists())
        with self.assertRaises(ValueError):
            gestio.copia_projecte(self.projecte, self.tmp, "  ")
        with self.assertRaises(ValueError):
            gestio.copia_projecte(self.tmp / "no-hi-es", self.tmp, "Còpia")

    def test_si_falla_a_mitges_no_en_queda_res(self):
        with mock.patch("noto.nucli.dades_projecte.aplica", side_effect=OSError("disc ple")):
            with self.assertRaises(OSError):
                gestio.copia_projecte(self.projecte, self.tmp / "llibres", "Còpia")
        self.assertEqual(list((self.tmp / "llibres").iterdir()), [])


class Capitols(AmbCopia):
    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def capitol(self, nom):
        return next(c for c in self.p.capitols if c.cami.name == nom)

    def bytes_(self):
        return {p.relative_to(self.projecte).as_posix(): p.read_bytes()
                for p in self.projecte.rglob("*") if p.is_file()}

    def test_nou_al_final_amb_plantilla(self):
        c = gestio.nou_capitol(self.p, "L'arribada: «primer» dia")
        self.assertEqual(c.cami.name, "50-l-arribada-primer-dia.md")
        self.assertIs(self.p.capitols[-1], c)
        text = c.cami.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(f"---\nid: {c.id}\ntitol: \"L'arribada: «primer» dia\"\nestat: esborrany\n---\n"))
        self.assertEqual(c.titol, "L'arribada: «primer» dia")
        self.assertNotIn(c.id, {x.id for x in self.p.capitols if x is not c})
        self.assertEqual(Projecte.obre(self.projecte).capitols[-1].titol, c.titol)

    def test_nou_al_mig_aprofita_el_forat(self):
        abans = self.bytes_()
        c = gestio.nou_capitol(self.p, "Entremig", posicio=2)  # entre 10- i 20-
        self.assertEqual(c.cami.name, "15-entremig.md")
        self.assertEqual(noms(self.p)[2], "15-entremig.md")
        despres = self.bytes_()
        del despres["manuscrit/15-entremig.md"]
        self.assertEqual(despres, abans)  # cap altre fitxer no ha canviat (P3)

    def test_nou_al_principi(self):
        c = gestio.nou_capitol(self.p, "Abans de tot", posicio=0)  # abans de 5-
        self.assertEqual(c.cami.name, "2-abans-de-tot.md")
        self.assertEqual(noms(Projecte.obre(self.projecte)), noms(self.p))

    def test_sense_forat_renumera(self):
        gestio.nou_capitol(self.p, "Un", posicio=2)    # 15
        gestio.nou_capitol(self.p, "Dos", posicio=3)   # 17
        gestio.nou_capitol(self.p, "Tres", posicio=4)  # 18
        gestio.nou_capitol(self.p, "Quatre", posicio=5)  # 19
        tancat = self.capitol("20-dolor-sit.md")
        contingut_tancat = tancat.cami.read_bytes()
        c = gestio.nou_capitol(self.p, "Cinc", posicio=6)  # entre 19 i 20: no hi cap
        self.assertEqual(noms(self.p), [
            "10-proleg.md", "20-lorem-ipsum.md", "30-un.md", "40-dos.md", "50-tres.md", "60-quatre.md",
            "70-cinc.md", "80-dolor-sit.md", "90-consectetur.md", "100-sense-capcalera.md",
        ])
        self.assertEqual(noms(Projecte.obre(self.projecte)), noms(self.p))
        self.assertEqual(c.cami.name, "70-cinc.md")
        # El capítol tancat canvia de nom però no de contingut, i el model el segueix.
        self.assertEqual(tancat.cami.name, "80-dolor-sit.md")
        self.assertEqual(tancat.relatiu, "manuscrit/80-dolor-sit.md")
        self.assertEqual(tancat.cami.read_bytes(), contingut_tancat)
        self.assertFalse(tancat.ha_canviat_al_disc())
        self.assertFalse((self.projecte / reanomena.REGISTRE).exists())

    def test_mou(self):
        ids = [c.id for c in self.p.capitols]
        darrer = self.capitol("40-sense-capcalera.md")
        self.assertTrue(gestio.mou_capitol(self.p, darrer, 0))
        self.assertEqual(noms(self.p), [
            "10-sense-capcalera.md", "20-proleg.md", "30-lorem-ipsum.md", "40-dolor-sit.md", "50-consectetur.md",
        ])
        self.assertEqual(noms(Projecte.obre(self.projecte)), noms(self.p))
        self.assertEqual([c.id for c in self.p.capitols], [ids[-1], *ids[:-1]])  # els id no canvien (P5)
        self.assertFalse(gestio.mou_capitol(self.p, darrer, 0))

    def test_intercanvi_amb_el_mateix_nom(self):
        with tempfile.TemporaryDirectory() as tmp:
            arrel = gestio.crea_projecte(Path(tmp), "Prova")
            (arrel / "manuscrit" / "10-igual.md").write_text("primer\n", encoding="utf-8", newline="\n")
            (arrel / "manuscrit" / "20-igual.md").write_text("segon\n", encoding="utf-8", newline="\n")
            p = Projecte.obre(arrel)
            gestio.mou_capitol(p, p.capitols[1], 0)
            self.assertEqual(noms(p), ["10-igual.md", "20-igual.md"])
            self.assertEqual((arrel / "manuscrit" / "10-igual.md").read_text(encoding="utf-8"), "segon\n")
            self.assertEqual((arrel / "manuscrit" / "20-igual.md").read_text(encoding="utf-8"), "primer\n")
            self.assertEqual([c.document.text() for c in p.capitols], ["segon\n", "primer\n"])

    def test_un_temporal_que_ja_hi_era_no_canvia_res(self):
        (self.projecte / "manuscrit" / ("5-proleg.md" + reanomena.SUFIX_TEMPORAL)).write_text("x", encoding="utf-8", newline="\n")
        abans = self.bytes_()
        with self.assertRaises(FileExistsError):
            gestio.mou_capitol(self.p, self.capitol("40-sense-capcalera.md"), 0)
        self.assertEqual(self.bytes_(), abans)
        self.assertEqual(noms(self.p)[0], "5-proleg.md")

    def test_un_desti_ocupat_no_canvia_res(self):
        (self.projecte / "manuscrit" / "10-sense-capcalera.md").mkdir()  # no és cap capítol
        abans = self.bytes_()
        with self.assertRaises(FileExistsError):
            gestio.mou_capitol(self.p, self.capitol("40-sense-capcalera.md"), 0)
        self.assertEqual(self.bytes_(), abans)

    def test_interromput_es_completa_en_obrir(self):
        ultim = self.capitol("40-sense-capcalera.md")
        original = os.rename
        crides = []

        def falla_a_la_segona_fase(o, d):
            # El segon fitxer que passa del nom temporal al final ja no hi arriba.
            if str(o).endswith(reanomena.SUFIX_TEMPORAL):
                crides.append(o)
                if len(crides) == 2:
                    raise OSError("tall de llum")
            return original(o, d)

        with mock.patch("noto.nucli.reanomena.os.rename", side_effect=falla_a_la_segona_fase):
            with self.assertRaises(OSError):
                gestio.mou_capitol(self.p, ultim, 0)
        registre = json.loads((self.projecte / reanomena.REGISTRE).read_text(encoding="utf-8"))
        self.assertEqual(registre["fase"], 2)
        p = Projecte.obre(self.projecte)  # l'acaba
        self.assertEqual(p.errors, [])
        self.assertFalse((self.projecte / reanomena.REGISTRE).exists())
        self.assertEqual(noms(p), [
            "10-sense-capcalera.md", "20-proleg.md", "30-lorem-ipsum.md", "40-dolor-sit.md", "50-consectetur.md",
        ])
        self.assertEqual(list(self.projecte.rglob("*" + reanomena.SUFIX_TEMPORAL)), [])

    def test_interromput_a_la_primera_fase(self):
        ultim = self.capitol("40-sense-capcalera.md")
        original = os.rename
        crides = []

        def falla(o, d):
            crides.append(o)
            if len(crides) == 3:
                raise OSError("tall de llum")
            return original(o, d)

        with mock.patch("noto.nucli.reanomena.os.rename", side_effect=falla):
            with self.assertRaises(OSError):
                gestio.mou_capitol(self.p, ultim, 0)
        p = Projecte.obre(self.projecte)
        self.assertEqual(p.errors, [])
        self.assertEqual(noms(p), [
            "10-sense-capcalera.md", "20-proleg.md", "30-lorem-ipsum.md", "40-dolor-sit.md", "50-consectetur.md",
        ])

    def test_canvia_titol_a_la_capcalera(self):
        c = self.capitol("10-lorem-ipsum.md")
        abans = c.cami.read_bytes()
        self.assertTrue(gestio.canvia_titol(self.p, c, "Nou: títol"))
        despres = c.cami.read_bytes()
        self.assertIn(b'titol: "Nou: t\xc3\xadtol"', despres)
        # Només ha canviat la línia del títol (P3).
        self.assertEqual(
            [l for l in despres.splitlines() if not l.startswith(b"titol:")],
            [l for l in abans.splitlines() if not l.startswith(b"titol:")],
        )
        self.assertEqual(c.cami.name, "10-lorem-ipsum.md")  # el fitxer no es reanomena
        instantanies = list((self.projecte / ".versions" / "manuscrit").glob("10-lorem-ipsum.2*.md"))
        self.assertIn(abans, [i.read_bytes() for i in instantanies])
        self.assertIs(self.p.resol("Nou: títol"), c)
        self.assertFalse(gestio.canvia_titol(self.p, c, "Nou: títol"))

    def test_canvia_titol_del_cos(self):
        f = self.p.grups["personatges"][0]
        gestio.canvia_titol(self.p, f, "Anna Puig i Roig")
        text = f.cami.read_text(encoding="utf-8")
        self.assertIn("\n# Anna Puig i Roig\n", text)
        self.assertNotIn("titol:", text)

    def test_canvia_titol_sense_titol(self):
        c = self.capitol("40-sense-capcalera.md")
        gestio.canvia_titol(self.p, c, "Ara sí")
        self.assertTrue(c.cami.read_text(encoding="utf-8").startswith("---\ntitol: Ara sí\n---\n"))

    def test_canvia_titol_tancat(self):
        c = self.capitol("20-dolor-sit.md")
        abans = c.cami.read_bytes()
        with self.assertRaises(CapitolTancat):
            gestio.canvia_titol(self.p, c, "Altre")
        self.assertEqual(c.cami.read_bytes(), abans)
        gestio.canvia_titol(self.p, c, "Altre", permet_tancat=True)
        self.assertIn(b'titol: Altre\r\n', c.cami.read_bytes())  # amb el salt del fitxer

    def test_canvia_titol_amb_canvis_sense_desar(self):
        c = self.capitol("10-lorem-ipsum.md")
        c.document.cos += "x"
        with self.assertRaises(gestio.CalDesar):
            gestio.canvia_titol(self.p, c, "Altre")

    def test_retira(self):
        c = self.capitol("30-consectetur.md")
        desti = gestio.retira(self.p, c)
        self.assertFalse(c.cami.exists())
        self.assertEqual(desti, self.projecte / ".paperera" / desti.name)
        self.assertTrue(desti.name.endswith("-30-consectetur.md"))
        self.assertNotIn(c, self.p.capitols)
        self.assertNotIn("30-consectetur.md", noms(Projecte.obre(self.projecte)))
        with self.assertRaises(CapitolTancat):
            gestio.retira(self.p, self.capitol("20-dolor-sit.md"))


class Fitxes(AmbCopia):
    def setUp(self):
        super().setUp()
        self.p = Projecte.obre(self.projecte)

    def test_nova_amb_la_plantilla_de_fabrica(self):
        f = gestio.nova_fitxa(self.p, "personatges", "Àngel Roca")
        self.assertEqual(f.cami.name, "angel-roca.md")
        text = f.cami.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(f"---\nid: {f.id}\ntipus: personatge\nalies: []\n"), text)
        self.assertIn("\n# Àngel Roca\n\n## Aparença\n", text)
        self.assertEqual(f.titol, "Àngel Roca")
        self.assertEqual([x.cami.name for x in self.p.grups["personatges"]],
                         ["angel-roca.md", "anna-puig.md", "neus-roig.md"])
        self.assertIs(self.p.resol("angel roca"), f)
        self.assertFalse((self.projecte / "plantilles" / "personatge.md").exists())  # P3

    def test_nota_de_fabrica_amb_data(self):
        f = gestio.nova_fitxa(self.p, "notes", "Idea solta")
        self.assertRegex(f.cami.read_text(encoding="utf-8"), rf"^---\nid: {f.id}\ntipus: nota\ncreada: \d{{4}}-\d\d-\d\d\n")

    def test_nova_sense_plantilla(self):
        f = gestio.nova_fitxa(self.p, "recerca", "Pous de glaç")
        self.assertEqual(f.cami.read_text(encoding="utf-8"), f"---\nid: {f.id}\ntipus: recerca\n---\n\n# Pous de glaç\n\n")

    def test_prepara_plantilla(self):
        cami = gestio.prepara_plantilla(self.p, "llocs")
        self.assertEqual(cami, self.projecte / "plantilles" / "lloc.md")
        self.assertEqual(cami.read_text(encoding="utf-8"), gestio.plantilla_de_fabrica("llocs"))
        cami.write_text("---\ntipus: lloc\n---\n\n# {{titol}}\n\nUna altra.\n", encoding="utf-8", newline="\n")
        self.assertEqual(gestio.prepara_plantilla(self.p, "llocs"), cami)  # no se sobreescriu
        f = gestio.nova_fitxa(self.p, "llocs", "La font")
        self.assertTrue(f.cami.read_text(encoding="utf-8").endswith("# La font\n\nUna altra.\n"))
        capitol = self.projecte / "plantilles" / "capitol.md"
        abans = capitol.read_bytes()
        self.assertEqual(gestio.prepara_plantilla(self.p, "manuscrit"), capitol)
        self.assertEqual(capitol.read_bytes(), abans)
        recerca = gestio.prepara_plantilla(self.p, "recerca")
        self.assertEqual(recerca.read_text(encoding="utf-8"), "---\ntipus: recerca\n---\n\n# {{titol}}\n\n")

    def test_nom_ocupat(self):
        f = gestio.nova_fitxa(self.p, "personatges", "Anna Puig")
        self.assertEqual(f.cami.name, "anna-puig-2.md")

    def test_amb_plantilla(self):
        (self.projecte / "plantilles" / "lloc.md").write_text("---\ntipus: lloc\ncreat: {{data}}\n---\n\n# {{titol}}\n", encoding="utf-8", newline="\n")
        f = gestio.nova_fitxa(self.p, "llocs", "La font")
        self.assertRegex(f.cami.read_text(encoding="utf-8"), rf"^---\nid: {f.id}\ntipus: lloc\ncreat: \d{{4}}-\d\d-\d\d\n---\n\n# La font\n$")

    def test_plantilla_sense_capcalera(self):
        (self.projecte / "plantilles" / "nota.md").write_text("Nota sobre {{titol}}.\n", encoding="utf-8", newline="\n")
        f = gestio.nova_fitxa(self.p, "notes", "El pou")
        self.assertEqual(f.cami.read_text(encoding="utf-8"), f"---\nid: {f.id}\ntitol: El pou\n---\n\nNota sobre El pou.\n")

    def test_grup_nou(self):
        f = gestio.nova_fitxa(self.p, "objectes", "La clau")
        self.assertEqual(f.relatiu, "objectes/la-clau.md")
        self.assertIn("tipus: objecte", f.cami.read_text(encoding="utf-8"))
        self.assertEqual(list(self.p.grups), ["personatges", "llocs", "notes", "recerca", "objectes"])
        for dolent in (".ocult", "manuscrit", "plantilles", "a/b", ""):
            with self.assertRaises(ValueError):
                gestio.nova_fitxa(self.p, dolent, "x")

    def test_retira(self):
        f = self.p.grups["llocs"][0]
        gestio.retira(self.p, f)
        self.assertNotIn(f, self.p.grups["llocs"])
        self.assertTrue(any(p.name.endswith("-" + f.cami.name) for p in (self.projecte / ".paperera").iterdir()))


if __name__ == "__main__":
    unittest.main()
