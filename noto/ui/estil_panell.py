"""L'aspecte comú dels panells laterals, l'outliner i els diàlegs: camps plans i arrodonits, botons sense relleu i noms atenuats.

Un panell es vesteix amb `vesteix(panell, titol=…, resum=…)`, després de fer-ne els ginys. El
full d'estil es calcula de la paleta (`full_d_estil`) i es refà quan canvien el tema o la lletra
de la interfície (`Vestidor`). Un diàleg, amb `vesteix_dialeg`; les preguntes i els avisos de Qt
(`QMessageBox`, `QInputDialog`), sols, quan es preparen per sortir (`vesteix_caixa`, des del
`childEvent` de la finestra o el panell d'on pengen). Quin aspecte té cada giny ho diuen tres propietats: `camp` (un
camp o una llista, amb marc), `pla` (un botó) i `paper` (què hi fa un text: `titol`, `nota`…).
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, QMargins, QObject, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFontComboBox,
    QInputDialog,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabBar,
    QTextBrowser,
    QToolButton,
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


class TriaLletra(AmbFletxa, QFontComboBox):
    pass


class _FletxaSobre(QWidget):
    """La fletxa d'un desplegable que fa Qt (el d'una pregunta), que no és un `Desplegable`."""

    AMPLADA = 28

    def __init__(self, desplegable: QComboBox):
        super().__init__(desplegable)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        desplegable.installEventFilter(self)
        self._situa()
        self.show()

    def _situa(self) -> None:
        pare = self.parentWidget()
        self.setGeometry(pare.width() - self.AMPLADA, 0, self.AMPLADA, pare.height())

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._situa()
        return False

    def paintEvent(self, event) -> None:
        pinta_fletxa(self, QPointF(self.width() - 14, self.height() / 2))


class Nombre(QSpinBox):
    """Un camp de nombre pla, amb les dues fletxes pintades com la dels desplegables."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.lineEdit().setTextMargins(6, 0, 0, 0)  # el farciment del full d'estil no hi arriba

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        for y, amunt in ((0.32, True), (0.68, False)):
            pinta_fletxa(self, QPointF(self.width() - 13, self.height() * y), 0.7, amunt)


class Casella(QCheckBox):
    """Una casella plana: el quadre, arrodonit i, marcat, ple de l'accent del tema."""

    ESPAI = 8

    def _quadre(self) -> int:
        return max(15, round(self.fontMetrics().height() * 0.85))

    def sizeHint(self):
        text = self.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, self.text())
        costat = self._quadre()
        return QSize(costat + self.ESPAI + text.width() + 4, max(costat, text.height()) + 6)

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, punt) -> bool:
        return QRect(0, 0, self.sizeHint().width(), self.height()).contains(punt)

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
        costat = self._quadre()
        r = QRectF(1, (self.height() - costat) / 2, costat, costat).adjusted(0.5, 0.5, -0.5, -0.5)
        farcit = pal.color(R.Base)
        if self.isChecked():
            farcit = pal.color(R.Accent) if self.isEnabled() else temes.barreja(fons, text, 0.4)
        vora = temes.barreja(fons, text, 0.6 if self.underMouse() else 0.38)
        if self.hasFocus():
            vora = text if self.isChecked() else pal.color(R.Accent)
        elif self.isChecked():
            vora = farcit
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(QPen(vora, 1.4 if self.hasFocus() else 1))
        pintor.setBrush(farcit)
        pintor.drawRoundedRect(r, 4, 4)
        if self.isChecked():
            marca = QPen(text_sobre(farcit), costat / 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                         Qt.PenJoinStyle.RoundJoin)
            pintor.setPen(marca)
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawPolyline([r.topLeft() + QPointF(x, y) * r.width()
                                 for x, y in ((0.25, 0.52), (0.43, 0.7), (0.76, 0.32))])
        pintor.setPen(text)
        pintor.drawText(self.rect().adjusted(costat + self.ESPAI, 0, 0, 0), Qt.TextFlag.TextShowMnemonic
                        | Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.text())
        pintor.end()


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


