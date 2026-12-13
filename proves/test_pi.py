"""Mode esclau: el document actiu s'escriu a la Pi de BYOK (`01 - Format.md`, §29).

Les ordres remotes s'executen amb `sh -c` en una carpeta temporal, que fa de Pi."""

import os
import select
import shutil
import socket
import subprocess
import tempfile
import threading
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
        prova = pi.ordre_ssh("192.168.1.9", de_prova=True)
        self.assertIn("StrictHostKeyChecking=no", prova)  # cap clau a known_hosts
        self.assertNotIn("StrictHostKeyChecking=accept-new", prova)
        self.assertEqual(prova[-1], "root@192.168.1.9")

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

    def test_no_trepitja_el_que_no_ha_tornat(self):
        nom = "a.md"
        pi.envia(self.base, str(self.pi), nom, b"u\n")
        pi.envia(self.base, str(self.pi), nom, b"u\ndos\n")  # la Pi tenia el que s'hi havia enviat
        (self.pi / nom).write_bytes(b"u\ndos\nescrit a la Pi\n")  # i no ha arribat a Noto
        with self.assertRaises(pi.CanvisALaPi):
            pi.envia(self.base, str(self.pi), nom, b"u\ndos\ntres\n")
        self.assertEqual((self.pi / nom).read_bytes(), b"u\ndos\nescrit a la Pi\n")
        pi.envia(self.base, str(self.pi), nom, b"u\ndos\nescrit a la Pi\n")  # el mateix: cap problema
        (self.pi / nom).write_bytes(b"x\n")
        self.assertEqual(pi.recull(self.base, str(self.pi), nom), b"x\n")  # ara ja ha arribat
        pi.envia(self.base, str(self.pi), nom, b"y\n")
        self.assertEqual((self.pi / nom).read_bytes(), b"y\n")
        # Un fitxer de la Pi que Noto no hi ha enviat mai (o d'abans d'apuntar-ho), tampoc.
        (self.pi / "b.md").write_bytes(b"de la Pi\n")
        with self.assertRaises(pi.CanvisALaPi):
            pi.envia(self.base, str(self.pi), "b.md", b"d'aqu\xc3\xad\n")

    def _phileas(self, nom):
        """Un «phileas» fals, com el que obre `esclau`: amb SIGTERM, desa (afegeix una línia) i surt."""
        self.pi.mkdir(parents=True, exist_ok=True)
        script = Path(self.tmp.name) / "phileas"
        script.write_text(
            "#!/bin/sh\n"
            f"trap 'echo desat en sortir >> \"{self.pi / nom}\"; exit 143' TERM\n"
            "while :; do sleep 0.1; done\n", encoding="utf-8", newline="\n")
        script.chmod(0o755)
        proces = subprocess.Popen([str(script)])
        self.addCleanup(lambda: (proces.kill(), proces.wait()))
        (self.pi / ".phileas.pid").write_text(f"{proces.pid}\n", encoding="utf-8", newline="\n")
        (self.pi / ".phileas.nom").write_text(f"{nom}\n", encoding="utf-8", newline="\n")
        limit = time.monotonic() + 5
        while b"phileas" not in Path(f"/proc/{proces.pid}/cmdline").read_bytes() and time.monotonic() < limit:
            time.sleep(0.05)
        return proces

    @unittest.skipUnless(Path("/proc/self/cmdline").exists(), "cal /proc")
    def test_recull_tanca_phileas_i_porta_el_darrer_desat(self):
        nom = "c.md"
        pi.envia(self.base, str(self.pi), nom, b"u\n")
        proces = self._phileas(nom)
        with self.assertRaises(pi.ObertALaPi) as e:  # mentre s'hi escriu, no se n'hi envia cap altre
            pi.envia(self.base, str(self.pi), "altre.md", b"x\n")
        self.assertEqual(e.exception.nom, nom)
        self.assertIn(nom, str(e.exception))
        self.assertEqual(pi.recull(self.base, str(self.pi), nom), b"u\ndesat en sortir\n")
        self.assertEqual(proces.wait(5), 143)

    @unittest.skipUnless(Path("/proc/self/cmdline").exists(), "cal /proc")
    def test_recull_no_tanca_un_altre_document(self):
        pi.envia(self.base, str(self.pi), "d.md", b"d\n")
        proces = self._phileas("altre.md")
        self.assertEqual(pi.recull(self.base, str(self.pi), "d.md"), b"d\n")
        self.assertIsNone(proces.poll())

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

    def test_des_de_zero_el_torna_a_escriure(self):
        nom = "e.md"
        pi.envia(self.base, str(self.pi), nom, b"enviat\n")
        proces = subprocess.Popen(self.base + [pi.ordre_vigila(str(self.pi), nom, viu_s=1, des_de_zero=True)],
                                  stdout=subprocess.PIPE)
        try:
            rebuts = self._llegeix(proces, pi.Lector(), lambda r: any(e.tipus == "document" for e in r))
            self.assertEqual([e.dades for e in rebuts if e.tipus == "document"], [b"enviat\n"])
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


