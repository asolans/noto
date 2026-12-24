"""Cita a la nota: el text seleccionat d'un PDF o d'un EPUB, com a cita a la nota oberta (`01 - Format.md`, §19).

Sense interfície: el text de la cita, la referència i on va dins de la nota.

    > El text seleccionat, amb les línies del PDF ajuntades.
    >
    > — [[Fonts/Llibre.pdf#page=63|Llibre, p. 47]]

`#page=` és la posició de la pàgina dins del fitxer (com l'obre Obsidian); el text visible
porta la numeració impresa, si el PDF en té. Darrere, `&text=` és l'àncora: les primeres i les
darreres paraules de la selecció, perquè Noto hi vagi i la marqui (Obsidian només en fa servir la
pàgina):

    > — [[Fonts/Llibre.pdf#page=63&text=El text seleccionat amb,del PDF ajuntades|Llibre, p. 47]]
 D'un EPUB, que no té pàgines, l'enllaç porta el
capítol (l'entrada de l'índex), que Noto sap obrir:

    > — [[Fonts/Llibre.epub#Capítol III|Llibre, «Capítol III»]]
"""

from __future__ import annotations

import re
from urllib.parse import unquote

_ESPAIS = re.compile(r"[ \t]+")
_TRETS = re.compile(r"[#|^:%\[\]]")  # el que un enllaç d'Obsidian no pot portar a la secció
PARAULES_ANCORA = 4  # les primeres i les darreres paraules de la selecció, a `&text=`
# Dins de l'àncora es codifiquen (`%XX`) el que l'enllaç no pot portar, els separadors i el que
# s'hauria d'escapar en una capçalera YAML (`font:` d'una idea, §20).
_CODIFICATS = frozenset("%#|^[]&=,\"\\")


def paragrafs(text: str) -> list[str]:
    """El text que dona el visor (línies separades per `\\n`), en paràgrafs: les línies
    s'ajunten amb un espai i una línia buida separa paràgrafs."""
    sortida: list[str] = []
    actual: list[str] = []
    for linia in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        linia = _ESPAIS.sub(" ", linia).strip()
        if linia:
            actual.append(linia)
        elif actual:
            sortida.append(" ".join(actual))
            actual = []
    if actual:
        sortida.append(" ".join(actual))
    return sortida


def pagines(primera: str, darrera: str) -> str:
    """«p. 47» o «p. 47-48»: les etiquetes de la primera i la darrera pàgina."""
    if not darrera or darrera == primera:
        return f"p. {primera}"
    return f"p. {primera}-{darrera}"


def ancora(text: str, paraules: int = PARAULES_ANCORA) -> tuple[str, str] | None:
    """L'àncora d'una selecció: les `paraules` primeres i les `paraules` darreres. Si n'hi ha
    poques, totes a la primera i la segona buida. None si no hi ha cap paraula."""
    totes = text.split()
    if not totes:
        return None
    if len(totes) <= 2 * paraules:
        return " ".join(totes), ""
    return " ".join(totes[:paraules]), " ".join(totes[-paraules:])


def _codifica(text: str) -> str:
    return "".join(
        "".join(f"%{b:02X}" for b in c.encode("utf-8")) if c in _CODIFICATS or ord(c) < 0x20 else c
        for c in text
    )


def text_d_ancora(inici: str, fi: str = "") -> str:
    """`text=inici,fi` (o `text=inici`), amb el que no hi pot anar codificat."""
    return "text=" + _codifica(inici) + ("," + _codifica(fi) if fi else "")


def llegeix_ancora(seccio: str | None) -> tuple[str, str] | None:
    """L'àncora de la secció d'un enllaç (`page=63&text=inici,fi`, sense el `#`): (inici, fi),
    amb `fi` buit si no n'hi ha; None si no en porta."""
    if not seccio:
        return None
    for part in seccio.split("&")[1:]:
        clau, igual, valor = part.partition("=")
        if igual and clau.strip() == "text":
            inici, _coma, fi = valor.partition(",")
            inici, fi = " ".join(unquote(inici).split()), " ".join(unquote(fi).split())
            return (inici, fi) if inici else None
    return None


def referencia(desti: str, nom: str, posicio: int, primera: str, darrera: str = "",
               ancora: tuple[str, str] | None = None, text: str | None = None) -> str:
    """`[[desti#page=posicio|nom, p. 47]]`. `desti` és el que aniria dins de `[[…]]` (el camí
    que demana el vault), `posicio` la pàgina dins del fitxer (1, la primera) i `primera` i
    `darrera`, les etiquetes per llegir (la numeració impresa o la posició). Amb `ancora`
    (`ancora()`), `&text=` darrere de la pàgina. Amb `text` (`es_text_d_enllac`), aquest és
    el que es veu, en lloc del nom i la pàgina."""
    extra = "&" + text_d_ancora(*ancora) if ancora else ""
    visible = text if text is not None else f"{nom}, {pagines(primera, darrera)}"
    return f"[[{desti}#page={posicio}{extra}|{visible}]]"


def es_text_d_enllac(text: str) -> bool:
    """Si `text` pot ser el que es veu d'un enllaç `[[…|text]]`: no buit, d'una línia i sense
    `[`, `]` ni `|`."""
    return bool(text.strip()) and not any(c in text for c in "[]|\n\r\u2029")


def espai_davant(abans: str) -> str:
    """Un espai si un enllaç que s'escriu en línia quedaria enganxat al caràcter `abans`
    (buit, el principi del text)."""
    return " " if abans and not abans.isspace() and abans not in "([{«“‘\"'¡¿" else ""


def seccio_neta(titol: str | None) -> str:
    """El títol d'una secció sense els caràcters que un enllaç no pot portar."""
    return " ".join(_TRETS.sub(" ", titol).split()) if titol else ""


def referencia_llibre(desti: str, nom: str, capitol: str | None) -> str:
    """`[[desti#capitol|nom, «capitol»]]`, o `[[desti|nom]]` sense capítol. El capítol, sense
    els caràcters que l'enllaç no pot portar."""
    net = seccio_neta(capitol)
    if not net:
        return f"[[{desti}|{nom}]]"
    return f"[[{desti}#{net}|{nom}, «{net}»]]"


def bloc(text: str, ref: str) -> str:
    """La cita, sense línies buides al voltant. Buit si no hi ha text."""
    parts = paragrafs(text)
    if not parts:
        return ""
    linies: list[str] = []
    for p in parts:
        if linies:
            linies.append(">")
        linies.append(f"> {p}")
    linies += [">", f"> — {ref}"]
    return "\n".join(linies)


def insercio(text: str, posicio: int, cita: str) -> tuple[int, str]:
    """On va la cita dins de `text` si el cursor és a `posicio` i què s'hi escriu: a la fi del
    paràgraf on és el cursor (mai partint-lo), separada per una línia buida del que hi ha
    abans i després. Torna (posició, text a inserir)."""
    posicio = max(0, min(posicio, len(text)))
    fi = text.find("\n", posicio)
    if fi < 0:
        fi = len(text)
    abans, despres = text[:fi], text[fi:]
    if not abans.strip():
        davant = ""
    elif abans.endswith("\n\n"):
        davant = ""
    elif abans.endswith("\n"):
        davant = "\n"
    else:
        davant = "\n\n"
    if not despres.strip("\n"):
        # Al final: la cita acaba amb un salt de línia (si no n'hi havia cap) i prou.
        darrere = "" if despres else "\n"
    elif despres.startswith("\n\n"):
        darrere = ""
    else:
        darrere = "\n"
    return fi, davant + cita + darrere
