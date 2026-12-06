"""On surt una fitxa al manuscrit (`01 - Format.md`, §25).

Només llegeix. Una aparició és una unitat del manuscrit (una escena o el preàmbul
d'un capítol) on la fitxa és a les metadades (`pov`, `lloc`, `personatges`), en un
enllaç `[[…]]` o mencionada pel títol o un àlies. Les posicions són les del text
sencer del fitxer (capçalera inclosa), amb salts `\\n`, com a l'editor.
"""

from __future__ import annotations

from dataclasses import dataclass

from .cerca import Cercador, Opcions
from .document import Document
from .enllacos import troba as troba_enllacos
from .escenes import analitza
from .marques import zones as calcula_zones
from .projecte import Element, Projecte

POV, LLOC, PERSONATGE, ENLLAC, MENCIO = "pov", "lloc", "personatge", "enllac", "mencio"
MOTIUS = (POV, LLOC, PERSONATGE, ENLLAC, MENCIO)
_OPCIONS = Opcions(majuscules=False, accents=False, paraula=True)


@dataclass(frozen=True)
class Aparicio:
    capitol: Element
    escena: str | None  # el títol de l'escena; None, el preàmbul (o el capítol sense escenes)
    ordinal: int  # quina unitat del capítol és (el preàmbul, si hi és, la 0)
    motius: tuple[str, ...]  # en l'ordre de MOTIUS
    heretats: tuple[str, ...]  # els motius que venen de les metadades del capítol (§5)
    mencions: int  # mencions i enllaços al text de la unitat
    inici: int  # on saltar-hi, al text sencer
    fi: int
    sencer: bool = False  # el capítol no té escenes: la unitat és tot el capítol

    @property
    def es_pov(self) -> bool:
        return POV in self.motius


@dataclass(frozen=True)
class Resum:
    unitats: int
    capitols: int
    pov: int


def noms(fitxa: Element) -> list[str]:
    """El títol i els àlies, sense repetits; els llargs primer (perquè `Anna Puig` es
    compti abans que `Anna`)."""
    vistos, resultat = set(), []
    for n in [fitxa.titol, *fitxa.alies]:
        n = n.strip()
        if n and n.casefold() not in vistos:
            vistos.add(n.casefold())
            resultat.append(n)
    return sorted(resultat, key=len, reverse=True)


def _es_de(projecte: Projecte, valor: str | None, fitxa: Element) -> bool:
    return bool(valor and valor.strip()) and projecte.resol(valor) is fitxa


def _llista(text: str | None) -> list[str]:
    return [p.strip() for p in (text or "").split(",") if p.strip()]


def troba(projecte: Projecte, fitxa: Element, textos: list[tuple[Element, str]]) -> list[Aparicio]:
    """Les aparicions de `fitxa` als capítols de `textos` ((capítol, text sencer), en
    l'ordre del manuscrit)."""
    noms_fitxa = noms(fitxa)
    resultat: list[Aparicio] = []
    for capitol, text in textos:
        doc = Document.de_text(text)
        desp = doc.desplacament
        cos = text[desp:]
        zs = calcula_zones(cos)
        estructura = analitza(cos, zs)
        tots_enllacos = troba_enllacos(cos, zs)
        enllacos = [e for e in tots_enllacos if e.desti and projecte.resol(e.desti) is fitxa]
        # Mencions: fora de zones i d'enllaços, sense encavalcar-se entre noms.
        cercador = Cercador(cos, _OPCIONS)
        mencions: list[tuple[int, int]] = []
        for nom in noms_fitxa:
            for a, b in cercador.troba(nom):
                if zs.a(a) is not None or any(e.inici <= a < e.fi for e in tots_enllacos):
                    continue
                if any(a < y and x < b for x, y in mencions):
                    continue
                mencions.append((a, b))
        al_text = sorted([(e.inici, e.fi) for e in enllacos] + mencions)

        cap = doc.capcalera
        meta_cap = {"pov": cap.text_de("pov"), "lloc": cap.text_de("lloc"),
                    "personatges": cap.llista("personatges")}
        unitats: list[tuple[str | None, int, int, dict | None, int]] = []  # títol, inici, fi, meta, salt
        escenes = estructura.escenes
        if not escenes or cos[: estructura.preambul_fi].strip():
            unitats.append((None, 0, estructura.preambul_fi, None if escenes else {}, 0))
        for e in escenes:
            unitats.append((e.titol, e.inici, e.fi, e.metadades or {}, e.inici))

        for ordinal, (titol, inici, fi, propies, salt) in enumerate(unitats):
            motius: set[str] = set()
            heretats: set[str] = set()
            if propies is not None:
                for camp, motiu in (("pov", POV), ("lloc", LLOC), ("personatges", PERSONATGE)):
                    if camp in propies:
                        valors = _llista(propies[camp]) if camp == "personatges" else [propies[camp]]
                        del_capitol = False
                    else:
                        valors = meta_cap[camp] if camp == "personatges" else [meta_cap[camp]]
                        del_capitol = bool(escenes)
                    if any(_es_de(projecte, v, fitxa) for v in valors):
                        motius.add(motiu)
                        if del_capitol:
                            heretats.add(motiu)
            dins = [(a, b) for a, b in al_text if inici <= a < fi]
            if any(inici <= e.inici < fi for e in enllacos):
                motius.add(ENLLAC)
            if any(inici <= a < fi for a, _b in mencions):
                motius.add(MENCIO)
            if not motius:
                continue
            a, b = dins[0] if dins else (salt, salt)
            resultat.append(Aparicio(capitol, titol, ordinal, tuple(m for m in MOTIUS if m in motius),
                                     tuple(m for m in MOTIUS if m in heretats), len(dins), desp + a, desp + b, not escenes))
    return resultat


def resum(aparicions: list[Aparicio]) -> Resum:
    return Resum(len(aparicions), len({id(a.capitol) for a in aparicions}),
                 sum(1 for a in aparicions if a.es_pov))
