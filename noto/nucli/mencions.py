"""Mencions d'un document, com el panell *Backlinks* d'Obsidian (`01 - Format.md`, §28).

Només llegeix. Per a un document (un capítol, una fitxa o una nota del vault), a tots els
documents del projecte i del vault:

- **Enllaços**: els `[[…]]` que hi porten, també els de la capçalera (`font: "[[…]]"`; amb les regles de §6 i §19, que dona qui crida:
  `resol`).
- **Mencions sense enllaç**: on el text en diu el títol o un àlies (sense majúscules ni
  accents, paraules senceres) fora d'un enllaç, del codi, dels comentaris i de la capçalera.

- **A través de la recerca**: si el document s'ha portat del vault (`origen:`, §22), els
  enllaços que porten a la nota d'on ve (`recerca`).

Les posicions són les del text sencer de cada document, amb salts `\\n`, com a l'editor.

Rendiment: cada document es prepara un sol cop (zones, enllaços i el text plegat per cercar,
`preparat.Preparat`, compartit amb la cerca i les etiquetes) i es recorda mentre el text no
canvia (`Mencions`); mentre s'escriu, només es torna a preparar l'obert. Un enllaç només es resol si el seu nom (`clau`) ja pot portar al
document: resoldre'ls tots, amb un vault gran, voldria dir recórrer-lo sencer per cada un.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .cerca import Opcions, plega_consulta
from .cerca_projecte import Coincidencia, _context
from .enllacos import Enllac
from .preparat import Preparat, Preparats

_OPCIONS = Opcions(majuscules=False, accents=False, paraula=True)
# Més enllà d'aquí es compten però no es mostren.
MAXIM = 1000
# Un document i la nota d'on ve: mentre s'escriu, es miren tots dos cada vegada.
OBJECTIUS = 2


@dataclass(frozen=True)
class Mencio:
    font: object  # on és: un `Element` del projecte o el `Path` d'una nota del vault
    inici: int  # al text sencer de la font
    fi: int
    context: Coincidencia
    enllac: bool  # un `[[…]]` (si no, una menció sense enllaç)


@dataclass
class Resultat:
    enllacos: list[Mencio] = field(default_factory=list)
    sense_enllac: list[Mencio] = field(default_factory=list)
    total_enllacos: int = 0  # també els que no s'han tornat (`MAXIM`)
    total_sense_enllac: int = 0
    # Els enllaços a la nota d'on s'ha portat el document, `nota` (None si no ve de cap).
    recerca: list[Mencio] = field(default_factory=list)
    total_recerca: int = 0
    nota: object = None


@dataclass(slots=True)
class _Preparat:
    base: Preparat  # el text preparat, compartit (`Preparats`)
    # (objectiu, noms) → (enllaços, mencions), dels `OBJECTIUS` darrers que s'han mirat. Només
    # les posicions (inici, fi): el context es fa per a les que es mostren (amb un vault gran,
    # n'hi pot haver desenes de milers).
    resultats: dict = field(default_factory=dict)


def noms(titol: str, alies: Iterable[str]) -> list[str]:
    """El títol i els àlies, sense repetits; els llargs primer (perquè `Anna Puig` es compti
    abans que `Anna`)."""
    vistos, resultat = set(), []
    for n in [titol, *alies]:
        n = (n or "").strip()
        if n and n.casefold() not in vistos:
            vistos.add(n.casefold())
            resultat.append(n)
    return sorted(resultat, key=len, reverse=True)


class Mencions:
    """Troba mencions i recorda cada document preparat mentre el seu text no canvia."""

    def __init__(self, preparats: Preparats | None = None):
        """`preparats`: els textos preparats, si es comparteixen (els oblida qui els dona)."""
        self._propis = preparats is None
        self.preparats = preparats if preparats is not None else Preparats()
        self._cau: dict[object, _Preparat] = {}
        # On porta cada enllaç: (destí, carpeta de la nota del vault o None) → on. No depèn de
        # l'objectiu: serveix per a tots, fins que `oblida` (pot haver-hi fitxers nous).
        self._resolts: dict[tuple[str, object], object] = {}

    def _prepara(self, font: object, text: str) -> _Preparat:
        base = self.preparats.de(font, text)
        p = self._cau.get(font)
        if p is None or p.base is not base:
            p = self._cau[font] = _Preparat(base)
        return p

    def oblida(self, vives: Iterable[object] | None = None) -> None:
        """Buida la memòria cau, o hi deixa només aquestes fonts. Els enllaços es tornen a
        resoldre."""
        self._resolts.clear()
        if vives is None:
            self._cau.clear()
            if self._propis:
                self.preparats.oblida()
            return
        vives = set(vives)
        if self._propis:
            self.preparats.oblida(vives)
        self._cau = {k: v for k, v in self._cau.items() if k in vives}
        for p in self._cau.values():
            p.resultats.clear()  # depenen dels enllaços resolts

    def troba(
        self,
        objectiu: object,
        noms_objectiu: list[str],
        textos: Iterable[tuple[object, str]],
        clau: Callable[[str], bool],
        resol: Callable[[str, object], object],
        maxim: int = MAXIM,
    ) -> Resultat:
        """Les mencions d'`objectiu` a cada (font, text), en l'ordre donat; la font que és
        l'objectiu no compta. `clau(desti)`: si el nom d'un enllaç pot portar a l'objectiu (un
        filtre ràpid); `resol(desti, font)`: on porta de debò, que per a una nota del vault només
        pot dependre de la seva carpeta. `noms_objectiu`: com `noms`."""
        r = Resultat()
        clau_de: dict[str, bool] = {}
        # Cada nom, plegat un sol cop: es mira si hi és abans de cercar-lo de debò.
        plegats = [(plega_consulta(nom, _OPCIONS), nom) for nom in noms_objectiu]
        clau_objectiu = (objectiu, tuple(noms_objectiu))
        for font, text in textos:
            if font == objectiu:
                continue
            p = self._prepara(font, text)
            trobat = p.resultats.get(clau_objectiu)
            if trobat is None:
                while len(p.resultats) >= OBJECTIUS:
                    del p.resultats[next(iter(p.resultats))]  # el més antic
                trobat = p.resultats[clau_objectiu] = self._de_la_font(
                    p, font, objectiu, plegats, clau_de, clau, resol)
            enllacos, sense = trobat
            r.total_enllacos += len(enllacos)
            r.total_sense_enllac += len(sense)
            for a, b in enllacos[: max(maxim - len(r.enllacos), 0)]:
                r.enllacos.append(_mencio(font, text, a, b, True))
            for a, b in sense[: max(maxim - len(r.sense_enllac), 0)]:
                r.sense_enllac.append(_mencio(font, text, a, b, False))
        return r

    def _de_la_font(self, p: _Preparat, font, objectiu, plegats, clau_de: dict,
                    clau: Callable[[str], bool], resol: Callable[[str, object], object]):
        """Les posicions (al text sencer) dels enllaços i de les mencions sense enllaç."""
        base = p.base
        desp = base.desplacament
        carpeta = False  # encara no se sap (`Path.parent` costa, i gairebé mai no cal)
        enllacos: list[tuple[int, int]] = []
        tots = [(e, 0) for e in base.enllacos_capcalera] + [(e, desp) for e in base.enllacos]
        for e, d in tots:
            if not e.desti:
                continue
            passa = clau_de.get(e.desti)
            if passa is None:
                passa = clau_de[e.desti] = clau(e.desti)
            if not passa:
                continue
            # Un enllaç del projecte porta al mateix lloc des de qualsevol document; un del vault
            # depèn de la carpeta de la nota (§19).
            if carpeta is False:
                carpeta = font.parent if isinstance(font, Path) else None
            k = (e.desti, carpeta)
            if k not in self._resolts:
                self._resolts[k] = resol(e.desti, font)
            if self._resolts[k] == objectiu:
                enllacos.append((d + e.inici, d + e.fi))
        if not plegats:
            return enllacos, []
        cercador = base.cercador(_OPCIONS)  # del text sencer: la capçalera no hi compta
        trobades: list[tuple[int, int]] = []
        for plegat, nom in plegats:
            if plegat not in cercador.plegat:
                continue
            # Les d'un sol nom no s'encavalquen: només cal mirar-ho amb les dels noms d'abans.
            abans = trobades[:]
            for a, b in cercador.troba(nom):
                if a < desp:
                    continue
                a, b = a - desp, b - desp
                if base.zones.a(a) is not None or _dins(a, base.enllacos):
                    continue
                if abans and any(a < y and x < b for x, y in abans):
                    continue
                trobades.append((a, b))
        trobades.sort()
        return enllacos, [(desp + a, desp + b) for a, b in trobades]


def _dins(pos: int, enllacos: list[Enllac]) -> bool:
    for e in enllacos:  # en ordre: es pot parar en passar
        if e.inici > pos:
            return False
        if pos < e.fi:
            return True
    return False


def _mencio(font: object, text: str, a: int, b: int, enllac: bool) -> Mencio:
    linia = text.count("\n", 0, a) + 1
    return Mencio(font, a, b, _context(text, a, b, linia), enllac)


def enllac_per(mencio_text: str, candidats: list[str], porta: Callable[[str], bool]) -> str | None:
    """El `[[…]]` que convertiria una menció en enllaç: `[[menció]]` si ja hi porta, si no
    `[[candidat|menció]]` amb el primer candidat que hi porta. None si cap no hi porta."""
    if porta(mencio_text):
        return f"[[{mencio_text}]]"
    for c in candidats:
        if c and porta(c):
            return f"[[{c}|{mencio_text}]]"
    return None


def enllaca(text: str, canvis: list[tuple[int, int, str, str]]) -> tuple[str, int]:
    """El text amb cada (inici, fi, trobat, enllaç) canviat, si encara hi diu `trobat`.
    Torna el text nou i quants s'han fet."""
    fets = 0
    for a, b, trobat, nou in sorted(canvis, reverse=True):  # del final: les posicions no es mouen
        if text[a:b] == trobat:
            text = text[:a] + nou + text[b:]
            fets += 1
    return text, fets
