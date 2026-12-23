"""Els camps de la capçalera YAML d'un text, amb on es marca cadascun (`01 - Format.md`, §16 bis).

Els fan servir les consultes (`consulta.py`), les carpetes dinàmiques i la taula de resultats.
És a part de `consulta.py` perquè `preparat.py` els pugui recordar amb la resta del text preparat
(§32): llegir la capçalera de totes les notes a cada consulta era el que més costava. Sense Qt.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import lru_cache

from .capcalera import Capcalera
from .cerca import Opcions, plega


@dataclass(slots=True)
class CampValor:
    """Un camp d'una unitat: la clau, el valor (un text o una llista) i on es marca. No s'ha de
    modificar: el comparteixen tots els que llegeixen el document."""
    clau: str
    valor: object
    rang: tuple[int, int]


@lru_cache(maxsize=4096)
def plega_clau(clau: str) -> str:
    """Una clau de la capçalera per comparar-la: sense majúscules ni accents (`Capítol` i
    `capitol` són la mateixa), siguin quines siguin les opcions de la cerca."""
    return plega(clau.strip(), Opcions())[0]


def de_capcalera(cap: Capcalera) -> list[CampValor]:
    """Els camps de la capçalera (la d'un text sencer: hi comença), amb el valor marcat a la línia
    de la clau (o la clau, si el valor va a les línies de sota)."""
    if not cap.existeix:
        return []
    resultat = []
    inici = 0
    inicis = []
    for l in cap.linies:
        inicis.append(inici)
        inici += len(l)
    for nom in cap.claus():
        e = cap.entrada(nom)
        ini = inicis[e.inici]
        cru = cap.linies[e.inici]
        linia = cru.rstrip("\r\n")
        a, b = len(e.prefix), len(linia.rstrip())
        while a < b and cru[a] in " \t":
            a += 1
        if a >= b:
            a, b = 0, len(e.prefix.rstrip(":"))
        resultat.append(CampValor(sys.intern(nom), cap.get(nom), (ini + a, ini + max(b, a + 1))))
    return resultat
