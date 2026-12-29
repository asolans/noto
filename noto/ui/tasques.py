"""Tasques del projecte i del vault (Ctrl+Alt+X), un panell del lateral dret (§34).

Tots els `- [ ]` del text, amb el format del connector Tasks d'Obsidian, agrupats per data (les
endarrerides primer), per prioritat, per estat o per document. Es tria d'on són i si es
veuen les pendents, només les començades o les que són per fer, les fetes o totes, i es poden
filtrar. Un clic porta l'editor a la tasca sense treure el teclat de la llista; el doble clic o Retorn hi van. ↻ torna a mirar el vault. El botó dret canvia la
tasca (l'estat, la data, la prioritat): el menú és `omple_menu_tasca`, i qui escriu, la finestra
(`canvia_tasca`). El nucli és `noto.nucli.tasques`.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .carpeta_vault import AmbitCarpeta
from .esquema import buida
from .estil_panell import Desplegable, Pastilla, vesteix
from .etiquetes import TOTS_DOS
from ..i18n import N_, _, ngettext
from ..nucli import canvia_tasca as ct
from ..nucli import cerca_projecte as cp
from ..nucli.consulta_tasques import suma_mesos
from ..nucli import taula as tl
from ..nucli import tasques as tq
from .un_cop import executa
from ..nucli.tasques_lectura import SIGNES

ROL_ENTRADA = Qt.ItemDataRole.UserRole
ROL_GRUP = Qt.ItemDataRole.UserRole + 1
ESPERA_FILTRE_MS = 120
SIGNE_COMENCADA = "◐"

NOMS_GRUPS = {
    tq.DATA_DOLENTA: N_("Amb una data que no existeix"), tq.ENDARRERIDES: N_("Endarrerides"), tq.AVUI: N_("Avui"),
    tq.SETMANA: N_("Els 7 dies següents"), tq.MES_ENDAVANT: N_("Més endavant"), tq.SENSE_DATA: N_("Sense data"),
}

# Font: (rellegeix, àmbit) -> [Entrada], la dona la finestra; None si encara no es pot (els textos
# s'estan preparant: la finestra torna a cridar `refes` quan ja es pot).
Font = Callable[[bool, str], "list[tq.Entrada] | None"]


def omple_menu_tasca(menu: QMenu, e: tq.Entrada, avui: date, obre: Callable[[], object],
                     canvia: Callable[[Callable[[str], str]], object], demana_dies: Callable[[], "int | None"]) -> None:
    """Les accions sobre una tasca. `canvia` rep la funció que torna la línia nova."""
    t = e.tasca
    menu.addAction(_("&Obre la tasca"), obre)
    menu.addSeparator()
    for estat, text in ((tq.FETA, _("Dona-la per &feta")), (tq.PER_FER, _("Torna-la a deixar per f&er")),
                        (tq.COMENCADA, _("Marca-la com a &començada")), (tq.CANCELADA, _("Cance&l·la-la"))):
        if estat != t.estat:
            menu.addAction(text, lambda estat=estat: canvia(lambda l: ct.posa_estat(l, estat, avui)))
    menu.addSeparator()
    if t.oberta:
        camp = ct.camp_per_ajornar(t)
        dia = getattr(t, camp)
        base = max(dia, avui) if dia is not None else avui  # d'una que ja ha passat, a partir d'avui
        submenu = menu.addMenu(_("Posa-hi &venciment") if dia is None and camp == "venciment" else
                               _("&Ajorna el venciment") if camp == "venciment" else _("&Ajorna el dia programat"))

        def posa(nou: date) -> None:
            canvia(lambda l: ct.posa_data(l, camp, nou))

        def altres() -> None:
            if (n := demana_dies()) is not None:
                posa(base + timedelta(days=n))

        opcions = [(ngettext("{} dia", "{} dies", n).format(n), base + timedelta(days=n)) for n in (1, 2, 3)]
        opcions += [(ngettext("{} setmana", "{} setmanes", n).format(n), base + timedelta(days=7 * n)) for n in (1, 2)]
        opcions.append((ngettext("{} mes", "{} mesos", 1).format(1), suma_mesos(base, 1)))
        if dia is None or dia < avui:
            opcions.insert(0, (_("Avui"), avui))
        for text, nou in opcions:
            submenu.addAction(f"{text}  ({nou.isoformat()})", lambda nou=nou: posa(nou))
        submenu.addAction(_("Altres dies…"), altres)
        if dia is not None:
            submenu.addSeparator()
            submenu.addAction(_("Treu la data"), lambda: canvia(lambda l: ct.treu_data(l, camp)))
    prioritats = menu.addMenu(_("&Prioritat"))
    for p, nom in tq.NOMS_PRIORITATS.items():
        a = prioritats.addAction(f"{SIGNES.get(p, '')} {_(nom)}".strip(),
                                 lambda p=p: canvia(lambda l: ct.posa_prioritat(l, p)))
        a.setCheckable(True)
        a.setChecked(p == t.prioritat)


class PanellTasques(AmbitCarpeta, QWidget):
    obre = Signal(object, bool)  # l'entrada, i si s'hi ha d'anar (el teclat a l'editor)
    opcions_canviades = Signal()  # l'usuari ha triat un àmbit o si es veuen les que no tenen data
    tanca = Signal()  # Esc: el teclat torna a l'editor

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_tasques: Font | None = None
        self.omple_menu: Callable[[QMenu, tq.Entrada], None] | None = None  # el botó dret
        self.nom_de: Callable[[object], str] = lambda font: font.titol
        self.avui: Callable[[], date] = date.today
        # None, o el `rellegeix` de la llista que espera que s'acabi la preparació.
        self.esperant: bool | None = None
        self.entrades: list[tq.Entrada] = []
        self._fet: tuple | None = None  # el que es veu ara, per no refer-ho si no ha canviat
        self._plegats: set = set()  # els grups que l'usuari ha plegat

        self.titol = QLabel(_("Tasques"))
        self.b_refes = QToolButton(text="↻", autoRaise=True, toolTip=_("Torna a mirar el projecte i el vault"))
        self.b_refes.clicked.connect(lambda: self.refes(rellegeix=True))
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(self.titol, 1)
        capcalera.addWidget(self.b_refes)

        self.vault: Path | None = None
        self.ambit = Desplegable()
        self.ambit.addItem(_("Al projecte i al vault"), TOTS_DOS)
        self.ambit.addItem(_("Al vault de recerca"), cp.VAULT)
        self.ambit.addItem(_("A la carpeta…"), tl.PREFIX_CARPETA)
        self.ambit.addItem(_("Al projecte"), cp.TOT)
        self._ambit_abans = TOTS_DOS  # per tornar-hi si no es tria cap carpeta
        self.posa_vault(None)
        self.filtre = QLineEdit(placeholderText=_("Filtra les tasques"))
        self.filtre.setClearButtonEnabled(True)
        self.quines = Desplegable()
        self.quines.addItem(_("Pendents"), tq.PENDENTS)
        for estat in (tq.COMENCADA, tq.PER_FER):
            self.quines.addItem(_(tq.NOMS_ESTATS[estat]), estat)
        self.quines.addItem(_("Fetes"), tq.FETES)
        self.quines.addItem(_("Totes"), tq.TOTES)
        self.per = Desplegable()
        self.per.addItem(_("Per data"), tq.PER_DATA)
        self.per.addItem(_("Per prioritat"), tq.PER_PRIORITAT)
        self.per.addItem(_("Per estat"), tq.PER_ESTAT)
        self.per.addItem(_("Per document"), tq.PER_DOCUMENT)
        tria = QHBoxLayout()
        tria.setContentsMargins(0, 0, 0, 0)
        tria.addWidget(self.quines, 1)
        tria.addWidget(self.per, 1)
        self.sense_data = Pastilla(_("Tasques sense data"), toolTip=_(
            "Mostra també les tasques que no tenen venciment ni dia programat"))
        self.sense_data.setChecked(True)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setColumnCount(2)
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.header().setStretchLastSection(False)
        self.llista.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.llista.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.llista.itemClicked.connect(lambda item: self._ves(item, ves=False))
        self.llista.itemActivated.connect(lambda item: self._ves(item, ves=True))
        self.llista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.llista.customContextMenuRequested.connect(self._obre_menu)
        self.llista.itemCollapsed.connect(lambda item: self._plegats.add(item.data(0, ROL_GRUP)))
        self.llista.itemExpanded.connect(lambda item: self._plegats.discard(item.data(0, ROL_GRUP)))

        capsa = QVBoxLayout(self)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.ambit)
        capsa.addWidget(self.filtre)
        capsa.addLayout(tria)
        capsa.addWidget(self.sense_data, 0, Qt.AlignmentFlag.AlignLeft)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)
        vesteix(self, self.titol, self.resum)

        self._t_filtre = QTimer(self, singleShot=True, interval=ESPERA_FILTRE_MS)
        self._t_filtre.timeout.connect(self.omple)
        self.filtre.textChanged.connect(self._t_filtre.start)
        self.ambit.currentIndexChanged.connect(self._ambit_canviat)
        self.sense_data.toggled.connect(self._sense_data_canviat)
        self.quines.currentIndexChanged.connect(lambda _i: self.omple())
        self.per.currentIndexChanged.connect(lambda _i: self.omple())
        self.filtre.installEventFilter(self)
        self.llista.installEventFilter(self)

    def posa_vault(self, vault: Path | None) -> None:
        """L'àmbit només es pot triar si el projecte té un vault; sense, són les del projecte. Un
        vault nou hi entra: es veuen les de tots dos. Qui el posa torna a llegir-les, si cal."""
        nou = vault is not None and vault != self.vault
        self.vault = vault
        self.ambit.setEnabled(vault is not None)
        if nou or vault is None:
            self.posa_ambit(TOTS_DOS if nou else cp.TOT)
            self.ambit.blockSignals(True)
            for i in reversed(range(self.ambit.count())):  # la carpeta triada era de l'altre
                if tl.carpeta_de(self.ambit.itemData(i)) is not None:
                    self.ambit.removeItem(i)
            self.ambit.blockSignals(False)

    def _consell_ambit(self) -> None:
        carpeta = tl.carpeta_de(self.ambit_actual())
        self.ambit.setToolTip(
            _("El projecte no té cap vault de recerca: només hi ha les seves tasques. "
              "Per triar-ne un, Projecte → Vault de recerca…") if self.vault is None
            else carpeta or _("D'on són les tasques que es mostren"))

    def _ambit_triat(self) -> None:
        self.opcions_canviades.emit()
        self.refes()

    def _sense_data_canviat(self, _marcada: bool) -> None:
        self.opcions_canviades.emit()
        self.omple()

    def opcions(self) -> dict:
        """El que es recorda per al projecte: només el que no és el de partida."""
        d = {}
        if self.vault is not None and self.ambit_actual() != TOTS_DOS:
            d["ambit"] = self.ambit_actual()
        if not self.sense_data.isChecked():
            d["sense_data"] = False
        return d

    def posa_opcions(self, d: dict) -> None:
        """Les d'un projecte que s'obre (`opcions`), sense llegir cap tasca."""
        ambit = d.get("ambit")
        if self.vault is not None and not (isinstance(ambit, str) and ambit != tl.PREFIX_CARPETA
                                           and self.posa_ambit(ambit)):
            self.posa_ambit(TOTS_DOS)
        self.sense_data.blockSignals(True)
        self.sense_data.setChecked(d.get("sense_data") is not False)
        self.sense_data.blockSignals(False)

    def ambit_actual(self) -> str:
        """`TOTS_DOS`, `cp.VAULT`, `cp.TOT` o una carpeta (`carpeta:Fonts`); sense vault, sempre el projecte."""
        return self.ambit.currentData() if self.vault is not None else cp.TOT

    def oblida(self) -> None:
        self.entrades = []
        self.esperant = None
        self._fet = None
        self._plegats.clear()
        buida(self.llista)
        self.resum.clear()

    def refes(self, rellegeix: bool = False) -> None:
        """Torna a llegir-les. Sense `rellegeix`, el vault no es torna a mirar (mentre s'escriu)."""
        noves = self.font_tasques(rellegeix, self.ambit_actual()) if self.font_tasques else []
        if noves is None:
            # Si ja s'esperava amb `rellegeix`, s'hi continua esperant.
            self.esperant = bool(rellegeix or self.esperant)
            self.entrades = []
            self._fet = None
            buida(self.llista)
            self.resum.setText(_("S'estan preparant les notes del projecte i del vault; les tasques "
                                 "es mostraran quan s'acabi."))
            return
        self.esperant = None
        self.entrades = noves
        self.omple()

    def omple(self) -> None:
        self._t_filtre.stop()
        avui = self.avui()
        entrades = tq.filtra(self.entrades, self.quines.currentData(), self.filtre.text())
        totes = len(entrades)
        if not self.sense_data.isChecked():
            entrades = tq.filtra(entrades, tq.TOTES, sense_data=False)
        amagades = totes - len(entrades)
        carpeta = tl.carpeta_de(self.ambit_actual())
        perduda = carpeta is not None and not (self.vault / carpeta).is_dir()
        fet = (entrades, self.per.currentData(), avui, amagades, perduda)
        if fet == self._fet:
            return  # mentre s'escriu, el més habitual
        self._fet = fet
        actual = self.actual()
        grups = tq.agrupa(entrades, self.per.currentData(), avui)
        self.llista.blockSignals(True)
        buida(self.llista)
        seleccio, propera = None, None
        for clau, tasques in grups:
            pare = QTreeWidgetItem([f"{self._nom_grup(clau)}  ({len(tasques)})"])
            pare.setData(0, ROL_GRUP, clau)
            lletra = pare.font(0)
            lletra.setBold(True)
            pare.setFont(0, lletra)
            for e in tasques:
                fill = self._fila(pare, e)
                if actual is not None and e.font == actual.font and (
                        e.tasca.linia == actual.tasca.linia or e.tasca.inici == actual.tasca.inici):
                    # De diverses línies iguals, la que és més a prop d'on era; una que ha canviat
                    # (ajornada, amb una altra prioritat), al mateix lloc.
                    distancia = abs(e.tasca.inici - actual.tasca.inici)
                    if propera is None or distancia < propera:
                        seleccio, propera = fill, distancia
            self.llista.addTopLevelItem(pare)
            pare.setFirstColumnSpanned(True)
            pare.setExpanded(clau not in self._plegats)
        if seleccio is not None:
            self.llista.setCurrentItem(seleccio)
        self.llista.blockSignals(False)
        documents = len({e.font for e in entrades})
        sense = ngettext("{} sense data, amagada", "{} sense data, amagades", amagades).format(amagades)
        if perduda:
            self.resum.setText(_("La carpeta «{}» ja no és al vault.").format(carpeta))
        elif entrades:
            self.resum.setText(ngettext("{} tasca", "{} tasques", len(entrades)).format(len(entrades)) + " · "
                               + ngettext("{} document", "{} documents", documents).format(documents)
                               + (f" · {sense}" if amagades else ""))
        elif amagades:
            self.resum.setText(_("Cap tasca amb data.") + f" · {sense}")
        else:
            self.resum.setText(_("Cap tasca. Una tasca és una línia que comença amb «- [ ]».") if not self.entrades
                               else _("Cap tasca amb aquest filtre."))

    def _nom_grup(self, clau) -> str:
        per = self.per.currentData()
        if per == tq.PER_DOCUMENT:
            return self.nom_de(clau)
        noms = {tq.PER_DATA: NOMS_GRUPS, tq.PER_ESTAT: tq.NOMS_ESTATS}.get(per, tq.NOMS_PRIORITATS)
        return _(noms[clau])

    def _fila(self, pare: QTreeWidgetItem, e: tq.Entrada) -> QTreeWidgetItem:
        t = e.tasca
        text = t.visible or _("(sense text)")
        if t.prioritat != tq.NORMAL:
            text = f"{SIGNES[t.prioritat]} {text}"
        if t.estat == tq.COMENCADA:
            text = f"{SIGNE_COMENCADA} {text}"
        dia = t.feta if t.estat == tq.FETA and t.feta else t.quan
        fila = QTreeWidgetItem(pare, [text, dia.isoformat() if dia else ""])
        fila.setData(0, ROL_ENTRADA, e)
        if not t.oberta:
            lletra = fila.font(0)
            lletra.setStrikeOut(True)
            fila.setFont(0, lletra)
        fila.setToolTip(0, self._consell(e))
        fila.setToolTip(1, fila.toolTip(0))
        return fila

    def _consell(self, e: tq.Entrada) -> str:
        t = e.tasca
        linies = [t.visible, self.nom_de(e.font)]
        if t.estat == tq.COMENCADA:
            linies.append(_("Començada"))
        elif t.estat == tq.CANCELADA:
            linies.append(_("Cancel·lada"))
        if t.prioritat != tq.NORMAL:
            linies.append(_(tq.NOMS_PRIORITATS[t.prioritat]))
        for text, dia in ((_("Venciment: {}"), t.venciment), (_("Programada: {}"), t.programada),
                          (_("Inici: {}"), t.inici_previst), (_("Creada: {}"), t.creada),
                          (_("Feta: {}"), t.feta), (_("Cancel·lada: {}"), t.cancelada)):
            if dia is not None:
                linies.append(text.format(dia.isoformat()))
        if t.repeticio:
            linies.append(_("Es repeteix: {}").format(t.repeticio))
        if t.dates_dolentes:
            linies.append(_("Data que no existeix: {}").format(", ".join(t.dates_dolentes)))
        return "\n".join(linies)

    def actual(self) -> tq.Entrada | None:
        item = self.llista.currentItem()
        return item.data(0, ROL_ENTRADA) if item is not None else None

    def menu_contextual(self, item: QTreeWidgetItem | None) -> QMenu | None:
        entrada = item.data(0, ROL_ENTRADA) if item is not None else None
        if entrada is None or self.omple_menu is None:
            return None
        menu = QMenu(self)
        self.omple_menu(menu, entrada)
        return menu

    def _obre_menu(self, pos) -> None:
        if (menu := self.menu_contextual(self.llista.itemAt(pos))) is not None:
            executa(menu, self.llista.viewport().mapToGlobal(pos))

    def _ves(self, item: QTreeWidgetItem | None, ves: bool) -> None:
        if item is not None and (e := item.data(0, ROL_ENTRADA)) is not None:
            self.obre.emit(e, ves)

    def comenca(self, refes: bool = True) -> None:
        """El focus al filtre i, amb `refes`, les torna a llegir mirant el vault."""
        if refes:
            self.refes(rellegeix=True)
        self.filtre.setFocus()
        self.filtre.selectAll()

    def _primera(self) -> QTreeWidgetItem | None:
        """La fila triada o, si no n'hi ha cap, la primera tasca d'un grup desplegat."""
        if (item := self.llista.currentItem()) is not None:
            return item
        for i in range(self.llista.topLevelItemCount()):
            if (grup := self.llista.topLevelItem(i)).isExpanded():
                return grup.child(0)
        return self.llista.topLevelItem(0)

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            tecla = event.key()
            if tecla == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            if objecte is self.filtre and tecla == Qt.Key.Key_Down and self.llista.topLevelItemCount():
                self.llista.setFocus()
                self.llista.setCurrentItem(self._primera())
                return True
            if objecte is self.filtre and tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._t_filtre.isActive():
                    self.omple()
                self._ves(self._primera(), ves=True)
                return True
        return super().eventFilter(objecte, event)
