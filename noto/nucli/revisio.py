"""Llistar i resoldre les marques d'un capítol (`01 - Format.md`, §17).

Les marques són les del menú *Marques* (§14): la revisió (CriticMarkup) i les
que l'autor es posa per a ell (`%% %%`, `TODO`, `[?]`). Aquí es troben en un text
i es calcula com queda cada una en resoldre-la. Sense Qt: la interfície aplica
el canvi a l'editor perquè es pugui desfer.

Les posicions són sempre les del text sencer del fitxer (capçalera inclosa), amb
salts de línia `\\n`, com a l'editor.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .anotacions import AFEGIT, COMENTARI, DUBTE, NOTA, RESSALT, SUBSTITUCIO, TODO, TRET
from .document import Document
from .marques import BLOC_CODI, CODI, COMENTARI as COMENTARI_HTML, NOTA as ZONA_NOTA, zones

REVISIO = (AFEGIT, TRET, SUBSTITUCIO)  # les que es poden acceptar o rebutjar
TIPUS = (AFEGIT, TRET, SUBSTITUCIO, COMENTARI, RESSALT, NOTA, TODO, DUBTE)
# Les marques per a mi, les úniques que compten al vault de recerca: les de revisió són per
# preparar el text que es compilarà, i el vault no es compila (§17).
PER_A_MI = (NOTA, TODO, DUBTE)

# Una marca no passa d'un paràgraf a un altre (§13): `.` sense línia buida.
_DINS = r"(?:(?!\n[ \t]*\n).)*?"
_RE_CRITIC = re.compile(
    r"\{\+\+(?P<afegit>" + _DINS + r")\+\+\}"
    r"|\{--(?P<tret>" + _DINS + r")--\}"
    r"|\{~~(?P<vell>" + _DINS + r")~>(?P<nou>" + _DINS + r")~~\}"
    r"|\{==(?P<ressalt>" + _DINS + r")==\}(?:\{>>(?P<sobre>" + _DINS + r")<<\})?"
    r"|\{>>(?P<comentari>" + _DINS + r")<<\}",
    re.S,
)
_RE_PER_A_MI = re.compile(r"(?P<todo>\bTODO\b)|(?P<dubte>\[\?\])")
_RE_MARCA_DE_LLISTA = re.compile(r"[ \t>]*(?:[-*+]|[0-9]+[.)])[ \t]+")


@dataclass(frozen=True)
class Marca:
    tipus: str
    inici: int
    fi: int
    text: str  # el que diu: el text afegit o tret, el comentari, la nota…
    nou: str = ""  # a la substitució, el text nou
    sobre: str = ""  # al comentari, el text ressaltat que comenta (si n'hi ha)
    linia: int = 1


@dataclass(frozen=True)
class Canvi:
    inici: int
    fi: int
    text: str


def troba(text: str, vault: bool = False) -> list[Marca]:
    """Les marques del cos, en ordre. No compten les de la capçalera, el codi o els
    comentaris HTML; dins d'una nota `%% %%` només hi ha la nota. Amb `vault` (una nota
    del vault de recerca), només les marques per a mi (`PER_A_MI`)."""
    desp = Document.de_text(text).desplacament
    cos = text[desp:]
    zs = zones(cos)
    resultat: list[Marca] = []

    def amagada(pos: int, tambe_notes: bool = True) -> bool:
        z = zs.a(pos)
        return z is not None and (z.tipus in (CODI, BLOC_CODI, COMENTARI_HTML)
                                  or (tambe_notes and z.tipus == ZONA_NOTA))

    for z in zs:
        if z.tipus == ZONA_NOTA:
            resultat.append(Marca(NOTA, desp + z.inici, desp + z.fi, cos[z.inici + 2 : z.fi - 2].strip()))
    for m in _RE_CRITIC.finditer(cos):
        if amagada(m.start()):
            continue
        g = m.groupdict()
        a, b = desp + m.start(), desp + m.end()
        if g["afegit"] is not None:
            resultat.append(Marca(AFEGIT, a, b, g["afegit"]))
        elif g["tret"] is not None:
            resultat.append(Marca(TRET, a, b, g["tret"]))
        elif g["vell"] is not None:
            resultat.append(Marca(SUBSTITUCIO, a, b, g["vell"], nou=g["nou"]))
        elif g["sobre"] is not None:
            resultat.append(Marca(COMENTARI, a, b, g["sobre"], sobre=g["ressalt"]))
        elif g["ressalt"] is not None:
            resultat.append(Marca(RESSALT, a, b, g["ressalt"]))
        else:
            resultat.append(Marca(COMENTARI, a, b, g["comentari"]))
    critic = [(m.inici, m.fi) for m in resultat if m.tipus != NOTA]
    for m in _RE_PER_A_MI.finditer(cos):
        if amagada(m.start()):
            continue
        a = desp + m.start()
        if any(i <= a < f for i, f in critic):
            continue  # un TODO dins d'un comentari de revisió és part del comentari
        tipus = TODO if m.group("todo") else DUBTE
        fi_linia = text.find("\n", a)
        resta = text[desp + m.end() : fi_linia if fi_linia >= 0 else len(text)].strip()
        if tipus == DUBTE:  # el que es dubta és el que hi ha davant
            inici_linia = text.rfind("\n", 0, a) + 1
            abans = text[inici_linia:a]
            # `- [?] Era a Delft`: davant només hi ha la marca de la llista; es dubta de l'element.
            if not _RE_MARCA_DE_LLISTA.fullmatch(abans):
                resta = abans.strip()
        resultat.append(Marca(tipus, a, desp + m.end(), resta))
    if vault:
        resultat = [m for m in resultat if m.tipus in PER_A_MI]
    resultat.sort(key=lambda m: m.inici)
    linia, pos = 1, 0
    numerades = []
    for m in resultat:
        linia += text.count("\n", pos, m.inici)
        pos = m.inici
        numerades.append(Marca(m.tipus, m.inici, m.fi, m.text, m.nou, m.sobre, linia))
    return numerades


def a_la_posicio(marques: list[Marca], pos: int) -> Marca | None:
    """La marca que conté la posició (també just al final, on queda el cursor)."""
    for m in marques:
        if m.inici <= pos <= m.fi:
            return m
    return None


def _sense_espai_doble(text: str, inici: int, fi: int) -> tuple[int, int]:
    """En treure del tot un tros, que no quedin dos espais ni un espai davant de la puntuació."""
    abans = text[inici - 1] if inici > 0 else "\n"
    despres = text[fi] if fi < len(text) else "\n"
    if abans == " " and (despres in " \n.,;:!?…)»" or fi == len(text)):
        return inici - 1, fi
    if despres == " " and abans in "\n(«":
        return inici, fi + 1
    return inici, fi


def resol(text: str, marca: Marca, accepta: bool = True) -> Canvi:
    """El canvi que resol la marca. Acceptar una revisió deixa el text nou; rebutjar-la,
    el d'abans. El comentari, el ressalt i les marques per a mi es tanquen igual
    tant si s'accepten com si no: el comentari i la nota desapareixen, i el text
    ressaltat o comentat es queda."""
    t = marca.tipus
    if t == AFEGIT:
        nou = marca.text if accepta else ""
    elif t == TRET:
        nou = "" if accepta else marca.text
    elif t == SUBSTITUCIO:
        nou = marca.nou if accepta else marca.text
    elif t == RESSALT:
        nou = marca.text
    elif t == COMENTARI:
        nou = marca.sobre
    else:  # NOTA, TODO, DUBTE
        nou = ""
    inici, fi = marca.inici, marca.fi
    if not nou:
        inici, fi = _sense_espai_doble(text, inici, fi)
        if t == TODO and fi < len(text) and text[fi] == " " and (inici == 0 or text[inici - 1] in "\n "):
            fi += 1  # «TODO revisar» → «revisar»
    return Canvi(inici, fi, nou)


def aplica(text: str, canvis: list[Canvi]) -> str:
    """Aplica canvis que no s'encavalquen, de darrere cap endavant."""
    for c in sorted(canvis, key=lambda c: c.inici, reverse=True):
        text = text[: c.inici] + c.text + text[c.fi :]
    return text


def resol_totes(text: str, marques: list[Marca], accepta: bool = True) -> str:
    """El text amb totes les revisions (afegit, tret, substitució) acceptades o rebutjades.
    Els comentaris, els ressalts i les marques per a mi no es toquen."""
    canvis, darrer = [], -1
    for m in marques:
        if m.tipus in REVISIO:
            c = resol(text, m, accepta)
            if c.inici < darrer:  # l'espai que es treu ja és d'un canvi anterior
                c = Canvi(darrer, c.fi, c.text)
            canvis.append(c)
            darrer = c.fi
    return aplica(text, canvis)
