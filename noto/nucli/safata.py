"""La safata i els moviments del Pla del llibre (`01 - Format.md`, §37), sense Qt.

A `safata/` hi ha les peces que encara no se sap on van: els capítols apartats, amb el fitxer
sencer, i `escenes-soltes.md`, amb les escenes. Per al projecte, i per a Fàbula, és un grup de
fitxes més: no es compila ni compta al manuscrit.

Un moviment del Pla es recorda com el nom i el text que tenien els fitxers abans i després
(`Moviment`). Desfer-lo és tornar-los a deixar com eren, si ningú no els ha tocat.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..i18n import _
from . import cessio, fitxer, gestio, reanomena, versions
from .document import Document
from .noms import nom_lliure, ordre_natural, treu_prefix
from .projecte import MANUSCRIT, Capitol, Element, Fitxa, Projecte, clau_de_grup

SAFATA = "safata"
SOLTES = "escenes-soltes.md"
# El títol del fitxer de les escenes, en l'idioma del projecte (P12), com els estats.
TITOL_SOLTES = {"ca": "Escenes soltes", "es": "Escenas sueltas"}


def _grup(p: Projecte) -> list[Fitxa]:
    if SAFATA not in p.grups:
        (p.arrel / SAFATA).mkdir(exist_ok=True)
        p.grups[SAFATA] = []
        p.grups = dict(sorted(p.grups.items(), key=lambda kv: clau_de_grup(kv[0])))
    return p.grups[SAFATA]


def es_soltes(element: Element) -> bool:
    return element.grup == SAFATA and element.cami.name.casefold() == SOLTES


def capitols(p: Projecte) -> list[Fitxa]:
    """Els capítols apartats."""
    return [f for f in p.grups.get(SAFATA, []) if not es_soltes(f)]


def soltes(p: Projecte, crea: bool = False) -> Fitxa | None:
    """El fitxer de les escenes soltes; amb `crea`, el fa si no hi és."""
    trobat = next((f for f in p.grups.get(SAFATA, []) if es_soltes(f)), None)
    if trobat is None and crea:
        llista = _grup(p)
        cami = p.arrel / SAFATA / SOLTES
        titol = TITOL_SOLTES.get(gestio.codi_idioma(p.idioma), TITOL_SOLTES["ca"])
        fitxer.desa(cami, f"---\nid: {p.nou_id()}\ntitol: {titol}\n---\n", empremta=None)
        trobat = Fitxa.llegeix(cami, p.arrel, SAFATA)
        llista.append(trobat)
        _ordena(p)
        p.invalida_index()
    return trobat


def _ordena(p: Projecte) -> None:
    for llista in (p.capitols, p.grups.get(SAFATA, [])):
        llista.sort(key=lambda e: ordre_natural(e.cami.name))


def _canvia_de_grup(p: Projecte, vell: Element, relatiu: str) -> Element:
    """El fitxer de `vell` ja és a `relatiu`, en un altre grup: l'element nou, a la seva llista,
    i les instantànies, al costat de les del grup nou."""
    grup = relatiu.split("/")[0]
    versions.mou(p.arrel, vell.relatiu, relatiu, vell.id)
    nou = (Capitol if grup == MANUSCRIT else Fitxa).llegeix(p.arrel / relatiu, p.arrel, grup)
    nou.identitat = identitat(vell)
    (p.capitols if vell.grup == MANUSCRIT else p.grups[vell.grup]).remove(vell)
    (p.capitols if grup == MANUSCRIT else _grup(p)).append(nou)
    return nou


def _comprova(element: Element) -> None:
    if element.modificat:
        raise gestio.CalDesar(element.relatiu)


def aparta(p: Projecte, capitol: Capitol) -> Fitxa:
    """El capítol, amb el fitxer sencer, a la safata. El nom hi va sense el número d'ordre."""
    _comprova(capitol)
    cessio.comprova(capitol.cami)
    _grup(p)
    desti = nom_lliure(p.arrel / SAFATA, treu_prefix(capitol.cami.stem))
    relatiu = f"{SAFATA}/{desti.name}"
    reanomena.reanomena(p.arrel, [(capitol.relatiu, relatiu)])
    nou = _canvia_de_grup(p, capitol, relatiu)
    _ordena(p)
    p.invalida_index()
    return nou


