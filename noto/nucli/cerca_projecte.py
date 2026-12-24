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

import math
from bisect import bisect_left
import os
from datetime import date
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Iterable

from . import consulta as qy
from . import etiquetes as et
from .cerca import Cercador, Opcions, plega, substitueix
from .document import Document
from .preparat import Preparats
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
    rangs: list[tuple[int, int]] = field(default_factory=list)  # totes, per a la rellevància


@dataclass
class Resultat:
    documents: list[ResultatDocument]
    total: int  # coincidències: amb una consulta, un document hi pot ser sense cap
    error: str | None = None  # la consulta no s'entén (`consulta.ErrorConsulta`)
    arbre: object = None  # la consulta analitzada (None si és un text tal com és)
    cercats: int = 0  # en quants documents s'ha cercat (per a la rellevància)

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

    def __init__(self, preparats: Preparats | None = None):
        """`preparats`: els textos preparats (`preparat.py`), si es comparteixen amb les
        mencions i les etiquetes; llavors els oblida qui els dona."""
        self._propis = preparats is None
        self.preparats = preparats if preparats is not None else Preparats()
        self._etiquetes = et.Index(self.preparats)

    def _cercador(self, clau: object, text: str, opcions: Opcions) -> Cercador:
        opcions = replace(opcions, escenes=False)  # no canvia com es cerca el text
        return self.preparats.de(clau, text).cercador(opcions)

    def oblida(self, claus_vives: Iterable[object] | None = None) -> None:
        """Buida la memòria cau (o hi deixa només els documents que encara hi són). Amb els
        preparats compartits, només el que és propi: els altres els poden fer servir."""
        if claus_vives is None:
            self._etiquetes.oblida()
            if self._propis:
                self.preparats.oblida()
            return
        vives = set(claus_vives)
        self._etiquetes.oblida(vives)
        if self._propis:
            self.preparats.oblida(vives)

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
        cercats = 0
        for clau, text in textos:
            cercats += 1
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
                                  lambda c=clau, t=text: self._etiquetes.de(c, t),
                                  lambda c=clau, t=text: self.preparats.de(c, t).camps)
                if rangs is None:
                    continue
            queden = max(maxim - mostrades, 0)
            coincidencies = []
            linia, pos = 1, 0
            for i, (a, b) in enumerate(rangs[:queden]):
                linia += text.count("\n", pos, a)
                pos = a
                coincidencies.append(_context(text, a, b, linia, escenes[i] if escenes else None))
            documents.append(ResultatDocument(clau, text, coincidencies, len(rangs), rangs))
            mostrades += len(coincidencies)
            total += len(rangs)
        return Resultat(documents, total, arbre=arbre, cercats=cercats)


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


# ------------------------------------------------------------ ordenar (§16 bis, fase 3)

ARBRE, COINCIDENCIES, TITOL, MODIFICAT = "arbre", "coincidencies", "titol", "modificat"
RELLEVANCIA = "rellevancia"
ORDRES = (ARBRE, RELLEVANCIA, COINCIDENCIES, TITOL, MODIFICAT)
DE_MES_A_MENYS = (RELLEVANCIA, COINCIDENCIES, MODIFICAT)  # els que comencen en ordre descendent
# BM25 (fase 5): la saturació de les repeticions i quant pesa la llargada del document.
K1, B = 1.2, 0.75
PES_TITOL = 3  # una coincidència a la capçalera o en un títol `#` compta per tantes
PREFIX_CAMP = "camp:"  # `camp:any`: pel valor del camp de la capçalera


def es_ordre(ordre: str) -> bool:
    """Si és un dels ordres que s'entenen (`ORDRES` o `camp:clau`)."""
    return ordre in ORDRES or (ordre.startswith(PREFIX_CAMP) and bool(ordre[len(PREFIX_CAMP):].strip()))


