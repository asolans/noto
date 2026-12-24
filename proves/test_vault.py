"""El vault de recerca (`01 - Format.md`, §19)."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from noto.nucli import vault


class Vault(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def fitxer(self, relatiu: str, text: str = "") -> Path:
        cami = self.arrel / relatiu
        cami.parent.mkdir(parents=True, exist_ok=True)
        cami.write_text(text, encoding="utf-8", newline="\n")
        return cami

    def test_tipus_per_extensio(self):
        self.assertEqual(vault.tipus_de("a.md"), vault.NOTA)
        self.assertEqual(vault.tipus_de("A.PDF"), vault.PDF)
        self.assertEqual(vault.tipus_de("b.docx"), vault.OFFICE)
        self.assertEqual(vault.tipus_de("c.odt"), vault.OFFICE)
        self.assertEqual(vault.tipus_de("d.JPeG"), vault.IMATGE)
        self.assertIsNone(vault.tipus_de("e.canvas"))
        self.assertIsNone(vault.tipus_de("sense-extensio"))

    def test_llista_carpetes_primer_i_en_ordre_natural(self):
        for nom in ("10 nota.md", "2 nota.md", "Article.pdf", "foto.png", "dades.xyz", ".amagat.md"):
            self.fitxer(nom)
        self.fitxer("Zeta/x.md")
        self.fitxer("alfa/y.md")
        self.fitxer(".obsidian/app.json")
        self.fitxer(".trash/z.md")
        entrades = vault.llista(self.arrel)
        self.assertEqual(
            [e.cami.name for e in entrades],
            ["alfa", "Zeta", "2 nota.md", "10 nota.md", "Article.pdf", "foto.png"],
        )
        self.assertTrue(entrades[0].carpeta)
        self.assertEqual(entrades[2].nom, "2 nota")  # les notes, sense `.md`
        self.assertEqual(entrades[4].nom, "Article.pdf")
        for nom in ("desktop.ini", "Thumbs.db", "~$carta.docx.tmp"):
            self.fitxer(nom)
        tots = vault.llista(self.arrel, tots=True)
        self.assertEqual([e.cami.name for e in tots if e not in entrades], ["dades.xyz"])
        altre = next(e for e in tots if e not in entrades)
        self.assertEqual((altre.tipus, altre.carpeta, altre.nom), (vault.ALTRE, False, "dades.xyz"))
        self.assertTrue(vault.es_executable("Instal·la.EXE"))

    def test_carpeta_que_no_hi_es(self):
        self.assertEqual(vault.llista(self.arrel / "no-hi-és"), [])


class RelatiuOCami(unittest.TestCase):
    def test_com_relative_to(self):
        arrel = Path("un") / "vault"
        for cami in (arrel / "Fets" / "a.md", arrel / "b.md"):
            self.assertEqual(vault.relatiu_o_cami(arrel, cami), cami.relative_to(arrel).as_posix())
        fora = Path("un") / "vault2" / "a.md"  # el nom comença igual, però no hi és
        self.assertEqual(vault.relatiu_o_cami(arrel, fora), str(fora))
        self.assertEqual(vault.relatiu_o_cami(None, fora), str(fora))


class ProvaCreaCarpeta(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)
        (self.arrel / "Fonts").mkdir()
        (self.arrel / "Idea.md").write_text("", encoding="utf-8", newline="")
        (self.arrel / ".obsidian").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_crea_la_carpeta_i_les_subcarpetes(self):
        self.assertEqual(vault.crea_carpeta(self.arrel, self.arrel, "Lectures"), self.arrel / "Lectures")
        self.assertTrue((self.arrel / "Lectures").is_dir())
        # Les que ja hi són es fan servir amb les majúscules que tenen.
        self.assertEqual(vault.crea_carpeta(self.arrel, self.arrel, " fonts/Articles/ "),
                         self.arrel / "Fonts" / "Articles")
        self.assertEqual(vault.crea_carpeta(self.arrel, self.arrel / "Fonts", "a\\b"),
                         self.arrel / "Fonts" / "a" / "b")

    def test_la_que_ja_hi_es(self):
        for nom in ("Fonts", "FONTS", "idea.md", "Idea.md/x"):
            with self.assertRaises(vault.JaHiEs, msg=nom):
                vault.crea_carpeta(self.arrel, self.arrel, nom)

    def test_els_noms_que_no_valen(self):
        for nom in ("", "a:b", ".amagada", "acaba.", "a/#b", "a//b"):
            with self.assertRaises(vault.NoEsPotMoure, msg=nom):
                vault.crea_carpeta(self.arrel, self.arrel, nom)
        with self.assertRaises(vault.NoEsPotMoure):
            vault.crea_carpeta(self.arrel, self.arrel / ".obsidian", "x")
        with self.assertRaises(vault.NoEsPotMoure):
            vault.crea_carpeta(self.arrel, self.arrel.parent, "x")
        self.assertEqual(sorted(p.name for p in self.arrel.iterdir()), [".obsidian", "Fonts", "Idea.md"])


class ProvaCopiaDeFora(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.fora = Path(self._tmp.name) / "fora"
        self.arrel = Path(self._tmp.name) / "vault"
        (self.arrel / "Fonts").mkdir(parents=True)
        (self.arrel / ".obsidian").mkdir()
        (self.fora / "carpeta/sub").mkdir(parents=True)
        for relatiu in ("a.pdf", "b.zip", "carpeta/sub/nota.md"):
            (self.fora / relatiu).write_bytes(relatiu.encode())

    def tearDown(self):
        self._tmp.cleanup()

    def noms(self, carpeta):
        return sorted(p.name for p in carpeta.iterdir())

    def test_copia_fitxers_i_carpetes_i_deixa_els_originals(self):
        copia = vault.copia_de_fora(self.arrel, [self.fora / "a.pdf", self.fora / "b.zip", self.fora / "carpeta"],
                                    self.arrel / "Fonts")
        self.assertEqual(copia.errors, [])
        self.assertEqual(self.noms(self.arrel / "Fonts"), ["a.pdf", "b.zip", "carpeta"])
        self.assertEqual((self.arrel / "Fonts/carpeta/sub/nota.md").read_bytes(), b"carpeta/sub/nota.md")
        self.assertEqual(self.noms(self.fora), ["a.pdf", "b.zip", "carpeta"])
        self.assertTrue(copia.formats_desconeguts)
        self.assertEqual(copia.amagats, [])

    def test_formats_desconeguts(self):
        (self.fora / ".amagat").write_bytes(b"x")
        for nom, esperat in (("a.pdf", False), ("carpeta", False), (".amagat", False), ("b.zip", True)):
            copia = vault.copia_de_fora(self.arrel, [self.fora / nom], self.arrel)
            self.assertEqual(copia.formats_desconeguts, esperat, nom)
            self.assertEqual(len(copia.amagats), nom == ".amagat")
        (self.fora / "carpeta/sub/dades.csv").write_bytes(b"x")  # també dins d'una carpeta
        self.assertTrue(vault.copia_de_fora(self.arrel, [self.fora / "carpeta"], self.arrel).formats_desconeguts)

    def test_no_sobreescriu_mai(self):
        (self.arrel / "A.PDF").write_bytes(b"vell")
        (self.arrel / "carpeta").mkdir()
        for esperat in ("a 2.pdf", "a 3.pdf"):
            copia = vault.copia_de_fora(self.arrel, [self.fora / "a.pdf"], self.arrel)
            self.assertEqual(copia.canviats_de_nom, [(self.fora / "a.pdf", self.arrel / esperat)])
        copia = vault.copia_de_fora(self.arrel, [self.fora / "carpeta"], self.arrel)
        self.assertEqual(copia.fets[0][1], self.arrel / "carpeta 2")
        self.assertEqual((self.arrel / "A.PDF").read_bytes(), b"vell")
        self.assertEqual(self.noms(self.arrel / "carpeta"), [])

    def test_el_que_no_es_copia(self):
        dins = self.arrel / "Fonts/dins.md"
        dins.write_bytes(b"x")
        copia = vault.copia_de_fora(
            self.arrel, [dins, self.fora / "no-hi-es.pdf", self.arrel.parent, self.arrel, self.fora / "a.pdf"], self.arrel)
        self.assertEqual(copia.ja_hi_son, [dins])
        self.assertEqual([o for o, _m in copia.errors], [self.fora / "no-hi-es.pdf", self.arrel.parent, self.arrel])
        self.assertEqual([d for _o, d in copia.fets], [self.arrel / "a.pdf"])  # les altres no l'aturen
        self.assertEqual(self.noms(self.arrel), [".obsidian", "Fonts", "a.pdf"])

    def test_si_falla_a_mig_cami_no_en_queda_res(self):
        def falla(origen, desti, **_k):
            Path(desti).write_bytes(b"mig")
            raise OSError(28, "Ple")
        with mock.patch.object(vault.shutil, "copy2", falla):
            copia = vault.copia_de_fora(self.arrel, [self.fora / "a.pdf"], self.arrel)
        self.assertEqual(copia.errors, [(self.fora / "a.pdf", "Ple")])
        self.assertEqual(self.noms(self.arrel), [".obsidian", "Fonts"])

    def test_copia_dins(self):
        (self.arrel / "Fonts/sub").mkdir()
        (self.arrel / "Fonts/sub/n.md").write_bytes(b"n\r\n")
        copia = vault.copia_dins(self.arrel, [self.arrel / "Fonts", self.arrel / "Fonts/sub/n.md"], self.arrel)
        self.assertEqual(copia.fets, [(self.arrel / "Fonts", self.arrel / "Fonts 2")])
        self.assertEqual((self.arrel / "Fonts 2/sub/n.md").read_bytes(), b"n\r\n")
        # Una carpeta no es copia dins d'ella mateixa, i l'arrel no es copia.
        for origen, carpeta in ((self.arrel / "Fonts", self.arrel / "Fonts/sub"), (self.arrel, self.arrel / "Fonts")):
            copia = vault.copia_dins(self.arrel, [origen], carpeta)
            self.assertEqual((copia.fets, [o for o, _m in copia.errors]), ([], [origen]))
        self.assertEqual(self.noms(self.arrel / "Fonts/sub"), ["n.md"])

    def test_carpetes_de_desti_que_no_valen(self):
        for carpeta in (self.fora, self.arrel / ".obsidian", self.arrel / "cap"):
            with self.assertRaises(vault.NoEsPotMoure, msg=str(carpeta)):
                vault.copia_de_fora(self.arrel, [self.fora / "a.pdf"], carpeta)


if __name__ == "__main__":
    unittest.main()


class IndexDelVault(unittest.TestCase):
    """Els enllaços dins del vault, com a Obsidian (§19)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)
        for relatiu in ("Nota.md", "A/Nota.md", "A/B/Altra.md", "C/Altra.md", "C/Article.pdf",
                        "Fonts/sub/Llibre.md", ".obsidian/Amagada.md", "dades.xyz"):
            cami = self.arrel / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text("", encoding="utf-8", newline="\n")
        self.index = vault.Index(self.arrel)

    def tearDown(self):
        self._tmp.cleanup()

    def resol(self, desti, origen=None):
        cami = self.index.resol(desti, self.arrel / origen if origen else None)
        return cami.relative_to(self.arrel).as_posix() if cami else None

    def test_pel_cami(self):
        self.assertEqual(self.resol("A/Nota"), "A/Nota.md")
        self.assertEqual(self.resol("a/nota.md"), "A/Nota.md")  # sense distingir majúscules
        self.assertEqual(self.resol("Nota"), "Nota.md")  # des de l'arrel
        self.assertEqual(self.resol("Nota", "A/B/Altra.md"), "Nota.md")
        self.assertEqual(self.resol("../Nota", "A/B/Altra.md"), "A/Nota.md")  # relatiu a la nota
        self.assertEqual(self.resol("B/Altra", "A/Nota.md"), "A/B/Altra.md")

    def test_pel_nom_el_mes_proper(self):
        self.assertEqual(self.resol("Llibre"), "Fonts/sub/Llibre.md")
        self.assertEqual(self.resol("sub/Llibre"), "Fonts/sub/Llibre.md")  # el final del camí
        self.assertEqual(self.resol("Altra", "C/x.md"), "C/Altra.md")
        self.assertEqual(self.resol("Altra", "A/x.md"), "A/B/Altra.md")
        self.assertEqual(self.resol("Altra"), "C/Altra.md")  # el més curt

    def test_altres_formats_i_el_que_no_hi_es(self):
        self.assertEqual(self.resol("Article.pdf"), "C/Article.pdf")
        self.assertIsNone(self.resol("Article"))  # no és Article.md
        self.assertIsNone(self.resol("Amagada"))
        self.assertIsNone(self.resol("dades.xyz"))
        self.assertIsNone(self.resol(""))

    def test_un_fitxer_nou_es_troba(self):
        self.assertIsNone(self.resol("Nova"))
        (self.arrel / "Nova.md").write_text("", encoding="utf-8", newline="\n")
        self.assertEqual(self.resol("Nova"), "Nova.md")


