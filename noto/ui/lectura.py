"""Vista de lectura del panell de consulta: el document formatat, com es llegirà (§24).

El text el prepara el nucli (`noto.nucli.lectura`) i Qt el converteix (`setMarkdown`):
cap dependència nova. Només de lectura. Fa servir la lletra, la columna i els colors de
l'editor (la paleta), i es torna a pintar si canvia el tema.
"""

from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QEvent, Qt, QUrl, Signal
from PySide6.QtGui import (QAction, QFont, QFontMetricsF, QGuiApplication, QImage, QImageReader, QPalette,
                           QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat, QTextOption)
from PySide6.QtWidgets import QMenu, QTextBrowser, QTextEdit, QWidget

from ..i18n import _
from ..nucli import imatges as nucli_imatges
from ..nucli.format import es_adreca, sense_signes_finals
from ..nucli.lectura import ESQUEMA, ESQUEMA_IMATGE, Lectura
from ..nucli.seccions import normalitza
from ..nucli.tasques_lectura import ESQUEMA_TASCA
from .editor import MOSTRA_PROSA, _barreja, _lector
from .un_cop import executa

INTERLINIAT = 135  # %: més aire que l'editor, per llegir
ALCADA_IMATGES = 0.6  # una imatge, com a molt, aquesta part de l'alçada del panell (§6 bis)
MARGE = 16  # píxels al voltant del text, perquè no toqui la vora del panell
MOSTRA_SAGNAT = "000. "  # el sagnat de les llistes hi ha de cabre: Qt hi pinta el número a dins


