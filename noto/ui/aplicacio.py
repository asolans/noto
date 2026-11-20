"""Punt d'entrada de la interfície: `python3 -m noto.ui [carpeta]`."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .. import APP_ID, __version__
from .finestra import FinestraPrincipal


# Idioma de la interfície. Noto encara només és en català (P12); quan hi hagi
# traduccions, sortirà de les preferències o del sistema.
IDIOMA_INTERFICIE = "ca"


def carrega_traduccions_qt(app: QApplication, idioma: str = IDIOMA_INTERFICIE) -> bool:
    """Tradueix els textos del mateix Qt (botons «D'acord», «Cancel·la»…)."""
    traductor = QTranslator(app)
    carpeta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(idioma), "qtbase", "_", carpeta):
        app.installTranslator(traductor)
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName("Noto")
    app.setApplicationDisplayName("Noto")
    app.setApplicationVersion(__version__)
    carrega_traduccions_qt(app)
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
