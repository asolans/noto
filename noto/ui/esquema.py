"""L'esquema del document obert (Ctrl+Alt+O), un panell del lateral dret (§31).

Els títols del document de l'editor (un capítol, una fitxa o una nota del vault), niats, amb
les paraules de cada secció (amb les subseccions). Segueix el cursor: la secció on és queda
marcada. Un clic porta l'editor al títol sense treure el teclat de la llista (es pot recórrer
amb les fletxes); el doble clic o Retorn hi van. Es pot filtrar i plegar o desplegar tot.
Alt+↑/↓ mouen la secció triada (amb les subseccions) per sobre o per sota de la germana, a
l'editor, en un sol pas de desfer. El nucli és `noto.nucli.esquema`.
"""

from __future__ import annotations

import unicodedata
from typing import Callable

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QTreeWidgetItemIterator,
    QVBoxLayout,
    QWidget,
)

from .estil_panell import vesteix
from ..i18n import _, ngettext
from ..nucli import esquema as es


def _plega(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


ROL = Qt.ItemDataRole.UserRole  # l'índex del títol a l'esquema
ESPERA_FILTRE_MS = 120

# Font: () -> (títol del document, Esquema) o None si no hi ha cap document.
Font = Callable[[], "tuple[str, es.Esquema] | None"]


def buida(llista: QTreeWidget) -> None:
    """Treu tots els elements, com `clear()`. Amb PySide6 6.12, `clear()` d'un arbre amb
    fills petava (segfault a `~QTreeWidgetItem`) en refer-lo després de moure una secció; treure
    les files pel model no passa pel codi de PySide que ho fa. També és molt més ràpid: amb
    10.000 files desplegades, `clear()` tarda 1,7 s, i això, 0,01."""
    # Sense senyals: en treure les files d'una en una, la selecció aniria saltant a la següent.
    abans = llista.blockSignals(True)
    llista.model().removeRows(0, llista.topLevelItemCount())
    llista.blockSignals(abans)


def buida_item(item: QTreeWidgetItem) -> None:
    """Treu i elimina els fills d'`item`, que ha de ser en un arbre. `takeChildren()` i
    `takeChild()` no els eliminen mai amb PySide, encara que no se'n guardi cap (`01 - Format.md`,
    §32 bis): uns 10 KB a cada recompte. Tampoc no es fa amb `clear()` (vegeu `buida`)."""
    arbre = item.treeWidget()
    arbre.model().removeRows(0, item.childCount(), arbre.indexFromItem(item))


def _paraules(n: int) -> str:
    return f"{n:,}".replace(",", ".")


class PanellEsquema(QWidget):
    ves = Signal(int, bool)  # la línia del títol, i si el teclat ha d'anar a l'editor
    tanca = Signal()  # Esc: el teclat torna a l'editor
    mou = Signal(int, int)  # l'índex del títol i la direcció (-1 amunt, 1 avall): Alt+↑/↓

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_esquema: Font | None = None
        self.esquema = es.Esquema()
        self._clau = None  # el que es veu ara, per no refer la llista si no ha canviat
        self._plegats: set[tuple[int, str]] = set()  # (nivell, text) dels títols plegats a mà

        self.titol = QLabel(_("Esquema"))
        self.titol.setWordWrap(True)
        self.b_desplega = QToolButton(text="⊞", autoRaise=True, toolTip=_("Desplega-ho tot"))
        self.b_desplega.clicked.connect(self.desplega_tot)
        self.b_plega = QToolButton(text="⊟", autoRaise=True, toolTip=_("Plega-ho tot"))
        self.b_plega.clicked.connect(self.plega_tot)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(self.titol, 1)
        capcalera.addWidget(self.b_desplega)
        capcalera.addWidget(self.b_plega)

        self.filtre = QLineEdit(placeholderText=_("Filtra els títols"))
        self.filtre.setClearButtonEnabled(True)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setColumnCount(2)
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.header().setStretchLastSection(False)
        self.llista.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.llista.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.llista.itemClicked.connect(lambda item, _c: self._ves(item, focus=False))
        self.llista.itemActivated.connect(lambda item, _c: self._ves(item, focus=True))
        self.llista.itemCollapsed.connect(lambda item: self._plegats.add(self._id(item)))
        self.llista.itemExpanded.connect(lambda item: self._plegats.discard(self._id(item)))

        capsa = QVBoxLayout(self)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.filtre)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)
        vesteix(self, self.titol, self.resum)

        self._t_filtre = QTimer(self, singleShot=True, interval=ESPERA_FILTRE_MS)
        self._t_filtre.timeout.connect(self.aplica_filtre)
        self.filtre.textChanged.connect(self._t_filtre.start)
        self.filtre.installEventFilter(self)
        self.llista.installEventFilter(self)
        self._navegant = False
        self.llista.currentItemChanged.connect(self._actual_canviat)

    # -- dades

    def _id(self, item: QTreeWidgetItem) -> tuple[int, str]:
        t = self.esquema.titols[item.data(0, ROL)]
        return t.nivell, t.text

    def oblida(self) -> None:
        self.esquema = es.Esquema()
        self._clau = None
        self._plegats.clear()
        buida(self.llista)
        self.resum.clear()
        self.titol.setText(_("Esquema"))

    def refes(self) -> None:
        """Torna a llegir l'esquema del document obert; la llista només es refà si ha canviat."""
        dades = self.font_esquema() if self.font_esquema else None
        if dades is None:
            self.oblida()
            return
        nom, esquema = dades
        clau = (nom, [(t.nivell, t.text, t.paraules) for t in esquema.titols], esquema.abans)
        if nom != (self._clau or ("",))[0]:
            self._plegats.clear()  # un altre document
        self.esquema = esquema
        if clau == self._clau:
            return  # els mateixos títols (potser en altres línies: `esquema` ja és el nou)
        self._clau = clau
        self.titol.setText(_("Esquema de «{}»").format(nom))
        self.llista.blockSignals(True)
        buida(self.llista)
        pila: list[tuple[int, QTreeWidgetItem]] = []
        for i, t in enumerate(esquema.titols):
            item = QTreeWidgetItem([t.text or "—", _paraules(t.paraules)])
            item.setData(0, ROL, i)
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            consell = "#" * t.nivell + " " + t.text + "\n" + ngettext(
                "{} paraula", "{} paraules", t.paraules).format(_paraules(t.paraules))
            item.setToolTip(0, consell)
            item.setToolTip(1, consell)
            while pila and pila[-1][0] >= t.nivell:
                pila.pop()
            if pila:
                pila[-1][1].addChild(item)
            else:
                self.llista.addTopLevelItem(item)
            pila.append((t.nivell, item))
        it = QTreeWidgetItemIterator(self.llista)
        while it.value():
            item = it.value()
            item.setExpanded(self._id(item) not in self._plegats)
            it += 1
        self.llista.blockSignals(False)
        total = esquema.total
        self.resum.setText(
            ngettext("{} títol", "{} títols", len(esquema.titols)).format(len(esquema.titols)) + " · "
            + ngettext("{} paraula", "{} paraules", total).format(_paraules(total))
            if esquema.titols else _("El document no té cap títol."))
        self.aplica_filtre()

    def item_de(self, index: int) -> QTreeWidgetItem | None:
        it = QTreeWidgetItemIterator(self.llista)
        while it.value():
            if it.value().data(0, ROL) == index:
                return it.value()
            it += 1
        return None

    def marca_linia(self, linia: int) -> None:
        """Marca la secció on és el cursor (sense moure l'editor)."""
        i = self.esquema.on_es(linia)
        item = self.item_de(i) if i is not None else None
        self.llista.blockSignals(True)
        if item is None:
            self.llista.setCurrentItem(None)
            self.llista.clearSelection()
        elif self.llista.currentItem() is not item:
            self.llista.setCurrentItem(item)
            self.llista.scrollToItem(item)
        self.llista.blockSignals(False)

    # -- plegar i filtrar

    def plega_tot(self) -> None:
        self.llista.collapseAll()

    def desplega_tot(self) -> None:
        self.llista.expandAll()

    def aplica_filtre(self) -> None:
        """Amaga els títols que no contenen el filtre (sense majúscules ni accents), llevat dels
        que en tenen algun a dins. Mentre es filtra, tot desplegat."""
        self._t_filtre.stop()
        q = _plega(self.filtre.text().strip())

        def mira(item: QTreeWidgetItem) -> bool:
            fills = [mira(item.child(i)) for i in range(item.childCount())]
            visible = not q or q in _plega(item.text(0)) or any(fills)
            item.setHidden(not visible)
            if q and any(fills):
                item.setExpanded(True)
            return visible

        self.llista.blockSignals(True)
        for i in range(self.llista.topLevelItemCount()):
            mira(self.llista.topLevelItem(i))
        self.llista.blockSignals(False)

    # -- navegació

    def _ves(self, item: QTreeWidgetItem | None, focus: bool) -> None:
        if item is None:
            return
        i = item.data(0, ROL)
        if i is None or i >= len(self.esquema.titols):
            return
        self.ves.emit(self.esquema.titols[i].linia, focus)

    def _actual_canviat(self, actual, _abans) -> None:
        if self._navegant and actual is not None:
            self._ves(actual, focus=False)

    def comenca(self) -> None:
        self.refes()
        self.llista.setFocus()

    def _es_moure(self, event) -> int:
        """-1 o 1 si la tecla és Alt+↑ o Alt+↓ (moure la secció), 0 si no."""
        if event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier != Qt.KeyboardModifier.AltModifier:
            return 0
        return {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1}.get(event.key(), 0)

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.llista and event.type() == QEvent.Type.ShortcutOverride and self._es_moure(event):
            event.accept()  # Alt+↑/↓ és aquí moure la secció, no el paràgraf de l'editor
            return True
        if event.type() == QEvent.Type.KeyPress:
            if objecte is self.llista and (direccio := self._es_moure(event)):
                item = self.llista.currentItem()
                if item is not None and item.data(0, ROL) is not None:
                    self.mou.emit(item.data(0, ROL), direccio)
                return True
            tecla = event.key()
            if tecla == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            if objecte is self.filtre:
                if tecla == Qt.Key.Key_Down and self.llista.topLevelItemCount():
                    self.llista.setFocus()
                    if self.llista.currentItem() is None:
                        self.llista.setCurrentItem(self._primer_visible())
                    return True
                if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    if self._t_filtre.isActive():
                        self.aplica_filtre()
                    self._ves(self._primer_visible(), focus=True)
                    return True
                return False
            if objecte is self.llista and tecla not in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._navegant = True
                try:
                    self.llista.keyPressEvent(event)
                finally:
                    self._navegant = False
                return True
        return super().eventFilter(objecte, event)

    def _primer_visible(self) -> QTreeWidgetItem | None:
        it = QTreeWidgetItemIterator(self.llista)
        while it.value():
            if not it.value().isHidden():
                return it.value()
            it += 1
        return None
