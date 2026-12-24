"""Taula de resultats: els documents que troba una consulta, amb els camps que es triïn en
columnes (`01 - Format.md`, §16 quater).

Com el `TABLE` de Dataview, amb la sintaxi de consulta de Noto (§16 bis): una fila per document
(o per escena) i una columna per clau de la capçalera. Sense consulta, hi són tots els de
l'àmbit. Els camps són els de les carpetes dinàmiques (`carpetes.Index`). Només llegeix; sense Qt.
"""

from __future__ import annotations

import json
from bisect import bisect_right
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Iterable

from . import carpetes as cr
from . import consulta as qy
from .cerca import Opcions, plega
from .cerca_projecte import FITXES, MANUSCRIT, TOT, VAULT, CercaProjecte, nom_desada, titol_de, valor_per_ordenar
from .projecte import Capitol
from ..i18n import _

SEPARADOR = "; "  # entre els valors d'una llista: a `Puig, Joan`, la coma és del valor
COLUMNES_PROPOSADES = 4
# No es proposen com a columna: el títol ja hi és, i l'identificador no diu res a ningú.
NO_PROPOSADES = ("titol", "title", "id")
# L'àmbit d'una carpeta del vault, amb les subcarpetes: `carpeta:Fonts/Llibres`.
PREFIX_CARPETA = "carpeta:"
TITOL = ""  # l'ordre per la primera columna, el títol (una clau no és mai buida)


@dataclass
class Fila:
    entrada: cr.Entrada
    valors: list[str]  # un per columna, com es mostren; buit, si no en té
    _ordre: list[tuple | None]  # i com s'ordenen

    @property
    def titol(self) -> str:
        titol = titol_de(self.entrada.clau)
        return f"{titol} › {self.entrada.escena}" if self.entrada.escena else titol


@dataclass
class Taula:
    columnes: list[str]
    files: list[Fila] = field(default_factory=list)
    error: str | None = None  # la consulta no s'entén


def carpeta_de(ambit: str) -> str | None:
    """La carpeta d'un àmbit `carpeta:…`, relativa al vault; None si no n'és cap."""
    return ambit[len(PREFIX_CARPETA):] or None if ambit.startswith(PREFIX_CARPETA) else None


def a_la_carpeta(textos: Iterable[tuple[Path, str]], carpeta: Path) -> list[tuple[Path, str]]:
    """Les notes del vault que són a `carpeta` o a les seves subcarpetes."""
    return [(c, t) for c, t in textos if c.is_relative_to(carpeta)]


def proposa(claus: list[tuple[str, int]]) -> list[str]:
    """Les columnes de partida: els camps més usats (`carpetes.claus`)."""
    return [nom for nom, _n in claus if qy.plega_clau(nom) not in NO_PROPOSADES][:COLUMNES_PROPOSADES]


def sense_repetir(columnes: Iterable[str]) -> list[str]:
    """Les columnes, sense buides ni repetides (`Capítol` i `capitol` són la mateixa clau)."""
    resultat: dict[str, str] = {}
    for c in columnes:
        if c.strip():
            resultat.setdefault(qy.plega_clau(c), c.strip())
    return list(resultat.values())


def _unitats(textos: list, consulta: str, escenes: bool, index: cr.Index,
             cerca: CercaProjecte) -> tuple[list, str | None]:
    """Les unitats que troba la consulta, en l'ordre de l'arbre, i l'error si no s'entén."""
    def de(clau, text) -> list:
        return index.de(clau, text, escenes and isinstance(clau, Capitol))

    if not consulta.strip():
        return [u for clau, text in textos for u in de(clau, text)], None
    r = cerca.cerca(textos, consulta, Opcions(escenes=escenes), maxim=0)
    if r.error:
        return [], r.error
    resultat = []
    for d in r.documents:
        unitats = de(d.clau, d.text)
        inicis = [u.entrada.posicio for u in unitats]
        if None in inicis:  # el document sencer
            resultat += unitats
            continue
        # Tota escena trobada té algun rang a dins (`consulta.avalua_unitats`: si més no, el títol).
        trobades = {bisect_right(inicis, a) - 1 for a, _b in d.rangs}
        resultat += [u for i, u in enumerate(unitats) if i in trobades]
    return resultat, None


