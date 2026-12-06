"""La barra sobre l'editor: la ruta del document obert i botons petits per a la vista.

Com la capçalera del panell de consulta: el títol i, a la dreta, botons d'icona fets amb accions
de la finestra (`posa_accions`), que així porten la seva drecera i el seu estat. A l'esquerra del
títol, els de navegar (`posa_navegacio`: Enrere i Endavant).
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QAction, QFont, QPalette
from PySide6.QtWidgets import QHBoxLayout, QStyle, QToolButton, QWidget

from . import icones
from .ruta import RutaDocument


class BarraDocument(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._icones: dict[QToolButton, str] = {}
        self._originals: dict[QToolButton, QAction] = {}
        self._dreta: list[QToolButton] = []  # els de `posa_accions`, que van amb el document
        # On és el document (`ruta.py`): el títol en negreta i una mica més gran que la
        # interfície, que se segueix; abans, els grups i les carpetes, que porten a l'arbre.
        self.titol = RutaDocument()
        f = QFont()
        if f.pointSizeF() > 0:
            f.setPointSizeF(f.pointSizeF() * 1.1)
        self.titol.setFont(f)
        self._capsa = QHBoxLayout(self)
        # Els botons, de la mida dels de la barra d'eines: s'han de veure i encertar bé.
        mida = self.style().pixelMetric(QStyle.PixelMetric.PM_ToolBarIconSize)
        self.mida_icones = QSize(mida, mida)
        self._capsa.setContentsMargins(6, 5, 6, 5)
        self._capsa.setSpacing(4)
        self._capsa.addWidget(self.titol, 1)

    def posa_titol(self, titol: str, detall: str = "", ancestres: list[tuple[str, object]] | None = None,
                   desti_titol: object = None) -> None:
        """El nom del document (buit si no n'hi ha cap d'obert), els segments de la ruta que
        el precedeixen (text, destí) i, al consell, d'on és."""
        self.titol.posa_ancestres(ancestres or [], desti_titol)
        self.titol.setText(titol)
        self.titol.setToolTip(detall)

    def posa_accions(self, *accions: QAction, icones: dict[QAction, str] | None = None) -> None:
        """Botons d'icona a la dreta, en aquest ordre. La icona és `<objectName>.svg`, o la que
        diu `icones` (un nom sense `.svg`) si aquí ha de ser una altra que a la barra d'eines: el
        botó va amb una acció pròpia que segueix l'original (text, consell, si es pot fer).

        Tots són només d'icona. Un botó que commuta un mode (una acció `checkable`), quan és
        actiu, es pinta amb el color de selecció: s'ha de veure d'una ullada si s'hi és.
        Si hi ha `<objectName>_off.svg`, és la icona de quan no és actiu."""
        for a in accions:
            nom = (icones or {}).get(a)
            b = self._nou_boto(self._representant(a, nom) if nom else a, a)
            self._dreta.append(b)
            self._capsa.addWidget(b)
        self._pinta_icones()

    def mostra_accions(self, visibles: bool) -> None:
        """Els botons de la dreta (`posa_accions`) només es veuen amb un document obert."""
        for b in self._dreta:
            b.setVisible(visibles)

    def _representant(self, a: QAction, icona: str) -> QAction:
        """Una acció de la barra que fa la de la finestra, amb una altra icona."""
        r = QAction(self)
        r.setObjectName(icona)

        def segueix():
            r.setText(a.text())
            r.setToolTip(a.toolTip())
            r.setEnabled(a.isEnabled())

        segueix()
        a.changed.connect(segueix)
        r.triggered.connect(a.trigger)
        return r

    def posa_navegacio(self, *accions: QAction) -> None:
        """Botons d'icona a l'esquerra, abans del nom, en aquest ordre (i un espai fins al nom)."""
        lloc = self._capsa.indexOf(self.titol)
        for n, a in enumerate(accions):
            self._capsa.insertWidget(lloc + n, self._nou_boto(a))
        self._capsa.insertSpacing(lloc + len(accions), 8)
        self._pinta_icones()

    def _nou_boto(self, a: QAction, original: QAction | None = None) -> QToolButton:
        b = QToolButton()
        b.setDefaultAction(a)
        b.setAutoRaise(True)
        b.setIconSize(self.mida_icones)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        if a.isCheckable():
            b.setStyleSheet(
                "QToolButton:checked { background: palette(highlight); color: palette(highlighted-text);"
                " border-radius: 3px; }"
            )
        self._icones[b] = a.objectName()
        self._originals[b] = original or a
        return b

    def boto(self, accio: QAction) -> QToolButton | None:
        return next((b for b, a in self._originals.items() if a is accio), None)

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
