"""Obrir un terminal a una carpeta (botó dret de l'arbre)."""

import unittest
from pathlib import PurePosixPath

try:
    from noto.ui import terminal
except ImportError:  # pragma: no cover
    terminal = None


@unittest.skipIf(terminal is None, "noto.ui no s'importa")
class Terminal(unittest.TestCase):
    carpeta = PurePosixPath("/una carpeta/amb espais")  # amb `/` també a Windows

    def ordres(self, hi_ha=(), **opcions):
        return terminal.ordres(self.carpeta, troba=lambda n: f"/usr/bin/{n}" if n in hi_ha else None, **opcions)

    def test_gnome_i_kde_primer_el_de_l_escriptori(self):
        hi_ha = ("konsole", "kgx", "gnome-terminal", "xterm")
        gnome = self.ordres(hi_ha, sistema="linux", entorn={"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}, flatpak=False)
        self.assertEqual(gnome[0], ("kgx", ["--working-directory", str(self.carpeta)]))
        self.assertEqual(gnome[1], ("gnome-terminal", [f"--working-directory={self.carpeta}"]))
        kde = self.ordres(hi_ha, sistema="linux", entorn={"XDG_CURRENT_DESKTOP": "KDE"}, flatpak=False)
        self.assertEqual(kde[0], ("konsole", ["--workdir", str(self.carpeta)]))
        self.assertEqual(kde[-1], ("xterm", []))  # la carpeta, com a carpeta de treball
        self.assertEqual(self.ordres((), sistema="linux", entorn={}, flatpak=False), [])

    def test_flatpak(self):
        self.assertEqual(self.ordres(sistema="linux", entorn={}, flatpak=True, pot_sortir=False), [])
        [(programa, arguments)] = self.ordres(sistema="linux", entorn={"XDG_CURRENT_DESKTOP": "GNOME"},
                                              flatpak=True, pot_sortir=True)
        self.assertEqual(programa, "flatpak-spawn")
        self.assertEqual(arguments[:4], ["--host", f"--directory={self.carpeta}", "sh", "-c"])
        self.assertTrue(arguments[4].startswith("{ command -v ptyxis"))  # el de l'escriptori, primer
        self.assertIn("exec kgx --working-directory '/una carpeta/amb espais'", arguments[4])

    def test_el_permis_del_flatpak(self):
        self.assertTrue(terminal.flatpak_pot_sortir(
            "[Application]\nname=x\n\n[Session Bus Policy]\norg.freedesktop.Flatpak=talk\n"))
        self.assertFalse(terminal.flatpak_pot_sortir("[Application]\nname=x\n"))
        self.assertFalse(terminal.flatpak_pot_sortir(
            "[System Bus Policy]\norg.freedesktop.Flatpak=talk\n"))

    def test_windows_i_mac(self):
        self.assertEqual(self.ordres(("wt",), sistema="win32")[0], ("/usr/bin/wt", ["-d", str(self.carpeta)]))
        self.assertEqual([p for p, _a in self.ordres((), sistema="win32")], ["powershell.exe", "cmd.exe"])
        self.assertEqual(self.ordres(("powershell",), sistema="win32")[0], ("/usr/bin/powershell", ["-NoExit"]))
        self.assertEqual(self.ordres(sistema="darwin"), [("open", ["-a", "Terminal", str(self.carpeta)])])

    def test_obre_prova_fins_que_un_arrenca(self):
        provats = []
        original = terminal.ordres
        terminal.ordres = lambda carpeta: [("a", ["1"]), ("b", []), ("c", [])]
        try:
            self.assertTrue(terminal.obre(self.carpeta, lambda p, a, d: provats.append((p, a, d)) or p == "b"))
            self.assertEqual(provats, [("a", ["1"], str(self.carpeta)), ("b", [], str(self.carpeta))])
            self.assertFalse(terminal.obre(self.carpeta, lambda p, a, d: False))
        finally:
            terminal.ordres = original


@unittest.skipIf(terminal is None or not hasattr(__import__("subprocess"), "CREATE_NEW_CONSOLE"),
                 "només a Windows")
class TerminalAWindows(unittest.TestCase):
    def test_arrenca_amb_una_consola_nova(self):
        import subprocess
        import tempfile
        rebut = {}
        original = subprocess.Popen
        subprocess.Popen = lambda ordre, **opcions: rebut.update(ordre=ordre, **opcions)
        try:
            with tempfile.TemporaryDirectory() as carpeta:
                self.assertTrue(terminal._arrenca_windows("cmd.exe", ["/K"], carpeta))
        finally:
            subprocess.Popen = original
        self.assertEqual(rebut["ordre"], ["cmd.exe", "/K"])
        self.assertTrue(rebut["creationflags"] & subprocess.CREATE_NEW_CONSOLE)
        # Amb l'entrada redirigida, PowerShell i cmd es tanquen tot just obrir-se.
        self.assertFalse({"stdin", "stdout", "stderr"} & rebut.keys())
