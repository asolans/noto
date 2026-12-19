"""Retall a la nota: una zona d'un PDF o d'una imatge del panell, desada com a imatge a la
carpeta `Imatges/` del vault i enllaçada a la nota oberta (`01 - Format.md`, §19).

Sense interfície: el nom del fitxer, el format i el que s'escriu a la nota.

    ![[Imatges/article_3.png]]
    — [[Fonts/Article.pdf#page=12|Article, p. 12]]

El nom és el títol del document simplificat (sense accents, espais ni signes, en minúscules)
i el número següent als que ja hi ha amb aquest nom, de qualsevol format.
"""

from __future__ import annotations

import re
from pathlib import Path

from .noms import sense_accents

CARPETA = "Imatges"
LLARGADA_NOM = 40  # el nom simplificat, com a molt
# Un PNG que no passa d'aquest múltiple del JPG és una zona de text, línies o colors plans
# (on el JPG deixaria taques); si el PNG és més gran, és una foto i va en JPG.
PNG_FINS_A = 2.0
QUALITAT_JPG = 90
PPP = 200  # la resolució del retall d'un PDF, sigui quin sigui el zoom del panell


def nom_base(titol: str) -> str:
    """`Article: no sé què (2024)` → `articlenoseque2024`: només `a-z` i `0-9`."""
    ascii_ = sense_accents(titol).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", ascii_)[:LLARGADA_NOM] or "imatge"


def carpeta(arrel: Path) -> Path:
    """La carpeta d'imatges del vault d'`arrel`: la que ja hi ha (sense distingir majúscules)
    o `Imatges`, encara que no existeixi."""
    if arrel.is_dir():
        for p in arrel.iterdir():
            if p.is_dir() and p.name.casefold() == CARPETA.casefold():
                return p
    return arrel / CARPETA


def seguent(carpeta: Path, base: str) -> int:
    """El número del retall nou: un més que el més alt de `base_<n>.*` que hi ha (1, si cap)."""
    patro = re.compile(rf"{re.escape(base)}_(\d+)\.[^.]+", re.IGNORECASE)
    numeros = [int(m.group(1)) for p in carpeta.iterdir() if (m := patro.fullmatch(p.name))] \
        if carpeta.is_dir() else []
    return max(numeros, default=0) + 1


def nom_fitxer(carpeta: Path, titol: str, extensio: str) -> Path:
    base = nom_base(titol)
    return carpeta / f"{base}_{seguent(carpeta, base)}.{extensio}"


def tria_format(mida_png: int, mida_jpg: int) -> str:
    """`png` o `jpg`, segons el que pesa la zona en cada format (vegeu `PNG_FINS_A`)."""
    return "png" if mida_png <= PNG_FINS_A * mida_jpg else "jpg"


def bloc(imatge: str, ref: str) -> str:
    """El que va a la nota: la imatge (`[[…]]`, sense el `!`) i, a sota, la referència."""
    return f"!{imatge}\n— {ref}"
