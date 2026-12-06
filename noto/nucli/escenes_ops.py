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


# ------------------------------------------------------------ entre fitxers (§27)

HERETATS = ("pov", "lloc", "data", "personatges", "estat")  # la sinopsi del capítol no és la de l'escena


def _text(c) -> str:
    """El text del capítol, amb salts `\\n`."""
    return c.document.text().replace("\r\n", "\n")


def _amb_salt(c, text: str) -> str:
    return text.replace("\n", "\r\n") if c.document.salt == "\r\n" else text


def _valor(cap, camp: str) -> str:
    if camp == "personatges":
        return ", ".join(cap.llista(camp))
    return (cap.text_de(camp) or "").strip()


def fes_explicites(bloc: str, de, a) -> str:
    """Al bloc d'una escena (comença pel `###`), escriu els camps que heretava de la capçalera
    `de` i que la capçalera `a` té diferents, perquè no canviïn en passar de capítol."""
    from . import metadades as md  # aquí: metadades depèn de gestio

    for camp in HERETATS:
        escena = analitza(bloc).escenes[0]
        if camp in (escena.metadades or {}):
            continue
        vell = _valor(de, camp)
        if vell and vell != _valor(a, camp):
            bloc = md.posa_escena(bloc, escena, camp, vell)
    return bloc


def _nucli(text: str, inici: int, fi: int) -> str:
    return text[inici:fi].rstrip("\n")


def _treu(text: str, desp: int, inici: int, fi: int, fins_al_final: bool) -> str:
    """El text sense [inici, fi). Si és el final del contingut, el que hi havia abans es queda
    sense línies buides de més, amb el salt final de sempre."""
    if not fins_al_final:
        return text[:inici] + text[fi:]
    abans = text[:inici].rstrip("\n")
    final = text[fi:] or "\n"
    if len(abans) < desp:  # no queda res al cos
        return text[:desp]
    return abans + final


def _al_final(text: str, blocs: list[str]) -> str:
    desp = Document.de_text(text).desplacament
    fi = len(text.rstrip("\n"))
    abans = text[:fi] if fi > desp else text[:desp]
    sep = "\n\n" if abans[desp:].strip() else ("\n" if desp and not abans.endswith("\n\n") else "")
    return abans + sep + "\n\n".join(blocs) + (text[fi:] if fi > desp and text[fi:] else "\n")


def _al_principi(text: str, blocs: list[str]) -> str:
    """Davant de la primera escena (després del preàmbul)."""
    _desp, escenes, _fi = _estructura(text)
    if not escenes:
        return _al_final(text, blocs)
    p = escenes[0].inici
    abans = text[:p]
    if abans.strip() and not abans.endswith("\n\n"):
        abans += "\n" if abans.endswith("\n") else "\n\n"
    return abans + "\n\n".join(blocs) + "\n\n" + text[p:]


def mou_a_capitol(origen, index: int, desti, al_principi: bool = False) -> dict:
    """L'escena `index` d'`origen` passa al final de `desti` (o davant de la primera escena).
    Torna {capítol: text nou} (amb el salt de línia de cada fitxer)."""
    if origen is desti:
        raise NoEsPot(N_("és el mateix capítol"))
    text = _text(origen)
    desp, escenes, fi = _estructura(text)
    if not 0 <= index < len(escenes):
        raise NoEsPot(N_("no hi ha cap escena"))
    e = escenes[index]
    ultima = index == len(escenes) - 1
    bloc = fes_explicites(_nucli(text, e.inici, e.fi), origen.capcalera, desti.capcalera)
    nou_origen = _treu(text, desp, e.inici, e.fi, ultima)
    afegeix = _al_principi if al_principi else _al_final
    return {origen: _amb_salt(origen, nou_origen), desti: _amb_salt(desti, afegeix(_text(desti), [bloc]))}


TREU_EN_DIVIDIR = ("sinopsi", "objectiu", "tancat")  # del capítol, no de les escenes


def _preambul(doc: Document) -> str:
    """El preàmbul del cos, sense la línia del títol `#`."""
    estructura = analitza(doc.cos)
    preambul = doc.cos[: estructura.preambul_fi]
    if estructura.titol_lloc is not None:
        a, _b = estructura.titol_lloc
        inici = preambul.rfind("\n", 0, a) + 1
        fi = preambul.find("\n", a)
        preambul = preambul[:inici] + (preambul[fi + 1:] if fi >= 0 else "")
    return preambul


def divideix_capitol(capitol, index: int, titol: str, id_: str) -> tuple[str, str]:
    """Les escenes des de `index` fins al final, a un capítol nou. Torna (el text nou del
    capítol, el text del nou, amb salts `\\n`). El nou té la capçalera del capítol amb `id` i
    `titol` nous i sense `TREU_EN_DIVIDIR`: les escenes hereten el mateix que abans."""
    from .capcalera import Capcalera

    titol = titol_valid(titol)
    text = _text(capitol)
    doc = Document.de_text(text)
    desp, escenes, fi = _estructura(text)
    if not 0 <= index < len(escenes):
        raise NoEsPot(N_("no hi ha cap escena"))
    if index == 0 and not _preambul(doc).strip():
        raise NoEsPot(N_("hi aniria tot el capítol: n'hi ha prou de canviar-li el títol"))
    blocs = _nucli(text, escenes[index].inici, fi)
    nou_origen = _treu(text, desp, escenes[index].inici, fi, True)
    cap = Capcalera(list(Document.de_text(text).capcalera.linies))
    for clau in TREU_EN_DIVIDIR:
        cap.treu(clau)
    cap.posa("id", id_)
    cap.posa("titol", titol)
    cos = (f"\n# {titol}\n\n" if analitza(doc.cos).titol is not None else "\n") + blocs + "\n"
    return _amb_salt(capitol, nou_origen), cap.text() + cos


def uneix(capitol, seguent) -> str:
    """Les escenes de `seguent` al final de `capitol`; el seu preàmbul, si té text, es torna
    una escena amb el títol del capítol. Torna el text nou de `capitol`."""
    text = _text(seguent)
    _desp, escenes, fi = _estructura(text)
    preambul = _preambul(Document.de_text(text))
    blocs = []
    if preambul.strip():
        blocs.append(f"### {titol_valid(seguent.titol)}\n\n" + preambul.strip("\n"))
    for e in escenes:
        blocs.append(_nucli(text, e.inici, e.fi))
    if not blocs:
        raise NoEsPot(N_("el capítol següent és buit"))
    blocs = [fes_explicites(b, seguent.capcalera, capitol.capcalera) for b in blocs]
    return _amb_salt(capitol, _al_final(_text(capitol), blocs))


def enllacos_a(projecte, capitol, titols: list[str]) -> list:
    """Els `[[capítol#escena]]` del projecte (i els `[[#escena]]` del mateix capítol) que porten
    a aquestes escenes de `capitol`: deixarien d'anar-hi si l'escena canvia de capítol.
    [(element, enllaç)]."""
    noms = {t.casefold() for t in titols}
    trobats = []
    for e in projecte.elements():
        for enllac in e.enllacos:
            if not enllac.seccio or enllac.seccio.casefold() not in noms:
                continue
            desti = projecte.resol(enllac.desti) if enllac.desti else e
            if desti is capitol:
                trobats.append((e, enllac))
    return trobats
