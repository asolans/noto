"""La còpia de seguretat per correu, sense interfície ni xarxa (`01 - Format.md`, §36)."""

import io
import os
import smtplib
import socket
import ssl
import sys
import unittest
import zipfile
from datetime import datetime
from email import message_from_bytes, policy
from unittest import mock

from noto.nucli import copia_correu as cc
from proves.base import AmbCopia

COMPTE = cc.Compte("copia@exemple.cat", "jo@exemple.cat", "smtp.exemple.cat", 465)


class ServidorFals:
    """El que fa servir `envia` d'`smtplib.SMTP` i `SMTP_SSL`."""

    def __init__(self, falla=None, en="send_message"):
        self.falla, self.en, self.crides = falla, en, []

    def __call__(self, *a, **k):
        self.crides.append(("connecta", a, k))
        return self

    def _fes(self, nom, *a):
        self.crides.append((nom, *a))
        if self.falla is not None and self.en == nom:
            raise self.falla

    def starttls(self, context):
        self._fes("starttls")

    def login(self, usuari, contrasenya):
        self._fes("login", usuari, contrasenya)

    def send_message(self, m):
        self._fes("send_message", m)

    def quit(self):
        self._fes("quit")

    def close(self):
        self._fes("close")

    def noms(self):
        return [c[0] for c in self.crides]


class Copia(AmbCopia):
    def zip(self, historia=True):
        copia = cc.fes_copia(self.projecte, "La Meva Novel·la", self.tmp, historia, datetime(2026, 12, 28, 9, 5))
        return copia, zipfile.ZipFile(io.BytesIO(copia.dades))

    def test_hi_ha_tot_el_projecte_i_no_el_toca(self):
        (self.projecte / ".versions" / "x").mkdir(parents=True, exist_ok=True)
        (self.projecte / ".versions" / "x" / "vell.md").write_bytes("à\r\n".encode())
        (self.projecte / "buida").mkdir()
        esperat = {p.relative_to(self.projecte).as_posix(): p.read_bytes()
                   for p in self.projecte.rglob("*") if p.is_file()}
        copia, z = self.zip()
        self.assertEqual(copia.nom, "la-meva-novella-20261228-0905.zip")
        self.assertEqual({n.split("/", 1)[1]: z.read(n) for n in z.namelist() if not n.endswith("/")}, esperat)
        self.assertIn("fabula-lorem/buida/", z.namelist())
        self.assertEqual((copia.omesos, copia.mida), ([], len(copia.dades)))
        self.assertEqual({p.relative_to(self.projecte).as_posix(): p.read_bytes()
                          for p in self.projecte.rglob("*") if p.is_file()}, esperat)
        self.assertEqual([p.name for p in self.tmp.iterdir()], ["fabula-lorem"])

    def test_sense_historia_nomes_treu_les_de_l_arrel(self):
        for c in (".versions", ".paperera", "notes/.versions"):
            (self.projecte / c).mkdir(parents=True, exist_ok=True)
            (self.projecte / c / "a.md").write_text("a", encoding="utf-8")
        noms = self.zip(historia=False)[1].namelist()
        self.assertFalse([n for n in noms if n.startswith(("fabula-lorem/.versions", "fabula-lorem/.paperera"))])
        self.assertIn("fabula-lorem/notes/.versions/a.md", noms)

    def test_una_data_d_abans_del_1980(self):
        os.utime(self.projecte / "projecte.md", (0, 0))
        self.assertIn("fabula-lorem/projecte.md", self.zip()[1].namelist())

    @unittest.skipIf(sys.platform == "win32", "cal poder fer enllaços simbòlics")
    def test_els_enllacos_a_carpetes_i_els_trencats_es_diuen(self):
        fora = self.tmp / "fora"
        fora.mkdir()
        (fora / "nota.md").write_text("de fora", encoding="utf-8")
        (self.projecte / "vault").symlink_to(fora)
        (self.projecte / "trencat.md").symlink_to(fora / "no-hi-es.md")
        (self.projecte / "bo.md").symlink_to(fora / "nota.md")
        copia, z = self.zip()
        self.assertEqual(sorted(copia.omesos), ["trencat.md", "vault/"])
        self.assertEqual(z.read("fabula-lorem/bo.md"), b"de fora")

    def test_un_fitxer_que_no_es_pot_llegir_fa_fallar_la_copia(self):
        with mock.patch.object(zipfile.ZipFile, "write", side_effect=PermissionError("no")):
            with self.assertRaises(PermissionError):
                self.zip()

    def test_una_carpeta_que_no_es_cap_projecte(self):
        with self.assertRaises(ValueError):
            cc.escriu_zip(self.tmp, self.tmp / "x.zip")

    def test_si_no_hi_cap_no_es_carrega(self):
        with mock.patch.object(cc, "MIDA_MAXIMA", 2100):
            c = cc.fes_copia(self.projecte, "x", self.tmp)
            self.assertFalse(cc.hi_cap(c))
        self.assertEqual(c.dades, b"")
        self.assertGreater(c.mida, 0)


