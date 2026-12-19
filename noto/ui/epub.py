"""Un llibre EPUB al panell de consulta (`01 - Format.md`, §19).

És la vista de lectura (`lectura.py`) amb l'HTML que en fa el nucli (`noto.nucli.epub`): la
mateixa lletra, columna, interlineat i colors, la mateixa cerca (`text_cru`,
`posa_coincidencies`) i el mateix encaix de les imatges, que es llegeixen del zip. Només
de lectura. On s'és es diu amb la posició del caràcter de dalt de tot, que no canvia amb
l'amplada del panell ni amb la lletra.

Els enllaços interns (`#d3-nota1`, les àncores que posa el nucli) hi porten i ho diuen
(`salt`, perquè el panell en guardi l'historial); els de fora es demanen (`enllac_de_fora`).

Les imatges de la xarxa d'una pàgina HTML les dona `resol_xarxa` (la finestra, només amb les
imatges visibles, P11): les que no hi són (encara) no es posen, i quan arriben el panell
torna a pintar la pàgina (`repinta`).
"""

from __future__ import annotations

import re

from PySide6.QtCore import QPoint, QTimer, QUrl, Signal
from PySide6.QtGui import QImage, QTextCursor, QTextDocument

from ..nucli.epub import ESQUEMA_IMATGE, Entrada, Llibre, es_de_la_xarxa
from ..nucli.seccions import normalitza
from .lectura import VistaLectura


# Una imatge a l'HTML del nucli, sola en un paràgraf (llavors se'n treu tot) o enmig del text.
_RE_IMATGE = re.compile(rf'<p><img src="{ESQUEMA_IMATGE}:(\d+)"[^>]*/></p>|<img src="{ESQUEMA_IMATGE}:(\d+)"[^>]*/>')


class VistaEpub(VistaLectura):
    ESQUEMA_IMATGES = ESQUEMA_IMATGE
    salt = Signal(int)  # s'anirà a un altre lloc del llibre (un enllaç): d'on es ve

    def __init__(self, parent=None):
        super().__init__(parent)
        self.llibre: Llibre | None = None
        self._pendent: int | None = None  # on s'ha d'anar quan la vista tingui mida
        self._ancores: dict[str, int] | None = None  # àncora: posició (es calcula quan cal)
        self.accio_cita = None  # *Cita a la nota*, al botó dret amb text seleccionat (la posa la finestra)
        # Adreça → la imatge llegida de la xarxa (amb `dades`) o None si no hi és (es demana).
        self.resol_xarxa = None
        self._de_la_xarxa: dict[int, bytes] = {}  # les imatges de la xarxa que es pinten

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

    def repinta(self) -> None:
        """Torna a pintar el llibre on s'és (ha arribat una imatge de la xarxa, o s'amaguen)."""
        if self.llibre is not None:
            self.posa_llibre(self.llibre, conserva_posicio=True)

    def imatges_de_la_xarxa(self) -> set[str]:
        """Les adreces de les imatges de la xarxa de la pàgina."""
        if self.llibre is None or not self.llibre.es_pagina:
            return set()
        return {s for s in self.llibre.imatges if es_de_la_xarxa(s)}

    def _omple(self, doc: QTextDocument) -> None:
        text = self.llibre.html if self.llibre is not None else ""
        self._de_la_xarxa = {}
        if self.imatges_de_la_xarxa():
            text = _RE_IMATGE.sub(self._imatge_de_la_xarxa, text)
        doc.setHtml(text)

    def _imatge_de_la_xarxa(self, m: re.Match) -> str:
        i = int(m.group(1) or m.group(2))
        src = self.llibre.imatges[i]
        if not es_de_la_xarxa(src):
            return m.group(0)
        trobada = self.resol_xarxa(src) if self.resol_xarxa is not None else None
        if trobada is None:
            return ""
        self._de_la_xarxa[i] = trobada.dades
        return m.group(0)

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
        cru = self._de_la_xarxa.get(dades[0]) or self.llibre.imatge(dades[0])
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
