"""Línia temporal del manuscrit (`01 - Format.md`, §26), com la de Fàbula (`timeline.c`).

Les escenes (o el capítol, si no en té) per la data de la història, no per l'ordre
del text. Només llegeix el model.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

from .dates import iso
from .projecte import Capitol, Projecte

_RE = re.compile(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?")


@dataclass(frozen=True)
class Moment:
    capitol: Capitol
    escena: int | None  # l'índex de l'escena; None, el capítol sense escenes
    ordre: int  # la posició en l'ordre del text (des de 0)
    data: str  # tal com és (heretada del capítol, si l'escena no en diu)
    heretada: bool
    inici: int | None  # l'interval de dies (ordinals), si la data s'entén
    fi: int | None
    salt_enrere: bool = False

    @property
    def datat(self) -> bool:
        return self.inici is not None

    @property
    def no_valida(self) -> bool:
        return bool(self.data) and self.inici is None


@dataclass(frozen=True)
class Resum:
    datats: int
    sense_data: int  # també les que no són vàlides
    no_valides: int
    salts: int


@lru_cache(maxsize=65536)  # les consultes i les taules demanen les mateixes a cada tecla
def interval(text: str) -> tuple[int, int] | None:
    """`AAAA`, `AAAA-MM` o `AAAA-MM-DD` com a interval de dies (ordinals); None si no s'entén.
    També les altres formes que entén Noto (`dates.iso`: `01-10-1657`, `1 d'octubre de 1657`…)."""
    text = iso(text) or ""
    m = _RE.fullmatch(text)
    if not m:
        return None
    try:
        any_ = int(m.group(1))
        if m.group(3):
            d = date(any_, int(m.group(2)), int(m.group(3))).toordinal()
            return d, d
        if m.group(2):
            mes = int(m.group(2))
            return (date(any_, mes, 1).toordinal(),
                    date(any_, mes, calendar.monthrange(any_, mes)[1]).toordinal())
        return date(any_, 1, 1).toordinal(), date(any_, 12, 31).toordinal()
    except ValueError:
        return None


def moments(projecte: Projecte) -> list[Moment]:
    """En ordre cronològic: primer les datades (inici, fi, ordre del text) i després les
    que no tenen data o no s'entén (ordre del text). Amb els salts enrere marcats."""
    unitats: list[tuple[Capitol, int | None, str, bool]] = []
    for c in projecte.capitols:
        del_capitol = (c.capcalera.text_de("data") or "").strip()
        if not c.escenes:
            unitats.append((c, None, del_capitol, False))
        for i, e in enumerate(c.escenes):
            propia = ((e.metadades or {}).get("data") or "").strip()
            unitats.append((c, i, propia or del_capitol, not propia and bool(del_capitol)))
    resultat = []
    maxim: int | None = None
    for ordre, (c, i, data, heretada) in enumerate(unitats):
        iv = interval(data) if data else None
        salt = False
        if iv is not None:
            salt = maxim is not None and iv[1] < maxim
            maxim = iv[0] if maxim is None else max(maxim, iv[0])
        resultat.append(Moment(c, i, ordre, data, heretada, iv[0] if iv else None, iv[1] if iv else None, salt))
    return sorted(resultat, key=lambda m: (0, m.inici, m.fi, m.ordre) if m.datat else (1, 0, 0, m.ordre))


def resum(ms: list[Moment]) -> Resum:
    datats = sum(1 for m in ms if m.datat)
    return Resum(datats, len(ms) - datats, sum(1 for m in ms if m.no_valida), sum(1 for m in ms if m.salt_enrere))
