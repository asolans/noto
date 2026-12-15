"""Un llibre EPUB al panell de consulta (`01 - Format.md`, §19).

És la vista de lectura (`lectura.py`) amb l'HTML que en fa el nucli (`noto.nucli.epub`): la
mateixa lletra, columna, interlineat i colors, la mateixa cerca (`text_cru`,
`posa_coincidencies`) i el mateix encaix de les imatges, que es llegeixen del zip. Només
de lectura. On s'és es diu amb la posició del caràcter de dalt de tot, que no canvia amb
l'amplada del panell ni amb la lletra.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QTimer, QUrl
from PySide6.QtGui import QImage, QTextCursor, QTextDocument

from ..nucli.epub import ESQUEMA_IMATGE, Llibre
from .lectura import VistaLectura


class VistaEpub(VistaLectura):
    ESQUEMA_IMATGES = ESQUEMA_IMATGE

    def __init__(self, parent=None):
        super().__init__(parent)
        self.llibre: Llibre | None = None
        self._pendent: int | None = None  # on s'ha d'anar quan la vista tingui mida

    def posa_llibre(self, llibre: Llibre | None, conserva_posicio: bool = False) -> None:
        on = self.posicio() if conserva_posicio and self.llibre is not None else 0
        self.llibre = llibre
        self._pendent = None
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
