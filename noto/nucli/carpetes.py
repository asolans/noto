"""Carpetes dinàmiques: els documents agrupats pel valor d'un camp (`01 - Format.md`, §16 ter).

Com les *Dynamic Folders* d'askSam: es tria una clau de la capçalera (`estat`, `autor`, `any`,
`pov`…) i cada valor és una carpeta amb els documents que el tenen. Una llista (`personatges:
[Anna, Pere]`, o `Anna, Pere`) posa el document a cada carpeta. Si el camp té dates, les
carpetes són els anys i, a dins, els mesos. Els que no tenen el camp van a *(sense valor)*. Al
manuscrit, amb `escenes`, s'agrupen les escenes, amb els camps heretats del capítol (§5).

Cada carpeta sap quina consulta (§16 bis) troba el que té (`Carpeta.consulta`), per obrir-la
a la cerca. Només llegeix; sense Qt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Iterable

from . import consulta as qy
from .cerca import Opcions, plega
from .preparat import Preparats
from ..i18n import _

PER_VALOR, PER_NOMBRE = "valor", "nombre"
_RE_NUMERO = re.compile(r"[+-]?\d+(?:[.,]\d+)?")
_RE_SENSE_COMETES = re.compile(r"[^\s()\"«»“”]+")


@dataclass
class Entrada:
    """Un document (o una escena) dins d'una carpeta."""
    clau: object  # el document (un `Element` o el camí d'una nota del vault)
    escena: str | None = None  # el títol de l'escena, si s'agrupen escenes
    posicio: int | None = None  # on comença l'escena al text


@dataclass
class Carpeta:
    nom: str
    consulta: str  # la consulta que troba el que hi ha (amb *Per escenes*, si són escenes)
    entrades: list[Entrada] = field(default_factory=list)
    filles: list["Carpeta"] = field(default_factory=list)
    sense_valor: bool = False  # la carpeta *(sense valor)*
    _ordre: tuple = ()

    @property
    def total(self) -> int:
        """Quantes entrades hi ha, també a les filles (una sola vegada cadascuna)."""
        vistes = {(id(e.clau), e.posicio) for e in self.entrades}
        for f in self.filles:
            vistes |= {(id(e.clau), e.posicio) for e in _totes(f)}
        return len(vistes)


def _totes(c: Carpeta) -> list[Entrada]:
    return c.entrades + [e for f in c.filles for e in _totes(f)]


def total(carpetes: list[Carpeta]) -> int:
    """Quants documents (o escenes) diferents hi ha a les carpetes."""
    return len({(id(e.clau), e.posicio) for c in carpetes for e in _totes(c)})


@dataclass
class _Unitat:
    entrada: Entrada
    camps: list[qy.CampValor]


class Index:
    """Les unitats (documents o escenes) de cada text, amb els camps, mentre el text no canvia."""

    def __init__(self, preparats: Preparats | None = None):
        """`preparats`: els textos preparats, si es comparteixen (els oblida qui els dona): els
        camps de cada document ja hi poden ser."""
        self.preparats = preparats
        self._cau: dict[tuple[object, bool], tuple[str, list[_Unitat]]] = {}

    def de(self, clau: object, text: str, escenes: bool) -> list[_Unitat]:
        desat = self._cau.get((clau, escenes))
        if desat is not None and (desat[0] is text or desat[0] == text):
            return desat[1]
        if escenes:
            unitats = [_Unitat(Entrada(clau, u.titol, u.inici if u.titol is not None else None), u.camps)
                       for u in qy.unitats(text)]
        else:
            camps = qy.camps_de_capcalera(text) if self.preparats is None else self.preparats.de(clau, text).camps
            unitats = [_Unitat(Entrada(clau), camps)]
        self._cau[(clau, escenes)] = (text, unitats)
        return unitats

    def oblida(self, vives: Iterable[object] | None = None) -> None:
        if vives is None:
            self._cau.clear()
            return
        vives = set(vives)
        self._cau = {k: v for k, v in self._cau.items() if k[0] in vives}


def _unitats(index: Index, textos: Iterable[tuple[object, str]], escenes: bool,
             es_capitol: Callable[[object], bool]) -> list[_Unitat]:
    return [u for clau, text in textos for u in index.de(clau, text, escenes and es_capitol(clau))]


def claus(textos: Iterable[tuple[object, str]], escenes: bool = False,
          es_capitol: Callable[[object], bool] = lambda c: False, index: Index | None = None) -> list[tuple[str, int]]:
    """Les claus que hi ha (amb valor), amb a quants documents o escenes: les més usades primer.
    El nom, com s'escriu més sovint (sense distingir majúscules ni accents)."""
    index = index or Index()
    comptes: dict[str, dict[str, int]] = {}
    for u in _unitats(index, textos, escenes, es_capitol):
        vistes = set()
        for c in u.camps:
            k = qy.plega_clau(c.clau)
            if k in vistes or not qy._elements(c.valor, c.clau):
                continue
            vistes.add(k)
            formes = comptes.setdefault(k, {})
            formes[c.clau] = formes.get(c.clau, 0) + 1
    resultat = [(max(f, key=lambda x: (f[x], x)), sum(f.values())) for f in comptes.values()]
    return sorted(resultat, key=lambda x: (-x[1], plega(x[0], Opcions())[0]))


