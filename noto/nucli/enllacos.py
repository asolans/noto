"""Enllaços `[[…]]` i adjunts `![[…]]` (`01 - Format.md`, §6)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .marques import Zones, zones as calcula_zones

_RE_ENLLAC = re.compile(r"(?P<adjunt>!?)\[\[(?P<interior>[^\[\]\n]+?)\]\]")


@dataclass(frozen=True, slots=True)
class Enllac:
    desti: str  # pot ser buit: `[[#secció]]` apunta al mateix document
    seccio: str | None  # sense el `#`; un bloc comença amb `^`
    text: str | None  # el que hi ha després de `|`
    adjunt: bool
    inici: int
    fi: int

    @property
    def visible(self) -> str:
        """El text que es veu en llegir."""
        if self.text is not None:
            return self.text
        return self.desti or (self.seccio or "")


def parteix(interior: str) -> tuple[str, str | None, str | None]:
    desti, _, text = interior.partition("|")
    desti, coixinet, seccio = desti.partition("#")
    return desti.strip(), (seccio.strip() if coixinet else None), (text if _ else None)


_RE_PAGINA = re.compile(r"page\s*=\s*(\d+)\s*(?:&.*)?")


def pagina(seccio: str | None) -> int | None:
    """La pàgina d'un PDF que diu `#page=25` (sense el `#`), comptant des de 0 (la primera),
    com l'obre Obsidian; None si la secció no és `page=N` amb N a partir d'1."""
    m = _RE_PAGINA.fullmatch(seccio.strip()) if seccio else None
    if m is None or int(m.group(1)) < 1:
        return None
    return int(m.group(1)) - 1


def troba(cos: str, zones: Zones | None = None) -> list[Enllac]:
    zones = zones if zones is not None else calcula_zones(cos)
    resultat = []
    for m in _RE_ENLLAC.finditer(cos):
        if zones.a(m.start()) is not None:
            continue
        desti, seccio, text = parteix(m.group("interior"))
        resultat.append(
            Enllac(desti, seccio, text, bool(m.group("adjunt")), m.start(), m.end())
        )
    return resultat


def a_la_capcalera(capcalera: str) -> list[Enllac]:
    """Els enllaços del text d'una capçalera YAML, també sense cometes (§2); els de les línies
    de comentari (`# …`), no."""
    if "[[" not in capcalera:
        return []
    resultat, pos = [], 0
    for linia in capcalera.splitlines(keepends=True):
        if "[[" in linia and not linia.lstrip().startswith("#"):
            resultat += [replace(e, inici=pos + e.inici, fi=pos + e.fi) for e in de_la_linia(linia)]
        pos += len(linia)
    return resultat


def a_la_columna(linia: str, columna: int, fins_al_final: bool = True) -> Enllac | None:
    """L'enllaç d'una línia que conté la columna `columna` (amb `fins_al_final`, també si
    és just després del `]]`, on queda el cursor en acabar d'escriure'l), o None.

    No mira les zones (codi, capçalera…): és per al que ja es veu com un enllaç a l'editor,
    que el ressalta de la mateixa manera.
    """
    for m in _RE_ENLLAC.finditer(linia):
        if m.start() <= columna < m.end() + fins_al_final:
            desti, seccio, text = parteix(m.group("interior"))
            return Enllac(desti, seccio, text, bool(m.group("adjunt")), m.start(), m.end())
    return None


def de_la_linia(linia: str) -> list[Enllac]:
    """Tots els enllaços d'una línia, sense mirar les zones (com `a_la_columna`)."""
    resultat = []
    for m in _RE_ENLLAC.finditer(linia):
        desti, seccio, text = parteix(m.group("interior"))
        resultat.append(Enllac(desti, seccio, text, bool(m.group("adjunt")), m.start(), m.end()))
    return resultat
