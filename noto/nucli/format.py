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


# Un enllaç de Markdown, `[text](destí)` o `[text](destí "títol")`, i un `<destí>`.
_RE_ENLLAC_MD = re.compile(r"\[(?:[^\[\]\n]|\[[^\[\]\n]*\])*\]\(\s*<?(?P<desti>(?:[^\s()<>]|\([^\s()<>]*\))+)>?(?:\s+[\"'(][^\n]*?[\"')])?\s*\)")
# Una adreça; amb parèntesis equilibrats a dins (`…/wiki/Nom_(cognom)`), no els del voltant.
_RE_ADRECA = re.compile(r"(?:(?:https?|ftp)://|mailto:)(?:[^\s<>()\[\]]|\([^\s<>()\[\]]*\))+", re.I)
_RE_ANGLES = re.compile(r"<(?P<desti>[^\s<>]+)>")
_SIGNES_FINALS = ".,;:!?»\"'’”…"


def es_adreca(desti: str) -> bool:
    """Si `desti` és una adreça que s'obre amb el navegador (o el correu): `http:`, `https:`,
    `ftp:` o `mailto:`."""
    return bool(_RE_ADRECA.fullmatch(desti))


def sense_signes_finals(url: str) -> str:
    """L'adreça sense els signes de puntuació del final («…https://a.example/.»): una adreça
    escrita tal com és no els inclou (§4 ter). Qt, des de la 6.12.1, sí que els posa a
    l'enllaç que en fa a la vista de lectura."""
    return url.rstrip(_SIGNES_FINALS)


def url_a(linia: str, columna: int) -> str | None:
    """L'adreça de l'enllaç de fora que hi ha a la columna `columna` de `linia` (§4 ter):
    tot l'enllaç `[text](adreça)` (també el text), un `<adreça>` o una adreça escrita tal
    com és, sense els signes de puntuació del final. None si no n'hi ha cap."""
    for m in _RE_ENLLAC_MD.finditer(linia):
        if m.start() <= columna < m.end():
            return m.group("desti") if es_adreca(m.group("desti")) else None
    for m in _RE_ANGLES.finditer(linia):
        if m.start() <= columna < m.end() and es_adreca(m.group("desti")):
            return m.group("desti")
    for m in _RE_ADRECA.finditer(linia):
        url = sense_signes_finals(m.group(0))
        if m.start() <= columna < m.start() + len(url):
            return url
    return None


@dataclass(frozen=True)
class TramEnllac:
    """On és un enllaç `[text](destí "títol")` dins d'una línia (columnes): `inici` és el `[`,
    `fi_text` el `]` i `fi` el caràcter després del `)`. El text és `inici + 1 … fi_text`."""

    inici: int
    fi_text: int
    fi: int


_RE_CODI_LINIA = re.compile(r"`[^`]+`")


def enllacos_md(linia: str) -> list[TramEnllac]:
    """Els enllaços de Markdown de `linia` que es poden plegar fins al text (§4 ter): ni les
    imatges `![…](…)`, ni els que són dins de codi `` `…` ``, ni els que no tenen text."""
    if "](" not in linia:
        return []
    codi = [m.span() for m in _RE_CODI_LINIA.finditer(linia)] if "`" in linia else []
    trams = []
    for m in _RE_ENLLAC_MD.finditer(linia):
        a, b = m.span()
        if a > 0 and linia[a - 1] == "!":
            continue
        if any(x < b and a < y for x, y in codi):
            continue
        fi_text = linia.rfind("](", a, m.start("desti")) if m.start("desti") > a else -1
        if fi_text <= a + 1 or not linia[a + 1:fi_text].strip():
            continue
        trams.append(TramEnllac(a, fi_text, b))
    return trams


def enllac(text: str, url: str) -> str:
    """L'enllaç Markdown del text seleccionat a l'URL enganxat."""
    return f"[{text}]({url.strip()})"
