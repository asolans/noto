"""Noms de fitxer, comparació de noms i identificadors (`01 - Format.md`, §8)."""

from __future__ import annotations

import re
import secrets
import unicodedata
from collections.abc import Iterable
from pathlib import Path

_RE_PREFIX = re.compile(r"^\d+-")
_RE_XIFRES = re.compile(r"(\d+)")


def sense_accents(text: str) -> str:
    descompost = unicodedata.normalize("NFKD", text)
    return "".join(c for c in descompost if not unicodedata.combining(c))


def normalitza(text: str) -> str:
    """Clau de comparació: sense majúscules, sense accents, espais únics (P6)."""
    return " ".join(sense_accents(text).casefold().split())


def slug(text: str) -> str:
    """`Anna Puig` → `anna-puig`. Només `a-z`, `0-9` i `-`."""
    ascii_ = sense_accents(text).replace("·", "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")
    return s or "sense-titol"


def treu_prefix(nom: str) -> str:
    """`10-el-pou` → `el-pou`."""
    return _RE_PREFIX.sub("", nom, count=1)


def titol_de_nom(nom: str) -> str:
    """`40-sense-capcalera` → `sense capcalera` (com Fàbula, §4)."""
    text = " ".join(re.split(r"[-_\s]+", treu_prefix(nom))).strip()
    return text or nom


def ordre_natural(nom: str) -> list:
    """Clau d'ordenació: `2-` abans de `10-`, sense distingir majúscules."""
    return [int(t) if t.isdigit() else t.casefold() for t in _RE_XIFRES.split(nom)]


def nom_lliure(carpeta: Path, base: str, extensio: str = ".md") -> Path:
    """`base.md`, o `base-2.md`, `base-3.md`… si ja n'hi ha un (sense distingir majúscules)."""
    ocupats = {p.name.casefold() for p in carpeta.iterdir()} if carpeta.is_dir() else set()
    candidat, n = f"{base}{extensio}", 2
    while candidat.casefold() in ocupats:
        candidat = f"{base}-{n}{extensio}"
        n += 1
    return carpeta / candidat


def nou_id(existents: Iterable[str] = ()) -> str:
    """8 xifres hexadecimals que no coincideixen amb cap `id` existent."""
    usats = {e.casefold() for e in existents}
    while True:
        candidat = secrets.token_hex(4)
        if candidat not in usats:
            return candidat
