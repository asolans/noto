"""Estadístiques de la història: personatges, llocs i temps (`01 - Format.md`, §18 bis).

Només llegeix el model, i només les metadades (`pov`, `lloc`, `data`, `personatges`),
amb l'herència del capítol (§5). Les unitats són les de la línia temporal (§26): cada
escena i, si un capítol no en té, el capítol.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from . import cronologia
from .noms import normalitza
from .projecte import Capitol, Element, Projecte

PERSONATGES, LLOCS = "personatges", "llocs"
MAX_ELIPSIS = 5


@dataclass(frozen=True)
class Unitat:
    capitol: Capitol
    escena: int | None  # l'índex de l'escena; None, el capítol sense escenes
    ordre: int  # la posició en l'ordre del text (des de 0)
    paraules: int
    pov: str
    lloc: str
    personatges: tuple[str, ...]
    data: str

    @property
    def nom(self) -> str:
        if self.escena is None:
            return self.capitol.titol
        return f"{self.capitol.titol} › {self.capitol.escenes[self.escena].titol}"


@dataclass(frozen=True)
class Fila:
    """Un personatge o un lloc: una fitxa del grup o un nom de les metadades que no en té."""

    nom: str  # el títol de la fitxa o, sense fitxa, el nom com s'escriu la primera vegada
    fitxa: Element | None
    escenes: int  # unitats on surt
    capitols: int
    paraules: int  # de les unitats on surt
    pov: int = 0  # unitats on és el POV (personatges)
    paraules_pov: int = 0
    primer: Unitat | None = None
    darrer: Unitat | None = None
    absencia: int = 0  # unitats seguides sense sortir-hi, entre la primera i la darrera
    qui: tuple[str, ...] = ()  # personatges que hi surten, els que més primer (llocs)


@dataclass(frozen=True)
class Cobertura:
    unitats: int
    pov: int
    lloc: int
    personatges: int
    data: int


@dataclass(frozen=True)
class Elipsi:
    abans: Unitat  # la que porta més lluny, abans del salt
    despres: Unitat
    dies: int  # dies de la història que no s'expliquen


@dataclass(frozen=True)
class Periode:
    nom: str  # `AAAA` o `AAAA-MM`
    escenes: int
    paraules: int


@dataclass(frozen=True)
class Temps:
    datades: int
    no_valides: int
    primera: Unitat | None  # la que comença abans
    darrera: Unitat | None  # la que acaba més tard
    dies: int  # de l'inici de la primera al final de la darrera
    salts: tuple[Unitat, ...]  # salts enrere, en l'ordre del text
    elipsis: tuple[Elipsi, ...]  # les més llargues primer
    per_mes: bool  # els períodes són mesos (si no, anys)
    periodes: tuple[Periode, ...]


def unitats(projecte: Projecte) -> list[Unitat]:
    resultat = []
    for c in projecte.capitols:
        cap = c.capcalera
        if not c.escenes:
            resultat.append(Unitat(c, None, len(resultat), c.paraules, (cap.text_de("pov") or "").strip(),
                                   (cap.text_de("lloc") or "").strip(), tuple(_neta(cap.llista("personatges"))),
                                   (cap.text_de("data") or "").strip()))
            continue
        _total, paraules = c.recompte()
        for i, e in enumerate(c.escenes):
            resultat.append(Unitat(c, i, len(resultat), paraules[i], (c.valor_escena(e, "pov") or "").strip(),
                                   (c.valor_escena(e, "lloc") or "").strip(),
                                   tuple(_neta(c.valor_escena(e, "personatges") or [])),
                                   (c.valor_escena(e, "data") or "").strip()))
    return resultat


def _neta(noms) -> list[str]:
    return [n.strip() for n in noms if n and n.strip()]


def cobertura(us: list[Unitat]) -> Cobertura:
    return Cobertura(len(us), sum(1 for u in us if u.pov), sum(1 for u in us if u.lloc),
                     sum(1 for u in us if u.personatges), sum(1 for u in us if u.data))


class _Noms:
    """Fa correspondre un nom a la fitxa del grup com un `[[enllaç]]` (§6: nom del fitxer,
    títol, àlies, sense majúscules ni accents), però només entre les fitxes del grup."""

    def __init__(self, fitxes: list[Element]):
        self.fitxes = fitxes
        self.index: dict[str, tuple[int, int, Element]] = {}
        for ordre, f in enumerate(fitxes):
            for prioritat, clau in [(0, f.cami.stem), (1, f.titol)] + [(2, a) for a in f.alies]:
                k = normalitza(clau)
                if k and (k not in self.index or (prioritat, ordre) < self.index[k][:2]):
                    self.index[k] = (prioritat, ordre, f)
        self.escrits: dict[str, str] = {}

    def clau(self, nom: str):
        k = normalitza(nom)
        if k in self.index:
            return id(self.index[k][2])
        self.escrits.setdefault(k, nom)
        return k

    def fila(self, clau) -> tuple[str, Element | None]:
        for f in self.fitxes:
            if id(f) == clau:
                return f.titol, f
        return self.escrits[clau], None


def _fila(nom: str, fitxa: Element | None, on: list[Unitat], **extra) -> Fila:
    if not on:
        return Fila(nom, fitxa, 0, 0, 0, **extra)
    ordres = [u.ordre for u in on]
    absencia = max((b - a - 1 for a, b in zip(ordres, ordres[1:])), default=0)
    return Fila(nom, fitxa, len(on), len({id(u.capitol) for u in on}), sum(u.paraules for u in on),
                primer=on[0], darrer=on[-1], absencia=absencia, **extra)


def _ordena(files: list[Fila]) -> list[Fila]:
    """Els que surten en més unitats primer; a igualtat, pel nom."""
    return sorted(files, key=lambda f: (-f.escenes, normalitza(f.nom)))


def personatges(projecte: Projecte, us: list[Unitat] | None = None) -> list[Fila]:
    """Cada fitxa de `personatges/` (també les que no surten enlloc) i cada nom de `pov` o
    `personatges` que no en té. Surt en una unitat si n'és el POV o és a `personatges`."""
    us = unitats(projecte) if us is None else us
    noms = _Noms(projecte.grups.get(PERSONATGES, []))
    on: dict = {id(f): [] for f in noms.fitxes}
    pov: dict = {}
    for u in us:
        claus = []
        if u.pov:
            k = noms.clau(u.pov)
            claus.append(k)
            pov.setdefault(k, []).append(u)
        claus += [noms.clau(n) for n in u.personatges]
        for k in dict.fromkeys(claus):
            on.setdefault(k, []).append(u)
    files = []
    for k, llista in on.items():
        nom, fitxa = noms.fila(k)
        del_pov = pov.get(k, [])
        files.append(_fila(nom, fitxa, llista, pov=len(del_pov), paraules_pov=sum(u.paraules for u in del_pov)))
    return _ordena(files)