class EnllacALaColumna(unittest.TestCase):
    def test_columna(self):
        from noto.nucli.enllacos import a_la_columna
        linia = "Veure [[Nota|text]] i ![[foto.png]]."
        self.assertEqual(a_la_columna(linia, 8).desti, "Nota")
        self.assertEqual(a_la_columna(linia, 19).desti, "Nota")  # just després del ]]
        self.assertIsNone(a_la_columna(linia, 19, fins_al_final=False))
        self.assertTrue(a_la_columna(linia, 24).adjunt)
        self.assertIsNone(a_la_columna(linia, 2))


class Seccions(unittest.TestCase):
    TEXT = (
        "---\ntitol: x\n# no és una capçalera\n---\n"
        "# Fonts\n\nIntro.\n\n## Arxius: municipals\n\nText llarg\namb dues línies ^bloc-1\n\n"
        "```\n# Codi\n```\n\n# Altres\n\n## Arxius municipals\n\n- a\n- b\n\n^llista\n"
    )

    def posicio(self, seccio):
        from noto.nucli import seccions
        return seccions.posicio(self.TEXT, seccio)

    def test_capcaleres(self):
        t = self.TEXT
        self.assertEqual(self.posicio("Fonts"), t.index("# Fonts"))
        self.assertEqual(self.posicio("arxius MUNICIPALS"), t.index("## Arxius:"))  # sense : ni majúscules
        self.assertEqual(self.posicio("Altres#Arxius municipals"), t.index("## Arxius municipals"))
        self.assertEqual(self.posicio("No hi és#Altres"), t.index("# Altres"))  # com a mínim, la darrera
        self.assertIsNone(self.posicio("Codi"))
        self.assertIsNone(self.posicio("no és una capçalera"))
        self.assertIsNone(self.posicio("Res"))

    def test_blocs(self):
        t = self.TEXT
        self.assertEqual(self.posicio("^bloc-1"), t.index("Text llarg"))
        self.assertEqual(self.posicio("^llista"), t.index("- a"))  # l'id sol: el bloc d'abans
        self.assertIsNone(self.posicio("^cap"))


