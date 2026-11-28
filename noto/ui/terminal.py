"""Obrir un terminal a una carpeta (botó dret de l'arbre → *Obre un terminal aquí*).

No hi ha una manera estàndard de fer-ho: es proven, per ordre, els terminals que és més
probable que hi hagi a cada escriptori, i el primer que arrenca guanya. La carpeta es passa
com a carpeta de treball del procés i, als terminals que en fan cas, també amb la seva opció
(alguns obren una finestra en un procés que ja corria i no hereten la carpeta).

Dins d'un Flatpak, el terminal és el de l'ordinador: s'hi arriba amb `flatpak-spawn --host`,
que només funciona si el paquet té permís per parlar amb `org.freedesktop.Flatpak`."""

from __future__ import annotations

import os
import shlex
import shutil
import sys
from pathlib import Path
from typing import Callable

Ordre = tuple[str, list[str]]

# (programa, opcions abans de la carpeta, si la carpeta va enganxada a l'última opció)
_LINUX = {
    "konsole": (["--workdir"], False),
    "ptyxis": (["--new-window", "--working-directory"], False),
    "kgx": (["--working-directory"], False),
    "gnome-terminal": (["--working-directory="], True),
    "xfce4-terminal": (["--working-directory"], False),
    "mate-terminal": (["--working-directory"], False),
    "lxterminal": (["--working-directory"], False),
    "tilix": (["--working-directory"], False),
    "terminator": (["--working-directory"], False),
    "alacritty": (["--working-directory"], False),
    "kitty": (["--directory"], False),
    "wezterm": (["start", "--cwd"], False),
    "foot": (["--working-directory"], False),
    "xdg-terminal-exec": ([], False),
    "x-terminal-emulator": ([], False),
    "qterminal": (["-w"], False),
    "xterm": ([], False),
}

_PER_ESCRIPTORI = {
    "kde": ["konsole"],
    "gnome": ["ptyxis", "kgx", "gnome-terminal"],
    "xfce": ["xfce4-terminal"],
    "mate": ["mate-terminal"],
    "lxde": ["lxterminal"],
    "lxqt": ["qterminal"],
}

_ELS_ALTRES = ["xdg-terminal-exec", "x-terminal-emulator", "konsole", "ptyxis", "kgx", "gnome-terminal",
               "xfce4-terminal", "mate-terminal", "tilix", "terminator", "alacritty", "kitty", "wezterm",
               "foot", "xterm"]


INFO_FLATPAK = Path("/.flatpak-info")


def a_flatpak() -> bool:
    return INFO_FLATPAK.exists()


def flatpak_pot_sortir(info: str | None = None) -> bool:
    """Si el Flatpak té permís per obrir programes de l'ordinador (`flatpak-spawn --host`):
    `org.freedesktop.Flatpak=talk` a la política del bus de sessió de `/.flatpak-info`."""
    if info is None:
        try:
            info = INFO_FLATPAK.read_text(encoding="utf-8")
        except OSError:
            return False
    seccio = ""
    for linia in info.splitlines():
        linia = linia.strip()
        if linia.startswith("["):
            seccio = linia
        elif seccio == "[Session Bus Policy]" and linia.replace(" ", "") == "org.freedesktop.Flatpak=talk":
            return True
    return False


def _ordre_linux(nom: str, carpeta: str) -> list[str]:
    opcions, enganxada = _LINUX.get(nom, ([], False))
    if not opcions:
        return [nom]
    if enganxada:
        return [nom, *opcions[:-1], opcions[-1] + carpeta]
    return [nom, *opcions, carpeta]


def _noms_linux(entorn: dict) -> list[str]:
    escriptori = entorn.get("XDG_CURRENT_DESKTOP", "").casefold().split(":")
    primers = [t for e in escriptori for t in _PER_ESCRIPTORI.get(e, [])]
    return list(dict.fromkeys([*primers, *_ELS_ALTRES]))


def ordres(carpeta: Path, sistema: str = sys.platform, entorn: dict | None = None,
           troba: Callable[[str], str | None] = shutil.which, flatpak: bool | None = None,
           pot_sortir: bool | None = None) -> list[Ordre]:
    """Les ordres que es poden provar, per ordre, per obrir un terminal a `carpeta`. Cap, en
    un Flatpak sense permís per sortir-ne."""
    entorn = os.environ if entorn is None else entorn
    flatpak = a_flatpak() if flatpak is None else flatpak
    c = str(carpeta)
    if sistema == "win32":
        # Amb el camí sencer, si es troba: `wt` és un àlies d'aplicació de WindowsApps.
        resultat = [(cami, ["-d", c]) for cami in [troba("wt")] if cami]
        resultat += [(troba("powershell") or "powershell.exe", ["-NoExit"]), (troba("cmd") or "cmd.exe", ["/K"])]
        return resultat
    if sistema == "darwin":
        return [("open", ["-a", "Terminal", c])]
    noms = _noms_linux(entorn)
    if flatpak:
        if not (flatpak_pot_sortir() if pot_sortir is None else pot_sortir):
            return []
        # Al Flatpak no es veu què hi ha a l'ordinador: es prova allà, amb un guió que
        # obre el primer que trobi.
        intents = " || ".join(
            f"{{ command -v {shlex.quote(n)} >/dev/null && exec {shlex.join(_ordre_linux(n, c))}; }}"
            for n in noms)
        return [("flatpak-spawn", ["--host", f"--directory={c}", "sh", "-c", intents])]
    return [(ordre[0], ordre[1:]) for n in noms if troba(n) for ordre in [_ordre_linux(n, c)]]


def _arrenca_windows(programa: str, arguments: list[str], directori: str) -> bool:
    """A Windows, amb una consola nova: Noto empaquetat no en té, i PowerShell o `cmd` llançats
    sense demanar-la podrien arrencar sense finestra. L'entrada i la sortida són les de la
    consola nova: redirigides (a `DEVNULL`), el terminal llegiria el final i es tancaria de
    seguida (provat a Windows 11)."""
    import subprocess
    try:
        subprocess.Popen([programa, *arguments], cwd=directori, close_fds=True,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)  # type: ignore[attr-defined]
    except OSError:
        return False
    return True


def _arrenca_qt(programa: str, arguments: list[str], directori: str) -> bool:
    from PySide6.QtCore import QProcess
    resultat = QProcess.startDetached(programa, arguments, directori)
    return bool(resultat[0] if isinstance(resultat, tuple) else resultat)


def obre(carpeta: Path, arrenca: Callable[[str, list[str], str], bool] | None = None) -> bool:
    """Obre un terminal a `carpeta`. False si no n'ha arrencat cap."""
    if arrenca is None:
        arrenca = _arrenca_windows if sys.platform == "win32" else _arrenca_qt
    return any(arrenca(programa, arguments, str(carpeta)) for programa, arguments in ordres(carpeta))
