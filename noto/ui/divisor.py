"""Divisor (QSplitter) amb la nansa gruixuda i ressaltada quan s'hi passa el cursor o s'arrossega.

Així es veu que es pot arrossegar, com a Obsidian. El color és el de selecció de la paleta
(`Highlight`), perquè segueixi el tema."""

from __future__ import annotations

from PySide6.QtCore import Qt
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

    def paintEvent(self, event) -> None:
        if not self.ressaltada():
            super().paintEvent(event)
            return
        pintor = QPainter(self)
        pintor.fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Highlight))
        pintor.end()


class Divisor(QSplitter):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setHandleWidth(GRUIX_DIVISOR)

    def createHandle(self) -> QSplitterHandle:
        return NansaDivisor(self.orientation(), self)
