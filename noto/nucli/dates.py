"""Dates escrites a mà (`01 - Format.md`, §5 bis).

El format del fitxer és el de Fàbula: `AAAA`, `AAAA-MM` o `AAAA-MM-DD`. Noto, però, també
entén les formes habituals a Catalunya i a Espanya (el dia primer, i amb paraules), i les
torna a la forma del fitxer amb `iso`. Sense Qt, sense dependències.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

# Els mesos en català i castellà (i les abreviatures habituals), sense accents ni majúscules.
_MESOS = {}
for _n, _noms in enumerate((
        ("gener", "gen", "enero", "ene"),
        ("febrer", "febr", "feb", "febrero"),
        ("marc", "mar", "marzo"),
        ("abril", "abr"),
        ("maig", "mayo", "may"),
        ("juny", "junio", "jun"),
        ("juliol", "julio", "jul"),
        ("agost", "ag", "ago", "agosto"),
        ("setembre", "set", "septiembre", "setiembre", "sep", "sept"),
        ("octubre", "oct"),
        ("novembre", "noviembre", "nov"),
        ("desembre", "des", "diciembre", "dic")), start=1):
    for _nom in _noms:
        _MESOS[_nom] = _n

_ISO = re.compile(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?")
_SEP = r"\s*[-/.]\s*"
# 1-10-1657, 01/10/1657, 1.10.1657
_DMA = re.compile(rf"(\d{{1,2}}){_SEP}(\d{{1,2}}){_SEP}(\d{{4}})")
# 10-1657, 10/1657
_MA = re.compile(rf"(\d{{1,2}}){_SEP}(\d{{4}})")
# 1657/10/01, 1657.10.1, 1657-1-1
_AMD = re.compile(r"(\d{4})\s*[-/.]\s*(\d{1,2})(?:\s*[-/.]\s*(\d{1,2}))?")
# 1 d'octubre de 1657, 1r d'octubre del 1657, 1.º de octubre de 1657, octubre de 1657, oct. 1657
_TEXT = re.compile(r"(?:(\d{1,2})\s*(?:r|er|o|a|\.o|\.a)?\s*(?:de\s+|d')?)?([a-z]+)\.?\s*(?:(?:de|del)\s+)?(\d{4})")


def _pla(text: str) -> str:
    """Minúscules, sense accents, apòstrofs rectes i un sol espai."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.split())


def _forma(any_: int, mes: int | None = None, dia: int | None = None) -> str | None:
    try:
        date(any_, mes or 1, dia or 1)
    except ValueError:
        return None
    if any_ < 1:
        return None
    if mes is None:
        return f"{any_:04d}"
    if dia is None:
        return f"{any_:04d}-{mes:02d}"
    return f"{any_:04d}-{mes:02d}-{dia:02d}"


def es_del_fitxer(text: str) -> bool:
    """Si és ja la forma del fitxer (la que entén Fàbula): `AAAA`, `AAAA-MM` o `AAAA-MM-DD`."""
    text = text.strip()
    return bool(_ISO.fullmatch(text)) and iso(text) == text


def iso(text: str) -> str | None:
    """La data a la forma del fitxer, o None si no s'entén. Accepta:

    - `AAAA`, `AAAA-MM`, `AAAA-MM-DD` (la del fitxer);
    - el dia primer, amb `-`, `/` o `.`: `1-10-1657`, `01/10/1657`, `1.10.1657`; i `10/1657`;
    - l'any primer amb `/` o `.`, o sense zeros: `1657/10/01`, `1657-1-1`;
    - amb paraules, en català o castellà: `1 d'octubre de 1657`, `1r d'octubre del 1657`,
      `1.º de octubre de 1657`, `octubre de 1657`, `oct. 1657`.

    L'any ha de tenir quatre xifres (`01-10-57` no s'entén: no se sap de quin segle és)."""
    t = _pla(text)
    if not t:
        return None
    if m := _ISO.fullmatch(t):
        return _forma(int(m.group(1)), int(m.group(2)) if m.group(2) else None,
                      int(m.group(3)) if m.group(3) else None)
    if m := _DMA.fullmatch(t):
        return _forma(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    if m := _MA.fullmatch(t):
        return _forma(int(m.group(2)), int(m.group(1)))
    if m := _AMD.fullmatch(t):
        return _forma(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None)
    if m := _TEXT.fullmatch(t):
        mes = _MESOS.get(m.group(2))
        if mes is None:
            return None
        return _forma(int(m.group(3)), mes, int(m.group(1)) if m.group(1) else None)
    return None
