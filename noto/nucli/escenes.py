"""Escenes `###` d'un capítol i les seves metadades (`01 - Format.md`, §5)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .marques import Zones, zones as calcula_zones
from .text import contingut, linies

CAMPS = ("pov", "lloc", "data", "personatges", "sinopsi", "estat")

_RE_ESCENA = re.compile(r"^###(?!#)[ \t]+(?P<titol>.*?)(?:[ \t]+#+)?[ \t]*$")
_RE_TITOL = re.compile(r"^ {0,3}#(?!#)[ \t]+(?P<titol>.*?)(?:[ \t]+#+)?[ \t]*$")
_RE_META = re.compile(r"[ \t]*<!--(?P<interior>.*?)-->[ \t]*")
_RE_CAMP = re.compile(r"(?P<clau>[^\W\d][\w-]*)[ \t]*:[ \t]*(?P<valor>.*)")
_RE_DATA = re.compile(r"\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?")


@dataclass
class Escena:
    titol: str
    inici: int  # inici de la línia `###` dins del cos
    fi: int  # inici de l'escena següent o final del cos
    metadades: dict[str, str] | None = None
    meta_inici: int | None = None  # posició de la línia de metadades
    meta_fi: int | None = None

    def text(self, cos: str) -> str:
        return cos[self.inici : self.fi]


@dataclass
class Estructura:
    titol: str | None  # primer `#` (un sol coixinet) fora del codi
    preambul_fi: int  # el preàmbul va de 0 a aquí
    escenes: list[Escena] = field(default_factory=list)


def llegeix_metadades(linia: str) -> dict[str, str] | None:
    """Metadades d'un comentari `<!-- clau: valor; … -->`, o None si no ho és."""
    m = _RE_META.fullmatch(contingut(linia))
    if not m:
        return None
    trossos = [t.strip() for t in m.group("interior").split(";")]
    trossos = [t for t in trossos if t]
    if not trossos:
        return None
    camps: dict[str, str] = {}
    for t in trossos:
        mc = _RE_CAMP.fullmatch(t)
        if not mc:
            return None
        camps[mc.group("clau")] = mc.group("valor").strip()
    return camps


def data_valida(valor: str) -> bool:
    return bool(_RE_DATA.fullmatch(valor.strip()))


def analitza(cos: str, zones: Zones | None = None) -> Estructura:
    zones = zones if zones is not None else calcula_zones(cos)
    titol: str | None = None
    escenes: list[Escena] = []
    ls = linies(cos)
    pos = 0
    for i, l in enumerate(ls):
        if zones.es_codi_de_bloc(pos):
            pos += len(l)
            continue
        c = contingut(l)
        m = _RE_ESCENA.match(c)
        if m:
            if escenes:
                escenes[-1].fi = pos
            escena = Escena(m.group("titol"), pos, len(cos))
            if i + 1 < len(ls):
                meta = llegeix_metadades(ls[i + 1])
                if meta is not None:
                    escena.metadades = meta
                    escena.meta_inici = pos + len(l)
                    escena.meta_fi = escena.meta_inici + len(ls[i + 1])
            escenes.append(escena)
        elif titol is None:
            mt = _RE_TITOL.match(c)
            if mt and mt.group("titol"):
                titol = mt.group("titol")
        pos += len(l)
    preambul_fi = escenes[0].inici if escenes else len(cos)
    return Estructura(titol, preambul_fi, escenes)
