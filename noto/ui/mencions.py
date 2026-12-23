"""Mencions d'un document (Ctrl+Alt+B, i el botó dret de l'arbre), un panell del lateral dret.

Com el panell *Backlinks* d'Obsidian: els enllaços que hi porten i, a sota, les mencions
sense enllaç, de tot el projecte i del vault, agrupades per document. D'una fitxa portada del
vault, també els enllaços a la nota d'on ve (*A través de la recerca*). Moure-s'hi amb les
fletxes porta l'editor a cada lloc sense treure el focus de la llista; Retorn hi va i Esc torna
a l'editor. El panell segueix el document obert, llevat dels que s'obren des del mateix panell
(per recórrer-ne les mencions); ↻ hi torna i també torna a mirar el vault. Amb el
botó dret, una menció sense enllaç (o totes les d'un document, o totes) es converteix en
enllaç. El nucli és `noto.nucli.mencions`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .esquema import buida
from ..i18n import _, ngettext
from ..nucli import mencions as mn

ROL = Qt.ItemDataRole.UserRole
SECCIO_ENLLACOS, SECCIO_SENSE, SECCIO_RECERCA = "enllacos", "sense", "recerca"

# Font: (objectiu, rellegeix) -> Resultat, o None si encara no es pot (els textos s'estan
# preparant: qui la dona torna a cridar `refes` quan ja es pot); Nom: (font) -> el nom que es mostra.
Font = Callable[[object, bool], mn.Resultat | None]
Nom = Callable[[object], str]


def text_resum(r: mn.Resultat) -> str:
    parts = [
        ngettext("{} enllaç", "{} enllaços", r.total_enllacos).format(r.total_enllacos),
        ngettext("{} menció sense enllaç", "{} mencions sense enllaç", r.total_sense_enllac).format(
            r.total_sense_enllac),
    ]
    if r.nota is not None:
        parts.append(_("{} a través de la recerca").format(r.total_recerca))
    return " · ".join(parts)


def text_mencio(m: mn.Mencio) -> str:
    c = m.context
    return f"{c.linia}: {c.abans}{c.trobat}{c.despres}"


class PanellMencions(QWidget):
    obre = Signal(object, bool)  # la menció, i si s'hi ha d'anar (focus a l'editor)
    enllaca = Signal(list)  # les mencions sense enllaç que s'han de convertir
    tanca = Signal()  # Esc: el teclat torna a l'editor
    del_document = Signal()  # ↻: les del document obert

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_mencions: Font | None = None
        self.nom_de: Nom = lambda font: font.name if isinstance(font, Path) else font.titol
        self.objectiu = None
        self.titol_objectiu = ""
        self.resultat = mn.Resultat()
        # None, o el `rellegeix` de la consulta que espera que s'acabi la preparació.
        self.esperant: bool | None = None

        self.titol = QLabel()
        self.titol.setWordWrap(True)
        f = QFont()  # només la negreta: la mida segueix la de la interfície
        f.setBold(True)
        self.titol.setFont(f)
        self.b_document = QToolButton(text="↻", autoRaise=True, toolTip=_("Les mencions del document obert"))
        self.b_document.clicked.connect(self.del_document)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(self.titol, 1)
        capcalera.addWidget(self.b_document)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.itemActivated.connect(lambda item: self._ves(item, ves=True))
        self.llista.itemClicked.connect(lambda item: self._ves(item, ves=False))
        self.llista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.llista.customContextMenuRequested.connect(
            lambda pos: self.menu(self.llista.itemAt(pos)).exec(self.llista.viewport().mapToGlobal(pos)))

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(6, 4, 6, 4)
        capsa.setSpacing(4)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)

        self.llista.installEventFilter(self)
        self._navegant = False
        self.llista.currentItemChanged.connect(self._actual_canviat)

    def oblida(self) -> None:
        self.objectiu = None
        self.esperant = None
        self.resultat = mn.Resultat()
        buida(self.llista)
        self.titol.clear()
        self.resum.clear()

    def posa(self, objectiu, titol: str, rellegeix: bool = True) -> None:
        self.objectiu, self.titol_objectiu = objectiu, titol
        self.resultat = mn.Resultat()
        buida(self.llista)
        self.refes(rellegeix=rellegeix)

    def refes(self, rellegeix: bool = False) -> None:
        """Torna a cercar-les; si n'hi havia una de seleccionada, deixa la del mateix lloc.
        Sense `rellegeix`, el vault no es torna a mirar (mentre s'escriu)."""
        if self.objectiu is None:
            return
        abans = self.actual()
        self.titol.setText(_("Mencions de «{}»").format(self.titol_objectiu))
        nou = self.font_mencions(self.objectiu, rellegeix) if self.font_mencions else mn.Resultat()
        if nou is None:
            # Si ja s'esperava amb `rellegeix`, s'hi continua esperant.
            self.esperant = bool(rellegeix or self.esperant)
            self.resultat = mn.Resultat()
            buida(self.llista)
            self.resum.setText(_("S'estan preparant les notes del projecte i del vault; les mencions "
                                 "es mostraran quan s'acabi."))
            return
        self.esperant = None
        if nou == self.resultat and self.llista.topLevelItemCount():
            return  # mentre s'escriu, el més habitual: no cal refer la llista
        self.resultat = nou
        self.llista.blockSignals(True)
        buida(self.llista)
        seleccio = None
        r = self.resultat
        seccions = [
            (SECCIO_ENLLACOS, _("Enllaços"), r.enllacos, r.total_enllacos),
            (SECCIO_SENSE, _("Mencions sense enllaç"), r.sense_enllac, r.total_sense_enllac),
        ]
        if r.nota is not None:
            seccions.append((SECCIO_RECERCA, _("A través de la recerca: {}").format(self.nom_de(r.nota)),
                             r.recerca, r.total_recerca))
        for clau, nom, llista, total in seccions:
            seccio = QTreeWidgetItem([f"{nom} ({total})"])
            seccio.setData(0, ROL, clau)
            if clau == SECCIO_RECERCA:
                seccio.setToolTip(0, _("Els enllaços que porten a la nota de la recerca d'on ve la fitxa"))
            f = seccio.font(0)
            f.setBold(True)
            seccio.setFont(0, f)
            self.llista.addTopLevelItem(seccio)
            pare = None
            for m in llista:
                if pare is None or pare.data(0, ROL) != m.font:
                    pare = QTreeWidgetItem(seccio, [self.nom_de(m.font)])
                    pare.setData(0, ROL, m.font)
                    pare.setToolTip(0, str(m.font) if isinstance(m.font, Path) else m.font.relatiu)
                fill = QTreeWidgetItem(pare, [text_mencio(m)])
                fill.setData(0, ROL, m)
                fill.setToolTip(0, text_mencio(m))
                if (abans is not None and abans.font == m.font and abans.enllac == m.enllac
                        and abans.inici == m.inici):
                    seleccio = fill
            if len(llista) < total:
                QTreeWidgetItem(seccio, [_("… i {} més").format(total - len(llista))])
            seccio.setExpanded(True)
            for i in range(seccio.childCount()):
                seccio.child(i).setExpanded(True)
        if seleccio is not None:
            self.llista.setCurrentItem(seleccio)
        self.llista.blockSignals(False)
        self.resum.setText(text_resum(r))

    def actual(self) -> mn.Mencio | None:
        item = self.llista.currentItem()
        dada = item.data(0, ROL) if item is not None else None
        return dada if isinstance(dada, mn.Mencio) else None

    def sense_enllac_de(self, item: QTreeWidgetItem | None) -> list[mn.Mencio]:
        """Les mencions sense enllaç d'un element de la llista: la menció, les del document o
        totes les de la secció."""
        if item is None:
            return []
        dada = item.data(0, ROL)
        if isinstance(dada, mn.Mencio):
            return [] if dada.enllac else [dada]
        if dada == SECCIO_SENSE:
            return list(self.resultat.sense_enllac)
        if item.parent() is not None and item.parent().data(0, ROL) == SECCIO_SENSE:
            return [m for m in self.resultat.sense_enllac if m.font == dada]
        return []

    def menu(self, item: QTreeWidgetItem | None) -> QMenu:
        menu = QMenu(self)
        if item is None:
            return menu
        dada = item.data(0, ROL)
        triades = self.sense_enllac_de(item)
        if isinstance(dada, mn.Mencio):
            menu.addAction(_("&Ves-hi"), lambda: self._ves(item, ves=True))
            if triades:
                menu.addAction(_("Converteix en &enllaç"), lambda: self.enllaca.emit(triades))
        elif triades:
            text = (_("Converteix-les &totes en enllaç") if dada == SECCIO_SENSE
                    else _("Converteix en &enllaç les d'aquest document"))
            menu.addAction(text, lambda: self.enllaca.emit(triades))
        return menu

    def _ves(self, item: QTreeWidgetItem | None, ves: bool) -> None:
        if item is None:
            return
        while not isinstance(item.data(0, ROL), mn.Mencio):
            if item.childCount() == 0:
                return
            item = item.child(0)
        self.llista.setCurrentItem(item)
        self.obre.emit(item.data(0, ROL), ves)

    def _actual_canviat(self, actual, _abans) -> None:
        if self._navegant and actual is not None and isinstance(actual.data(0, ROL), mn.Mencio):
            self._ves(actual, ves=False)

    def comenca(self, objectiu, titol: str) -> None:
        self.posa(objectiu, titol)
        self.llista.setFocus()

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.llista and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            self._navegant = True
            try:
                self.llista.keyPressEvent(event)
            finally:
                self._navegant = False
            return True
        return super().eventFilter(objecte, event)