class EnllacA(unittest.TestCase):
    """L'enllaç que s'escriu en deixar un fitxer del vault en una nota (§19)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)
        for relatiu in ("Nota.md", "A/Nota.md", "A/B/Altra.md", "C/Altra.md", "C/Article.pdf",
                        "Fonts/sub/Llibre.md"):
            cami = self.arrel / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text("", encoding="utf-8", newline="\n")
        self.index = vault.Index(self.arrel)

    def tearDown(self):
        self._tmp.cleanup()

    def enllac(self, nota, objectiu):
        return vault.enllac_a(self.index, self.arrel / nota, self.arrel / objectiu)

    def test_el_mes_curt(self):
        self.assertEqual(self.enllac("Nota.md", "Fonts/sub/Llibre.md"), "[[Llibre]]")  # sense .md
        self.assertEqual(self.enllac("Fonts/sub/Llibre.md", "C/Article.pdf"), "[[Article.pdf]]")
        self.assertEqual(self.enllac("Nota.md", "Nota.md"), "[[Nota]]")

    def test_si_el_nom_porta_a_un_altre_el_cami(self):
        self.assertEqual(self.enllac("Fonts/sub/Llibre.md", "A/Nota.md"), "[[A/Nota]]")  # Nota.md és a l'arrel
        self.assertEqual(self.enllac("Nota.md", "A/B/Altra.md"), "[[A/B/Altra]]")  # C/Altra és més a prop
        self.assertEqual(self.enllac("A/Nota.md", "A/B/Altra.md"), "[[Altra]]")  # des d'A, la d'A/B

    def test_amb_el_format_del_vault(self):
        (self.arrel / ".obsidian").mkdir()
        app = self.arrel / ".obsidian/app.json"
        app.write_text('{"newLinkFormat": "relative"}', encoding="utf-8", newline="\n")
        self.assertEqual(self.enllac("A/B/Altra.md", "C/Article.pdf"), "[[../../C/Article.pdf]]")
        app.write_text('{"newLinkFormat": "absolute"}', encoding="utf-8", newline="\n")
        self.assertEqual(self.enllac("A/B/Altra.md", "Fonts/sub/Llibre.md"), "[[Fonts/sub/Llibre]]")

    def test_un_fitxer_nou_i_el_que_no_es_del_vault(self):
        self.assertEqual(self.enllac("Nota.md", "C/Altra.md"), "[[Altra]]")  # l'índex ja és fet; la menys fonda
        (self.arrel / "Nou.md").write_text("", encoding="utf-8", newline="\n")
        self.assertEqual(self.enllac("Nota.md", "Nou.md"), "[[Nou]]")
        self.assertIsNone(self.enllac("Nota.md", "no-hi-es.md"))
        self.assertIsNone(vault.enllac_a(self.index, self.arrel / "Nota.md", self.arrel.parent / "fora.md"))


class TextosDelVault(unittest.TestCase):
    def test_es_llegeixen_un_cop_i_quan_canvien(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            arrel = Path(tmp)
            (arrel / "a").mkdir()
            (arrel / "a/Una.md").write_text("u", encoding="utf-8", newline="\n")
            (arrel / "Dues.md").write_bytes(b"\xef\xbb\xbfd\r\nd")
            (arrel / "Mala.md").write_bytes(b"\xff\xfe")
            (arrel / "foto.png").write_bytes(b"x")
            textos = vault.Textos(arrel)
            self.assertEqual([(c.name, t) for c, t in textos.textos()], [("Una.md", "u"), ("Dues.md", "d\nd")])  # pel camí: a/Una abans de Dues
            (arrel / "a/Una.md").write_text("canviada", encoding="utf-8", newline="\n")
            os.utime(arrel / "a/Una.md", ns=(1, 1))
            self.assertEqual(dict((c.name, t) for c, t in textos.textos())["Una.md"], "canviada")
            (arrel / "Dues.md").unlink()
            self.assertEqual([c.name for c, _t in textos.textos()], ["Una.md"])

    def test_vigencia(self):
        """Amb `vigencia`, el que s'ha llegit fa poc es torna sense mirar el vault (§19)."""
        with tempfile.TemporaryDirectory() as tmp:
            arrel = Path(tmp)
            (arrel / "Una.md").write_text("u", encoding="utf-8", newline="\n")
            textos = vault.Textos(arrel)
            self.assertEqual(len(textos.textos()), 1)
            (arrel / "Dues.md").write_text("d", encoding="utf-8", newline="\n")
            self.assertEqual(len(textos.textos(vigencia=60)), 1)  # encara no s'ha tornat a mirar
            self.assertEqual(len(textos.textos()), 2)  # sense vigència, sempre es mira
            (arrel / "Tres.md").write_text("t", encoding="utf-8", newline="\n")
            textos.invalida()
            self.assertEqual(len(textos.textos(vigencia=60)), 3)
            textos.textos(vigencia=60).clear()  # és una còpia
            self.assertEqual(len(textos.textos(vigencia=60)), 3)

    def test_a_poc_a_poc(self):
        with tempfile.TemporaryDirectory() as tmp:
            arrel = Path(tmp)
            (arrel / "a").mkdir()
            (arrel / ".ocult").mkdir()
            (arrel / "a/Una.md").write_text("u", encoding="utf-8", newline="\n")
            (arrel / ".ocult/No.md").write_text("n", encoding="utf-8", newline="\n")
            (arrel / "Mala.md").write_bytes(b"\xff\xfe")
            (arrel / "foto.png").write_bytes(b"x")
            textos = vault.Textos(arrel)
            self.assertEqual(sorted((c.name, t) for c, t in textos.a_poc_a_poc()),
                             [("Mala.md", None), ("Una.md", "u")])
            self.assertIn("a/Una.md", textos._cau)  # ja llegida: `textos` no la torna a llegir

    def test_camins_per_a_l_index(self):
        """`Textos.camins`: tots els fitxers que ha vist (no només les notes), perquè l'índex
        dels enllaços no hagi de tornar a recórrer el vault."""
        with tempfile.TemporaryDirectory() as tmp:
            arrel = Path(tmp)
            (arrel / "a").mkdir()
            (arrel / "a/Una.md").write_text("u", encoding="utf-8", newline="\n")
            (arrel / "a/foto.png").write_bytes(b"x")
            textos = vault.Textos(arrel)
            textos.textos()
            self.assertEqual(sorted(textos.camins), ["a/Una.md", "a/foto.png"])
            index = vault.Index(arrel)
            index.posa_camins(textos.camins)
            self.assertEqual(index.resol("foto.png"), arrel / "a/foto.png")  # pel nom
            self.assertEqual(index.resol("A/una"), arrel / "a/Una.md")
            self.assertIsNone(index._resol("Altra", None))


