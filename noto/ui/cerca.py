"""Barra de cerca i substitució del document obert (Ctrl+F, Ctrl+H).

La cerca es fa amb `noto.nucli.cerca`: sense distingir majúscules ni accents si no
es demana, i amb la tipografia unificada (`l'Anna` troba `l’Anna`).
"""

from __future__ import annotations

import bisect
import re

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QToolButton,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli.cerca import Cercador, Opcions
from .editor import Editor

ESPERA_MS = 200
ESPERA_PER_MB_MS = 1000

_RE_ASTRAL = re.compile("[\U00010000-\U0010ffff]")


def a_utf16(text: str, rangs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Passa posicions de Python a posicions del document de Qt, que compta en UTF-16:
    un caràcter de fora del pla bàsic (un emoji) n'hi ocupa dues."""
    astrals = [m.start() for m in _RE_ASTRAL.finditer(text)]
    if not astrals:
        return rangs
    def f(i: int) -> int:
        return i + bisect.bisect_left(astrals, i)
    return [(f(a), f(b)) for a, b in rangs]


def de_utf16(text: str, pos: int) -> int:
    """El contrari d'`a_utf16`: una posició del document de Qt al text de Python."""
    if not _RE_ASTRAL.search(text):
        return pos
    i = u = 0
    for i, c in enumerate(text):
        if u >= pos:
            return i
        u += 2 if ord(c) > 0xFFFF else 1
    return len(text) if u >= pos else i


class BarraCerca(QWidget):
    missatge = Signal(str)  # per a la barra d'estat

    def __init__(self, editor: Editor, parent=None, substitucio: bool = True):
        """Sense `substitucio`, només cerca (el panell de consulta, que és de lectura). Sense
        substitució, `editor` també pot ser la vista de lectura (`VistaLectura`), que té
        `text_cru` i `posa_coincidencies`."""
        super().__init__(parent)
        self.editor = editor
        self._amb_substitucio = substitucio
        self.rangs: list[tuple[int, int]] = []  # en posicions del document
        self.actual: int | None = None
        self._origen = 0
        self._cau: tuple[tuple, Cercador, str] | None = None

        self.cerca = QLineEdit(placeholderText=_("Cerca"))
        self.cerca.setClearButtonEnabled(True)
        self.substitucio = QLineEdit(placeholderText=_("Substitueix per"))
        self.resultat = QLabel()
        self.resultat.setMinimumWidth(self.fontMetrics().horizontalAdvance("0000 de 0000") + 8)
        self.majuscules = QCheckBox(_("Majúscules"), toolTip=_("Distingeix majúscules i minúscules"))
        self.accents = QCheckBox(_("Accents"), toolTip=_("Distingeix les lletres amb accent i sense"))
        self.paraula = QCheckBox(_("Paraula sencera"))

        def boto(text, consell, fn):
            b = QToolButton(text=text, toolTip=consell, autoRaise=True)
            b.clicked.connect(fn)
            return b

        self.b_anterior = boto("↑", _("Anterior (Maj+Retorn)"), lambda: self.seguent(enrere=True))
        self.b_seguent = boto("↓", _("Següent (Retorn)"), lambda: self.seguent())
        self.b_substitueix = boto(_("Substitueix"), _("Substitueix aquesta i ves a la següent"), self.substitueix)
        self.b_tot = boto(_("Substitueix-les totes"), _("Es poden desfer totes alhora amb Ctrl+Z"), self.substitueix_tot)
        b_tanca = boto("✕", _("Tanca (Esc)"), self.amaga)

        l = QGridLayout(self)
        l.setContentsMargins(8, 4, 8, 4)
        l.setVerticalSpacing(4)
        l.addWidget(self.cerca, 0, 0)
        l.addWidget(self.b_anterior, 0, 1)
        l.addWidget(self.b_seguent, 0, 2)
        l.addWidget(self.resultat, 0, 3)
        l.addWidget(self.majuscules, 0, 4)
        l.addWidget(self.accents, 0, 5)
        l.addWidget(self.paraula, 0, 6)
        l.addWidget(b_tanca, 0, 7)
        l.addWidget(self.substitucio, 1, 0)
        l.addWidget(self.b_substitueix, 1, 1, 1, 3)
        l.addWidget(self.b_tot, 1, 4, 1, 3)
        l.setColumnStretch(0, 1)
        self._fila_substitucio = [self.substitucio, self.b_substitueix, self.b_tot]

        self.cerca.textChanged.connect(lambda: self.refes(salta=True))
        for c in (self.majuscules, self.accents, self.paraula):
            c.toggled.connect(lambda: self.refes(salta=True))
        self.cerca.installEventFilter(self)
        self.substitucio.installEventFilter(self)

        self._t_refes = QTimer(self, singleShot=True)
        self._t_refes.timeout.connect(lambda: self.refes(salta=False))
        editor.document().contentsChanged.connect(self._document_canviat)
        self.hide()

    # -- mostrar i amagar

    @property
    def oberta(self) -> bool:
        """Si s'ha obert, encara que la finestra no es vegi (mode concentració, proves)."""
        return not self.isHidden()

    def mostra(self, substitueix: bool = False) -> None:
        substitueix = substitueix and self._amb_substitucio
        for w in self._fila_substitucio:
            w.setVisible(substitueix)
        cursor = self.editor.textCursor()
        seleccionat = cursor.selectedText()
        if seleccionat and " " not in seleccionat:
            self.cerca.blockSignals(True)
            self.cerca.setText(seleccionat)
            self.cerca.blockSignals(False)
        self._origen = cursor.selectionStart()
        self.show()
        if substitueix and self.cerca.text():
            self.substitucio.setFocus()
            self.substitucio.selectAll()
        else:
            self.cerca.setFocus()
            self.cerca.selectAll()
        self.refes(salta=True)

    def posa(self, consulta: str, opcions: Opcions) -> None:
        """Obre la barra amb una consulta i unes opcions, sense treure el focus ni moure
        la selecció (ho fa la cerca a tot el projecte, perquè F3 hi continuï)."""
        if self.isHidden():
            for w in self._fila_substitucio:
                w.setVisible(False)
        for giny, valor in ((self.majuscules, opcions.majuscules), (self.accents, opcions.accents),
                            (self.paraula, opcions.paraula)):
            giny.blockSignals(True)
            giny.setChecked(valor)
            giny.blockSignals(False)
        self.cerca.blockSignals(True)
        self.cerca.setText(consulta)
        self.cerca.blockSignals(False)
        self._origen = self.editor.textCursor().selectionStart()
        self.show()
        self.refes(salta=False)

    def amaga(self) -> None:
        self.hide()
        self._t_refes.stop()
        self.editor.posa_coincidencies([])
        self.editor.setFocus()

    # -- cerca

    def opcions(self) -> Opcions:
        return Opcions(self.majuscules.isChecked(), self.accents.isChecked(), self.paraula.isChecked())

    def _cercador(self) -> tuple[Cercador, str]:
        """El text del document preparat per cercar, mentre no canviïn ni el text ni les opcions."""
        clau = (self.editor.document().revision(), self.opcions())
        if self._cau is None or self._cau[0] != clau:
            text = self.editor.text_cru()
            self._cau = (clau, Cercador(text, clau[1]), text)
        return self._cau[1], self._cau[2]

    def _document_canviat(self) -> None:
        if self.oberta and self.cerca.text():
            mida_mb = self.editor.document().characterCount() / 1_000_000
            self._t_refes.start(ESPERA_MS + int(ESPERA_PER_MB_MS * mida_mb))

    def refes(self, salta: bool) -> None:
        """Torna a buscar. Amb `salta`, selecciona la primera des d'on s'ha obert la barra."""
        self._t_refes.stop()
        consulta = self.cerca.text()
        if consulta:
            cercador, text = self._cercador()
            self.rangs = a_utf16(text, cercador.troba(consulta))
        else:
            self.rangs = []
        cursor = self.editor.textCursor()
        if salta and self.rangs:
            inicis = [a for a, _b in self.rangs]
            self._selecciona(bisect.bisect_left(inicis, self._origen) % len(self.rangs))
            return
        # Sense saltar: la que ja està seleccionada, si encara hi és.
        seleccio = (cursor.selectionStart(), cursor.selectionEnd())
        self.actual = self.rangs.index(seleccio) if seleccio in self.rangs else None
        self._mostra_rangs()

    def seguent(self, enrere: bool = False) -> None:
        if not self.cerca.text():
            self.mostra()
            return
        if self._t_refes.isActive():
            self.refes(salta=False)
        if not self.rangs:
            self._mostra_rangs()
            return
        cursor = self.editor.textCursor()
        if enrere:
            finals = [b for _a, b in self.rangs]
            i = bisect.bisect_right(finals, cursor.selectionStart()) - 1
            if i < 0:
                i = len(self.rangs) - 1
                self.missatge.emit(_("S'ha tornat a començar pel final"))
        else:
            inicis = [a for a, _b in self.rangs]
            i = bisect.bisect_left(inicis, cursor.selectionEnd() if cursor.hasSelection() else cursor.position())
            if i >= len(self.rangs):
                i = 0
                self.missatge.emit(_("S'ha tornat a començar pel principi"))
        self._selecciona(i)

    def _selecciona(self, i: int) -> None:
        self.actual = i
        a, b = self.rangs[i]
        cursor = self.editor.textCursor()
        cursor.setPosition(a)
        cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()
        self._mostra_rangs()

    def _mostra_rangs(self) -> None:
        n = len(self.rangs)
        if not self.cerca.text():
            self.resultat.clear()
        elif n == 0:
            self.resultat.setText(_("Cap"))
        elif self.actual is None:
            self.resultat.setText(ngettext("{} coincidència", "{} coincidències", n).format(n))
        else:
            self.resultat.setText(_("{} de {}").format(self.actual + 1, n))
        self.cerca.setStyleSheet("" if n or not self.cerca.text() else "QLineEdit { color: palette(link); }")
        self.editor.posa_coincidencies(self.rangs, self.actual)
        for b in (self.b_anterior, self.b_seguent, self.b_substitueix, self.b_tot):
            b.setEnabled(n > 0)

    # -- substitució

    def _pot_escriure(self) -> bool:
        if self.editor.isReadOnly():
            self.editor.escriptura_bloquejada.emit()  # el capítol tancat demana confirmació
        return not self.editor.isReadOnly()

    def substitueix(self) -> None:
        """Substitueix la coincidència seleccionada i va a la següent."""
        if not self.rangs or not self._pot_escriure():
            return
        cursor = self.editor.textCursor()
        if self.actual is not None and (cursor.selectionStart(), cursor.selectionEnd()) == self.rangs[self.actual]:
            cursor.insertText(self.substitucio.text())
            self.editor.setTextCursor(cursor)
            self.refes(salta=False)
        self.seguent()

    def substitueix_tot(self) -> None:
        if self._t_refes.isActive():
            self.refes(salta=False)
        if not self.rangs or not self._pot_escriure():
            return
        nou = self.substitucio.text()
        n = len(self.rangs)
        cursor = QTextCursor(self.editor.document())
        cursor.beginEditBlock()  # un sol pas de desfer
        for a, b in reversed(self.rangs):  # del final al principi: les posicions no es mouen
            cursor.setPosition(a)
            cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(nou)
        cursor.endEditBlock()
        self.refes(salta=False)
        self.missatge.emit(ngettext("{} substitució", "{} substitucions", n).format(n))

    # -- teclat

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if objecte is self.substitucio:
                self.substitueix()
            else:
                self.seguent(enrere=bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            return True
        return super().eventFilter(objecte, event)
