"""Mostrar un fitxer al gestor de fitxers (botó dret de l'arbre → *Mostra al gestor de fitxers*).

El gestor s'obre a la carpeta on és el fitxer, amb el fitxer seleccionat, si l'escriptori ho
sap fer:

- Linux: `org.freedesktop.FileManager1.ShowItems` pel bus de sessió (Nautilus, Dolphin, Nemo,
  Caja, Thunar…). Al Flatpak cal `--talk-name=org.freedesktop.FileManager1`.
- Windows: `explorer /select,"…"`.
- macOS: `open -R`.

Si no es pot, s'obre la carpeta amb el programa que hi té associat el sistema, sense
seleccionar-hi res."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

SERVEI = "org.freedesktop.FileManager1"
CAMI_DBUS = "/org/freedesktop/FileManager1"


def _show_items(uri: str) -> bool:
    try:
        from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
    except ImportError:
        return False
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    interficie = QDBusInterface(SERVEI, CAMI_DBUS, SERVEI, bus)
    interficie.setTimeout(5000)
    resposta = interficie.call("ShowItems", [uri], "")
    return resposta.type() != QDBusMessage.MessageType.ErrorMessage


def _arrenca(ordre: str | list[str]) -> bool:
    import subprocess
    try:
        subprocess.Popen(ordre, close_fds=True)
    except OSError:
        return False
    return True


def _obre_carpeta(carpeta: Path) -> bool:
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(carpeta)))


def mostra(cami: Path, sistema: str = sys.platform, show_items: Callable[[str], bool] | None = None,
           arrenca: Callable[[str | list[str]], bool] | None = None,
           obre_carpeta: Callable[[Path], bool] | None = None) -> bool:
    """Obre el gestor de fitxers a la carpeta de `cami`, amb `cami` seleccionat (un fitxer o
    una carpeta). False si no s'ha pogut obrir de cap manera."""
    show_items = show_items or _show_items
    arrenca = arrenca or _arrenca
    obre_carpeta = obre_carpeta or _obre_carpeta
    cami = Path(cami)
    if sistema == "win32":
        # Amb cometes només al camí: tot l'argument entre cometes, explorer no el reconeix.
        # Un camí de Windows no pot portar cometes. explorer torna 1 encara que vagi bé.
        if arrenca(f'explorer /select,"{cami}"'):
            return True
    elif sistema == "darwin":
        if arrenca(["open", "-R", str(cami)]):
            return True
    elif show_items(cami.absolute().as_uri()):
        return True
    return obre_carpeta(cami.parent if cami.parent.is_dir() else cami)
