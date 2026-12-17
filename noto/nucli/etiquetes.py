"""Etiquetes `#nom` del text i de la capçalera (`01 - Format.md`, §30).

Les regles són les de Phileas (`comu/mdscan.c`: `tag_char`, `cm_tag_valid`; `recerca/vault.c`),
que són les d'Obsidian:

- **Al cos**: un `#` a l'inici de la línia o després d'un espai o una tabulació, seguit de
  lletres, xifres, `_`, `-` i `/` (també qualsevol caràcter no ASCII que no sigui un signe de
  puntuació tipogràfic: `«`, `»`, `’`, `—`, `…`…). Almenys un caràcter no ha de ser una xifra
  (`#1348` no ho és). `#a/b` és una etiqueta niada: `b` dins d'`a`. No n'hi ha dins del codi, dels
  comentaris, de les notes `%% %%`, dels enllaços `[[…]]` ni dels `[text](destí)`.
- **A la capçalera**: les claus `tags`, `tag` i `etiquetes`. Una llista dona una etiqueta per
  element; un text se separa per comes i espais (`tags: a, b`, `tags: a b`). El `#` i el `-` del
  davant no compten (`tags: -Delft -Habitatge` dona `Delft` i `Habitatge`).
- **Majúscules**: `#Delft` i `#delft` són la mateixa etiqueta (`clau`). Es mostra amb la forma
  que s'hi fa servir més.

Només llegeix: res d'aquí no canvia cap fitxer (P3).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable

from .capcalera import Capcalera
from .document import Document
from .enllacos import Enllac, troba as troba_enllacos
from .marques import Zones, zones as calcula_zones
from .preparat import Preparat, Preparats

CLAUS_CAPCALERA = ("tags", "tag", "etiquetes")

# Què se'n fa en compilar (§13).
CONSERVA = "conserva"  # tal com són
SIGNE = "signe"  # se'n treu el `#`: «va a #Delft» → «va a Delft»
TREU = "treu"  # se'n van senceres, i la línia si només hi havia etiquetes
MODES = (SIGNE, CONSERVA, TREU)

# Els caràcters no ASCII que tallen una etiqueta (`tag_char` de Phileas).
_TALLEN = " «»¿¡–—…‘’“”•　"
_CARACTER = rf"(?:[A-Za-z0-9_/\-]|[^\x00-\x7f\s{_TALLEN}])"
RE_ETIQUETA = re.compile(rf"(?:^|(?<=[ \t]))#(?P<nom>{_CARACTER}+)", re.M)
_RE_NOM = re.compile(rf"{_CARACTER}+")
_RE_ENLLAC_MD = re.compile(r"!?\[[^\]\n]*\]\([^)\n]*\)")
_RE_SEPARA = re.compile(r"[,\s]+")


@dataclass(frozen=True, slots=True)
class Etiqueta:
    nom: str  # sense el `#`, tal com és escrit
    inici: int  # al text: al cos, des del `#`; a la capçalera, el nom
    fi: int
    capcalera: bool = False


def es_valid(nom: str) -> bool:
    """Si `nom` (sense `#`) pot ser una etiqueta: almenys un caràcter que no és una xifra."""
    return bool(_RE_NOM.fullmatch(nom)) and not nom.isdigit() and any(not c.isdigit() for c in nom)


def clau(nom: str) -> str:
    """La forma per comparar: sense `#` ni majúscules."""
    return nom.lstrip("#").casefold()


def coincideix(nom: str, consulta: str) -> bool:
    """Si l'etiqueta `nom` és `consulta` o una de les seves filles (`#a/b` és dins d'`a`)."""
    k, q = clau(nom), clau(consulta).strip("/")
    return bool(q) and (k == q or k.startswith(q + "/"))


def del_cos(cos: str, zones: Zones | None = None) -> list[Etiqueta]:
    """Les etiquetes del cos, amb les posicions del cos."""
    if "#" not in cos:
        return []
    return _del_cos(cos, 0, zones if zones is not None else calcula_zones(cos))


def _del_cos(text: str, desp: int, zones: Zones, enllacos: list[Enllac] | None = None) -> list[Etiqueta]:
    """Les etiquetes del cos, que comença a `desp` del text, amb les posicions del text. Les
    zones i els enllaços, amb les del cos."""
    if enllacos is None:
        enllacos = troba_enllacos(text[desp:], zones)
    exclosos = sorted([(e.inici + desp, e.fi + desp) for e in enllacos]
                      + [m.span() for m in _RE_ENLLAC_MD.finditer(text, desp)])
    resultat = []
    for m in RE_ETIQUETA.finditer(text, desp):  # `^` hi val: el cos comença després d'un salt
        a = m.start()
        if zones.a(a - desp) is not None or any(x <= a < y for x, y in exclosos):
            continue
        nom = m.group("nom")
        if es_valid(nom):
            resultat.append(Etiqueta(nom, a, m.end()))
    return resultat


def de_valor(valor) -> list[str]:
    """Els noms d'un valor de la capçalera (una llista o un text separat per comes i espais)."""
    if valor is None:
        return []
    trossos = valor if isinstance(valor, list) else [valor]
    noms = []
    for t in trossos:
        for p in _RE_SEPARA.split(str(t)):
            p = p.lstrip("-#")
            if p and es_valid(p):
                noms.append(p)
    return noms


