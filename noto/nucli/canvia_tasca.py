"""Canviar una tasca: l'estat, una data o la prioritat (`01 - Format.md`, §34).

Cada funció rep la línia de la tasca i torna la nova: només canvia el que toca, i la resta de
la línia (els espais, els altres camps, el `^bloc`) queda com era (P3). Com que un signe també
pot ser dins de la descripció, un canvi només val si el lector (`tasques.troba`) hi llegeix el
que s'hi volia posar. Sense Qt; el fitxer l'escriu qui ho crida.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Callable

from . import tasques as tq
from .consulta_tasques import es_del_camp

CASELLES = {tq.PER_FER: " ", tq.COMENCADA: "/", tq.FETA: "x", tq.CANCELADA: "-"}
_RE_CASELLA = re.compile(r"(?P<abans>^[ \t>]*(?:[-*+]|[0-9]+[.)]) +\[)[^\n?](?=\])")
_RE_CUA = re.compile(r"(?: \^[a-zA-Z0-9-]+)?[ \t]*$")  # el que ha de quedar al final de la línia
_RE_PRIORITAT = re.compile(rf"(?P<espais> *)[{''.join(tq.SIGNES_PRIORITAT)}]\ufe0f?")


def llegeix(linia: str) -> tq.Tasca | None:
    tasques = tq.troba(linia)
    return tasques[0] if tasques else None


def on_afegir(linia: str) -> int:
    """On s'acaba la tasca: abans del `^bloc`."""
    return _RE_CUA.search(linia).start()


def _afegeix(linia: str, tros: str) -> str:
    on = on_afegir(linia)
    return f"{linia[:on].rstrip()} {tros}{linia[on:]}"


def _candidats(camp: str) -> re.Pattern:
    return re.compile(rf"(?P<espais> *)(?P<signe>[{tq.SIGNES_DATA[camp]}]\ufe0f? *)[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}")


def _amb_canvi(linia: str, patro: re.Pattern, nou: Callable[[re.Match], str],
               val: Callable[[tq.Tasca], bool]) -> str | None:
    """La línia amb el primer dels trossos de `patro` que, canviat, fa que `val` sigui cert."""
    for m in patro.finditer(linia):
        nova = linia[: m.start()] + nou(m) + linia[m.end():]
        t = llegeix(nova)
        if t is not None and val(t):
            return nova
    return None


def treu_data(linia: str, camp: str) -> str:
    """Sense la data del `camp` (cap de les que hi compten, si és repetida), existeixi o no."""
    def quantes(t: tq.Tasca) -> tuple:
        return getattr(t, camp), sum(es_del_camp(d, camp) for d in t.dates_dolentes)

    while (t := llegeix(linia)) is not None and quantes(t) != (None, 0):
        abans = quantes(t)
        nova = _amb_canvi(linia, _candidats(camp), lambda m: "", lambda n: quantes(n) != abans)
        if nova is None:
            break
        linia = nova
    return linia


def posa_data(linia: str, camp: str, dia: date) -> str:
    """El `camp` (`venciment` o `programada`…) passa a ser `dia`, al mateix lloc si ja hi era."""
    t = llegeix(linia)
    if t is None or getattr(t, camp) == dia:
        return linia
    if getattr(t, camp) is not None or any(es_del_camp(d, camp) for d in t.dates_dolentes):
        nova = _amb_canvi(linia, _candidats(camp), lambda m: f"{m['espais']}{m['signe']}{dia.isoformat()}",
                          lambda n: getattr(n, camp) == dia)
        if nova is not None:
            return nova
    return _afegeix(linia, f"{tq.SIGNES_DATA[camp][0]} {dia.isoformat()}")


def posa_estat(linia: str, estat: str, avui: date) -> str:
    """Canvia la casella. Feta o cancel·lada, hi posa la data d'avui (✅, ❌), com Tasks; si deixa
    de ser-ho, la treu."""
    t = llegeix(linia)
    if t is None or t.estat == estat:
        return linia
    linia = _RE_CASELLA.sub(lambda m: m["abans"] + CASELLES[estat], linia, count=1)
    for camp, seu in (("feta", tq.FETA), ("cancelada", tq.CANCELADA)):
        if estat != seu:
            linia = treu_data(linia, camp)
        elif getattr(llegeix(linia), camp) is None:
            linia = posa_data(linia, camp, avui)
    return linia


def posa_prioritat(linia: str, prioritat: int) -> str:
    t = llegeix(linia)
    if t is None or t.prioritat == prioritat:
        return linia
    signe = next((s for s, p in tq.SIGNES_PRIORITAT.items() if p == prioritat), "")
    if t.prioritat != tq.NORMAL:
        nova = _amb_canvi(linia, _RE_PRIORITAT, lambda m: (m["espais"] + signe) if signe else "",
                          lambda n: n.prioritat == prioritat)
        if nova is not None:
            return nova
    return _afegeix(linia, signe) if signe else linia


def camp_per_ajornar(t: tq.Tasca) -> str:
    """La data que compta (§34): el venciment o, si no en té, el dia programat. Sense cap de les
    dues, o amb una que no existeix, la que s'ha d'escriure."""
    for camp in ("venciment", "programada"):
        if getattr(t, camp) is not None:
            return camp
    for camp in ("venciment", "programada"):
        if any(es_del_camp(d, camp) for d in t.dates_dolentes):
            return camp
    return "venciment"


def canvia(text: str, tasca: tq.Tasca, funcio: Callable[[str], str]) -> tuple[str, int]:
    """El text amb la línia de `tasca` canviada per `funcio`, i 1; o igual, i 0, si la línia ja no
    hi és."""
    lloc = tq.localitza(text, tasca)
    if lloc is None:
        return text, 0
    return text[: lloc[0]] + funcio(text[lloc[0] : lloc[1]]) + text[lloc[1]:], 1
