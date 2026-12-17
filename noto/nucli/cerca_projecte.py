"""Cerca a tot el projecte: capítols i fitxes (`01 - Format.md`, §16).

Es cerca al text que ja és a memòria (el model del projecte), no en un índex:
amb un llibre de 160.000 paraules triga uns 18 ms, i 2 ms si el text no ha
canviat. Així els resultats són exactes, inclouen el que encara no s'ha desat i
no hi ha res per mantenir al dia. L'índex FTS5 a `.noto/` queda per al vault
d'Obsidian, que no és a memòria (`00 - Principis.md`, §7). Al final, el vault també es
cerca a memòria, amb les mateixes regles (`vault.Textos`, `01 - Format.md`, §19).

Les regles de comparació són les de la cerca al document (`cerca.py`): sense
majúscules ni accents si no es demana i amb la tipografia unificada. Una consulta `tag:nom`
cerca l'etiqueta `#nom` (i les seves filles, `#nom/…`) al cos i a la capçalera, amb les regles
d'`etiquetes.py` (§30); les opcions no hi compten i no s'hi pot substituir. Una consulta
(`AND`, `OR`, `NOT`, comodins, camps de la capçalera; `consulta.py`, §16 bis) torna els
documents que hi encaixen; tampoc s'hi pot substituir. Amb `Opcions.escenes`, als capítols
cada escena es mira per separat (§16 bis): les coincidències diuen de quina escena són.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from typing import Iterable

from . import consulta as qy
from . import etiquetes as et
from .cerca import Cercador, Opcions, substitueix
from .document import Document
from .projecte import Capitol, Element, Projecte

# On es cerca. El vault de recerca es cerca a part (`vault.Textos`, §19).
TOT, MANUSCRIT, FITXES, VAULT = "tot", "manuscrit", "fitxes", "vault"

# Quant context es mostra a cada costat de la coincidència (en caràcters).
CONTEXT = 40
# Més enllà d'aquí es compten però no es tornen: ningú no en mira 14.000.
MAXIM_PER_DEFECTE = 1000


@dataclass(frozen=True)
class Coincidencia:
    inici: int  # posicions al text cercat
    fi: int
    abans: str  # el context, dins de la mateixa línia
    trobat: str
    despres: str
    linia: int  # comptant des d'1
    escena: str | None = None  # amb `Opcions.escenes`, el títol de l'escena on és


@dataclass
class ResultatDocument:
    clau: object  # el que es va passar per identificar el document (un `Element`)
    text: str  # el text on s'ha cercat (les posicions s'hi refereixen)
    coincidencies: list[Coincidencia]
    total: int  # també les que no s'han tornat


@dataclass
class Resultat:
    documents: list[ResultatDocument]
    total: int  # coincidències: amb una consulta, un document hi pot ser sense cap
    error: str | None = None  # la consulta no s'entén (`consulta.ErrorConsulta`)

    @property
    def retallat(self) -> bool:
        return sum(len(d.coincidencies) for d in self.documents) < self.total


def _context(text: str, a: int, b: int, linia: int, escena: str | None = None) -> Coincidencia:
    inici_linia = text.rfind("\n", 0, a) + 1
    fi_linia = text.find("\n", b)
    if fi_linia < 0:
        fi_linia = len(text)
    abans = text[max(inici_linia, a - CONTEXT) : a]
    if a - CONTEXT > inici_linia:
        abans = "…" + abans.lstrip()
    despres = text[b : min(fi_linia, b + CONTEXT)].rstrip("\r")
    if b + CONTEXT < fi_linia:
        despres = despres.rstrip() + "…"
    return Coincidencia(a, b, abans.lstrip(), text[a:b], despres, linia, escena)


class CercaProjecte:
    """Cerca en diversos textos i recorda cadascun preparat mentre no canviï."""

    def __init__(self):
        self._cau: dict[object, tuple[str, Opcions, Cercador]] = {}
        self._etiquetes = et.Index()

    def _cercador(self, clau: object, text: str, opcions: Opcions) -> Cercador:
        opcions = replace(opcions, escenes=False)  # no canvia com es cerca el text
        desat = self._cau.get(clau)
        if desat is not None and desat[1] == opcions and (desat[0] is text or desat[0] == text):
            return desat[2]
        cercador = Cercador(text, opcions)
        self._cau[clau] = (text, opcions, cercador)
        return cercador

    def oblida(self, claus_vives: Iterable[object] | None = None) -> None:
        """Buida la memòria cau (o hi deixa només els documents que encara hi són)."""
        if claus_vives is None:
            self._cau.clear()
            self._etiquetes.oblida()
            return
        vives = set(claus_vives)
        self._cau = {k: v for k, v in self._cau.items() if k in vives}
        self._etiquetes.oblida(vives)

    def _rangs(self, clau: object, text: str, consulta: str, opcions: Opcions) -> list[tuple[int, int]]:
        etiqueta = et.consulta(consulta)
        if etiqueta is None:
            return self._cercador(clau, text, opcions).troba(consulta)
        if not etiqueta:
            return []
        return sorted((e.inici, e.fi) for e in self._etiquetes.de(clau, text) if et.coincideix(e.nom, etiqueta))

    def cerca(
        self,
        textos: Iterable[tuple[object, str]],
        consulta: str,
        opcions: Opcions = Opcions(),
        maxim: int = MAXIM_PER_DEFECTE,
    ) -> Resultat:
        """Cerca `consulta` a cada (clau, text), en l'ordre donat.

        Torna els documents que en tenen alguna i, de cadascun, les coincidències
        amb el context, fins a `maxim` en total; el recompte és sempre sencer.
        """
        documents: list[ResultatDocument] = []
        total = 0
        mostrades = 0  # les coincidències amb context que ja s'han posat (fins a `maxim`)
        if not consulta:
            return Resultat(documents, 0)
        arbre = None
        if qy.es_consulta(consulta):
            try:
                arbre = qy.analitza(consulta)
            except qy.ErrorConsulta as e:
                return Resultat(documents, 0, str(e))
        for clau, text in textos:
            escenes: list[str | None] | None = None
            if arbre is None:
                rangs = self._rangs(clau, text, consulta, opcions)
                if not rangs:
                    continue
            elif opcions.escenes and isinstance(clau, Capitol):
                trobades = qy.avalua_unitats(arbre, clau, text, opcions,
                                             lambda c=clau, t=text: self._cercador(c, t, opcions),
                                             lambda c=clau, t=text: self._etiquetes.de(c, t))
                if not trobades:
                    continue
                rangs = [r for _u, rs in trobades for r in rs]
                escenes = [u.titol for u, rs in trobades for _r in rs]
            else:
                rangs = qy.avalua(arbre, clau, text, opcions,
                                  lambda c=clau, t=text: self._cercador(c, t, opcions),
                                  lambda c=clau, t=text: self._etiquetes.de(c, t))
                if rangs is None:
                    continue
            queden = max(maxim - mostrades, 0)
            coincidencies = []
            linia, pos = 1, 0
            for i, (a, b) in enumerate(rangs[:queden]):
                linia += text.count("\n", pos, a)
                pos = a
                coincidencies.append(_context(text, a, b, linia, escenes[i] if escenes else None))
            documents.append(ResultatDocument(clau, text, coincidencies, len(rangs)))
            mostrades += len(coincidencies)
            total += len(rangs)
        return Resultat(documents, total)


def _ha_canviat(element: Element) -> bool:
    """Una comprovació ràpida (mida i data) per no llegir tots els fitxers a cada cerca."""
    try:
        st = os.stat(element.cami)
    except OSError:
        return False  # si ha desaparegut, es cerca el que se'n sap
    return st.st_size != element.empremta.mida or st.st_mtime_ns != element.empremta.mtime_ns


def textos(projecte: Projecte, ambit: str = TOT, obert: Element | None = None,
           text_obert: str | None = None) -> list[tuple[Element, str]]:
    """(element, text) de cada capítol i fitxa, en l'ordre de l'arbre.

    El document obert es cerca amb el text de l'editor (`text_obert`), també el que
    no s'ha desat. Els altres, amb el del model; si algú els ha canviat al disc i
    no tenen canvis per desar, abans es tornen a llegir. Els salts de línia són
    sempre `\n`, com a l'editor, perquè les posicions hi serveixin directament.
    """
    if ambit == MANUSCRIT:
        elements: list[Element] = list(projecte.capitols)
    elif ambit == FITXES:
        elements = projecte.fitxes
    else:
        elements = projecte.elements()
    resultat = []
    for e in elements:
        if e is obert and text_obert is not None:
            resultat.append((e, text_obert))
            continue
        if not e.modificat and _ha_canviat(e):
            try:
                e.recarrega()
            except (OSError, UnicodeDecodeError):
                pass
        text = e.document.text()
        if "\r" in text:
            text = text.replace("\r\n", "\n")
        resultat.append((e, text))
    return resultat


def cerca(textos: Iterable[tuple[object, str]], consulta: str, opcions: Opcions = Opcions(),
          maxim: int = MAXIM_PER_DEFECTE) -> Resultat:
    return CercaProjecte().cerca(textos, consulta, opcions, maxim)


def es_d_etiqueta(consulta: str) -> bool:
    """Si la consulta és `tag:…` (no s'hi pot substituir)."""
    return et.consulta(consulta) is not None


def es_literal(consulta: str) -> bool:
    """Si és un text per cercar tal com és: ni `tag:…` ni una consulta (§16 bis). Només
    aquestes es poden substituir i les entén la barra de cerca de l'editor."""
    return not es_d_etiqueta(consulta) and not qy.es_consulta(consulta)


def rangs(text: str, consulta: str, opcions: Opcions = Opcions(), capitol: bool = False) -> list[tuple[int, int]]:
    """On és cada coincidència de `consulta` al text (una de text, una `tag:` o una
    consulta; si el document no hi encaixa, cap). Amb `capitol` i `Opcions.escenes`, les
    de les escenes que encaixen, com a `CercaProjecte.cerca`."""
    if consulta and qy.es_consulta(consulta):
        try:
            arbre = qy.analitza(consulta)
        except qy.ErrorConsulta:
            return []
        if capitol and opcions.escenes:
            return [r for _u, rs in qy.avalua_unitats(arbre, None, text, opcions) for r in rs]
        return qy.avalua(arbre, None, text, opcions) or []
    etiqueta = et.consulta(consulta)
    if etiqueta is None:
        return Cercador(text, opcions).troba(consulta) if consulta else []
    return et.rangs(text, etiqueta)


class NoEsPotSubstituir(Exception):
    """Un document que no s'ha tocat: té canvis sense desar o és un capítol tancat."""


def substitueix_text(text: str, consulta: str, opcions: Opcions, nou: str) -> tuple[str, int]:
    """El text amb cada coincidència de `consulta` canviada per `nou`, i quantes n'hi havia."""
    if not consulta or not es_literal(consulta):
        return text, 0
    rangs = Cercador(text, opcions).troba(consulta)
    return (substitueix(text, rangs, nou) if rangs else text), len(rangs)


def substitueix_element(element: Element, consulta: str, opcions: Opcions, nou: str) -> int:
    """Substitueix al fitxer d'un document que no és obert a l'editor i el desa (el primer
    desat de la sessió en fa la instantània, P4). Es cerca com a `textos` (salts `\n`) i es
    conserven els salts de línia del fitxer. Un document amb canvis per desar o un capítol
    tancat no es toquen (`NoEsPotSubstituir`); si ha canviat al disc, primer es torna a
    llegir. Torna quantes substitucions s'hi han fet."""
    if element.modificat:
        raise NoEsPotSubstituir(element.relatiu)
    if element.ha_canviat_al_disc():
        element.recarrega()
    if isinstance(element, Capitol) and element.tancat:
        raise NoEsPotSubstituir(element.relatiu)
    actual = element.document.text()
    crlf = "\r\n" in actual
    text, n = substitueix_text(actual.replace("\r\n", "\n") if crlf else actual, consulta, opcions, nou)
    if not n:
        return 0
    element.document = Document.de_text(text.replace("\n", "\r\n") if crlf else text)
    element.desa()
    return n