def de_capcalera(document: Document) -> list[Etiqueta]:
    """Les etiquetes de les claus `tags`, `tag` i `etiquetes`, amb les posicions al text."""
    return _de_capcalera(document.capcalera)


def _de_capcalera(cap: Capcalera) -> list[Etiqueta]:
    if not cap.existeix:
        return []
    inicis = [0]
    for l in cap.linies:
        inicis.append(inicis[-1] + len(l))
    text = cap.text()
    resultat = []
    for nom_clau in CLAUS_CAPCALERA:
        e = cap.entrada(nom_clau)
        if e is None or not e.interpretada:
            continue
        pos, fi = inicis[e.inici] + len(e.prefix), inicis[e.fi]
        for nom in de_valor(e.valor):
            i = text.find(nom, pos, fi)
            if i < 0:  # entre cometes amb escapades: es posa al principi de la clau
                resultat.append(Etiqueta(nom, inicis[e.inici], inicis[e.inici] + len(e.prefix), True))
                continue
            resultat.append(Etiqueta(nom, i, i + len(nom), True))
            pos = i + len(nom)
    return sorted(resultat, key=lambda e: e.inici)


def troba(text: str) -> list[Etiqueta]:
    """Les etiquetes d'un document sencer (capçalera i cos), amb les posicions del text."""
    return de_preparat(Preparat(text))


def de_preparat(p: Preparat) -> list[Etiqueta]:
    """Com `troba`, amb el text ja preparat (zones i enllaços compartits)."""
    text = p.text
    cap = _de_capcalera(p.capcalera) if text.startswith("---") else []
    desp = p.desplacament
    if text.find("#", desp) < 0:
        return cap
    return cap + _del_cos(text, desp, p.zones, p.enllacos)


# ------------------------------------------------------------ compilació (§13)

def canvis(cos: str, mode: str, zones: Zones | None = None) -> list[tuple[int, int, str]]:
    """Els canvis (inici, fi, text nou) que fan les etiquetes del cos en compilar."""
    if mode == CONSERVA:
        return []
    etiquetes = del_cos(cos, zones)
    if mode == SIGNE:
        return [(e.inici, e.inici + 1, "") for e in etiquetes]
    resultat: list[tuple[int, int, str]] = []
    per_linia: dict[int, list[Etiqueta]] = {}
    for e in etiquetes:
        per_linia.setdefault(cos.rfind("\n", 0, e.inici) + 1, []).append(e)
    for ini, llista in per_linia.items():
        fi = cos.find("\n", ini)
        fi = len(cos) if fi < 0 else fi
        resta, pos = [], ini
        for e in llista:
            resta.append(cos[pos:e.inici])
            pos = e.fi
        resta.append(cos[pos:fi])
        if not "".join(resta).strip():  # la línia només tenia etiquetes: fora
            resultat.append((ini, min(fi + 1, len(cos)), ""))
            continue
        for e in llista:
            a = e.inici
            while a > ini and cos[a - 1] in " \t":
                a -= 1
            b = e.fi
            if a == ini:  # a l'inici de la línia, se'n va l'espai del darrere
                while b < fi and cos[b] in " \t":
                    b += 1
            resultat.append((a, b, ""))
    return resultat


# ------------------------------------------------------------ totes les del projecte

@dataclass
class Recompte:
    """Una etiqueta de tot el que s'ha mirat."""
    clau: str
    nom: str  # la forma que s'hi fa servir més
    total: int = 0
    fonts: set = field(default_factory=set)  # on surt (elements i camins)
    formes: dict = field(default_factory=dict)  # forma escrita → vegades

    @property
    def documents(self) -> int:
        return len(self.fonts)


@dataclass
class Node:
    """Una etiqueta a l'arbre: `a/b` és dins d'`a`. Els recomptes inclouen les filles."""
    nom: str  # el tros que es veu (`b`)
    cami: str  # l'etiqueta sencera, com es mostra (`a/b`)
    propi: int  # on surt ella mateixa
    total: int  # amb les filles
    fonts: set
    fills: list["Node"] = field(default_factory=list)

    @property
    def documents(self) -> int:
        return len(self.fonts)


