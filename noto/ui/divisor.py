"""Divisor (QSplitter) amb la nansa gruixuda i ressaltada quan s'hi passa el cursor o s'arrossega.

Tota la nansa (`GRUIX_DIVISOR` píxels) respon al ratolí, perquè s'encerti sense apuntar fi; en
repòs només s'hi pinta una ratlla fina al mig (el color dels contorns, `Mid`), perquè la franja
no pesi. Amb el cursor a sobre o arrossegant, tota la franja es pinta amb el color de selecció
(`Highlight`), com a Obsidian. Tot de la paleta, perquè segueixi el tema.

Un doble clic a la nansa emet `doble_clic` amb el seu índex (el del panell que té a la
dreta o a sota, com `QSplitter.indexOf`): què fa ho decideix la finestra."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QSplitter, QSplitterHandle

from .temes import GRUIX_DIVISOR


class NansaDivisor(QSplitterHandle):
    def __init__(self, orientacio: Qt.Orientation, pare: QSplitter):
        super().__init__(orientacio, pare)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.premuda = False

    def ressaltada(self) -> bool:
        return self.premuda or self.underMouse()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.premuda = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.premuda = False
            self.update()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.splitter().doble_clic.emit(self.splitter().indexOf(self))
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event) -> None:
        pintor = QPainter(self)
        if self.ressaltada():
            pintor.fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Highlight))
        else:
            r = self.rect()
            if self.orientation() == Qt.Orientation.Horizontal:  # els panells, un al costat de l'altre
                ratlla = r.adjusted(r.width() // 2, 0, -(r.width() - r.width() // 2 - 1), 0)
            else:
                ratlla = r.adjusted(0, r.height() // 2, 0, -(r.height() - r.height() // 2 - 1))
            pintor.fillRect(ratlla, self.palette().color(QPalette.ColorRole.Mid))
        pintor.end()


class Divisor(QSplitter):
    doble_clic = Signal(int)  # l'índex de la nansa (el del panell de després)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setHandleWidth(GRUIX_DIVISOR)

    def createHandle(self) -> QSplitterHandle:
        return NansaDivisor(self.orientation(), self)
