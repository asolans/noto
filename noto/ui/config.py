"""Configuració de l'usuari en un fitxer de text llegible (P1).

`QSettings` per defecte faria servir el registre a Windows; per això es força
el format INI a la carpeta de configuració de cada sistema.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths


def config() -> QSettings:
    carpeta = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)
    ) / "noto"
    carpeta.mkdir(parents=True, exist_ok=True)
    return QSettings(str(carpeta / "noto.ini"), QSettings.Format.IniFormat)


def carpeta_dades() -> Path:
    """Dades de l'usuari que no són configuració (la recuperació després d'una fallada)."""
    return Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    ) / "noto"
