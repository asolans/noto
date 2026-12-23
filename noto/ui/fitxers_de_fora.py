"""Quins fitxers porta un arrossegament que ve d'un altre programa (`01 - Format.md`, §19).

Normalment són les adreces `file:` de `text/uri-list`. Al Flatpak, però, Qt no llegeix aquestes
adreces: demana els fitxers al portal d'arrossegament de l'escriptori (`FileTransfer`) amb la clau
que dona l'altre programa. GTK (el Nautilus) l'envia acabada amb un caràcter nul, Qt no el treu
(vist amb la 6.12), el portal no la reconeix i Qt torna la clau com si fos una adreça. Per això,
si no hi ha cap adreça local, Noto demana els fitxers al portal amb la clau neta i, si no pot
(o el portal en dona uns que no es poden obrir), mira els camins de `text/plain`, on GTK també els posa.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

MIME_PORTAL = "application/vnd.portal.filetransfer"
SERVEI = "org.freedesktop.portal.Documents"
CAMI_DBUS = "/org/freedesktop/portal/documents"
INTERFICIE = "org.freedesktop.portal.FileTransfer"
ESPERA_MS = 3000


def _dades(mime, format_: str) -> str:
    return bytes(mime.data(format_).data()).rstrip(b"\0").decode("utf-8", "replace")


def _locals(mime) -> list[Path]:
    if not mime.hasUrls():
        return []
    return [Path(u.toLocalFile()) for u in mime.urls() if u.isLocalFile() and u.toLocalFile()]


def en_porta(mime) -> bool:
    """Si porta fitxers. Es demana a cada moviment del cursor: no pregunta res al portal."""
    return mime.hasFormat(MIME_PORTAL) or bool(_locals(mime))


def _del_portal(clau: str) -> list[str]:
    try:
        from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
    except ImportError:
        return []
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return []
    missatge = QDBusMessage.createMethodCall(SERVEI, CAMI_DBUS, INTERFICIE, "RetrieveFiles")
    missatge.setArguments([clau, {}])
    resposta = bus.call(missatge, QDBus.CallMode.Block, ESPERA_MS)
    if resposta.type() != QDBusMessage.MessageType.ReplyMessage or not resposta.arguments():
        return []
    return [str(c) for c in resposta.arguments()[0]]


def _del_text(mime) -> list[Path]:
    """Els camins de `text/plain`, un per línia, només si tots ho són i existeixen."""
    camins = [Path(linia) for linia in _dades(mime, "text/plain").splitlines() if linia]
    return camins if all(c.is_absolute() and os.path.exists(c) for c in camins) else []


def camins(mime, del_portal: Callable[[str], list[str]] | None = None) -> list[Path]:
    """Els fitxers i les carpetes que porta, en deixar-los anar; buit si no es pot saber."""
    if trobats := _locals(mime):
        return trobats
    if not mime.hasFormat(MIME_PORTAL):
        return []
    clau = _dades(mime, MIME_PORTAL)
    trobats = [Path(c) for c in (del_portal or _del_portal)(clau)] if clau else []
    if trobats and all(os.path.exists(c) for c in trobats):
        return trobats
    return _del_text(mime) or trobats  # els que no hi són, perquè se'n pugui dir el nom
