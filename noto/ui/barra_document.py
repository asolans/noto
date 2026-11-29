"""La barra sobre l'editor: el nom del document obert i botons petits per a la vista.

Com la capçalera del panell de consulta: el títol a l'esquerra i, a la dreta, botons d'icona
fets amb accions de la finestra (`posa_accions`), que així porten la seva drecera i el seu estat.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QFont, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QWidget

from . import icones


class BarraDocument(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._icones: dict[QToolButton, str] = {}
        self.titol = QLabel()
        self.titol.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        f = QFont()  # només la negreta: la mida segueix la de la interfície
        f.setBold(True)
        self.titol.setFont(f)
        self.titol.setMinimumWidth(1)  # un títol llarg no eixampla la finestra
        self._capsa = QHBoxLayout(self)
        self._capsa.setContentsMargins(8, 2, 2, 2)
        self._capsa.setSpacing(6)
        self._capsa.addWidget(self.titol, 1)

    def posa_titol(self, titol: str, detall: str = "") -> None:
        """El nom del document (buit si no n'hi ha cap d'obert) i, al consell, d'on és."""
        self.titol.setText(titol)
        self.titol.setToolTip(detall)

    def posa_accions(self, *accions: QAction) -> None:
        """Botons d'icona a la dreta, en aquest ordre. La icona és `<objectName>.svg`.

        Un botó que commuta un mode (una acció `checkable`) porta també el nom (`iconText`), i
        quan és actiu es pinta amb el color de selecció: s'ha de veure d'una ullada si s'hi és.
        Si hi ha `<objectName>_off.svg`, és la icona de quan no és actiu."""
        for a in accions:
            b = QToolButton()
            b.setDefaultAction(a)
            b.setAutoRaise(True)
            if a.isCheckable():
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                b.setStyleSheet(
                    "QToolButton:checked { background: palette(highlight); color: palette(highlighted-text);"
                    " border-radius: 3px; }"
                )
            else:
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            self._icones[b] = a.objectName()
            self._capsa.addWidget(b)
        self._pinta_icones()

    def boto(self, accio: QAction) -> QToolButton | None:
        return next((b for b in self._icones if b.defaultAction() is accio), None)

    def _pinta_icones(self) -> None:
        pal = self.palette()
        color = pal.color(QPalette.ColorRole.WindowText)
        for b, nom in self._icones.items():
            # Premut, el fons és el de la selecció: la icona, del color del text seleccionat.
            premuda = pal.color(QPalette.ColorRole.HighlightedText if b.defaultAction().isCheckable()
                                else QPalette.ColorRole.ButtonText)
            b.defaultAction().setIcon(icones.icona(nom, color, premuda))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._pinta_icones()
