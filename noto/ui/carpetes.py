"""Carpetes dinàmiques (Ctrl+Alt+C), un panell del lateral dret (§16 ter).

Es tria un camp de la capçalera i on (el projecte, el manuscrit, les fitxes o el vault), i cada
valor és una carpeta amb els documents que el tenen; un camp amb dates, per anys i mesos. Al
manuscrit, *Per escenes* agrupa les escenes. *Només els de la cerca* agrupa només el que ha
trobat la cerca a tot el projecte. Triar un document l'obre (una escena, al seu lloc); triar una
carpeta n'obre la consulta a la cerca. El nucli és `noto.nucli.carpetes`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .esquema import buida
from ..i18n import _, ngettext
from ..nucli import carpetes as cr
from ..nucli import cerca_projecte as cp
from ..nucli.preparat import Preparats
from ..nucli.projecte import Capitol
from ..nucli.vault import relatiu_o_cami

ROL_CARPETA = Qt.ItemDataRole.UserRole
ROL_ENTRADA = Qt.ItemDataRole.UserRole + 1

ESPAI = 8  # entre els controls del panell: amb 4, els desplegables es tocaven

# Font: (àmbit, rellegeix) -> [(clau, text)], la dona la finestra.
Font = Callable[[str, bool], list]


class PanellCarpetes(QWidget):
    obre = Signal(object, object)  # el document i on comença l'escena (o None)
    cerca = Signal(str, str, bool)  # la consulta d'una carpeta, l'àmbit i si és per escenes
    tanca = Signal()

    def __init__(self, preparats: Preparats | None = None, parent=None):
        super().__init__(parent)
        self.font_textos: Font | None = None
        # Els documents que ha trobat la cerca a tot el projecte (o None si no n'hi ha).
        self.de_la_cerca: Callable[[], set | None] = lambda: None
        self.vault: Path | None = None
        self.index = cr.Index(preparats)
        self.carpetes: list[cr.Carpeta] = []

        titol = QLabel(_("Carpetes dinàmiques"))
        f = QFont()
        f.setBold(True)
        titol.setFont(f)
        self.b_refes = QToolButton(text="↻", autoRaise=True, toolTip=_("Torna a mirar els documents"))
        self.b_refes.clicked.connect(lambda: self.refes(rellegeix=True))
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(titol, 1)
        capcalera.addWidget(self.b_refes)

        self.camp = QComboBox(editable=True, toolTip=_(
            "El camp de la capçalera que fa les carpetes (estat, autor, any, pov…). "
            "Els més usats surten primer; se'n pot escriure un altre."))
        self.camp.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.camp.lineEdit().setPlaceholderText(_("Agrupa per…"))
        self.ambit = QComboBox()
        self.ambit.addItem(_("A tot el projecte"), cp.TOT)
        self.ambit.addItem(_("Al manuscrit"), cp.MANUSCRIT)
        self.ambit.addItem(_("A les fitxes"), cp.FITXES)
        self.escenes = QCheckBox(_("Per escenes"), toolTip=_(
            "Al manuscrit, agrupa les escenes, amb els camps que hereten del capítol"))
        self.nomes_cerca = QCheckBox(_("Només els de la cerca"), toolTip=_(
            "Només els documents que ha trobat la cerca a tot el projecte"))
        self.ordre = QComboBox()
        self.ordre.addItem(_("Ordenar per valor"), cr.PER_VALOR)
        self.ordre.addItem(_("Ordenar per nombre de documents"), cr.PER_NOMBRE)
        triar = QFormLayout()
        triar.setContentsMargins(0, 0, 0, 0)
        triar.setHorizontalSpacing(8)
        triar.setVerticalSpacing(ESPAI)
        triar.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        triar.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        triar.addRow(_("Camp:"), self.camp)
        triar.addRow(_("Àmbit:"), self.ambit)
        triar.addRow(self.ordre)
        opcions = QHBoxLayout()
        opcions.setContentsMargins(0, ESPAI // 2, 0, ESPAI // 2)
        opcions.setSpacing(2 * ESPAI)
        opcions.addWidget(self.escenes)
        opcions.addWidget(self.nomes_cerca)
        opcions.addStretch(1)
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
        self.llista.itemClicked.connect(self._clic)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(6, 4, 6, 4)
        capsa.setSpacing(ESPAI)
        capsa.addLayout(capcalera)
        capsa.addLayout(triar)
        capsa.addLayout(opcions)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)

        self.camp.activated.connect(lambda _i: self.refes())
        self.camp.lineEdit().returnPressed.connect(self.refes)
        self.ambit.currentIndexChanged.connect(lambda _i: self.refes(omple_camps=True))
        self.escenes.toggled.connect(lambda _b: self.refes(omple_camps=True))
        self.nomes_cerca.toggled.connect(lambda _b: self.refes(omple_camps=True))
        self.ordre.currentIndexChanged.connect(lambda _i: self.refes())
        self.camp.installEventFilter(self)
        self.llista.installEventFilter(self)

    # -- dades

    def posa_vault(self, vault: Path | None) -> None:
        """L'àmbit «Al vault de recerca», només si el projecte en té un. Un vault nou queda triat:
        és on es fan servir més les carpetes. Qui el posa torna a agrupar, si cal."""
        nou = vault is not None and vault != self.vault
        self.vault = vault
        index = self.ambit.findData(cp.VAULT)
        if vault is not None and index < 0:
            self.ambit.addItem(_("Al vault de recerca"), cp.VAULT)
        elif vault is None and index >= 0:
            self.ambit.removeItem(index)
        if nou:
            self.ambit.blockSignals(True)
            self.ambit.setCurrentIndex(self.ambit.findData(cp.VAULT))
            self.ambit.blockSignals(False)

    def oblida(self) -> None:
        self.index.oblida()
        self.carpetes = []
        buida(self.llista)
        self.resum.clear()

    def per_escenes(self) -> bool:
        return self.escenes.isChecked() and self.escenes.isEnabled()

    def _textos(self, rellegeix: bool) -> list:
        self.escenes.setEnabled(self.ambit.currentData() in (cp.TOT, cp.MANUSCRIT))
        textos = self.font_textos(self.ambit.currentData(), rellegeix) if self.font_textos else []
        self.nomes_cerca.setEnabled(self.de_la_cerca() is not None)
        if self.nomes_cerca.isChecked() and (trobats := self.de_la_cerca()) is not None:
            textos = [(c, t) for c, t in textos if c in trobats]
        return textos

    def _omple_camps(self, textos: list) -> None:
        """Les claus que hi ha, les més usades primer (el text escrit es conserva)."""
        actual = self.camp.currentText()
        self.camp.blockSignals(True)
        self.camp.clear()
        for nom, n in cr.claus(textos, self.per_escenes(), _es_capitol, self.index):
            self.camp.addItem(f"{nom}", nom)
            self.camp.setItemData(self.camp.count() - 1,
                                  ngettext("{} document", "{} documents", n).format(n), Qt.ItemDataRole.ToolTipRole)
        self.camp.setCurrentIndex(-1)
        self.camp.setEditText(actual)
        self.camp.blockSignals(False)

    def posa_camp(self, clau: str) -> None:
        self.camp.setEditText(clau)
        self.refes()

    def refes(self, rellegeix: bool = False, omple_camps: bool = False) -> None:
        """Torna a agrupar. Sense `rellegeix`, el vault no es torna a mirar (mentre s'escriu)."""
        textos = self._textos(rellegeix)
        self.index.oblida(c for c, _t in textos)
        if omple_camps or rellegeix or not self.camp.count():
            self._omple_camps(textos)
        clau = self.camp.currentText().strip()
        nou = cr.agrupa(textos, clau, self.per_escenes(), _es_capitol, self.ordre.currentData(), self.index) \
            if clau else []
        if clau and self.llista.topLevelItemCount() and _signatura(nou) == _signatura(self.carpetes):
            self.carpetes = nou
            return  # mentre s'escriu, el més habitual: res no ha canviat de carpeta
        oberts = self._oberts()
        actual = self.llista.currentItem()
        actual = actual.text(0) if actual is not None else None
        buida(self.llista)
        if not clau:
            self.carpetes = []
            self.resum.setText(_("Tria un camp per agrupar-hi els documents."))
            return
        self.carpetes = nou
        amb_valor = sum(1 for c in self.carpetes if not c.sense_valor)
        n = cr.total(self.carpetes)
        self.resum.setText(
            ngettext("{} carpeta", "{} carpetes", amb_valor).format(amb_valor) + " · "
            + (ngettext("{} escena o document", "{} escenes o documents", n) if self.per_escenes()
               else ngettext("{} document", "{} documents", n)).format(n))

        def afegeix(pare, c: cr.Carpeta) -> None:
            item = QTreeWidgetItem([c.nom, str(c.total)])
            item.setData(0, ROL_CARPETA, c)
            item.setToolTip(0, _("Doble clic: cerca «{}»").format(c.consulta))
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            f = item.font(0)
            f.setBold(True)
            item.setFont(0, f)
            if pare is None:
                self.llista.addTopLevelItem(item)
            else:
                pare.addChild(item)
            for filla in c.filles:
                afegeix(item, filla)
            for e in c.entrades:
                fill = QTreeWidgetItem(item, [self._nom(e)])
                fill.setData(0, ROL_ENTRADA, e)
                fill.setToolTip(0, self._consell(e))
            item.setExpanded(c.nom in oberts)

        for c in self.carpetes:
            afegeix(None, c)
        if actual is not None:
            trobats = self.llista.findItems(actual, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
            if trobats:
                self.llista.setCurrentItem(trobats[0])

    def _nom(self, e: cr.Entrada) -> str:
        titol = cp.titol_de(e.clau)
        return f"{titol} › {e.escena}" if e.escena else titol

    def _consell(self, e: cr.Entrada) -> str:
        if isinstance(e.clau, Path):
            return relatiu_o_cami(self.vault, e.clau)
        return getattr(e.clau, "relatiu", str(e.clau))

    def _oberts(self) -> set[str]:
        oberts = set()

        def mira(item: QTreeWidgetItem) -> None:
            if item.data(0, ROL_CARPETA) is not None and item.isExpanded():
                oberts.add(item.text(0))
            for i in range(item.childCount()):
                mira(item.child(i))

        for i in range(self.llista.topLevelItemCount()):
            mira(self.llista.topLevelItem(i))
        return oberts

    # -- triar

    def _clic(self, item: QTreeWidgetItem | None, _columna: int = 0) -> None:
        """Un clic a un document l'obre; a una carpeta, només la desplega (el doble clic la cerca)."""
        if item is not None and item.data(0, ROL_ENTRADA) is not None:
            self._tria(item)

    def _tria(self, item: QTreeWidgetItem | None, _columna: int = 0) -> None:
        if item is None:
            return
        e = item.data(0, ROL_ENTRADA)
        if e is not None:
            self.obre.emit(e.clau, e.posicio)
            return
        c = item.data(0, ROL_CARPETA)
        if c is not None:
            self.cerca.emit(c.consulta, self.ambit.currentData(), self.per_escenes())

    def comenca(self) -> None:
        self.refes(rellegeix=True)
        self.camp.setFocus()
        self.camp.lineEdit().selectAll()

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            tecla = event.key()
            if tecla == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            if objecte is self.camp and tecla == Qt.Key.Key_Down and self.llista.topLevelItemCount() \
                    and not self.camp.view().isVisible() and event.modifiers() == Qt.KeyboardModifier.NoModifier:
                self.llista.setFocus()
                if self.llista.currentItem() is None:
                    self.llista.setCurrentItem(self.llista.topLevelItem(0))
                return True
        return super().eventFilter(objecte, event)


def _es_capitol(clau: object) -> bool:
    return isinstance(clau, Capitol)


def _signatura(carpetes: list[cr.Carpeta]) -> tuple:
    return tuple((c.nom, tuple((id(e.clau), e.escena) for e in c.entrades), _signatura(c.filles)) for c in carpetes)
