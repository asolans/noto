"""Crear, dividir i moure escenes dins d'un capítol (`01 - Format.md`, §27).

Sense Qt: cada operació rep el text sencer del capítol (capçalera inclosa, amb
salts `\\n`, com a l'editor) i torna el text nou i on ha de quedar el cursor. La
interfície el posa a l'editor en un sol pas de desfer. Fàbula no té operacions
d'escena; moure fa com l'esquema de Phileas (`outline_move`): intercanvia dos
blocs i deixa al final les línies buides del final del document.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..i18n import N_
from . import paragrafs as pg
from .document import Document
from .escenes import Escena, analitza
from .marques import zones

class NoEsPot(ValueError):
    """L'operació no es pot fer aquí; el missatge diu per què."""


@dataclass(frozen=True)
class Resultat:
    text: str
    cursor: int  # on ha de quedar el cursor, al text nou


def _estructura(text: str) -> tuple[int, list[Escena], int]:
    """(on comença el cos, les escenes amb posicions al text sencer, on acaba el contingut)."""
    desp = Document.de_text(text).desplacament
    escenes = analitza(text[desp:]).escenes
    for e in escenes:
        e.inici += desp
        e.fi += desp
    fi = len(text.rstrip("\n"))
    if escenes:
        escenes[-1].fi = max(fi, escenes[-1].inici)
    return desp, escenes, fi


def titol_valid(titol: str) -> str:
    titol = " ".join(titol.split())
    if not titol:
        raise NoEsPot(N_("cal un títol"))
    return titol


def _insereix(text: str, p: int, titol: str, desp: int, linia_buida: bool = True) -> Resultat:
    """Escriu `### títol` a `p`, separat del que hi ha abans. Amb `linia_buida`, a sota hi
    deixa una línia on escriure, separada del que ve després."""
    abans, despres = text[:p], text[p:]
    if p > desp and abans[desp:].strip():
        if not abans.endswith("\n"):
            abans += "\n\n"
        elif not abans.endswith("\n\n"):
            abans += "\n"
    nou = f"### {titol}\n\n"
    cursor = len(abans) + len(nou)
    if despres.strip() and linia_buida:
        nou += "\n\n"
    elif despres.startswith("\n") and not despres.startswith("\n\n"):
        despres = despres[1:]  # el salt final ja el porta el títol
    return Resultat(abans + nou + despres, cursor)


def index_a(escenes: list[Escena], pos: int) -> int | None:
    """L'escena on és `pos`, o None si és al preàmbul."""
    trobada = None
    for i, e in enumerate(escenes):
        if e.inici <= pos:
            trobada = i
    return trobada


def nova(text: str, pos: int, titol: str) -> Resultat:
    """Escena nova després de la del cursor (o abans de la primera, des del preàmbul)."""
    titol = titol_valid(titol)
    desp, escenes, fi = _estructura(text)
    i = index_a(escenes, pos)
    if not escenes:
        p = fi if fi > desp else len(text)
    elif i is None:
        p = escenes[0].inici
    else:
        p = escenes[i + 1].inici if i + 1 < len(escenes) else fi
    return _insereix(text, max(p, desp), titol, desp)


def _inici_paragraf(text: str, pos: int, limit: int) -> int:
    """L'inici de la primera línia del paràgraf (línies seguides no buides) on és `pos`."""
    inici = text.rfind("\n", 0, pos) + 1
    if not text[inici:text.find("\n", inici) if "\n" in text[inici:] else len(text)].strip():
        raise NoEsPot(N_("el cursor ha de ser en un paràgraf"))
    while inici > limit:
        anterior = text.rfind("\n", 0, inici - 1) + 1
        if not text[anterior:inici - 1].strip():
            break
        inici = anterior
    return max(inici, limit)


def divideix(text: str, pos: int, titol: str) -> Resultat:
    """`### títol` davant del paràgraf del cursor: el que ve després és una escena nova."""
    titol = titol_valid(titol)
    desp, escenes, _fi = _estructura(text)
    if pos < desp:
        raise NoEsPot(N_("el cursor és a la capçalera"))
    i = index_a(escenes, pos)
    limit = escenes[i].inici if i is not None else desp
    p = _inici_paragraf(text, pos, limit)
    linia = text[p:text.find("\n", p) if "\n" in text[p:] else len(text)]
    if i is not None:
        e = escenes[i]
        primer = (e.meta_fi + desp) if e.meta_fi is not None else text.find("\n", e.inici) + 1
        if p == e.inici or not text[primer:p].strip():
            raise NoEsPot(N_("ja és l'inici de l'escena"))
    if pg.base(pg.tipus(linia, pg.Estat())) != pg.TEXT:
        raise NoEsPot(N_("no es pot dividir dins d'una llista, una cita, una taula, el codi o un títol"))
    if zones(text[desp:]).es_codi_de_bloc(p - desp):
        raise NoEsPot(N_("no es pot dividir dins del codi"))
    return _insereix(text, p, titol, desp, linia_buida=False)


def mou(text: str, index: int, pas: int) -> Resultat:
    """Intercanvia l'escena `index` amb la del costat (pas -1 o 1), com l'esquema de Phileas.
    Els separadors (les línies buides entre blocs) es queden al seu lloc; si entre dos
    blocs no n'hi havia, n'hi posa un (§4 bis). El cursor, al `###` de l'escena moguda."""
    _desp, escenes, _fi = _estructura(text)
    if not 0 <= index < len(escenes):
        raise NoEsPot(N_("no hi ha cap escena"))
    altra = index + pas
    if not 0 <= altra < len(escenes):
        raise NoEsPot(N_("és la primera escena del capítol") if pas < 0 else N_("és l'última escena del capítol"))
    a, b = sorted((index, altra))
    ea, eb = escenes[a], escenes[b]

    def parteix(inici: int, fi: int) -> tuple[str, str]:
        tros = text[inici:fi]
        nucli = tros.rstrip("\n")
        return nucli, tros[len(nucli):]

    nucli_a, sep_a = parteix(ea.inici, ea.fi)
    nucli_b, sep_b = parteix(eb.inici, eb.fi)
    if len(sep_a) < 2:
        sep_a = "\n\n"
    nou = text[: ea.inici] + nucli_b + sep_a + nucli_a + sep_b + text[eb.fi:]
    cursor = ea.inici if index == b else ea.inici + len(nucli_b) + len(sep_a)
    return Resultat(nou, cursor)