class Index:
    """Les etiquetes de cada document, recordades mentre el seu text no canvia."""

    def __init__(self, preparats: Preparats | None = None):
        """`preparats`: els textos preparats, si es comparteixen (els oblida qui els dona)."""
        self._propis = preparats is None
        self.preparats = preparats if preparats is not None else Preparats()
        self._cau: dict[object, tuple[Preparat, list[Etiqueta]]] = {}

    def de(self, font: object, text: str) -> list[Etiqueta]:
        p = self.preparats.de(font, text)
        desat = self._cau.get(font)
        if desat is not None and desat[0] is p:
            return desat[1]
        etiquetes = de_preparat(p)
        self._cau[font] = (p, etiquetes)
        return etiquetes

    def oblida(self, vives: Iterable[object] | None = None) -> None:
        if vives is None:
            self._cau.clear()
            if self._propis:
                self.preparats.oblida()
            return
        vives = set(vives)
        self._cau = {k: v for k, v in self._cau.items() if k in vives}
        if self._propis:
            self.preparats.oblida(vives)

    def recompte(self, textos: Iterable[tuple[object, str]]) -> dict[str, Recompte]:
        """Cada etiqueta (per `clau`), amb quantes vegades i on surt."""
        resultat: dict[str, Recompte] = {}
        for font, text in textos:
            for e in self.de(font, text):
                k = clau(e.nom)
                r = resultat.get(k)
                if r is None:
                    r = resultat[k] = Recompte(k, e.nom)
                r.total += 1
                r.fonts.add(font)
                r.formes[e.nom] = r.formes.get(e.nom, 0) + 1
        for r in resultat.values():
            r.nom = max(r.formes, key=lambda f: (r.formes[f], f))
        return resultat


def arbre(recomptes: dict[str, Recompte]) -> list[Node]:
    """Les etiquetes en arbre (`a/b` dins d'`a`), en ordre alfabètic. Una mare que no surt mai
    sola (només `#a/b`) també hi és, amb `propi` 0."""
    arrel = Node("", "", 0, 0, set())
    nodes: dict[str, Node] = {"": arrel}
    for k in sorted(recomptes):
        r = recomptes[k]
        trossos_clau = [t for t in k.split("/") if t]
        trossos_nom = [t for t in r.nom.split("/") if t]
        if len(trossos_nom) != len(trossos_clau) or not trossos_clau:
            trossos_clau, trossos_nom = [k], [r.nom]
        pare = arrel
        for i, tros in enumerate(trossos_clau):
            cami_clau = "/".join(trossos_clau[: i + 1])
            node = nodes.get(cami_clau)
            if node is None:
                node = Node(trossos_nom[i], "/".join(trossos_nom[: i + 1]), 0, 0, set())
                nodes[cami_clau] = node
                pare.fills.append(node)
            node.total += r.total
            node.fonts |= r.fonts
            pare = node
        pare.propi += r.total
    return ordena(arrel.fills)


ALFABETIC, FREQUENCIA = "alfabetic", "frequencia"


def _plega(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def ordena(nodes: list[Node], per: str = ALFABETIC) -> list[Node]:
    """Els nodes (i els fills) en ordre alfabètic o de més a menys vegades."""
    if per == FREQUENCIA:
        clau_ordre = lambda n: (-n.total, _plega(n.nom), n.nom)  # noqa: E731
    else:
        clau_ordre = lambda n: (_plega(n.nom), n.nom)  # noqa: E731
    resultat = sorted(nodes, key=clau_ordre)
    for n in resultat:
        n.fills = ordena(n.fills, per)
    return resultat


def filtra(nodes: list[Node], text: str) -> list[Node]:
    """Els nodes que contenen `text` (sense majúscules ni accents) i els que en tenen algun a
    dins. Un node que hi coincideix es queda amb totes les filles."""
    q = _plega(text.strip().lstrip("#"))
    if not q:
        return nodes
    resultat = []
    for n in nodes:
        if q in _plega(n.cami):
            resultat.append(n)
            continue
        fills = filtra(n.fills, text)
        if fills:
            resultat.append(Node(n.nom, n.cami, n.propi, n.total, n.fonts, fills))
    return resultat


# ------------------------------------------------------------ cerca (§16)

PREFIX_CONSULTA = "tag:"


def consulta(text: str) -> str | None:
    """L'etiqueta d'una consulta `tag:nom` (o `tag:#nom`) de la cerca a tot el projecte, o None
    si la consulta no és d'etiqueta. Una consulta `tag:` sense nom dona ""."""
    t = text.strip()
    if t[: len(PREFIX_CONSULTA)].casefold() != PREFIX_CONSULTA:
        return None
    return t[len(PREFIX_CONSULTA):].strip().lstrip("#").strip()


def rangs(text: str, nom: str) -> list[tuple[int, int]]:
    """On surt l'etiqueta `nom` (o una de les filles) al text sencer, en ordre."""
    if not nom:
        return []
    return sorted((e.inici, e.fi) for e in troba(text) if coincideix(e.nom, nom))