class ServidorFals:
    """Un servidor TCP a 127.0.0.1 que saluda com un servidor SSH."""

    def __init__(self, salutacio: bytes):
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        self.s.listen(8)
        self.port = self.s.getsockname()[1]
        self.salutacio = salutacio
        self.fil = threading.Thread(target=self._serveix, daemon=True)
        self.fil.start()

    def _serveix(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            with c:
                c.sendall(self.salutacio)

    def tanca(self):
        self.s.close()


class CercaLaPi(unittest.TestCase):
    def test_xarxes_locals(self):
        for prefix in pi.xarxes_locals():
            self.assertRegex(prefix, r"^\d+\.\d+\.\d+\.$")
            self.assertFalse(prefix.startswith("127."))

    def test_candidats_nomes_amb_dropbear(self):
        for salutacio, esperat in ((b"SSH-2.0-dropbear_2026.91\r\n", ["127.0.0.1"]),
                                   (b"SSH-2.0-OpenSSH_10.0p2\r\n", []), (b"HTTP/1.1 400\r\n", [])):
            servidor = ServidorFals(salutacio)
            try:
                self.assertEqual(pi.candidats(["127.0.0."], port=servidor.port, amfitrions=range(1, 4)), esperat)
            finally:
                servidor.tanca()

    @unittest.skipUnless(SH and os.name == "posix", "cal una shell POSIX")
    def test_es_byok_i_cerca(self):
        byok = [SH, "-c", 'echo "BYOK Phileas 2.12.1 (phileas-v2.12.1)"']
        altre = [SH, "-c", "echo Debian"]
        self.assertTrue(pi.es_byok(byok))
        self.assertFalse(pi.es_byok(altre))
        self.assertFalse(pi.es_byok([SH, "-c", "exit 255"]))
        servidor = ServidorFals(b"SSH-2.0-dropbear_2019.78\r\n")
        try:
            vistes = []
            ordre = lambda a: vistes.append(a) or (byok if a == "127.0.0.1" else altre)
            self.assertEqual(pi.cerca(ordre, ["127.0.0."], port=servidor.port, amfitrions=range(1, 3)), "127.0.0.1")
            self.assertEqual(vistes, ["127.0.0.1"])
            self.assertIsNone(pi.cerca(lambda a: altre, ["127.0.0."], port=servidor.port, amfitrions=range(1, 3)))
        finally:
            servidor.tanca()

    @unittest.skipUnless(SH and os.name == "posix", "cal una shell POSIX")
    def test_quan_val_la_pena_buscar_la(self):
        with self.assertRaises(pi.ErrorPi) as e:
            pi.executa([SH, "-c", "echo 'ssh: Could not resolve hostname pi1b' >&2; exit 255"], "true")
        self.assertTrue(e.exception.sense_connexio)
        self.assertIn("Could not resolve", str(e.exception))
        with self.assertRaises(pi.ErrorPi) as e:
            pi.executa([SH, "-c", "exit 1"], "true")
        self.assertFalse(e.exception.sense_connexio)


if __name__ == "__main__":
    unittest.main()
