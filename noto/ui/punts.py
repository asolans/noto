"""Els punts de llibre dels PDF (Marques → Punts de llibre…), al lateral esquerre.

Els PDF que en tenen i, a dins de cadascun, els seus punts, per ordre de pàgina. Un clic o Retorn
en un punt hi porta el panell de consulta (en un PDF, l'obre on s'havia deixat); les fletxes només
es mouen per la llista, perquè no s'obri un PDF a cada pas. Supr esborra el punt, o tots els del
PDF, i F2 en canvia el nom. El panell no guarda res: demana cada canvi a la finestra.
El nucli és `noto.nucli.punts` (`01 - Format.md`, §38).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .esquema import buida
from .estil_panell import vesteix
from ..i18n import _, ngettext
from .un_cop import executa
from ..nucli.punts import Punt

ROL_GRUP = Qt.ItemDataRole.UserRole
ROL_PUNT = Qt.ItemDataRole.UserRole + 1


@dataclass
class Grup:
    """Un PDF de la llista i els seus punts."""

    fitxer: str
    vault: bool
    cami: Path | None  # None: és d'un vault que el projecte ja no té
    hi_es: bool
    punts: list[Punt]

    @property
    def clau(self) -> tuple[str, bool]:
        return self.fitxer, self.vault

    @property
    def nom(self) -> str:
        return self.fitxer.rsplit("/", 1)[-1]


def descripcio(p: Punt) -> str:
    pagina = _("p. {}").format(p.num)
    return f"{pagina} · {p.nom}" if p.nom else pagina


class PanellPunts(QWidget):
    obre = Signal(object, bool)  # el punt, si el teclat va al panell de consulta
    obre_document = Signal(object, bool)  # el Grup, igual
    esborra = Signal(list)  # els punts
    canvia_nom = Signal(object)
    enllaca = Signal(object)
    tanca = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_punts: Callable[[], list[Grup]] | None = None  # la dona la finestra
        self._plegats: set[tuple[str, bool]] = set()

        titol = QLabel(_("Punts de llibre"))
        b_tanca = QToolButton(text="✕", autoRaise=True, toolTip=_("Torna a l'arbre del projecte (Esc)"))
        b_tanca.clicked.connect(self.tanca)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(titol, 1)
        capcalera.addWidget(b_tanca)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.setExpandsOnDoubleClick(False)  # el doble clic hi va, com Retorn
        self.llista.itemClicked.connect(lambda item: self._ves(item, False))
        self.llista.itemActivated.connect(lambda item: self._ves(item, True))
        self.llista.itemCollapsed.connect(lambda item: self._plegats.add(item.data(0, ROL_GRUP).clau))
        self.llista.itemExpanded.connect(lambda item: self._plegats.discard(item.data(0, ROL_GRUP).clau))
        self.llista.currentItemChanged.connect(lambda *_a: self._botons())
        self.llista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.llista.customContextMenuRequested.connect(self._menu)
        self.llista.installEventFilter(self)

        self.b_enllaca = QPushButton(_("Enllaça a la nota"), toolTip=_(
            "Escriu un enllaç a aquest punt al cursor de la nota del vault oberta a l'editor"))
        self.b_enllaca.clicked.connect(self._enllaca)
        self.b_esborra = QPushButton(_("Esborra"), toolTip=_(
            "Esborra el punt de llibre, o tots els del PDF (Supr). El PDF no es toca."))
        self.b_esborra.clicked.connect(self._esborra)
        botons = QHBoxLayout()
        botons.setContentsMargins(0, 0, 0, 0)
        botons.addWidget(self.b_enllaca)
        botons.addWidget(self.b_esborra)

        capsa = QVBoxLayout(self)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)
        capsa.addLayout(botons)
        vesteix(self, titol, self.resum)
        self._botons()

    # -- dades

    def oblida(self) -> None:
        self._plegats.clear()
        buida(self.llista)
        self.resum.clear()
        self._botons()

    def refes(self, tria: Punt | None = None) -> None:
        """Torna a omplir la llista. Hi queda triat `tria` o el que ho era; si s'ha esborrat, el
        que n'ocupa el lloc."""
        abans = self.llista.currentItem()
        clau = lloc = None
        if abans is not None:
            clau = abans.data(0, ROL_GRUP).clau
            lloc = abans.parent().indexOfChild(abans) if abans.parent() is not None else None
            tria = tria or abans.data(0, ROL_PUNT)
        grups = self.font_punts() if self.font_punts is not None else []
        self.llista.blockSignals(True)
        buida(self.llista)
        triat = del_grup = None
        apagat = self.palette().brush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
        for g in grups:
            pare = QTreeWidgetItem([f"{g.nom}  ({len(g.punts)})" if g.hi_es else
                                    _("{}  ({}) — no trobat").format(g.nom, len(g.punts))])
            pare.setData(0, ROL_GRUP, g)
            pare.setToolTip(0, g.fitxer if g.hi_es else _("{}: el document ja no és aquí.").format(g.fitxer))
            f = pare.font(0)
            f.setBold(True)
            pare.setFont(0, f)
            for p in g.punts:
                fill = QTreeWidgetItem(pare, [descripcio(p)])
                fill.setData(0, ROL_GRUP, g)
                fill.setData(0, ROL_PUNT, p)
                fill.setToolTip(0, descripcio(p))
                if not g.hi_es:
                    fill.setForeground(0, apagat)
                if p == tria:
                    triat = fill
            if not g.hi_es:
                pare.setForeground(0, apagat)
            self.llista.addTopLevelItem(pare)
            pare.setExpanded(g.clau not in self._plegats)
            if g.clau == clau:
                del_grup = pare if lloc is None else pare.child(min(lloc, pare.childCount() - 1))
        if (item := triat or del_grup) is not None:
            self.llista.setCurrentItem(item)
        self.llista.blockSignals(False)
        n = sum(len(g.punts) for g in grups)
        if n:
            self.resum.setText(ngettext("{} punt de llibre", "{} punts de llibre", n).format(n) + " " + ngettext(
                "en {} document", "en {} documents", len(grups)).format(len(grups)))
        else:
            self.resum.setText(_("Cap punt de llibre. Per posar-ne un, obre un PDF al panell de consulta i fes-hi "
                                 "clic amb el botó dret (o Ctrl+D)."))
        self._botons()

    def comenca(self) -> None:
        self.refes()
        self.llista.setFocus()
        if self.llista.currentItem() is None and self.llista.topLevelItemCount():
            self.llista.setCurrentItem(self.llista.topLevelItem(0))

    def grup(self) -> Grup | None:
        item = self.llista.currentItem()
        return item.data(0, ROL_GRUP) if item is not None else None

    def punt(self) -> Punt | None:
        item = self.llista.currentItem()
        return item.data(0, ROL_PUNT) if item is not None else None

    # -- accions

    def _botons(self) -> None:
        self.b_enllaca.setEnabled(self.punt() is not None and self.grup().hi_es)
        self.b_esborra.setEnabled(self.grup() is not None)

    def _ves(self, item: QTreeWidgetItem | None, focus: bool) -> None:
        if item is None:
            return
        if (punt := item.data(0, ROL_PUNT)) is not None:
            self.obre.emit(punt, focus)
        else:
            self.obre_document.emit(item.data(0, ROL_GRUP), focus)

    def _enllaca(self) -> None:
        if (punt := self.punt()) is not None:
            self.enllaca.emit(punt)

    def _esborra(self) -> None:
        if (grup := self.grup()) is not None:
            punt = self.punt()
            self.esborra.emit([punt] if punt is not None else list(grup.punts))

    def _canvia_nom(self) -> None:
        if (punt := self.punt()) is not None:
            self.canvia_nom.emit(punt)

    def menu(self) -> QMenu | None:
        """El menú del botó dret de la fila triada (a part, per a les proves)."""
        grup, punt = self.grup(), self.punt()
        if grup is None:
            return None
        menu = QMenu(self)
        obre = menu.addAction(_("&Ves-hi") if punt is not None else _("&Obre el PDF"),
                              lambda: self._ves(self.llista.currentItem(), True))
        obre.setEnabled(grup.hi_es)
        if punt is not None:
            menu.addAction(_("&Enllaça a la nota"), self._enllaca).setEnabled(grup.hi_es)
            menu.addAction(_("Canvia el &nom…") + "\tF2", self._canvia_nom)
        menu.addSeparator()
        menu.addAction((_("Es&borra el punt de llibre") if punt is not None else
                        _("Es&borra tots els punts de llibre del PDF…")) + "\t" + _("Supr"), self._esborra)
        return menu

    def _menu(self, pos) -> None:
        if self.llista.itemAt(pos) is not None and (menu := self.menu()) is not None:
            executa(menu, self.llista.viewport().mapToGlobal(pos))

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.llista and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            fn = {Qt.Key.Key_Escape: self.tanca.emit, Qt.Key.Key_Delete: self._esborra,
                  Qt.Key.Key_F2: self._canvia_nom}.get(event.key())
            if fn is not None and event.modifiers() in (Qt.KeyboardModifier.NoModifier,
                                                        Qt.KeyboardModifier.KeypadModifier):
                event.accept()  # F2 és també canviar el títol: aquí, la tecla és de la llista
                if event.type() == QEvent.Type.KeyPress:
                    fn()
                return True
        return super().eventFilter(objecte, event)
