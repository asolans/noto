"""La barra d'eines: quins botons hi ha de fàbrica i la pestanya de Preferències per canviar-los.

Una barra és una llista d'identificadors d'acció, amb `|` (un separador: comença un grup) i `>`
(empeny el que ve després cap a la dreta). Es desa a `[barra]` de `noto.ini` (`accions`, `estil`
i `amb_text`), i la construeix `FinestraPrincipal._omple_barra`.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _
from . import icones
from .estil_panell import Desplegable

SEPARADOR, EMPENY = "|", ">"
BARRA_PER_DEFECTE = (
    "arbre", "|", "enrere", "endavant", "|", "nou_capitol", "nova_fitxa", "nova_idea", "|",
    "cerca", "cerca_projecte", "paleta", "|", "outliner", "concentracio", "consulta", "|",
    "desa_composicio", "restaura_composicio", "|", "envia_copia_correu", "|",
    "maquina_escriure", "enfocament", "|", "corrector", "tria_idioma", "|", "taula", "tasques",
    ">", "metadades",
)
# Els que porten el text al costat de la icona encara que la barra sigui només d'icones.
AMB_TEXT_PER_DEFECTE = "taula"
ICONES, ICONES_I_TEXT, TEXT = "icones", "icones_i_text", "text"
ESTILS = (ICONES, ICONES_I_TEXT, TEXT)
# Les accions que tenen una icona amb un altre nom que el seu identificador.
NOM_ICONA = {
    "llegeix_document": "veure", "tanca_document": "tanca", "exporta_document": "exporta",
    "nou_projecte": "carpeta_nova", "desa_projecte_com": "copia_a", "obre_projecte": "carpeta_oberta", "versions": "historic", "edita_tancat": "candau",
    "llista_marques": "lateral_marques", "rebutja_marca": "tanca", "canvia_titol": "llapis",
    "aparicions": "lateral_aparicions", "metadades_escena": "panell_metadades",
    "mou_escena_capitol": "mou_a", "consulta_document": "consulta", "ves_a": "document",
}


def nom_icona(id_: str) -> str:
    return NOM_ICONA.get(id_, id_)


def nom_net(text: str) -> str:
    """El text d'una acció del menú, sense la tecla d'accés, la pista (`\t**`) ni els punts suspensius."""
    return text.split("\t")[0].replace("&&", "\0").replace("&", "").replace("\0", "&").rstrip("…")


def parteix(text: str) -> list[str]:
    """«arbre, |, cerca» → els identificadors, sense els buits."""
    return [i for i in (t.strip() for t in text.split(",")) if i]


def accions_de(text: str) -> list[str]:
    """La barra que diu la preferència `barra_accions`; buida, la de fàbrica."""
    return parteix(text) or list(BARRA_PER_DEFECTE)


class AccioDeBarra(QAction):
    """El representant, a la barra, d'una acció que no hi és de fàbrica: la seva icona i el seu
    consell poden ser d'un altre lloc (un menú, la barra del document), i aquí en tenen de propis.

    Es fa quan el clic ja ha acabat: l'acció pot refer la barra (Preferències) i esborrar el botó."""

    def __init__(self, original: QAction, parent=None):
        super().__init__(parent)
        self.original = original
        self.setObjectName(original.objectName())
        self._segueix()
        original.changed.connect(self._segueix)
        self.triggered.connect(self._fes, Qt.ConnectionType.QueuedConnection)

    def _segueix(self) -> None:
        a = self.original
        self.setText(nom_net(a.text()).replace("&", "&&"))
        self.setCheckable(a.isCheckable())
        self.setChecked(a.isChecked())
        self.setEnabled(a.isEnabled())

    def _fes(self) -> None:
        self.original.trigger()
        self._segueix()  # si l'acció no ha canviat d'estat, el botó tampoc

    def deixa(self) -> None:
        """Abans d'esborrar-la: ja no segueix l'original."""
        self.original.changed.disconnect(self._segueix)