def llocs(projecte: Projecte, us: list[Unitat] | None = None) -> list[Fila]:
    """Cada fitxa de `llocs/` i cada `lloc` que no en té, amb els personatges que hi surten."""
    us = unitats(projecte) if us is None else us
    noms = _Noms(projecte.grups.get(LLOCS, []))
    persones = _Noms(projecte.grups.get(PERSONATGES, []))
    on: dict = {id(f): [] for f in noms.fitxes}
    for u in us:
        if u.lloc:
            on.setdefault(noms.clau(u.lloc), []).append(u)
    files = []
    for k, llista in on.items():
        nom, fitxa = noms.fila(k)
        compte: dict = {}
        for u in llista:
            for p in dict.fromkeys(persones.clau(n) for n in ([u.pov] if u.pov else []) + list(u.personatges)):
                compte[p] = compte.get(p, 0) + 1
        qui = [persones.fila(p)[0] for p, _n in sorted(compte.items(), key=lambda t: (-t[1], normalitza(persones.fila(t[0])[0])))]
        files.append(_fila(nom, fitxa, llista, qui=tuple(qui)))
    return _ordena(files)


def temps(projecte: Projecte, us: list[Unitat] | None = None) -> Temps:
    us = unitats(projecte) if us is None else us
    intervals = {u.ordre: cronologia.interval(u.data) for u in us if u.data}
    datades = [u for u in us if intervals.get(u.ordre)]
    no_valides = sum(1 for u in us if u.data and intervals.get(u.ordre) is None)
    salts = {m.ordre for m in cronologia.moments(projecte) if m.salt_enrere}
    if not datades:
        return Temps(0, no_valides, None, None, 0, (), (), False, ())
    primera = min(datades, key=lambda u: (intervals[u.ordre], u.ordre))
    darrera = max(datades, key=lambda u: (intervals[u.ordre][1], -u.ordre))
    inici, fi = intervals[primera.ordre][0], intervals[darrera.ordre][1]

    # El·lipsis: seguint el text, el que salta endavant des d'on la història havia arribat.
    elipsis = []
    lluny: Unitat | None = None
    for u in datades:
        a, b = intervals[u.ordre]
        if lluny is not None:
            dies = a - intervals[lluny.ordre][1] - 1
            if dies > 0:
                elipsis.append(Elipsi(lluny, u, dies))
        if lluny is None or b > intervals[lluny.ordre][1]:
            lluny = u
    elipsis.sort(key=lambda e: (-e.dies, e.despres.ordre))

    # Paraules per període, pel començament de l'interval: mesos si la història dura dos anys o menys.
    per_mes = fi - inici + 1 <= 731
    periodes: dict[str, list[Unitat]] = {}
    for u in datades:
        d = date.fromordinal(intervals[u.ordre][0])
        periodes.setdefault(f"{d.year:04d}-{d.month:02d}" if per_mes else f"{d.year:04d}", []).append(u)
    return Temps(len(datades), no_valides, primera, darrera, fi - inici + 1,
                 tuple(u for u in us if u.ordre in salts), tuple(elipsis[:MAX_ELIPSIS]), per_mes,
                 tuple(Periode(k, len(v), sum(u.paraules for u in v)) for k, v in sorted(periodes.items())))