def titol_de(clau: object) -> str:
    """El títol d'un document: el de l'element o, d'una nota del vault, el nom del fitxer."""
    titol = getattr(clau, "titol", None)
    if isinstance(titol, str):
        return titol
    return Path(clau).stem if isinstance(clau, (str, os.PathLike)) else str(clau)


def _modificat(clau: object) -> int:
    cami = getattr(clau, "cami", clau)
    try:
        return os.stat(cami).st_mtime_ns
    except (OSError, TypeError):
        return 0


def valor_per_ordenar(valor) -> tuple | None:
    """La clau per ordenar un valor de camp: els números com a números, les dates pel primer
    dia (com un any amb decimals, comparables amb els anys escrits com a número) i la resta
    com a text plegat, després. None si no n'hi ha."""
    elements = qy._elements(valor)
    if not elements:
        return None
    v = qy.sense_enllac(elements[0]).strip()  # d'una llista, el primer; d'un enllaç, el nom
    n = qy._numero(v)
    if n is not None:
        return (0, n, "")
    iv = qy.interval(v)
    if iv is not None:
        # Com un any amb decimals, perquè `1650` (un número) i `1650-03` s'ordenin junts.
        dia = date.fromordinal(iv[0])
        return (0, dia.year + (dia.timetuple().tm_yday - 1) / 366, "")
    return (1, 0.0, plega(v, Opcions())[0])


def _termes(d: ResultatDocument, arbre, opcions: Opcions, cercador=None) -> list[tuple[object, int, int]]:
    """(terme, inici, fi) de cada coincidència del document. Amb una consulta, el terme és la
    condició que l'ha trobada (`Vermeer~` és un sol terme, encara que trobi `Vermer`); si no,
    el text trobat, plegat."""
    if arbre is None:
        return [(plega(d.text[a:b], Opcions())[0], a, b) for a, b in d.rangs]
    marcats = sorted(d.rangs)
    inicis = [a for a, _b in marcats]
    resultat = []
    fn = (lambda: cercador(d.clau, d.text)) if cercador is not None else None
    for i, rangs in enumerate(qy.rangs_de_fulles(arbre, d.text, opcions, fn)):
        for a, b in rangs:
            # Només si és una de les marcades (dins d'un NEAR o d'una escena que encaixa).
            k = bisect_left(inicis, b) - 1  # la marcada que comença més tard abans de `b`
            if k >= 0 and marcats[k][1] > a:
                resultat.append((i, a, b))
    return resultat


def _pesos(d: ResultatDocument, arbre, opcions: Opcions, cercador=None) -> dict[object, float]:
    """Quantes vegades surt cada terme al document, amb les de la capçalera i els títols
    multiplicades per `PES_TITOL`."""
    text = d.text
    desp = None
    pesos: dict[object, float] = {}
    for terme, a, _b in _termes(d, arbre, opcions, cercador):
        inici_linia = text.rfind("\n", 0, a) + 1
        if desp is None:
            desp = Document.de_text(text).desplacament
        pes = PES_TITOL if a < desp or text.startswith("#", inici_linia) else 1
        pesos[terme] = pesos.get(terme, 0) + pes
    return pesos


def rellevancia(documents: list[ResultatDocument], cercats: int | None = None,
                consulta: str | None = None, opcions: Opcions = Opcions(), arbre=None,
                cercador=None) -> list[float]:
    """La puntuació de cada document (BM25): cada terme trobat hi suma més com més rar és entre
    els documents (`cercats`, per defecte els trobats) i com més hi surt, amb rendiments
    decreixents, i pesa menys en un document llarg. Les coincidències de la capçalera i dels
    títols compten més. Un document que hi és sense cap coincidència (`NOT …`) val 0. Amb la
    `consulta` (i les `opcions` amb què s'ha cercat), cada condició és un terme; `arbre` és la
    consulta ja analitzada (`Resultat.arbre`) i `cercador(clau, text)`, el `Cercador` que la
    cerca ja té preparat (`CercaProjecte`), per no refer-los."""
    if arbre is None and consulta and qy.es_consulta(consulta):
        try:
            arbre = qy.analitza(consulta)
        except qy.ErrorConsulta:
            pass
    pesos = [_pesos(d, arbre, opcions, cercador) for d in documents]
    n = max(cercats or 0, len(documents))
    df: dict[str, int] = {}
    for p in pesos:
        for t in p:
            df[t] = df.get(t, 0) + 1
    llargades = [max(len(d.text), 1) for d in documents]
    mitjana = sum(llargades) / len(llargades) if llargades else 1
    resultat = []
    for p, ll in zip(pesos, llargades):
        norma = K1 * (1 - B + B * ll / mitjana)
        resultat.append(sum(math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) * tf * (K1 + 1) / (tf + norma)
                            for t, tf in p.items()))
    return resultat