class MoureAlVault(unittest.TestCase):
    """Arrossegar a l'arbre: moure un fitxer o una carpeta a una altra carpeta del vault (§19)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)
        for relatiu, text in (("Fonts/Llibre.md", "[[Idea]] i [[Fonts/sub/foto.png]]"),
                              ("Fonts/sub/foto.png", "x"), ("Idea.md", "[[Llibre]]"),
                              ("Arxiu/vell.md", ""), ("Arxiu/IDEA.md", "")):
            cami = self.arrel / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text(text, encoding="utf-8", newline="\n")

    def tearDown(self):
        self._tmp.cleanup()

    def test_mou_un_fitxer_i_una_carpeta(self):
        desti = vault.mou(self.arrel, self.arrel / "Fonts/Llibre.md", self.arrel / "Arxiu")
        self.assertEqual(desti, self.arrel / "Arxiu/Llibre.md")
        self.assertFalse((self.arrel / "Fonts/Llibre.md").exists())
        self.assertEqual(desti.read_text(encoding="utf-8"), "[[Idea]] i [[Fonts/sub/foto.png]]")
        desti = vault.mou(self.arrel, self.arrel / "Fonts/sub", self.arrel)  # a l'arrel
        self.assertTrue((self.arrel / "sub/foto.png").is_file())
        self.assertFalse((self.arrel / "Fonts/sub").exists())

    def test_el_que_no_es_pot(self):
        A = self.arrel
        casos = [
            (A / "Fonts/Llibre.md", A / "Fonts"),  # la mateixa carpeta
            (A / "Fonts", A / "Fonts"),  # dins d'ella mateixa
            (A / "Fonts", A / "Fonts/sub"),  # dins d'una descendent
            (A, A / "Arxiu"),  # l'arrel
            (A / "Idea.md", A / "no-hi-es"),
            (A / "Idea.md", A.parent),  # fora del vault
        ]
        for cami, carpeta in casos:
            with self.subTest(cami=cami, carpeta=carpeta):
                with self.assertRaises(vault.NoEsPotMoure):
                    vault.mou(A, cami, carpeta)
        # Ja n'hi ha un amb el mateix nom (sense distingir majúscules): no es toca res.
        with self.assertRaises(vault.JaHiEs) as e:
            vault.mou(A, A / "Idea.md", A / "Arxiu")
        self.assertEqual(e.exception.cami, A / "Arxiu/IDEA.md")
        self.assertEqual((A / "Idea.md").read_text(encoding="utf-8"), "[[Llibre]]")
        self.assertEqual((A / "Arxiu/IDEA.md").read_text(encoding="utf-8"), "")

    def afectats(self, cami, carpeta):
        textos = vault.Textos(self.arrel).textos()
        return [(e.nota.relative_to(self.arrel).as_posix(), e.text)
                for e in vault.enllacos_afectats(self.arrel, textos, self.arrel / cami, self.arrel / carpeta)]

    def test_enllacos_que_canvien_de_desti(self):
        # [[Llibre]] és únic: es continua resolent pel nom, i [[Fonts/sub/foto.png]], des de l'arrel.
        self.assertEqual(self.afectats("Fonts/Llibre.md", "Fonts/sub"), [])
        # A Arxiu, el [[Idea]] de la nota moguda trobaria abans Arxiu/IDEA.md, que és al costat.
        self.assertEqual(self.afectats("Fonts/Llibre.md", "Arxiu"), [("Fonts/Llibre.md", "[[Idea]]")])
        # [[Fonts/sub/foto.png]] porta a la carpeta moguda.
        self.assertEqual(self.afectats("Fonts/sub", ""), [("Fonts/Llibre.md", "[[Fonts/sub/foto.png]]")])
        # Moure tota la carpeta Fonts conserva el final del camí: es continua trobant.
        self.assertEqual(self.afectats("Fonts", "Arxiu"), [])
        # Un nom repetit: el [[Idea]] de Fonts/Llibre.md ara és la de l'arrel (el camí més curt);
        # a Zeta/, guanyaria Arxiu/IDEA.md per l'ordre. El d'Arxiu/ ja era Arxiu/IDEA.md.
        (self.arrel / "Zeta").mkdir()
        (self.arrel / "Arxiu/Llibre2.md").write_text("[[Idea]]", encoding="utf-8", newline="\n")
        self.assertEqual(self.afectats("Idea.md", "Zeta"), [("Fonts/Llibre.md", "[[Idea]]")])

    def test_enllacos_markdown_relatius(self):
        (self.arrel / "Fonts/Md.md").write_text(
            "[foto](sub/foto.png) [web](https://ex.cat/a.md) `[codi](sub/foto.png)` [idea](../Idea.md)",
            encoding="utf-8", newline="\n")
        # La nota es mou: els seus enllaços relatius ja no porten enlloc (l'adreça i el codi, no).
        self.assertEqual(self.afectats("Fonts/Md.md", "Arxiu"),
                         [("Fonts/Md.md", "[foto](sub/foto.png)")])
        # El destí es mou: també.
        self.assertEqual(self.afectats("Idea.md", "Fonts/sub"), [("Fonts/Md.md", "[idea](../Idea.md)")])

    def test_la_memoria_dels_textos_segueix_el_fitxer(self):
        textos = vault.Textos(self.arrel)
        textos.textos()
        vault.mou(self.arrel, self.arrel / "Fonts", self.arrel / "Arxiu")
        textos.mou("Fonts", "Arxiu/Fonts")
        self.assertIn("Arxiu/Fonts/Llibre.md", textos._cau)
        self.assertNotIn("Fonts/Llibre.md", textos._cau)
        self.assertIn(self.arrel / "Arxiu/Fonts/Llibre.md", dict(textos.textos()))

    def test_diverses_alhora(self):
        A = self.arrel
        # Els que són dins d'una carpeta també triada hi van amb ella; els que ja hi són, no es mouen.
        self.assertEqual(vault.sense_inclosos([A / "Fonts/sub/foto.png", A / "Fonts", A / "Idea.md", A / "Fonts"]),
                         [A / "Fonts", A / "Idea.md"])
        self.assertEqual(vault.trasllats(A, [A / "Fonts/sub", A / "Fonts/sub/foto.png", A / "Arxiu/vell.md"],
                                         A / "Arxiu"), [(A / "Fonts/sub", A / "Arxiu/sub")])
        # Un nom que ja hi és, o dos que es dirien igual: no es mou res.
        with self.assertRaises(vault.JaHiEs):
            vault.trasllats(A, [A / "Fonts/Llibre.md", A / "Idea.md"], A / "Arxiu")
        (A / "Fonts/vell.md").write_text("", encoding="utf-8", newline="\n")
        with self.assertRaises(vault.NoEsPotMoure):
            vault.trasllats(A, [A / "Fonts/vell.md", A / "Arxiu/vell.md"], A)
        with self.assertRaises(vault.NoEsPotMoure):  # una carpeta dins d'ella mateixa
            vault.trasllats(A, [A / "Fonts", A / "Idea.md"], A / "Fonts/sub")
        trasllats = vault.trasllats(A, [A / "Fonts/Llibre.md", A / "Fonts/sub"], A / "Arxiu")
        vault.mou_diversos(trasllats)
        self.assertTrue((A / "Arxiu/Llibre.md").is_file())
        self.assertTrue((A / "Arxiu/sub/foto.png").is_file())
        self.assertEqual(vault.carpeta_comuna(A, [A / "Arxiu/Llibre.md", A / "Arxiu/sub"]), A / "Arxiu")
        self.assertEqual(vault.carpeta_comuna(A, [A / "Arxiu/Llibre.md", A / "Idea.md"]), A)

    def test_si_s_atura_a_mig_cami(self):
        A = self.arrel
        trasllats = vault.trasllats(A, [A / "Fonts/Llibre.md", A / "Fonts/sub"], A / "Arxiu")
        (A / "Arxiu/sub").mkdir()  # hi apareix després de comprovar-ho
        with self.assertRaises(vault.MouEnPart) as e:
            vault.mou_diversos(trasllats)
        self.assertEqual(e.exception.moguts, [(A / "Fonts/Llibre.md", A / "Arxiu/Llibre.md")])
        self.assertEqual(e.exception.cami, A / "Fonts/sub")
        self.assertTrue((A / "Fonts/sub/foto.png").is_file())

    def test_enllacos_entre_els_que_es_mouen_junts(self):
        A = self.arrel
        (A / "Fonts/Md.md").write_text("[foto](sub/foto.png) [llibre](Llibre.md)", encoding="utf-8", newline="\n")
        textos = vault.Textos(A).textos()
        afectats = lambda camins: [  # noqa: E731
            e.text for e in vault.enllacos_afectats_diversos(A, textos, vault.trasllats(A, camins, A / "Arxiu"))
            if e.nota.name == "Md.md"]
        # La nota sola: el seu enllaç relatiu a sub/ ja no hi porta.
        self.assertEqual(afectats([A / "Fonts/Md.md"]), ["[foto](sub/foto.png)", "[llibre](Llibre.md)"])
        # La nota i sub/ juntes: continua portant-hi; al llibre, que es queda, no.
        self.assertEqual(afectats([A / "Fonts/Md.md", A / "Fonts/sub"]), ["[llibre](Llibre.md)"])

    def nous(self, cami, carpeta, format_="shortest"):
        textos = vault.Textos(self.arrel).textos()
        return [(e.text, e.nou) for e in vault.enllacos_afectats(
            self.arrel, textos, self.arrel / cami, self.arrel / carpeta, format_)]

    def test_com_es_reescriuen_els_enllacos(self):
        (self.arrel / "Arxiu/Fitxa.md").write_text(
            "[[Fonts/Llibre#Cap. 1|el llibre]] ![[Fonts/sub/foto.png]] [[Fonts/Llibre.md]] "
            "[l](../Fonts/Llibre.md#sec \"t\") [m](<../Fonts/Llibre.md>) [[Fonts/Llibre\\|taula]]",
            encoding="utf-8", newline="\n")
        (self.arrel / "Zeta").mkdir()
        nous = dict(self.nous("Fonts/Llibre.md", "Zeta"))
        self.assertEqual(nous, {
            "[[Fonts/Llibre#Cap. 1|el llibre]]": "[[Llibre#Cap. 1|el llibre]]",
            "[[Fonts/Llibre.md]]": "[[Llibre.md]]",
            "[[Fonts/Llibre\\|taula]]": "[[Llibre\\|taula]]",
            # Markdown: no es busca pel nom, i el més curt és el camí relatiu a la nota.
            "[l](../Fonts/Llibre.md#sec \"t\")": "[l](../Zeta/Llibre.md#sec \"t\")",
            "[m](<../Fonts/Llibre.md>)": "[m](<../Zeta/Llibre.md>)",
        })
        relatius = dict(self.nous("Fonts/Llibre.md", "Zeta", "relative"))
        self.assertEqual(relatius["[[Fonts/Llibre.md]]"], "[[../Zeta/Llibre.md]]")
        self.assertEqual(relatius["[l](../Fonts/Llibre.md#sec \"t\")"], "[l](../Zeta/Llibre.md#sec \"t\")")
        absoluts = dict(self.nous("Fonts/Llibre.md", "Zeta", "absolute"))
        self.assertEqual(absoluts["[[Fonts/Llibre#Cap. 1|el llibre]]"], "[[Zeta/Llibre#Cap. 1|el llibre]]")
        self.assertEqual(absoluts["[m](<../Fonts/Llibre.md>)"], "[m](<Zeta/Llibre.md>)")
        # Un espai al camí: %20, com Obsidian.
        (self.arrel / "Arxiu/Espai.md").write_text("[e](../Fonts/sub/foto.png)", encoding="utf-8", newline="\n")
        (self.arrel / "Nova carpeta").mkdir()
        self.assertIn(("[e](../Fonts/sub/foto.png)", "[e](../Nova%20carpeta/sub/foto.png)"),
                      self.nous("Fonts/sub", "Nova carpeta"))

    def test_el_que_no_es_pot_reescriure(self):
        # Des d'Arxiu/, [[Idea]] i [[Idea.md]] serien Arxiu/IDEA.md: no hi ha manera d'arribar
        # a la de l'arrel (Obsidian tampoc no en té), i es deixa com és.
        self.assertEqual(self.nous("Fonts/Llibre.md", "Arxiu"), [("[[Idea]]", None)])

    def test_reescriu(self):
        text = "a [[Fonts/X]] b [[Fonts/X]] c"
        e1 = vault.EnllacAfectat(self.arrel / "n.md", "[[Fonts/X]]", self.arrel / "X.md", 2, 13, "[[X]]")
        e2 = vault.EnllacAfectat(self.arrel / "n.md", "[[Fonts/X]]", self.arrel / "X.md", 16, 27, None)
        self.assertEqual(vault.reescriu(text, [e1, e2]), "a [[X]] b [[Fonts/X]] c")

    def test_reescriu_amb_salts_de_windows(self):
        cru = "u\r\nx [[Fonts/X]]\r\ny\n[[Fonts/X]]"  # barrejats: es conserven
        norm = cru.replace("\r\n", "\n")
        afectats = [vault.EnllacAfectat(self.arrel / "n.md", "[[Fonts/X]]", self.arrel / "X.md", i, i + 11, "[[X]]")
                    for i in (norm.index("[["), norm.rindex("[["))]
        self.assertEqual(vault.reescriu_cru(cru, afectats), "u\r\nx [[X]]\r\ny\n[[X]]")


class CanviarElNom(unittest.TestCase):
    """Canviar el nom d'un fitxer o d'una carpeta del vault: un cas de moure (§19)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.arrel = Path(self._tmp.name)
        for relatiu, text in (("Fonts/Llibre.md", "[[Idea]] i ![[Fonts/sub/foto.png|200]]"),
                              ("Fonts/sub/foto.png", "x"), ("Idea.md", "[[Llibre#Cap|el llibre]] [[Llibre.md]]"),
                              ("Arxiu/Md.md", "[l](../Fonts/Llibre.md) [i](../Idea.md#a) [[Fonts/sub/foto.png]]"),
                              ("Altre.md", "")):
            cami = self.arrel / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text(text, encoding="utf-8", newline="\n")

    def tearDown(self):
        self._tmp.cleanup()

    def nous(self, cami, nom, format_="shortest"):
        cami = self.arrel / cami
        textos = vault.Textos(self.arrel).textos()
        return [(e.nota.relative_to(self.arrel).as_posix(), e.text, e.nou) for e in vault.enllacos_afectats(
            self.arrel, textos, cami, cami.parent, format_, nom)]

    def test_canvia_el_nom(self):
        desti = vault.canvia_nom(self.arrel, self.arrel / "Fonts/Llibre.md", "Obra.md")
        self.assertEqual(desti, self.arrel / "Fonts/Obra.md")
        self.assertFalse((self.arrel / "Fonts/Llibre.md").exists())
        desti = vault.canvia_nom(self.arrel, self.arrel / "Fonts", "Bibliografia")
        self.assertTrue((self.arrel / "Bibliografia/sub/foto.png").is_file())
        # Només les majúscules: no topa amb ell mateix.
        desti = vault.canvia_nom(self.arrel, self.arrel / "Idea.md", "IDEA.md")
        self.assertEqual([p.name for p in self.arrel.iterdir() if p.name.casefold() == "idea.md"], ["IDEA.md"])

    def test_el_que_no_es_pot(self):
        A = self.arrel
        with self.assertRaises(vault.JaHiEs) as e:
            vault.canvia_nom(A, A / "Idea.md", "altre.md")
        self.assertEqual(e.exception.cami, A / "Altre.md")
        for nom in ("Idea.md", "", ".amagat.md", "a/b.md", "a\\b.md", "què?.md", "a#b.md", "[x].md", "acaba."):
            with self.subTest(nom=nom):
                with self.assertRaises(vault.NoEsPotMoure):
                    vault.canvia_nom(A, A / "Idea.md", nom)
        with self.assertRaises(vault.NoEsPotMoure):
            vault.canvia_nom(A, A, "vault")  # l'arrel
        self.assertEqual((A / "Idea.md").read_text(encoding="utf-8"), "[[Llibre#Cap|el llibre]] [[Llibre.md]]")
        # Moure un fitxer que ja es diu així (amb #) continua valent: el nom no es mira.
        (A / "a#b.md").write_text("", encoding="utf-8", newline="\n")
        self.assertEqual(vault.mou(A, A / "a#b.md", A / "Arxiu"), A / "Arxiu/a#b.md")

    def test_nom_amb_extensio(self):
        self.assertEqual(vault.nom_amb_extensio(self.arrel / "Idea.md", "Nova"), "Nova.md")
        self.assertEqual(vault.nom_amb_extensio(self.arrel / "Idea.md", "Nova.MD"), "Nova.MD")
        self.assertEqual(vault.nom_amb_extensio(self.arrel / "Fonts/sub/foto.png", " retrat "), "retrat.png")
        self.assertEqual(vault.nom_amb_extensio(self.arrel / "Fonts", "Llibres.v2"), "Llibres.v2")

    def test_els_enllacos_que_hi_porten(self):
        # Un [[nom]] únic ja no es troba pel nom: també es reescriu (no en moure).
        self.assertEqual(self.nous("Fonts/Llibre.md", "Obra.md"), [
            ("Arxiu/Md.md", "[l](../Fonts/Llibre.md)", "[l](../Fonts/Obra.md)"),
            ("Idea.md", "[[Llibre#Cap|el llibre]]", "[[Obra#Cap|el llibre]]"),
            ("Idea.md", "[[Llibre.md]]", "[[Obra.md]]"),
        ])
        self.assertEqual(self.nous("Idea.md", "Pensament.md"), [
            ("Arxiu/Md.md", "[i](../Idea.md#a)", "[i](../Pensament.md#a)"),
            ("Fonts/Llibre.md", "[[Idea]]", "[[Pensament]]"),
        ])
        # Un adjunt, amb l'extensió i el que porta darrere.
        self.assertEqual(self.nous("Fonts/sub/foto.png", "retrat.png"), [
            ("Arxiu/Md.md", "[[Fonts/sub/foto.png]]", "[[retrat.png]]"),
            ("Fonts/Llibre.md", "![[Fonts/sub/foto.png|200]]", "![[retrat.png|200]]"),
        ])
        absoluts = self.nous("Fonts/sub/foto.png", "retrat.png", "absolute")
        self.assertIn(("Arxiu/Md.md", "[[Fonts/sub/foto.png]]", "[[Fonts/sub/retrat.png]]"), absoluts)
        # Una carpeta: els camins que hi passen, i els Markdown relatius.
        self.assertEqual(self.nous("Fonts", "Obres"), [
            ("Arxiu/Md.md", "[[Fonts/sub/foto.png]]", "[[foto.png]]"),
            ("Arxiu/Md.md", "[l](../Fonts/Llibre.md)", "[l](../Obres/Llibre.md)"),
            ("Fonts/Llibre.md", "![[Fonts/sub/foto.png|200]]", "![[foto.png|200]]"),
        ])
        # Només les majúscules: tot es continua trobant.
        self.assertEqual(self.nous("Idea.md", "IDEA.md"), [])