def fes(textos: Iterable[tuple[object, str]], consulta: str, columnes: Iterable[str], escenes: bool = False,
        index: cr.Index | None = None, cerca: CercaProjecte | None = None) -> Taula:
    """La taula de la `consulta` (buida: tots els textos), amb una columna per clau. Amb
    `escenes`, cada escena dels capítols és una fila, amb els camps que hereta (§5)."""
    taula = Taula(sense_repetir(columnes))
    cerca = cerca or CercaProjecte()
    unitats, taula.error = _unitats(list(textos), consulta, escenes, index or cr.Index(cerca.preparats), cerca)
    claus = [qy.plega_clau(c) for c in taula.columnes]
    for u in unitats:
        camps: dict[str, qy.CampValor] = {}
        for c in u.camps:
            camps.setdefault(qy.plega_clau(c.clau), c)
        valors, ordre = [], []
        for k in claus:
            c = camps.get(k)
            trossos = cr.valors(c.valor, c.clau) if c is not None else []
            valors.append(SEPARADOR.join(" ".join(v.split()) for v in trossos))
            ordre.append(valor_per_ordenar(trossos))
        taula.files.append(Fila(u.entrada, valors, ordre))
    return taula


def ordena(taula: Taula, columna: str | None, descendent: bool = False) -> list[Fila]:
    """Les files per una columna (`TITOL`, pel títol; None o una que no hi és, l'ordre de
    l'arbre). Els números i les dates, pel valor, i els textos, després, alfabèticament; les
    files sense valor van sempre al final. Les iguals es queden en l'ordre de l'arbre."""
    if columna is None:
        return list(taula.files)
    if columna == TITOL:
        return sorted(taula.files, key=lambda f: plega(f.titol, Opcions())[0], reverse=descendent)
    claus = [qy.plega_clau(c) for c in taula.columnes]
    if qy.plega_clau(columna) not in claus:
        return list(taula.files)
    i = claus.index(qy.plega_clau(columna))
    amb = [f for f in taula.files if f._ordre[i] is not None]
    amb.sort(key=lambda f: f._ordre[i], reverse=descendent)
    return amb + [f for f in taula.files if f._ordre[i] is None]


# ------------------------------------------------------------ taules desades


AMPLADA_MAXIMA = 10000  # d'una columna desada: més enllà, el fitxer és erroni


@dataclass
class TaulaDesada:
    """Una taula amb nom, per tornar-hi. Es desen per projecte, a les dades de l'usuari, com les
    consultes de la cerca (`cerca_projecte.ConsultaDesada`), i s'hi afegeixen i se'n treuen amb
    les mateixes funcions (`desa_consulta`, `suprimeix_consulta`)."""
    nom: str
    consulta: str
    columnes: list[str]
    ambit: str = TOT
    escenes: bool = False
    ordre: str | None = None
    descendent: bool = False
    amplades: dict[str, int] = field(default_factory=dict)  # en píxels, per columna (`TITOL`, el títol)

    def a_dict(self) -> dict:
        return {"nom": self.nom, "consulta": self.consulta, "columnes": list(self.columnes), "ambit": self.ambit,
                "escenes": self.escenes, "ordre": self.ordre, "descendent": self.descendent,
                "amplades": dict(self.amplades)}

    @classmethod
    def de_dict(cls, d) -> "TaulaDesada | None":
        """La taula d'un diccionari desat, o None si no és vàlid (el que no s'entén, per defecte)."""
        if not isinstance(d, dict) or not isinstance(d.get("nom"), str) or not nom_desada(d["nom"]) \
                or not isinstance(d.get("consulta"), str) or not isinstance(d.get("columnes"), list):
            return None
        amplades = d["amplades"] if isinstance(d.get("amplades"), dict) else {}
        ambit = d["ambit"] if isinstance(d.get("ambit"), str) else TOT
        return cls(nom_desada(d["nom"]), d["consulta"],
                   sense_repetir(c for c in d["columnes"] if isinstance(c, str)),
                   ambit if ambit in (TOT, MANUSCRIT, FITXES, VAULT) or carpeta_de(ambit) else TOT,
                   d.get("escenes") is True,
                   d["ordre"] if isinstance(d.get("ordre"), str) else None, d.get("descendent") is True,
                   {c: a for c, a in amplades.items() if type(a) is int and 0 < a <= AMPLADA_MAXIMA})