class Correu(unittest.TestCase):
    def missatge(self, **k):
        return cc.missatge(COMPTE, "Títol\nñ", cc.Copia("x.zip", 3, b"abc", k.pop("omesos", [])), **k)

    def envia(self, servidor, compte=COMPTE, contrasenya="clau"):
        with mock.patch.object(smtplib, "SMTP_SSL", servidor), mock.patch.object(smtplib, "SMTP", servidor):
            cc.envia(compte, contrasenya, self.missatge())

    def error(self, falla, en="send_message"):
        with self.assertRaises(cc.ErrorCorreu) as e:
            self.envia(ServidorFals(falla, en))
        return e.exception

    def test_missatge(self):
        m = message_from_bytes(self.missatge(historia=False, omesos=["vault/"],
                                             moment=datetime(2026, 12, 28, 9, 5)).as_bytes(), policy=policy.default)
        self.assertEqual((m["To"], m["From"]), ("copia@exemple.cat", "jo@exemple.cat"))
        self.assertIn("«Títol ñ» (2026-12-28 09:05)", m["Subject"])
        self.assertTrue(m["Message-ID"].endswith("@exemple.cat>"))
        self.assertNotIn(socket.gethostname(), m["Message-ID"])
        cos = m.get_body().get_content()
        self.assertIn("- vault/", cos)
        self.assertIn("paperera", cos)
        adjunt, = m.iter_attachments()
        self.assertEqual((adjunt.get_filename(), adjunt.get_content()), ("x.zip", b"abc"))

    def test_la_mida_calculada_es_la_del_missatge(self):
        dades = os.urandom(300_000)
        real = len(cc.missatge(COMPTE, "x", cc.Copia("x.zip", len(dades), dades)).as_bytes(
            policy=policy.SMTP))
        self.assertLess(abs(cc.mida_missatge(len(dades)) - real), 3000)

    def test_envia_amb_tls_i_amb_starttls(self):
        s = ServidorFals()
        self.envia(s)
        self.assertEqual(s.noms(), ["connecta", "login", "send_message", "quit"])
        self.assertEqual(s.crides[1], ("login", "jo@exemple.cat", "clau"))
        self.assertEqual(s.crides[0][2]["context"].verify_mode, ssl.CERT_REQUIRED)
        s = ServidorFals()
        self.envia(s, cc.Compte("a@b.cat", "jo@b.cat", "smtp.b.cat", 587, cc.STARTTLS, "usuari"))
        self.assertEqual(s.noms(), ["connecta", "starttls", "login", "send_message", "quit"])
        self.assertEqual(s.crides[2], ("login", "usuari", "clau"))

    def test_sense_starttls_no_s_envia_la_contrasenya(self):
        s = ServidorFals(smtplib.SMTPNotSupportedError("no"), "starttls")
        with self.assertRaises(cc.ErrorCorreu):
            self.envia(s, cc.Compte("a@b.cat", "jo@b.cat", "smtp.b.cat", 587, cc.STARTTLS))
        self.assertNotIn("login", s.noms())

    def test_errors(self):
        e = self.error(smtplib.SMTPAuthenticationError(535, b"5.7.8 no"), "login")
        self.assertTrue(e.credencials)
        self.assertIn("535 5.7.8 no", str(e))
        self.assertTrue(self.error(UnicodeEncodeError("ascii", "ñ", 0, 1, "x"), "login").credencials)
        self.assertIn("massa gran", str(self.error(smtplib.SMTPSenderRefused(552, b"big", "a"))))
        self.assertIn("copia@exemple.cat", str(self.error(smtplib.SMTPRecipientsRefused({"a": (550, b"no")}))))
        for falla in (socket.gaierror(), TimeoutError("x"), smtplib.SMTPServerDisconnected("x"),
                      smtplib.SMTPDataError(554, b"x")):
            self.assertFalse(self.error(falla).credencials)

    def test_un_error_en_acomiadar_se_no_compta(self):
        self.envia(ServidorFals(smtplib.SMTPServerDisconnected("x"), "quit"))

    def test_la_contrasenya_d_aplicacio_de_google_va_sense_espais(self):
        s = ServidorFals()
        self.envia(s, cc.Compte("a@gmail.com", "jo@gmail.com", "smtp.gmail.com", 465), "abcd efgh\u00a0ijkl")
        self.assertEqual(s.crides[1][2], "abcdefghijkl")
        s = ServidorFals()
        self.envia(s, contrasenya="amb espai")
        self.assertEqual(s.crides[1][2], "amb espai")

    def test_compte_complet(self):
        self.assertTrue(COMPTE.complet())
        for canvi in ({"destinatari": "copia"}, {"remitent": ""}, {"servidor": ""}, {"servidor": "smtp x"},
                      {"port": 0}, {"seguretat": "cap"}, {"destinatari": "a@b.cat, c@d.cat"},
                      {"destinatari": "a@b.cat\nBcc: x@y.cat"}):
            self.assertFalse(cc.Compte(**{**COMPTE.__dict__, **canvi}).complet(), canvi)

    def test_servidor_de(self):
        self.assertEqual(cc.servidor_de("Jo@Gmail.com"), ("smtp.gmail.com", 465, cc.TLS))
        self.assertIsNone(cc.servidor_de("jo@exemple.cat"))


if __name__ == "__main__":
    unittest.main()
