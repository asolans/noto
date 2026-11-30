"""Panell de consulta: un capítol o una fitxa per llegir mentre s'escriu (P7).

És només de lectura: el document obert continua sent un de sol, el de l'editor.
Mostra el fitxer tal com és al disc i es refresca quan canvia (també quan es desa
el que s'edita), conservant on s'era. També hi poden anar un PDF o una imatge del
vault, que es veuen amb el visor (`visor.py`) en lloc de l'editor.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QFileSystemWatcher, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QFont, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QToolButton, QVBoxLayout, QWidget

from ..i18n import _
from ..nucli import fitxer
from ..nucli.document import Document
from ..nucli.escenes import analitza
from ..nucli.projecte import Element
from . import icones
from .cerca import BarraCerca
from .editor import Editor
from .visor import NoEsPotMostrar, VisorPagines, obre

# Com en la finestra: qui escriu un fitxer pot fer-ho en diversos passos.
ESPERA_CANVI_MS = 250


def _marca(cami: Path) -> str | None:
    """Mida i data: per saber si un PDF o una imatge han canviat sense llegir-los sencers."""
    try:
        st = cami.stat()
    except OSError:
        return None
    return f"{st.st_size}:{st.st_mtime_ns}"


@dataclass(eq=False)
class FitxerConsultat:
    """Un PDF o una imatge al panell: té, com un element, `cami`, `titol` i `relatiu`."""

    cami: Path
    arrel: Path

    @property
    def titol(self) -> str:
        return self.cami.name

    @property
    def relatiu(self) -> str:
        return self.cami.relative_to(self.arrel).as_posix() if self.cami.is_relative_to(self.arrel) else str(self.cami)


class PanellConsulta(QWidget):
    tanca = Signal()
    nomes_lectura = Signal()  # s'hi ha volgut escriure
    obre_fora = Signal(Path)  # el fitxer, amb el programa del sistema
    deixa = Signal()  # just abans de canviar de document o de buidar-lo: on s'era, per recordar-ho

    def __init__(self, parent=None):
        super().__init__(parent)
        self.element: Element | FitxerConsultat | None = None
        self._resum: str | None = None
        self._icones: dict[QToolButton, str] = {}

        self.titol = QLabel()
        self.titol.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        f = QFont()  # només la negreta: la mida segueix la de la interfície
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
        self.b_fora = QToolButton()
        self.b_fora.setAutoRaise(True)
        self.b_fora.setToolTip(_("Obre amb el programa del sistema"))
        self.b_fora.clicked.connect(lambda: self.es_fitxer() and self.obre_fora.emit(self.element.cami))
        self._icones[self.b_fora] = "obre_fora"
        capcalera.addWidget(self.b_fora)
        self._capcalera = capcalera
        capcalera.addWidget(b_tanca)

        self.editor = Editor()
        self.editor.setReadOnly(True)
        self.editor.tipografia = False
        self.editor.escriptura_bloquejada.connect(self.nomes_lectura)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        self.visor = VisorPagines()
        self.pila = QStackedWidget()
        self.pila.addWidget(self.editor)
        self.pila.addWidget(self.visor)
        # Ctrl+F amb el teclat al panell: la barra de cerca del text (el PDF en té una de seva).
        self.barra_cerca = BarraCerca(self.editor, substitucio=False)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.barra_cerca)
        capsa.addWidget(self.pila, 1)

        self._vigilant = QFileSystemWatcher(self)
        self._vigilant.fileChanged.connect(lambda _c: self._t_canvi.start())
        self._vigilant.directoryChanged.connect(lambda _c: self._t_canvi.start())
        self._t_canvi = QTimer(self, singleShot=True, interval=ESPERA_CANVI_MS)
        self._t_canvi.timeout.connect(self.refresca)
        self.buida()
        self._pinta_icones()

    def posa_accions(self, *accions: QAction) -> None:
        """Botons d'icona a la capçalera, abans del ✕ (girar el panell, canviar-lo de banda)."""
        for a in accions:
            b = QToolButton()
            b.setDefaultAction(a)
            b.setAutoRaise(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            self._icones[b] = a.objectName()
            self._capcalera.insertWidget(self._capcalera.count() - 1, b)
        self._pinta_icones()

    def _pinta_icones(self) -> None:
        pal = self.palette()
        color = pal.color(QPalette.ColorRole.WindowText)
        for b, nom in self._icones.items():
            icona = icones.icona(nom, color, pal.color(QPalette.ColorRole.ButtonText))
            if b.defaultAction() is not None:
                b.defaultAction().setIcon(icona)
            else:
                b.setIcon(icona)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._pinta_icones()

    def dona_focus(self) -> None:
        (self.visor.desplacament if self.es_fitxer() else self.editor).setFocus()

    def mostra_cerca(self) -> bool:
        """Ctrl+F amb el teclat al panell: cerca al document que s'hi llegeix."""
        if self.es_fitxer():
            return self.visor.mostra_cerca()
        if self.element is None:
            return False
        self.barra_cerca.mostra()
        return True

    def cerca_seguent(self, enrere: bool = False) -> None:
        """F3 (o Maj+F3) amb el teclat al panell."""
        if self.es_fitxer():
            self.visor.cerca_seguent(enrere)
        elif self.element is not None:
            self.barra_cerca.seguent(enrere)

    def cerca_oberta(self) -> bool:
        return self.barra_cerca.oberta or not self.visor.barra_cerca.isHidden()

    def amaga_cerca(self) -> None:
        if self.barra_cerca.oberta:
            self.barra_cerca.amaga()
        if not self.visor.barra_cerca.isHidden():
            self.visor.amaga_cerca()

    def _amaga_cerca_del_text(self) -> None:
        if self.barra_cerca.oberta:
            self.barra_cerca.hide()
            self.editor.posa_coincidencies([])

    def es_fitxer(self) -> bool:
        return isinstance(self.element, FitxerConsultat)

    def buida(self) -> None:
        if self.element is not None:
            self.deixa.emit()
        self.element = None
        self._resum = None
        self._vigila()
        self.titol.setText(_("(cap document)"))
        self.titol.setToolTip("")
        self._amaga_cerca_del_text()
        self.editor.posa_text("")
        self.visor.buida()
        self.pila.setCurrentWidget(self.editor)
        self.b_fora.hide()

    def mostra_fitxer(self, cami: Path, arrel: Path) -> bool:
        """Posa un PDF o una imatge al panell. False si no es pot mostrar (no hi és, no és
        d'un format que es pugui llegir o està malmès): llavors el panell no canvia."""
        if self.es_fitxer() and self.element.cami == cami:
            return self.refresca()
        try:
            font = obre(cami)
        except NoEsPotMostrar:
            return False
        if self.element is not None:
            self.deixa.emit()
        self.element = FitxerConsultat(cami, arrel)
        self._resum = _marca(cami)
        self._vigila()
        self._amaga_cerca_del_text()
        self.editor.posa_text("")
        self.visor.posa_font(font)
        self.pila.setCurrentWidget(self.visor)
        self.b_fora.show()
        self.titol.setText(self.element.titol)
        self.titol.setToolTip(self.element.relatiu)
        return True

    def mostra(self, element: Element, escena: int | None = None) -> bool:
        """Posa `element` al panell; amb `escena`, s'hi va."""
        if element is not self.element:
            if self.element is not None:
                self.deixa.emit()
            if self.es_fitxer():
                self.visor.buida()
            self.pila.setCurrentWidget(self.editor)
            self.b_fora.hide()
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
        if self.es_fitxer():
            return self._refresca_fitxer()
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

    def _refresca_fitxer(self) -> bool:
        e = self.element
        if not e.cami.exists():
            self.titol.setText(_("{} (ja no és al disc)").format(e.titol))
            return False
        resum = _marca(e.cami)
        if resum == self._resum:
            return True
        try:
            font = obre(e.cami)
        except NoEsPotMostrar:
            return False  # a mig escriure, potser: es torna a provar al proper canvi
        self._resum = resum
        self.titol.setText(e.titol)
        self.visor.posa_font(font, conserva_posicio=True)
        return True

    def ves_a_escena(self, index: int) -> None:
        doc = Document.de_text(self.editor.text_cru())
        escenes = analitza(doc.cos).escenes
        if index >= len(escenes):
            return
        cursor = self.editor.textCursor()
        cursor.setPosition(doc.desplacament + escenes[index].inici)
        self.editor.setTextCursor(cursor)
        self.editor.mostra_cursor_a_dalt()

    def _vigila(self) -> None:
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        e = self.element
        if e is not None:
            # La carpeta també: qui desa de manera atòmica hi posa un fitxer nou.
            self._vigilant.addPaths([str(e.cami.parent)] + ([str(e.cami)] if e.cami.exists() else []))
