"""Fitxer → Versions anteriors… i, a l'arbre, *Obre l'històric de versions…*: les instantànies
d'un document (`noto/nucli/versions.py`).

Les mateixes que fa Fàbula (`.versions/`): a l'esquerra, cada una amb la data, les
paraules i la diferència amb el document d'ara; a la dreta, el text de la que
està seleccionada, només per llegir, i, en una altra pestanya, què ha canviat des
d'aleshores (`noto/nucli/diferencies.py`). *Recupera aquesta versió* la tria; qui la
posa a l'editor és la finestra (abans en desa una de l'estat d'ara).
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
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
from .estil_panell import vesteix_dialeg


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
        color = self.palette().color(QPalette.ColorRole.WindowText)
        self.quants = QLabel()
        self.b_anterior, self.b_seguent = QToolButton(), QToolButton()
        for b, nom, consell, pas in ((self.b_anterior, "fila_anterior", _("El canvi anterior"), -1),
                                     (self.b_seguent, "fila_seguent", _("El canvi següent"), 1)):
            b.setAutoRaise(True)
            b.setIcon(icones.icona(nom, color))
            b.setToolTip(consell)
            b.setAccessibleName(consell)
            b.clicked.connect(lambda _c=False, pas=pas: self.ves(self.actual + pas))
        barra = QHBoxLayout()
        barra.addWidget(self.quants, 1)
        barra.addWidget(self.b_anterior)
        barra.addWidget(self.b_seguent)
        capsa = QVBoxLayout(self)
        capsa.addLayout(barra)
        capsa.addWidget(self.text, 1)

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

    def mostra(self, trams: list[df.Tram]) -> None:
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
        if self.llocs:
            self.ves(0)
        else:
            self._actualitza()

    def avisa(self, text: str) -> None:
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


class DialegVersions(QDialog):
    """`actual` és el text del document d'ara, per comparar-hi les versions."""

    def __init__(self, titol: str, versions: list[Versio], paraules_ara: int, font=None, parent=None,
                 actual: str = ""):
        super().__init__(parent)
        self.setWindowTitle(_("Versions de «{}»").format(titol))
        self.versions = versions
        self.actual = actual.replace("\r\n", "\n")
        self.triada: Versio | None = None
        self._comparada: int | None = None  # la fila que hi ha a la pestanya dels canvis
        self.resize(940, 620)

        self.llista = QListWidget()
        self.llista.setSpacing(3)
        self.llista.setAlternatingRowColors(True)
        for v in versions:
            dif = v.paraules - paraules_ara
            text = f"{quan(v.moment)}\n" + ngettext("{} paraula", "{} paraules", v.paraules).format(nombre(v.paraules))
            text += f"  ({'+' if dif > 0 else ''}{nombre(dif)})" if dif else "  " + _("(les mateixes)")
            item = QListWidgetItem(text)
            item.setToolTip(v.cami.name)
            self.llista.addItem(item)
        self.text = QPlainTextEdit(readOnly=True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        if font is not None:
            self.text.setFont(font)
        self.canvis = VistaDiferencies(font)
        self.pestanyes = QTabWidget()
        self.pestanyes.addTab(self.text, _("&Text"))
        self.pestanyes.addTab(self.canvis, _("&Canvis fins ara"))
        self.pestanyes.setTabEnabled(1, bool(versions))
        self.pestanyes.currentChanged.connect(lambda _i: self._compara())
        divisor = Divisor()
        divisor.addWidget(self.llista)
        divisor.addWidget(self.pestanyes)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([260, 680])

        explica = QLabel(_(
            "Instantànies desades a .versions/, les mateixes que fa Fàbula. En recuperar-ne una, "
            "abans es desa una instantània del document tal com és ara, i es pot desfer amb Ctrl+Z."))
        explica.setWordWrap(True)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.b_recupera = botons.addButton(_("&Recupera aquesta versió"), QDialogButtonBox.ButtonRole.AcceptRole)
        botons.rejected.connect(self.reject)
        botons.accepted.connect(self._recupera)
        self.llista.currentRowChanged.connect(self._mostra)
        self.llista.itemActivated.connect(lambda _i: self._recupera())

        capsa = QVBoxLayout(self)
        capsa.addWidget(explica)
        capsa.addWidget(divisor, 1)
        capsa.addWidget(botons)
        if versions:
            self.llista.setCurrentRow(0)
        else:
            self.text.setPlainText(_("Encara no hi ha cap instantània d'aquest document."))
        self.b_recupera.setEnabled(bool(versions))
        self.llista.setFocus()
        vesteix_dialeg(self)

    def _mostra(self, fila: int) -> None:
        if not 0 <= fila < len(self.versions):
            return
        try:
            self.text.setPlainText(fitxer.llegeix(self.versions[fila].cami).text)
        except (OSError, UnicodeDecodeError) as e:
            self.text.setPlainText(str(e))
        self._comparada = None
        self._compara()

    def _compara(self) -> None:
        """La pestanya dels canvis, només si es veu: comparar un capítol llarg té un cost."""
        fila = self.llista.currentRow()
        if self.pestanyes.currentWidget() is not self.canvis or fila == self._comparada \
                or not 0 <= fila < len(self.versions):
            return
        self._comparada = fila
        try:
            text = fitxer.llegeix(self.versions[fila].cami).text.replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError) as e:
            self.canvis.avisa(str(e))
            return
        # Amb l'`id:` d'ara, que és com quedaria si es recuperés.
        self.canvis.mostra(df.diferencies(per_recuperar(self.actual, text), self.actual))

    def _recupera(self) -> None:
        fila = self.llista.currentRow()
        if 0 <= fila < len(self.versions):
            self.triada = self.versions[fila]
            self.accept()