def torna(p: Projecte, fitxa: Fitxa, posicio: int | None = None) -> Capitol:
    """Un capítol de la safata, al manuscrit, a `posicio` (per defecte, al final)."""
    _comprova(fitxa)
    cessio.comprova(fitxa.cami)
    n = gestio.prefix_per(p, posicio)
    (p.arrel / MANUSCRIT).mkdir(exist_ok=True)
    desti = nom_lliure(p.arrel / MANUSCRIT, f"{n}-{treu_prefix(fitxa.cami.stem)}")
    relatiu = f"{MANUSCRIT}/{desti.name}"
    reanomena.reanomena(p.arrel, [(fitxa.relatiu, relatiu)])
    nou = _canvia_de_grup(p, fitxa, relatiu)
    _ordena(p)
    p.invalida_index()
    return nou


# ------------------------------------------------------------ desfer


class NoEsPotDesfer(ValueError):
    """Algun fitxer ha canviat des del moviment; el missatge diu quin."""


@dataclass(frozen=True)
class Canvi:
    id_: str | None
    relatiu: tuple[str, str]  # abans i després
    text: tuple[str, str]


@dataclass(frozen=True)
class Moviment:
    nom: str
    canvis: tuple[Canvi, ...]


def identitat(element: Element) -> object:
    """El mateix document encara que, en canviar de grup, sigui un altre objecte."""
    return getattr(element, "identitat", element)


def estat(p: Projecte) -> dict[object, tuple[str, str]]:
    """El nom i el text (el del disc) de cada document, per comparar abans i després."""
    return {identitat(e): (e.relatiu, e.original) for e in p.elements()}


def moviment(p: Projecte, nom: str, abans: dict[object, tuple[str, str]]) -> Moviment | None:
    """El que ha canviat des d'`abans`; None, si no ha canviat res."""
    canvis = []
    for e in p.elements():
        vell = abans.get(identitat(e))
        if vell is not None and vell != (e.relatiu, e.original):
            canvis.append(Canvi(e.id, (vell[0], e.relatiu), (vell[1], e.original)))
    return Moviment(nom, tuple(canvis)) if canvis else None


def aplica(p: Projecte, m: Moviment, refes: bool = False) -> tuple[list[Element], dict[Element, Element]]:
    """Desfà el moviment (o el torna a fer). Abans de tocar res comprova que els fitxers són com
    els va deixar. Un que només havia canviat de nom pot tenir text nou: el conserva.

    Torna els documents amb el text canviat i els que són un altre objecte, {vell: nou}."""
    de, a = (0, 1) if refes else (1, 0)
    per_nom = {e.relatiu: e for e in p.elements()}
    passos = []
    for c in m.canvis:
        e = per_nom.get(c.relatiu[de])
        if e is None or e.id != c.id_ or not e.cami.is_file():
            raise NoEsPotDesfer(_("{} ja no hi és").format(c.relatiu[de]))
        cessio.comprova(e.cami)
        nou_text = c.text[a] if c.text[a] != c.text[de] else None
        if e.modificat or (nou_text is not None and (e.original != c.text[de] or e.ha_canviat_al_disc())):
            raise NoEsPotDesfer(_("«{}» ha canviat després").format(e.titol))
        if nou_text is not None and isinstance(e, Capitol) and e.tancat:
            raise NoEsPotDesfer(_("«{}» és bloquejat").format(e.titol))
        passos.append((e, c.relatiu[a], nou_text))
    marxen = {e.relatiu.casefold() for e, _r, _t in passos}
    for e, relatiu, _text in passos:
        if relatiu != e.relatiu and relatiu.casefold() not in marxen and (p.arrel / relatiu).exists():
            raise NoEsPotDesfer(_("ja hi ha un fitxer amb el nom {}").format(relatiu))

    # Primer els textos que creixen: si falla a mig camí, una escena queda repetida, no perduda.
    textos = [(e, t) for e, _r, t in passos if t is not None]
    for e, text in sorted(textos, key=lambda x: len(x[0].original) - len(x[1])):
        vell = e.document
        e.document = Document.de_text(text)
        try:
            e.desa()
        except Exception:
            e.document = vell
            raise
    noms = [(e, r) for e, r, _t in passos if r != e.relatiu]
    for _e, relatiu in noms:
        (p.arrel / relatiu).parent.mkdir(exist_ok=True)
    reanomena.reanomena(p.arrel, [(e.relatiu, r) for e, r in noms])
    nous = {}
    for e, relatiu in noms:
        if relatiu.split("/")[0] == e.grup:
            e.reubica(p.arrel / relatiu)
        else:
            nous[e] = _canvia_de_grup(p, e, relatiu)
    _ordena(p)
    p.invalida_index()
    return [nous.get(e, e) for e, _t in textos], nous
