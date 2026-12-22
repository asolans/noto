"""Punt d'entrada de la interfície: `python3 -m noto.ui [carpeta]`."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .. import APP_ID, __version__
from .. import i18n
from .finestra import FinestraPrincipal
from .preferencies import Preferencies
from .visor import pdf_disponible


def posa_idioma_interficie(app: QApplication, preferencia: str) -> str:
    """Tria l'idioma de la interfície (P12) i el posa a Noto, als textos del Qt i al format
    de les xifres. S'ha de fer abans de crear cap finestra: després ja no es canvia."""
    codi = i18n.posa_idioma(i18n.tria(preferencia, QLocale.system().uiLanguages()))
    QLocale.setDefault(QLocale(codi))
    carrega_traduccions_qt(app, codi)
    return codi


def carrega_traduccions_qt(app: QApplication, idioma: str = i18n.ORIGINAL) -> bool:
    """Tradueix els textos del mateix Qt (botons «D'acord», «Cancel·la»…)."""
    traductor = QTranslator(app)
    carpeta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(idioma), "qtbase", "_", carpeta):
        app.installTranslator(traductor)
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    # Abans de crear l'aplicació: Qt s'hi registra al portal de l'escriptori (Wayland) amb
    # aquest nom, i canviar-lo després el torna a registrar («Connection already associated»).
    QApplication.setDesktopFileName(APP_ID)  # lliga la finestra amb el seu .desktop
    app = QApplication(argv)
    app.setApplicationName("Noto")
    app.setApplicationDisplayName("Noto")
    app.setApplicationVersion(__version__)
    posa_idioma_interficie(app, Preferencies.llegeix().idioma_interficie)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent.parent / "dades" / "noto.svg")))

    carpetes = [a for a in app.arguments()[1:] if not a.startswith("-")]
    # Amb una carpeta, s'obre aquesta i no el darrer projecte: si no es pot (no existeix o
    # no és un projecte), se'n diu el motiu i es mostra la llista de projectes.
    finestra = FinestraPrincipal(obre_darrer=not carpetes)
    finestra.show()
    if "--prova-arrencada" in app.arguments():
        # Per comprovar un paquet: arrenca, mostra la finestra i surt.
        def acaba():
            for w in app.topLevelWidgets():  # un avís obert (una carpeta que no hi és) no ho atura
                if w.isModal() and w.isVisible():
                    w.close()
            pdf = "pdf" if pdf_disponible() else "sense pdf"  # el visor del panell de consulta
            from ..nucli import compilacio
            typst = "typst" if compilacio.typst() else "sense typst"  # el motor de PDF de pandoc
            print(f"noto {__version__}: arrencada correcta ({app.platformName()}, {pdf}, {typst})")
            app.quit()
            QTimer.singleShot(0, app.quit)  # si encara no s'havia entrat al bucle (hi havia l'avís)

        QTimer.singleShot(1000, acaba)
    if carpetes:
        cami = Path(carpetes[0]).expanduser()
        if not finestra.obre_projecte(cami):
            print(f"noto: no s'ha pogut obrir {cami}", file=sys.stderr)
            if "--prova-arrencada" not in app.arguments():
                QTimer.singleShot(0, finestra.mostra_projectes)
    return app.exec()