class PestanyaBarra(QWidget):
    """Les accions que hi ha i les de la barra, en ordre. `canviada` surt a cada canvi."""

    canviada = Signal()

    def __init__(self, accions=(), parent=None):
        """`accions` són tuples que comencen amb (identificador, nom), com a la pestanya Dreceres."""
        super().__init__(parent)
        self._noms = {a[0]: nom_net(a[1]) for a in accions}
        self._omplint = False

        self.filtre = QLineEdit(placeholderText=_("Filtra les accions"), clearButtonEnabled=True)
        self.filtre.textChanged.connect(self._filtra)
        self.disponibles = QListWidget()
        self.disponibles.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.disponibles.itemDoubleClicked.connect(lambda _i: self.afegeix())
        self.llista = QListWidget()
        self.llista.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.llista.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.llista.setToolTip(_("Arrossega els botons per canviar-ne l'ordre"))
        self.llista.itemDoubleClicked.connect(lambda _i: self.treu())
        self.llista.itemChanged.connect(self._avisa)
        self.llista.model().rowsMoved.connect(self._avisa)

        for llista in (self.disponibles, self.llista):
            llista.setIconSize(QSize(18, 18))
            llista.setTextElideMode(Qt.TextElideMode.ElideRight)
            llista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            llista.setMinimumHeight(280)

        def boto(text: str, fn, consell: str = "") -> QPushButton:
            b = QPushButton(text, toolTip=consell, autoDefault=False)
            b.clicked.connect(lambda: fn())
            return b

        self.b_afegeix = boto(_("Afegeix →"), self.afegeix)
        self.b_treu = boto(_("← Treu"), self.treu)
        self.b_amunt = boto(_("Amunt"), lambda: self.mou(-1))
        self.b_avall = boto(_("Avall"), lambda: self.mou(1))
        self.b_separador = boto(_("Separador"), lambda: self._insereix([SEPARADOR]),
                                _("Comença un grup nou de botons"))
        self.b_empeny = boto(_("A la dreta"), lambda: self._insereix([EMPENY]),
                             _("Empeny els botons que venen després cap a l'extrem dret de la barra"))
        self.b_fabrica = boto(_("Torna a la barra de fàbrica"), self.fabrica)
        self.estil = Desplegable()
        self.estil.addItem(_("Icones, i text als marcats"), ICONES)
        self.estil.addItem(_("Icones i text a tots"), ICONES_I_TEXT)
        self.estil.addItem(_("Només text"), TEXT)
        self.estil.currentIndexChanged.connect(self._avisa)

        mig = QVBoxLayout()
        mig.addStretch()
        for b in (self.b_afegeix, self.b_treu, self.b_amunt, self.b_avall, self.b_separador, self.b_empeny):
            mig.addWidget(b)
        mig.addStretch()
        graella = QGridLayout()
        graella.addWidget(QLabel(_("Accions:")), 0, 0)
        graella.addWidget(QLabel(_("A la barra (marcats, amb text):")), 0, 2)
        graella.addWidget(self.filtre, 1, 0)
        graella.addWidget(self.disponibles, 2, 0)
        graella.addLayout(mig, 1, 1, 2, 1)
        graella.addWidget(self.llista, 1, 2, 2, 1)
        graella.setColumnStretch(0, 1)
        graella.setColumnStretch(2, 1)
        self.falten = QLabel(wordWrap=True)
        peu = QHBoxLayout()
        peu.addWidget(QLabel(_("Botons:")))
        peu.addWidget(self.estil)
        peu.addStretch()
        peu.addWidget(self.b_fabrica)
        capsa = QVBoxLayout(self)
        capsa.addLayout(graella)
        capsa.addWidget(self.falten)
        capsa.addLayout(peu)

    # ------------------------------------------------------------ valors

    def mostra(self, accions: str, estil: str, amb_text: str) -> None:
        """Els valors de les preferències `barra_accions`, `barra_estil` i `barra_amb_text`."""
        self._omplint = True
        self._amb_text = set(parteix(amb_text))
        self.estil.setCurrentIndex(max(0, self.estil.findData(estil)))
        self.llista.clear()
        for id_ in accions_de(accions):
            self.llista.addItem(self._element(id_))
        self._omplint = False
        self._refresca()

    def ids(self) -> list[str]:
        return [self.llista.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.llista.count())]

    def accions(self) -> str:
        """Buit si és la de fàbrica (o si no hi queda cap botó: per no veure la barra, s'amaga)."""
        ids = self.ids()
        if ids == list(BARRA_PER_DEFECTE) or not any(i not in (SEPARADOR, EMPENY) for i in ids):
            return ""
        return ", ".join(ids)

    def valor_estil(self) -> str:
        return self.estil.currentData()

    def amb_text(self) -> str:
        """Els marcats. D'un que ara no és a la barra es recorda si en duia, per si hi torna."""
        return ", ".join(sorted(self._amb_text))

    # ------------------------------------------------------------ canvis

    def afegeix(self) -> None:
        self._insereix([i.data(Qt.ItemDataRole.UserRole) for i in self.disponibles.selectedItems() if not i.isHidden()])

    def treu(self) -> None:
        fila = self.llista.currentRow()
        if fila >= 0:
            self.llista.model().removeRow(fila)
            self._avisa()

    def mou(self, pas: int) -> None:
        fila = self.llista.currentRow()
        if fila >= 0 and 0 <= fila + pas < self.llista.count():
            self.llista.insertItem(fila + pas, self.llista.takeItem(fila))
            self.llista.setCurrentRow(fila + pas)
            self._avisa()

    def fabrica(self) -> None:
        self.mostra("", ICONES, AMB_TEXT_PER_DEFECTE)
        self.canviada.emit()

    def hi_es(self, id_: str) -> bool:
        return id_ in self.ids()

    def posa(self, id_: str, visible: bool) -> None:
        """Posa el botó en un grup propi, al lloc on va de fàbrica, o el treu, amb el separador que sobra."""
        ids = self.ids()
        if visible == (id_ in ids):
            return
        if visible:
            abans = BARRA_PER_DEFECTE[:BARRA_PER_DEFECTE.index(id_)] if id_ in BARRA_PER_DEFECTE else ()
            i = max((n + 1 for n, x in enumerate(ids) if x in abans and x not in (SEPARADOR, EMPENY)), default=0)
            nous = [SEPARADOR] * (i > 0) + [id_] + [SEPARADOR] * (i < len(ids) and ids[i] not in (SEPARADOR, EMPENY))
            ids[i:i] = nous
        else:
            i = ids.index(id_)
            del ids[i]
            if i < len(ids) and ids[i] == SEPARADOR and (i == 0 or ids[i - 1] == SEPARADOR):
                del ids[i]
        self.mostra(", ".join(ids), self.valor_estil(), self.amb_text())
        self.canviada.emit()

    def _insereix(self, ids: list[str]) -> None:
        """Després del botó triat o, si no n'hi ha cap, al final."""
        if not ids:
            return
        fila = self.llista.currentRow()
        fila = self.llista.count() if fila < 0 else fila + 1
        for n, id_ in enumerate(ids):
            self.llista.insertItem(fila + n, self._element(id_))
        self.llista.setCurrentRow(fila + len(ids) - 1)
        self._avisa()

    def _avisa(self, *_args) -> None:
        if self._omplint:
            return
        for i in range(self.llista.count()):
            item = self.llista.item(i)
            if item.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                id_ = item.data(Qt.ItemDataRole.UserRole)
                marcat = item.checkState() == Qt.CheckState.Checked
                (self._amb_text.add if marcat else self._amb_text.discard)(id_)
        self._refresca()
        self.canviada.emit()

    # ------------------------------------------------------------ vista

    def _icona(self, id_: str) -> QIcon:
        return icones.icona(nom_icona(id_), self.palette().color(QPalette.ColorRole.Text))

    def _element(self, id_: str) -> QListWidgetItem:
        text = {SEPARADOR: _("— Separador —"), EMPENY: _("→ A la dreta →")}.get(id_, self._noms.get(id_, id_))
        item = QListWidgetItem(text)
        item.setSizeHint(QSize(0, max(24, self.fontMetrics().height() + 6)))
        item.setToolTip(text)
        item.setData(Qt.ItemDataRole.UserRole, id_)
        flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDragEnabled
        if id_ not in (SEPARADOR, EMPENY):
            item.setIcon(self._icona(id_))
            if icones.existeix(nom_icona(id_)):  # sense icona, sempre hi va el text
                flags |= Qt.ItemFlag.ItemIsUserCheckable
                item.setCheckState(Qt.CheckState.Checked if id_ in self._amb_text else Qt.CheckState.Unchecked)
        item.setFlags(flags)
        return item

    def _refresca(self) -> None:
        """Les accions que encara no són a la barra, i quins botons de fàbrica hi falten."""
        posats = set(self.ids())
        self.disponibles.clear()
        for id_, nom in self._noms.items():
            if id_ not in posats:
                item = QListWidgetItem(self._icona(id_), nom)
                item.setSizeHint(QSize(0, max(24, self.fontMetrics().height() + 6)))
                item.setToolTip(nom)
                item.setData(Qt.ItemDataRole.UserRole, id_)
                self.disponibles.addItem(item)
        self._filtra()
        falten = [self._noms[i] for i in BARRA_PER_DEFECTE if i in self._noms and i not in posats]
        self.falten.setText(_("De fàbrica i ara no hi són: {}.").format(", ".join(falten)) if falten else "")
        self.falten.setVisible(bool(falten))

    def _filtra(self, *_args) -> None:
        text = self.filtre.text().strip().casefold()
        for i in range(self.disponibles.count()):
            item = self.disponibles.item(i)
            item.setHidden(text not in item.text().casefold())

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and hasattr(self, "falten"):  # un altre tema
            self._omplint = True
            for llista in (self.disponibles, self.llista):
                for i in range(llista.count()):
                    item = llista.item(i)
                    if item.data(Qt.ItemDataRole.UserRole) not in (SEPARADOR, EMPENY):
                        item.setIcon(self._icona(item.data(Qt.ItemDataRole.UserRole)))
            self._omplint = False