def text_sobre(fons: QColor) -> QColor:
    """Blanc o gairebé negre: el que es llegeix sobre `fons` (l'accent d'un tema pot ser clar o fosc)."""
    claror = 0.299 * fons.red() + 0.587 * fons.green() + 0.114 * fons.blue()
    return QColor("#141414" if claror > 140 else "#ffffff")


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
    camps = [f'{c}[camp="true"]' for c in ("QLineEdit", "QComboBox", "QSpinBox", "QPlainTextEdit", "QFrame")]
    tots = lambda estat: ", ".join(c + estat for c in camps)
    return f"""
        {tots("")} {{ background: {fons.name()}; color: {text.name()}; border: 1px solid {vora};
            border-radius: 6px; placeholder-text-color: {temes.color_de_guia(pal).name()};
            selection-background-color: {pal.color(R.Highlight).name()};
            selection-color: {pal.color(R.HighlightedText).name()}; }}
        QLineEdit[camp="true"], QComboBox[camp="true"], QSpinBox[camp="true"] {{ padding: 4px 7px; }}
        QComboBox[camp="true"] {{ padding-right: 0; }}
        QSpinBox[camp="true"] {{ padding-right: 24px; }}
        QSpinBox[camp="true"] QLineEdit {{ background: transparent; border: none; padding: 0;
            color: {text.name()}; }}
        QSpinBox[camp="true"] QLineEdit:disabled {{ color: {pal.color(D, R.Text).name()}; }}
        QSpinBox[camp="true"]::up-button, QSpinBox[camp="true"]::down-button {{ subcontrol-origin: border;
            width: 24px; border: none; background: transparent; }}
        QSpinBox[camp="true"]::up-button {{ subcontrol-position: top right; }}
        QSpinBox[camp="true"]::down-button {{ subcontrol-position: bottom right; }}
        QSpinBox[camp="true"]::up-arrow, QSpinBox[camp="true"]::down-arrow {{ image: none; }}
        QPlainTextEdit[camp="true"] {{ padding: 2px 3px; }}
        {tots(":hover")} {{ border-color: {vora_sobre}; }}
        {tots(":focus")}, QFrame[actiu="true"] {{ border-color: {accent}; }}
        {tots(":disabled")}, QFrame[apagat="true"] {{ background: {pal.color(D, R.Base).name()};
            color: {pal.color(D, R.Text).name()}; border-color: {vora}; }}
        QComboBox[camp="true"]::drop-down {{ border: none; width: 26px; }}
        QComboBox[camp="true"]::down-arrow {{ image: none; }}
        QComboBox[camp="true"] QLineEdit, QFrame[marc="true"] QLineEdit {{ background: transparent; border: none;
            padding: 0; color: {text.name()}; placeholder-text-color: {temes.color_de_guia(pal).name()}; }}
        QComboBox[camp="true"] QLineEdit:disabled, QFrame[marc="true"] QLineEdit:disabled {{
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
        QPushButton[pla="true"]:checked {{ background: {sobre(0.2)}; border-color: {accent}; }}
        QPushButton[pla="true"][tros="esquerre"] {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
        QPushButton[pla="true"][tros="dret"] {{ border-top-left-radius: 0; border-bottom-left-radius: 0;
            border-left: none; }}
        QPushButton[pla="true"][tros="mig"] {{ border-radius: 0; border-left: none; }}
        QPushButton[pla="true"][tros]:checked {{ background: {accent}; border-color: {accent};
            color: {text_sobre(pal.color(R.Accent)).name()}; }}
        QPushButton[pla="true"][tros]:checked:focus {{ border-color: {text_finestra.name()}; }}
        QPushButton[pla="true"]:default {{ background: {accent}; color: {text_sobre(pal.color(R.Accent)).name()};
            border-color: {accent}; }}
        QPushButton[pla="true"]:default:hover, QPushButton[pla="true"]:default:focus {{
            border-color: {text_finestra.name()}; }}
        QPushButton[pla="true"]:default:disabled {{ background: transparent; color: {desactivat};
            border-color: {vora}; }}
        QTreeWidget[camp="true"], QListWidget[camp="true"] {{ padding: 4px; }}
        QTreeView[camp="true"], QTableWidget[camp="true"] {{ gridline-color: {sobre(0.12)};
            alternate-background-color: {pal.color(R.AlternateBase).name()}; }}
        QListWidget[camp="true"]::indicator:unchecked, QTreeWidget[camp="true"]::indicator:unchecked {{
            background: {fons.name()}; border: 1px solid {temes.barreja(fons, text, 0.45).name()}; border-radius: 3px; }}
        QFrame[camp="true"] QHeaderView {{ background: {fons.name()}; border: none; }}
        QFrame[camp="true"] QHeaderView::section {{ background: {fons.name()};
            color: {temes.barreja(fons, text, 0.7).name()}; border: none; border-bottom: 1px solid {vora};
            padding: 5px 6px; }}
        QLineEdit[cella="true"], QComboBox[cella="true"] {{ background: {fons.name()}; color: {text.name()};
            border: 1px solid {accent}; padding: 0 2px; }}
        QComboBox[cella="true"]::drop-down {{ border: none; width: 24px; }}
        QComboBox[cella="true"]::down-arrow {{ image: none; }}
        QComboBox[cella="true"] QLineEdit {{ background: transparent; border: none; padding: 0; }}
        QTabWidget::pane {{ border: none; border-top: 1px solid {vora}; }}
        QTabBar {{ qproperty-drawBase: 0; }}
        QTabBar::tab {{ background: transparent; color: {atenuat}; border: none;
            border-bottom: 2px solid transparent; padding: 7px 11px; }}
        QTabBar::tab:hover {{ color: {text_finestra.name()}; background: {sobre(0.06)}; }}
        QTabBar::tab:selected {{ color: {text_finestra.name()}; border-bottom-color: {accent}; }}
        QTabBar::tab:focus {{ background: {sobre(0.1)}; }}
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
    el seu pare: s'escolten tots dos, i el pare nou si el giny en canvia. Una finestra (un
    diàleg) rep l'avís de tota l'aplicació, i no ha d'escoltar ningú més."""

    CANVIS = (QEvent.Type.PaletteChange, QEvent.Type.FontChange, QEvent.Type.ApplicationPaletteChange,
              QEvent.Type.ApplicationFontChange)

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
        pare = None if self.giny.isWindow() else self.giny.parentWidget()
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
        if event.type() in self.CANVIS:
            self.posa()
        elif event.type() == QEvent.Type.ChildPolished and objecte is self.giny:
            vesteix_caixa(event)
        elif event.type() == QEvent.Type.ParentChange and objecte is self.giny:
            self._escolta_el_pare()
        return False


