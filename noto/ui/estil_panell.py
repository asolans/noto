"""L'aspecte comú dels panells laterals: camps plans i arrodonits, botons sense relleu i noms atenuats.

Un panell es vesteix amb `vesteix(panell, titol=…, resum=…)`, després de fer-ne els ginys. El
full d'estil es calcula de la paleta (`full_d_estil`) i es refà quan canvien el tema o la lletra
de la interfície (`Vestidor`). Quin aspecte té cada giny ho diuen tres propietats: `camp` (un
camp o una llista, amb marc), `pla` (un botó) i `paper` (què hi fa un text: `titol`, `nota`…).
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, QMargins, QObject, QPointF, Qt
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QWidget,
)

from . import temes
from .camps import pinta_fletxa


def posa_propietat(w: QWidget, nom: str, valor) -> None:
    """Una propietat que mira el full d'estil: cal tornar-lo a aplicar al giny quan canvia."""
    if w.property(nom) != valor:
        w.setProperty(nom, valor)
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()


def paper(w: QWidget, nom: str) -> QWidget:
    """Quin paper hi fa (nom de camp, nota, títol…): el full d'estil en decideix l'aspecte."""
    w.setProperty("paper", nom)
    return w


class AmbFletxa:
    """Un desplegable pla: la fletxa es pinta aquí (un full d'estil la voldria en un fitxer, d'un sol color)."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        pinta_fletxa(self, QPointF(self.width() - 14, self.height() / 2))


class Desplegable(AmbFletxa, QComboBox):
    pass


class Pastilla(QCheckBox):
    """Una casella en forma de pastilla, plena quan és marcada: diverses opcions en poc espai."""

    def sizeHint(self):
        return self.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, self.text()).grownBy(QMargins(9, 4, 9, 4))

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, punt) -> bool:
        return self.rect().contains(punt)

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        R = QPalette.ColorRole
        pal = QApplication.palette()
        grup = QPalette.ColorGroup.Active if self.isEnabled() else QPalette.ColorGroup.Disabled
        fons, text = pal.color(R.Window), pal.color(grup, R.WindowText)
        marcada = self.isChecked() and self.isEnabled()
        farcit = pal.color(R.Highlight) if marcada else temes.barreja(
            fons, text, 0.2 if self.isChecked() else 0.12 if self.underMouse() else 0.05)
        vora = pal.color(R.Accent) if self.hasFocus() else farcit if marcada else temes.barreja(fons, text, 0.18)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(QPen(vora, 1))
        pintor.setBrush(farcit)
        r = self.rect().toRectF().adjusted(0.5, 0.5, -0.5, -0.5)
        pintor.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if marcada and self.hasFocus():  # la vora sola no es distingiria del farcit
            pintor.setPen(QPen(pal.color(R.HighlightedText), 1))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawRoundedRect(r.adjusted(2, 2, -2, -2), r.height() / 2 - 2, r.height() / 2 - 2)
        pintor.setPen(pal.color(R.HighlightedText) if marcada else text)
        pintor.drawText(self.rect(), Qt.TextFlag.TextHideMnemonic | Qt.AlignmentFlag.AlignCenter, self.text())
        pintor.end()


def full_d_estil(pal: QPalette, punts: float) -> str:
    """Camps plans i arrodonits, amb la vora fina, i els noms petits i atenuats. Tots els colors
    són de la paleta o barreges seves: segueixen qualsevol tema, també els de l'usuari."""
    R, D = QPalette.ColorRole, QPalette.ColorGroup.Disabled
    finestra, text_finestra = pal.color(R.Window), pal.color(R.WindowText)
    fons, text = pal.color(R.Base), pal.color(R.Text)
    sobre = lambda t: temes.barreja(finestra, text_finestra, t).name()
    vora, vora_sobre, atenuat = sobre(0.18), sobre(0.38), sobre(0.7)
    desactivat = pal.color(D, R.WindowText).name()
    accent = pal.color(R.Accent).name()
    camps = [f'{c}[camp="true"]' for c in ("QLineEdit", "QComboBox", "QPlainTextEdit", "QFrame")]
    tots = lambda estat: ", ".join(c + estat for c in camps)
    return f"""
        {tots("")} {{ background: {fons.name()}; color: {text.name()}; border: 1px solid {vora};
            border-radius: 6px; placeholder-text-color: {pal.color(R.PlaceholderText).name()};
            selection-background-color: {pal.color(R.Highlight).name()};
            selection-color: {pal.color(R.HighlightedText).name()}; }}
        QLineEdit[camp="true"], QComboBox[camp="true"] {{ padding: 4px 7px; }}
        QComboBox[camp="true"] {{ padding-right: 0; }}
        QPlainTextEdit[camp="true"] {{ padding: 2px 3px; }}
        {tots(":hover")} {{ border-color: {vora_sobre}; }}
        {tots(":focus")}, QFrame[actiu="true"] {{ border-color: {accent}; }}
        {tots(":disabled")}, QFrame[apagat="true"] {{ background: {pal.color(D, R.Base).name()};
            color: {pal.color(D, R.Text).name()}; border-color: {vora}; }}
        QComboBox[camp="true"]::drop-down {{ border: none; width: 26px; }}
        QComboBox[camp="true"]::down-arrow {{ image: none; }}
        QComboBox[camp="true"] QLineEdit, QFrame[camp="true"] QLineEdit {{ background: transparent; border: none;
            padding: 0; color: {text.name()}; placeholder-text-color: {pal.color(R.PlaceholderText).name()}; }}
        QComboBox[camp="true"] QLineEdit:disabled, QFrame[camp="true"] QLineEdit:disabled {{
            color: {pal.color(D, R.Text).name()}; }}
        QToolButton[pla="true"] {{ background: transparent; border: none; border-radius: 4px; padding: 3px;
            color: {text_finestra.name()}; }}
        QToolButton[pla="true"]:hover, QToolButton[pla="true"]:focus, QToolButton[pla="true"]:open,
        QToolButton[pla="true"]:checked {{ background: {sobre(0.14)}; }}
        QToolButton[pla="true"]:disabled {{ color: {desactivat}; }}
        QFrame[camp="true"] QToolButton[pla="true"]:hover, QFrame[camp="true"] QToolButton[pla="true"]:focus,
        QFrame[camp="true"] QToolButton[pla="true"]:open {{ background: {temes.barreja(fons, text, 0.14).name()}; }}
        QPushButton[pla="true"] {{ background: {sobre(0.08)}; color: {text_finestra.name()};
            border: 1px solid {vora}; border-radius: 6px; padding: 4px 9px; }}
        QPushButton[pla="true"]:hover {{ background: {sobre(0.14)}; border-color: {vora_sobre}; }}
        QPushButton[pla="true"]:pressed, QPushButton[pla="true"]:open {{ background: {sobre(0.2)}; }}
        QPushButton[pla="true"]:focus {{ border-color: {accent}; }}
        QPushButton[pla="true"]:disabled {{ background: transparent; color: {desactivat}; }}
        QPushButton[pla="true"]::menu-indicator {{ image: none; width: 0; }}
        QTreeWidget[camp="true"] {{ padding: 4px; }}
        QToolButton[pla="true"]::menu-indicator {{ image: none; width: 0; }}
        QLabel[paper="camp"], QLabel[paper="nota"] {{ color: {atenuat}; font-size: {punts * 0.88:.1f}pt; }}
        QLabel[paper="seccio"] {{ color: {atenuat}; font-size: {punts * 0.88:.1f}pt; font-weight: 600; }}
        QLabel[paper="titol"] {{ font-size: {punts * 1.15:.1f}pt; font-weight: 600; }}
        QFrame[paper="ratlla"] {{ background: {vora}; border: none; }}
        QProgressBar {{ background: {vora}; border: none; border-radius: 2px; }}
        QProgressBar::chunk {{ background: {accent}; border-radius: 2px; }}
    """


