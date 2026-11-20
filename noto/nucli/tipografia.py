"""Tipografia mentre s'escriu (P8): « », —, …, ’ per al català i el castellà.

Les regles reben el text de la línia fins al cursor, amb el caràcter que
s'acaba d'escriure al final, i diuen què cal substituir. No toquen res dins
del codi, dels enllaços, dels comentaris HTML ni de les adreces; la capçalera
YAML i els blocs de codi els exclou l'editor, que sap en quin bloc és.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

OBERTURA = set(" \t([{«“‘—–-/")

_RE_ADRECA = re.compile(r"[a-z][a-z0-9+.\-]*://\S*$", re.I)


@dataclass(frozen=True)
class Substitucio:
    """Substitueix els `llargada` darrers caràcters per `text`."""

    llargada: int
    text: str


def literal(abans: str) -> bool:
    """Cert si el cursor és dins de codi, d'un enllaç, d'un comentari o d'una adreça."""
    if abans.count("`") % 2:
        return True
    if abans.rfind("[[") > abans.rfind("]]"):
        return True
    if abans.rfind("<!--") > abans.rfind("-->"):
        return True
    if abans.rfind("](") > abans.rfind(")"):
        return True
    return bool(_RE_ADRECA.search(abans))


def substitucio(linia: str) -> Substitucio | None:
    """Què cal canviar després d'escriure l'últim caràcter de `linia`."""
    if not linia:
        return None
    c = linia[-1]
    abans = linia[:-1]
    if c not in "\"'.-" and not abans.endswith("--"):
        return None
    if literal(abans):
        return None
    anterior = abans[-1:] or " "

    if c == '"':
        return Substitucio(1, "«" if anterior in OBERTURA else "»")
    if c == "'":
        return Substitucio(1, "‘" if anterior in OBERTURA - {"-", "—", "–"} else "’")
    if c == "." and linia.endswith("...") and not linia.endswith("...."):
        return Substitucio(3, "…")
    if c not in "->}" and abans.endswith("--"):
        # `--` es converteix en guió llarg quan arriba el caràcter següent, perquè
        # `---` (separador, YAML), `{--` (CriticMarkup) i `<!--` no s'han de tocar.
        abans_del_guio = abans[-3:-2]
        if abans_del_guio not in ("-", "{", "!", "<"):
            return Substitucio(3, "—" + c)
    return None
