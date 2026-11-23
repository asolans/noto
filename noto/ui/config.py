"""Configuració de l'usuari en un fitxer de text llegible (P1).

`QSettings` per defecte faria servir el registre a Windows; per això es força
el format INI a la carpeta de configuració de cada sistema.
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths


# Per apartar la configuració i les dades de l'usuari (les proves, la mesura de
# rendiment). Les variables XDG_* no serveixen: a Windows Qt no les mira.
VAR_CONFIG = "NOTO_CARPETA_CONFIG"
VAR_DADES = "NOTO_CARPETA_DADES"


def carpeta_config() -> Path:
    if os.environ.get(VAR_CONFIG):
        return Path(os.environ[VAR_CONFIG])
    return Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)
    ) / "noto"


def config() -> QSettings:
    carpeta = carpeta_config()
    carpeta.mkdir(parents=True, exist_ok=True)
    return QSettings(str(carpeta / "noto.ini"), QSettings.Format.IniFormat)


def carpeta_dades() -> Path:
    """Dades de l'usuari que no són configuració (la recuperació després d'una fallada)."""
    if os.environ.get(VAR_DADES):
        return Path(os.environ[VAR_DADES])
    return Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    ) / "noto"
