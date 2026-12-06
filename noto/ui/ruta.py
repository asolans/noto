"""La ruta del document, a la barra de l'editor i a la capçalera del panell de consulta.

On és el document dins del projecte, com un camí: `Recerca / 00-Índex i Mapes / Hub - Biografia`.
Els segments d'abans del títol (`posa_ancestres`) són enllaços: un clic emet `seguit` amb el
destí del segment, i la finestra hi porta l'arbre. El títol (en negreta) també ho pot ser
(`desti_titol`). Si no hi cap, els segments del mig es tornen «…» i, al final, s'escurça el títol.
Els colors, de la paleta.
"""

from __future__ import annotations

import html

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QWidget

SEPARADOR = " / "
PUNTS = "…"


def _barreja(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(round(a.red() * (1 - t) + b.red() * t), round(a.green() * (1 - t) + b.green() * t),
                  round(a.blue() * (1 - t) + b.blue() * t))


def encaixa(amplades: list[float], titol: float, separador: float, punts: float, lloc: float) -> tuple[list[int], bool]:
    """Quins ancestres es veuen (índexs; on n'hi ha d'amagats, hi va «…») i si cal escurçar el
    títol. Primer s'amaguen els del mig (es queden el primer i l'últim), després els altres."""
    visibles = list(range(len(amplades)))

    def total(v: list[int]) -> float:
        punts_ = punts + separador if len(v) < len(amplades) else 0.0
        return sum(amplades[i] + separador for i in v) + punts_ + titol

    while total(visibles) > lloc and visibles:
        del visibles[1 if len(visibles) > 2 else 0]  # primer els del mig, després el primer
    return visibles, total(visibles) > lloc


class RutaDocument(QWidget):
    seguit = Signal(object)  # el destí del segment clicat

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ancestres: list[tuple[str, object]] = []
        self._titol = ""
        self._desti_titol: object = None
        self._destins: list[object] = []
        self._sobre: str | None = None  # l'enllaç que té el ratolí a sobre (subratllat)
        self.etiqueta = QLabel()
        self.etiqueta.setTextFormat(Qt.TextFormat.RichText)
        self.etiqueta.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.etiqueta.setMinimumWidth(1)
        self.etiqueta.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.etiqueta.linkActivated.connect(self._activat)
        self.etiqueta.linkHovered.connect(self._passa)
        capsa = QHBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.addWidget(self.etiqueta)
        self.setMinimumWidth(1)  # una ruta llarga no eixampla la finestra
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    # -- el que hi posa la finestra

    def posa_ancestres(self, ancestres: list[tuple[str, object]], desti_titol: object = None) -> None:
        """Els segments d'abans del títol, (text, destí), de l'arrel cap avall; i el destí del títol."""
        self._ancestres = list(ancestres)
        self._desti_titol = desti_titol
        self._refes()

    def setText(self, titol: str) -> None:
        self._titol = titol
        self._refes()

    def text(self) -> str:
        return self._titol

    def segments(self) -> list[str]:
        """Tota la ruta, sense escurçar: els ancestres i el títol."""
        return [t for t, _d in self._ancestres] + ([self._titol] if self._titol else [])

    def setFont(self, font: QFont) -> None:
        super().setFont(font)
        self.etiqueta.setFont(font)
        self._refes()

    # -- dibuix

    def _refes(self) -> None:
        f = self.etiqueta.font()
        negreta = QFont(f)
        negreta.setBold(True)
        mides, mides_n = QFontMetricsF(f), QFontMetricsF(negreta)
        lloc = max(1.0, self.contentsRect().width() - 4)  # la de l'etiqueta encara no s'ha posat al dia
        amplades = [mides.horizontalAdvance(t) for t, _d in self._ancestres]
        visibles, escurca = encaixa(amplades, mides_n.horizontalAdvance(self._titol),
                                    mides.horizontalAdvance(SEPARADOR), mides.horizontalAdvance(PUNTS), lloc)
        pal = self.palette()
        text = pal.color(QPalette.ColorRole.WindowText)
        suau = _barreja(text, pal.color(QPalette.ColorRole.Window), 0.35).name()
        self._destins = []
        parts = []

        def enllac(t: str, desti: object, estil: str) -> str:
            n = str(len(self._destins))
            self._destins.append(desti)
            sub = "underline" if self._sobre == n else "none"
            return f'<a href="{n}" style="{estil}; text-decoration: {sub}">{html.escape(t)}</a>'

        punts = f'<span style="color: {suau}">{PUNTS}</span>'
        anterior = -1
        for i in visibles:
            if i != anterior + 1:
                parts.append(punts)  # on hi ha els que no hi caben
            t, desti = self._ancestres[i]
            parts.append(enllac(t, desti, f"color: {suau}"))
            anterior = i
        if anterior != len(self._ancestres) - 1:
            parts.append(punts)
        titol = self._titol
        if escurca:
            ocupat = sum(amplades[i] + mides.horizontalAdvance(SEPARADOR) for i in visibles)
            if len(visibles) < len(self._ancestres):
                ocupat += mides.horizontalAdvance(PUNTS + SEPARADOR)
            titol = mides_n.elidedText(titol, Qt.TextElideMode.ElideRight, max(0.0, lloc - ocupat))
        if titol:
            estil = f"color: {text.name()}; font-weight: bold"
            parts.append(enllac(titol, self._desti_titol, estil) if self._desti_titol is not None
                         else f'<span style="{estil}">{html.escape(titol)}</span>')
        sep = f'<span style="color: {suau}">{html.escape(SEPARADOR)}</span>'
        self.etiqueta.setText(sep.join(parts))

    def _activat(self, href: str) -> None:
        try:
            desti = self._destins[int(href)]
        except (ValueError, IndexError):
            return
        self.seguit.emit(desti)

    def _passa(self, href: str) -> None:
        self._sobre = href or None
        self._refes()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refes()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange,
                            QEvent.Type.FontChange):
            self._refes()
