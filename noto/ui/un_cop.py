"""Obrir un diàleg o un menú que només serveix un cop.

Tenen la finestra (o un panell) com a pare, i tancar-los no els elimina: hi quedarien fins a tancar
Noto, un més cada vegada (10 MB, el de Preferències; `01 - Format.md`, §32 bis)."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QMenu


def executa(giny: QDialog | QMenu, *lloc):
    """`giny.exec(*lloc)`, i l'elimina en acabar. S'elimina quan es torna al bucle d'esdeveniments:
    qui el crida encara en pot llegir els valors tot seguit, però no l'ha de guardar."""
    try:
        return giny.exec(*lloc)
    finally:
        giny.deleteLater()
