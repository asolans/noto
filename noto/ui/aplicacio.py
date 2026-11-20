"""Punt d'entrada de la interfície: `python3 -m noto.ui [carpeta]`."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .. import APP_ID, __version__
from .finestra import FinestraPrincipal


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName("Noto")
    app.setApplicationDisplayName("Noto")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(APP_ID)  # Wayland: lliga la finestra amb el seu .desktop
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent.parent / "dades" / "noto.svg")))

    finestra = FinestraPrincipal()
    finestra.show()
    carpetes = [a for a in app.arguments()[1:] if not a.startswith("-")]
    if carpetes:
        finestra.obre_projecte(Path(carpetes[0]))
    if "--prova-arrencada" in app.arguments():
        # Per comprovar un paquet: arrenca, mostra la finestra i surt.
        def acaba():
            print(f"noto {__version__}: arrencada correcta ({app.platformName()})")
            app.quit()

        QTimer.singleShot(1000, acaba)
    return app.exec()
