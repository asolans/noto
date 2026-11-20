"""Punt d'entrada de la interfície: `python3 -m noto.ui [carpeta]`."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from .. import __version__
from .finestra import FinestraPrincipal


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName("Noto")
    app.setApplicationDisplayName("Noto")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("noto")  # Wayland: lliga la finestra amb noto.desktop

    finestra = FinestraPrincipal()
    finestra.show()
    carpetes = [a for a in app.arguments()[1:] if not a.startswith("-")]
    if carpetes:
        finestra.obre_projecte(Path(carpetes[0]))
    return app.exec()
