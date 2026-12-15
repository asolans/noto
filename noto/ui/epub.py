"""Un llibre EPUB al panell de consulta (`01 - Format.md`, §19).

És la vista de lectura (`lectura.py`) amb l'HTML que en fa el nucli (`noto.nucli.epub`): la
mateixa lletra, columna, interlineat i colors, la mateixa cerca (`text_cru`,
`posa_coincidencies`) i el mateix encaix de les imatges, que es llegeixen del zip. Només
de lectura. On s'és es diu amb la posició del caràcter de dalt de tot, que no canvia amb
l'amplada del panell ni amb la lletra.

Els enllaços interns (`#d3-nota1`, les àncores que posa el nucli) hi porten i ho diuen
(`salt`, perquè el panell en guardi l'historial); els de fora es demanen (`enllac_de_fora`).
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QTimer, QUrl, Signal
from PySide6.QtGui import QImage, QTextCursor, QTextDocument

from ..nucli.epub import ESQUEMA_IMATGE, Entrada, Llibre
from ..nucli.seccions import normalitza
from .lectura import VistaLectura


class VistaEpub(VistaLectura):
    ESQUEMA_IMATGES = ESQUEMA_IMATGE
    salt = Signal(int)  # s'anirà a un altre lloc del llibre (un enllaç): d'on es ve
    enllac_de_fora = Signal(str)  # un enllaç `http:`, `https:` o `mailto:`

    def __init__(self, parent=None):
        super().__init__(parent)
        self.llibre: Llibre | None = None
        self._pendent: int | None = None  # on s'ha d'anar quan la vista tingui mida
        self._ancores: dict[str, int] | None = None  # àncora: posició (es calcula quan cal)
        self.accio_cita = None  # *Cita a la nota*, al botó dret amb text seleccionat (la posa la finestra)

    def menu_contextual(self, pos):
        menu = super().menu_contextual(pos)
        if self.accio_cita is not None and self.textCursor().hasSelection():
            menu.addSeparator()
            menu.addAction(self.accio_cita)
        return menu

    def text_seleccionat(self) -> str:
        """La selecció, amb els paràgrafs separats per una línia buida (com les vol `cita`)."""
        return self.textCursor().selectedText().replace("\u2029", "\n\n").replace("\u2028", "\n")

    def posa_llibre(self, llibre: Llibre | None, conserva_posicio: bool = False) -> None:
        on = self.posicio() if conserva_posicio and self.llibre is not None else 0
        self.llibre = llibre
        self._pendent = None
        self._ancores = None
        self._pinta()
        self.situa(on)

    def _omple(self, doc: QTextDocument) -> None:
        doc.setHtml(self.llibre.html if self.llibre is not None else "")

    # -- imatges, del zip

    def _imatge(self, nom: QUrl):
        try:
            i = int(nom.path())
        except ValueError:
            return None
        return (i, None) if self.llibre is not None and 0 <= i < len(self.llibre.imatges) else None

    def _llegeix_imatge(self, nom: QUrl) -> QImage | None:
        dades = self._imatge(nom)
        if dades is None:
            return None
        cru = self.llibre.imatge(dades[0])
        return QImage.fromData(cru) if cru else None

    def _hi_ha_imatges(self) -> bool:
        return self.llibre is not None and bool(self.llibre.imatges)

    # -- on s'és

    def posicio(self) -> int:
        """El caràcter de dalt de tot de la vista."""
        if self._pendent is not None:
            return self._pendent
        return self.cursorForPosition(QPoint(0, 0)).position()

    def situa(self, posicio: int) -> None:
        """Posa a dalt la línia del caràcter `posicio`. Si la vista encara no es veu (no té la
        mida de debò), quan es vegi."""
        doc = self.document()
        posicio = max(0, min(int(posicio), doc.characterCount() - 1))
        if not self.isVisible():
            self._pendent = posicio
            return
        self._pendent = None
        cursor = QTextCursor(doc)
        cursor.setPosition(posicio)
        self.setTextCursor(cursor)
        bloc = doc.findBlock(posicio)
        y = doc.documentLayout().blockBoundingRect(bloc).top()
        linia = bloc.layout().lineForTextPosition(posicio - bloc.position()) if bloc.layout() else None
        if linia is not None and linia.isValid():
            y += linia.y()
        self.verticalScrollBar().setValue(int(y))

    # -- àncores: enllaços, índex

    def ancores(self) -> dict[str, int]:
        """On és cada àncora del document (la primera, si se'n repeteix alguna)."""
        if self._ancores is None:
            self._ancores = {}
            bloc = self.document().firstBlock()
            while bloc.isValid():
                it = bloc.begin()
                while not it.atEnd():
                    fragment = it.fragment()
                    for nom in fragment.charFormat().anchorNames():
                        self._ancores.setdefault(nom, fragment.position())
                    it += 1
                bloc = bloc.next()
        return self._ancores

    def on_es(self, ancora: str) -> int | None:
        """On és l'àncora; si no hi és (un `id` sense text després), el principi del seu document."""
        ancores = self.ancores()
        return ancores.get(ancora, ancores.get(ancora.split("-", 1)[0]))

    def ves_a_ancora(self, ancora: str) -> bool:
        posicio = self.on_es(ancora)
        if posicio is None:
            return False
        self.situa(posicio)
        return True

    def _clic(self, url: QUrl) -> None:
        if self.llibre is None:
            return
        if url.scheme().lower() in ("http", "https", "mailto"):
            self.enllac_de_fora.emit(url.toString())
        elif not url.scheme() and not url.path() and url.fragment():
            if self.on_es(url.fragment()) is not None:
                self.salt.emit(self.posicio())
                self.ves_a_ancora(url.fragment())

    def entrada_a(self, posicio: int) -> Entrada | None:
        """L'entrada de l'índex on és `posicio`: la darrera que comença abans (o allà mateix)."""
        if self.llibre is None:
            return None
        trobada, on = None, -1
        for e in self.llibre.index:
            p = self.on_es(e.ancora)
            if p is not None and on <= p <= posicio:
                trobada, on = e, p
        return trobada

    def entrada_actual(self) -> Entrada | None:
        return self.entrada_a(self.posicio())

    def ves_a_titol(self, titol: str) -> bool:
        """A l'entrada de l'índex que es diu `titol` (com una secció d'Obsidian, sense
        majúscules ni els caràcters que els enllaços no porten)."""
        cercat = normalitza(titol)
        entrada = next((e for e in (self.llibre.index if self.llibre else []) if normalitza(e.titol) == cercat), None)
        return entrada is not None and self.ves_a_ancora(entrada.ancora)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._pendent is not None:
            pendent = self._pendent
            QTimer.singleShot(0, lambda: self._pendent == pendent and self.situa(pendent))

    def resizeEvent(self, event) -> None:
        # Amb una altra amplada, el text es torna a partir: es conserva el caràcter de dalt.
        on = self.posicio() if self.llibre is not None and self.isVisible() \
            and event.oldSize().width() != event.size().width() else None
        super().resizeEvent(event)
        if on is not None:
            self.situa(on)
