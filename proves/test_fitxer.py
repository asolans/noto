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
        p.write_text("x")
        os.chmod(p, 0o640)
        fitxer.desa(p, "y", empremta=fitxer.llegeix(p).empremta)
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o640)

    def test_conflicte_si_ha_canviat(self):
        p = self.carpeta / "a.md"
        p.write_text("original")
        e = fitxer.llegeix(p).empremta
        p.write_text("un altre programa")
        with self.assertRaises(fitxer.ConflicteExtern):
            fitxer.desa(p, "meu", empremta=e)
        self.assertEqual(p.read_text(), "un altre programa")

    def test_conflicte_si_ha_desaparegut(self):
        p = self.carpeta / "a.md"
        p.write_text("x")
        e = fitxer.llegeix(p).empremta
        p.unlink()
        with self.assertRaises(fitxer.ConflicteExtern):
            fitxer.desa(p, "y", empremta=e)

    def test_fitxer_nou_no_sobreescriu(self):
        p = self.carpeta / "a.md"
        p.write_text("x")
        with self.assertRaises(fitxer.ConflicteExtern):
            fitxer.desa(p, "y", empremta=None)

    def test_nomes_canvia_la_data_no_es_conflicte(self):
        p = self.carpeta / "a.md"
        p.write_text("x")
        e = fitxer.llegeix(p).empremta
        os.utime(p, ns=(e.mtime_ns + 10**9, e.mtime_ns + 10**9))
        fitxer.desa(p, "y", empremta=e)
        self.assertEqual(p.read_text(), "y")


if __name__ == "__main__":
    unittest.main()