def _marca_ginys(giny: QWidget) -> None:
    """Diu al full d'estil què és cada giny: un camp, una llista o un botó."""
    for classe, propietat in ((QLineEdit, "camp"), (QComboBox, "camp"), (QAbstractSpinBox, "camp"),
                              (QPlainTextEdit, "camp"), (QTextBrowser, "camp"), (QAbstractItemView, "camp"),
                              (QToolButton, "pla"), (QPushButton, "pla")):
        for w in giny.findChildren(classe):
            # El que és a dins d'un altre camp (el text d'un desplegable, la creu d'esborrar, la
            # llista que s'obre) és del giny que el té, i les fletxes de les pestanyes, de Qt.
            pare = w.parentWidget()
            if isinstance(pare, (QComboBox, QLineEdit, QAbstractSpinBox, QKeySequenceEdit, QTabBar)) \
                    or (isinstance(w, QAbstractItemView) and pare is not None and pare.isWindow()
                        and pare.windowType() == Qt.WindowType.Popup):
                continue
            w.setProperty(propietat, True)
            if isinstance(w, QComboBox) and not isinstance(w, AmbFletxa):
                _FletxaSobre(w)


def vesteix(panell: QWidget, titol: QLabel | None = None, resum: QLabel | None = None) -> Vestidor:
    """L'aspecte comú a un panell ja fet: els camps, els botons i les llistes que té."""
    _marca_ginys(panell)
    if titol is not None:
        paper(titol, "titol")
    if resum is not None:
        paper(resum, "nota")
    panell.layout().setContentsMargins(10, 8, 10, 10)
    panell.layout().setSpacing(6)
    return Vestidor(panell)


def vesteix_cella(editor: QWidget) -> QWidget:
    """L'editor d'una cel·la d'una taula: pla i just, sense l'aire d'un camp, que no hi cabria."""
    posa_propietat(editor, "cella", True)  # pot haver agafat l'estil abans, en fer-lo
    if isinstance(editor, QComboBox) and not isinstance(editor, AmbFletxa):
        _FletxaSobre(editor)
    return editor


def vesteix_dialeg(dialeg: QDialog, marge: int = 16) -> Vestidor:
    """El mateix, a un diàleg ja fet, amb més aire al voltant."""
    _marca_ginys(dialeg)
    dialeg.layout().setContentsMargins(marge, marge, marge, marge)
    dialeg.layout().setSpacing(10)
    return Vestidor(dialeg)


def vesteix_caixa(event) -> None:
    """Per al `childEvent` d'un giny: si el fill que es prepara per sortir és una pregunta o un
    avís de Qt, el vesteix. Encara no s'ha mostrat, i la mida ja es calcula amb l'estil."""
    if event.type() != QEvent.Type.ChildPolished:
        return
    caixa = event.child()
    if isinstance(caixa, (QMessageBox, QInputDialog)) and not caixa.property("vestida"):
        caixa.setProperty("vestida", True)
        _marca_ginys(caixa)
        Vestidor(caixa)
