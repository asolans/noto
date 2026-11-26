"""Escenes `###` d'un capítol i les seves metadades (`01 - Format.md`, §5)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .marques import Zones, zones as calcula_zones
from .text import contingut

CAMPS = ("pov", "lloc", "data", "personatges", "sinopsi", "estat")

_RE_ESCENA = re.compile(r"^###(?!#)[ \t]+(?P<titol>.*?)(?:[ \t]+#+)?[ \t]*$")
_RE_TITOL = re.compile(r"^ {0,3}#(?!#)[ \t]+(?P<titol>.*?)(?:[ \t]+#+)?[ \t]*$")
# Les mateixes, per cercar a tot el text d'una vegada (inclouen el salt de línia).
_RE_ESCENA_M = re.compile(r"^###(?!#)[ \t]+(?P<titol>.*?)(?:[ \t]+#+)?[ \t]*\r?(?:\n|\Z)", re.M)
_RE_TITOL_M = re.compile(r"^ {0,3}#(?!#)[ \t]+(?P<titol>.*?)(?:[ \t]+#+)?[ \t]*\r?$", re.M)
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
    titol_lloc: tuple[int, int] | None = None  # on és el text del títol `#` dins del cos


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


def _fi_de_linia(cos: str, inici: int) -> int:
    """Posició just després del salt de línia de la línia que comença a `inici`."""
    fi = cos.find("\n", inici)
    return len(cos) if fi < 0 else fi + 1


def analitza(cos: str, zones: Zones | None = None) -> Estructura:
    zones = zones if zones is not None else calcula_zones(cos)
    titol: str | None = None
    titol_lloc: tuple[int, int] | None = None
    for m in _RE_TITOL_M.finditer(cos):
        if not zones.es_codi_de_bloc(m.start()) and m.group("titol"):
            titol = m.group("titol")
            titol_lloc = m.span("titol")
            break
    escenes: list[Escena] = []
    for m in _RE_ESCENA_M.finditer(cos):
        inici = m.start()
        if zones.es_codi_de_bloc(inici):
            continue
        if escenes:
            escenes[-1].fi = inici
        escena = Escena(m.group("titol"), inici, len(cos))
        seguent = m.end()
        if seguent < len(cos):  # m.end() és just després del salt de línia
            fi_linia = _fi_de_linia(cos, seguent)
            if not cos[seguent:fi_linia].strip() and fi_linia < len(cos):
                # Una sola línia buida entremig és la separació de paràgrafs (com la llegeix
                # Fàbula, amb el buffer de Phileas, que la desa així).
                seguent, fi_linia = fi_linia, _fi_de_linia(cos, fi_linia)
            meta = llegeix_metadades(cos[seguent:fi_linia])
            if meta is not None:
                escena.metadades = meta
                escena.meta_inici = seguent
                escena.meta_fi = fi_linia
        escenes.append(escena)
    preambul_fi = escenes[0].inici if escenes else len(cos)
    return Estructura(titol, preambul_fi, escenes, titol_lloc)
