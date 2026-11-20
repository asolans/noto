"""Enllaços `[[…]]` i adjunts `![[…]]` (`01 - Format.md`, §6)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .marques import Zones, zones as calcula_zones

_RE_ENLLAC = re.compile(r"(?P<adjunt>!?)\[\[(?P<interior>[^\[\]\n]+?)\]\]")


@dataclass(frozen=True)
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
