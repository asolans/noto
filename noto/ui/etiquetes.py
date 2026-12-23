"""Etiquetes del projecte i del vault (Ctrl+Alt+E), un panell del lateral dret (§30).

Totes les `#etiquetes` del text i de la capçalera (`tags`, `tag`, `etiquetes`), en arbre (`#a/b`
és dins d'`a`), amb quantes vegades surten i en quants documents. Si el projecte té un vault,
es tria si són les del vault (de partida), les del projecte o totes dues. Es poden ordenar
alfabèticament o per freqüència i filtrar. Triar-ne una (clic, Retorn) obre la cerca a tot el
projecte amb `tag:nom`. ↻ torna a mirar el vault. El nucli és `noto.nucli.etiquetes`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .esquema import buida
from ..i18n import _, ngettext
from ..nucli import cerca_projecte as cp
from ..nucli import etiquetes as et

ROL = Qt.ItemDataRole.UserRole
ESPERA_FILTRE_MS = 120

# D'on són les etiquetes que es mostren: `cp.VAULT` (de partida), `cp.TOT` (el projecte) o tots dos.
TOTS_DOS = "tots_dos"

# Font: (rellegeix, àmbit) -> {clau: Recompte}, la dona la finestra; None si encara no es pot (els
# textos s'estan preparant: la finestra torna a cridar `refes` quan ja es pot).
Font = Callable[[bool, str], dict | None]
# Quines fonts són del vault (per dir on surt cada etiqueta).
DelVault = Callable[[object], bool]


class PanellEtiquetes(QWidget):
    cerca = Signal(str, bool)  # l'etiqueta (camí sencer), i si només surt al vault
    tanca = Signal()  # Esc: el teclat torna a l'editor

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_etiquetes: Font | None = None
        # None, o el `rellegeix` del recompte que espera que s'acabi la preparació.
        self.esperant: bool | None = None
        self.del_vault: DelVault = lambda font: False
        self.recomptes: dict[str, et.Recompte] = {}

        self.titol = QLabel(_("Etiquetes"))
        f = QFont()  # només la negreta: la mida segueix la de la interfície
        f.setBold(True)
        self.titol.setFont(f)
        self.b_refes = QToolButton(text="↻", autoRaise=True, toolTip=_("Torna a mirar el projecte i el vault"))
        self.b_refes.clicked.connect(lambda: self.refes(rellegeix=True))
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(self.titol, 1)
        capcalera.addWidget(self.b_refes)

        self.filtre = QLineEdit(placeholderText=_("Filtra les etiquetes"))
        self.filtre.setClearButtonEnabled(True)
        self.ambit = QComboBox()
        self.ambit.addItem(_("Al vault de recerca"), cp.VAULT)
        self.ambit.addItem(_("Al projecte"), cp.TOT)
        self.ambit.addItem(_("Al projecte i al vault"), TOTS_DOS)
        self.vault: Path | None = None
        self.posa_vault(None)
        self.ordre = QComboBox()
        self.ordre.addItem(_("Per ordre alfabètic"), et.ALFABETIC)
        self.ordre.addItem(_("Per freqüència"), et.FREQUENCIA)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setColumnCount(2)
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.header().setStretchLastSection(False)
        self.llista.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.llista.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.llista.itemActivated.connect(self._tria)
        self.llista.itemClicked.connect(self._tria)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(6, 4, 6, 4)
        capsa.setSpacing(4)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.ambit)
        capsa.addWidget(self.filtre)
        capsa.addWidget(self.ordre)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)

        self._t_filtre = QTimer(self, singleShot=True, interval=ESPERA_FILTRE_MS)
        self._t_filtre.timeout.connect(self.omple)
        self.filtre.textChanged.connect(self._t_filtre.start)
        self.ambit.currentIndexChanged.connect(lambda _i: self.refes())
        self.ordre.currentIndexChanged.connect(self.omple)
        self.filtre.installEventFilter(self)
        self.llista.installEventFilter(self)

    def posa_vault(self, vault: Path | None) -> None:
        """L'àmbit només es pot triar si el projecte té un vault; sense, es veu desactivat, amb
        «Al projecte», i el consell diu com posar-n'hi un. Un vault nou queda triat. Qui el posa
        torna a comptar-les, si cal."""
        nou = vault is not None and vault != self.vault
        self.vault = vault
        self.ambit.setEnabled(vault is not None)
        self.ambit.setToolTip(
            _("D'on són les etiquetes que es mostren") if vault is not None
            else _("El projecte no té cap vault de recerca: només hi ha les seves etiquetes. "
                   "Per triar-ne un, Projecte → Vault de recerca…"))
        if nou or vault is None:
            self.ambit.blockSignals(True)
            self.ambit.setCurrentIndex(self.ambit.findData(cp.VAULT if nou else cp.TOT))
            self.ambit.blockSignals(False)

    def ambit_actual(self) -> str:
        """`cp.VAULT`, `cp.TOT` o `TOTS_DOS`; sense vault, sempre el projecte."""
        return self.ambit.currentData() if self.vault is not None else cp.TOT

    def oblida(self) -> None:
        self.recomptes = {}
        self.esperant = None
        buida(self.llista)
        self.resum.clear()

    def refes(self, rellegeix: bool = False) -> None:
        """Torna a comptar-les. Sense `rellegeix`, el vault no es torna a mirar (mentre s'escriu)."""
        nou = self.font_etiquetes(rellegeix, self.ambit_actual()) if self.font_etiquetes else {}
        if nou is None:
            # Si ja s'esperava amb `rellegeix`, s'hi continua esperant.
            self.esperant = bool(rellegeix or self.esperant)
            self.recomptes = {}
            buida(self.llista)
            self.resum.setText(_("S'estan preparant les notes del projecte i del vault; les etiquetes "
                                 "es mostraran quan s'acabi."))
            return
        self.esperant = None
        if _iguals(nou, self.recomptes) and self.llista.topLevelItemCount():
            return  # mentre s'escriu, el més habitual
        self.recomptes = nou
        self.omple()

    def omple(self) -> None:
        self._t_filtre.stop()
        actual = self.llista.currentItem()
        actual = actual.data(0, ROL) if actual is not None else None
        oberts = self._oberts()
        nodes = et.filtra(et.ordena(et.arbre(self.recomptes), self.ordre.currentData()), self.filtre.text())
        buida(self.llista)
        filtrant = bool(self.filtre.text().strip())
        seleccio = []

        def afegeix(pare, node: et.Node) -> None:
            item = QTreeWidgetItem([node.nom, str(node.total)])
            item.setData(0, ROL, node.cami)
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            item.setToolTip(0, self._consell(node))
            item.setToolTip(1, item.toolTip(0))
            if pare is None:
                self.llista.addTopLevelItem(item)
            else:
                pare.addChild(item)
            for fill in node.fills:
                afegeix(item, fill)
            item.setExpanded(filtrant or et.clau(node.cami) in oberts)
            if actual is not None and et.clau(node.cami) == et.clau(actual):
                seleccio.append(item)

        for n in nodes:
            afegeix(None, n)
        if seleccio:
            self.llista.setCurrentItem(seleccio[0])
        total = sum(r.total for r in self.recomptes.values())
        self.resum.setText(
            ngettext("{} etiqueta", "{} etiquetes", len(self.recomptes)).format(len(self.recomptes)) + " · "
            + ngettext("{} vegada", "{} vegades", total).format(total) if self.recomptes
            else _("No hi ha cap etiqueta."))

    def _oberts(self) -> set[str]:
        oberts = set()

        def mira(item: QTreeWidgetItem) -> None:
            if item.isExpanded():
                oberts.add(et.clau(item.data(0, ROL)))
            for i in range(item.childCount()):
                mira(item.child(i))

        for i in range(self.llista.topLevelItemCount()):
            mira(self.llista.topLevelItem(i))
        return oberts

    def _consell(self, node: et.Node) -> str:
        al_vault = sum(1 for f in node.fonts if self.del_vault(f))
        al_projecte = node.documents - al_vault
        linies = [f"#{node.cami}",
                  ngettext("{} vegada", "{} vegades", node.total).format(node.total)]
        if node.propi != node.total:
            linies[-1] += " " + _("(amb les de dins)")
        if self.ambit_actual() != cp.VAULT:  # al vault, no s'han comptat els del projecte
            linies.append(ngettext("{} document del projecte", "{} documents del projecte", al_projecte).format(al_projecte))
        if al_vault:
            linies.append(ngettext("{} nota del vault", "{} notes del vault", al_vault).format(al_vault))
        return "\n".join(linies)

    def _tria(self, item: QTreeWidgetItem | None, _columna: int = 0) -> None:
        if item is None:
            return
        cami = item.data(0, ROL)
        k = et.clau(cami)
        fonts = set()
        for r in self.recomptes.values():
            if r.clau == k or r.clau.startswith(k + "/"):
                fonts |= r.fonts
        nomes_vault = bool(fonts) and all(self.del_vault(f) for f in fonts)
        self.cerca.emit(cami, nomes_vault)

    def comenca(self, refes: bool = True) -> None:
        """El focus al filtre i, amb `refes`, les torna a comptar mirant el vault."""
        if refes:
            self.refes(rellegeix=True)
        self.filtre.setFocus()
        self.filtre.selectAll()

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            tecla = event.key()
            if tecla == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            if objecte is self.filtre and tecla == Qt.Key.Key_Down and self.llista.topLevelItemCount():
                self.llista.setFocus()
                if self.llista.currentItem() is None:
                    self.llista.setCurrentItem(self.llista.topLevelItem(0))
                return True
            if objecte is self.filtre and tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._t_filtre.isActive():
                    self.omple()
                if self.llista.topLevelItemCount():
                    self._tria(self.llista.currentItem() or self.llista.topLevelItem(0))
                return True
        return super().eventFilter(objecte, event)


def _iguals(a: dict, b: dict) -> bool:
    if a.keys() != b.keys():
        return False
    return all(a[k].total == b[k].total and a[k].nom == b[k].nom and a[k].fonts == b[k].fonts for k in a)
