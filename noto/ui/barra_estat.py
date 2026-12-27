"""La barra d'estat: a l'esquerra, els selectors de projecte i de composició; després, els missatges.

`QStatusBar` amaga els ginys de l'esquerra (`addWidget`) mentre hi ha un missatge temporal. Per
això els selectors són dins d'un giny permanent que ocupa tot el lloc lliure, amb una etiqueta
pròpia que ensenya el missatge (`messageChanged`) al seu costat.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QSizePolicy, QStatusBar, QToolButton, QWidget

from ..i18n import _
from . import icones

MIDA_ICONA = 16
AMPLADA_NOM = 26  # caràcters (amplada mitjana); un nom més llarg s'escurça


class Missatge(QLabel):
    """Un text d'una línia: el que no hi cap s'escurça, i sencer és al consell emergent."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def _escurcat(self) -> str:
        text = " ".join(self.text().split())
        return self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, self.contentsRect().width())

    def posa(self, text: str) -> None:
        self.setText(text)
        self._posa_consell()

    def _posa_consell(self) -> None:
        self.setToolTip(self.text() if self._escurcat() != " ".join(self.text().split()) else "")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._posa_consell()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        p.drawText(self.contentsRect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._escurcat())


class Selector(QToolButton):
    """Un botó pla amb una icona i un nom, que obre un menú."""

    def __init__(self, icona: str, nom: str, parent=None):
        super().__init__(parent, autoRaise=True, focusPolicy=Qt.FocusPolicy.NoFocus)
        self.icona, self.nom = icona, nom
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setIconSize(QSize(MIDA_ICONA, MIDA_ICONA))

    def posa(self, text: str, consell: str) -> None:
        amplada = self.fontMetrics().averageCharWidth() * AMPLADA_NOM
        curt = self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, amplada)
        self.setText(curt.replace("&", "&&"))
        self.setToolTip(consell)
        self.setAccessibleName(f"{self.nom}: {text}")


class BarraEstat(QStatusBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.projecte = Selector("projectes", _("Projecte"))
        self.composicio = Selector("restaura_composicio", _("Composició"))
        self.missatge = Missatge()
        esquerra = QWidget()
        capsa = QHBoxLayout(esquerra)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(4)
        capsa.addWidget(self.projecte)
        capsa.addWidget(self.composicio)
        capsa.addSpacing(6)
        capsa.addWidget(self.missatge, 1)
        self.addPermanentWidget(esquerra, 1)
        self.messageChanged.connect(self.missatge.posa)

    def posa_menus(self, projectes: QMenu, composicions: QMenu) -> None:
        self.projecte.setMenu(projectes)
        self.composicio.setMenu(composicions)

    def pinta(self, color) -> None:
        """Les icones, del color del tema."""
        for b in (self.projecte, self.composicio):
            b.setIcon(icones.icona(b.icona, color))
