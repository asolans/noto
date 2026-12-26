"""Fitxer → Versions anteriors…, a l'arbre, *Obre l'històric de versions…* i, al lateral dret, el
panell d'instantànies: les d'un document (`noto/nucli/versions.py`).

Les mateixes que fa Fàbula (`.versions/`): a l'esquerra (al panell, a dalt), cada una amb la data, les
paraules i la diferència amb el document d'ara; a la dreta, el text de la que
està seleccionada, només per llegir, i, en una altra pestanya, què ha canviat des
d'aleshores (`noto/nucli/diferencies.py`). *Recupera aquesta versió* la tria; qui la
posa a l'editor és la finestra (abans en desa una de l'estat d'ara).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QPalette, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import diferencies as df
from ..nucli import fitxer
from ..nucli.versions import Versio, per_recuperar
from . import icones, temes
from .estadistiques import nombre
from .divisor import Divisor
from .estil_panell import vesteix, vesteix_dialeg


def quan(moment: datetime, ara: datetime | None = None) -> str:
    ara = ara or datetime.now()
    if moment.date() == ara.date():
        return _("avui a les {}").format(moment.strftime("%H:%M:%S"))
    return moment.strftime(_("%d/%m/%Y %H:%M:%S"))


class VistaDiferencies(QWidget):
    """El text sencer amb el que s'ha tret (ratllat) i el que s'ha afegit (subratllat), i botons
    per anar d'un canvi a l'altre. Els colors són els de les marques de revisió de l'editor, i
    el ratllat i el subratllat hi són perquè no calgui distingir-los pel color."""

    def __init__(self, font=None, parent=None):
        super().__init__(parent)
        self.llocs: list[int] = []  # on comença cada canvi
        self.finals: list[int] = []  # i on acaba
        self.actual = -1
        self.text = QPlainTextEdit(readOnly=True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        if font is not None:
            self.text.setFont(font)
        self._trams: list[df.Tram] | None = None
        self.quants = QLabel()
        self.b_anterior, self.b_seguent = QToolButton(), QToolButton()
        for b, consell, pas in ((self.b_anterior, _("El canvi anterior"), -1),
                                (self.b_seguent, _("El canvi següent"), 1)):
            b.setAutoRaise(True)
            b.setToolTip(consell)
            b.setAccessibleName(consell)
            b.clicked.connect(lambda _c=False, pas=pas: self.ves(self.actual + pas))
        self._pinta_botons()
        barra = QHBoxLayout()
        barra.addWidget(self.quants, 1)
        barra.addWidget(self.b_anterior)
        barra.addWidget(self.b_seguent)
        capsa = QVBoxLayout(self)
        capsa.addLayout(barra)
        capsa.addWidget(self.text, 1)

    def _pinta_botons(self) -> None:
        color = self.palette().color(QPalette.ColorRole.WindowText)
        self.b_anterior.setIcon(icones.icona("fila_anterior", color))
        self.b_seguent.setIcon(icones.icona("fila_seguent", color))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:  # al panell, el tema pot canviar mentre es veu
            self._pinta_botons()
            if self._trams is not None:
                self.mostra(self._trams, conserva=True)

    def _formats(self) -> dict[str, QTextCharFormat]:
        base = self.text.palette().color(QPalette.ColorRole.Base)
        fosc = base.lightness() < 128
        propis = temes.colors_editor()
        tret, afegit = QTextCharFormat(), QTextCharFormat()
        tret.setForeground(propis.get("tret", QColor("#e57373" if fosc else "#b3261e")))
        tret.setFontStrikeOut(True)
        afegit.setForeground(propis.get("afegit", QColor("#5fbf6f" if fosc else "#1f7a33")))
        afegit.setFontUnderline(True)
        return {df.IGUAL: QTextCharFormat(), df.TRET: tret, df.AFEGIT: afegit}

    def mostra(self, trams: list[df.Tram], conserva: bool = False) -> None:
        """Amb `conserva` (la mateixa versió, amb el document d'ara canviat), es queda on era."""
        abans, desplacament = self.actual, self.text.verticalScrollBar().value()
        self._trams = trams
        formats = self._formats()
        self.text.clear()
        self.llocs, self.finals = [], []
        cursor = QTextCursor(self.text.document())
        cursor.beginEditBlock()
        anterior = df.IGUAL
        for t in trams:
            if t.tipus != df.IGUAL and anterior == df.IGUAL:
                self.llocs.append(cursor.position())
            text = t.text
            if t.tipus != df.IGUAL and not text.strip():
                text = text.replace("\n", "¶\n")  # un paràgraf partit o ajuntat no es veuria
            cursor.insertText(text, formats[t.tipus])
            if t.tipus != df.IGUAL:
                self.finals[len(self.llocs) - 1:] = [cursor.position()]
            anterior = t.tipus
        cursor.endEditBlock()
        self.actual = -1
        if self.llocs and conserva and abans >= 0:
            self.ves(min(abans, len(self.llocs) - 1))
            self.text.verticalScrollBar().setValue(desplacament)
        elif self.llocs:
            self.ves(0)
        else:
            self._actualitza()

    def avisa(self, text: str) -> None:
        self._trams = None
        self.llocs, self.finals, self.actual = [], [], -1
        self.text.setPlainText(text)
        self._actualitza()
        self.quants.clear()

    def ves(self, n: int) -> None:
        """Al canvi `n`, amb el text centrat."""
        if not 0 <= n < len(self.llocs):
            return
        self.actual = n
        cursor = self.text.textCursor()
        cursor.setPosition(self.llocs[n])
        self.text.setTextCursor(cursor)
        self.text.centerCursor()
        self._actualitza()

    def _actualitza(self) -> None:
        n = len(self.llocs)
        marques = []
        if self.actual >= 0:  # el canvi on som, amb un fons suau del color de la selecció
            marca = QTextEdit.ExtraSelection()
            marca.cursor = QTextCursor(self.text.document())
            marca.cursor.setPosition(self.llocs[self.actual])
            marca.cursor.setPosition(self.finals[self.actual], QTextCursor.MoveMode.KeepAnchor)
            fons = self.text.palette().color(QPalette.ColorRole.Highlight)
            fons.setAlpha(70)
            marca.format.setBackground(fons)
            marques.append(marca)
        self.text.setExtraSelections(marques)
        self.quants.setText(_("Canvi {} de {}: ratllat, el que s'ha tret des d'aleshores; subratllat, el que s'ha afegit.")
                            .format(self.actual + 1, n) if n else _("És igual que el document d'ara."))
        self.quants.setWordWrap(True)
        self.b_anterior.setEnabled(self.actual > 0)
        self.b_seguent.setEnabled(self.actual < n - 1)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.actual >= 0:  # amagada, no se sabia quantes línies s'hi veuen
            self.text.centerCursor()


class VistaVersions(Divisor):
    """La llista de versions i, al costat (o a sota, al lateral), el text de la triada i els canvis
    fins ara. La fan servir el diàleg i el panell."""

    def __init__(self, orientacio=Qt.Orientation.Horizontal, font=None, parent=None):
        super().__init__(orientacio, parent)
        self.versions: list[Versio] = []
        self.actual = ""  # el text del document d'ara
        self._files: list[tuple[str, Versio]] = []  # el que hi ha a la llista
        self._mostrada: Versio | None = None
        self._comparada: tuple[Versio, str] | None = None  # què hi ha a la pestanya dels canvis
        self.llista = QListWidget()
        self.llista.setSpacing(3)
        self.llista.setAlternatingRowColors(True)
        self.text = QPlainTextEdit(readOnly=True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        if font is not None:
            self.text.setFont(font)
        self.canvis = VistaDiferencies(font)
        self.pestanyes = QTabWidget()
        self.pestanyes.addTab(self.text, _("&Text"))
        self.pestanyes.addTab(self.canvis, _("&Canvis fins ara"))
        self.addWidget(self.llista)
        self.addWidget(self.pestanyes)
        self.setStretchFactor(1, 1)
        self.pestanyes.currentChanged.connect(lambda _i: self._compara())
        self.llista.currentRowChanged.connect(lambda _f: self._mostra())
        self.posa([], 0, "")

    def posa(self, versions: list[Versio], paraules_ara: int, actual: str,
             buit: str | None = None) -> None:
        """Les versions d'un document. Les mateixes d'abans, amb un text d'ara nou, conserven la
        triada i on s'era; `buit` és què s'hi diu si no n'hi ha cap."""
        abans = self.triada()
        self.versions = versions
        self.actual = actual.replace("\r\n", "\n")
        files = []
        for v in versions:
            dif = v.paraules - paraules_ara
            text = f"{quan(v.moment)}\n" + ngettext("{} paraula", "{} paraules", v.paraules).format(nombre(v.paraules))
            text += f"  ({'+' if dif > 0 else ''}{nombre(dif)})" if dif else "  " + _("(les mateixes)")
            files.append((text, v))
        if files != self._files:
            self._files = files
            self.llista.blockSignals(True)
            self.llista.clear()
            for text, v in files:
                item = QListWidgetItem(text)
                item.setToolTip(v.cami.name)
                self.llista.addItem(item)
            if versions:
                camins = [v.cami for v in versions]
                self.llista.setCurrentRow(camins.index(abans.cami) if abans and abans.cami in camins else 0)
            self.llista.blockSignals(False)
        self.pestanyes.setTabEnabled(1, bool(versions))
        if versions:
            self._mostra()
        else:
            self._mostrada = self._comparada = None
            self.text.setPlainText(buit or _("Encara no hi ha cap instantània d'aquest document."))

    def triada(self) -> Versio | None:
        fila = self.llista.currentRow()
        return self.versions[fila] if 0 <= fila < len(self.versions) else None

    def _mostra(self) -> None:
        versio = self.triada()
        if versio is None:
            return
        if versio != self._mostrada:
            self._mostrada = versio
            try:
                self.text.setPlainText(fitxer.llegeix(versio.cami).text)
            except (OSError, UnicodeDecodeError) as e:
                self.text.setPlainText(str(e))
        self._compara()

    def _compara(self) -> None:
        """La pestanya dels canvis, només si es veu: comparar un capítol llarg té un cost."""
        versio = self.triada()
        if self.pestanyes.currentWidget() is not self.canvis or versio is None \
                or self._comparada == (versio, self.actual):
            return
        la_mateixa = self._comparada is not None and self._comparada[0] == versio
        self._comparada = (versio, self.actual)
        try:
            text = fitxer.llegeix(versio.cami).text.replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError) as e:
            self.canvis.avisa(str(e))
            return
        # Amb l'`id:` d'ara, que és com quedaria si es recuperés.
        self.canvis.mostra(df.diferencies(per_recuperar(self.actual, text), self.actual), conserva=la_mateixa)


def _explicacio() -> str:
    return _("Instantànies desades a .versions/, les mateixes que fa Fàbula. En recuperar-ne una, "
             "abans es desa una instantània del document tal com és ara, i es pot desfer amb Ctrl+Z.")


class DialegVersions(QDialog):
    """`actual` és el text del document d'ara, per comparar-hi les versions."""

    def __init__(self, titol: str, versions: list[Versio], paraules_ara: int, font=None, parent=None,
                 actual: str = ""):
        super().__init__(parent)
        self.setWindowTitle(_("Versions de «{}»").format(titol))
        self.triada: Versio | None = None
        self.resize(940, 620)
        self.vista = VistaVersions(font=font)
        self.vista.setSizes([260, 680])
        self.llista, self.text = self.vista.llista, self.vista.text
        self.canvis, self.pestanyes = self.vista.canvis, self.vista.pestanyes
        self.vista.posa(versions, paraules_ara, actual)
        self.versions, self.actual = self.vista.versions, self.vista.actual

        explica = QLabel(_explicacio())
        explica.setWordWrap(True)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.b_recupera = botons.addButton(_("&Recupera aquesta versió"), QDialogButtonBox.ButtonRole.AcceptRole)
        botons.rejected.connect(self.reject)
        botons.accepted.connect(self._recupera)
        self.llista.itemActivated.connect(lambda _i: self._recupera())

        capsa = QVBoxLayout(self)
        capsa.addWidget(explica)
        capsa.addWidget(self.vista, 1)
        capsa.addWidget(botons)
        self.b_recupera.setEnabled(bool(versions))
        self.llista.setFocus()
        vesteix_dialeg(self)

    def _recupera(self) -> None:
        triada = self.vista.triada()
        if triada is not None:
            self.triada = triada
            self.accept()


@dataclass
class DelDocument:
    """El que ensenya el panell: les versions del document obert i com és ara."""

    titol: str
    versions: list[Versio]
    paraules: int
    actual: str


class PanellVersions(QWidget):
    """El mateix, al lateral dret, amb les del document de l'editor. Un doble clic no en recupera
    cap, com al diàleg: el panell és sempre a la vista, i només ho fa el botó."""

    recupera = Signal(object)  # la `Versio` triada
    fes = Signal()  # una instantània del document tal com és ara
    tanca = Signal()  # Esc: el teclat torna a l'editor

    def __init__(self, parent=None):
        super().__init__(parent)
        # () -> DelDocument, o None si no hi ha cap document que en pugui tenir; la dona la finestra.
        self.font_versions: Callable[[], DelDocument | None] | None = None
        self.titol = QLabel()
        self.titol.setWordWrap(True)
        self.resum = QLabel()
        self.resum.setWordWrap(True)
        self.b_fes = QPushButton(_("Fes instantània"))
        self.b_fes.setToolTip(_("Desa una instantània del document tal com és ara"))
        self.b_fes.clicked.connect(self.fes)
        dalt = QHBoxLayout()
        dalt.addWidget(self.resum, 1)
        dalt.addWidget(self.b_fes)
        self.vista = VistaVersions(Qt.Orientation.Vertical)
        self.vista.setChildrenCollapsible(False)
        self.vista.setSizes([220, 380])
        # Sense tecles d'accés: a la finestra principal, un Alt+R mentre s'escriu en recuperaria una.
        for i in range(self.vista.pestanyes.count()):
            self.vista.pestanyes.setTabText(i, self.vista.pestanyes.tabText(i).replace("&", ""))
        self.b_recupera = QPushButton(_("&Recupera aquesta versió").replace("&", ""))
        self.b_recupera.setToolTip(_explicacio())
        self.b_recupera.clicked.connect(self._recupera)
        capsa = QVBoxLayout(self)
        capsa.addWidget(self.titol)
        capsa.addLayout(dalt)
        capsa.addWidget(self.vista, 1)
        capsa.addWidget(self.b_recupera)
        vesteix(self, self.titol, self.resum)
        self.oblida()

    def oblida(self) -> None:
        self._posa(None)

    def refes(self) -> None:
        self._posa(self.font_versions() if self.font_versions else None)

    def _posa(self, d: DelDocument | None) -> None:
        if d is None:
            self.titol.setText(_("Instantànies"))
            self.resum.setText(_("Les instantànies són de capítols, fitxes i notes del vault."))
            self.vista.posa([], 0, "", buit=_("No hi ha cap document obert que en pugui tenir."))
        else:
            n = len(d.versions)
            self.titol.setText(_("Versions de «{}»").format(d.titol))
            self.resum.setText(ngettext("{} instantània", "{} instantànies", n).format(n))
            self.vista.posa(d.versions, d.paraules, d.actual)
        self.b_fes.setEnabled(d is not None)
        self.b_recupera.setEnabled(d is not None and bool(d.versions))

    def tria(self, cami: Path) -> None:
        for fila, versio in enumerate(self.vista.versions):
            if versio.cami == cami:
                self.vista.llista.setCurrentRow(fila)

    def _recupera(self) -> None:
        triada = self.vista.triada()
        if triada is not None:
            self.recupera.emit(triada)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not event.spontaneous():  # en triar el panell o tornar a mostrar el lateral
            self.refes()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.tanca.emit()
            return
        super().keyPressEvent(event)
