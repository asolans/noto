"""Instantànies a `.versions/` (P4), amb el nom que fa servir Fàbula.

`.versions/<grup>/<nom sense .md>.<AAAAMMDD-HHMMSS>.md`, amb el contingut exacte
del fitxer abans del canvi (`01 - Format.md`, §9).
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path, PurePosixPath

from . import fitxer

CARPETA = ".versions"
_RE_MARCA = re.compile(r"\.(\d{8}-\d{6})(?:-(\d+))?\.md$")


def carpeta_de(arrel: Path, relatiu: str) -> Path:
    """`manuscrit/10-x.md` → `<arrel>/.versions/manuscrit`."""
    pare = PurePosixPath(relatiu).parent
    return Path(arrel) / CARPETA / Path(*pare.parts)


def desa(arrel: Path, relatiu: str, dades: bytes, moment: datetime | None = None) -> Path:
    """Desa una instantània i en torna el camí. No sobreescriu mai res."""
    moment = moment or datetime.now()
    carpeta = carpeta_de(arrel, relatiu)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = f"{PurePosixPath(relatiu).stem}.{moment:%Y%m%d-%H%M%S}"
    cami, n = carpeta / f"{base}.md", 2
    while cami.exists():
        if cami.read_bytes() == dades:
            return cami  # la mateixa instantània, el mateix segon
        cami, n = carpeta / f"{base}-{n}.md", n + 1
    # Les dades ja són bytes exactes: es desen sense tornar-les a codificar.
    text = dades.decode("utf-8")
    bom = text.startswith(fitxer.BOM)
    fitxer.desa(cami, text[1:] if bom else text, empremta=None, bom=bom)
    return cami


def llista(arrel: Path, relatiu: str) -> list[Path]:
    """Les instantànies d'un fitxer, de la més antiga a la més nova."""
    carpeta = carpeta_de(arrel, relatiu)
    if not carpeta.is_dir():
        return []
    stem = PurePosixPath(relatiu).stem
    trobades = []
    for p in carpeta.iterdir():
        m = _RE_MARCA.search(p.name)
        if m and p.name[: m.start()] == stem:
            trobades.append((m.group(1), int(m.group(2) or 1), p))
    return [p for _, _, p in sorted(trobades)]