class VistaLectura(QTextBrowser):
    enllac_seguit = Signal(object, bool)  # l'`Enllac`; True amb Ctrl (a l'editor)
    tasca_seguida = Signal(object)  # l'`Entrada` d'una tasca d'un bloc ```tasks (§34)
    idea_demanada = Signal()  # «Crea una idea…» del botó dret
    enllac_de_fora = Signal(str)  # un enllaç `http:`, `https:`, `ftp:` o `mailto:`, per al navegador
    ESQUEMA_IMATGES = ESQUEMA_IMATGE  # les imatges que llegeix i encaixa la vista

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        # Entre paraules i, si una (un camí, un URL) no hi cap, on calgui: cap barra horitzontal.
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.anchorClicked.connect(self._clic)
        self.columna = 0  # caràcters; 0: tota l'amplada
        self._lectura: Lectura | None = None
        self._posant_marges = False
        self.document().setDocumentMargin(MARGE)
        self.accio_obre_editor: QAction | None = None  # el document, a l'editor (al botó dret)
        self.accio_exporta: QAction | None = None  # exportar el document (al botó dret)
        self.accio_idea: QAction | None = None  # *Idea nova…*: si es pot fer (la posa la finestra)
        # El submenú *Cerca a Internet* amb la selecció (§23): el posa la finestra.
        self.menu_cerca: Callable[[str, QWidget], QMenu | None] | None = None
        # Les accions del botó dret sobre una tasca d'un bloc ```tasks (§34): les posa la finestra.
        self.omple_menu_tasca: Callable[[QMenu, object], None] | None = None
        self._naturals: dict[str, tuple[int, int]] = {}  # la mida de cada imatge llegida
        self._amplada_imatges = (0, 0)  # el lloc amb què s'han encaixat

    def keyPressEvent(self, event) -> None:
        # Inici i Fi, amb Ctrl o sense: el principi o el final (com al visor de PDF).
        if event.key() in (Qt.Key.Key_Home, Qt.Key.Key_End) and not event.modifiers() & ~(
                Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.KeypadModifier):
            barra = self.verticalScrollBar()
            barra.setValue(barra.minimum() if event.key() == Qt.Key.Key_Home else barra.maximum())
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event) -> None:
        executa(self.menu_contextual(event.pos()), event.globalPos())

    def menu_contextual(self, pos) -> QMenu:
        """El de Qt (copiar, seleccionar-ho tot) i, si es pot, obrir l'enllaç de fora on s'ha
        fet clic amb el navegador, obrir el document a l'editor i exportar-lo."""
        tasca = self.tasca_a(pos)
        if tasca is not None and self.omple_menu_tasca is not None:
            menu = QMenu(self)
            self.omple_menu_tasca(menu, tasca)
            return menu
        menu = self.createStandardContextMenu(pos)
        url = self.url_a(pos)
        if url is not None:
            primera = menu.actions()[0] if menu.actions() else None
            obre = QAction(_("&Obre l'enllaç al navegador"), menu)
            obre.triggered.connect(lambda: self.enllac_de_fora.emit(url))
            menu.insertAction(primera, obre)
            if primera is not None:
                menu.insertSeparator(primera)
        if self.accio_idea is not None and self.accio_idea.isEnabled():
            menu.addSeparator()
            text = _("Crea una &idea amb aquest text…") if self.textCursor().hasSelection() else _("Crea una &idea…")
            menu.addAction(text, self.idea_demanada.emit)
        if self.textCursor().hasSelection() and self.menu_cerca is not None:
            cerca = self.menu_cerca(self.textCursor().selectedText().replace("\u2029", "\n"), menu)
            if cerca is not None:
                menu.addSeparator()
                menu.addMenu(cerca)
        sencer = [a for a in (self.accio_obre_editor, self.accio_exporta)
                  if a is not None and a.isEnabled() and a.isVisible()]
        if sencer:
            menu.addSeparator()
            menu.addActions(sencer)
        return menu

    def text_seleccionat(self) -> str:
        """La selecció, amb els paràgrafs separats per una línia buida (com les vol `cita`)."""
        return self.textCursor().selectedText().replace("\u2029", "\n\n").replace("\u2028", "\n")

    def seccio_a(self, posicio: int) -> str:
        """El text del títol sota el qual és `posicio`, o buit."""
        bloc = self.document().findBlock(posicio)
        while bloc.isValid():
            if bloc.blockFormat().headingLevel():
                return " ".join(bloc.text().split())
            bloc = bloc.previous()
        return ""

    # -- contingut

    def posa(self, lectura: Lectura | None, conserva_posicio: bool = False) -> None:
        barra = self.verticalScrollBar()
        valor = barra.value() if conserva_posicio else 0
        self._lectura = lectura
        self._pinta()
        barra.setValue(valor)

    def posa_tasques(self, nova: Lectura) -> bool:
        """Si `nova` es veu igual que el que hi ha, en pren les tasques (on són pot haver canviat)
        sense tornar a pintar res, i torna True."""
        if self._lectura is None or nova.text != self._lectura.text or nova.imatges != self._lectura.imatges:
            return False
        self._lectura = nova
        return True

    def text_markdown(self) -> str:
        return self._lectura.text if self._lectura is not None else ""

    def _pinta(self) -> None:
        doc = self.document()
        doc.setUndoRedoEnabled(False)  # només es llegeix: cap pas de desfer que s'acumuli
        self._naturals = {}
        self._omple(doc)
        self._enllaca_imatges(doc)
        doc.setDocumentMargin(MARGE)
        self._ajusta_sagnat()
        cursor = QTextCursor(doc)
        cursor.select(QTextCursor.SelectionType.Document)
        f = QTextBlockFormat()
        f.setLineHeight(INTERLINIAT, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        # Els blocs de codi i el `<pre>` també es parteixen: Qt no els partiria mai, i una línia
        # llarga obligaria a llegir amb la barra horitzontal.
        f.setNonBreakableLines(False)
        cursor.mergeBlockFormat(f)
        self._amplada_imatges = (0, 0)
        self._ajusta_imatges()

    def _enllaca_imatges(self, doc: QTextDocument) -> None:
        """Torna l'enllaç a les imatges que són tot el text d'un enllaç (`[![](…)](destí)`):
        Qt el perd en llegir el Markdown. Així un clic o el botó dret hi porten."""
        enllacos = self._lectura.enllacos_imatges if self._lectura is not None else {}
        if not enllacos:
            return
        canvis = []
        bloc = doc.firstBlock()
        while bloc.isValid():
            it = bloc.begin()
            while not it.atEnd():
                fragment = it.fragment()
                it += 1
                nom = fragment.charFormat().toImageFormat().name() if fragment.charFormat().isImageFormat() else ""
                if nom.startswith(self.ESQUEMA_IMATGES + ":"):
                    try:
                        desti = enllacos.get(int(nom.split(":", 1)[1]))
                    except ValueError:
                        desti = None
                    if desti is not None:
                        canvis.append((fragment.position(), fragment.length(), desti))
            bloc = bloc.next()
        cursor = QTextCursor(doc)
        for posicio, llargada, desti in canvis:
            cursor.setPosition(posicio)
            cursor.setPosition(posicio + llargada, QTextCursor.MoveMode.KeepAnchor)
            f = QTextCharFormat()
            f.setAnchor(True)
            f.setAnchorHref(desti)
            cursor.mergeCharFormat(f)

    def _omple(self, doc: QTextDocument) -> None:
        doc.setMarkdown(self._lectura.text if self._lectura is not None else "")

    # -- imatges (§24): Qt les demana a `loadResource`; la mida, com a l'editor (§6 bis)

    def loadResource(self, tipus: int, nom: QUrl):
        if nom.scheme() != self.ESQUEMA_IMATGES:
            return super().loadResource(tipus, nom)
        imatge = self._llegeix_imatge(nom)
        if imatge is None or imatge.isNull():
            return None
        self._naturals[nom.toString()] = (imatge.width(), imatge.height())
        return imatge

    def _llegeix_imatge(self, nom: QUrl) -> QImage | None:
        dades = self._imatge(nom)
        return _lector(dades[0]).read() if dades is not None else None  # un fitxer o de la xarxa

    def _imatge(self, nom: QUrl) -> tuple[object, str | None] | None:
        """D'on es llegeix la imatge `nom` i la mida demanada, o None si no n'hi ha."""
        try:
            return self._lectura.imatges[int(nom.path())] if self._lectura is not None else None
        except (ValueError, IndexError):
            return None

    def _hi_ha_imatges(self) -> bool:
        return self._lectura is not None and bool(self._lectura.imatges)

    def _ajusta_imatges(self) -> None:
        """Encaixa cada imatge a la columna i a l'alçada del panell (es torna a fer si canvien)."""
        if not self._hi_ha_imatges():
            return
        lloc = (max(1, self.viewport().width() - 2 * MARGE), max(1, int(self.viewport().height() * ALCADA_IMATGES)))
        if lloc == self._amplada_imatges:
            return
        self._amplada_imatges = lloc
        doc = self.document()
        canvis = []  # (posició, llargada, format nou)
        bloc = doc.firstBlock()
        while bloc.isValid():
            it = bloc.begin()
            while not it.atEnd():
                fragment = it.fragment()
                it += 1
                f = fragment.charFormat()
                if not f.isImageFormat():
                    continue
                imatge = f.toImageFormat()
                nom = imatge.name()
                if not nom.startswith(self.ESQUEMA_IMATGES + ":"):
                    continue
                if nom not in self._naturals:  # Qt encara no l'ha demanada
                    doc.resource(QTextDocument.ResourceType.ImageResource.value, QUrl(nom))
                natural = self._naturals.get(nom)
                dades = self._imatge(QUrl(nom))
                if natural is None or dades is None:
                    continue
                mida = nucli_imatges.encaixa(natural, nucli_imatges.mida_demanada(dades[1]), *lloc)
                if mida is None:
                    continue
                imatge.setWidth(mida[0])
                imatge.setHeight(mida[1])
                canvis.append((fragment.position(), fragment.length(), imatge))
            bloc = bloc.next()
        if not canvis:
            return
        # Tots els canvis en un sol pas: Qt maqueta un document llarg per parts, i si es toca
        # mentre ho fa (un canvi per imatge), pot donar la maqueta per acabada amb la resta de
        # blocs sense línies (el llibre, en blanc a partir d'un punt).
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        try:
            for posicio, llargada, imatge in canvis:
                cursor.setPosition(posicio)
                cursor.setPosition(posicio + llargada, QTextCursor.MoveMode.KeepAnchor)
                cursor.setCharFormat(imatge)
        finally:
            cursor.endEditBlock()

    def url_a(self, pos) -> str | None:
        """L'adreça de fora de l'enllaç que hi ha a `pos` (coordenades del giny), o None."""
        url = self.anchorAt(pos)
        return sense_signes_finals(url) if url and es_adreca(url) else None

    def tasca_a(self, pos):
        """L'`Entrada` de la tasca d'un bloc ```tasks que hi ha a `pos`, o None."""
        return self._tasca_de(QUrl(self.anchorAt(pos)))

    def _tasca_de(self, url: QUrl):
        if url.scheme() != ESQUEMA_TASCA or self._lectura is None:
            return None
        try:
            return self._lectura.tasques[int(url.path())]
        except (ValueError, IndexError):
            return None

    def _clic(self, url: QUrl) -> None:
        if es_adreca(url.toString()):  # de fora: amb el navegador
            self.enllac_de_fora.emit(sense_signes_finals(url.toString()))
            return
        if (tasca := self._tasca_de(url)) is not None:
            self.tasca_seguida.emit(tasca)
            return
        if url.scheme() != ESQUEMA or self._lectura is None:
            return
        try:
            enllac = self._lectura.enllacos[int(url.path())]
        except (ValueError, IndexError):
            return
        ctrl = bool(QGuiApplication.keyboardModifiers() & Qt.KeyboardModifier.ControlModifier)
        self.enllac_seguit.emit(enllac, ctrl)

    def ves_a_seccio(self, seccio: str) -> bool:
        """Posa a dalt la capçalera `seccio` (la darrera part de `A#B`). Els blocs (`^id`) no
        es veuen a la lectura: False."""
        if seccio.startswith("^"):
            return False
        cercat = normalitza(seccio.split("#")[-1])
        bloc = self.document().firstBlock()
        while bloc.isValid():
            if bloc.blockFormat().headingLevel() > 0 and normalitza(bloc.text()) == cercat:
                cursor = QTextCursor(bloc)
                self.setTextCursor(cursor)
                y = self.document().documentLayout().blockBoundingRect(bloc).top()
                self.verticalScrollBar().setValue(int(y))
                return True
            bloc = bloc.next()
        return False

    # -- cerca (Ctrl+F amb el teclat a la lectura: `BarraCerca` hi cerca com a l'editor)

    def text_cru(self) -> str:
        """El text que es veu, amb les mateixes posicions que el document (§24)."""
        return self.document().toRawText().replace("\u2029", "\n")

    def posa_coincidencies(self, rangs: list[tuple[int, int]], actual: int | None = None) -> None:
        """Ressalta les coincidències, com `Editor.posa_coincidencies`: totes amb un fons
        suau i la de l'índex `actual`, amb el color de selecció. Un document del panell és
        prou petit per pintar-les totes."""
        pal = self.palette()
        marca = pal.color(QPalette.ColorRole.Highlight)
        suau = _barreja(marca, pal.color(QPalette.ColorRole.Base), 0.7)
        fi = self.document().characterCount() - 1
        seleccions = []
        for i, (a, b) in enumerate(rangs):
            s = QTextEdit.ExtraSelection()
            if i == actual:
                s.format.setBackground(marca)
                s.format.setForeground(pal.color(QPalette.ColorRole.HighlightedText))
            else:
                s.format.setBackground(suau)
            s.cursor = QTextCursor(self.document())
            s.cursor.setPosition(min(a, fi))
            s.cursor.setPosition(min(b, fi), QTextCursor.MoveMode.KeepAnchor)
            seleccions.append(s)
        self.setExtraSelections(seleccions)

    # -- lletra i columna, com l'editor

    def posa_font(self, font: QFont) -> None:
        self.setFont(font)
        self.document().setDefaultFont(font)
        self._ajusta_sagnat()
        self._ajusta_marges()

    def _ajusta_sagnat(self) -> None:
        """L'amplada d'un nivell de sagnat (llistes, cites) segons la lletra: amb els 40 píxels
        de Qt, una lletra gran tallava els números de les llistes per l'esquerra."""
        mides = QFontMetricsF(self.document().defaultFont())
        self.document().setIndentWidth(max(40.0, math.ceil(mides.horizontalAdvance(MOSTRA_SAGNAT))))

    def posa_columna(self, caracters: int) -> None:
        self.columna = caracters
        self._ajusta_marges()

    def _ajusta_marges(self) -> None:
        if self._posant_marges:
            return
        marge = 0
        if self.columna > 0:
            mides = QFontMetricsF(self.font())
            text = math.ceil(mides.horizontalAdvance(MOSTRA_PROSA) / len(MOSTRA_PROSA) * self.columna)
            text += 2 * math.ceil(self.document().documentMargin())
            marge = max(0, (self.width() - self.verticalScrollBar().sizeHint().width() - text) // 2)
        if self.viewportMargins().left() == marge:
            return
        self._posant_marges = True
        try:
            self.setViewportMargins(marge, 0, marge, 0)
        finally:
            self._posant_marges = False

    def resizeEvent(self, event) -> None:
        self._ajusta_marges()
        super().resizeEvent(event)
        self._ajusta_imatges()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            # El color dels enllaços es posa en convertir el Markdown: es torna a fer.
            if self._lectura is not None:
                self.posa(self._lectura, conserva_posicio=True)
