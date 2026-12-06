"""Format amb el teclat (`01 - Format.md`, §4 ter): negreta i cursiva (Ctrl+B, Ctrl+I),
signes que embolcallen la selecció, `[[` que es tanca sol, i un URL enganxat sobre una
selecció, que en fa un enllaç.

Sense Qt: rep el text d'una línia i la selecció, i diu quin tros s'ha de canviar. Posar i
treure la negreta i la cursiva són la mateixa ordre: si el text ja hi és, entre `**` (o
`*`), els treu.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

NEGRETA = "**"
CURSIVA = "*"

_RE_PARAULA = re.compile(r"[\w’'-]+")


@dataclass(frozen=True)
class Canvi:
    """Substitueix `linia[inici:fi]` per `text`; la selecció queda de `sel_inici` a `sel_fi`."""

    inici: int
    fi: int
    text: str
    sel_inici: int
    sel_fi: int


def _estrelles(text: str, enrere: bool) -> int:
    t = text[::-1] if enrere else text
    return len(t) - len(t.lstrip("*"))


def _te(n: int, signe: str) -> bool:
    """Si `n` estrelles a cada costat porten aquest format (`***` porta tots dos)."""
    return n in ((2, 3) if signe == NEGRETA else (1, 3))


def commuta(linia: str, inici: int, fi: int, signe: str) -> Canvi:
    """Posa o treu `signe` al voltant de `linia[inici:fi]`. Sense selecció, la paraula del
    cursor; si no n'hi ha, el parell buit, amb el cursor al mig."""
    n = len(signe)
    if inici == fi:
        paraula = next((m for m in _RE_PARAULA.finditer(linia) if m.start() <= inici <= m.end()), None)
        if paraula is None:
            return Canvi(inici, inici, signe * 2, inici + n, inici + n)
        inici, fi = paraula.span()
    # Els espais dels extrems no van dins de la marca (`** x**` no és negreta).
    while inici < fi and linia[inici].isspace():
        inici += 1
    while fi > inici and linia[fi - 1].isspace():
        fi -= 1
    tros = linia[inici:fi]
    fora = min(_estrelles(linia[:inici], True), _estrelles(linia[fi:], False))
    if _te(fora, signe):
        return Canvi(inici - n, fi + n, tros, inici - n, fi - n)
    dins = min(_estrelles(tros, False), _estrelles(tros, True))
    if len(tros) > 2 * n and _te(dins, signe):
        return Canvi(inici, fi, tros[n:-n], inici, fi - 2 * n)
    return Canvi(inici, fi, signe + tros + signe, inici + n, fi + n)


# Un d'aquests escrit amb text seleccionat l'embolcalla (la selecció es queda al text, i
# tornar-lo a escriure l'embolcalla de nou: `*` dues vegades és negreta).
PARELLES = {"*": "*", "_": "_", "=": "=", "~": "~", "`": "`", "[": "]", "(": ")", "«": "»", '"': '"'}

SALTA = "salta"  # `]` davant d'un `]` d'un enllaç obert: el cursor hi passa per sobre

_RE_URL = re.compile(r"(?:https?|ftp)://[^\s<>()\[\]]+|mailto:[^\s<>()\[\]]+", re.I)


def embolcall(c: str, tipografia: bool = False) -> tuple[str, str] | None:
    """Els signes que embolcallen la selecció quan s'escriu `c`; amb la tipografia, `"` fa « »."""
    if c == '"' and tipografia:
        return "«", "»"
    tanca = PARELLES.get(c)
    return (c, tanca) if tanca else None


def tecla_enllac(abans: str, despres: str, c: str) -> str | None:
    """Sense selecció: el segon `[` d'un `[[` escriu també `]]` (el text que s'hi insereix,
    després del `[`), i `]` davant del `]` d'un enllaç obert hi passa per sobre (`SALTA`)."""
    if c == "[" and abans.endswith("[") and not abans.endswith("[[") and not despres.startswith("]"):
        return "[]]"
    if c == "]" and despres.startswith("]") and abans.rfind("[[") > abans.rfind("]]"):
        return SALTA
    return None


def esborra_parell_enllac(abans: str, despres: str) -> bool:
    """Retrocés entre `[[` i `]]` buits: s'esborra un `[` i un `]` alhora."""
    return abans.endswith("[[") and despres.startswith("]]")


def es_url(text: str) -> bool:
    return bool(_RE_URL.fullmatch(text.strip()))


def enllac(text: str, url: str) -> str:
    """L'enllaç Markdown del text seleccionat a l'URL enganxat."""
    return f"[{text}]({url.strip()})"
