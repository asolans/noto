"""Cita a la nota: el text seleccionat d'un PDF o d'un EPUB, com a cita a la nota oberta (`01 - Format.md`, §19).

Sense interfície: el text de la cita, la referència i on va dins de la nota.

    > El text seleccionat, amb les línies del PDF ajuntades.
    >
    > — [[Fonts/Llibre.pdf#page=63|Llibre, p. 47]]

`#page=` és la posició de la pàgina dins del fitxer (com l'obre Obsidian); el text visible
porta la numeració impresa, si el PDF en té. D'un EPUB, que no té pàgines, l'enllaç porta el
capítol (l'entrada de l'índex), que Noto sap obrir:

    > — [[Fonts/Llibre.epub#Capítol III|Llibre, «Capítol III»]]
"""

from __future__ import annotations

import re

_ESPAIS = re.compile(r"[ \t]+")
_TRETS = re.compile(r"[#|^:%\[\]]")  # el que un enllaç d'Obsidian no pot portar a la secció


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


def referencia(desti: str, nom: str, posicio: int, primera: str, darrera: str = "") -> str:
    """`[[desti#page=posicio|nom, p. 47]]`. `desti` és el que aniria dins de `[[…]]` (el camí
    que demana el vault), `posicio` la pàgina dins del fitxer (1, la primera) i `primera` i
    `darrera`, les etiquetes per llegir (la numeració impresa o la posició)."""
    return f"[[{desti}#page={posicio}|{nom}, {pagines(primera, darrera)}]]"


def referencia_llibre(desti: str, nom: str, capitol: str | None) -> str:
    """`[[desti#capitol|nom, «capitol»]]`, o `[[desti|nom]]` sense capítol. El capítol, sense
    els caràcters que l'enllaç no pot portar."""
    net = " ".join(_TRETS.sub(" ", capitol).split()) if capitol else ""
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
