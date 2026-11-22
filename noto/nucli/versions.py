"""Instantànies a `.versions/` (P4), les mateixes que fa i llegeix Fàbula.

`.versions/<grup>/<nom sense .md>.<AAAAMMDD-HHMMSS>.md`, amb el contingut exacte
del fitxer (`01 - Format.md`, §9; Fàbula: `fabula/project.c`, `project_snapshot`).

- No se'n fa cap d'idèntica a la darrera.
- Si el nom d'aquell segon ja hi és amb un altre contingut, es fa servir el segon
  següent: Fàbula només reconeix els noms amb exactament aquesta forma.
- De cada fitxer se'n guarden `MAXIM`; les més antigues van a la paperera com a
  `versio-<nom de la instantània>`, com fa Fàbula. Mai no s'esborra res.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath

from . import fitxer, paperera
from .capcalera import Capcalera
from .document import Document
from .noms import es_id_valid
from .recompte import compta

CARPETA = ".versions"
MAXIM = 20  # FK_VERSIONS_MAX
# Els noms de Fàbula i, per llegir les que hagi fet una versió anterior de Noto, amb `-2`.
_RE_MARCA = re.compile(r"\.(\d{8}-\d{6})(?:-(\d+))?\.md$")


@dataclass(frozen=True)
class Versio:
    cami: Path
    moment: datetime
    paraules: int


def carpeta_de(arrel: Path, relatiu: str) -> Path:
    """`manuscrit/10-x.md` → `<arrel>/.versions/manuscrit`."""
    pare = PurePosixPath(relatiu).parent
    return Path(arrel) / CARPETA / Path(*pare.parts)


def _trobades(arrel: Path, relatiu: str) -> list[tuple[str, int, Path]]:
    carpeta = carpeta_de(arrel, relatiu)
    if not carpeta.is_dir():
        return []
    stem = PurePosixPath(relatiu).stem
    trobades = []
    for p in carpeta.iterdir():
        m = _RE_MARCA.search(p.name)
        if m and p.name[: m.start()] == stem and p.is_file():
            trobades.append((m.group(1), int(m.group(2) or 1), p))
    return sorted(trobades)


def llista(arrel: Path, relatiu: str) -> list[Path]:
    """Les instantànies d'un fitxer, de la més antiga a la més nova."""
    return [p for _, _, p in _trobades(arrel, relatiu)]


def desa(arrel: Path, relatiu: str, dades: bytes, moment: datetime | None = None) -> Path:
    """Desa una instantània i en torna el camí (o el de la darrera, si és idèntica).
    No sobreescriu mai res."""
    moment = (moment or datetime.now()).replace(microsecond=0)
    anteriors = llista(arrel, relatiu)
    if anteriors and anteriors[-1].read_bytes() == dades:
        return anteriors[-1]
    carpeta = carpeta_de(arrel, relatiu)
    carpeta.mkdir(parents=True, exist_ok=True)
    stem = PurePosixPath(relatiu).stem
    cami = carpeta / f"{stem}.{moment:%Y%m%d-%H%M%S}.md"
    while cami.exists():
        if cami.read_bytes() == dades:
            return cami  # la mateixa instantània, el mateix segon
        moment += timedelta(seconds=1)
        cami = carpeta / f"{stem}.{moment:%Y%m%d-%H%M%S}.md"
    # Les dades ja són bytes exactes: es desen sense tornar-les a codificar.
    text = dades.decode("utf-8")
    bom = text.startswith(fitxer.BOM)
    fitxer.desa(cami, text[1:] if bom else text, empremta=None, bom=bom)
    poda(arrel, relatiu)
    return cami


def poda(arrel: Path, relatiu: str, maxim: int = MAXIM) -> list[Path]:
    """Mou a la paperera les instantànies que passen de `maxim`, les més antigues."""
    sobren = llista(arrel, relatiu)[:-maxim] if maxim else []
    return [paperera.mou(arrel, p, f"versio-{p.name}") for p in sobren]


def versions(arrel: Path, relatiu: str) -> list[Versio]:
    """Les instantànies amb l'hora i les paraules, de la més nova a la més antiga."""
    resultat = []
    for marca, _n, p in reversed(_trobades(arrel, relatiu)):
        try:
            text = fitxer.llegeix(p).text
        except (OSError, UnicodeDecodeError):
            continue
        resultat.append(Versio(p, datetime.strptime(marca, "%Y%m%d-%H%M%S"), compta(Document.de_text(text).cos)))
    return resultat


def per_recuperar(actual: str, versio: str) -> str:
    """El text de la versió, però amb l'`id:` del fitxer d'ara: és el mateix document
    (com fa Fàbula, `project_restore`)."""
    id_actual = Document.de_text(actual).capcalera.text_de("id")
    if not es_id_valid(id_actual):
        return versio
    doc = Document.de_text(versio)
    if doc.capcalera.text_de("id") == id_actual:
        return versio
    doc.capcalera.posa("id", id_actual)
    return doc.text()
