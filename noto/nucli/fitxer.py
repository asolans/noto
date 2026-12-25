"""Lectura i desat de fitxers de l'usuari (P2, P3).

- Es llegeix en bytes; el BOM es recorda i es torna a escriure.
- El desat és atòmic: temporal a la mateixa carpeta, `fsync`, `os.replace`.
- A Windows, moure o reemplaçar un fitxer falla (`PermissionError`) mentre un
  altre programa el té obert un moment (l'antivirus, l'indexador, OneDrive):
  `reintenta` ho torna a provar durant un segon abans de rendir-se.
- Abans de desar es comprova que el fitxer no ha canviat al disc.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from ..i18n import _
from . import cessio
from .text import detecta_salt

BOM = "﻿"


class ConflicteExtern(Exception):
    """El fitxer del disc no és el que es va llegir: no s'hi escriu."""

    def __init__(self, cami: Path, motiu: str):
        super().__init__(f"{cami}: {motiu}")
        self.cami = cami
        self.motiu = motiu


@dataclass(frozen=True)
class Empremta:
    """Com era el fitxer quan es va llegir o desar."""

    mida: int
    mtime_ns: int
    resum: str

    @classmethod
    def de(cls, dades: bytes, mtime_ns: int) -> "Empremta":
        return cls(len(dades), mtime_ns, hashlib.sha256(dades).hexdigest())


@dataclass
class TextLlegit:
    text: str
    bom: bool
    salt: str
    empremta: Empremta


def llegeix(cami: str | os.PathLike) -> TextLlegit:
    """Llegeix un fitxer UTF-8. Llança `UnicodeDecodeError` si no ho és."""
    with open(cami, "rb") as f:
        dades = f.read()
        mtime = os.fstat(f.fileno()).st_mtime_ns
    text = dades.decode("utf-8")
    bom = text.startswith(BOM)
    if bom:
        text = text[1:]
    return TextLlegit(text, bom, detecta_salt(text), Empremta.de(dades, mtime))


def codifica(text: str, bom: bool = False) -> bytes:
    return ((BOM if bom else "") + text).encode("utf-8")


def llegeix_dades(cami: str | os.PathLike) -> tuple[bytes, Empremta] | None:
    """Els bytes del fitxer tal com és ara al disc i la seva empremta, o `None` si no hi és."""
    try:
        with open(cami, "rb") as f:
            dades = f.read()
            mtime = os.fstat(f.fileno()).st_mtime_ns
    except FileNotFoundError:
        return None
    return dades, Empremta.de(dades, mtime)


def empremta_actual(cami: str | os.PathLike) -> Empremta | None:
    """L'empremta del fitxer tal com és ara al disc, o `None` si no hi és."""
    llegit = llegeix_dades(cami)
    return llegit[1] if llegit else None


def desa(
    cami: str | os.PathLike,
    text: str,
    *,
    empremta: Empremta | None,
    bom: bool = False,
) -> Empremta:
    """Desa `text` a `cami` de manera atòmica i en retorna l'empremta nova.

    `empremta` és la de la lectura. Si és `None`, el fitxer ha de ser nou:
    si ja existeix, no s'hi escriu. Si el contingut del disc no coincideix
    amb l'empremta, tampoc. En tots dos casos es llança `ConflicteExtern`.
    """
    cami = Path(cami)
    cessio.comprova(cami)  # el document cedit a la Pi (§29)
    actual = empremta_actual(cami)
    if empremta is None and actual is not None:
        raise ConflicteExtern(cami, _("ja existeix"))
    if empremta is not None:
        if actual is None:
            raise ConflicteExtern(cami, _("ja no hi és"))
        if actual.resum != empremta.resum:
            raise ConflicteExtern(cami, _("ha canviat al disc des que es va llegir"))

    dades = codifica(text, bom)
    carpeta = cami.parent
    fd, temporal = tempfile.mkstemp(dir=carpeta, prefix=f".{cami.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dades)
            f.flush()
            os.fsync(f.fileno())
        if actual is not None:
            shutil.copymode(cami, temporal)
        else:
            os.chmod(temporal, 0o666 & ~_umask())
        reintenta(os.replace, temporal, cami)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporal)
        raise
    _sincronitza_carpeta(carpeta)
    return Empremta.de(dades, os.stat(cami).st_mtime_ns)


WINDOWS = os.name == "nt"
# Esperes entre intents a Windows: fins a 1 s en total.
ESPERES_WINDOWS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.32)


def reintenta(operacio, *args):
    """Fa `operacio(*args)` (un `os.replace` o `os.rename`). A Windows, si un
    altre programa té el fitxer obert un moment, ho torna a provar."""
    esperes = ESPERES_WINDOWS if WINDOWS else ()
    for espera in esperes:
        try:
            return operacio(*args)
        except PermissionError:
            time.sleep(espera)
    return operacio(*args)


def _umask() -> int:
    actual = os.umask(0o022)
    os.umask(actual)
    return actual


def _sincronitza_carpeta(carpeta: Path) -> None:
    """Fa durador el `rename` (POSIX). A Windows no es pot obrir una carpeta."""
    if os.name != "posix":
        return
    fd = os.open(carpeta, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
