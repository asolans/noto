"""Panell de consulta: un capítol o una fitxa per llegir mentre s'escriu (P7).

És només de lectura: el document obert continua sent un de sol, el de l'editor.
Mostra el fitxer tal com és al disc i es refresca quan canvia (també quan es desa
el que s'edita), conservant on s'era.
"""

from __future__ import annotations

from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from ..i18n import _
from ..nucli import fitxer
from ..nucli.document import Document
from ..nucli.escenes import analitza
from ..nucli.projecte import Element
from .editor import Editor

# Com en la finestra: qui escriu un fitxer pot fer-ho en diversos passos.
ESPERA_CANVI_MS = 250


class PanellConsulta(QWidget):
    tanca = Signal()
    nomes_lectura = Signal()  # s'hi ha volgut escriure

    def __init__(self, parent=None):
        super().__init__(parent)
        self.element: Element | None = None
        self._resum: str | None = None

        self.titol = QLabel()
        self.titol.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        f = self.titol.font()
        f.setBold(True)
        self.titol.setFont(f)
        self.titol.setMinimumWidth(1)  # un títol llarg no eixampla el panell
        b_tanca = QToolButton()
        b_tanca.setText("✕")
        b_tanca.setAutoRaise(True)
        b_tanca.setToolTip(_("Tanca el panell de consulta"))
        b_tanca.clicked.connect(self.tanca)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(8, 2, 2, 2)
        capcalera.setSpacing(6)
        capcalera.addWidget(QLabel(_("Consulta:")))
        capcalera.addWidget(self.titol, 1)
        capcalera.addWidget(b_tanca)

        self.editor = Editor()
        self.editor.setReadOnly(True)
        self.editor.tipografia = False
        self.editor.escriptura_bloquejada.connect(self.nomes_lectura)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.editor, 1)

        self._vigilant = QFileSystemWatcher(self)
        self._vigilant.fileChanged.connect(lambda _c: self._t_canvi.start())
        self._vigilant.directoryChanged.connect(lambda _c: self._t_canvi.start())
        self._t_canvi = QTimer(self, singleShot=True, interval=ESPERA_CANVI_MS)
        self._t_canvi.timeout.connect(self.refresca)
        self.buida()

    def buida(self) -> None:
        self.element = None
        self._resum = None
        self._vigila()
        self.titol.setText(_("(cap document)"))
        self.titol.setToolTip("")
        self.editor.posa_text("")

    def mostra(self, element: Element, escena: int | None = None) -> bool:
        """Posa `element` al panell; amb `escena`, s'hi va."""
        if element is not self.element:
            self.element = element
            self._resum = None
            if not self.refresca():
                return False
            self.editor.moveCursor(self.editor.textCursor().MoveOperation.Start)
            self.editor.verticalScrollBar().setValue(0)
        else:
            self.refresca()
        if escena is not None:
            self.ves_a_escena(escena)
        return True

    def refresca(self) -> bool:
        """Torna a llegir el fitxer si ha canviat, sense moure on s'era."""
        e = self.element
        if e is None:
            return False
        self._vigila()
        llegit = fitxer.llegeix_dades(e.cami)
        if llegit is None:
            self.titol.setText(_("{} (ja no és al disc)").format(e.titol))
            return False
        dades, empremta = llegit
        self.titol.setText(e.titol)
        self.titol.setToolTip(e.relatiu)
        if empremta.resum == self._resum:
            return True
        try:
            text = dades.decode("utf-8").removeprefix("﻿").replace("\r\n", "\n")
        except UnicodeDecodeError:
            self.titol.setText(_("{} (no és UTF-8)").format(e.titol))
            return False
        self._resum = empremta.resum
        cursor, desplacament = self.editor.textCursor().position(), self.editor.verticalScrollBar().value()
        self.editor.posa_text(text)
        c = self.editor.textCursor()
        c.setPosition(min(cursor, len(text)))
        self.editor.setTextCursor(c)
        self.editor.verticalScrollBar().setValue(desplacament)
        return True

    def ves_a_escena(self, index: int) -> None:
        doc = Document.de_text(self.editor.text_cru())
        escenes = analitza(doc.cos).escenes
        if index >= len(escenes):
            return
        cursor = self.editor.textCursor()
        cursor.setPosition(doc.desplacament + escenes[index].inici)
        self.editor.setTextCursor(cursor)
        self.editor.verticalScrollBar().setValue(cursor.blockNumber())

    def _vigila(self) -> None:
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        e = self.element
        if e is not None:
            # La carpeta també: qui desa de manera atòmica hi posa un fitxer nou.
            self._vigilant.addPaths([str(e.cami.parent)] + ([str(e.cami)] if e.cami.exists() else []))
