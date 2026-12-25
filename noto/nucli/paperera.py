"""La paperera del projecte (P4): retirar és moure, mai esborrar.

`.paperera/<AAAAMMDD-HHMMSS>-<nom del fitxer>`, tot a la mateixa carpeta, com fa
Fàbula (`fabula/project.c`, `trash_path`; `01 - Format.md`, §9). Si el nom ja hi
és, `<AAAAMMDD-HHMMSS>-1-<nom>`, `-2-`…
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from . import cessio, fitxer

CARPETA = ".paperera"


def mou(arrel: Path, origen: Path, nom: str, moment: datetime | None = None) -> Path:
    """Mou el fitxer `origen` a la paperera amb el nom `nom` (i la marca de temps davant)."""
    cessio.comprova(origen)
    moment = moment or datetime.now()
    if not origen.is_file():
        raise FileNotFoundError(origen)
    carpeta = Path(arrel) / CARPETA
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = f"{moment:%Y%m%d-%H%M%S}"
    desti, k = carpeta / f"{marca}-{nom}", 1
    while desti.exists():
        desti, k = carpeta / f"{marca}-{k}-{nom}", k + 1
    # Mateix disc: un rename. A Windows, os.rename no sobreescriu (i ja s'ha comprovat).
    fitxer.reintenta(os.rename, origen, desti)
    return desti


def retira(arrel: Path, relatiu: str, moment: datetime | None = None) -> Path:
    """Mou `relatiu` a la paperera i en torna el camí nou. No sobreescriu mai res."""
    origen = Path(arrel) / relatiu
    return mou(arrel, origen, origen.name, moment)
