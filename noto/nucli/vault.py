"""El vault de recerca: què se'n mostra i com s'obre cada fitxer (`01 - Format.md`, §19)."""

from __future__ import annotations

import os
import posixpath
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


def fitxers(arrel: Path) -> list[str]:
    """Els camins relatius (amb `/`) de tots els fitxers de formats coneguts del vault, sense
    entrar a les carpetes que comencen per punt."""
    resultat = []
    for carpeta, subcarpetes, noms in os.walk(arrel):
        subcarpetes[:] = [s for s in subcarpetes if not s.startswith(".")]
        relativa = Path(carpeta).relative_to(arrel).as_posix()
        for nom in noms:
            if not nom.startswith(".") and tipus_de(nom) is not None:
                resultat.append(nom if relativa == "." else f"{relativa}/{nom}")
    return resultat


class Index:
    """On porta un `[[enllaç]]` dins del vault, com a Obsidian (§19): pel camí, relatiu a la
    nota o a l'arrel del vault, i si no, pel nom del fitxer, sense distingir majúscules.

    La llista de fitxers es fa la primera vegada i es refà si un enllaç no es troba (pot ser
    un fitxer nou)."""

    def __init__(self, arrel: Path):
        self.arrel = Path(arrel)
        self._camins: dict[str, str] | None = None  # en minúscules → el camí relatiu

    def invalida(self) -> None:
        self._camins = None

    def _index(self) -> dict[str, str]:
        if self._camins is None:
            self._camins = {r.casefold(): r for r in fitxers(self.arrel)}
        return self._camins

    def camins(self) -> list[str]:
        """Els camins relatius de tots els fitxers que es coneixen, en ordre natural."""
        return sorted(self._index().values(), key=ordre_natural)

    def resol(self, desti: str, origen: Path | None = None) -> Path | None:
        """El fitxer on porta `desti` (sense `#secció` ni `|text`), o None. `origen` és la
        nota on hi ha l'enllaç, si és del vault."""
        trobat = self._resol(desti, origen)
        if trobat is None and self._camins is not None:
            self.invalida()
            trobat = self._resol(desti, origen)
        return None if trobat is None else self.arrel / trobat

    def _resol(self, desti: str, origen: Path | None) -> str | None:
        d = desti.strip().replace("\\", "/").lstrip("/")
        if not d:
            return None
        if tipus_de(d) is None:
            d += ".md"  # [[nota]] és nota.md; [[article.pdf]], el PDF
        index = self._index()
        carpeta = None
        if origen is not None:
            try:
                carpeta = origen.parent.relative_to(self.arrel).as_posix()
            except ValueError:
                carpeta = None
        # 1. Relatiu a la nota; 2. des de l'arrel del vault.
        if carpeta is not None:
            relatiu = posixpath.normpath(posixpath.join(carpeta, d)).casefold()
            if not relatiu.startswith("../") and relatiu in index:
                return index[relatiu]
        clau = posixpath.normpath(d).casefold()
        if clau in index:
            return index[clau]
        # 3. Pel nom (o pel final del camí): si n'hi ha més d'un, el més proper a la nota,
        # després el més curt i després l'ordre natural.
        candidats = [r for c, r in index.items() if c.endswith("/" + clau)]
        if not candidats:
            return None
        parts_origen = carpeta.split("/") if carpeta not in (None, ".") else []

        def comu(r: str) -> int:
            n = 0
            for a, b in zip(r.split("/")[:-1], parts_origen):
                if a.casefold() != b.casefold():
                    break
                n += 1
            return n

        return min(candidats, key=lambda r: (-comu(r), r.count("/"), ordre_natural(r)))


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
