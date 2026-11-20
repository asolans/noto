"""La paperera del projecte (P4): retirar és moure, mai esborrar.

`.paperera/<grup>/<AAAAMMDD-HHMMSS>-<nom>`, amb el fitxer tal com era
(`01 - Format.md`, §9). **(provisional)**: cal contrastar amb Fàbula si fa
servir subcarpetes per grup.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path, PurePosixPath

CARPETA = ".paperera"


def retira(arrel: Path, relatiu: str, moment: datetime | None = None) -> Path:
    """Mou `relatiu` a la paperera i en torna el camí nou. No sobreescriu mai res."""
    moment = moment or datetime.now()
    origen = Path(arrel) / relatiu
    if not origen.is_file():
        raise FileNotFoundError(origen)
    ruta = PurePosixPath(relatiu)
    carpeta = Path(arrel) / CARPETA / Path(*ruta.parent.parts)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = f"{moment:%Y%m%d-%H%M%S}-{ruta.stem}"
    desti, n = carpeta / f"{base}{ruta.suffix}", 2
    while desti.exists():
        desti, n = carpeta / f"{base}-{n}{ruta.suffix}", n + 1
    # Mateix disc: un rename. A Windows, os.rename no sobreescriu (i ja s'ha comprovat).
    os.rename(origen, desti)
    return desti
