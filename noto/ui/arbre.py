"""L'arbre del projecte: capítols, escenes i fitxes. Els capítols es reordenen arrossegant-los (P9),
i els fitxers i les carpetes del vault de recerca es mouen a una altra carpeta (§19). Un fitxer
del vault deixat a una nota del vault oberta a l'editor hi escriu l'enllaç (`MIME_VAULT`)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QStyledItemDelegate, QTreeWidget, QTreeWidgetItem

from ..nucli.vault import Entrada

ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_ESCENA = Qt.ItemDataRole.UserRole + 1
ROL_CONFLICTES = Qt.ItemDataRole.UserRole + 2
ROL_GRUP = Qt.ItemDataRole.UserRole + 3  # el nom del grup a l'element de capçalera
ROL_VAULT = Qt.ItemDataRole.UserRole + 4  # l'entrada del vault de recerca (`vault.Entrada`)
GRUP_MANUSCRIT = "\0manuscrit"
# El camí (UTF-8) del fitxer del vault que s'arrossega, perquè l'editor hi pugui escriure l'enllaç.
MIME_VAULT = "application/x-noto-fitxer-vault"



def nom_visible(grup: str) -> str:
    """El nom d'un grup a la interfície: la carpeta amb la primera lletra en majúscula
    (`personatges` → «Personatges»). La carpeta no canvia."""
    return grup[:1].upper() + grup[1:]


_BASE = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled


class DelegatEspaiat(QStyledItemDelegate):
    """Dona a cada fila un marge vertical proporcional a la lletra, perquè l'arbre no quedi
    tan atapeït. Amb un delegat i no amb un full d'estil, perquè no trepitgi el tema."""

    MARGE = 0.45  # fracció de l'alçada de la lletra, repartida a dalt i a baix

    def sizeHint(self, option, index):
        mida = super().sizeHint(option, index)
        mida.setHeight(mida.height() + round(option.fontMetrics.height() * self.MARGE))
        return mida


class ArbreProjecte(QTreeWidget):
    # el capítol arrossegat i la posició on ha de quedar, comptada sense ell
    capitol_mogut = Signal(object, int)
    # l'entrada del vault arrossegada (`vault.Entrada`) i la carpeta (`Path`) on s'ha deixat
    vault_mogut = Signal(object, object)
    menu_demanat = Signal(object)  # la posició global
    navegat = Signal(object)  # l'element nou, quan es canvia amb el teclat (↑ ↓ Re Pàg Av Pàg Inici Fi ← →)

    TECLES_NAVEGACIO = {
        Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown,
        Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_Left, Qt.Key.Key_Right,
    }

    def __init__(self):
        super().__init__()
        self.setItemDelegate(DelegatEspaiat(self))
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

    @staticmethod
    def marca_vault(item: QTreeWidgetItem, carpeta: bool, arrel: bool = False) -> None:
        """Una entrada del vault: s'arrossega (si no és l'arrel) i, si és una carpeta, s'hi deixa."""
        flags = _BASE | (Qt.ItemFlag.ItemIsDropEnabled if carpeta else Qt.ItemFlag.NoItemFlags)
        item.setFlags(flags if arrel else flags | Qt.ItemFlag.ItemIsDragEnabled)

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

    @staticmethod
    def _entrada(item: QTreeWidgetItem | None):
        entrada = item.data(0, ROL_VAULT) if item is not None else None
        return entrada if isinstance(entrada, Entrada) else None

    def carpeta_per_deixar(
        self, arrossegat: QTreeWidgetItem, desti: QTreeWidgetItem | None, indicador: QAbstractItemView.DropIndicatorPosition
    ) -> Path | None:
        """La carpeta del vault on va a parar l'entrada arrossegada, o `None` si no es pot deixar
        allà: fora del vault, a la carpeta on ja és, o una carpeta dins d'ella mateixa. Si ja hi
        ha un fitxer amb el mateix nom, ho mira qui la mou."""
        entrada = self._entrada(arrossegat)
        if entrada is None or arrossegat.parent() is None or desti is None:
            return None  # l'arrel del vault (el grup) no es mou
        P = QAbstractItemView.DropIndicatorPosition
        lloc = self._entrada(desti)
        if lloc is not None and lloc.carpeta and indicador == P.OnItem:
            carpeta = lloc.cami
        else:
            # Entre dues files, sobre un fitxer o sobre «(buit)»: la carpeta que els conté.
            pare = self._entrada(desti.parent())
            if pare is None:  # entre els grups, o dins d'un grup que no és el vault
                return None
            carpeta = pare.cami
        if carpeta == entrada.cami.parent:
            return None
        if entrada.carpeta and (carpeta == entrada.cami or carpeta.is_relative_to(entrada.cami)):
            return None
        return carpeta

    def mimeData(self, items):
        mime = super().mimeData(items)
        entrada = self._entrada(items[0]) if len(items) == 1 else None
        if mime is not None and entrada is not None and not entrada.carpeta:
            mime.setData(MIME_VAULT, str(entrada.cami).encode("utf-8"))
        return mime

    def _carpeta_del_drop(self, event) -> Path | None:
        arrossegat = self.currentItem()
        if arrossegat is None or event.source() is not self or self._entrada(arrossegat) is None:
            return None
        desti = self.itemAt(event.position().toPoint())
        return self.carpeta_per_deixar(arrossegat, desti, self.dropIndicatorPosition())

    def dragMoveEvent(self, event) -> None:
        super().dragMoveEvent(event)
        if self._entrada(self.currentItem()) is not None and self._carpeta_del_drop(event) is None:
            event.ignore()  # no s'hi pot deixar: el cursor ho diu

    def dropEvent(self, event) -> None:
        arrossegat = self.currentItem()
        posicio = carpeta = None
        if arrossegat is not None and event.source() is self:
            if self._entrada(arrossegat) is not None:
                carpeta = self._carpeta_del_drop(event)
            else:
                desti = self.itemAt(event.position().toPoint())
                posicio = self.posicio_per_deixar(arrossegat, desti, self.dropIndicatorPosition())
        # L'arbre no es toca aquí: el model mou el fitxer i l'arbre es torna a omplir.
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        if posicio is not None:
            self.capitol_mogut.emit(arrossegat.data(0, ROL_ELEMENT), posicio)
        elif carpeta is not None:
            self.vault_mogut.emit(self._entrada(arrossegat), carpeta)
