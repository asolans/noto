"""L'arbre del projecte: capítols, escenes i fitxes. Els capítols es reordenen arrossegant-los (P9),
i els fitxers i les carpetes del vault de recerca es mouen a una altra carpeta (§19). Una nota del
vault deixada sobre un grup del projecte s'hi porta, com una còpia (§22). Un fitxer del vault
deixat a una nota del vault oberta a l'editor hi escriu l'enllaç (`MIME_VAULT`).

Al vault, i només al vault, es poden triar diverses files (Ctrl+clic, Maj+clic, Maj+fletxes)
per moure-les juntes, arrossegant-les o amb el botó dret (§19).

Els fitxers i les carpetes que s'arrosseguen des del gestor de fitxers del sistema a una carpeta
del vault s'hi copien (§19)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelectionModel, QPointF, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
)

from shiboken6 import isValid

from ..i18n import N_, _
from ..nucli.vault import NOTA, Entrada, sense_inclosos
from . import fitxers_de_fora, icones
from .estil_panell import Vestidor, full_de_capcalera

ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_ESCENA = Qt.ItemDataRole.UserRole + 1
ROL_CONFLICTES = Qt.ItemDataRole.UserRole + 2
ROL_GRUP = Qt.ItemDataRole.UserRole + 3  # el nom del grup a l'element de capçalera
ROL_VAULT = Qt.ItemDataRole.UserRole + 4  # l'entrada del vault de recerca (`vault.Entrada`)
ROL_CEDIT = Qt.ItemDataRole.UserRole + 5  # cert si és el document cedit a la Pi (§29): porta la icona
GRUP_MANUSCRIT = "\0manuscrit"
# El cami (UTF-8) del fitxer del vault que s'arrossega, perquè l'editor hi pugui escriure l'enllaç.
MIME_VAULT = "application/x-noto-fitxer-vault"
# Arrossegant, una carpeta plegada s'obre si s'hi para el cursor aquesta estona.
ESPERA_OBRE_MS = 700
# Arrossegant fitxers de fora, a la vora de l'arbre: cada quant es desplaça una fila.
PAS_DESPLACA_MS = 80
# El sagnat de cada nivell, on va la fletxa de plegar, en fracció de l'alçada de la lletra.
SAGNAT = 1.35



# Els noms dels grups de fàbrica (`projecte.ORDRE_GRUPS`) a la interfície, traduïbles (P12).
NOMS_GRUPS = {"personatges": N_("Personatges"), "llocs": N_("Llocs"), "notes": N_("Notes"),
              "idees": N_("Idees"), "recerca": N_("Recerca"), "safata": N_("Safata")}


def nom_visible(grup: str) -> str:
    """El nom d'un grup a la interfície: el de fàbrica, traduït, o la carpeta amb la primera
    lletra en majúscula (`personatges` → «Personatges»). La carpeta no canvia."""
    if grup in NOMS_GRUPS:
        return _(NOMS_GRUPS[grup])
    return grup[:1].upper() + grup[1:]


_BASE = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled


class DelegatEspaiat(QStyledItemDelegate):
    """Dona a cada fila un marge vertical proporcional a la lletra, perquè l'arbre no quedi
    tan atapeït. Amb un delegat i no amb un full d'estil, perquè no trepitgi el tema."""

    MARGE = 0.45  # fracció de l'alçada de la lletra, repartida a dalt i a baix

    def sizeHint(self, option, index):
        mida = super().sizeHint(option, index)
        mida.setHeight(mida.height() + round(option.fontMetrics.height() * self.MARGE))
        if index.data(ROL_CEDIT):
            mida.setWidth(mida.width() + icones.amplada_cedit(option.fontMetrics.height()))
        return mida

    def paint(self, pintor, option, index) -> None:
        if not index.data(ROL_CEDIT):
            return super().paint(pintor, option, index)
        # El nom, escurçat si cal, i la icona de cedit al darrere (on hi ha el cadenat).
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        estil = opt.widget.style()
        rect = estil.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, opt.widget)
        marge = estil.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, opt.widget) + 1
        alcada = opt.fontMetrics.height()
        opt.text = opt.fontMetrics.elidedText(opt.text, Qt.TextElideMode.ElideRight, max(
            0, opt.rect.right() - rect.left() - 2 * marge - icones.amplada_cedit(alcada)))
        estil.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, pintor, opt.widget)
        triat = bool(opt.state & QStyle.StateFlag.State_Selected)
        grup = QPalette.ColorGroup.Active if opt.state & QStyle.StateFlag.State_Active else QPalette.ColorGroup.Inactive
        color = opt.palette.color(grup, QPalette.ColorRole.HighlightedText if triat else QPalette.ColorRole.Text)
        icones.pinta_cedit(pintor, rect.left() + marge + opt.fontMetrics.horizontalAdvance(opt.text),
                           opt.rect.center().y() - alcada // 2, alcada, color)


class ArbreProjecte(QTreeWidget):
    # el capítol arrossegat i la posició on ha de quedar, comptada sense ell
    capitol_mogut = Signal(object, int)
    # l'entrada del vault arrossegada (`vault.Entrada`) i la carpeta (`Path`) on s'ha deixat
    vault_mogut = Signal(object, object)
    # les entrades del vault triades i arrossegades juntes (`list[vault.Entrada]`) i la carpeta
    vault_moguts = Signal(object, object)
    # la nota del vault arrossegada (`vault.Entrada`) i el grup del projecte on s'ha deixat
    # (el nom de la carpeta, o `GRUP_MANUSCRIT`): s'hi porta una còpia (§22)
    vault_portat = Signal(object, str)
    # els fitxers i les carpetes de fora de Noto (`list[Path]`) i la carpeta del vault on s'han deixat
    fitxers_deixats = Signal(object, object)
    menu_demanat = Signal(object)  # la posició global
    navegat = Signal(object)  # l'element nou, quan es canvia amb el teclat (↑ ↓ Re Pàg Av Pàg Inici Fi ← →)

    TECLES_NAVEGACIO = {
        Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown,
        Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_Left, Qt.Key.Key_Right,
    }

    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        Vestidor(self.header(), full=full_de_capcalera)  # només la capçalera: les files, amb el tema
        self.setItemDelegate(DelegatEspaiat(self))
        # Totes les files fan el mateix: sense això, Qt demana l'alçada de cadascuna, i amb milers
        # de notes en una carpeta es nota en desplegar-la i en obrir-ne qualsevol.
        self.setUniformRowHeights(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        # Diverses files, només al vault: `selectionCommand` ho limita.
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._modificadors = Qt.KeyboardModifier.NoModifier  # els del darrer clic
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(True)
        self.invisibleRootItem().setFlags(Qt.ItemFlag.ItemIsEnabled)
        # On anirà a parar el que s'arrossega des del vault: la carpeta (moure) o el grup del
        # projecte (portar-hi una còpia), marcat sencer mentre s'arrossega.
        self.desti_marcat: QTreeWidgetItem | None = None
        # Arrossegant, la fila plegada on s'ha parat el cursor s'obre al cap d'una estona, perquè
        # es pugui deixar en una subcarpeta. No és `autoExpandDelay` de Qt: aquell mira on és el
        # cursor amb `QCursor.pos()`, que a Wayland no sempre es coneix mentre s'arrossega.
        self.per_obrir: QTreeWidgetItem | None = None
        self._t_obre = QTimer(self, singleShot=True, interval=ESPERA_OBRE_MS)
        self._t_obre.timeout.connect(self._obre_en_arrossegar)
        # Arrossegant fitxers de fora prop de dalt o de baix, l'arbre es desplaça. No és el
        # desplaçament de Qt (`startAutoScroll`): cada moviment del cursor el torna a començar i,
        # mentre es mou, no avança.
        self._pas_desplaca = 0  # -1 amunt, 1 avall
        self._t_desplaca = QTimer(self, interval=PAS_DESPLACA_MS)
        self._t_desplaca.timeout.connect(self._desplaca)
        # Un clic obre o tanca els contenidors (grups i carpetes del vault); els documents, amb
        # fills o sense, s'obren a l'editor i es despleguen amb la fletxa o la barra espaiadora.
        # Sense el doble clic de Qt, que tornaria a tancar el que el primer clic ha obert.
        self.setExpandsOnDoubleClick(False)
        self.itemClicked.connect(lambda item, _col: self.plega_o_desplega(item))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: self.menu_demanat.emit(self.viewport().mapToGlobal(pos)))
        self._ajusta_sagnat()

    # -- fletxes de plegar

    def _ajusta_sagnat(self) -> None:
        """Prou ample perquè la fletxa (`drawBranches`) es vegi bé, i que segueixi la lletra."""
        self.setIndentation(max(20, round(self.fontMetrics().height() * SAGNAT)))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._ajusta_sagnat()

    def drawBranches(self, pintor, rect, index) -> None:
        """Una fletxa `>` (plegat) o `v` (obert) prou gran, en lloc del triangle petit de l'estil.

        Qt reserva a l'esquerra de cada fila un sagnat per nivell, i la fletxa va a la columna
        del darrer. L'estil hi pinta igualment les línies dels nivells de sobre (si en té), però
        no a aquesta columna. El fons de la fila (la selecció) ja l'ha pintat `drawRow`.
        """
        sagnat = self.indentation()
        columna = QRect(rect.right() - sagnat + 1, rect.top(), sagnat, rect.height())
        if self.isRightToLeft():
            columna.moveLeft(rect.left())
        if rect.width() > sagnat:
            pintor.save()
            pintor.setClipRect(QRect(rect.left() + (sagnat if self.isRightToLeft() else 0), rect.top(),
                                     rect.width() - sagnat, rect.height()), Qt.ClipOperation.IntersectClip)
            super().drawBranches(pintor, rect, index)
            pintor.restore()
        if not self.model().hasChildren(index):
            return
        self._pinta_fletxa(pintor, columna, self.isExpanded(index), self._seleccionada(index))

    def _fletxa_a(self, pos) -> QTreeWidgetItem | None:
        """La fila amb fills de la qual hi ha la fletxa a `pos` (la columna de `drawBranches`).

        No es pot deixar a Qt: decideix on és la fletxa amb `SE_TreeViewDisclosureItem` de
        l'estil, i n'hi ha (el de Windows) que la fan més petita que la que es pinta."""
        item = self.itemAt(pos)
        if item is None or not item.childCount():
            return None
        rect = self.visualItemRect(item)
        sagnat = self.indentation()
        esquerra = rect.right() + 1 if self.isRightToLeft() else rect.left() - sagnat
        return item if esquerra <= pos.x() < esquerra + sagnat else None

    # -- triar diverses files (només al vault)

    TRIA = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier

    @classmethod
    def es_del_vault(cls, item: QTreeWidgetItem | None) -> bool:
        """Una fila que es pot moure del vault: una entrada que no és l'arrel (el grup)."""
        return cls._entrada(item) is not None and item.parent() is not None

    def setCurrentItem(self, item, *args) -> None:
        """La tria del programa: la fila sola, encara que hi hagi una tecla premuda (Alt+Maj+↑,
        o Maj en deixar-hi un fitxer), que Qt prendria per estendre la selecció. No es pot fer
        a `selectionCommand`: Qt també la crida sense esdeveniment enmig d'un clic."""
        if item is not None and not args:
            Sel = QItemSelectionModel.SelectionFlag
            args = (0, Sel.ClearAndSelect | Sel.Rows)
        super().setCurrentItem(item, *args)

    def selectionCommand(self, index, event=None):
        """Ctrl i Maj només afegeixen files si tant la fila nova com la de partida són del
        vault; si no, es tria la fila sola, com sense la tecla."""
        ordre = super().selectionCommand(index, event)
        modificadors = event.modifiers() if event is not None and hasattr(event, "modifiers") else None
        if modificadors is None or not (modificadors & self.TRIA) or not index.isValid():
            return ordre
        if self.es_del_vault(self.itemFromIndex(index)) and self.es_del_vault(self.currentItem()):
            return ordre
        Sel = QItemSelectionModel.SelectionFlag
        return Sel.ClearAndSelect | Sel.Rows

    def seleccionades_vault(self) -> list[Entrada]:
        """Les entrades del vault triades, en l'ordre de l'arbre, sense les que són dins d'una
        carpeta també triada (ja hi van). Només si n'hi ha més d'una: si no, buida."""
        items = [i for i in self.selectedItems() if self.es_del_vault(i)]
        if len(items) < 2:
            return []
        ordre = {id(i): n for n, i in enumerate(self._en_ordre())}
        items.sort(key=lambda i: ordre.get(id(i), 0))
        entrades = [self._entrada(i) for i in items]
        queden = set(sense_inclosos([e.cami for e in entrades]))
        entrades = [e for e in entrades if e.cami in queden]
        return entrades if len(entrades) > 1 else []

    def _en_ordre(self) -> list[QTreeWidgetItem]:
        items, pila = [], [self.topLevelItem(i) for i in reversed(range(self.topLevelItemCount()))]
        while pila:
            item = pila.pop()
            items.append(item)
            pila.extend(item.child(i) for i in reversed(range(item.childCount())))
        return items

    def clic_per_triar(self) -> bool:
        """Si el darrer clic portava Ctrl o Maj: tria files, no obre ni plega res."""
        return bool(self._modificadors & self.TRIA)

    def mousePressEvent(self, event) -> None:
        self._modificadors = event.modifiers()
        item = self._fletxa_a(event.position().toPoint()) if event.button() == Qt.MouseButton.LeftButton else None
        if item is not None:
            item.setExpanded(not item.isExpanded())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        """Un doble clic a la fletxa no obre el document: el segon clic ja ha arribat com a
        `mousePressEvent` (Qt 6 l'envia abans del doble clic) i ha tornat a canviar la fletxa."""
        if event.button() == Qt.MouseButton.LeftButton and self._fletxa_a(event.position().toPoint()):
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _seleccionada(self, index) -> bool:
        """Si la fletxa queda sobre el color de la selecció (els estils que l'estenen al sagnat)."""
        if not self.selectionModel().isSelected(index):
            return False
        return bool(self.style().styleHint(QStyle.StyleHint.SH_ItemView_ShowDecorationSelected, None, self))

    def _pinta_fletxa(self, pintor, columna: QRect, oberta: bool, seleccionada: bool) -> None:
        pal = self.palette()
        grup = (QPalette.ColorGroup.Disabled if not self.isEnabled()
                else QPalette.ColorGroup.Active if self.hasFocus() else QPalette.ColorGroup.Inactive)
        rol = QPalette.ColorRole.HighlightedText if seleccionada else QPalette.ColorRole.Text
        color = pal.color(grup, rol)
        costat = min(columna.width(), columna.height()) * 0.42  # el quadrat on s'inscriu la fletxa
        meitat = costat / 2
        centre = QPointF(columna.center()) + QPointF(0.5, 0.5)
        cami = QPainterPath()
        if oberta:  # v
            cami.moveTo(centre + QPointF(-meitat, -meitat / 2))
            cami.lineTo(centre + QPointF(0, meitat / 2))
            cami.lineTo(centre + QPointF(meitat, -meitat / 2))
        else:  # > (o < d'esquerra a dreta)
            sentit = -1 if self.isRightToLeft() else 1
            cami.moveTo(centre + QPointF(-meitat / 2 * sentit, -meitat))
            cami.lineTo(centre + QPointF(meitat / 2 * sentit, 0))
            cami.lineTo(centre + QPointF(-meitat / 2 * sentit, meitat))
        pintor.save()
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(QPen(color, max(1.5, costat / 5), Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.drawPath(cami)
        pintor.restore()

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
        if event.key() in self.TECLES_NAVEGACIO and actual is not None and actual is not abans \
                and not (event.modifiers() & self.TRIA):  # Maj+fletxes tria, no obre
            self.navegat.emit(actual)

    @classmethod
    def es_contenidor(cls, item: QTreeWidgetItem) -> bool:
        """Un grup o una carpeta del vault: no és cap document que s'obri."""
        if item.data(0, ROL_ELEMENT) is not None:
            return False
        entrada = cls._entrada(item)
        return entrada is None or entrada.carpeta

    def plega_o_desplega(self, item: QTreeWidgetItem) -> None:
        if self.clic_per_triar():
            return
        if item.childCount() and self.es_contenidor(item):
            item.setExpanded(not item.isExpanded())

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
        if entrada is None or arrossegat.parent() is None:
            return None  # l'arrel del vault (el grup) no es mou
        return self._carpeta_per_a([entrada], desti, indicador)

    def carpeta_per_deixar_diverses(
        self, entrades: list[Entrada], desti: QTreeWidgetItem | None, indicador: QAbstractItemView.DropIndicatorPosition
    ) -> Path | None:
        """Com `carpeta_per_deixar`, per a diverses entrades triades (`seleccionades_vault`):
        `None` si totes ja hi són o alguna carpeta aniria dins d'ella mateixa."""
        return self._carpeta_per_a(entrades, desti, indicador) if entrades else None

    def _carpeta_per_a(
        self, entrades: list[Entrada], desti: QTreeWidgetItem | None, indicador: QAbstractItemView.DropIndicatorPosition
    ) -> Path | None:
        if desti is None:
            return None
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
        if all(carpeta == e.cami.parent for e in entrades):
            return None
        if any(e.carpeta and (carpeta == e.cami or carpeta.is_relative_to(e.cami)) for e in entrades):
            return None
        return carpeta

    def grup_per_portar(self, arrossegat: QTreeWidgetItem, desti: QTreeWidgetItem | None) -> str | None:
        """El grup del projecte on es porta la nota del vault arrossegada (el de `desti` o el
        que el conté), o `None` si no és una nota o `desti` no és del projecte."""
        entrada = self._entrada(arrossegat)
        if entrada is None or entrada.carpeta or entrada.tipus != NOTA or desti is None:
            return None
        while desti.parent() is not None:
            desti = desti.parent()
        if self._entrada(desti) is not None:  # el grup del vault
            return None
        return desti.data(0, ROL_GRUP) or None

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
        if entrades := self.seleccionades_vault():
            return self.carpeta_per_deixar_diverses(entrades, desti, self.dropIndicatorPosition())
        return self.carpeta_per_deixar(arrossegat, desti, self.dropIndicatorPosition())

    def _grup_del_drop(self, event) -> str | None:
        arrossegat = self.currentItem()
        if arrossegat is None or event.source() is not self or self.seleccionades_vault():
            return None  # diverses notes no es porten al projecte d'un cop
        return self.grup_per_portar(arrossegat, self.itemAt(event.position().toPoint()))

    def _item_desti(self, event) -> QTreeWidgetItem | None:
        """La fila de la carpeta del vault o del grup del projecte on va el que s'arrossega des
        del vault, o None."""
        desti = self.itemAt(event.position().toPoint())
        if desti is None:
            return None
        if (carpeta := self._carpeta_del_drop(event)) is not None:
            item = desti
            while item is not None and (self._entrada(item) is None or self._entrada(item).cami != carpeta):
                item = item.parent()
            return item
        if self._grup_del_drop(event) is not None:
            while desti.parent() is not None:
                desti = desti.parent()
            return desti
        return None

    def _marca_desti(self, item: QTreeWidgetItem | None) -> None:
        if item is not self.desti_marcat:
            self.desti_marcat = item
            self.viewport().update()

    def _espera_per_obrir(self, item: QTreeWidgetItem | None) -> None:
        """Arrossegant sobre `item`: si és plegat i té fills, s'obrirà si el cursor s'hi queda."""
        if item is self.per_obrir:
            return
        self.per_obrir = item
        if item is not None and item.childCount() and not item.isExpanded():
            self._t_obre.start()
        else:
            self._t_obre.stop()

    def _obre_en_arrossegar(self) -> None:
        item = self.per_obrir
        # L'arbre es pot haver refet mentre s'arrossega (ha canviat el vault): la fila ja no hi és.
        if item is not None and isValid(item) and item.treeWidget() is self and not item.isExpanded():
            item.setExpanded(True)  # una carpeta del vault encara no llegida es llegeix ara
            self.viewport().update()  # el marc del destí n'inclou els fills

    # -- des del gestor de fitxers

    @staticmethod
    def ve_de_fora(event) -> bool:
        """Si s'arrosseguen fitxers des d'un altre programa i se'n pot fer una còpia. Quins són,
        només es demana en deixar-los (`fitxers_de_fora.camins`)."""
        return event.source() is None and bool(event.possibleActions() & Qt.DropAction.CopyAction) \
            and fitxers_de_fora.en_porta(event.mimeData())

    def _carpeta_vault_a(self, pos) -> QTreeWidgetItem | None:
        """La fila de la carpeta del vault que hi ha a `pos`, o la que conté el fitxer (o
        «(buit)») que hi ha; None fora del vault."""
        item = self.itemAt(pos)
        while item is not None and ((e := self._entrada(item)) is None or not e.carpeta):
            item = item.parent()
        return item

    def _accepta_de_fora(self, event) -> None:
        """Sempre una còpia, encara que l'altre programa proposi moure: si se li digués que
        s'ha mogut, n'esborraria l'original."""
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def dragEnterEvent(self, event) -> None:
        if self.ve_de_fora(event):
            self._accepta_de_fora(event)  # on es pot deixar, ho diu `dragMoveEvent`
            return
        super().dragEnterEvent(event)

    def _mou_de_fora(self, event) -> None:
        pos = event.position().toPoint()
        self._espera_per_obrir(self.itemAt(pos))
        desti = self._carpeta_vault_a(pos)
        self._marca_desti(desti)
        if desti is not None:
            self._accepta_de_fora(event)
        else:
            event.ignore()
        marge = self.autoScrollMargin()
        self._pas_desplaca = -1 if pos.y() < marge else 1 if pos.y() > self.viewport().height() - marge else 0
        if not self._pas_desplaca:
            self._t_desplaca.stop()
        elif not self._t_desplaca.isActive():
            self._t_desplaca.start()

    def _desplaca(self) -> None:
        barra = self.verticalScrollBar()
        barra.setValue(barra.value() + self._pas_desplaca * barra.singleStep())

    def _deixa_de_fora(self, event) -> None:
        desti = self._carpeta_vault_a(event.position().toPoint())
        self._acaba_arrossegar()
        if desti is None:
            event.ignore()
            return
        self._accepta_de_fora(event)
        self.fitxers_deixats.emit(fitxers_de_fora.camins(event.mimeData()), self._entrada(desti).cami)

    def dragMoveEvent(self, event) -> None:
        if self.ve_de_fora(event):
            self._mou_de_fora(event)
            return
        super().dragMoveEvent(event)
        self._espera_per_obrir(self.itemAt(event.position().toPoint()))
        if self._entrada(self.currentItem()) is None:
            return
        desti = self._item_desti(event)
        # La línia de Qt entre files diria un lloc on no va: el que val és el marc del destí.
        self.setDropIndicatorShown(desti is None)
        self._marca_desti(desti)
        if desti is not None:
            event.accept()  # una carpeta del vault (es mou) o un grup del projecte (s'hi porta)
        else:
            event.ignore()  # no s'hi pot deixar: el cursor ho diu

    def dragLeaveEvent(self, event) -> None:
        super().dragLeaveEvent(event)
        self._acaba_arrossegar()

    def _acaba_arrossegar(self) -> None:
        self._t_obre.stop()
        self._t_desplaca.stop()
        self.per_obrir = None
        self._marca_desti(None)
        self.setDropIndicatorShown(True)

    def rectangle_desti(self) -> QRect | None:
        """El que ocupa el destí marcat a la vista: la seva fila i les dels seus fills visibles."""
        item = self.desti_marcat
        if item is None or not isValid(item):
            return None
        rect = self.visualItemRect(item)
        if rect.isEmpty():
            return None
        darrer = item
        while darrer.isExpanded() and darrer.childCount():
            darrer = darrer.child(darrer.childCount() - 1)
        if darrer is not item and not (final := self.visualItemRect(darrer)).isEmpty():
            rect = rect.united(final)
        return QRect(0, rect.top(), self.viewport().width(), rect.height())

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if (rect := self.rectangle_desti()) is None:
            return
        color = self.palette().color(QPalette.ColorRole.Highlight)
        fons = QColor(color)
        fons.setAlpha(40)
        pintor = QPainter(self.viewport())
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(QPen(color, 2))
        pintor.setBrush(fons)
        pintor.drawRoundedRect(rect.adjusted(1, 1, -2, -2), 4, 4)
        pintor.end()

    def dropEvent(self, event) -> None:
        if self.ve_de_fora(event):
            self._deixa_de_fora(event)
            return
        arrossegat = self.currentItem()
        posicio = carpeta = grup = None
        diverses = self.seleccionades_vault()
        if arrossegat is not None and event.source() is self:
            if self._entrada(arrossegat) is not None:
                carpeta = self._carpeta_del_drop(event)
                if carpeta is None:
                    grup = self._grup_del_drop(event)
            else:
                desti = self.itemAt(event.position().toPoint())
                posicio = self.posicio_per_deixar(arrossegat, desti, self.dropIndicatorPosition())
        self._acaba_arrossegar()
        # L'arbre no es toca aquí: el model mou el fitxer i l'arbre es torna a omplir.
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        if posicio is not None:
            self.capitol_mogut.emit(arrossegat.data(0, ROL_ELEMENT), posicio)
        elif carpeta is not None and diverses:
            self.vault_moguts.emit(diverses, carpeta)
        elif carpeta is not None:
            self.vault_mogut.emit(self._entrada(arrossegat), carpeta)
        elif grup is not None:
            self.vault_portat.emit(self._entrada(arrossegat), grup)
