"""Què ha canviat entre dues versions d'un text (`01 - Format.md`, §9), sense interfície.

Un paràgraf de prosa és una sola línia, i dir que la línia ha canviat no serveix de res:
primer es comparen les línies i, dins de les que no coincideixen, les paraules. Un tros que
s'ha refet del tot es dona sencer, tret i afegit, i no paraula per paraula: les quatre
paraules que hi coincideixen per atzar només farien nosa.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

IGUAL, TRET, AFEGIT = "igual", "tret", "afegit"

# Per sota d'aquesta part de paraules en comú (del costat més curt), és un text nou.
MINIM_COMU = 0.4
# Fins a aquest cost (peces d'un costat per peces de l'altre), un tros es compara d'un sol cop;
# si és més gros, primer es parteix per les seqüències que surten una sola vegada a cada costat.
MAX_COST = 1_000_000
MIDA_ANCORA = 5  # peces: tres paraules i els espais del mig
_RE_LINIES = re.compile(r"[^\n]*\n(?:[^\S\n]*\n)*|[^\n]+")
_RE_PECES = re.compile(r"\w+|\n|[^\S\n]+|[^\w\s]")


@dataclass(frozen=True)
class Tram:
    tipus: str
    text: str


def diferencies(vell: str, nou: str) -> list[Tram]:
    """Els trams, en ordre: els iguals i els trets fan `vell`; els iguals i els afegits, `nou`."""
    # Les línies buides van amb la d'abans: soles, totes són iguals, i aparellarien paràgrafs
    # que no ho són.
    a, b = _RE_LINIES.findall(vell), _RE_LINIES.findall(nou)
    trams: list[Tram] = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            _afegeix(trams, IGUAL, "".join(a[i1:i2]))
        else:
            _tros(trams, "".join(a[i1:i2]), "".join(b[j1:j2]))
    return trams


def canvis(trams: list[Tram]) -> int:
    """Quants llocs han canviat: un tros tret i el que hi ha al seu lloc són un sol canvi."""
    return sum(t.tipus != IGUAL and (i == 0 or trams[i - 1].tipus == IGUAL) for i, t in enumerate(trams))


def _es_buit(text: str) -> bool:
    return not text.strip()


def _afegeix(trams: list[Tram], tipus: str, text: str) -> None:
    if not text:
        return
    if trams and trams[-1].tipus == tipus:
        text = trams.pop().text + text
    trams.append(Tram(tipus, text))


def _tros(trams: list[Tram], vell: str, nou: str) -> None:
    a, b = _RE_PECES.findall(vell), _RE_PECES.findall(nou)
    blocs = _uneix(_blocs(a, b, 0, len(a), 0, len(b)))
    comunes = sum(_paraules(a[i:i + n]) for i, _j, n in blocs)
    if comunes < MINIM_COMU * min(_paraules(a), _paraules(b)):
        blocs = []
    # Un espai igual entre dues paraules canviades és part del mateix canvi.
    blocs = [(i, j, n) for i, j, n in blocs
             if i == 0 or j == 0 or i + n == len(a) or j + n == len(b)
             or "\n" in a[i:i + n] or not _es_buit("".join(a[i:i + n]))]
    i = j = 0
    for i2, j2, n in [*blocs, (len(a), len(b), 0)]:
        _afegeix(trams, TRET, "".join(a[i:i2]))
        _afegeix(trams, AFEGIT, "".join(b[j:j2]))
        _afegeix(trams, IGUAL, "".join(a[i2:i2 + n]))
        i, j = i2 + n, j2 + n


def _blocs(a: list[str], b: list[str], i1: int, i2: int, j1: int, j2: int) -> list[tuple[int, int, int]]:
    """Els trossos iguals de `a[i1:i2]` i `b[j1:j2]`, en ordre: (on a `a`, on a `b`, quantes peces)."""
    if (i2 - i1) * (j2 - j1) <= MAX_COST:
        trobats = SequenceMatcher(None, a[i1:i2], b[j1:j2], autojunk=False).get_matching_blocks()
        return [(i1 + i, j1 + j, n) for i, j, n in trobats if n]
    resultat = []
    for i, j in [*_ancores(a, b, i1, i2, j1, j2), (i2, j2)]:
        # Un tros que encara és massa gros no té res en comú prou llarg: es dona per canviat.
        if (i - i1) * (j - j1) <= MAX_COST:
            resultat += _blocs(a, b, i1, i, j1, j)
        if i < i2:
            resultat.append((i, j, 1))
        i1, j1 = i + 1, j + 1
    return resultat


def _ancores(a: list[str], b: list[str], i1: int, i2: int, j1: int, j2: int) -> list[tuple[int, int]]:
    """Les seqüències que surten un sol cop a cada costat i en el mateix ordre (*patience diff*)."""
    def uniques(peces: list[str], de: int, fins: int) -> dict[tuple[str, ...], int]:
        claus = [tuple(peces[k:k + MIDA_ANCORA]) for k in range(de, fins - MIDA_ANCORA + 1)]
        quants = Counter(claus)
        return {c: de + k for k, c in enumerate(claus) if quants[c] == 1}

    de_b = uniques(b, j1, j2)
    parelles = [(i, de_b[c]) for c, i in uniques(a, i1, i2).items() if c in de_b]
    # La subseqüència creixent més llarga: `cues[k]`, on acaba la millor de llargada k + 1.
    finals: list[int] = []
    cues: list[int] = []
    anterior: list[int] = []
    for n, (_i, j) in enumerate(parelles):
        k = bisect_left(finals, j)
        anterior.append(cues[k - 1] if k else -1)
        finals[k:k + 1], cues[k:k + 1] = [j], [n]
    cadena = []
    n = cues[-1] if cues else -1
    while n >= 0:
        cadena.append(parelles[n])
        n = anterior[n]
    return cadena[::-1]


def _uneix(blocs: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    units: list[tuple[int, int, int]] = []
    for i, j, n in blocs:
        if units and units[-1][0] + units[-1][2] == i and units[-1][1] + units[-1][2] == j:
            i, j, n = units[-1][0], units[-1][1], units.pop()[2] + n
        units.append((i, j, n))
    return units


def _paraules(peces: list[str]) -> int:
    return sum(p[0].isalnum() for p in peces)
