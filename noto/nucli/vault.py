"""El vault de recerca: què se'n mostra i com s'obre cada fitxer (`01 - Format.md`, §19)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .noms import ordre_natural
from .projecte import Element

NOTA = "nota"
PDF = "pdf"
OFFICE = "office"
IMATGE = "imatge"

EXTENSIONS: dict[str, str] = {
    ".md": NOTA,
    ".pdf": PDF,
    **dict.fromkeys(
        (".odt", ".ods", ".odp", ".odg", ".doc", ".docx", ".rtf", ".xls", ".xlsx", ".ppt", ".pptx"), OFFICE
    ),
    **dict.fromkeys(
        (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tif", ".tiff", ".avif", ".heic"), IMATGE
    ),
}


def tipus_de(nom: str | Path) -> str | None:
    """El tipus d'un fitxer per l'extensió, o `None` si no és d'un format conegut."""
    return EXTENSIONS.get(Path(nom).suffix.casefold())


@dataclass(frozen=True)
class Entrada:
    cami: Path
    tipus: str | None  # None: una carpeta

    @property
    def carpeta(self) -> bool:
        return self.tipus is None

    @property
    def nom(self) -> str:
        """El que es mostra: les notes, sense `.md`, com a Obsidian."""
        return self.cami.stem if self.tipus == NOTA else self.cami.name


def llista(carpeta: Path) -> list[Entrada]:
    """El que es mostra d'una carpeta del vault: primer les carpetes, després els fitxers.

    No hi surt res que comenci per punt ni cap fitxer d'un format desconegut. Si la
    carpeta no es pot llegir, es torna una llista buida.
    """
    carpetes, fitxers = [], []
    try:
        with os.scandir(carpeta) as it:
            for e in it:
                if e.name.startswith("."):
                    continue
                try:
                    if e.is_dir():
                        carpetes.append(Entrada(Path(e.path), None))
                    elif e.is_file() and (t := tipus_de(e.name)) is not None:
                        fitxers.append(Entrada(Path(e.path), t))
                except OSError:
                    continue
    except OSError:
        return []
    clau = lambda e: ordre_natural(e.cami.name)  # noqa: E731
    return sorted(carpetes, key=clau) + sorted(fitxers, key=clau)


class NotaVault(Element):
    """Una nota del vault oberta a l'editor (§19). No és del projecte: no compta, no surt
    a la cerca del projecte i les seves instantànies van al `.versions/` del vault."""

    @property
    def nom(self) -> str:
        return self.cami.stem

    @property
    def titol(self) -> str:
        """Com a Obsidian: el nom del fitxer."""
        return self.cami.stem
