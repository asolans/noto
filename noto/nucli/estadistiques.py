"""Estadístiques del projecte: el diari d'escriptura i el manuscrit (`01 - Format.md`, §18).

Només llegeix: el diari és `.fabula/diari.csv` (§9) i el manuscrit, el model.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .projecte import DiaDiari, Projecte

SENSE_ESTAT = ""


@dataclass(frozen=True)
class Dia:
    data: date
    paraules: int  # les del dia (poden ser negatives, si se n'han tret)
    apuntat: bool  # si és al diari (un dia sense línia val 0)


@dataclass(frozen=True)
class ResumDiari:
    dies_escrits: int  # amb paraules de més
    total: int  # la suma del que diu el diari
    mitjana: int  # per dia escrit
    millor: Dia | None
    ratxa: int  # dies seguits amb paraules de més, fins avui o ahir
    darrers_7: int
    darrers_30: int


@dataclass(frozen=True)
class FilaCapitol:
    titol: str
    estat: str  # SENSE_ESTAT si no en té
    estat_conegut: bool
    paraules: int
    objectiu: int | None


@dataclass(frozen=True)
class FilaEstat:
    estat: str
    conegut: bool  # és a la llista del projecte
    capitols: int
    paraules: int


def _data(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def dies(diari: list[DiaDiari], fins: date | None = None, quants: int | None = None) -> list[Dia]:
    """Un dia per data, en ordre, des del primer del diari (o els `quants` darrers) fins a
    `fins` (per defecte, avui); els dies sense línia hi són amb 0 paraules. Si una data
    hi surt dues vegades, se sumen."""
    per_data: dict[date, int] = {}
    for d in diari:
        if (dt := _data(d.data)) is not None:
            per_data[dt] = per_data.get(dt, 0) + d.paraules
    fins = fins or date.today()
    if per_data:
        fins = max(fins, max(per_data))
    if quants is not None:
        inici = fins - timedelta(days=quants - 1)
    elif per_data:
        inici = min(per_data)
    else:
        return []
    resultat = []
    dia = inici
    while dia <= fins:
        resultat.append(Dia(dia, per_data.get(dia, 0), dia in per_data))
        dia += timedelta(days=1)
    return resultat


def resum(diari: list[DiaDiari], avui: date | None = None) -> ResumDiari:
    avui = avui or date.today()
    tots = dies(diari, avui)
    escrits = [d for d in tots if d.paraules > 0]
    total = sum(d.paraules for d in tots)
    millor = max(escrits, key=lambda d: d.paraules, default=None)
    ratxa = 0
    per_data = {d.data: d.paraules for d in tots}
    dia = avui if per_data.get(avui, 0) > 0 else avui - timedelta(days=1)  # avui encara pot venir
    while per_data.get(dia, 0) > 0:
        ratxa += 1
        dia -= timedelta(days=1)

    def darrers(n: int) -> int:
        return sum(p for dt, p in per_data.items() if avui - timedelta(days=n - 1) <= dt <= avui)

    return ResumDiari(
        dies_escrits=len(escrits),
        total=total,
        mitjana=round(sum(d.paraules for d in escrits) / len(escrits)) if escrits else 0,
        millor=millor,
        ratxa=ratxa,
        darrers_7=darrers(7),
        darrers_30=darrers(30),
    )


def capitols(projecte: Projecte) -> list[FilaCapitol]:
    files = []
    for c in projecte.capitols:
        try:
            objectiu = int(c.capcalera.text_de("objectiu") or "") or None
        except ValueError:
            objectiu = None
        estat = c.estat or SENSE_ESTAT
        files.append(FilaCapitol(c.titol, estat, projecte.estat_conegut(c.estat), c.paraules, objectiu))
    return files


def estats(projecte: Projecte) -> list[FilaEstat]:
    """Capítols i paraules per estat: primer els de la llista del projecte, en el seu ordre
    (també els que no fa servir cap capítol), després els desconeguts i al final els
    capítols sense estat."""
    files = capitols(projecte)
    resultat = []
    for e in projecte.estats:
        del_estat = [f for f in files if f.estat == e]
        resultat.append(FilaEstat(e, True, len(del_estat), sum(f.paraules for f in del_estat)))
    coneguts = set(projecte.estats)
    altres = sorted({f.estat for f in files if f.estat not in coneguts and f.estat != SENSE_ESTAT})
    for e in altres + ([SENSE_ESTAT] if any(f.estat == SENSE_ESTAT for f in files) else []):
        del_estat = [f for f in files if f.estat == e]
        resultat.append(FilaEstat(e, False, len(del_estat), sum(f.paraules for f in del_estat)))
    return resultat
