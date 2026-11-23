import os
import stat
import tempfile
import unittest
from pathlib import Path

from noto.nucli import fitxer
from noto.nucli.document import Document

from .base import FABULA_LOREM


class IdaITornada(unittest.TestCase):
    def test_projecte_de_prova_byte_per_byte(self):
        fitxers = [p for p in FABULA_LOREM.rglob("*.md")]
        self.assertGreater(len(fitxers), 10)
        for cami in fitxers:
            llegit = fitxer.llegeix(cami)
            tornada = fitxer.codifica(Document.de_text(llegit.text).text(), llegit.bom)
            self.assertEqual(tornada, cami.read_bytes(), cami)

    def test_casos_limit(self):
        for dades in [
            b"",
            b"\xef\xbb\xbf---\na: 1\n---\nBOM\n",
            b"sense salt final",
            b"---\r\na: 1\r\n---\r\n\r\nmixt\nde salts\r\n",
            b"---\n---\n",
            b"\x0cform feed\xe2\x80\xa8separador\n",
        ]:
            text = dades.decode("utf-8")
            bom = text.startswith(fitxer.BOM)
            text = text[1:] if bom else text
            self.assertEqual(fitxer.codifica(Document.de_text(text).text(), bom), dades)

    def test_salt_detectat(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.md"
            p.write_bytes(b"a\r\nb\n")
            self.assertEqual(fitxer.llegeix(p).salt, "\r\n")


class Desat(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.carpeta = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_desat_atomic_i_sense_restes(self):
        p = self.carpeta / "a.md"
        fitxer.desa(p, "hola\n", empremta=None)
        self.assertEqual(p.read_bytes(), b"hola\n")
        self.assertEqual([x.name for x in self.carpeta.iterdir()], ["a.md"])

    def test_bom_es_conserva(self):
        p = self.carpeta / "a.md"
        p.write_bytes(b"\xef\xbb\xbfhola\n")
        llegit = fitxer.llegeix(p)
        self.assertTrue(llegit.bom)
        fitxer.desa(p, "adeu\n", empremta=llegit.empremta, bom=llegit.bom)
        self.assertEqual(p.read_bytes(), b"\xef\xbb\xbfadeu\n")

    @unittest.skipUnless(os.name == "posix", "permisos POSIX")
    def test_conserva_permisos(self):
        p = self.carpeta / "a.md"
        p.write_text("x", encoding="utf-8", newline="\n")
        os.chmod(p, 0o640)
        fitxer.desa(p, "y", empremta=fitxer.llegeix(p).empremta)
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o640)

    def test_conflicte_si_ha_canviat(self):
        p = self.carpeta / "a.md"
        p.write_text("original", encoding="utf-8", newline="\n")
        e = fitxer.llegeix(p).empremta
        p.write_text("un altre programa", encoding="utf-8", newline="\n")
        with self.assertRaises(fitxer.ConflicteExtern):
            fitxer.desa(p, "meu", empremta=e)
        self.assertEqual(p.read_text(encoding="utf-8"), "un altre programa")

    def test_conflicte_si_ha_desaparegut(self):
        p = self.carpeta / "a.md"
        p.write_text("x", encoding="utf-8", newline="\n")
        e = fitxer.llegeix(p).empremta
        p.unlink()
        with self.assertRaises(fitxer.ConflicteExtern):
            fitxer.desa(p, "y", empremta=e)

    def test_fitxer_nou_no_sobreescriu(self):
        p = self.carpeta / "a.md"
        p.write_text("x", encoding="utf-8", newline="\n")
        with self.assertRaises(fitxer.ConflicteExtern):
            fitxer.desa(p, "y", empremta=None)

    def test_nomes_canvia_la_data_no_es_conflicte(self):
        p = self.carpeta / "a.md"
        p.write_text("x", encoding="utf-8", newline="\n")
        e = fitxer.llegeix(p).empremta
        os.utime(p, ns=(e.mtime_ns + 10**9, e.mtime_ns + 10**9))
        fitxer.desa(p, "y", empremta=e)
        self.assertEqual(p.read_text(encoding="utf-8"), "y")


class Reintents(unittest.TestCase):
    """A Windows, l'antivirus o l'indexador poden tenir el fitxer obert un moment."""

    def setUp(self):
        self._originals = (fitxer.WINDOWS, fitxer.ESPERES_WINDOWS)
        fitxer.ESPERES_WINDOWS = (0, 0, 0)

    def tearDown(self):
        fitxer.WINDOWS, fitxer.ESPERES_WINDOWS = self._originals

    def operacio(self, fallades):
        crides = []

        def f(*args):
            crides.append(args)
            if len(crides) <= fallades:
                raise PermissionError(5, "Acceso denegado")
            return "fet"
        return f, crides

    def test_a_windows_ho_torna_a_provar(self):
        fitxer.WINDOWS = True
        f, crides = self.operacio(2)
        self.assertEqual(fitxer.reintenta(f, "a", "b"), "fet")
        self.assertEqual(crides, [("a", "b")] * 3)

    def test_a_windows_es_rendeix(self):
        fitxer.WINDOWS = True
        f, crides = self.operacio(10)
        with self.assertRaises(PermissionError):
            fitxer.reintenta(f)
        self.assertEqual(len(crides), 4)  # tres esperes i l'últim intent

    def test_fora_de_windows_no_reintenta(self):
        fitxer.WINDOWS = False
        f, crides = self.operacio(1)
        with self.assertRaises(PermissionError):
            fitxer.reintenta(f)
        self.assertEqual(len(crides), 1)


if __name__ == "__main__":
    unittest.main()
