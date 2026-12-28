"""Dades del projecte: les claus de `projecte.md` (`01 - Format.md`, §3 bis).

Cada camp és una clau de la capçalera: canviar-ne un toca només la seva línia
(P3) i buidar-lo la treu, llevat del títol, que no pot quedar buit. La llista
d'estats es pot reordenar, ampliar, retallar i canviar de nom; un canvi de nom
es propaga a l'`estat:` dels capítols, de les fitxes i de les escenes que el fan
servir, amb una instantània de cada fitxer abans de tocar-lo (P4). La llista no
pot quedar buida: sense `estats:`, Fàbula fa servir els de fàbrica.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..i18n import _
from . import cessio, fitxer, sinopsi, versions
from .document import Document
from . import dates
from .escenes import analitza
from .gestio import CalDesar
from .metadades import ValorNoValid, posa_escena
from .projecte import VALORS_SI, Capitol, CapitolTancat, Element, Projecte

# L'ordre és el del diàleg. `subtitol` i `sinopsi` són de Noto **(provisional)**.
CAMPS = ("titol", "subtitol", "autor", "idioma", "objectiu", "data-limit", "sinopsi")

# `ca`, `es`, `en-GB`, `ca_ES`: un codi d'idioma, no un nom.
_RE_IDIOMA = re.compile(r"[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{1,8})*")
# Un estat va a la llista de `projecte.md`, a `estat:` i al comentari d'una escena.
_PROHIBITS_ESTAT = (",", ";", "-->", "[", "]")


def normalitza(camp: str, valor: str) -> str:
    """Comprova i neteja el valor d'un camp. Torna `""` per a un camp buit."""
    if camp not in CAMPS:
        raise ValorNoValid(_("camp del projecte desconegut: {}").format(camp))
    # Una sola línia (P2); els paràgrafs de la sinopsi, amb `¶` (§12 bis).
    valor = sinopsi.per_desar(str(valor)) if camp == "sinopsi" else " ".join(str(valor).split())
    if not valor:
        if camp == "titol":
            raise ValorNoValid(_("el projecte ha de tenir un títol"))
        return ""
    if camp == "idioma" and not _RE_IDIOMA.fullmatch(valor):
        raise ValorNoValid(_("l'idioma ha de ser un codi com «ca», «es» o «en-GB»: {}").format(valor))
    if camp == "objectiu":
        if not valor.isdigit() or int(valor) <= 0:
            raise ValorNoValid(_("l'objectiu ha de ser un nombre de paraules: {}").format(valor))
        valor = str(int(valor))
    if camp == "data-limit":
        if dates.iso(valor) is None:
            raise ValorNoValid(_("no és una data: {} (escriu-la com 2027-06-30, 30/06/2027 o 30 de juny de 2027; "
                                 "o només el mes o l'any)").format(valor))
        valor = dates.iso(valor)
    return valor


def normalitza_estats(estats: list[str]) -> list[str]:
    """Sense buits, sense repetits i sense els caràcters que trencarien una llista o una escena."""
    nets: list[str] = []
    for e in estats:
        e = " ".join(str(e).split())
        if not e:
            continue
        for c in _PROHIBITS_ESTAT:
            if c in e:
                raise ValorNoValid(_("un estat no pot contenir «{}»: {}").format(c, e))
        if e in nets:
            raise ValorNoValid(_("l'estat «{}» hi és dues vegades").format(e))
        nets.append(e)
    if not nets:
        raise ValorNoValid(_("el projecte ha de tenir almenys un estat"))
    return nets


def valors(p: Projecte) -> dict[str, str]:
    """El que hi ha ara a `projecte.md`, camp per camp (el títol, el de la capçalera)."""
    cap = p.capcalera
    return {c: cap.text_de(c) or "" for c in CAMPS}


# ------------------------------------------------------------ estats


@dataclass
class Us:
    """Un lloc on s'escriu un estat: un capítol, una fitxa o una escena d'un capítol."""

    element: Element
    escena: int | None = None  # índex de l'escena; None és la capçalera


def tancat(element: Element) -> bool:
    """Fàbula també tanca les fitxes (`tancat: si`): un canvi d'estat les respecta igual."""
    return (element.capcalera.text_de("tancat") or "").strip() in VALORS_SI


def usos(p: Projecte, estats) -> dict[str, list[Us]]:
    """On s'escriu cadascun d'aquests estats (no on s'hereta)."""
    estats = set(estats)
    trobats: dict[str, list[Us]] = {}
    for el in p.elements():
        e = el.capcalera.text_de("estat")
        if e in estats:
            trobats.setdefault(e, []).append(Us(el))
        if isinstance(el, Capitol):
            for i, escena in enumerate(el.escenes):
                e = (escena.metadades or {}).get("estat")
                if e in estats:
                    trobats.setdefault(e, []).append(Us(el, i))
    return trobats