def valors(valor, clau: str = "") -> list[str]:
    """Els valors on va un document: els de la llista o, d'un text, els trossos separats per `;`
    (o per comes, als camps de Fàbula; `consulta.trossos`). Un enllaç (`[[Breda]]`), pel nom
    de la nota (`consulta.sense_enllac`)."""
    return [qy.sense_enllac(v) for v in qy.trossos(valor, clau)]


def _cita(valor: str) -> str:
    """El valor tal com va en una consulta (entre cometes si cal)."""
    if _RE_SENSE_COMETES.fullmatch(valor) and valor not in qy.OPERADORS:
        return valor
    return '"' + valor.replace('"', "") + '"'


def _es_data(v: str) -> bool:
    """Una data que no és només un número (`1657-10`, `1 d'octubre de 1657`)."""
    return not _RE_NUMERO.fullmatch(v) and qy.interval(v) is not None


def agrupa(textos: Iterable[tuple[object, str]], clau: str, escenes: bool = False,
           es_capitol: Callable[[object], bool] = lambda c: False, ordre: str = PER_VALOR,
           index: Index | None = None) -> list[Carpeta]:
    """Les carpetes del camp `clau` (sense distingir majúscules ni accents), en ordre (`PER_VALOR`: números
    i dates de menys a més, i els textos alfabèticament, després; `PER_NOMBRE`: les que en tenen
    més primer). *(sense valor)*, sempre al final. Dins de cada carpeta, en l'ordre de l'arbre."""
    index = index or Index()
    k = qy.plega_clau(clau)
    unitats = _unitats(index, textos, escenes, es_capitol)
    de_cada: list[tuple[_Unitat, list[str]]] = []
    for u in unitats:
        camp = next((c for c in u.camps if qy.plega_clau(c.clau) == k), None)
        de_cada.append((u, valors(camp.valor, camp.clau) if camp is not None else []))
    # Amb alguna data de debò (no només un any), els anys també són dates: carpetes per any i mes.
    amb_dates = any(_es_data(v) for _u, vs in de_cada for v in vs)
    nom_clau = clau.strip()
    carpetes: dict[tuple, Carpeta] = {}
    sense = Carpeta(_("(sense valor)"), f"NOT {nom_clau}:*", sense_valor=True)
    formes: dict[tuple, dict[str, int]] = {}
    for u, vs in de_cada:
        if not vs:
            sense.entrades.append(u.entrada)
            continue
        posades = set()
        for v in vs:
            iv = qy.interval(v) if amb_dates else None
            if iv is not None:
                dia = date.fromordinal(iv[0])
                any_ = (0, float(dia.year), "")
                pare = carpetes.get(any_)
                if pare is None:
                    pare = carpetes[any_] = Carpeta(str(dia.year), f"{nom_clau}={dia.year}", _ordre=any_)
                es_any = iv[1] - iv[0] >= 364
                if es_any:
                    lloc = pare
                else:
                    mes = f"{dia.year:04d}-{dia.month:02d}"
                    lloc = next((f for f in pare.filles if f.nom == mes), None)
                    if lloc is None:
                        lloc = Carpeta(mes, f"{nom_clau}={mes}", _ordre=(0, float(dia.month), ""))
                        pare.filles.append(lloc)
                if id(lloc) not in posades:
                    lloc.entrades.append(u.entrada)
                    posades.add(id(lloc))
                continue
            n = qy._numero(v)
            k_valor = (0, n, "") if n is not None else (1, 0.0, plega(v, Opcions())[0])
            c = carpetes.get(k_valor)
            if c is None:
                c = carpetes[k_valor] = Carpeta(v, f"{nom_clau}={_cita(v)}", _ordre=k_valor)
            f = formes.setdefault(k_valor, {})
            f[v] = f.get(v, 0) + 1
            if id(c) not in posades:
                c.entrades.append(u.entrada)
                posades.add(id(c))
    for k_valor, f in formes.items():  # el nom, com s'escriu més sovint
        nom = max(f, key=lambda x: (f[x], x))
        carpetes[k_valor].nom = nom
        carpetes[k_valor].consulta = f"{nom_clau}={_cita(nom)}"
    resultat = list(carpetes.values())
    for c in resultat:
        c.filles.sort(key=lambda f: f._ordre)
    if ordre == PER_NOMBRE:
        resultat.sort(key=lambda c: (-c.total, c._ordre))
    else:
        resultat.sort(key=lambda c: c._ordre)
    if sense.entrades:
        resultat.append(sense)
    return resultat
