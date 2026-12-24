"""Taula de resultats (Ctrl+Alt+Y), al lloc de l'editor, com l'outliner (§16 quater).

Una consulta (§16 bis; buida, tots els documents), on, i els camps de la capçalera que fan de
columna. Un clic a una capçalera ordena (el tercer torna a l'ordre de l'arbre), arrossegar-la
canvia l'ordre de les columnes, i Retorn o un doble clic a una fila obre el document. Només
llegeix. El nucli és `noto.nucli.taula`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QAbstractTableModel, QEvent, QModelIndex, QStandardPaths, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QStyle,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .camps import CampLlista
from .carpeta_vault import DialegCarpetaVault
from .desades import BotoDesades, Resum, demana_nom, omple_arbre
from ..i18n import _, ngettext
from ..nucli import carpetes as cr
from ..nucli import cerca_projecte as cp
from ..nucli import fitxer
from ..nucli import taula as tl
from ..nucli.preparat import Preparats
from ..nucli.projecte import Capitol
from ..nucli.vault import relatiu_o_cami
from .estil_panell import vesteix_caixa, vesteix_dialeg

ESPERA_CERCA_MS = 250
ESPERA_PREVIA_MS = 120
AMPLADA_MINIMA, AMPLADA_MAXIMA, AMPLADA_TITOL = 70, 280, 380

# Font: (àmbit, rellegeix, si hi ha consulta) -> [(clau, text)], o None si encara es prepara el vault.
Font = Callable[[str, bool, bool], "list | None"]


class ModelTaula(QAbstractTableModel):
    """Les files, ja ordenades; la primera columna és el títol."""

    def __init__(self, pare=None):
        super().__init__(pare)
        self.columnes: list[str] = []
        self.files: list[tl.Fila] = []
        self.consell: Callable[[tl.Fila], str] = lambda f: f.titol

    def posa(self, columnes: list[str], files: list[tl.Fila]) -> None:
        self.beginResetModel()
        self.columnes, self.files = list(columnes), list(files)
        self.endResetModel()

    def rowCount(self, pare=QModelIndex()) -> int:
        return 0 if pare.isValid() else len(self.files)

    def columnCount(self, pare=QModelIndex()) -> int:
        return 0 if pare.isValid() else 1 + len(self.columnes)

    def data(self, index, rol=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        fila, c = self.files[index.row()], index.column()
        if rol == Qt.ItemDataRole.DisplayRole:
            return fila.valors[c - 1] if c else fila.titol
        if rol == Qt.ItemDataRole.ToolTipRole:
            return fila.valors[c - 1] if c else self.consell(fila)
        return None

    def headerData(self, seccio, orientacio, rol=Qt.ItemDataRole.DisplayRole):
        if orientacio == Qt.Orientation.Horizontal and rol == Qt.ItemDataRole.DisplayRole:
            return self.columnes[seccio - 1] if seccio else _("Títol")
        return None


class DialegExportaTaules(QDialog):
    """Quines taules desades s'exporten: d'entrada, totes."""

    def __init__(self, taules: list[tl.TaulaDesada], parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Exporta les taules"))
        self.taules = taules
        self.llista = QListWidget()
        for t in taules:
            e = QListWidgetItem(t.nom, self.llista)
            e.setToolTip(t.consulta or ", ".join(t.columnes))
            e.setFlags(e.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            e.setCheckState(Qt.CheckState.Checked)
        etiqueta = QLabel(_("&Taules per exportar:"))
        etiqueta.setBuddy(self.llista)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        self.b_exporta = botons.button(QDialogButtonBox.StandardButton.Ok)
        self.b_exporta.setText(_("&Exporta…"))
        botons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("Cancel·la"))
        self.llista.itemChanged.connect(lambda _e: self.b_exporta.setEnabled(bool(self.triades())))
        capsa = QVBoxLayout(self)
        capsa.addWidget(etiqueta)
        capsa.addWidget(self.llista)
        capsa.addWidget(botons)
        vesteix_dialeg(self)

    def triades(self) -> list[tl.TaulaDesada]:
        return [t for i, t in enumerate(self.taules) if self.llista.item(i).checkState() == Qt.CheckState.Checked]


class TaulaResultats(QWidget):
    def childEvent(self, event) -> None:
        vesteix_caixa(event)
        super().childEvent(event)

    obre = Signal(object, object)  # el document i on comença l'escena (o None)
    previa = Signal(object, object)  # la fila triada, amb la vista prèvia: com `obre`, al panell de consulta
    a_la_cerca = Signal()  # la mateixa consulta, a la cerca a tot el projecte
    avis = Signal(str)  # per a la barra d'estat: què s'ha importat o exportat

    def __init__(self, preparats: Preparats | None = None, parent=None):
        super().__init__(parent)
        self.font_textos: Font | None = None
        self.llegeix_desades: Callable[[], list] | None = None
        self.escriu_desades: Callable[[list], object] | None = None
        self.vault: Path | None = None
        self.esperant = False  # la consulta espera que s'acabi la preparació del vault
        self.index = cr.Index(preparats)
        self._cerca = cp.CercaProjecte(preparats)
        self.taula = tl.Taula([])
        self.ordre: str | None = None  # la columna que ordena (`tl.TITOL`, el títol; None, l'arbre)
        self.descendent = False
        self._proposades = True  # les columnes són les proposades: l'usuari encara no n'ha triat
        self._amplades: dict[str, int] = {}
        self.nom_desada = ""  # la taula desada d'on ve la que es veu: el nom que es proposa en desar
        self._mostrat: tuple | None = None

        self.consulta = QLineEdit(clearButtonEnabled=True)
        self.consulta.setPlaceholderText(_("Consulta (buida, tots els documents): tipus=fet AND llocs=Leiden"))
        self.consulta.setToolTip(_("La mateixa sintaxi que la cerca a tot el projecte: text, AND, OR, NOT, "
                                   "camps (estat=pendent, data>1650) i etiquetes (tag:nom)"))
        self.ambit = QComboBox()
        self.ambit.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self._ambit_abans = cp.TOT  # per tornar-hi si no es tria cap carpeta
        self.ambit.addItem(_("A tot el projecte"), cp.TOT)
        self.ambit.addItem(_("Al manuscrit"), cp.MANUSCRIT)
        self.ambit.addItem(_("A les fitxes"), cp.FITXES)
        self.escenes = QCheckBox(_("Per escenes"), toolTip=_(
            "Al manuscrit, una fila per escena, amb els camps que hereten del capítol"))
        self.b_desades = BotoDesades(_("Taules desades"), self._omple_desades)
        self.menu_desades = self.b_desades.menu_desades
        self.b_refes = QToolButton(text="↻", autoRaise=True, toolTip=_("Torna a mirar els documents"))
        self.b_refes.clicked.connect(lambda: self.refes(rellegeix=True))
        self.b_cerca = QToolButton(autoRaise=True, toolTip=_("Mostra-ho a la cerca"))  # la icona, la finestra
        self.b_cerca.setEnabled(False)
        self.b_cerca.clicked.connect(self.a_la_cerca)
        # La fila triada, al panell de consulta, sense deixar la taula (el que hi fa, la finestra).
        self.b_previa = QToolButton(autoRaise=True, checkable=True, toolTip=_(
            "Vista prèvia: la fila triada es mostra al panell de consulta, i un doble clic l'obre a l'editor"))
        self.b_previa.setAccessibleName(_("Vista prèvia"))
        self.b_previa.setStyleSheet(
            "QToolButton:checked { background: palette(highlight); border-radius: 3px; }")
        dalt = QHBoxLayout()
        dalt.addWidget(self.b_desades)
        dalt.addWidget(self.consulta, 1)
        # A sota, i no al costat: amb el panell de consulta obert, la consulta no hi cabia.
        opcions = QHBoxLayout()
        opcions.addWidget(self.ambit)
        opcions.addWidget(self.escenes)
        opcions.addStretch(1)
        for w in (self.b_previa, self.b_cerca, self.b_refes):
            opcions.addWidget(w)
        self.columnes = CampLlista(_("Afegeix una columna…"), suggereix=True)
        self.columnes.setToolTip(_("Els camps de la capçalera que fan de columna"))
        etiqueta = QLabel(_("Columnes:"))
        etiqueta.setBuddy(self.columnes)
        fila = QHBoxLayout()
        fila.addWidget(etiqueta)
        fila.addWidget(self.columnes, 1)
        self.resum = Resum()

        self.model = ModelTaula(self)
        self.model.consell = self._consell
        self.vista = QTreeView()
        self.vista.setRootIsDecorated(False)
        self.vista.setUniformRowHeights(True)
        self.vista.setAlternatingRowColors(True)
        self.vista.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.vista.setModel(self.model)
        self.vista.activated.connect(self._activada)
        self.vista.clicked.connect(self._clicada)
        self.vista.doubleClicked.connect(self._doble_clic)
        self._clic_simple = False
        # Passant per les files amb ↑ ↓, no s'obre cada una.
        self._t_previa = QTimer(self, singleShot=True, interval=ESPERA_PREVIA_MS)
        self._t_previa.timeout.connect(self.previsualitza)
        self.vista.selectionModel().currentRowChanged.connect(lambda *_a: self._demana_previa())
        cap = self.vista.header()
        cap.setStretchLastSection(False)
        cap.setSectionsMovable(True)
        cap.setFirstSectionMovable(False)
        cap.setSectionsClickable(True)
        cap.setSortIndicatorShown(True)
        cap.setSortIndicatorClearable(True)
        cap.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        cap.sortIndicatorChanged.connect(self._ordre_canviat)
        cap.sectionMoved.connect(lambda *_a: self._t_mogudes.start())
        # Refer la capçalera dins del seu propi senyal no és segur: quan acabi.
        self._t_mogudes = QTimer(self, singleShot=True, interval=0)
        self._t_mogudes.timeout.connect(self._columnes_mogudes)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(8, 6, 8, 6)
        capsa.addLayout(dalt)
        capsa.addLayout(opcions)
        capsa.addLayout(fila)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.vista, 1)

        self._t_cerca = QTimer(self, singleShot=True, interval=ESPERA_CERCA_MS)
        self._t_cerca.timeout.connect(self.refes)
        self.consulta.textChanged.connect(lambda _t: self._t_cerca.start())
        self.consulta.textChanged.connect(self._oblida_nom)
        self.consulta.returnPressed.connect(self.refes)
        self.consulta.installEventFilter(self)
        self.ambit.currentIndexChanged.connect(self._ambit_canviat)
        self.escenes.toggled.connect(lambda _b: self.refes(omple_camps=True))
        self.columnes.canviat.connect(self._columnes_canviades)

    # -- dades

    def posa_vault(self, vault: Path | None) -> None:
        """L'àmbit «Al vault de recerca», només si el projecte en té un. Un vault nou queda triat,
        com a les carpetes dinàmiques. Qui el posa torna a fer la taula, si cal."""
        nou = vault is not None and vault != self.vault
        self.vault = vault
        self.ambit.blockSignals(True)
        if vault is None or nou:  # les carpetes triades eren de l'altre
            for i in reversed(range(self.ambit.count())):
                if self.ambit.itemData(i) == cp.VAULT or self.ambit.itemData(i).startswith(tl.PREFIX_CARPETA):
                    self.ambit.removeItem(i)
        if nou:
            self.ambit.addItem(_("Al vault de recerca"), cp.VAULT)
            self.ambit.addItem(_("A la carpeta…"), tl.PREFIX_CARPETA)
            self.ambit.setCurrentIndex(self.ambit.findData(cp.VAULT))
        self._ambit_abans = self.ambit.currentData()
        self.ambit.blockSignals(False)

    def posa_ambit(self, ambit: str) -> bool:
        """Tria l'àmbit sense refer la taula. Una carpeta del vault (`carpeta:Fonts`) ocupa una
        entrada de la llista, que se substitueix en triar-ne una altra. Torna si s'ha pogut."""
        carpeta = tl.carpeta_de(ambit)
        if carpeta is not None and self.vault is None:
            return False
        self.ambit.blockSignals(True)
        if carpeta is not None and self.ambit.findData(ambit) < 0:
            i = self.ambit.findData(cp.VAULT) + 1
            if tl.carpeta_de(self.ambit.itemData(i)) is not None:
                self.ambit.removeItem(i)
            self.ambit.insertItem(i, _("A la carpeta «{}»").format(carpeta.rpartition("/")[2]), ambit)
            self.ambit.setItemData(i, carpeta, Qt.ItemDataRole.ToolTipRole)
        i = self.ambit.findData(ambit)
        self.ambit.setCurrentIndex(i if i >= 0 else self.ambit.findData(self._ambit_abans))
        self._ambit_abans = self.ambit.currentData()
        self.ambit.blockSignals(False)
        self.ambit.setToolTip(tl.carpeta_de(self._ambit_abans) or "")
        return i >= 0

    def _ambit_canviat(self, _i: int) -> None:
        ambit = self.ambit.currentData()
        if ambit == tl.PREFIX_CARPETA:  # «A la carpeta…»: quina?
            triada = self.demana_carpeta(self.vault / (tl.carpeta_de(self._ambit_abans) or ""))
            if triada is None:
                self.posa_ambit(self._ambit_abans)
                return
            relatiu = triada.relative_to(self.vault).as_posix()
            ambit = cp.VAULT if relatiu == "." else tl.PREFIX_CARPETA + relatiu
        self.posa_ambit(ambit)
        self.refes(omple_camps=True)

    def demana_carpeta(self, actual: Path) -> Path | None:
        """La carpeta del vault on es cerca, o None si es cancel·la."""
        dialeg = DialegCarpetaVault(self.vault, "", parent=self, cerca=True)
        dialeg.tria(actual)
        return dialeg.carpeta() if dialeg.exec() == DialegCarpetaVault.DialogCode.Accepted else None

    def segueix_carpeta(self, trasllada: Callable[[Path], Path]) -> None:
        """S'ha mogut o canviat de nom una carpeta del vault: si és la triada (o la conté), la segueix."""
        carpeta = tl.carpeta_de(self.ambit.currentData() or "")
        if carpeta is not None and (nova := trasllada(self.vault / carpeta)) != self.vault / carpeta:
            self.posa_ambit(tl.PREFIX_CARPETA + nova.relative_to(self.vault).as_posix())

    def oblida(self) -> None:
        """Es canvia de projecte: ni consulta, ni columnes, ni files."""
        self.index.oblida()
        self._cerca.oblida()
        self.consulta.blockSignals(True)
        self.consulta.clear()
        self.consulta.blockSignals(False)
        self._t_cerca.stop()
        self.columnes.setText("")
        self._proposades = True
        self.ordre, self.descendent = None, False
        self._amplades.clear()
        self.nom_desada = ""
        self._mostrat = None  # ni les amplades de les columnes que es veien
        self.esperant = False
        self.b_cerca.setEnabled(False)
        self.taula = tl.Taula([])
        self._posa_nom()
        self.resum.clear()
        self._mostra()

    def noms_columnes(self) -> list[str]:
        return tl.sense_repetir(self.columnes.noms())

    def per_escenes(self) -> bool:
        return self.escenes.isChecked() and self.escenes.isEnabled()

    def refes(self, rellegeix: bool = False, omple_camps: bool = False) -> None:
        """Torna a fer la taula. Sense `rellegeix`, el vault no es torna a mirar (mentre s'escriu)."""
        self._t_cerca.stop()
        self.escenes.setEnabled(self.ambit.currentData() in (cp.TOT, cp.MANUSCRIT))
        consulta = self.consulta.text().strip()
        self._posa_nom()
        textos = self.font_textos(self.ambit.currentData(), rellegeix, bool(consulta)) if self.font_textos else []
        self.b_cerca.setEnabled(bool(consulta))
        self.esperant = textos is None
        if textos is None:
            self.taula = tl.Taula(self.noms_columnes())
            self.resum.setText(_("S'estan preparant les notes del vault; la taula es farà quan s'acabi."))
            self._mostra()
            return
        vives = [c for c, _t in textos]
        self.index.oblida(vives)
        self._cerca.oblida(vives)
        if rellegeix or omple_camps or self.columnes.entrada.completer() is None:
            claus = cr.claus(textos, self.per_escenes(), lambda c: isinstance(c, Capitol), self.index)
            self.columnes.posa_completador([nom for nom, _n in claus])
            if self._proposades:
                self.columnes.setText(", ".join(tl.proposa(claus)))
        self.taula = tl.fes(textos, consulta, self.noms_columnes(), self.per_escenes(), self.index, self._cerca)
        n = len(self.taula.files)
        if self.taula.error:
            self.resum.setText(_("No s'entén la consulta: {}").format(self.taula.error))
        elif not n:
            carpeta = tl.carpeta_de(self.ambit.currentData())
            if carpeta is not None and not (self.vault / carpeta).is_dir():
                self.resum.setText(_("La carpeta «{}» ja no és al vault.").format(carpeta))
            else:
                self.resum.setText(_("No s'ha trobat enlloc.") if consulta else _("No hi ha cap document."))
        else:
            self.resum.setText((ngettext("{} escena o document", "{} escenes o documents", n) if self.per_escenes()
                                else ngettext("{} document", "{} documents", n)).format(n))
        self._mostra()

    def _mostra(self) -> None:
        """Porta la taula a la vista, amb l'ordre, les amplades i la fila on s'era."""
        claus = self.taula.columnes
        if self.ordre is not None and self.ordre != tl.TITOL and self.ordre not in claus:
            self.ordre, self.descendent = None, False
        files = tl.ordena(self.taula, self.ordre, self.descendent)
        nou = (list(claus), [(id(f.entrada.clau), f.entrada.posicio, f.titol, f.valors) for f in files])
        if nou != self._mostrat:  # mentre s'escriu, el més habitual és que no canviï res
            cap = self.vista.header()
            if self._mostrat is not None:
                self._amplades.update(self._amplades_actuals())
            actual = self.fila_actual()
            on = self.vista.verticalScrollBar().value()
            self._mostrat = nou
            self.model.posa(claus, files)
            cap.blockSignals(True)
            for i, nom in enumerate([tl.TITOL, *claus]):
                cap.moveSection(cap.visualIndex(i), i)
            cap.blockSignals(False)
            for i, nom in enumerate([tl.TITOL, *claus]):
                if nom not in self._amplades and not files:
                    continue  # sense files no se sap quina li cal
                cap.resizeSection(i, self._amplades.get(nom) or self._amplada_justa(i))
            if actual is not None:
                for i, f in enumerate(files):
                    if f.entrada.clau == actual.entrada.clau and f.entrada.escena == actual.entrada.escena:
                        self.vista.setCurrentIndex(self.model.index(i, 0))
                        break
            self.vista.verticalScrollBar().setValue(on)
        cap = self.vista.header()
        cap.blockSignals(True)
        i = -1 if self.ordre is None else 0 if self.ordre == tl.TITOL else 1 + claus.index(self.ordre)
        cap.setSortIndicator(i, Qt.SortOrder.DescendingOrder if self.descendent else Qt.SortOrder.AscendingOrder)
        cap.blockSignals(False)
        cap.viewport().update()

    def _amplades_actuals(self) -> dict[str, int]:
        """L'amplada de cada columna que es veu. Sense files, només les que ja en tenien una: les
        altres encara no s'han ajustat al que hi ha."""
        cap = self.vista.header()
        return {nom: cap.sectionSize(i) for i, nom in enumerate([tl.TITOL, *self.model.columnes])
                if self.model.files or nom in self._amplades}

    def _amplada_justa(self, columna: int) -> int:
        cap = self.vista.header()
        justa = max(self.vista.sizeHintForColumn(columna), cap.sectionSizeHint(columna)) + 12
        return max(AMPLADA_MINIMA, min(justa, AMPLADA_MAXIMA if columna else AMPLADA_TITOL))

    def _consell(self, f: tl.Fila) -> str:
        clau = f.entrada.clau
        if isinstance(clau, Path):
            return relatiu_o_cami(self.vault, clau)
        return getattr(clau, "relatiu", str(clau))

    def posa_consulta(self, consulta: str, ambit: str, escenes: bool) -> None:
        """La consulta de la cerca a tot el projecte, amb les columnes que hi hagi (sense refer
        la taula: ho fa qui la mostra)."""
        if consulta != self.consulta.text().strip():
            self.nom_desada = ""
        for w in (self.consulta, self.escenes):
            w.blockSignals(True)
        self.consulta.setText(consulta)
        self.escenes.setChecked(escenes)
        for w in (self.consulta, self.escenes):
            w.blockSignals(False)
        self.posa_ambit(ambit)

    # -- columnes i ordre

    def posa_columnes(self, noms: list[str]) -> None:
        self.columnes.setText(", ".join(noms))
        self._columnes_canviades()

    def _columnes_canviades(self, _text: str = "") -> None:
        self._proposades = False
        self.refes()

    def _columnes_mogudes(self) -> None:
        """S'ha arrossegat una capçalera: l'ordre que es veu passa a ser el de les columnes."""
        cap = self.vista.header()
        noms = [self.model.columnes[cap.logicalIndex(v) - 1] for v in range(1, cap.count())]
        if noms != self.model.columnes:
            self.posa_columnes(noms)

    def _ordre_canviat(self, columna: int, ordre: Qt.SortOrder) -> None:
        self.posa_ordre(None if columna < 0 else tl.TITOL if columna == 0 else self.model.columnes[columna - 1],
                        ordre == Qt.SortOrder.DescendingOrder)

    def posa_ordre(self, columna: str | None, descendent: bool = False) -> None:
        self.ordre, self.descendent = columna, descendent and columna is not None
        self._mostra()

    # -- taules desades

    def desades(self) -> list[tl.TaulaDesada]:
        return tl.llegeix_desades(self.llegeix_desades() if self.llegeix_desades else [])

    def actual(self, nom: str = "") -> tl.TaulaDesada:
        """La taula com està ara, per desar-la."""
        return tl.TaulaDesada(nom, self.consulta.text().strip(), self.noms_columnes(), self.ambit.currentData(),
                              self.per_escenes(), self.ordre, self.descendent, self._amplades_actuals())

    def _omple_desades(self) -> None:
        m = self.b_desades.buida()
        m.addAction(_("Desa la taula…"), self.desa_taula).setEnabled(self.escriu_desades is not None)
        desades = self.desades()
        m.addAction(_("Importa taules…"), self.importa_taules).setEnabled(self.escriu_desades is not None)
        m.addAction(_("Exporta les taules…"), self.exporta_taules).setEnabled(bool(desades))
        if not desades:
            return
        m.addSeparator()
        def consell(t):
            return t.consulta or ", ".join(t.columnes)
        omple_arbre(m, desades, self.aplica_taula, consell)
        m.addSeparator()
        omple_arbre(m.addMenu(_("Suprimeix")), desades, lambda t: self.suprimeix_desada(t.nom), consell)

    def _posa_nom(self) -> None:
        """El nom de la desada d'on ve el que es veu, davant del que s'ha trobat."""
        self.resum.posa_nom(self.actual(self.nom_desada), self.desades() if self.nom_desada else [],
                            ("consulta", "ambit", "escenes"))

    def _oblida_nom(self, text: str) -> None:
        """La casella s'ha buidat: el que s'hi escrigui ja no ve de la desada."""
        if not text.strip():
            self.nom_desada = ""

    def desa_taula(self) -> bool:
        """Desa la taula amb un nom (si ja n'hi ha una amb el mateix, pregunta)."""
        if self.escriu_desades is None:
            return False
        nom = cp.nom_desada(self.demana_nom_taula(self.nom_desada or cp.nom_proposat(self.consulta.text())) or "")
        if not nom:
            return False
        desades = self.desades()
        if any(t.nom.casefold() == nom.casefold() for t in desades) and not self.pregunta_sobreescriu_taula(nom):
            return False
        self.escriu_desades([t.a_dict() for t in cp.desa_consulta(desades, self.actual(nom))])
        self.nom_desada = nom
        self._posa_nom()
        return True

    def aplica_taula(self, t: tl.TaulaDesada) -> None:
        self.posa_consulta(t.consulta, t.ambit, t.escenes)
        self.nom_desada = t.nom
        self._proposades = False
        self.columnes.setText(", ".join(t.columnes))
        self.ordre, self.descendent = t.ordre, t.descendent
        self._amplades.update({**self._amplades_actuals(), **t.amplades})
        self._mostrat = None  # que es tornin a posar, encara que les files siguin les mateixes
        self.refes(omple_camps=True)

    def suprimeix_desada(self, nom: str) -> bool:
        if self.escriu_desades is None or not self.pregunta_suprimeix_taula(nom):
            return False
        self.escriu_desades([t.a_dict() for t in cp.suprimeix_consulta(self.desades(), nom)])
        if self.nom_desada.casefold() == nom.casefold():
            self.nom_desada = ""
        self._posa_nom()
        return True

    def demana_nom_taula(self, proposta: str) -> str | None:
        return demana_nom(self, _("Desa la taula"), _("Nom de la taula:"), proposta, self.desades())

    def pregunta_sobreescriu_taula(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Desa la taula"),
                                    _("Ja hi ha una taula «{}». Vols substituir-la?").format(nom)) \
            == QMessageBox.StandardButton.Yes

    def pregunta_suprimeix_taula(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Suprimeix la taula"),
                                    _("Vols suprimir la taula desada «{}»?").format(nom)) \
            == QMessageBox.StandardButton.Yes

    # -- exportar i importar les taules desades

    def exporta_taules(self) -> bool:
        """Desa les taules desades que es triïn en un fitxer, per a un altre projecte o ordinador."""
        desades = self.desades()
        if not desades:
            return False
        triades = self.demana_taules_per_exportar(desades)
        if not triades:
            return False
        desti = self.demana_fitxer_per_exportar(triades)
        if desti is None:
            return False
        try:  # el diàleg ja ha preguntat si se substitueix
            fitxer.desa(desti, tl.exporta(triades), empremta=fitxer.empremta_actual(desti))
        except (OSError, fitxer.ConflicteExtern) as e:
            self.avisa_error(_("Exporta les taules"), _("No s'ha pogut desar «{}»: {}").format(desti.name, e))
            return False
        n = len(triades)
        self.avis.emit(ngettext("S'ha exportat {} taula a «{}».", "S'han exportat {} taules a «{}».", n)
                       .format(n, desti.name))
        return True

    def importa_taules(self) -> bool:
        """Afegeix a les taules desades les d'un fitxer exportat. No en canvia cap sense preguntar-ho."""
        if self.escriu_desades is None:
            return False
        cami = self.demana_fitxer_per_importar()
        if cami is None:
            return False
        titol = _("Importa taules")
        try:
            noves, no_valides = tl.importa(fitxer.llegeix(cami).text)
        except (OSError, UnicodeDecodeError, tl.NoSonTaules) as e:
            motiu = _("no és un fitxer de text UTF-8") if isinstance(e, UnicodeDecodeError) else e
            self.avisa_error(titol, _("No es pot importar «{}»: {}.").format(cami.name, motiu))
            return False
        desades = self.desades()
        substitueix = False
        if conflictes := tl.en_conflicte(desades, noves):
            resposta = self.pregunta_taules_repetides(conflictes)
            if resposta is None:
                return False
            substitueix = resposta
        resultat = tl.fusiona(desades, noves, substitueix)
        canviades = sum(t not in desades for t in resultat)
        if canviades:
            self.escriu_desades([t.a_dict() for t in resultat])
            self._posa_nom()
        text = [ngettext("S'ha importat {} taula.", "S'han importat {} taules.", canviades).format(canviades)
                if canviades else _("Les taules del fitxer ja hi eren.")]
        if no_valides:
            text.append(ngettext("{} no s'ha pogut llegir.", "{} no s'han pogut llegir.", no_valides).format(no_valides))
        if self.vault is None and any(t.ambit == cp.VAULT or tl.carpeta_de(t.ambit) for t in noves):
            text.append(_("N'hi ha que cerquen al vault de recerca, i el projecte no en té cap."))
        self.avis.emit(" ".join(text))
        return True

    def demana_taules_per_exportar(self, desades: list[tl.TaulaDesada]) -> list[tl.TaulaDesada]:
        dialeg = DialegExportaTaules(desades, self)
        return dialeg.triades() if dialeg.exec() == QDialog.DialogCode.Accepted else []

    def demana_fitxer_per_exportar(self, triades: list[tl.TaulaDesada]) -> Path | None:
        carpeta = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        cami, _filtre = QFileDialog.getSaveFileName(
            self, _("Exporta les taules"), str(carpeta / (_("Taules de Noto") + ".json")), self._filtre_fitxers())
        return Path(cami) if cami else None

    def demana_fitxer_per_importar(self) -> Path | None:
        carpeta = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        cami, _filtre = QFileDialog.getOpenFileName(self, _("Importa taules"), carpeta, self._filtre_fitxers())
        return Path(cami) if cami else None

    @staticmethod
    def _filtre_fitxers() -> str:
        return _("Taules de Noto") + " (*.json);;" + _("Tots els fitxers") + " (*)"

    def pregunta_taules_repetides(self, noms: list[str]) -> bool | None:
        """Ja hi ha taules diferents amb aquests noms: True, se substitueixen; False, es conserven
        totes dues; None, no s'importa res."""
        d = QMessageBox(QMessageBox.Icon.Question, _("Importa taules"),
                        _("Ja hi ha taules desades diferents amb aquests noms: {}.").format(
                            ", ".join(f"«{n}»" for n in noms)), parent=self)
        d.setInformativeText(_("Si es conserven totes dues, les importades porten un número al nom."))
        conserva = d.addButton(_("&Conserva totes dues"), QMessageBox.ButtonRole.AcceptRole)
        substitueix = d.addButton(_("&Substitueix"), QMessageBox.ButtonRole.DestructiveRole)
        d.addButton(_("Cancel·la"), QMessageBox.ButtonRole.RejectRole)
        d.setDefaultButton(conserva)
        d.exec()
        return True if d.clickedButton() is substitueix else False if d.clickedButton() is conserva else None

    def avisa_error(self, titol: str, text: str) -> None:
        QMessageBox.warning(self, titol, text)

    # -- navegació

    def fila_actual(self) -> tl.Fila | None:
        i = self.vista.currentIndex()
        return self.model.files[i.row()] if i.isValid() and i.row() < len(self.model.files) else None

    def nom(self) -> str:
        """Com es diu la taula que es veu: el nom de la desada d'on ve o, si no, la consulta."""
        return cp.nom_visible_desada(self.nom_desada) if self.nom_desada else self.consulta.text().strip()

    def selecciona(self, entrada: cr.Entrada) -> None:
        """La fila d'un resultat, si encara hi és."""
        for i, f in enumerate(self.model.files):
            if f.entrada.clau == entrada.clau and f.entrada.escena == entrada.escena:
                self.vista.setCurrentIndex(self.model.index(i, 0))
                return

    # On un sol clic activa (el KDE), amb la vista prèvia només tria la fila: n'obre una el doble clic.

    def _clic_activa(self) -> bool:
        return self.b_previa.isChecked() and bool(self.vista.style().styleHint(
            QStyle.StyleHint.SH_ItemView_ActivateItemOnSingleClick, None, self.vista))

    def _clicada(self, _index: QModelIndex) -> None:
        self._clic_simple = self._clic_activa()  # Qt emet `activated` tot seguit
        self._demana_previa()  # també si ja era la fila triada: el panell pot mostrar una altra cosa

    def _doble_clic(self, index: QModelIndex) -> None:
        if self._clic_activa():
            self._activa(index)

    def _activada(self, index: QModelIndex) -> None:
        clic, self._clic_simple = self._clic_simple, False
        if not clic:
            self._activa(index)

    def _demana_previa(self) -> None:
        if self.b_previa.isChecked():
            self._t_previa.start()

    def previsualitza(self) -> None:
        """La fila triada (o la primera, si no n'hi ha cap), al panell de consulta."""
        self._t_previa.stop()
        if not self.b_previa.isChecked() or not self.model.files:
            return
        if self.fila_actual() is None:
            self.vista.setCurrentIndex(self.model.index(0, 0))
            self._t_previa.stop()
        e = self.fila_actual().entrada
        self.previa.emit(e.clau, e.posicio)

    def _activa(self, index: QModelIndex) -> None:
        self._t_previa.stop()
        if index.isValid():
            e = self.model.files[index.row()].entrada
            self.obre.emit(e.clau, e.posicio)

    def comenca(self) -> None:
        """Es mostra: amb el que hi ha ara al disc, i el teclat a la fila on s'era o a la consulta."""
        self.refes(rellegeix=True)
        (self.vista if self.fila_actual() is not None else self.consulta).setFocus()

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.consulta and event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Down \
                and self.model.files:
            self.vista.setFocus()
            if self.fila_actual() is None:
                self.vista.setCurrentIndex(self.model.index(0, 0))
            return True
        return super().eventFilter(objecte, event)
