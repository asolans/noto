"""Panell de marques (Marques → Llista de marques…), al lateral esquerre.

Llista la revisió (CriticMarkup) i les marques per a mi (`%% %%`, `TODO`, `[?]`)
de tot el manuscrit o del document obert, agrupades per capítol. Al vault de
recerca (i en una nota seva oberta), només les marques per a mi, per seguir la
recerca: la revisió és per al text que es compilarà. Moure-s'hi amb
les fletxes porta l'editor a cada marca sense treure el focus de la llista;
Retorn hi va. Els botons accepten, rebutgen o tanquen la marca seleccionada (al
capítol obert i, si cal, l'obren abans), sempre com una edició que es pot desfer.
El nucli és `noto.nucli.revisio`.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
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
from ..i18n import N_, _
from ..nucli import revisio as rv
from ..nucli.anotacions import AFEGIT, COMENTARI, DUBTE, NOTA, RESSALT, SUBSTITUCIO, TODO, TRET

ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_MARCA = Qt.ItemDataRole.UserRole + 1
ROL_ORDINAL = Qt.ItemDataRole.UserRole + 2

TOTES, REVISIO, COMENTARIS, PER_A_MI = "totes", "revisio", "comentaris", "per_a_mi"
NOTES, TODOS, DUBTES = "notes", "todos", "dubtes"  # cada tipus de les marques per a mi, sol
FILTRES = {
    TOTES: set(rv.TIPUS),
    REVISIO: {AFEGIT, TRET, SUBSTITUCIO},
    COMENTARIS: {COMENTARI, RESSALT},
    PER_A_MI: set(rv.PER_A_MI),
    NOTES: {NOTA},
    TODOS: {TODO},
    DUBTES: {DUBTE},
}
NOMS_FILTRES = {
    TOTES: N_("Totes les marques"),
    REVISIO: N_("Revisió (afegit, tret, substitució)"),
    COMENTARIS: N_("Comentaris i ressalts"),
    PER_A_MI: N_("Per a mi (notes, TODO, [?])"),
    NOTES: N_("Només les notes per a mi"),
    TODOS: N_("Només els TODO"),
    DUBTES: N_("Només els dubtes [?]"),
}
# Al vault només hi ha marques per a mi: «totes» ja són aquestes.
FILTRES_VAULT = (TOTES, NOTES, TODOS, DUBTES)
NOMS = {
    AFEGIT: N_("Afegit"), TRET: N_("Tret"), SUBSTITUCIO: N_("Substitució"), COMENTARI: N_("Comentari"),
    RESSALT: N_("Ressalt"), NOTA: N_("Nota"), TODO: "TODO", DUBTE: N_("Dubte"),
}
CONTEXT = 60

# Àmbits: tot el manuscrit, el document obert (un capítol o una nota del vault) i el vault.
MANUSCRIT, OBERT, VAULT = "manuscrit", "obert", "vault"

# Font: (àmbit) -> [(document, text)], la dona la finestra. Un document és un capítol, una
# nota del vault oberta o, a l'àmbit del vault, el camí de la nota.
Font = Callable[[str], list]


def mateix(a, b) -> bool:
    """Si són el mateix document: el mateix objecte o, al vault, el mateix camí."""
    return a is b or (isinstance(a, Path) and a == b)


def _curt(text: str, n: int = CONTEXT) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def descripcio(m: rv.Marca) -> str:
    """Com es veu una marca a la llista: el tipus i el que diu."""
    nom = _(NOMS[m.tipus])
    if m.tipus == SUBSTITUCIO:
        return f"{nom}: {_curt(m.text, CONTEXT // 2)} → {_curt(m.nou, CONTEXT // 2)}"
    if m.tipus == COMENTARI and m.sobre:
        return f"{nom}: {_curt(m.text)}  «{_curt(m.sobre, CONTEXT // 2)}»"
    if m.tipus == DUBTE:
        return f"{nom}: {_curt(m.text)} [?]" if m.text else f"{nom} [?]"
    return f"{nom}: {_curt(m.text)}" if m.text else nom


class PanellMarques(QWidget):
    # capítol, marca, quina és dins del capítol (des de 0), si s'hi ha d'anar (focus a l'editor)
    obre = Signal(object, object, int, bool)
    # capítol, marca, ordinal, accepta (True) o rebutja (False)
    resol = Signal(object, object, int, bool)
    # tot el capítol: accepta (True) o rebutja (False) les revisions
    resol_totes = Signal(object, bool)
    tanca = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_textos: Font | None = None
        # Si un document és del vault (la finestra ho sap) i quin nom se'n veu a la llista.
        self.es_del_vault: Callable[[object], bool] = lambda document: isinstance(document, Path)
        self.nom_de: Callable[[object], str] = lambda document: document.titol
        self.capitols: list[tuple[object, list[rv.Marca]]] = []
        # cada document, mentre no canviï: (text, és del vault, marques)
        self._cau: dict[object, tuple[str, bool, list[rv.Marca]]] = {}

        titol = QLabel(_("Marques"))
        f = QFont()  # només la negreta: la mida segueix la de la interfície
        f.setBold(True)
        titol.setFont(f)
        b_tanca = QToolButton(text="✕", autoRaise=True, toolTip=_("Torna a l'arbre del projecte (Esc)"))
        b_tanca.clicked.connect(self.tanca)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(titol, 1)
        capcalera.addWidget(b_tanca)

        self.ambit = QComboBox()
        self.ambit.addItem(_("A tot el manuscrit"), MANUSCRIT)
        self.ambit.addItem(_("Al document obert"), OBERT)
        self.filtre = QComboBox()
        self._filtre_triat = TOTES  # el que ha triat l'usuari, encara que l'àmbit d'ara no el tingui
        self._omple_filtre()
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.itemActivated.connect(lambda item: self._ves(item, ves=True))
        self.llista.itemClicked.connect(lambda item: self._ves(item, ves=False))
        self.llista.currentItemChanged.connect(lambda *_a: self._botons())
        self.llista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.llista.customContextMenuRequested.connect(self._menu)

        self.b_accepta = QPushButton(_("Accepta"), toolTip=_(
            "Accepta el canvi; el comentari, el ressalt o la marca per a mi es tanquen (Ctrl+Alt+A a l'editor)"))
        self.b_rebutja = QPushButton(_("Rebutja"), toolTip=_("Torna al text d'abans del canvi (Ctrl+Alt+R a l'editor)"))
        self.b_totes = QPushButton(_("Totes…"), toolTip=_("Accepta o rebutja totes les revisions del capítol"))
        menu_totes = QMenu(self.b_totes)
        menu_totes.addAction(_("Accepta totes les revisions del capítol"), lambda: self._totes(True))
        menu_totes.addAction(_("Rebutja totes les revisions del capítol"), lambda: self._totes(False))
        self.b_totes.setMenu(menu_totes)
        self.b_accepta.clicked.connect(lambda: self._resol(True))
        self.b_rebutja.clicked.connect(lambda: self._resol(False))
        botons = QHBoxLayout()
        botons.setContentsMargins(0, 0, 0, 0)
        for b in (self.b_accepta, self.b_rebutja, self.b_totes):
            botons.addWidget(b)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(6, 4, 6, 4)
        capsa.setSpacing(4)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.ambit)
        capsa.addWidget(self.filtre)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)
        capsa.addLayout(botons)

        self.ambit.currentIndexChanged.connect(self._ambit_canviat)
        self.filtre.currentIndexChanged.connect(self._filtre_canviat)
        self.llista.installEventFilter(self)
        self._navegant = False
        self.llista.currentItemChanged.connect(self._actual_canviat)
        self._botons()

    # -- dades

    def _omple_filtre(self) -> None:
        """Els filtres de l'àmbit d'ara. Si no té el que s'havia triat (la revisió, al vault),
        totes les marques; en tornar a un àmbit que el té, hi torna."""
        claus = FILTRES_VAULT if self.ambit.currentData() == VAULT else tuple(FILTRES)
        self.filtre.blockSignals(True)
        self.filtre.clear()
        for clau in claus:
            self.filtre.addItem(_(NOMS_FILTRES[clau]), clau)
        self.filtre.setCurrentIndex(max(0, self.filtre.findData(self._filtre_triat)))
        self.filtre.blockSignals(False)

    def _ambit_canviat(self) -> None:
        self._omple_filtre()
        self.refes()

    def _filtre_canviat(self) -> None:
        self._filtre_triat = self.filtre.currentData()
        self.refes()

    def posa_vault(self, vault: Path | None) -> None:
        """L'àmbit «Al vault de recerca», només si el projecte en té un."""
        index = self.ambit.findData(VAULT)
        if vault is not None and index < 0:
            self.ambit.addItem(_("Al vault de recerca"), VAULT)
        elif vault is None and index >= 0:
            self.ambit.removeItem(index)

    def _troba(self, document, text: str) -> list[rv.Marca]:
        vault = self.es_del_vault(document)
        desat = self._cau.get(document)
        if desat is None or desat[0] != text or desat[1] != vault:
            desat = (text, vault, rv.troba(text, vault=vault))
            self._cau[document] = desat
        return desat[2]

    def oblida(self) -> None:
        self._cau.clear()
        self.capitols = []
        buida(self.llista)
        self.resum.clear()
        self._botons()

    def refes(self, conserva: tuple[object, int] | None = None) -> None:
        """Torna a llegir les marques. Amb `conserva` (capítol, ordinal), deixa seleccionada
        la que ara ocupa aquell lloc (després de resoldre'n una, la següent)."""
        if conserva is None:
            item = self.llista.currentItem()
            if item is not None and item.data(0, ROL_MARCA) is not None:
                conserva = (item.data(0, ROL_ELEMENT), item.data(0, ROL_ORDINAL))
        self.llista.blockSignals(True)
        buida(self.llista)
        self.capitols = []
        textos = self.font_textos(self.ambit.currentData()) if self.font_textos else []
        recompte: Counter = Counter()
        seleccio = None
        for capitol, text in textos:
            marques = self.filtra(self._troba(capitol, text))
            if not marques:
                continue
            self.capitols.append((capitol, marques))
            recompte.update(m.tipus for m in marques)
            pare = QTreeWidgetItem([f"{self.nom_de(capitol)}  ({len(marques)})"])
            pare.setData(0, ROL_ELEMENT, capitol)
            f = pare.font(0)
            f.setBold(True)
            pare.setFont(0, f)
            for i, m in enumerate(marques):
                fill = QTreeWidgetItem(pare, [descripcio(m)])
                fill.setData(0, ROL_ELEMENT, capitol)
                fill.setData(0, ROL_MARCA, m)
                fill.setData(0, ROL_ORDINAL, i)
                inici = text.rfind("\n", 0, m.inici) + 1
                fi = text.find("\n", m.fi)
                linia = _curt(text[inici : fi if fi >= 0 else len(text)], 200)
                fill.setToolTip(0, _("Línia {}: {}").format(m.linia, linia))
            self.llista.addTopLevelItem(pare)
            pare.setExpanded(True)
            if conserva is not None and mateix(conserva[0], capitol):
                seleccio = pare.child(min(conserva[1], pare.childCount() - 1))
        if seleccio is not None:
            self.llista.setCurrentItem(seleccio)
        self.llista.blockSignals(False)
        if recompte:
            parts = [f"{_(NOMS[t])}: {recompte[t]}" for t in rv.TIPUS if recompte[t]]
            self.resum.setText(" · ".join(parts))
        else:
            self.resum.setText(_("Cap marca."))
        self._botons()

    def filtra(self, marques: list[rv.Marca]) -> list[rv.Marca]:
        """Les marques que es veuen amb el filtre de tipus d'ara."""
        tipus = FILTRES[self.filtre.currentData()]
        return [m for m in marques if m.tipus in tipus]

    def actual(self) -> tuple[object, rv.Marca, int] | None:
        item = self.llista.currentItem()
        if item is None or item.data(0, ROL_MARCA) is None:
            return None
        return item.data(0, ROL_ELEMENT), item.data(0, ROL_MARCA), item.data(0, ROL_ORDINAL)

    def capitol_actual(self):
        item = self.llista.currentItem()
        return item.data(0, ROL_ELEMENT) if item is not None else None

    # -- accions

    def _botons(self) -> None:
        a = self.actual()
        self.b_accepta.setEnabled(a is not None)
        self.b_accepta.setText(_("Accepta") if a is None or a[1].tipus in rv.REVISIO else _("Tanca"))
        self.b_rebutja.setEnabled(a is not None and a[1].tipus in rv.REVISIO)
        capitol = self.capitol_actual()
        self.b_totes.setEnabled(capitol is not None and any(
            m.tipus in rv.REVISIO for c, ms in self.capitols if mateix(c, capitol) for m in ms))

    def _ves(self, item: QTreeWidgetItem | None, ves: bool) -> None:
        if item is None:
            return
        if item.data(0, ROL_MARCA) is None:
            if item.childCount() == 0:
                return
            item = item.child(0)
            self.llista.setCurrentItem(item)
        self.obre.emit(item.data(0, ROL_ELEMENT), item.data(0, ROL_MARCA), item.data(0, ROL_ORDINAL), ves)

    def _actual_canviat(self, actual, _abans) -> None:
        if self._navegant and actual is not None and actual.data(0, ROL_MARCA) is not None:
            self._ves(actual, ves=False)

    def _resol(self, accepta: bool) -> None:
        a = self.actual()
        if a is not None:
            self.resol.emit(a[0], a[1], a[2], accepta)

    def _totes(self, accepta: bool) -> None:
        capitol = self.capitol_actual()
        if capitol is not None:
            self.resol_totes.emit(capitol, accepta)

    def _menu(self, pos) -> None:
        a = self.actual()
        if a is None:
            return
        menu = QMenu(self)
        if a[1].tipus in rv.REVISIO:
            menu.addAction(_("Accepta"), lambda: self._resol(True))
            menu.addAction(_("Rebutja"), lambda: self._resol(False))
        else:
            menu.addAction(_("Tanca la marca"), lambda: self._resol(True))
        if not self.es_del_vault(a[0]):
            menu.addSeparator()
            menu.addAction(_("Accepta totes les revisions del capítol"), lambda: self._totes(True))
            menu.addAction(_("Rebutja totes les revisions del capítol"), lambda: self._totes(False))
        menu.exec(self.llista.viewport().mapToGlobal(pos))

    def comenca(self) -> None:
        self.refes()
        self.llista.setFocus()
        if self.llista.currentItem() is None and self.llista.topLevelItemCount():
            primer = self.llista.topLevelItem(0)
            self.llista.setCurrentItem(primer.child(0) if primer.childCount() else primer)

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.llista and event.type() == QEvent.Type.KeyPress:
            tecla = event.key()
            if tecla == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            self._navegant = True
            try:
                self.llista.keyPressEvent(event)
            finally:
                self._navegant = False
            return True
        return super().eventFilter(objecte, event)
