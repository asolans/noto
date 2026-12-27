"""Panell de consulta: un capítol o una fitxa per llegir mentre s'escriu (P7).

És només de lectura: el document obert continua sent un de sol, el de l'editor.
Mostra el fitxer tal com és al disc i es refresca quan canvia (també quan es desa
el que s'edita), conservant on s'era. També hi poden anar un PDF o una imatge del
vault, que es veuen amb el visor (`visor.py`) en lloc de l'editor, i un llibre EPUB, que es
llegeix com la lectura (`epub.py`). En mode lectura (§24), un
document de text es veu formatat (`lectura.py`), com es llegirà.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QFileSystemWatcher, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence, QPalette, QTextFormat
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QStackedWidget, QToolButton, QVBoxLayout, QWidget

from ..i18n import _
from ..nucli import fitxer
from ..nucli import epub as nucli_epub
from ..nucli import lectura as nucli_lectura
from ..nucli import tasques_lectura
from ..nucli.document import Document
from ..nucli.escenes import analitza
from ..nucli.projecte import Capitol, Element
from . import icones
from .cerca import BarraCerca, a_utf16
from .ruta import RutaDocument
from .editor import Editor
from .epub import VistaEpub
from . import sincronia
from .lectura import VistaLectura
from .visor import NoEsPotMostrar, VisorPagines, obre

# Com en la finestra: qui escriu un fitxer pot fer-ho en diversos passos.
ESPERA_CANVI_MS = 250
MAX_HISTORIAL = 100


@dataclass(frozen=True, eq=False)
class Lloc:
    """On s'era al panell, per tornar-hi (l'historial del panell): el document i, del text,
    el cursor i el desplaçament en els dos modes; d'un PDF o una imatge, la pàgina; d'un
    EPUB, el caràcter de dalt (a `pagina`)."""

    element: object  # `Element` o `FitxerConsultat`
    cursor: int = 0
    desplacament: int = 0
    desplacament_lectura: int = 0
    pagina: int = 0  # com `VisorPagines.posicio`
    dins: float = 0.0

    def _on(self) -> tuple:
        return self.cursor, self.desplacament, self.desplacament_lectura, self.pagina, self.dins

    def mateix(self, altre: "Lloc | None") -> bool:
        return altre is not None and altre.element is self.element and self._on() == altre._on()


def _marca(cami: Path) -> str | None:
    """Mida i data: per saber si un fitxer consultat ha canviat sense llegir-lo sencer."""
    try:
        st = cami.stat()
    except OSError:
        return None
    return f"{st.st_size}:{st.st_mtime_ns}"


def _obre(cami: Path):
    """El que es mostra d'un fitxer: un `Llibre` (EPUB o pàgina HTML) o una font del visor;
    None si no es pot."""
    sufix = cami.suffix.lower()
    try:
        if sufix == ".epub":
            return nucli_epub.obre(cami)
        if sufix in nucli_epub.EXTENSIONS_HTML:
            return nucli_epub.obre_html(cami)
        return obre(cami)
    except (NoEsPotMostrar, nucli_epub.NoEsPotLlegir):
        return None


@dataclass(eq=False)
class FitxerConsultat:
    """Un PDF, una imatge o un EPUB al panell: té, com un element, `cami`, `titol` i `relatiu`."""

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
    canvia = Signal()  # hi ha un altre document (o cap): Obre a l'editor es posa al dia
    navega = Signal(bool)  # Alt+← (True) o Alt+→, o els botons laterals del ratolí, al panell
    obre_url = Signal(str)  # un enllaç de fora (del text, la lectura, un EPUB o un PDF), amb el navegador
    historial_canviat = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.element: Element | FitxerConsultat | None = None
        self._resum: str | None = None
        self._text: str | None = None  # el del disc, per a la lectura
        self.mode_lectura = False
        # Les tasques dels blocs ```tasks de la lectura (§34); la finestra ho posa. Rep si s'ha de
        # tornar a mirar el vault. Sense, els blocs es veuen com a codi.
        self._amb_blocs: tuple[str, bool] | None = None  # `te_tasques`: del text, si en té
        self.font_tasques: Callable[[bool], tasques_lectura.FontTasques | None] | None = None
        # Els enllaços seguits al panell: d'on es venia (Enrere) i on s'era (Endavant).
        self.enrere: list[Lloc] = []
        self.endavant: list[Lloc] = []
        self._icones: dict[QToolButton, str] = {}
        self.botons: dict[str, QToolButton] = {}  # els de `posa_accions`, per l'identificador

        # La ruta del document (`ruta.py`): la finestra n'hi posa els segments quan canvia.
        self.titol = RutaDocument()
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
        # L'índex d'un EPUB: un menú amb les entrades, la d'on s'és marcada.
        self.b_index = QToolButton()
        self.b_index.setAutoRaise(True)
        self.b_index.setToolTip(_("Índex del llibre"))
        self.b_index.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_index = QMenu(self.b_index)
        self.menu_index.aboutToShow.connect(self._omple_index)
        self.b_index.setMenu(self.menu_index)
        self._icones[self.b_index] = "index_llibre"
        capcalera.addWidget(self.b_index)
        capcalera.addWidget(self.b_fora)
        self._capcalera = capcalera
        capcalera.addWidget(b_tanca)

        self.editor = Editor()
        self.editor.setReadOnly(True)
        self.editor.te_escenes = lambda: isinstance(self.element, Capitol)
        self.editor.tipografia = False
        self.editor.escriptura_bloquejada.connect(self.nomes_lectura)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        self.visor = VisorPagines()
        self.pila = QStackedWidget()
        self.pila.addWidget(self.editor)
        self.pila.addWidget(self.visor)
        self.lectura = VistaLectura()
        self.pila.addWidget(self.lectura)
        self.epub = VistaEpub()
        self._repinta_pagina = False  # ja s'ha demanat tornar a pintar la pàgina (imatges arribades)
        self.pila.addWidget(self.epub)
        self.epub.salt.connect(lambda on: self.apunta(Lloc(self.element, pagina=on)))
        self.epub.enllac_de_fora.connect(self.obre_url)
        self.lectura.enllac_de_fora.connect(self.obre_url)
        self.editor.url_seguit.connect(self.obre_url)
        self.visor.url_demanat.connect(self.obre_url)
        # Ctrl+F amb el teclat al panell: la barra de cerca del text, una per a cada mode (el
        # PDF en té una de seva).
        self.barra_cerca = BarraCerca(self.editor, substitucio=False)
        self.barra_cerca_lectura = BarraCerca(self.lectura, substitucio=False)
        self.barra_cerca_epub = BarraCerca(self.epub, substitucio=False)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.barra_cerca)
        capsa.addWidget(self.barra_cerca_lectura)
        capsa.addWidget(self.barra_cerca_epub)
        capsa.addWidget(self.pila, 1)

        self._vigilant = QFileSystemWatcher(self)
        self._vigilant.fileChanged.connect(lambda _c: self._t_canvi.start())
        self._vigilant.directoryChanged.connect(lambda _c: self._t_canvi.start())
        self._t_canvi = QTimer(self, singleShot=True, interval=ESPERA_CANVI_MS)
        self._t_canvi.timeout.connect(self.refresca)
        for giny in (self.editor, self.editor.viewport(), self.lectura, self.lectura.viewport(),
                     self.epub, self.epub.viewport(),
                     self.visor.desplacament, self.visor.desplacament.viewport()):
            giny.installEventFilter(self)
        self.buida()
        self._pinta_icones()

    def posa_accions(self, *accions: QAction) -> None:
        """Botons d'icona a la capçalera, abans del ✕ (girar el panell, canviar-lo de banda)."""
        for a in accions:
            b = icones.BotoIcona()
            b.setDefaultAction(a)
            b.setAutoRaise(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            self._icones[b] = a.objectName()
            self.botons[a.objectName()] = b
            self._capcalera.insertWidget(self._capcalera.count() - 1, b)
        self._pinta_icones()

    def _pinta_icones(self) -> None:
        pal = self.palette()
        color = pal.color(QPalette.ColorRole.WindowText)
        for b, nom in self._icones.items():
            icona = icones.icona(nom, color, pal.color(QPalette.ColorRole.ButtonText))
            if isinstance(b, icones.BotoIcona):
                b.posa_icona(icona)
            else:
                b.setIcon(icona)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._pinta_icones()

    # -- historial

    def eventFilter(self, obj, event) -> bool:
        """Alt+← i Alt+→ (les tecles del sistema) amb el teclat al panell, i els botons
        laterals del ratolí: l'historial del panell, no el de l'editor."""
        t = event.type()
        if t in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            for tecla, enrere in ((QKeySequence.StandardKey.Back, True), (QKeySequence.StandardKey.Forward, False)):
                if event.matches(tecla):
                    event.accept()  # la drecera de la finestra no la rep
                    if t == QEvent.Type.KeyPress:
                        self.navega.emit(enrere)
                    return True
        elif t == QEvent.Type.MouseButtonPress and event.button() in (Qt.MouseButton.BackButton,
                                                                      Qt.MouseButton.ForwardButton):
            self.navega.emit(event.button() == Qt.MouseButton.BackButton)
            return True
        return super().eventFilter(obj, event)

    def on_soc(self) -> Lloc | None:
        if self.element is None:
            return None
        if self.es_fitxer():
            pagina, dins = self.posicio_fitxer() or (0, 0.0)
            return Lloc(self.element, pagina=pagina, dins=dins)
        return Lloc(self.element, self.editor.textCursor().position(),
                    self.editor.verticalScrollBar().value(), self.lectura.verticalScrollBar().value())

    def apunta(self, lloc: Lloc) -> None:
        """S'ha seguit un enllaç des de `lloc`: Enrere hi torna."""
        self.enrere.append(lloc)
        del self.enrere[:-MAX_HISTORIAL]
        self.endavant.clear()
        self.historial_canviat.emit()

    def ves_al_lloc(self, lloc: Lloc) -> None:
        """Torna al cursor i al desplaçament de `lloc`, o a la pàgina d'un PDF (el document ja
        és al panell)."""
        if self.es_fitxer():
            self.situa_fitxer(lloc.pagina, lloc.dins)
            return
        cursor = self.editor.textCursor()
        cursor.setPosition(min(lloc.cursor, self.editor.document().characterCount() - 1))
        self.editor.setTextCursor(cursor)
        self.editor.verticalScrollBar().setValue(lloc.desplacament)
        self.lectura.verticalScrollBar().setValue(lloc.desplacament_lectura)

    def buida_historial(self) -> None:
        self.enrere.clear()
        self.endavant.clear()
        self.historial_canviat.emit()

    def dona_focus(self) -> None:
        if self.es_epub():
            self.epub.setFocus()
        else:
            (self.visor.desplacament if self.es_fitxer() else self._vista_de_text()).setFocus()

    # -- on s'és en un fitxer (un PDF, una imatge o un EPUB), com es recorda a `posicions`

    def posicio_fitxer(self) -> tuple[int, float] | None:
        """(pàgina, part de la pàgina) d'un PDF o una imatge; d'un EPUB, (el caràcter de dalt,
        0.0). None si no hi ha cap fitxer."""
        if self.es_epub():
            return self.epub.posicio(), 0.0
        if self.es_fitxer() and self.visor.font is not None:
            return self.visor.posicio()
        return None

    # -- l'índex d'un EPUB

    def _omple_index(self) -> None:
        self.menu_index.clear()
        if not self.es_epub():
            return
        actual = self.epub.entrada_actual()
        for e in self.epub.llibre.index:
            a = self.menu_index.addAction("    " * min(e.nivell, 6) + e.titol.replace("&", "&&"))
            a.setCheckable(True)
            a.setChecked(e is actual)
            a.triggered.connect(lambda _m=False, ancora=e.ancora: self.ves_a_ancora(ancora))

    def ves_a_ancora(self, ancora: str) -> bool:
        """A una àncora de l'EPUB (una entrada de l'índex): Enrere hi torna."""
        if not self.es_epub() or self.epub.on_es(ancora) is None:
            return False
        self.apunta(self.on_soc())
        return self.epub.ves_a_ancora(ancora)

    def _actualitza_index(self) -> None:
        self.b_index.setVisible(self.es_epub() and bool(self.epub.llibre.index))

    def zoom_fitxer(self) -> float | None:
        return None if self.es_epub() else self.visor.zoom

    def situa_fitxer(self, pagina: int, dins: float = 0.0) -> None:
        if self.es_epub():
            self.epub.situa(pagina)
        elif self.es_fitxer():
            self.visor.situa(pagina, dins)

    def restaura_fitxer(self, pagina: int, dins: float, zoom: float | None) -> None:
        """On era el fitxer quan es va deixar (`posicio_fitxer`, `zoom_fitxer`)."""
        if self.es_epub():
            self.epub.situa(pagina)
        elif self.es_fitxer():
            self.visor.restaura(pagina, dins, zoom)

    def _vista_de_text(self) -> QWidget:
        return self.lectura if self.mode_lectura else self.editor

    def en_lectura(self) -> bool:
        """Si es veu un document de text formatat."""
        return self.mode_lectura and self.element is not None and not self.es_fitxer()

    def posa_lectura(self, actiu: bool) -> None:
        """Canvia entre el text tal com és al fitxer i la lectura formatada (§24)."""
        if actiu == self.mode_lectura:
            return
        self.mode_lectura = actiu
        self._amaga_cerca_del_text()  # la de l'altre mode cercava en un altre text
        if self.element is None or self.es_fitxer():
            return
        if actiu:
            self._pinta_lectura()
        else:
            self.lectura.posa(None)
        self.pila.setCurrentWidget(self._vista_de_text())

    def _pinta_lectura(self, conserva_posicio: bool = False) -> None:
        if self._text is None or self.element is None or self.es_fitxer():
            self.lectura.posa(None)
            return
        self.lectura.posa(self._prepara_lectura(), conserva_posicio)

    def _prepara_lectura(self, rellegeix: bool = False) -> nucli_lectura.Lectura:
        tasques = self.font_tasques(rellegeix) if self.font_tasques is not None and self.te_tasques() else None
        return nucli_lectura.prepara(self.element, self._text, self.editor.resol_imatge,
                                     self.editor.resol_imatge_md, tasques)

    def te_tasques(self) -> bool:
        """Si es veu, en lectura, un document amb algun bloc ```tasks."""
        if not self.en_lectura() or self._text is None:
            return False
        if self._amb_blocs is None or self._amb_blocs[0] is not self._text:  # es demana a cada tecla
            self._amb_blocs = self._text, tasques_lectura.te_blocs(self._text)
        return self._amb_blocs[1]

    def refresca_tasques(self, rellegeix: bool = False) -> None:
        """Torna a fer les taules dels blocs ```tasks, si n'hi ha i han canviat."""
        if not self.te_tasques():
            return
        nova = self._prepara_lectura(rellegeix)
        if self.lectura.posa_tasques(nova):
            return
        self.lectura.posa(nova, conserva_posicio=True)

    def imatge_arribada(self, url: str) -> None:
        """Una imatge de la xarxa que ja es pot pintar (§6 bis): al text i a la lectura, si hi és."""
        self.editor.imatge_arribada(url)
        if self.en_lectura() and self._text is not None and url in self._text and not self.es_fitxer():
            self._pinta_lectura(conserva_posicio=True)
        if self.es_epub() and url in self.epub.imatges_de_la_xarxa() and not self._repinta_pagina:
            self._repinta_pagina = True  # les que arriben juntes, d'un sol cop
            QTimer.singleShot(0, self._repinta_epub)

    def _repinta_epub(self) -> None:
        self._repinta_pagina = False
        if self.es_epub():
            self.epub.repinta()

    def mostra_cerca(self) -> bool:
        """Ctrl+F amb el teclat al panell: cerca al document que s'hi llegeix."""
        if self.es_epub():
            self.barra_cerca_epub.mostra()
            return True
        if self.es_fitxer():
            return self.visor.mostra_cerca()
        if self.element is None:
            return False
        self._barra_del_mode().mostra()
        return True

    def _barra_del_mode(self) -> BarraCerca:
        return self.barra_cerca_lectura if self.mode_lectura else self.barra_cerca

    def cerca_seguent(self, enrere: bool = False) -> None:
        """F3 (o Maj+F3) amb el teclat al panell."""
        if self.es_epub():
            self.barra_cerca_epub.seguent(enrere)
        elif self.es_fitxer():
            self.visor.cerca_seguent(enrere)
        elif self.element is not None:
            self._barra_del_mode().seguent(enrere)

    def cerca_oberta(self) -> bool:
        return (self.barra_cerca.oberta or self.barra_cerca_lectura.oberta or self.barra_cerca_epub.oberta
                or not self.visor.barra_cerca.isHidden())

    def amaga_cerca(self) -> None:
        for barra in (self.barra_cerca, self.barra_cerca_lectura, self.barra_cerca_epub):
            if barra.oberta:
                barra.amaga()
        if not self.visor.barra_cerca.isHidden():
            self.visor.amaga_cerca()

    def _amaga_cerca_del_text(self) -> None:
        for barra, vista in ((self.barra_cerca, self.editor), (self.barra_cerca_lectura, self.lectura),
                             (self.barra_cerca_epub, self.epub)):
            if barra.oberta:
                barra.hide()
                vista.posa_coincidencies([])

    def es_fitxer(self) -> bool:
        return isinstance(self.element, FitxerConsultat)

    def es_epub(self) -> bool:
        return self.es_fitxer() and self.epub.llibre is not None

    def buida(self) -> None:
        if self.element is not None:
            self.deixa.emit()
        self.element = None
        self._resum = None
        self._text = None
        self._vigila()
        self.titol.setText(_("(cap document)"))
        self.titol.setToolTip("")
        self._amaga_cerca_del_text()
        self.editor.posa_text("")
        self.lectura.posa(None)
        self.visor.buida()
        self.epub.posa_llibre(None)
        self.pila.setCurrentWidget(self.editor)
        self.b_fora.hide()
        self.b_index.hide()
        self.canvia.emit()

    def mostra_fitxer(self, cami: Path, arrel: Path) -> bool:
        """Posa un PDF, una imatge o un EPUB al panell. False si no es pot mostrar (no hi és, no
        és d'un format que es pugui llegir, està malmès o xifrat): llavors el panell no canvia."""
        if self.es_fitxer() and self.element.cami == cami:
            return self.refresca()
        font = _obre(cami)
        if font is None:
            return False
        if self.element is not None:
            self.deixa.emit()
        self.element = FitxerConsultat(cami, arrel)
        self._resum = _marca(cami)
        self._text = None
        self._vigila()
        self._amaga_cerca_del_text()
        self.editor.posa_text("")
        self.lectura.posa(None)
        self._posa_font(font)
        self.b_fora.show()
        self.titol.setText(self.element.titol)
        self.titol.setToolTip(self.element.relatiu)
        self.canvia.emit()
        return True

    def mostra(self, element: Element, escena: int | None = None) -> bool:
        """Posa `element` al panell; amb `escena`, s'hi va."""
        if element is not self.element:
            if self.element is not None:
                self.deixa.emit()
            if self.es_fitxer():
                self.visor.buida()
                self.epub.posa_llibre(None)
            self.b_fora.hide()
            self.b_index.hide()
            self.element = element
            self._resum = None
            self.pila.setCurrentWidget(self._vista_de_text())
            if not self.refresca():
                return False
            self.editor.moveCursor(self.editor.textCursor().MoveOperation.Start)
            self.editor.verticalScrollBar().setValue(0)
            self.lectura.verticalScrollBar().setValue(0)
            self.canvia.emit()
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
        self._text = text
        if self.mode_lectura:
            self._pinta_lectura(conserva_posicio=True)
        cursor, desplacament = self.editor.textCursor().position(), self.editor.verticalScrollBar().value()
        self.editor.posa_text(text)
        c = self.editor.textCursor()
        c.setPosition(min(cursor, self.editor.document().characterCount() - 1))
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
        font = _obre(e.cami)
        if font is None:
            return False  # a mig escriure, potser: es torna a provar al proper canvi
        self._resum = resum
        self.titol.setText(e.titol)
        self._posa_font(font, conserva_posicio=True)
        return True

    def _posa_font(self, font, conserva_posicio: bool = False) -> None:
        """Un llibre a la vista de l'EPUB; un PDF o una imatge, al visor (l'altra es buida)."""
        if isinstance(font, nucli_epub.Llibre):
            self.visor.buida()
            self.epub.posa_llibre(font, conserva_posicio=conserva_posicio and self.epub.llibre is not None)
            self.pila.setCurrentWidget(self.epub)
        else:
            self.epub.posa_llibre(None)
            self.visor.posa_font(font, conserva_posicio=conserva_posicio)
            self.pila.setCurrentWidget(self.visor)
        self._actualitza_index()

    def ves_a_escena(self, index: int) -> None:
        """L'escena `index`, al text (també en mode lectura: s'hi és en tornar-hi; la lectura no
        té els títols de les escenes, que hi són separadors)."""
        cru = self.editor.text_cru()
        doc = Document.de_text(cru)
        escenes = analitza(doc.cos).escenes
        if index >= len(escenes):
            return
        cursor = self.editor.textCursor()
        inici = doc.desplacament + escenes[index].inici
        (inici, _fi), = a_utf16(cru, [(inici, inici)])
        cursor.setPosition(inici)
        self.editor.setTextCursor(cursor)
        self.editor.mostra_cursor_a_dalt()
        if self.en_lectura():
            self._ves_a_escena_lectura(doc, escenes, index)

    def _ves_a_escena_lectura(self, doc: Document, escenes, index: int) -> bool:
        """A la lectura, l'escena no té títol: el seu primer paràgraf que hi és, a dalt, amb el
        separador de sobre (§24)."""
        text, cru = self.editor.document(), self.editor.text_cru()

        def linia(i: int) -> int:
            return cru.count("\n", 0, doc.desplacament + escenes[i].inici)
        inici = linia(index)
        fi = (linia(index + 1) if index + 1 < len(escenes) else text.blockCount())
        lectura = self.lectura.document()
        bloc = sincronia.correspon_endavant(sincronia.Index(text), sincronia.Index(lectura), inici + 1, fi)
        if bloc is None:
            return False
        b = lectura.findBlockByNumber(bloc)
        anterior = b.previous()
        if anterior.isValid() and anterior.blockFormat().hasProperty(
                QTextFormat.Property.BlockTrailingHorizontalRulerWidth):
            b = anterior
        numero, pintada = b.blockNumber(), self.lectura.text_markdown()

        def posa() -> None:
            if self.lectura.text_markdown() != pintada:
                return  # s'ha tornat a pintar amb un altre text
            y = lectura.documentLayout().blockBoundingRect(lectura.findBlockByNumber(numero)).top()
            self.lectura.verticalScrollBar().setValue(int(y))
        posa()
        QTimer.singleShot(0, posa)  # si el panell s'acaba de mostrar, quan ja té la mida
        return True

    def _vigila(self) -> None:
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        e = self.element
        if e is not None:
            # La carpeta també: qui desa de manera atòmica hi posa un fitxer nou.
            self._vigilant.addPaths([str(e.cami.parent)] + ([str(e.cami)] if e.cami.exists() else []))