def llegeix_desades(dades) -> list[TaulaDesada]:
    """Les taules desades, sense les que no són vàlides ni noms repetits."""
    resultat: dict[str, TaulaDesada] = {}
    for d in dades if isinstance(dades, list) else []:
        t = TaulaDesada.de_dict(d)
        if t is not None:
            resultat.setdefault(t.nom.casefold(), t)
    return list(resultat.values())


# ------------------------------------------------------------ exportar i importar

TIPUS_FITXER = "noto-taules"
VERSIO_FITXER = 1


class NoSonTaules(ValueError):
    """El fitxer no es pot importar; el text diu per què."""


def exporta(taules: Iterable[TaulaDesada]) -> str:
    """El text (JSON) del fitxer que porta les taules a un altre projecte o ordinador."""
    dades = {"tipus": TIPUS_FITXER, "versio": VERSIO_FITXER, "taules": [t.a_dict() for t in taules]}
    return json.dumps(dades, ensure_ascii=False, indent=2) + "\n"


def importa(text: str) -> tuple[list[TaulaDesada], int]:
    """Les taules d'un fitxer exportat i quantes no s'han pogut llegir (no vàlides o amb el nom
    repetit). Les `columnes` hi poden faltar, per a una consulta escrita a mà. Llança
    `NoSonTaules` si no és un fitxer de taules o no n'hi ha cap de vàlida."""
    try:
        dades = json.loads(text)
    except (ValueError, RecursionError):
        raise NoSonTaules(_("no és un fitxer JSON vàlid")) from None
    if not isinstance(dades, dict) or dades.get("tipus") != TIPUS_FITXER or not isinstance(dades.get("taules"), list):
        raise NoSonTaules(_("no és un fitxer de taules de Noto"))
    versio = dades.get("versio")
    if not isinstance(versio, int) or versio > VERSIO_FITXER:
        raise NoSonTaules(_("és d'una versió més nova de Noto"))
    crues = dades["taules"]
    taules = llegeix_desades([{"columnes": [], **d} if isinstance(d, dict) else d for d in crues])
    if not taules:
        raise NoSonTaules(_("no hi ha cap taula"))
    return taules, len(crues) - len(taules)


def en_conflicte(desades: Iterable[TaulaDesada], noves: Iterable[TaulaDesada]) -> list[str]:
    """Els noms de les `noves` que ja són d'una taula desada diferent."""
    per_nom = {t.nom.casefold(): t for t in desades}
    return [t.nom for t in noves
            if (d := per_nom.get(t.nom.casefold())) is not None and replace(d, nom=t.nom) != t]


def fusiona(desades: list[TaulaDesada], noves: Iterable[TaulaDesada], substitueix: bool) -> list[TaulaDesada]:
    """Les desades amb les `noves`. Una d'igual no s'hi repeteix; una de diferent amb el mateix
    nom substitueix la que hi havia o, sense `substitueix`, hi entra com a «nom (2)»."""
    noves = list(noves)
    conflictes = {n.casefold() for n in en_conflicte(desades, noves)}
    abans = {t.nom.casefold() for t in desades}
    noms = abans | {t.nom.casefold() for t in noves}
    resultat = list(desades)
    for t in noves:
        clau = t.nom.casefold()
        if clau in conflictes and not substitueix:
            # Si ja s'havia importat amb un altre número, tampoc no s'hi repeteix.
            i = 2
            while (nom := f"{t.nom} ({i})").casefold() in noms:
                if any(d.nom.casefold() == nom.casefold() and replace(d, nom=t.nom) == t for d in resultat):
                    break
                i += 1
            else:
                noms.add(nom.casefold())
                resultat.append(replace(t, nom=nom))
        elif clau in conflictes:
            resultat = [t if d.nom.casefold() == clau else d for d in resultat]
        elif clau not in abans:
            resultat.append(t)
    return resultat
