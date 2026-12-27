"""Vista de lectura: el text d'un document a punt per llegir-lo formatat (`01 - Format.md`, §24).

Un capítol es veu com quedarà compilat (§13): el mateix procés, amb les marques de
revisió acceptades, sense comentaris ni notes `%% %%` i amb les escenes separades per una
ratlla. Una fitxa, una nota del vault o `projecte.md` passen per `compila_nota`, la mateixa
neteja que en exportar-les, però els enllaços `[[…]]` continuen sent enllaços (`ESQUEMA`),
per seguir-los mentre es llegeix.

El resultat és el Markdown que entén Qt (`QTextDocument.setMarkdown`, CommonMark amb
algunes extensions de GitHub). El que Qt no fa, ho fa aquí: les notes al peu van al final,
numerades, amb la marca en superíndex; i els blocs ```` ```tasks ````, que es tornen taules
(`tasques_lectura.py`, §34).

Sense Qt. No es toca cap fitxer (P3): es treballa sobre el text que es dona.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlsplit

from . import notes_peu
from .compilacio import Opcions, _aplica, compila_capitol, compila_nota
from .etiquetes import CONSERVA
from .document import Document
from .enllacos import Enllac
from . import imatges as nucli_imatges
from . import tasques_lectura
from .marques import zones as calcula_zones
from .projecte import Capitol, Element

# Els enllaços que es poden seguir: `noto-enllac:<n>`, l'enllaç n de `Lectura.enllacos`.
ESQUEMA = "noto-enllac"
# Les imatges: `noto-imatge:<n>`, la n de `Lectura.imatges` (la vista les llegeix i les encaixa).
ESQUEMA_IMATGE = "noto-imatge"

# Resol un adjunt `![[…]]`: el fitxer d'imatge on porta, o None (§6 bis).
Resolutor = Callable[[str], "Path | None"]
# Resol una imatge `![text](destí)`: el fitxer o la imatge llegida de la xarxa (un objecte que
# la vista sap llegir), o None si no n'hi ha (o encara no ha arribat).
ResolutorMarkdown = Callable[[str], object]

_RE_ESPECIALS = re.compile(r"([\\\[\]*_`<>])")


@dataclass
class Lectura:
    text: str  # Markdown per a Qt
    enllacos: list[Enllac] = field(default_factory=list)  # els que es poden seguir
    # (fitxer, o la imatge de la xarxa d'un `![](https://…)`; mida demanada)
    imatges: list[tuple[object, str | None]] = field(default_factory=list)
    # La imatge n que és tot el text d'un enllaç (`[![](imatge)](destí)`): el destí. Qt el perd
    # en llegir el Markdown, i la vista l'hi torna a posar (`VistaLectura._enllaca_imatges`).
    enllacos_imatges: dict[int, str] = field(default_factory=dict)
    tasques: list = field(default_factory=list)  # les `Entrada` dels blocs ```tasks (`ESQUEMA_TASCA`)


def _imatges(resol: Resolutor | None, imatges: list) -> Callable[[Enllac], str | None] | None:
    """El text d'un adjunt que es veu com a imatge (`![](noto-imatge:<n>)`), o None."""
    if resol is None:
        return None

    def adjunt(l: Enllac) -> str | None:
        if l.seccio:
            return None  # un adjunt amb secció no es mostra (§6 bis)
        cami = resol(l.desti)
        if cami is None:
            return None
        imatges.append((Path(cami), l.text))
        return f"![{_alt(Path(cami).name)}]({ESQUEMA_IMATGE}:{len(imatges) - 1})"
    return adjunt


def prepara(element: Element, text: str, resol: Resolutor | None = None,
            resol_md: ResolutorMarkdown | None = None,
            tasques: tasques_lectura.FontTasques | None = None) -> Lectura:
    """El document `element` amb el contingut `text` (el del disc), a punt per llegir. Amb
    `resol`, les imatges `![[…]]` que es troben s'hi veuen; amb `resol_md`, les `![](…)`.
    Amb `tasques`, els blocs ```tasks es tornen taules; sense, es queden com són."""
    if isinstance(element, Capitol):
        lectura = de_capitol(element, text, resol)
    else:
        lectura = de_nota(element, text, resol)
    if resol_md is not None:
        lectura.text = imatges_markdown(lectura.text, resol_md, lectura.imatges, lectura.enllacos_imatges)
    if tasques is not None:
        lectura.text = tasques_lectura.posa(lectura.text, tasques, lectura.tasques)
    return lectura


