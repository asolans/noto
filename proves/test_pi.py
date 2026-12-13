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
        # A Linux, `close()` no desperta l'`accept()` del fil, que encara acceptaria una connexió
        # (la cerca hi trobaria la Pi); `shutdown()` sí. A Windows, falla en un socket que escolta.
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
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

    @unittest.skipUnless(SH and os.name == "posix", "cal una shell POSIX")
    def test_sense_permis_no_cal_buscar_la(self):
        with self.assertRaises(pi.ErrorPi) as e:
            pi.executa([SH, "-c", "echo 'root@pi1b: Permission denied (publickey).' >&2; exit 255"], "true")
        self.assertTrue(e.exception.sense_permis)
        self.assertFalse(e.exception.sense_connexio)


class PiQueAparella:
    """Un servidor a 127.0.0.1 que fa com «aparella» de la Pi (protocol a `pi.PORT_APARELLA`)."""

    def __init__(self, codi: str = "123456", salutacio: bytes = b"BYOK-APARELLA 1 pi1b\n"):
        self.codi, self.salutacio, self.claus, self.connexions = codi, salutacio, [], 0
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        self.s.listen(8)
        self.port = self.s.getsockname()[1]
        threading.Thread(target=self._serveix, daemon=True).start()

    def _serveix(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            self.connexions += 1
            with c, c.makefile("rwb") as f:
                try:
                    f.write(self.salutacio)
                    f.flush()
                    linies = [f.readline().decode().strip() for _ in range(3)]
                    if not linies[0]:
                        continue  # algú que només ha mirat si hi era
                    if linies[1] != self.codi:
                        f.write(b"ERR codi\n")
                    elif not linies[2].startswith("ssh-"):
                        f.write(b"ERR clau\n")
                    else:
                        self.claus.append(linies[2])
                        f.write(b"OK pi1b\n")
                    f.flush()
                except OSError:
                    pass

    def tanca(self):
        # A Linux, `close()` no desperta l'`accept()` del fil, que encara acceptaria una connexió
        # (la cerca hi trobaria la Pi); `shutdown()` sí. A Windows, falla en un socket que escolta.
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.s.close()


class Aparella(unittest.TestCase):
    CLAU = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIprova noto@prova"

    def setUp(self):
        self.pi = PiQueAparella()
        self.addCleanup(self.pi.tanca)

    def test_codi(self):
        self.assertEqual(pi.normalitza_codi(" 123 456 "), "123456")
        self.assertEqual(pi.normalitza_codi("12-34-56"), "123456")

    def test_aparella(self):
        self.assertEqual(pi.aparella("127.0.0.1", "123 456", self.CLAU, port=self.pi.port), "pi1b")
        self.assertEqual(self.pi.claus, [self.CLAU])

    def test_codi_incorrecte_i_clau_que_no_ho_es(self):
        with self.assertRaises(pi.ErrorAparella) as e:
            pi.aparella("127.0.0.1", "000000", self.CLAU, port=self.pi.port)
        self.assertTrue(e.exception.codi_incorrecte)
        with self.assertRaises(pi.ErrorAparella) as e:
            pi.aparella("127.0.0.1", "123456", "no és una clau", port=self.pi.port)
        self.assertFalse(e.exception.codi_incorrecte)
        self.assertEqual(self.pi.claus, [])

    def test_un_altre_servidor_no_es_la_pi(self):
        altre = PiQueAparella(salutacio=b"SSH-2.0-dropbear\r\n")
        self.addCleanup(altre.tanca)
        self.assertFalse(pi.espera_aparellar("127.0.0.1", altre.port))
        with self.assertRaises(pi.ErrorAparella):
            pi.aparella("127.0.0.1", "123456", self.CLAU, port=altre.port)

    def test_troba_i_aparella(self):
        # L'adreça preferida no hi és: es busca a la xarxa (aquí, 127.0.0.x).
        adreca, nom = pi.troba_i_aparella("123456", self.CLAU, preferida="127.0.0.9", port=self.pi.port,
                                          prefixos=["127.0.0."])
        self.assertEqual((adreca, nom), ("127.0.0.1", "pi1b"))
        self.assertEqual(self.pi.claus, [self.CLAU])
        adreca, _ = pi.troba_i_aparella("123456", self.CLAU, preferida="127.0.0.1", port=self.pi.port)
        self.assertEqual(adreca, "127.0.0.1")
        self.pi.tanca()
        with self.assertRaises(pi.ErrorAparella) as e:
            pi.troba_i_aparella("123456", self.CLAU, preferida="127.0.0.1", port=self.pi.port,
                                prefixos=["127.0.0."])
        self.assertIn("aparella", str(e.exception))


class ClauPublica(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.ssh = Path(self._t.name) / ".ssh"
        self.ordres = []

    def keygen(self, ordre):
        """Fa com ssh-keygen, sense crear cap clau de debò."""
        self.ordres.append(ordre)
        if "-y" in ordre:
            return b"ssh-ed25519 AAAAderivada\n"
        fitxer = Path(ordre[ordre.index("-f") + 1])
        fitxer.write_text("privada", encoding="utf-8", newline="\n")
        comentari = ordre[ordre.index("-C") + 1]
        Path(f"{fitxer}.pub").write_text(f"ssh-ed25519 AAAAnova {comentari}\n", encoding="utf-8", newline="\n")
        return b""

    def test_la_que_hi_ha(self):
        self.ssh.mkdir()
        (self.ssh / "id_rsa.pub").write_text("ssh-rsa AAAArsa a@b\n", encoding="utf-8", newline="\n")
        self.assertEqual(pi.clau_publica(self.ssh, self.keygen), "ssh-rsa AAAArsa a@b")
        (self.ssh / "id_ed25519.pub").write_text("ssh-ed25519 AAAAed a@b\n", encoding="utf-8", newline="\n")
        self.assertEqual(pi.clau_publica(self.ssh, self.keygen), "ssh-ed25519 AAAAed a@b")
        self.assertEqual(self.ordres, [])

    def test_la_privada_sense_la_publica(self):
        self.ssh.mkdir()
        (self.ssh / "id_ed25519").write_text("privada", encoding="utf-8", newline="\n")
        self.assertEqual(pi.clau_publica(self.ssh, self.keygen), "ssh-ed25519 AAAAderivada")
        self.assertIn("-y", self.ordres[0])

    def test_se_n_crea_una_sense_contrasenya(self):
        clau = pi.clau_publica(self.ssh, self.keygen)
        self.assertTrue(clau.startswith("ssh-ed25519 AAAAnova noto@"))
        ordre = self.ordres[0]
        self.assertEqual(ordre[ordre.index("-N") + 1], "")
        self.assertEqual(Path(ordre[ordre.index("-f") + 1]), self.ssh / "id_ed25519")

    @unittest.skipUnless(shutil.which("ssh-keygen"), "cal ssh-keygen")
    def test_amb_ssh_keygen(self):
        clau = pi.clau_publica(self.ssh)
        self.assertRegex(clau, r"^ssh-ed25519 [A-Za-z0-9+/]+=* noto@")
        self.assertEqual(pi.clau_publica(self.ssh), clau)
        (self.ssh / "id_ed25519.pub").unlink()
        self.assertEqual(pi.clau_publica(self.ssh).split()[:2], clau.split()[:2])


if __name__ == "__main__":
    unittest.main()
