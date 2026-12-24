"""Idees: fitxes curtes del grup `idees/`, creades mentre es llegeix (`01 - Format.md`, §20).

Una idea és una fitxa com les altres, feta amb la plantilla del grup (`plantilles/idea.md`
si el projecte en té; si no, la de fàbrica). La capçalera diu d'on ve (`font`, un enllaç al
lloc exacte: la pàgina d'un PDF, el capítol d'un EPUB, l'apartat d'una nota) i si ja s'ha fet
servir (`utilitzada`); el cos porta el text de la idea i la cita, si se n'ha triat una.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..i18n import _
from . import gestio, seccions
from .cita import seccio_neta
from .projecte import Fitxa, Projecte

GRUP = "idees"
PARAULES_TITOL = 8
LLARGADA_TITOL = 60

_RE_ENLLAC = re.compile(r"\[\[([^\[\]]+)\]\]")
_RE_MARCATGE = re.compile(r"[#>*_`\[\]|]+")


@dataclass
class Idea:
    titol: str = ""
    text: str = ""
    cita: str = ""
    font: str = ""  # l'enllaç sencer (`[[…]]`) o un nom: els claudàtors s'hi posen en escriure-la
    etiquetes: list[str] = field(default_factory=list)


def enllac(nom: str) -> str:
    """`[[nom]]`, com un enllaç d'Obsidian a la capçalera; un enllaç sencer, tal com és. Buit si
    no hi ha nom."""
    nom = nom.strip()
    if _RE_ENLLAC.fullmatch(nom):
        return nom
    nom = " ".join(nom.replace("[", "").replace("]", "").replace("|", " ").split())
    return f"[[{nom}]]" if nom else ""


def enllac_a_seccio(desti: str, seccio: str = "") -> str:
    """`[[desti#seccio]]`, o `[[desti]]` sense secció."""
    seccio = seccio_neta(seccio)
    return f"[[{desti}#{seccio}]]" if seccio else enllac(desti)


def font_visible(font: str) -> str:
    """Com es llegeix la font: el text de l'enllaç o, si no en porta, `Nota › Apartat`."""
    m = _RE_ENLLAC.fullmatch(font.strip())
    if m is None:
        return font
    desti, _barra, text = m.group(1).partition("|")
    if text.strip():
        return text.strip()
    desti, _coixinet, seccio = desti.partition("#")
    return f"{desti} › {seccio}" if seccio else desti


def cita(text: str) -> str:
    """El text seleccionat com a cita de Markdown: cada línia amb `> `."""
    linies = text.replace("\r\n", "\n").replace(" ", "\n").strip("\n").split("\n")
    if not any(l.strip() for l in linies):
        return ""
    return "\n".join(f"> {l}".rstrip() for l in linies)


def titol_per_defecte(text: str, cita_: str = "") -> str:
    """Les primeres paraules de la idea (o, si no n'hi ha, de la cita)."""
    for font in (text, cita_):
        for linia in font.replace(" ", "\n").splitlines():
            paraules = _RE_MARCATGE.sub(" ", linia).split()
            if not paraules:
                continue
            titol = " ".join(paraules[:PARAULES_TITOL])
            if len(titol) > LLARGADA_TITOL:
                titol = titol[:LLARGADA_TITOL].rsplit(" ", 1)[0] or titol[:LLARGADA_TITOL]
            return titol.rstrip(".,;:")
    return ""


def seccio_a(text: str, posicio: int, titol: str | None = None) -> str:
    """El títol de la capçalera (`#`…`######`) sota la qual és `posicio`. Si és la del títol del
    document, no compta: no diu res que no digui la font."""
    trobada = ""
    for inici, nom in seccions.capcaleres(text):
        if inici > posicio:
            break
        trobada = nom
    if titol is not None and trobada.casefold() == titol.strip().casefold():
        return ""
    return trobada


def nova_idea(p: Projecte, idea: Idea, avui: str | None = None) -> Fitxa:
    """Crea la fitxa de la idea a `idees/` (la carpeta, si no hi és) i la torna."""
    titol = idea.titol.strip() or titol_per_defecte(idea.text, idea.cita)
    if not titol:
        raise ValueError(_("la idea és buida"))
    camps = {
        "font": enllac(idea.font),
        "tags": [e for e in (" ".join(e.split()) for e in idea.etiquetes) if e],
    }
    cos = {"text": idea.text.replace("\r\n", "\n").strip(), "cita": cita(idea.cita)}
    return gestio.nova_fitxa(p, GRUP, titol, camps=camps, cos=cos, avui=avui)
