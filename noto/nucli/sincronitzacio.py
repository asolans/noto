"""Rastres de les eines de sincronització (P11).

Noto no sincronitza, però conviu amb qui ho fa. Quan dues màquines canvien
el mateix fitxer, l'eina en deixa una còpia al costat amb un nom propi:

- Syncthing: `nom.sync-conflict-20261120-135948-ABCDEF7.md`
- ownCloud: `nom_conflict-20261120-135948.md`
- Nextcloud: `nom (conflicted copy 2026-11-20 135948).md`
- Dropbox: `nom (Anna's conflicted copy 2026-11-20).md`, o traduït:
  `nom (còpia en conflicte de Anna 2026-11-20).md`

I git, en fusionar, deixa marques dins del text (`<<<<<<<`, `=======`, `>>>>>>>`).
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

_PATRONS = [
    re.compile(r"^(?P<base>.+?)\.sync-conflict-\d{8}-\d{6}-[A-Z0-9]{7}(?P<ext>\.[^.]*)?$"),
    re.compile(r"^(?P<base>.+?)_conflict-\d{8}-\d{6}(?P<ext>\.[^.]*)?$"),
    # Entre parèntesis, en qualsevol llengua (conflict, conflicte, conflicto, conflit,
    # Konflikt…) i amb la data, perquè «La guerra (el conflicte).md» no és cap còpia.
    re.compile(
        r"^(?P<base>.+?) \([^()]*(?:conflict|conflit|konflikt)[^()]*\d{4}-\d{2}-\d{2}[^()]*\)"
        r"(?: \(\d+\))?(?P<ext>\.[^.]*)?$",
        re.IGNORECASE,
    ),
]

_RE_GIT = re.compile(r"^<{7}(?: .*)?\r?\n(?:.*\r?\n)*?={7}\r?\n(?:.*\r?\n)*?>{7}(?: .*)?$", re.MULTILINE)


def original_de(nom: str) -> str | None:
    """Si `nom` és una còpia en conflicte, el nom del fitxer original; si no, `None`."""
    for patro in _PATRONS:
        m = patro.match(nom)
        if m:
            return m.group("base") + (m.group("ext") or "")
    return None


def es_copia_en_conflicte(cami: str | PurePosixPath) -> bool:
    return original_de(PurePosixPath(cami).name) is not None


def ve_de_la_pi(nom: str) -> bool:
    """La còpia l'ha feta Noto en enviar un document a la Pi (`01 - Format.md`, §29)."""
    return "(còpia en conflicte de la Pi " in nom


def te_marques_de_git(text: str) -> bool:
    """El text té un conflicte de git per resoldre (les tres marques, en ordre)."""
    return "<<<<<<<" in text and _RE_GIT.search(text) is not None
