"""L'arbre del projecte: capítols, escenes i fitxes. Els capítols es reordenen arrossegant-los (P9)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_ESCENA = Qt.ItemDataRole.UserRole + 1
ROL_CONFLICTES = Qt.ItemDataRole.UserRole + 2
ROL_GRUP = Qt.ItemDataRole.UserRole + 3  # el nom del grup a l'element de capçalera
GRUP_MANUSCRIT = "\0manuscrit"

_BASE = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled


class ArbreProjecte(QTreeWidget):
    # el capítol arrossegat i la posició on ha de quedar, comptada sense ell
    capitol_mogut = Signal(object, int)
    menu_demanat = Signal(object)  # la posició global

    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(True)
        self.invisibleRootItem().setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: self.menu_demanat.emit(self.viewport().mapToGlobal(pos)))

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
