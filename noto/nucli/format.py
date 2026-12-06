"""Negreta i cursiva amb el teclat (Ctrl+B, Ctrl+I; `01 - Format.md`, §4 ter).

Sense Qt: rep el text d'una línia i la selecció, i diu quin tros s'ha de canviar. Posar i
treure són la mateixa ordre: si el text ja hi és, entre `**` (o `*`), els treu.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

NEGRETA = "**"
CURSIVA = "*"

_RE_PARAULA = re.compile(r"[\w’'-]+")


@dataclass(frozen=True)
class Canvi:
    """Substitueix `linia[inici:fi]` per `text`; la selecció queda de `sel_inici` a `sel_fi`."""

    inici: int
    fi: int
    text: str
    sel_inici: int
    sel_fi: int


def _estrelles(text: str, enrere: bool) -> int:
    t = text[::-1] if enrere else text
    return len(t) - len(t.lstrip("*"))


def _te(n: int, signe: str) -> bool:
    """Si `n` estrelles a cada costat porten aquest format (`***` porta tots dos)."""
    return n in ((2, 3) if signe == NEGRETA else (1, 3))


def commuta(linia: str, inici: int, fi: int, signe: str) -> Canvi:
    """Posa o treu `signe` al voltant de `linia[inici:fi]`. Sense selecció, la paraula del
    cursor; si no n'hi ha, el parell buit, amb el cursor al mig."""
    n = len(signe)
    if inici == fi:
        paraula = next((m for m in _RE_PARAULA.finditer(linia) if m.start() <= inici <= m.end()), None)
        if paraula is None:
            return Canvi(inici, inici, signe * 2, inici + n, inici + n)
        inici, fi = paraula.span()
    # Els espais dels extrems no van dins de la marca (`** x**` no és negreta).
    while inici < fi and linia[inici].isspace():
        inici += 1
    while fi > inici and linia[fi - 1].isspace():
        fi -= 1
    tros = linia[inici:fi]
    fora = min(_estrelles(linia[:inici], True), _estrelles(linia[fi:], False))
    if _te(fora, signe):
        return Canvi(inici - n, fi + n, tros, inici - n, fi - n)
    dins = min(_estrelles(tros, False), _estrelles(tros, True))
    if len(tros) > 2 * n and _te(dins, signe):
        return Canvi(inici, fi, tros[n:-n], inici, fi - 2 * n)
    return Canvi(inici, fi, signe + tros + signe, inici + n, fi + n)
