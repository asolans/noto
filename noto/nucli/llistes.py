"""Llistes mentre s'escriu (`01 - Format.md`, §4 ter): continuar-les amb Retorn i normalitzar la marca.

Sense Qt: reben el text d'una línia i diuen què cal fer. L'editor (`Editor._retorn` i
`Editor._normalitza_llista`) les aplica en un sol pas de desfer, i no les fa servir dins
de la capçalera YAML ni del codi.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Sagnat, marca (vinyeta, o número i `.` o `)`), espais i, si n'hi ha, la casella `[ ]`.
_RE_MARCA = re.compile(r"([ \t]*)(?:([-*+])|(\d{1,9})([.)]))([ \t]+)(\[[ xX]\][ \t]+)?")
# `1.-` i `1-` a l'inici de la línia, just després d'escriure l'espai (no són llistes de Markdown).
_RE_A_NORMALITZAR = re.compile(r"([ \t]*)(\d{1,9})(?:\.-|-) $")


@dataclass(frozen=True)
class Marca:
    """La marca d'un element de llista: `sagnat` + marca + `espai` (+ casella)."""

    sagnat: str
    vinyeta: str  # `-`, `*` o `+`; buit si és numerada
    numero: int | None
    signe: str  # `.` o `)` si és numerada
    espai: str
    casella: str  # `[ ] `, `[x] `… o buit
    llargada: int  # caràcters de la marca, del principi de la línia fins al text

    def seguent(self) -> str:
        """La marca de l'element que ve després: el número següent i la casella per fer."""
        marca = self.vinyeta if self.numero is None else f"{self.numero + 1}{self.signe}"
        casella = "[ ]" + self.casella[3:] if self.casella else ""
        return f"{self.sagnat}{marca}{self.espai}{casella}"

    def amb_numero(self, numero: int) -> str:
        return f"{self.sagnat}{numero}{self.signe}{self.espai}{self.casella}"


def marca(linia: str) -> Marca | None:
    m = _RE_MARCA.match(linia)
    if m is None:
        return None
    sagnat, vinyeta, numero, signe, espai, casella = m.groups()
    return Marca(sagnat, vinyeta or "", int(numero) if numero else None, signe or "", espai,
                 casella or "", m.end())


@dataclass(frozen=True)
class Retorn:
    """Què fa Retorn en un element de llista.

    `acaba`: l'element és buit (només la marca); es treu la marca i la llista s'acaba.
    Si no, `insereix` és el que va al lloc del cursor: el salt i la marca següent."""

    acaba: bool
    insereix: str = ""


def retorn(linia: str, posicio: int) -> Retorn | None:
    """Retorn a la `posicio` de `linia`. None si no és un element de llista o el cursor és
    dins de la marca (aleshores Retorn fa el de sempre)."""
    m = marca(linia)
    if m is None or posicio < m.llargada:
        return None
    if not linia[m.llargada:].strip():
        return Retorn(acaba=True)
    return Retorn(acaba=False, insereix="\n" + m.seguent())


def renumera(anterior: Marca, linies: list[str]) -> list[tuple[int, int, str]]:
    """Els elements numerats que segueixen `anterior` (mateix sagnat i mateix signe) amb el
    número que els toca: (índex dins de `linies`, llargada de la marca vella, marca nova).
    Les línies més sagnades (un element de dins, la continuació d'un element) no la tallen;
    s'atura a la primera que ja té el número bo o que no és de la llista."""
    if anterior.numero is None:
        return []
    canvis, numero = [], anterior.numero
    for i, linia in enumerate(linies):
        m = marca(linia)
        if m is not None and m.sagnat == anterior.sagnat:
            if m.numero is None or m.signe != anterior.signe:
                break
            numero += 1
            if m.numero == numero:
                break
            canvis.append((i, m.llargada, m.amb_numero(numero)))
        elif linia.strip() and len(linia) - len(linia.lstrip(" \t")) > len(anterior.sagnat):
            continue  # dins de l'element anterior
        else:
            break
    return canvis


@dataclass(frozen=True)
class Normalitzacio:
    """Substitueix els `llargada` darrers caràcters de la línia per `text`."""

    llargada: int
    text: str


def normalitza(linia: str) -> Normalitzacio | None:
    """`1.- ` i `1- ` a l'inici de la línia es tornen `1. `, una llista de Markdown, just
    després d'escriure l'espai. `linia` és el text fins al cursor."""
    m = _RE_A_NORMALITZAR.fullmatch(linia)
    if m is None:
        return None
    sagnat, numero = m.groups()
    return Normalitzacio(len(linia) - len(sagnat), f"{numero}. ")
