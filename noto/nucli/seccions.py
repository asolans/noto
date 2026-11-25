"""On és la secció (`#Títol`) o el bloc (`#^id`) d'un enllaç dins d'un text (`01 - Format.md`, §19).

Com a Obsidian: les capçaleres són les ATX (`#` a `######`) fora de la capçalera YAML i del
codi, i es comparen sense majúscules, amb els espais plegats i sense els caràcters que
Obsidian treu dels enllaços (`# | ^ : % [ ]`). `[[nota#A#B]]` és la capçalera B que ve
després de la A. Un bloc és un paràgraf acabat en ` ^id` (o seguit d'una línia amb `^id`).
"""

from __future__ import annotations

import re

from .document import Document
from .marques import zones

_RE_CAPCALERA = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$", re.M)
_RE_BLOC = re.compile(r"(?:^|[ \t])\^([A-Za-z0-9-]+)[ \t]*$", re.M)
_RE_TRETS = re.compile(r"[#|^:%\[\]]")


def normalitza(titol: str) -> str:
    return " ".join(_RE_TRETS.sub(" ", titol).split()).casefold()


def capcaleres(text: str) -> list[tuple[int, str]]:
    """(posició al text, títol) de cada capçalera, en ordre."""
    doc = Document.de_text(text)
    cos, z = doc.cos, zones(doc.cos)
    return [(doc.desplacament + m.start(), m.group(1).strip())
            for m in _RE_CAPCALERA.finditer(cos) if z.a(m.start()) is None]


def posicio(text: str, seccio: str) -> int | None:
    """On comença la secció o el bloc (`seccio` sense el primer `#`), o None si no hi és."""
    seccio = seccio.strip()
    if seccio.startswith("^"):
        return _bloc(text, seccio[1:].strip())
    parts = [normalitza(p) for p in seccio.split("#") if p.strip()]
    if not parts:
        return None
    totes = [(p, normalitza(t)) for p, t in capcaleres(text)]
    pos, trobada = -1, None
    for part in parts:
        trobada = next((p for p, t in totes if p > pos and t == part), None)
        if trobada is None:
            break
        pos = trobada
    if trobada is None:  # l'ordre no lliga: com a mínim, la darrera
        trobada = next((p for p, t in totes if t == parts[-1]), None)
    return trobada


def _bloc(text: str, id_: str) -> int | None:
    if not id_:
        return None
    doc = Document.de_text(text)
    cos, z = doc.cos, zones(doc.cos)
    for m in _RE_BLOC.finditer(cos):
        if m.group(1).casefold() != id_.casefold() or z.a(m.start(1)) is not None:
            continue
        linia = cos.rfind("\n", 0, m.start()) + 1
        fi = linia
        if not cos[linia:m.start()].strip():  # l'id sol en una línia: és del bloc d'abans
            fi = max(0, linia - 1)
            while fi > 0 and cos[fi - 1] == "\n":
                fi -= 1
        inici = cos.rfind("\n\n", 0, fi)
        return doc.desplacament + (0 if inici < 0 else inici + 2)
    return None