def ordena(documents: list[ResultatDocument], ordre: str = ARBRE, descendent: bool = False,
           cercats: int | None = None, consulta: str | None = None,
           opcions: Opcions = Opcions(), arbre=None, cercador=None, camps=None) -> list[ResultatDocument]:
    """Els documents en un altre ordre: el de l'arbre (com es cerquen), per rellevància
    (`rellevancia`, amb `cercats`, `consulta` i `opcions`), per nombre de coincidències, per títol, per data de
    modificació del fitxer o pel valor d'un camp (`camp:clau`). Els iguals es queden en
    l'ordre de l'arbre; amb un camp, els que no el tenen van al final, també en ordre
    descendent. `camps(clau, text)`: els de la capçalera, si ja es tenen preparats."""
    if ordre == ARBRE or not es_ordre(ordre):
        return list(reversed(documents)) if descendent else list(documents)
    if ordre == RELLEVANCIA:
        punts = rellevancia(documents, cercats, consulta, opcions, arbre, cercador)
        ordre_ = sorted(range(len(documents)), key=lambda i: punts[i], reverse=descendent)
        return [documents[i] for i in ordre_]
    if ordre == COINCIDENCIES:
        return sorted(documents, key=lambda d: d.total, reverse=descendent)
    if ordre == TITOL:
        return sorted(documents, key=lambda d: plega(titol_de(d.clau), Opcions())[0], reverse=descendent)
    if ordre == MODIFICAT:
        return sorted(documents, key=lambda d: _modificat(d.clau), reverse=descendent)
    clau = qy.plega_clau(ordre[len(PREFIX_CAMP):])
    camps = camps or (lambda _clau, text: qy.camps_de_capcalera(text))
    amb, sense = [], []
    for d in documents:
        valor = next((c.valor for c in camps(d.clau, d.text) if qy.plega_clau(c.clau) == clau), None)
        k = valor_per_ordenar(valor)
        (sense if k is None else amb).append((k, d))
    amb.sort(key=lambda x: x[0], reverse=descendent)
    return [d for _k, d in amb] + [d for _k, d in sense]


# ------------------------------------------------------------ consultes desades (fase 3)


def nom_desada(nom: str) -> str:
    """El nom d'una desada, net. Si comença amb `/`, és un camí: les seccions i, al final, el nom
    (`/Biografies/Fabritius, Carel`). Sense la `/` del davant no n'hi ha cap, encara que en porti
    a dins (una consulta com `tag:lloc/delft`)."""
    nom = nom.strip()
    if not nom.startswith("/"):
        return nom
    trossos = [t.strip() for t in nom.split("/") if t.strip()]
    return "/" + "/".join(trossos) if len(trossos) > 1 else "".join(trossos)


def _cami_desada(nom: str) -> list[str]:
    return nom[1:].split("/") if nom.startswith("/") else [nom]


def nom_visible_desada(nom: str) -> str:
    """El nom per mostrar, amb les seccions: `Biografies › Fabritius, Carel`."""
    return " › ".join(_cami_desada(nom))


@dataclass
class Seccio:
    """Una secció de les desades: les de dins, per ordre alfabètic, i les seves desades (el nom
    sense el camí i la desada), en l'ordre en què es van desar."""
    nom: str = ""
    seccions: list["Seccio"] = field(default_factory=list)
    desades: list[tuple[str, object]] = field(default_factory=list)


