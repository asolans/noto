"""El lateral dret: una barra de botons a dalt i, a sota, el panell que s'hi tria.

Ara hi ha el panell de metadades i el de mencions; un panell nou és una crida a `afegeix`
(una clau, el giny, la icona `noto/dades/icones/<icona>.svg` i el consell). Els botons són
només d'icona, i el del panell que es veu, premut. Com al lateral esquerre, només el panell
que es veu en fixa l'amplada mínima.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import icones


class LateralDret(QWidget):
    canviat = Signal(str)  # la clau del panell que es veu ara

    def __init__(self, parent=None):
        super().__init__(parent)
        self.barra = QWidget()
        self.barra.setObjectName("barra_lateral_dret")
        self._botons_capsa = QHBoxLayout(self.barra)
        self._botons_capsa.setContentsMargins(4, 2, 4, 2)
        self._botons_capsa.setSpacing(2)
        self._botons_capsa.addStretch(1)
        self.pila = QStackedWidget()
        self.grup = QButtonGroup(self)
        self.grup.setExclusive(True)
        self.botons: dict[str, QToolButton] = {}
        self._panells: dict[str, QWidget] = {}
        self._icones: dict[str, str] = {}
        self._politiques: dict[str, QSizePolicy] = {}
        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        capsa.addWidget(self.barra)
        capsa.addWidget(self.pila, 1)
        self.pila.currentChanged.connect(self._ajusta_mida)

    def afegeix(self, clau: str, giny: QWidget, icona: str, consell: str) -> QToolButton:
        boto = QToolButton(self.barra, autoRaise=True, checkable=True)
        boto.setObjectName(f"lateral_{clau}")
        boto.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        boto.setIconSize(QSize(20, 20))  # com els de la barra del document, a l'altra banda
        boto.setToolTip(consell)
        boto.setAccessibleName(consell)
        boto.clicked.connect(lambda: self.posa(clau))
        self.grup.addButton(boto)
        self._botons_capsa.insertWidget(self._botons_capsa.count() - 1, boto)
        self.botons[clau] = boto
        self._panells[clau] = giny
        self._icones[clau] = icona
        self._politiques[clau] = giny.sizePolicy()
        self.pila.addWidget(giny)
        self._pinta(clau)
        if len(self._panells) == 1:
            boto.setChecked(True)
        self._ajusta_mida()
        return boto

    def actual(self) -> str | None:
        for clau, giny in self._panells.items():
            if giny is self.pila.currentWidget():
                return clau
        return None

    def panell(self, clau: str) -> QWidget:
        return self._panells[clau]

    def posa(self, clau: str) -> None:
        """Mostra el panell `clau` (i prem el seu botó)."""
        if clau not in self._panells:
            return
        self.botons[clau].setChecked(True)
        if self.pila.currentWidget() is not self._panells[clau]:
            self.pila.setCurrentWidget(self._panells[clau])
            self.canviat.emit(clau)

    def _ajusta_mida(self, *_a) -> None:
        actual = self.pila.currentWidget()
        for clau, giny in self._panells.items():
            if giny is actual:
                giny.setSizePolicy(self._politiques[clau])
            else:
                giny.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.pila.updateGeometry()

    def _pinta(self, clau: str) -> None:
        # Com els botons de la barra del document: el color del text; el premut es veu pel fons.
        self.botons[clau].setIcon(icones.icona(self._icones[clau], self.palette().color(QPalette.ColorRole.WindowText)))

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.PaletteChange:
            for clau in self._panells:
                self._pinta(clau)
        super().changeEvent(event)
