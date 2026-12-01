"""Vista de lectura: el text d'un document a punt per llegir-lo formatat (`01 - Format.md`, §24).

Un capítol es veu com quedarà compilat (§13): el mateix procés, amb les marques de
revisió acceptades, sense comentaris ni notes `%% %%` i amb les escenes separades per una
ratlla. Una fitxa, una nota del vault o `projecte.md` passen per la mateixa neteja, però
els enllaços `[[…]]` continuen sent enllaços (`ESQUEMA`), per seguir-los mentre es llegeix.

El resultat és el Markdown que entén Qt (`QTextDocument.setMarkdown`, CommonMark amb
algunes extensions de GitHub). El que Qt no fa, ho fa aquí: les notes al peu van al final,
numerades, amb la marca en superíndex.

Sense Qt. No es toca cap fitxer (P3): es treballa sobre el text que es dona.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from . import notes_peu
from .compilacio import (
    _MARCADOR,
    _RE_CRITIC,
    _RE_MARCADOR,
    Opcions,
    _accepta,
    _aplica,
    _cada_linia_un_paragraf,
    _linia_sencera,
    compila_capitol,
    linies_tallades,
)
from .document import Document
from .enllacos import Enllac, troba as troba_enllacos
from .marques import BLOC_CODI, CODI, COMENTARI, NOTA, zones as calcula_zones
from .portar import _referencia_imatge
from .projecte import Capitol, Element

# Els enllaços que es poden seguir: `noto-enllac:<n>`, l'enllaç n de `Lectura.enllacos`.
ESQUEMA = "noto-enllac"

_RE_TITOL_1 = re.compile(r"^[ \t]{0,3}#[ \t]")
_RE_ESPECIALS = re.compile(r"([\\\[\]*_`<>])")


@dataclass
class Lectura:
    text: str  # Markdown per a Qt
    enllacos: list[Enllac] = field(default_factory=list)  # els que es poden seguir


def prepara(element: Element, text: str) -> Lectura:
    """El document `element` amb el contingut `text` (el del disc), a punt per llegir."""
    if isinstance(element, Capitol):
        return de_capitol(element, text)
    return de_nota(element, text)


def de_capitol(capitol: Capitol, text: str) -> Lectura:
    """Com quedarà compilat (§13), amb el títol del capítol i les notes al final."""
    copia = copy.copy(capitol)  # el model no es toca: el text pot ser el del disc
    copia.document = Document.de_text(text)
    copia._cau = None
    return Lectura(notes_al_final(compila_capitol(copia, Opcions(), notes=[0])))


def de_nota(element: Element, text: str) -> Lectura:
    """Una fitxa o una nota: la mateixa neteja que un capítol, sense escenes, amb el títol si
    el cos no en porta cap i els enllaços `[[…]]` que es poden seguir."""
    cos = Document.de_text(text).cos.replace("\r\n", "\n")
    zones = calcula_zones(cos)
    canvis: list[tuple[int, int, str]] = []
    codi: list[str] = []
    for z in zones:
        if z.tipus in (COMENTARI, NOTA):
            canvis.append(_linia_sencera(cos, z.inici, z.fi, ""))
        elif z.tipus in (CODI, BLOC_CODI):
            tros = cos[z.inici : z.fi]
            codi.append(tros)
            salt = "\n" if tros.endswith("\n") else ""
            canvis.append((z.inici, z.fi, _MARCADOR.format(len(codi) - 1) + salt))
    enllacos: list[Enllac] = []
    for l in troba_enllacos(cos, zones):
        if l.adjunt:
            canvis.append((l.inici, l.fi, _referencia_imatge(l.desti)))
        else:
            canvis.append((l.inici, l.fi, f"[{_escapa(l.visible)}]({ESQUEMA}:{len(enllacos)})"))
            enllacos.append(l)
    nou = _RE_CRITIC.sub(_accepta, _aplica(cos, canvis))

    linies = nou.split("\n")
    if not linies_tallades(linies):
        linies = _cada_linia_un_paragraf(linies)
    nou = "\n".join(linies)
    nou = re.sub(r"(?<=\S) {2,}(?=\S)", " ", nou)
    nou = re.sub(r"^[ \t]+$|(?<=\S) $", "", nou, flags=re.M)
    nou = re.sub(r"\n{3,}", "\n\n", nou).strip("\n")
    nou = _RE_MARCADOR.sub(lambda m: codi[int(m.group(1))].rstrip("\n"), nou)
    primera = next((l for l in nou.split("\n") if l.strip()), "")
    if not _RE_TITOL_1.match(primera):
        nou = f"# {_escapa(element.titol)}\n\n{nou}" if nou else f"# {_escapa(element.titol)}"
    return Lectura(notes_al_final(nou), enllacos)


def notes_al_final(text: str) -> str:
    """Les notes al peu (§15) que Qt no entén: la marca, un número en superíndex; les
    definicions, una llista numerada al final, després d'una ratlla. Una marca sense
    definició es deixa com és, i les etiquetes es numeren per l'ordre en què se citen."""
    definicions = notes_peu.definicions(text)
    if not definicions:
        return text
    contingut: dict[str, str] = {}
    for d in definicions:
        contingut.setdefault(d.etiqueta, text[d.text : d.fi])
    numeros: dict[str, int] = {}
    marques = [m for m in notes_peu.marques(text) if m.etiqueta in contingut]
    for m in marques:
        numeros.setdefault(m.etiqueta, len(numeros) + 1)
    for d in definicions:
        numeros.setdefault(d.etiqueta, len(numeros) + 1)
    canvis = [(m.inici, m.fi, f"<sup>{numeros[m.etiqueta]}</sup>") for m in marques]
    canvis += [(d.inici, d.fi, "") for d in definicions]
    cos = re.sub(r"\n{3,}", "\n\n", _aplica(text, sorted(canvis))).strip("\n")
    notes = [
        f"{n}. " + _sagna(contingut[etiqueta].strip())
        for etiqueta, n in sorted(numeros.items(), key=lambda e: e[1])
    ]
    return f"{cos}\n\n* * *\n\n" + "\n".join(notes)


def _sagna(text: str) -> str:
    """Les línies que continuen una nota, dins de l'element de la llista."""
    linies = [re.sub(r"^(?: {4}|\t)", "", l) for l in text.split("\n")]
    return "\n".join([linies[0]] + [("   " + l) if l.strip() else "" for l in linies[1:]])


def _escapa(text: str) -> str:
    return _RE_ESPECIALS.sub(r"\\\1", text)
