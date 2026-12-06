"""Llistes i cites mentre s'escriu (`01 - Format.md`, §4 ter): continuar-les amb Retorn,
treure la marca amb Retrocés, sagnar amb Tab i normalitzar `1.-` a `1.`.

Sense Qt: reben el text de les línies i diuen què cal fer. L'editor (`Editor._retorn_llista`,
`_treu_marca`, `_sagna` i `_normalitza_llista`) les aplica en un sol pas de desfer, i no les
fa servir dins de la capçalera YAML ni del codi.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Sagnat, marca (vinyeta, o número i `.` o `)`), espais i, si n'hi ha, la casella `[ ]`.
_RE_MARCA = re.compile(r"([ \t]*)(?:([-*+])|(\d{1,9})([.)]))([ \t]+)(\[[ xX]\][ \t]+)?")
# El prefix d'una cita (`> `, `>> `, `> > `…), amb el sagnat.
_RE_CITA = re.compile(r"[ \t]*(?:>[ \t]?)+")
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
    """Què fa Retorn en un element de llista o una línia de cita.

    `acaba`: l'element és buit (només la marca): la línia es torna `linia` (buida, o el
    prefix de la cita si la llista era dins d'una cita) i la llista o la cita s'acaben.
    Si no, `insereix` és el que va al lloc del cursor: el salt i la marca següent."""

    acaba: bool
    insereix: str = ""
    linia: str = ""


def prefix_cita(linia: str) -> str:
    """El prefix de cita de la línia (`> `, `>> `…), o buit."""
    m = _RE_CITA.match(linia)
    return m.group() if m and ">" in m.group() else ""


def retorn(linia: str, posicio: int) -> Retorn | None:
    """Retorn a la `posicio` de `linia`. None si no és un element de llista ni una cita, o si
    el cursor és dins de la marca (aleshores Retorn fa el de sempre)."""
    cita = prefix_cita(linia)
    m = marca(linia[len(cita):])
    llargada = len(cita) + (m.llargada if m else 0)
    if (m is None and not cita) or posicio < llargada:
        return None
    if not linia[llargada:].strip():
        return Retorn(acaba=True, linia=cita if m and cita else "")
    return Retorn(acaba=False, insereix="\n" + cita + (m.seguent() if m else ""))


def treu_marca(linia: str, posicio: int) -> tuple[int, int] | None:
    """Retrocés just després de la marca d'un element o del prefix d'una cita: el tros que
    s'esborra (inici, fi), la marca sencera. None si no s'hi és."""
    cita = prefix_cita(linia)
    m = marca(linia[len(cita):])
    if m is not None and posicio == len(cita) + m.llargada:
        return len(cita), posicio
    if m is None and cita and posicio == len(cita):
        return 0, posicio
    return None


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


def _columna(m: Marca) -> int:
    """On comença el text de l'element: un element de dins s'hi ha d'alinear."""
    return m.llargada - len(m.casella)


def _subarbre(linies: list[str], i: int, sagnat: int) -> int:
    """La primera línia després de `i` que ja no és més sagnada que `sagnat`."""
    j = i + 1
    while j < len(linies) and linies[j].strip() and len(linies[j]) - len(linies[j].lstrip(" \t")) > sagnat:
        j += 1
    return j


def _amb_sagnat(linia: str, sagnat: str) -> str:
    return sagnat + linia.lstrip(" \t")


def sagna(linies: list[str], i: int, enrere: bool = False) -> list[str] | None:
    """Tab (o Maj+Tab, `enrere`) a l'element `i` d'una llista (`linies`, sense línies buides):
    les línies noves, o None si no es pot. L'element es fica dins de l'anterior (alineat amb
    el seu text) o en surt, amb els seus elements de dins; els números es posen al dia."""
    m = marca(linies[i]) if 0 <= i < len(linies) else None
    if m is None:
        return None
    noves = list(linies)
    actual = len(m.sagnat)
    fi = _subarbre(linies, i, actual)
    if not enrere:
        germa = next(((j, mj) for j in range(i - 1, -1, -1)
                      if (mj := marca(linies[j])) is not None and len(mj.sagnat) <= actual), None)
        if germa is None or len(germa[1].sagnat) != actual:
            return None
        nou = " " * _columna(germa[1])
        delta = len(nou) - actual
        # Els de dins de l'anterior, al nivell nou: el número continua el seu.
        anteriors = [mj for j in range(germa[0] + 1, i) if (mj := marca(linies[j])) and mj.sagnat == nou]
        numero = 1
        if anteriors and anteriors[-1].numero is not None and anteriors[-1].signe == m.signe:
            numero = anteriors[-1].numero + 1
        noves[i] = _amb_sagnat(linies[i], nou)
        if m.numero is not None:
            noves[i] = marca(noves[i]).amb_numero(numero) + linies[i][m.llargada:]
        for j in range(i + 1, fi):
            noves[j] = " " * delta + linies[j]
        for j, llargada, nova in renumera(germa[1], linies[fi:]):
            noves[fi + j] = nova + linies[fi + j][llargada:]
        return noves
    if actual == 0:
        return None
    pare = next(((j, mj) for j in range(i - 1, -1, -1)
                 if (mj := marca(linies[j])) is not None and len(mj.sagnat) < actual), None)
    nou = pare[1].sagnat if pare else ""
    delta = actual - len(nou)
    noves[i] = _amb_sagnat(linies[i], nou)
    if m.numero is not None:
        numero = pare[1].numero + 1 if pare and pare[1].numero is not None else m.numero
        noves[i] = marca(noves[i]).amb_numero(numero) + linies[i][m.llargada:]
    for j in range(i + 1, fi):
        noves[j] = linies[j][min(delta, len(linies[j]) - len(linies[j].lstrip(" \t"))):]
    # Els germans que venien després queden dins d'aquest: tornen a començar per 1.
    seguent = marca(linies[fi]) if fi < len(linies) else None
    if seguent is not None and seguent.sagnat == m.sagnat and seguent.numero is not None:
        zero = marca(f"{m.sagnat}0{seguent.signe} ")
        for j, llargada, nova in renumera(zero, linies[fi:]):
            noves[fi + j] = nova + linies[fi + j][llargada:]
    # Al nivell on va a parar, els que el segueixen.
    fi_germans = _subarbre(noves, i, len(nou))
    nova_marca = marca(noves[i])
    if nova_marca.numero is not None:
        for j, llargada, nova in renumera(nova_marca, noves[fi_germans:]):
            noves[fi_germans + j] = nova + noves[fi_germans + j][llargada:]
    return noves
