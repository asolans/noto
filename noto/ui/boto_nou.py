"""El botó gran «Nota nova» al mig de l'editor quan no hi ha cap document obert.

En prémer-lo surt un menú amb què es pot crear (la finestra l'omple en obrir-se, `omple`): un
capítol, una fitxa de cada grup, una idea i, si el projecte té vault, una nota a la recerca.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QFont, QPalette
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from ..i18n import _
from . import icones
from .desades import buida_menu

MIDA_ICONA = 64


class BotoNotaNova(QToolButton):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setText(_("Nota nova"))
        self.setToolTip(_("Crea un document: un capítol, una fitxa, una idea o una nota a la recerca"))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(MIDA_ICONA, MIDA_ICONA))
        self.setAutoRaise(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        f = QFont(self.font())
        if f.pointSizeF() > 0:
            f.setPointSizeF(f.pointSizeF() * 1.4)
        f.setBold(True)
        self.setFont(f)
        self.menu_nou = QMenu(self)
        self.setMenu(self.menu_nou)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setStyleSheet("QToolButton { padding: 18px 28px; } QToolButton::menu-indicator { image: none; }")
        # Qui omple el menú cada cop que s'obre (el que hi ha depèn del projecte d'ara).
        self.omple: Callable[[QMenu], None] | None = None
        self.menu_nou.aboutToShow.connect(self._omple)
        parent.installEventFilter(self)
        self._pinta_icona()
        self.hide()

    def _omple(self) -> None:
        buida_menu(self.menu_nou)
        if self.omple is not None:
            self.omple(self.menu_nou)

    def centra(self) -> None:
        self.adjustSize()
        pare = self.parentWidget()
        self.move((pare.width() - self.width()) // 2, (pare.height() - self.height()) // 2)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.centra()
        return False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.centra()

    def _pinta_icona(self) -> None:
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        self.setIcon(icones.icona("nota_nova", color))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._pinta_icona()