def full_de_capcalera(pal: QPalette, punts: float) -> str:
    """Els noms de les columnes d'una llista sense marc: petits, atenuats i sense relleu."""
    R = QPalette.ColorRole
    to = lambda t: temes.barreja(pal.color(R.Window), pal.color(R.WindowText), t).name()
    return (f"QHeaderView {{ background: {to(0)}; border: none; }}"
            f"QHeaderView::section {{ background: {to(0)}; color: {to(0.7)}; border: none;"
            f" border-bottom: 1px solid {to(0.18)}; padding: 4px 6px; font-size: {punts * 0.88:.1f}pt; }}")


class Vestidor(QObject):
    """Posa el full d'estil a un giny i el refà quan canvien la paleta o la lletra.

    Qt no avisa del canvi un giny amb full d'estil propi (els colors els mana el full), però sí
    el seu pare: s'escolten tots dos, i el pare nou si el giny en canvia."""

    def __init__(self, giny: QWidget, despres: Callable[[], None] | None = None,
                 full: Callable[[QPalette, float], str] = full_d_estil):
        super().__init__(giny)
        self.giny, self.despres, self.full = giny, despres, full
        self._estil = ""
        self.posa()
        giny.installEventFilter(self)
        self._pare: QWidget | None = None
        self._escolta_el_pare()

    def _escolta_el_pare(self) -> None:
        pare = self.giny.parentWidget()
        if pare is not self._pare:
            if self._pare is not None:
                self._pare.removeEventFilter(self)
            self._pare = pare
            if pare is not None:
                pare.installEventFilter(self)
                self.posa()

    def posa(self) -> None:
        punts = QApplication.font().pointSizeF()
        estil = self.full(QApplication.palette(), punts if punts > 0 else 10)
        if estil != self._estil:
            self._estil = estil
            self.giny.setStyleSheet(estil)
            if self.despres is not None:
                self.despres()

    def eventFilter(self, objecte, event) -> bool:
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.FontChange):
            self.posa()
        elif event.type() == QEvent.Type.ParentChange and objecte is self.giny:
            self._escolta_el_pare()
        return False


def vesteix(panell: QWidget, titol: QLabel | None = None, resum: QLabel | None = None) -> Vestidor:
    """L'aspecte comú a un panell ja fet: els camps, els botons i les llistes que té."""
    for classe, propietat in ((QLineEdit, "camp"), (QComboBox, "camp"), (QTreeWidget, "camp"),
                              (QToolButton, "pla"), (QPushButton, "pla")):
        for w in panell.findChildren(classe):
            # El camp d'un desplegable i la creu d'esborrar d'un camp són del giny que els té.
            if not isinstance(w.parent(), (QComboBox, QLineEdit)):
                w.setProperty(propietat, True)
    if titol is not None:
        paper(titol, "titol")
    if resum is not None:
        paper(resum, "nota")
    panell.layout().setContentsMargins(10, 8, 10, 10)
    panell.layout().setSpacing(6)
    return Vestidor(panell)