@dataclass
class Pla:
    """Què farà un canvi de la llista d'estats, abans de fer-lo."""

    estats: list[str]
    noms: dict[str, str]  # nom antic → nom nou, només els que canvien
    trets: dict[str, list[Us]] = field(default_factory=dict)  # estats que surten de la llista i encara s'usen
    fitxers: list[Element] = field(default_factory=list)  # capítols i fitxes que es reescriuran

    @property
    def tancats(self) -> list[Element]:
        return [e for e in self.fitxers if tancat(e)]


def planifica(p: Projecte, estats: list[str], noms: dict[str, str] | None = None) -> Pla:
    """`estats` és la llista nova; `noms`, els canvis de nom (antic → nou) de la llista d'ara.

    Un canvi de nom es pot encadenar amb un altre (`a → b` i `b → a`): s'aplica tot
    alhora. Un estat que surt de la llista no es canvia enlloc: els fitxers que el
    fan servir el conserven i es marca com a desconegut (§3).
    """
    estats = normalitza_estats(estats)
    abans = p.estats
    noms = {a: " ".join(n.split()) for a, n in (noms or {}).items() if a != " ".join(n.split())}
    for antic, nou in noms.items():
        if antic not in abans:
            raise ValorNoValid(_("l'estat «{}» no és a la llista").format(antic))
        if nou not in estats:
            raise ValorNoValid(_("l'estat nou «{}» no és a la llista nova").format(nou))
    trets = [e for e in abans if e not in estats and e not in noms]
    trobats = usos(p, [*noms, *trets])
    ordre = p.elements()
    fitxers: list[Element] = []
    for antic in noms:
        for us in trobats.get(antic, []):
            if us.element not in fitxers:
                fitxers.append(us.element)
    fitxers.sort(key=ordre.index)
    return Pla(estats, noms, {e: trobats[e] for e in trets if e in trobats}, fitxers)


def _renomena(element: Element, noms: dict[str, str]) -> Document:
    doc = Document.de_text(element.document.text())
    estat = doc.capcalera.text_de("estat")
    if estat in noms:
        doc.capcalera.posa("estat", noms[estat])
    if not isinstance(element, Capitol):
        return doc
    # De l'última escena a la primera, perquè les posicions de les anteriors no es moguin.
    for escena in reversed(analitza(doc.cos).escenes):
        e = (escena.metadades or {}).get("estat")
        if e in noms:
            doc.cos = posa_escena(doc.cos, escena, "estat", noms[e], doc.salt)
    return doc


# ------------------------------------------------------------ al disc


def _prepara(element) -> None:
    """Abans de tocar-lo: sense canvis pendents i tal com és al disc."""
    if element.modificat:
        raise CalDesar(element.relatiu)
    if element.ha_canviat_al_disc():
        element.recarrega()


def _desa(p: Projecte, element, doc: Document, permet_tancat: bool = False) -> None:
    # P4: abans de canviar metadades, sempre una instantània (com en canviar el títol, §11).
    element.instantania = versions.desa(p.arrel, element.relatiu, fitxer.codifica(element.original, element.bom))
    element.document = doc
    if isinstance(element, Capitol):
        element.desa(permet_tancat=permet_tancat)
    else:
        element.desa()


def aplica(
    p: Projecte,
    camps: dict[str, str] | None = None,
    estats: list[str] | None = None,
    noms: dict[str, str] | None = None,
    permet_tancat: bool = False,
) -> list[Element]:
    """Desa les dades del projecte i propaga els canvis de nom dels estats.

    `camps` són els camps que es canvien (els que no hi són, no es toquen);
    `estats`, la llista nova, o None per deixar-la com és. Abans d'escriure res es
    comprova tot: un valor que no és vàlid, un fitxer amb canvis sense desar
    (`CalDesar`) o un fitxer tancat sense `permet_tancat` (`CapitolTancat`) no
    deixen cap fitxer a mitges. Torna els capítols i les fitxes que s'han reescrit.
    """
    nets = {c: normalitza(c, v) for c, v in (camps or {}).items()}
    _prepara(p.dades)
    pla = planifica(p, estats, noms) if estats is not None else None
    reescrits: list[tuple[Element, Document]] = []
    if pla is not None:
        for c in pla.fitxers:
            _prepara(c)
        pla = planifica(p, estats, noms)  # si s'ha tornat a llegir algun capítol
        if pla.tancats and not permet_tancat:
            raise CapitolTancat(pla.tancats[0].relatiu)
        cessio.comprova(*(c.cami for c in pla.fitxers))
        reescrits = [(c, _renomena(c, pla.noms)) for c in pla.fitxers]

    doc = Document.de_text(p.dades.document.text())
    cap = doc.capcalera
    for camp, valor in nets.items():
        if valor:
            cap.posa(camp, valor)
        else:
            cap.treu(camp)
    if pla is not None and pla.estats != p.estats:
        cap.posa("estats", pla.estats)

    # Primer els capítols i les fitxes: si s'atura a mitges, tornar-ho a fer acaba la feina.
    canviats = []
    for c, nou in reescrits:
        if nou.text() != c.document.text():
            _desa(p, c, nou, permet_tancat=True)
            canviats.append(c)
    if doc.text() != p.dades.document.text():
        _desa(p, p.dades, doc)
    return canviats
