"""Cerca de text, sense distingir majúscules ni accents si no es demana (P7, P8).

Les posicions que es tornen són sempre les del text original, encara que per
comparar es faci servir una versió «plegada» (sense majúscules, sense accents i
amb la tipografia unificada: ’ és ', « » són ", l'espai no separable és un espai).
Així es pot cercar `l'Anna` en un text on la tipografia automàtica ha escrit
`l’Anna`, o `cafe` i trobar `cafè`.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

# Caràcters que la tipografia automàtica (o un altre editor) pot haver canviat.
# Sempre es plegen, també quan es distingeixen accents i majúscules.
EQUIVALENTS = {
    "’": "'", "‘": "'", "ʼ": "'",
    "«": '"', "»": '"', "“": '"', "”": '"',
    " ": " ", " ": " ",
}

_RE_NO_ASCII = re.compile(r"[^\x00-\x7f]")


@dataclass(frozen=True)
class Opcions:
    majuscules: bool = False  # distingeix majúscules
    accents: bool = False  # distingeix accents
    paraula: bool = False  # només paraules senceres
    # Al manuscrit, cada escena per separat (les consultes de la cerca a tot el projecte,
    # `consulta.avalua_unitats`); la cerca d'un text no en fa cas.
    escenes: bool = False


def _plega_caracter(c: str, opcions: Opcions) -> str:
    c = EQUIVALENTS.get(c, c)
    if not opcions.accents:
        # NFD i no NFKD: només es treuen els accents. NFKD també desfaria «…» en
        # tres punts o «ﬁ» en dues lletres, i canviaria les posicions.
        c = "".join(x for x in unicodedata.normalize("NFD", c) if not unicodedata.combining(x))
    if not opcions.majuscules:
        c = c.casefold()
    return c


@lru_cache(maxsize=512)
def plega_consulta(consulta: str, opcions: Opcions) -> str:
    """El que es cerca, plegat caràcter a caràcter (com el text). Es recorda: el mateix nom
    es cerca a molts documents (`Cercador.troba`, mencions)."""
    return "".join(_plega_caracter(c, opcions) for c in consulta)


def _plega_regular(text: str, opcions: Opcions, taula: dict[str, str]) -> str:
    """Un tros on cada caràcter es plega en un de sol (les posicions no canvien)."""
    base = text if opcions.majuscules else text.casefold()
    if not taula:
        return base
    return _RE_NO_ASCII.sub(lambda m: taula.get(m.group(), m.group()), base)


def plega(text: str, opcions: Opcions) -> tuple[str, list[int] | None]:
    """El text plegat i, si no té la mateixa llargada, d'on surt cada caràcter.

    El cas habitual és que cada caràcter es plegui en un de sol (`À` → `a`) i les
    posicions no canviïn: llavors es fa amb `str.casefold` i canviant només els
    caràcters que no són ASCII, que és ràpid amb un llibre sencer. Si n'hi ha
    algun que canvia de llargada (`ß` → `ss`, accents combinats escrits a part),
    només aquests es pleguen un per un, i es guarda d'on surt cada caràcter.
    """
    taula: dict[str, str] = {}
    irregulars: list[str] = []
    for c in set(_RE_NO_ASCII.findall(text)):
        p = _plega_caracter(c, opcions)
        # També és irregular si casefold el fa més llarg (İ, ﬁ): el tros regular
        # aplica casefold abans de la taula.
        if len(p) != 1 or (not opcions.majuscules and len(c.casefold()) != 1):
            irregulars.append(c)
        elif p != c:
            taula[c] = p
    if not opcions.majuscules:
        # La taula s'aplica després de casefold: hi han de ser les minúscules.
        taula = {c.casefold(): p for c, p in taula.items()} | taula
    if not irregulars:
        return _plega_regular(text, opcions, taula), None
    trossos: list[str] = []
    origen: list[int] = []
    pos = 0
    for m in re.finditer("[" + "".join(map(re.escape, irregulars)) + "]", text):
        i = m.start()
        if i > pos:
            trossos.append(_plega_regular(text[pos:i], opcions, taula))
            origen.extend(range(pos, i))
        p = _plega_caracter(m.group(), opcions)
        trossos.append(p)
        origen.extend([i] * len(p))
        pos = i + 1
    trossos.append(_plega_regular(text[pos:], opcions, taula))
    origen.extend(range(pos, len(text)))
    return "".join(trossos), origen


def _de_paraula(c: str) -> bool:
    return c.isalnum() or c in "_·" or bool(unicodedata.combining(c))


class Cercador:
    """Un text preparat per fer-hi diverses cerques amb les mateixes opcions."""

    def __init__(self, text: str, opcions: Opcions = Opcions(),
                 plegat: tuple[str, list[int] | None] | None = None):
        """`plegat`: el que torna `plega(text, opcions)`, si ja es té (`preparat.Preparat`)."""
        self.text = text
        self.opcions = opcions
        self.plegat, self._origen = plegat if plegat is not None else plega(text, opcions)
        self._paraules: frozenset[str] | None = None

    def paraules(self, patro: re.Pattern) -> frozenset[str]:
        """Les paraules diferents del text plegat (`patro` diu què és una paraula), un sol cop."""
        if self._paraules is None:
            self._paraules = frozenset(patro.findall(self.plegat))
        return self._paraules

    def _original(self, a: int, b: int) -> tuple[int, int]:
        if self._origen is None:
            return a, b
        inici = self._origen[a]
        # El final és on comença el caràcter plegat següent: així s'hi inclouen
        # els accents combinats que s'han tret en plegar.
        fi = self._origen[b] if b < len(self._origen) else len(self.text)
        return inici, max(fi, inici + 1)

    def _sencera(self, a: int, b: int) -> bool:
        t = self.text
        return (a == 0 or not _de_paraula(t[a - 1])) and (b == len(t) or not _de_paraula(t[b]))

    def troba(self, consulta: str) -> list[tuple[int, int]]:
        """Les coincidències (inici, fi), en ordre i sense encavalcar-se."""
        q = plega_consulta(consulta, self.opcions)
        if not q:
            return []
        resultats = []
        pos = 0
        while (i := self.plegat.find(q, pos)) >= 0:
            a, b = self._original(i, i + len(q))
            if self.opcions.paraula and not self._sencera(a, b):
                pos = i + 1
                continue
            resultats.append((a, b))
            pos = i + len(q)
        return resultats

    def troba_patro(self, patro: re.Pattern) -> list[tuple[int, int]]:
        """Les coincidències d'una expressió regular feta per al text plegat (la consulta ja
        s'ha de plegar amb les mateixes opcions), amb les posicions del text original."""
        resultats = []
        for m in patro.finditer(self.plegat):
            if m.end() > m.start():
                resultats.append(self._original(m.start(), m.end()))
        return resultats


def troba(text: str, consulta: str, opcions: Opcions = Opcions()) -> list[tuple[int, int]]:
    return Cercador(text, opcions).troba(consulta)


def substitueix(text: str, coincidencies: list[tuple[int, int]], nou: str) -> str:
    """El text amb cada coincidència canviada per `nou`."""
    trossos, pos = [], 0
    for a, b in coincidencies:
        trossos += [text[pos:a], nou]
        pos = b
    trossos.append(text[pos:])
    return "".join(trossos)
