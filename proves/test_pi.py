"""Mode esclau: el document actiu s'escriu a la Pi de BYOK (`01 - Format.md`, §29).

Les ordres remotes s'executen amb `sh -c` en una carpeta temporal, que fa de Pi."""

import os
import select
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from noto.nucli import pi

SH = shutil.which("sh")


class Ordres(unittest.TestCase):
    def test_ssh(self):
        ordre = pi.ordre_ssh("pi1b")
        self.assertEqual(ordre[0], "ssh")
        self.assertEqual(ordre[-1], "root@pi1b")
        self.assertIn("BatchMode=yes", ordre)
        self.assertEqual(pi.ordre_ssh("10.0.0.5", "")[-1], "10.0.0.5")
        self.assertEqual(pi.ordre_ssh("pi1b", flatpak=True)[:3], ["flatpak-spawn", "--host", "ssh"])

    def test_nom_remot(self):
        self.assertEqual(pi.nom_remot("03-La fugida.md"), "03-La fugida.md")
        self.assertEqual(pi.nom_remot("a/b\\c.md"), "a_b_c.md")
        self.assertEqual(pi.nom_remot(".amagat.md"), "document.amagat.md")
        self.assertEqual(pi.nom_remot(".."), "document..")
        self.assertEqual(pi.nom_remot(""), "document.md")


class Lector(unittest.TestCase):
    def test_a_trossos(self):
        flux = b"NOTO-VIU\nNOTO-DOC 5\nhola\nNOTO-DOC 0\nNOTO-FI\n"
        lector, rebuts = pi.Lector(), []
        for i in range(len(flux)):
            rebuts += lector.afegeix(flux[i:i + 1])
        self.assertEqual([(e.tipus, e.dades) for e in rebuts],
                         [("viu", b""), ("document", b"hola\n"), ("document", b""), ("fi", b"")])

    def test_el_document_pot_dur_les_marques(self):
        cos = "NOTO-FI\nNOTO-DOC 3\nÀ\n".encode("utf-8")
        rebuts = pi.Lector().afegeix(b"NOTO-DOC %d\n" % len(cos) + cos + b"NOTO-FI\n")
        self.assertEqual([(e.tipus, e.dades) for e in rebuts], [("document", cos), ("fi", b"")])


@unittest.skipUnless(SH and os.name == "posix", "cal una shell POSIX")
class AmbUnaPiDeProva(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pi = Path(self.tmp.name) / "noto"
        self.base = [SH, "-c"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_envia_i_recull(self):
        text = "---\ntitol: Ç\n---\n\nUn paràgraf.\n".encode("utf-8")
        pi.envia(self.base, str(self.pi), "01-Cap u.md", text)
        self.assertEqual((self.pi / "01-Cap u.md").read_bytes(), text)
        self.assertEqual((self.pi / "obre").read_text(encoding="utf-8"), "01-Cap u.md\n")
        (self.pi / "01-Cap u.md").write_bytes(text + b"I un altre.\n")
        self.assertEqual(pi.recull(self.base, str(self.pi), "01-Cap u.md"), text + b"I un altre.\n")
        self.assertFalse((self.pi / "obre").exists())

    def test_un_error_diu_que_ha_passat(self):
        with self.assertRaises(pi.ErrorPi) as e:
            pi.recull(self.base, str(self.pi), "no-hi-es.md")
        self.assertTrue(str(e.exception))
        with self.assertRaises(pi.ErrorPi):
            pi.executa(["no-existeix-aquesta-ordre"], "true")

    def _llegeix(self, proces, lector, fins, espera=8.0):
        rebuts, limit = [], time.monotonic() + espera
        while time.monotonic() < limit:
            llest, _, _ = select.select([proces.stdout], [], [], 0.2)
            if llest:
                dades = os.read(proces.stdout.fileno(), 65536)
                if not dades:
                    break
                rebuts += lector.afegeix(dades)
                if fins(rebuts):
                    return rebuts
        self.fail(f"no ha arribat el que s'esperava: {rebuts}")

    def test_vigila_els_desats_i_el_final(self):
        nom = "nota amb espais.md"
        pi.envia(self.base, str(self.pi), nom, b"u\n")
        proces = subprocess.Popen(self.base + [pi.ordre_vigila(str(self.pi), nom, viu_s=1)],
                                  stdout=subprocess.PIPE)
        try:
            lector = pi.Lector()
            self._llegeix(proces, lector, lambda r: any(e.tipus == "viu" for e in r))  # el que s'ha enviat no torna
            (self.pi / nom).write_bytes(b"u\ndos\n")
            rebuts = self._llegeix(proces, lector, lambda r: any(e.tipus == "document" for e in r))
            self.assertEqual([e.dades for e in rebuts if e.tipus == "document"], [b"u\ndos\n"])
            (self.pi / nom).write_bytes(b"u\ndos\ntres\n")  # el darrer desat, just abans de sortir
            (self.pi / "tancat").touch()
            rebuts = self._llegeix(proces, lector, lambda r: any(e.tipus == "fi" for e in r))
            self.assertEqual([e.tipus for e in rebuts if e.tipus != "viu"], ["document", "fi"])
            self.assertEqual(rebuts[[e.tipus for e in rebuts].index("document")].dades, b"u\ndos\ntres\n")
            self.assertEqual(proces.wait(5), 0)
        finally:
            proces.kill()
            proces.wait()
            proces.stdout.close()

    def test_un_bucle_nou_fa_plegar_el_d_abans(self):
        pi.envia(self.base, str(self.pi), "a.md", b"a\n")
        primer = subprocess.Popen(self.base + [pi.ordre_vigila(str(self.pi), "a.md")], stdout=subprocess.PIPE)
        segon = None
        try:
            limit = time.monotonic() + 5
            while not (self.pi / ".vigila.pid").exists() and time.monotonic() < limit:
                time.sleep(0.05)
            segon = subprocess.Popen(self.base + [pi.ordre_vigila(str(self.pi), "a.md")], stdout=subprocess.PIPE)
            primer.wait(5)
        finally:
            for p in (primer, segon):
                if p is not None:
                    p.kill()
                    p.wait()
                    p.stdout.close()


if __name__ == "__main__":
    unittest.main()
