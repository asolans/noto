"""L'arbre del projecte: capítols, escenes i fitxes. Els capítols es reordenen arrossegant-los (P9)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_ESCENA = Qt.ItemDataRole.UserRole + 1
ROL_CONFLICTES = Qt.ItemDataRole.UserRole + 2
ROL_GRUP = Qt.ItemDataRole.UserRole + 3  # el nom del grup a l'element de capçalera
ROL_VAULT = Qt.ItemDataRole.UserRole + 4  # l'entrada del vault de recerca (`vault.Entrada`)
GRUP_MANUSCRIT = "\0manuscrit"



def nom_visible(grup: str) -> str:
    """El nom d'un grup a la interfície: la carpeta amb la primera lletra en majúscula
    (`personatges` → «Personatges»). La carpeta no canvia."""
    return grup[:1].upper() + grup[1:]


_BASE = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled


class ArbreProjecte(QTreeWidget):
    # el capítol arrossegat i la posició on ha de quedar, comptada sense ell
    capitol_mogut = Signal(object, int)
    menu_demanat = Signal(object)  # la posició global
    navegat = Signal(object)  # l'element nou, quan es canvia amb el teclat (↑ ↓ Re Pàg Av Pàg Inici Fi ← →)

    TECLES_NAVEGACIO = {
        Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown,
        Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_Left, Qt.Key.Key_Right,
    }

    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(True)
        self.invisibleRootItem().setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: self.menu_demanat.emit(self.viewport().mapToGlobal(pos)))

    def keyPressEvent(self, event) -> None:
        actual = self.currentItem()
        if (event.key() == Qt.Key.Key_Space and not event.modifiers()
                and actual is not None and actual.childCount()):
            actual.setExpanded(not actual.isExpanded())  # la barra espaiadora obre o tanca el node
            event.accept()
            return
        abans = self.currentItem()
        super().keyPressEvent(event)
        actual = self.currentItem()
        if event.key() in self.TECLES_NAVEGACIO and actual is not None and actual is not abans:
            self.navegat.emit(actual)

    # -- marques dels elements

    @staticmethod
    def marca_capitol(item: QTreeWidgetItem) -> None:
        item.setFlags(_BASE | Qt.ItemFlag.ItemIsDragEnabled)

    @staticmethod
    def marca_manuscrit(item: QTreeWidgetItem) -> None:
        item.setFlags(_BASE | Qt.ItemFlag.ItemIsDropEnabled)
        item.setData(0, ROL_GRUP, GRUP_MANUSCRIT)

    @staticmethod
    def marca_fix(item: QTreeWidgetItem) -> None:
        item.setFlags(_BASE)

    # -- arrossegar

    def manuscrit(self) -> QTreeWidgetItem | None:
        for i in range(self.topLevelItemCount()):
            if self.topLevelItem(i).data(0, ROL_GRUP) == GRUP_MANUSCRIT:
                return self.topLevelItem(i)
        return None

    def posicio_per_deixar(
        self, arrossegat: QTreeWidgetItem, desti: QTreeWidgetItem | None, indicador: QAbstractItemView.DropIndicatorPosition
    ) -> int | None:
        """On queda el capítol arrossegat (comptat sense ell), o `None` si no es pot deixar allà."""
        manuscrit = self.manuscrit()
        if manuscrit is None or arrossegat.parent() is not manuscrit or desti is None:
            return None
        P = QAbstractItemView.DropIndicatorPosition
        if desti is manuscrit:
            if indicador != P.OnItem:
                return None
            index = manuscrit.childCount()
        else:
            if desti.parent() is not manuscrit:  # una escena: compta com el seu capítol
                if desti.parent() is None or desti.parent().parent() is not manuscrit:
                    return None
                desti, indicador = desti.parent(), P.BelowItem
            index = manuscrit.indexOfChild(desti) + (0 if indicador == P.AboveItem else 1)
        origen = manuscrit.indexOfChild(arrossegat)
        return index - 1 if origen < index else index

    def dropEvent(self, event) -> None:
        arrossegat = self.currentItem()
        posicio = None
        if arrossegat is not None and event.source() is self:
            desti = self.itemAt(event.position().toPoint())
            posicio = self.posicio_per_deixar(arrossegat, desti, self.dropIndicatorPosition())
        # L'arbre no es toca aquí: el model mou el fitxer i l'arbre es torna a omplir.
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        if posicio is not None:
            self.capitol_mogut.emit(arrossegat.data(0, ROL_ELEMENT), posicio)
