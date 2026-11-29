import tempfile
import unittest
from pathlib import Path

from noto.ui import gestor_fitxers


class ProvaGestorFitxers(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.carpeta = Path(self._tmp.name) / "amb espais"
        self.carpeta.mkdir()
        self.fitxer = self.carpeta / "Capítol 1.md"
        self.fitxer.write_text("", encoding="utf-8", newline="")
        self.crides = []

    def tearDown(self):
        self._tmp.cleanup()

    def mostra(self, sistema, show_items=False, arrenca=True, obre=True):
        return gestor_fitxers.mostra(
            self.fitxer, sistema=sistema,
            show_items=lambda uri: self.crides.append(("dbus", uri)) or show_items,
            arrenca=lambda ordre: self.crides.append(("arrenca", ordre)) or arrenca,
            obre_carpeta=lambda c: self.crides.append(("obre", c)) or obre)

    def test_linux_amb_el_fitxer_seleccionat(self):
        self.assertTrue(self.mostra("linux", show_items=True))
        self.assertEqual(self.crides, [("dbus", self.fitxer.as_uri())])
        self.assertIn("Cap%C3%ADtol%201.md", self.crides[0][1])

    def test_linux_sense_el_servei_obre_la_carpeta(self):
        self.assertTrue(self.mostra("linux", show_items=False))
        self.assertEqual(self.crides[-1], ("obre", self.carpeta))

    def test_windows(self):
        self.assertTrue(self.mostra("win32"))
        self.assertEqual(self.crides, [("arrenca", f'explorer /select,"{self.fitxer}"')])

    def test_macos(self):
        self.assertTrue(self.mostra("darwin"))
        self.assertEqual(self.crides, [("arrenca", ["open", "-R", str(self.fitxer)])])

    def test_si_no_se_n_obre_cap(self):
        self.assertFalse(self.mostra("win32", arrenca=False, obre=False))
        self.assertEqual(self.crides[-1], ("obre", self.carpeta))


if __name__ == "__main__":
    unittest.main()