def arbre_desades(desades: Iterable) -> Seccio:
    """Les consultes o taules desades, per seccions. Com els noms, les seccions no distingeixen
    majúscules: mana la primera que es troba."""
    arrel = Seccio()
    for d in desades:
        *cami, nom = _cami_desada(d.nom)
        on = arrel
        for tros in cami:
            dins = next((s for s in on.seccions if s.nom.casefold() == tros.casefold()), None)
            if dins is None:
                dins = Seccio(tros)
                on.seccions.append(dins)
                on.seccions.sort(key=lambda s: plega(s.nom, Opcions())[0])
            on = dins
        on.desades.append((nom, d))
    return arrel


def seccions_desades(desades: Iterable) -> list[str]:
    """Els camins de totes les seccions (`/Biografies/`), per proposar-los en desar."""
    def camins(s: Seccio, davant: str) -> list[str]:
        return [c for x in s.seccions for c in (f"{davant}{x.nom}/", *camins(x, f"{davant}{x.nom}/"))]
    return camins(arbre_desades(desades), "/")


@dataclass
class ConsultaDesada:
    """Una consulta amb nom, per tornar-hi: el text, on, les opcions i l'ordre. Es desen per
    projecte, a les dades de l'usuari (`posicions.json`, P3)."""
    nom: str
    consulta: str
    ambit: str = TOT
    majuscules: bool = False
    accents: bool = False
    paraula: bool = False
    escenes: bool = False
    ordre: str = ARBRE
    descendent: bool = False

    def opcions(self) -> Opcions:
        return Opcions(self.majuscules, self.accents, self.paraula, self.escenes)

    def a_dict(self) -> dict:
        return {"nom": self.nom, "consulta": self.consulta, "ambit": self.ambit,
                "majuscules": self.majuscules, "accents": self.accents, "paraula": self.paraula,
                "escenes": self.escenes, "ordre": self.ordre, "descendent": self.descendent}

    @classmethod
    def de_dict(cls, d) -> "ConsultaDesada | None":
        """La consulta d'un diccionari desat, o None si no és vàlid (el que no s'entén, per defecte)."""
        if not isinstance(d, dict) or not isinstance(d.get("nom"), str) or not nom_desada(d["nom"]) \
                or not isinstance(d.get("consulta"), str):
            return None
        bools = {k: d.get(k) is True for k in ("majuscules", "accents", "paraula", "escenes", "descendent")}
        ambit = d.get("ambit") if d.get("ambit") in (TOT, MANUSCRIT, FITXES, VAULT) else TOT
        ordre = d.get("ordre") if isinstance(d.get("ordre"), str) and es_ordre(d["ordre"]) else ARBRE
        return cls(nom_desada(d["nom"]), d["consulta"], ambit, ordre=ordre, **bools)


def llegeix_desades(dades) -> list[ConsultaDesada]:
    """Les consultes desades d'una llista de diccionaris, sense les que no són vàlides ni noms repetits."""
    resultat, noms = [], set()
    for d in dades if isinstance(dades, list) else []:
        c = ConsultaDesada.de_dict(d)
        if c is not None and c.nom.casefold() not in noms:
            noms.add(c.nom.casefold())
            resultat.append(c)
    return resultat


def desa_consulta(desades: list[ConsultaDesada], nova: ConsultaDesada) -> list[ConsultaDesada]:
    """La llista amb `nova`: si ja n'hi havia una amb el mateix nom (sense majúscules), la
    substitueix al seu lloc; si no, va al final."""
    resultat = list(desades)
    for i, c in enumerate(resultat):
        if c.nom.casefold() == nova.nom.casefold():
            resultat[i] = nova
            return resultat
    return resultat + [nova]


def suprimeix_consulta(desades: list[ConsultaDesada], nom: str) -> list[ConsultaDesada]:
    return [c for c in desades if c.nom.casefold() != nom.casefold()]
