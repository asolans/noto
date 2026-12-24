"""Estadístiques del projecte: el diari d'escriptura i el manuscrit (`01 - Format.md`, §18).

Només llegeix: el diari és `.fabula/diari.csv` (§9) i el manuscrit, el model.
"""

from __future__ import annotations

from dataclasses import dataclass
import calendar
from datetime import date, timedelta

from ..i18n import _, ngettext
from . import dates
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


@dataclass(frozen=True)
class Previsio:
    """L'objectiu del projecte i la data límit, amb els càlculs de Fàbula (§18)."""

    objectiu: int
    total: int  # les paraules del manuscrit
    falten: int  # 0 si s'ha assolit
    ritme: int  # paraules al dia dels darrers 30 dies (comptant també els dies sense escriure)
    dies_per_acabar: int | None  # al ritme actual; None si no es pot preveure
    final_previst: date | None
    data_limit: date | None
    vencuda: bool  # la data límit ja ha passat
    dies_queden: int | None  # fins a la data límit, avui i el dia límit inclosos
    per_dia: int | None  # paraules al dia que calen per arribar-hi a temps
    avui: int  # paraules d'avui
    toquen_avui: int | None  # les que tocaven avui, amb el total del començament del dia

    @property
    def assolit(self) -> bool:
        return self.falten == 0

    @property
    def a_temps(self) -> bool | None:
        """Si al ritme actual s'arriba a la data límit; None si no es pot dir."""
        if self.data_limit is None or self.vencuda or self.final_previst is None:
            return None
        return self.final_previst <= self.data_limit


def data_limit(text: str | None) -> date | None:
    """`AAAA-MM-DD`; `AAAA-MM`, el darrer dia del mes; `AAAA`, el 31 de desembre (i les altres
    formes de `dates.iso`)."""
    text = dates.iso(text or "") or ""
    try:
        if len(text) == 10:
            return date.fromisoformat(text)
        if len(text) == 7 and text[4] == "-":
            any_, mes = int(text[:4]), int(text[5:])
            return date(any_, mes, calendar.monthrange(any_, mes)[1])
        if len(text) == 4 and text.isdigit():
            return date(int(text), 12, 31)
    except ValueError:
        pass
    return None


def ritme(diari: list[DiaDiari], avui: date | None = None) -> int:
    """Com `diary_stats` de Fàbula: les paraules de més dels darrers 30 dies (avui
    inclòs), dividides per 30 o pels dies des del primer del diari, si són menys."""
    avui = avui or date.today()
    per_data: dict[date, int] = {}
    for d in diari:
        if (dt := _data(d.data)) is not None:
            per_data[dt] = per_data.get(dt, 0) + d.paraules
    if not per_data:
        return 0
    suma = sum(p for dt, p in per_data.items() if 0 <= (avui - dt).days < 30 and p > 0)
    finestra = min(max((avui - min(per_data)).days + 1, 1), 30)
    return suma // finestra


def _amunt(a: int, b: int) -> int:
    return -(-a // b)


def previsio(objectiu: int | None, total: int, limit: str | None, diari: list[DiaDiari],
             avui: date | None = None) -> Previsio | None:
    """None si el projecte no té objectiu."""
    if not objectiu or objectiu <= 0:
        return None
    avui = avui or date.today()
    falten = max(objectiu - total, 0)
    r = ritme(diari, avui)
    if falten == 0:
        dies_per_acabar: int | None = 0
    else:
        dies_per_acabar = _amunt(falten, r) if r > 0 else None
    final = avui + timedelta(days=dies_per_acabar) if dies_per_acabar is not None else None
    limit_d = data_limit(limit)
    vencuda = limit_d is not None and limit_d < avui
    dies_queden = per_dia = toquen = None
    d_avui = sum(d.paraules for d in diari if _data(d.data) == avui)
    if limit_d is not None and not vencuda:
        dies_queden = (limit_d - avui).days + 1
        per_dia = _amunt(falten, dies_queden)
        falten_al_mati = max(objectiu - (total - d_avui), 0)
        toquen = _amunt(falten_al_mati, dies_queden)
    return Previsio(objectiu, total, falten, r, dies_per_acabar, final, limit_d, vencuda,
                    dies_queden, per_dia, d_avui, toquen)


def _n(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def linies_previsio(p: Previsio) -> list[str]:
    """La previsió en frases, per al diàleg i per a `noto resum`."""
    data = lambda d: d.strftime(_("%d/%m/%Y"))  # noqa: E731
    if p.assolit:
        return [_("Objectiu assolit: {} paraules de {}.").format(_n(p.total), _n(p.objectiu))]
    linies = [ngettext("Falta {} paraula per a l'objectiu de {} ({} %).",
                       "Falten {} paraules per a l'objectiu de {} ({} %).", p.falten).format(
        _n(p.falten), _n(p.objectiu), round(100 * p.total / p.objectiu))]
    if p.final_previst is not None:
        linies.append(ngettext(
            "Al ritme dels darrers 30 dies ({} paraules al dia), s'hi arriba el {} (d'aquí a {} dia).",
            "Al ritme dels darrers 30 dies ({} paraules al dia), s'hi arriba el {} (d'aquí a {} dies).",
            p.dies_per_acabar).format(_n(p.ritme), data(p.final_previst), p.dies_per_acabar))
    else:
        linies.append(_("Sense paraules de més els darrers 30 dies, no es pot preveure quan s'hi arriba."))
    if p.vencuda:
        linies.append(_("La data límit ({}) ja ha passat.").format(data(p.data_limit)))
    elif p.data_limit is not None:
        linia = ngettext("Data límit: {}. Queda {} dia, avui inclòs: calen {} paraules al dia.",
                         "Data límit: {}. Queden {} dies, avui inclòs: calen {} paraules al dia.",
                         p.dies_queden).format(data(p.data_limit), p.dies_queden, _n(p.per_dia))
        if p.a_temps is True:
            linia += " " + _("Al ritme actual s'hi arriba a temps.")
        elif p.a_temps is False:
            tard = (p.final_previst - p.data_limit).days
            linia += " " + ngettext("Al ritme actual s'hi arriba {} dia tard.",
                                    "Al ritme actual s'hi arriba {} dies tard.", tard).format(tard)
        linies.append(linia)
        linies.append(_("Avui: {} de les {} paraules que tocaven en començar el dia.").format(
            _n(p.avui), _n(p.toquen_avui)))
    return linies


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
    for e in projecte.estats_per_triar:
        del_estat = [f for f in files if f.estat == e]
        resultat.append(FilaEstat(e, True, len(del_estat), sum(f.paraules for f in del_estat)))
    coneguts = set(projecte.estats_per_triar)
    altres = sorted({f.estat for f in files if f.estat not in coneguts and f.estat != SENSE_ESTAT})
    for e in altres + ([SENSE_ESTAT] if any(f.estat == SENSE_ESTAT for f in files) else []):
        del_estat = [f for f in files if f.estat == e]
        resultat.append(FilaEstat(e, False, len(del_estat), sum(f.paraules for f in del_estat)))
    return resultat