def imatges_markdown(text: str, resol: ResolutorMarkdown, imatges: list,
                     enllacos: dict[int, str] | None = None) -> str:
    """Les imatges `![text](destí)` que `resol` troba, com les `![[…]]`: `![text](noto-imatge:<n>)`,
    perquè la vista les llegeixi i les encaixi (§24). Les que no, es queden com són. No es
    toquen les del codi. Sense text, hi va el nom del fitxer: Qt no mostra una imatge sense
    text alternatiu. D'una que és tot el text d'un enllaç, `enllacos` en rep el destí."""
    if "](" not in text:
        return text
    zones = calcula_zones(text)
    canvis = []
    inici_linia = 0
    for linia in text.split("\n"):
        for m in nucli_imatges.markdown(linia):
            on = inici_linia + m.inici
            if zones.a(on) is not None:
                continue
            font = resol(m.desti)
            if font is None:
                continue
            imatges.append((font, m.mida))
            alt = (m.text.rpartition("|")[0] if m.mida is not None else m.text).strip() or _nom_imatge(m.desti)
            if enllacos is not None and m.inici > 0 and linia[m.inici - 1] == "[" \
                    and (desti := _RE_DESTI_ENLLAC.match(linia, m.fi)):
                enllacos[len(imatges) - 1] = desti.group("desti")
            canvis.append((on, inici_linia + m.fi, f"![{_alt(alt)}]({ESQUEMA_IMATGE}:{len(imatges) - 1})"))
        inici_linia += len(linia) + 1
    return _aplica(text, canvis) if canvis else text


_RE_DESTI_ENLLAC = re.compile(r"\]\(\s*<?(?P<desti>(?:[^\s()<>]|\([^\s()<>]*\))+)")


def _nom_imatge(desti: str) -> str:
    """El nom del fitxer d'una imatge (d'una adreça, sense la consulta), o «imatge»."""
    cami = urlsplit(desti.strip()).path if nucli_imatges.es_de_la_xarxa(desti) else desti
    return Path(unquote(cami).replace("\\", "/")).name or "imatge"


def de_capitol(capitol: Capitol, text: str, resol: Resolutor | None = None) -> Lectura:
    """Com quedarà compilat (§13), amb el títol del capítol i les notes al final."""
    copia = copy.copy(capitol)  # el model no es toca: el text pot ser el del disc
    copia.document = Document.de_text(text)
    copia._cau = None
    imatges: list = []
    # Les etiquetes es veuen com són: la vista és per llegir el document, no el llibre (§30).
    cos = compila_capitol(copia, Opcions(etiquetes=CONSERVA), notes=[0], adjunt=_imatges(resol, imatges))
    return Lectura(notes_al_final(cos), imatges=imatges)


def de_nota(element: Element, text: str, resol: Resolutor | None = None) -> Lectura:
    """Una fitxa o una nota: la neteja de la compilació (`compila_nota`), amb el títol si el
    cos no en porta cap i els enllaços `[[…]]` que es poden seguir."""
    enllacos: list[Enllac] = []
    imatges: list = []

    def enllac(l: Enllac) -> str:
        enllacos.append(l)
        return f"[{_escapa(l.visible)}]({ESQUEMA}:{len(enllacos) - 1})"

    cos = compila_nota(element, text, enllac=enllac, adjunt=_imatges(resol, imatges))
    return Lectura(notes_al_final(cos), enllacos, imatges)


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


def _alt(text: str) -> str:
    """El text alternatiu d'una imatge, sense els signes de Markdown (un espai al seu lloc):
    escapats, Qt el parteix en trossos i posa la imatge una vegada per tros."""
    return " ".join(_RE_ESPECIALS.sub(" ", text).split()) or "imatge"
