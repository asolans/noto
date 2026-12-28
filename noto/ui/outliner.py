"""Outliner: el manuscrit en una taula, un capítol o una escena per fila (P7).

Les columnes són el títol, les metadades (`01 - Format.md`, §12), les paraules,
l'objectiu i si el capítol és tancat; l'usuari tria quines es veuen (`AMAGADES`, les que
no, de fàbrica) i la sinopsi es pot llegir sencera, en diverses línies. Les escenes
mostren en gris el que hereten del capítol. A dalt es tria la vista: el *manuscrit* o la
*línia temporal* (§26), les escenes en una llista plana, per la data de la història
(`noto.nucli.cronologia`). Es pot filtrar (text, estat, POV, personatge, lloc), ordenar
per qualsevol columna i editar cada cel·la: el canvi no s'escriu aquí, sinó que s'emet
amb `canvi` perquè la finestra l'apliqui.
"""

from __future__ import annotations

import html
import json

from PySide6.QtCore import QItemSelectionModel, QLocale, QRect, QSize, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QFontMetrics, QIntValidator, QPalette, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import cessio
from ..nucli import cronologia as cr
from ..nucli import metadades as md
from ..nucli import sinopsi as sn
from ..nucli.historia import Noms
from ..nucli.noms import normalitza
from ..nucli.projecte import Capitol, Projecte
from . import icones, temes
from .camps import TriaEstat
from .estil_panell import Desplegable, vesteix, vesteix_cella
from .pla import SINOPSI, TITOL, VistaPla
from .safata import FranjaSafata

(COL_TITOL, COL_ESTAT, COL_POV, COL_LLOC, COL_DATA, COL_PERSONATGES, COL_SINOPSI,
 COL_PARAULES, COL_OBJECTIU, COL_TANCAT) = range(10)
CAMPS = {COL_ESTAT: "estat", COL_POV: "pov", COL_LLOC: "lloc", COL_DATA: "data",
         COL_PERSONATGES: "personatges", COL_SINOPSI: "sinopsi"}
PLA, MANUSCRIT, TEMPS = "pla", "manuscrit", "temps"  # les vistes; es desen amb aquests noms
# Com es desa cada columna a la configuració (l'ordre pot canviar; la clau, no).
CLAUS = {COL_TITOL: "titol", **CAMPS, COL_PARAULES: "paraules", COL_OBJECTIU: "objectiu", COL_TANCAT: "tancat"}
# De fàbrica, sense les dues menys necessàries: totes no caben entre els dos laterals, i la
# sinopsi quedava en no res («tancat» ja el diu el cadenat del títol).
AMAGADES = frozenset({COL_LLOC, COL_TANCAT})
AMPLADES = {COL_TITOL: 190, COL_ESTAT: 80, COL_POV: 70, COL_LLOC: 100, COL_DATA: 85, COL_PERSONATGES: 105,
            COL_PARAULES: 70, COL_OBJECTIU: 105, COL_TANCAT: 60}  # la sinopsi, el que queda
MIN_SINOPSI = 180

ROL_CAPITOL = Qt.ItemDataRole.UserRole + 10
ROL_ESCENA = Qt.ItemDataRole.UserRole + 11  # índex de l'escena, o None per al capítol
ROL_PROPI = Qt.ItemDataRole.UserRole + 12  # el valor que es pot editar (sense herència)
ROL_ORDENA = Qt.ItemDataRole.UserRole + 13
ROL_EFECTIU = Qt.ItemDataRole.UserRole + 14  # el valor que compta per filtrar (amb herència)
ROL_HERETAT = Qt.ItemDataRole.UserRole + 15  # es pinta atenuat, amb el color del tema d'ara
ROL_NOMS = Qt.ItemDataRole.UserRole + 16  # el POV, els personatges o el lloc, pel títol de la fitxa
ROL_CEDIT = Qt.ItemDataRole.UserRole + 17  # al títol: cert si el capítol és cedit a la Pi (§29)

TOTS = "\0tots"
SENSE = "\0sense"
SENSE_SINOPSI, SENSE_TEXT = "sinopsi", "text"  # el filtre dels buits


def _capcaleres() -> list[str]:
    return [_("Títol"), _("Estat"), _("POV"), _("Lloc"), _("Data"), _("Personatges"), _("Sinopsi"),
            _("Paraules"), _("Objectiu"), _("Bloquejat")]


class _Filtre(QSortFilterProxyModel):
    def __init__(self, pare):
        super().__init__(pare)
        self.paraules: list[str] = []
        self.estat = TOTS
        self.pov = TOTS
        self.personatge = TOTS
        self.lloc = TOTS
        self.buits = TOTS
        self.setRecursiveFilteringEnabled(True)  # un capítol es veu si en passa alguna escena
        self.setSortRole(ROL_ORDENA)

    def filterAcceptsRow(self, fila: int, pare) -> bool:
        model = self.sourceModel()
        valor = lambda col: model.index(fila, col, pare).data(ROL_EFECTIU) or ""
        if self.estat != TOTS and valor(COL_ESTAT) != ("" if self.estat == SENSE else self.estat):
            return False
        noms = lambda col: model.index(fila, col, pare).data(ROL_NOMS) or []
        for triat, cols in ((self.pov, (COL_POV,)), (self.lloc, (COL_LLOC,)),
                            (self.personatge, (COL_POV, COL_PERSONATGES))):  # el POV també hi surt (§18 bis)
            if triat == TOTS:
                continue
            hi_son = [n for c in cols for n in noms(c)]
            if (hi_son if triat == SENSE else triat not in hi_son):
                return False
        if self.buits == SENSE_SINOPSI and model.index(fila, COL_SINOPSI, pare).data(ROL_PROPI):
            return False
        if self.buits == SENSE_TEXT:
            primer = model.index(fila, 0, pare)
            capitol, escena = primer.data(ROL_CAPITOL), primer.data(ROL_ESCENA)
            total, per_escena = capitol.recompte() if capitol is not None else (0, [])
            if total if escena is None else escena < len(per_escena) and per_escena[escena]:
                return False
        if self.paraules:
            text = normalitza(" ".join(str(model.index(fila, c, pare).data() or "") for c in range(COL_PARAULES)))
            if not all(p in text for p in self.paraules):
                return False
        return True

    def refes(self) -> None:
        if hasattr(self, "beginFilterChange"):  # Qt 6.10 o posterior
            self.beginFilterChange()
            self.endFilterChange()
        else:  # el PySide6 6.8 de Debian 13 (el paquet .deb)
            self.invalidateFilter()


class _CompletaLlista(QCompleter):
    """Compleció d'una llista separada per comes (els personatges): completa el nom que
    s'està escrivint, després de l'última coma, i en triar-lo el posa al seu lloc."""

    def __init__(self, noms: list[str], camp: QLineEdit):
        super().__init__(noms, camp)
        self.camp = camp
        self.setWidget(camp)
        self.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setFilterMode(Qt.MatchFlag.MatchContains)
        self.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        camp.textEdited.connect(self._escrit)
        self.activated[str].connect(self._tria)

    def _escrit(self, text: str) -> None:
        tros = text[: self.camp.cursorPosition()].rsplit(",", 1)[-1].strip()
        self.setCompletionPrefix(tros)
        if tros:
            self.complete()
        else:
            self.popup().hide()

    def _tria(self, nom: str) -> None:
        text, pos = self.camp.text(), self.camp.cursorPosition()
        inici = text.rfind(",", 0, pos) + 1
        fi = text.find(",", pos)
        abans = text[:inici] + (" " if inici else "")
        despres = text[fi:] if fi >= 0 else ""
        self.camp.setText(abans + nom + despres)
        self.camp.setCursorPosition(len(abans + nom))


class _ComboLlista(QComboBox):
    """Els personatges: un desplegable amb les fitxes on el que es tria s'afegeix a la llista
    (separada per comes), en lloc de substituir-la. Escrivint, es completa el darrer nom."""

    def __init__(self, titols: list[str], noms: list[str], pare=None):
        super().__init__(pare, editable=True)
        self.addItems(titols)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setCompleter(None)  # el de sèrie completaria tot el text, no el darrer nom
        self.completador = _CompletaLlista(noms, self.lineEdit())
        self._abans: str | None = None
        self.textActivated.connect(self._afegeix)

    def showPopup(self) -> None:
        self._abans = self.currentText()  # el combo hi posarà el triat: es recorda què hi havia
        super().showPopup()

    def _afegeix(self, nom: str) -> None:
        if self._abans is None:
            return
        actuals = [n.strip() for n in self._abans.split(",") if n.strip()]
        if nom.casefold() not in (n.casefold() for n in actuals):
            actuals.append(nom)
        self._abans = None
        self.setEditText(", ".join(actuals))


class _DesplegableFiltre(Desplegable):
    """Un filtre que diu de què és quan és tancat («POV: Tots»), sense una etiqueta al costat."""

    def __init__(self, nom: str):
        super().__init__()
        self.nom = nom
        self.setAccessibleName(nom)
        self.setMinimumWidth(64)  # que no fixi l'amplada de l'editor

    def initStyleOption(self, opcio) -> None:
        super().initStyleOption(opcio)
        text = f"{self.nom}: {opcio.currentText}"
        # El que queda sense el marc i la fletxa: Qt el tallaria sense dir-ho. Si no hi cap tot, el
        # que s'ha triat diu més que el nom del filtre.
        lliure = self.width() - 40
        if self.currentIndex() > 0 and self.fontMetrics().horizontalAdvance(text) > lliure:
            text = opcio.currentText
        opcio.currentText = self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, lliure)


class _Vista(QTreeView):
    def __init__(self, outliner: "Outliner"):
        super().__init__(outliner)
        self.outliner = outliner

    def drawBranches(self, painter, rect, index) -> None:
        """La fletxa, a la primera línia, al costat del títol, encara que la fila en tingui més."""
        rect = QRect(rect.x(), rect.y(), rect.width(), min(rect.height(), self.outliner.alcada_linia()))
        super().drawBranches(painter, rect, index)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.outliner.ajusta_sinopsi()


class _Delegat(QStyledItemDelegate):
    """Pinta les cel·les (la sinopsi, si es vol, sencera) i n'edita el valor propi (no
    l'heretat). L'estat es tria de la llista del projecte."""

    MARGE, FARCIMENT = 6, 4  # als costats, i a dalt i a baix

    @staticmethod
    def _sencera(outliner, index) -> bool:
        """Si la cel·la es parteix en línies: una sinopsi pròpia (les heretades repetirien la del capítol)."""
        return outliner.sinopsi_sencera and index.column() == COL_SINOPSI and not index.data(ROL_HERETAT)

    def paint(self, painter, opcio, index) -> None:
        if index.column() == COL_TANCAT:
            return super().paint(painter, opcio, index)
        opt = QStyleOptionViewItem(opcio)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""  # el fons i el focus, l'estil; el text, aquí, a dalt de la cel·la
        estil = opt.widget.style() if opt.widget is not None else QApplication.style()
        estil.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        if not text:
            return
        R, G = QPalette.ColorRole, QPalette.ColorGroup
        rol = R.HighlightedText if opt.state & QStyle.StateFlag.State_Selected else (
            R.PlaceholderText if index.data(ROL_HERETAT) else R.Text)
        grup = G.Active if opt.state & QStyle.StateFlag.State_Active else G.Inactive
        rect = opt.rect.adjusted(self.MARGE, self.FARCIMENT, -self.MARGE, -self.FARCIMENT)
        cedit = bool(index.data(ROL_CEDIT))
        if cedit:
            rect.setRight(rect.right() - icones.amplada_cedit(opt.fontMetrics.height()))
        painter.save()
        painter.setFont(opt.font)
        painter.setPen(opt.palette.color(grup, rol))
        if self._sencera(self.outliner, index):
            painter.drawText(rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
                                       | Qt.TextFlag.TextWordWrap), text)
        else:
            text = opt.fontMetrics.elidedText(" ".join(text.splitlines()), Qt.TextElideMode.ElideRight, rect.width())
            horitzontal = opt.displayAlignment & Qt.AlignmentFlag.AlignHorizontal_Mask
            painter.drawText(rect, int(horitzontal | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextSingleLine), text)
            if cedit:
                icones.pinta_cedit(painter, rect.left() + opt.fontMetrics.horizontalAdvance(text), rect.top(),
                                   opt.fontMetrics.height(), opt.palette.color(grup, rol))
        painter.restore()

    def sizeHint(self, opcio, index) -> QSize:
        alcada = self.outliner.alcada_linia()
        text = index.data() or ""
        if index.column() == COL_TANCAT or not text:
            return QSize(AMPLADES[COL_TANCAT], alcada)
        lletra = index.data(Qt.ItemDataRole.FontRole)
        mida = QFontMetrics(lletra) if lletra is not None else self.outliner.vista.fontMetrics()
        if self._sencera(self.outliner, index):
            ample = self.outliner.vista.columnWidth(COL_SINOPSI) - 2 * self.MARGE
            cal = mida.boundingRect(QRect(0, 0, ample, 1_000_000), int(Qt.TextFlag.TextWordWrap), text)
            return QSize(ample, max(alcada, cal.height() + 2 * self.FARCIMENT))
        cedit = icones.amplada_cedit(mida.height()) if index.data(ROL_CEDIT) else 0
        return QSize(mida.horizontalAdvance(text) + 2 * self.MARGE + 2 + cedit, alcada)

    def updateEditorGeometry(self, editor, opcio, index) -> None:
        rect = QRect(opcio.rect)
        rect.setHeight(min(rect.height(), self.outliner.alcada_linia()))  # a la línia del text
        editor.setGeometry(rect)

    def __init__(self, outliner: "Outliner"):
        super().__init__(outliner)
        self.outliner = outliner

    def createEditor(self, pare, opcio, index):
        return vesteix_cella(self._fes_editor(pare, index))

    def _fes_editor(self, pare, index) -> QWidget:
        if index.column() == COL_ESTAT:
            w = TriaEstat(pare)
            w.setAutoFillBackground(True)  # no és editable: si no, a sota s'hi veuria la cel·la
            return w
        noms, titols = self.outliner.noms, self.outliner.titols
        if index.column() in (COL_POV, COL_LLOC):
            # Com al panell de metadades: es tria de les fitxes o s'escriu, amb compleció
            # (també pels àlies).
            grup = "llocs" if index.column() == COL_LLOC else "personatges"
            w = QComboBox(pare, editable=True)
            w.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            w.addItems(["", *titols[grup]])
            completador = QCompleter(noms[grup], w)
            completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completador.setFilterMode(Qt.MatchFlag.MatchContains)
            w.setCompleter(completador)
            return w
        if index.column() == COL_PERSONATGES:
            return _ComboLlista(titols["personatges"], noms["personatges"], pare)
        w = QLineEdit(pare)
        if index.column() == COL_OBJECTIU:
            w.setValidator(QIntValidator(0, 10_000_000, w))
            w.setPlaceholderText(_("paraules"))
        elif index.column() == COL_DATA:
            w.setPlaceholderText(_("AAAA-MM-DD"))
        return w

    def setEditorData(self, editor, index) -> None:
        propi = index.data(ROL_PROPI) or ""
        if isinstance(editor, TriaEstat):
            escena = index.siblingAtColumn(0).data(ROL_ESCENA) is not None
            editor.posa(self.outliner.estats, propi, _("El del capítol") if escena else _("Sense estat"))
        elif isinstance(editor, QComboBox):
            editor.setCurrentText(propi)
        else:
            editor.setText(propi)

    def setModelData(self, editor, model, index) -> None:
        if isinstance(editor, TriaEstat):
            text = editor.valor()
        else:
            text = editor.currentText() if isinstance(editor, QComboBox) else editor.text()
        if text.strip() != (index.data(ROL_PROPI) or "").strip():
            self.outliner.edita(index, text)


class Outliner(QWidget):
    canvi = Signal(object, object, str, object)  # capítol, escena (o None), camp, valor
    obre = Signal(object, object)  # capítol, escena (o None): a l'editor
    fila_canviada = Signal()  # una altra fila actual, o la taula refeta: el panell de metadades la segueix
    menu_demanat = Signal(object)  # la posició global; la fila on s'ha fet clic ja és l'actual
    peca_moguda = Signal(object, object, object, int)  # al Pla: element, escena, on (`VistaPla._desti_a`) i posició
    desfer_demanat = Signal(bool)  # al Pla: desfer l'últim moviment o, cert, refer-lo
    obre_de_la_safata = Signal(object, object)  # (element, escena)
    menu_safata_demanat = Signal(object, object, object)  # (posició global, element, escena)
    nova_peca = Signal(object, object)  # al Pla: (None, None), un capítol al final; (capítol, None), una escena

    def __init__(self, pare: QWidget | None = None):
        super().__init__(pare)
        self.projecte: Projecte | None = None
        self.estats: list[str] = []
        self.noms: dict[str, list[str]] = {"personatges": [], "llocs": []}  # per completar (amb àlies)
        self.titols: dict[str, list[str]] = {"personatges": [], "llocs": []}  # per als desplegables
        self._omplint = False
        self._ordre: tuple[int, Qt.SortOrder] | None = None
        self.cronologia = False  # la línia temporal: una fila per escena, per data (§26)
        self.pla = False  # el Pla: les mateixes files, en targetes (§37)
        self._plana = False  # el model d'ara és la llista plana
        self._resum_temps: cr.Resum | None = None

        self.cerca = QLineEdit(placeholderText=_("Filtra (títol, metadades)…"))
        self.cerca.setClearButtonEnabled(True)
        self.cerca.setMinimumWidth(64)  # com el resum: que no fixi l'amplada de l'editor
        self.f_estat = _DesplegableFiltre(_("Estat"))
        self.f_pov = _DesplegableFiltre(_("POV"))
        self.f_personatge = _DesplegableFiltre(_("Personatge"))
        self.f_personatge.setToolTip(_("Els capítols i les escenes on surt: n'és el POV o és a la llista de personatges"))
        self.f_lloc = _DesplegableFiltre(_("Lloc"))
        self.f_buits = _DesplegableFiltre(_("Buits"))
        self.f_buits.setToolTip(_("Les peces per acabar: les que encara no tenen sinopsi, o no tenen text"))
        for nom, valor in ((_("Tots"), TOTS), (_("Sense sinopsi"), SENSE_SINOPSI), (_("Sense text"), SENSE_TEXT)):
            self.f_buits.addItem(nom, valor)
        # La vista: sempre n'hi ha una de marcada. Un clic a la marcada treu l'ordre per columna.
        self.b_pla = QPushButton(_("&Pla"), checkable=True)
        self.b_pla.setToolTip(_("El llibre per les sinopsis: cada capítol amb la seva i, al costat, les escenes"))
        self.b_pla.setProperty("tros", "esquerre")
        self.b_pla.clicked.connect(lambda: self.posa_vista(PLA))
        self.b_manuscrit = QPushButton(_("Ma&nuscrit"), checkable=True, checked=True)
        self.b_manuscrit.setToolTip(_("Els capítols i les escenes, en l'ordre del manuscrit"))
        self.b_manuscrit.setProperty("tros", "mig")
        self.b_manuscrit.clicked.connect(lambda: self.posa_vista(MANUSCRIT))
        self.b_temps = QPushButton(_("Línia &temporal"), checkable=True)
        self.b_temps.setToolTip(_("Les escenes per la data de la història (la metadada «data»), no per "
                                  "l'ordre del text. ↶ marca on el text torna enrere en el temps."))
        self.b_temps.setProperty("tros", "dret")
        self.b_temps.clicked.connect(lambda: self.posa_vista(TEMPS))
        self._grup_vista = QButtonGroup(self)
        self._grup_vista.addButton(self.b_pla)
        self._grup_vista.addButton(self.b_manuscrit)
        self._grup_vista.addButton(self.b_temps)
        self.b_columnes = QPushButton(_("&Columnes"))
        self.b_columnes.setToolTip(_("Quines columnes es veuen, i si la sinopsi es llegeix sencera"))
        self.m_columnes = QMenu(self)
        self.m_columnes.aboutToShow.connect(self._omple_menu_columnes)
        self.b_columnes.setMenu(self.m_columnes)
        self.b_escenes = QPushButton(_("&Escenes"), checkable=True, checked=True)
        self.b_escenes.setToolTip(_("Mostra les escenes al costat de cada capítol, o només els capítols"))
        self.b_escenes.hide()
        vistes = QHBoxLayout()
        vistes.setSpacing(0)
        vistes.addWidget(self.b_pla)
        vistes.addWidget(self.b_manuscrit)
        vistes.addWidget(self.b_temps)
        barra = QHBoxLayout()
        barra.addLayout(vistes)
        barra.addWidget(self.cerca, 1)
        barra.addWidget(self.b_columnes)
        barra.addWidget(self.b_escenes)
        self.b_desfes = QPushButton(_("&Desfés"))
        self.b_desfes.clicked.connect(lambda: self.desfer_demanat.emit(False))
        self.b_desfes.hide()
        self.posa_desfer(None)
        barra.addWidget(self.b_desfes)
        filtres = QHBoxLayout()
        for w in (self.f_estat, self.f_pov, self.f_personatge, self.f_lloc, self.f_buits):
            filtres.addWidget(w, 1)

        self.model = QStandardItemModel(self)
        self.model.itemChanged.connect(self._item_canviat)
        self.filtre = _Filtre(self)
        self.filtre.setSourceModel(self.model)
        self.sinopsi_sencera = True
        self._ajustant = False
        self.vista = _Vista(self)
        self.vista.setModel(self.filtre)
        self.vista.setItemDelegate(_Delegat(self))
        self.vista.setAlternatingRowColors(True)
        self.vista.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        # Diverses files (Ctrl+clic, Maj+clic) per canviar-ne l'estat alhora (botó dret).
        self.vista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.vista.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.vista.activated.connect(self._activat)
        self.vista.selectionModel().currentRowChanged.connect(
            lambda *_: None if self._omplint else self.fila_canviada.emit())
        self.vista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.vista.customContextMenuRequested.connect(self._menu)
        capcalera = self.vista.header()
        capcalera.setSectionsClickable(True)
        capcalera.sectionClicked.connect(self._capcalera_clicada)
        capcalera.setStretchLastSection(False)
        capcalera.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        capcalera.customContextMenuRequested.connect(lambda pos: self.m_columnes.popup(capcalera.mapToGlobal(pos)))

        self.vista_pla = VistaPla(self)
        self.b_escenes.toggled.connect(self.vista_pla.posa_escenes)
        self.vistes = QStackedWidget()
        self.vistes.addWidget(self.vista)
        self.safata = FranjaSafata(self)
        self.pagina_pla = QWidget()
        pla = QVBoxLayout(self.pagina_pla)
        pla.setContentsMargins(0, 0, 0, 0)
        pla.setSpacing(6)
        pla.addWidget(self.vista_pla, 1)
        pla.addWidget(self.safata)
        self.vistes.addWidget(self.pagina_pla)

        self.resum = QLabel()
        # El resum no fixa l'amplada mínima (l'outliner comparteix el lloc amb l'editor).
        self.resum.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        capsa = QVBoxLayout(self)
        capsa.addLayout(barra)
        capsa.addLayout(filtres)
        capsa.addWidget(self.vistes, 1)
        capsa.addWidget(self.resum)
        vesteix(self, resum=self.resum)

        self.cerca.textChanged.connect(self._filtra)
        for w in (self.f_estat, self.f_pov, self.f_personatge, self.f_lloc, self.f_buits):
            w.currentIndexChanged.connect(self._filtra)
        self._posa_capcaleres()

    def _posa_capcaleres(self) -> None:
        self.model.setHorizontalHeaderLabels(_capcaleres())
        h = self.vista.header()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        h.setSectionResizeMode(COL_SINOPSI, QHeaderView.ResizeMode.Fixed)  # `ajusta_sinopsi`
        h.sectionResized.connect(lambda *_: self.ajusta_sinopsi())
        self.columnes_de_fabrica()

    # ------------------------------------------------------------ columnes

    def alcada_linia(self) -> int:
        """La d'una fila d'una sola línia."""
        return self.vista.fontMetrics().lineSpacing() + 2 * _Delegat.FARCIMENT

    def ajusta_sinopsi(self) -> None:
        """La sinopsi ocupa el que deixen les altres columnes, i mai menys de `MIN_SINOPSI`
        (llavors, la taula es desplaça de costat)."""
        if self._ajustant:
            return
        self._ajustant = True
        try:
            h = self.vista.header()
            altres = sum(h.sectionSize(c) for c in range(h.count()) if c != COL_SINOPSI)  # les amagades fan 0
            ample = max(MIN_SINOPSI, self.vista.viewport().width() - altres)
            if not h.isSectionHidden(COL_SINOPSI) and ample != h.sectionSize(COL_SINOPSI):
                h.resizeSection(COL_SINOPSI, ample)
                if self.sinopsi_sencera:
                    self.vista.scheduleDelayedItemsLayout()  # les línies que ocupa han canviat
        finally:
            self._ajustant = False

    def posa_sinopsi_sencera(self, sencera: bool) -> None:
        self.sinopsi_sencera = sencera
        self.vista.setUniformRowHeights(not sencera)
        mode = QAbstractItemView.ScrollMode
        self.vista.setVerticalScrollMode(mode.ScrollPerPixel if sencera else mode.ScrollPerItem)
        self.vista.scheduleDelayedItemsLayout()

    def posa_columna(self, columna: int, visible: bool) -> None:
        if columna == COL_TITOL:
            return
        actual = self.vista.currentIndex()
        if not visible and actual.isValid() and actual.column() == columna:
            # Sense tocar la selecció: poden ser diverses files.
            self.vista.selectionModel().setCurrentIndex(
                actual.siblingAtColumn(COL_TITOL), QItemSelectionModel.SelectionFlag.NoUpdate)
        self.vista.setColumnHidden(columna, not visible)
        self.ajusta_sinopsi()

    def columnes_de_fabrica(self) -> None:
        for col in range(self.model.columnCount()):
            self.posa_columna(col, col not in AMAGADES)
            if col in AMPLADES:
                self._posa_amplada(col, AMPLADES[col])
        self.posa_sinopsi_sencera(True)
        self.ajusta_sinopsi()

    def _posa_amplada(self, columna: int, amplada: int) -> None:
        """També la d'una columna amagada, que Qt recorda per quan es mostri."""
        amagada = self.vista.isColumnHidden(columna)
        self.vista.setColumnHidden(columna, False)
        self.vista.setColumnWidth(columna, amplada)
        self.vista.setColumnHidden(columna, amagada)

    def _amplada(self, columna: int) -> int:
        amagada = self.vista.isColumnHidden(columna)
        self.vista.setColumnHidden(columna, False)
        amplada = self.vista.columnWidth(columna)
        self.vista.setColumnHidden(columna, amagada)
        return amplada

    def estat_columnes(self) -> str:
        """Què es veu i com és d'ample, per desar-ho a la configuració."""
        return json.dumps({
            "amagades": [clau for col, clau in CLAUS.items() if self.vista.isColumnHidden(col)],
            "amplades": {CLAUS[col]: self._amplada(col) for col in AMPLADES},
            "sinopsi_sencera": self.sinopsi_sencera,
        })

    def restaura_columnes(self, estat) -> None:
        """El que va donar `estat_columnes`; el que no s'entén queda com és de fàbrica."""
        try:
            dades = json.loads(estat)
            amagades, amplades = set(dades["amagades"]), dict(dades["amplades"])
        except (TypeError, ValueError, KeyError):
            return
        for col, clau in CLAUS.items():
            self.posa_columna(col, clau not in amagades)
            if col in AMPLADES and isinstance(n := amplades.get(clau), int) and 20 <= n <= 4000:
                self._posa_amplada(col, n)
        self.posa_sinopsi_sencera(bool(dades.get("sinopsi_sencera", True)))
        self.ajusta_sinopsi()

    def _omple_menu_columnes(self) -> None:
        m = self.m_columnes
        m.clear()
        for col, nom in enumerate(_capcaleres()):
            if col == COL_TITOL:
                continue
            a = m.addAction(nom)
            a.setCheckable(True)
            a.setChecked(not self.vista.isColumnHidden(col))
            a.toggled.connect(lambda visible, c=col: self.posa_columna(c, visible))
        m.addSeparator()
        a = m.addAction(_("&Sinopsi sencera, en diverses línies"))
        a.setCheckable(True)
        a.setChecked(self.sinopsi_sencera)
        a.setEnabled(not self.vista.isColumnHidden(COL_SINOPSI))
        a.toggled.connect(self.posa_sinopsi_sencera)
        m.addSeparator()
        m.addAction(_("Columnes de &fàbrica"), self.columnes_de_fabrica)

    # ------------------------------------------------------------ omplir

    @property
    def omplint(self) -> bool:
        return self._omplint

    @staticmethod
    def es_cedit(capitol: Capitol) -> bool:
        return cessio.es_cedit(capitol.cami)

    def omple(self, projecte: Projecte | None) -> None:
        """Torna a construir la taula. Conserva la fila actual, què és plegat i l'ordenació."""
        actual = self.actual()
        columna = self.vista.currentIndex().column()
        plegats = set() if self._plana else {
            id(self._capitol_de_font(self.model.index(i, 0)))
            for i in range(self.model.rowCount())
            if not self.vista.isExpanded(self.filtre.mapFromSource(self.model.index(i, 0)))
        }
        self.projecte = projecte
        self.estats = projecte.estats_per_triar if projecte else []
        grups = projecte.grups if projecte else {}
        self.noms = {
            grup: sorted({n for f in grups.get(grup, []) for n in (f.titol, *f.alies)}, key=str.casefold)
            for grup in ("personatges", "llocs")
        }
        self.titols = {
            grup: sorted({f.titol for f in grups.get(grup, [])}, key=str.casefold) for grup in ("personatges", "llocs")
        }
        self._noms = {grup: Noms(grups.get(grup, [])) for grup in ("personatges", "llocs")}
        self._omplint = True
        try:
            self.model.removeRows(0, self.model.rowCount())
            self._plana = self.cronologia
            self.vista.setRootIsDecorated(not self._plana)  # la llista plana, sense el sagnat de l'arbre
            self._resum_temps = None
            if projecte is not None and self.cronologia:
                self._omple_cronologia(projecte)
            elif projecte is not None:
                for c in projecte.capitols:
                    total, per_escena = c.recompte()
                    fila = self._fila(c, None, total)
                    for j, _e in enumerate(c.escenes):
                        fila[0].appendRow(self._fila(c, j, per_escena[j] if j < len(per_escena) else 0))
                    self.model.appendRow(fila)
            self._omple_filtres()
        finally:
            self._omplint = False
        self.filtre.refes()
        self.vista.expandAll()
        for i in range(self.model.rowCount()):
            if id(self._capitol_de_font(self.model.index(i, 0))) in plegats:
                self.vista.collapse(self.filtre.mapFromSource(self.model.index(i, 0)))
        if self.pla:
            self.vista_pla.refes()
        if actual is not None:
            self.selecciona(*actual, columna=max(columna, 0))
        self._actualitza_resum()
        self.fila_canviada.emit()

    def _omple_cronologia(self, projecte: Projecte) -> None:
        """Una fila per escena (o capítol sense escenes), en ordre cronològic (§26)."""
        moments = cr.moments(projecte)
        self._resum_temps = cr.resum(moments)
        for m in moments:
            c = m.capitol
            total, per_escena = c.recompte()
            if m.escena is None:
                fila = self._fila(c, None, total)
                lloc = c.titol
            else:
                fila = self._fila(c, m.escena, per_escena[m.escena] if m.escena < len(per_escena) else 0)
                lloc = f"{c.titol} · {c.escenes[m.escena].titol}"
            titol = fila[COL_TITOL]
            titol.setText(("↶ " if m.salt_enrere else "") + lloc)
            titol.setData(m.ordre, ROL_ORDENA)
            consell = _("{}. a l'ordre del text: {}").format(m.ordre + 1, lloc)
            if m.salt_enrere:
                consell += "\n" + _("↶ Salt enrere: el text hi arriba després d'una escena posterior.")
            titol.setToolTip(consell)
            data = fila[COL_DATA]
            # Text, perquè el model ho pugui comparar: inici, fi i ordre; les sense data, al final.
            data.setData(f"{m.inici:08d}{m.fi:08d}{m.ordre:06d}" if m.datat else f"9{m.ordre:021d}", ROL_ORDENA)
            if m.no_valida:
                data.setToolTip(_("No és una data: escriu-la com 1657-10-01, 01/10/1657 o 1 d'octubre de 1657"))
                font = data.font()
                font.setUnderline(True)
                data.setFont(font)
            self.model.appendRow(fila)

    def nom_vista(self) -> str:
        return PLA if self.pla else TEMPS if self.cronologia else MANUSCRIT

    def posa_vista(self, nom: str) -> None:
        """Tria la vista: el Pla (targetes), el manuscrit o la línia temporal (la llista plana per
        data). Sempre en el seu ordre, no el d'una columna."""
        nom = nom if nom in (PLA, TEMPS) else MANUSCRIT
        self.acaba_edicio()
        {PLA: self.b_pla, TEMPS: self.b_temps, MANUSCRIT: self.b_manuscrit}[nom].setChecked(True)
        self.ordena(None)
        if nom == self.nom_vista():
            return
        actual = self.actual()
        self.pla, self.cronologia = nom == PLA, nom == TEMPS
        self.b_columnes.setVisible(not self.pla)
        self.b_escenes.setVisible(self.pla)
        self.b_desfes.setVisible(self.pla)
        self.resum.setWordWrap(self.pla)  # amb la llegenda dels estats, pot ser llarg
        self.vistes.setCurrentWidget(self.pagina_pla if self.pla else self.vista)
        self.omple(self.projecte)
        if actual is not None:
            self.selecciona(*actual)
        if self.pla:
            self.vista_pla.mostra_actual()

    def posa_cronologia(self, activa: bool) -> None:
        self.posa_vista(TEMPS if activa else MANUSCRIT)

    def posa_desfer(self, nom: str | None) -> None:
        """El moviment que desfaria el botó; None, cap."""
        self.b_desfes.setEnabled(nom is not None)
        self.b_desfes.setToolTip(_("Desfés: {} (Ctrl+Z)").format(nom) if nom is not None
                                 else _("Encara no s'ha mogut cap peça"))

    def acaba_edicio(self) -> None:
        """Desa el que s'està escrivint al Pla (abans de deixar el document, el projecte o Noto)."""
        self.vista_pla.acaba_edicio()

    def torna_focus(self) -> None:
        """El teclat, a la llista o al Pla; no el treu del que s'hi edita ni d'un altre camp."""
        if not self.pla:
            self.vista.setFocus()
            return
        focus = QApplication.focusWidget()
        if not self.vista_pla.editant and (focus is None or not self.isAncestorOf(focus)):
            self.vista_pla.setFocus()

    def _item(self, text: str = "", propi: str | None = None, efectiu: str | None = None, ordena=None,
               editable: bool = False, heretat: bool = False) -> QStandardItem:
        item = QStandardItem(text)
        item.setEditable(editable)
        item.setData(propi, ROL_PROPI)
        item.setData(text if efectiu is None else efectiu, ROL_EFECTIU)
        item.setData(normalitza(text) if ordena is None else ordena, ROL_ORDENA)
        if heretat:
            item.setData(True, ROL_HERETAT)
            font = item.font()
            font.setItalic(True)
            item.setFont(font)
            item.setToolTip(_("Heretat del capítol"))
        return item

    def _fila(self, c: Capitol, escena: int | None, paraules: int) -> list[QStandardItem]:
        cap = c.capcalera
        cedit = cessio.es_cedit(c.cami)  # a la Pi (§29): tampoc no es toca
        obert = not c.tancat and not cedit
        fila: list[QStandardItem] = []
        if escena is None:
            titol = self._item(c.titol + ("  🔒" if c.tancat else ""), propi=c.titol, editable=obert)
            titol.setToolTip(c.relatiu + ("\n" + cessio.estat() if cedit else ""))
            titol.setData(cedit, ROL_CEDIT)
        else:
            e = c.escenes[escena]
            titol = self._item(e.titol, propi=e.titol)
            titol.setToolTip(_("Escena de «{}»").format(c.titol))
        titol.setData(c, ROL_CAPITOL)
        titol.setData(escena, ROL_ESCENA)
        fila.append(titol)
        propis = (c.escenes[escena].metadades or {}) if escena is not None else {}
        for col, camp in CAMPS.items():
            del_capitol = ", ".join(cap.llista(camp)) if camp in md.LLISTES else (cap.text_de(camp) or "")
            if escena is None:
                propi, efectiu, heretat = del_capitol, del_capitol, False
            else:
                propi = propis.get(camp, "")
                efectiu = propi or del_capitol
                heretat = not propi and bool(del_capitol)
            if camp == "sinopsi":  # es veu amb els paràgrafs i s'edita en una línia, amb «¶» (§12 bis)
                efectiu = sn.per_mostrar(efectiu, escena=escena is not None and not heretat)
                propi = sn.en_una_linia(propi, escena=escena is not None)
            item = self._item(efectiu, propi=propi, efectiu=efectiu, editable=obert, heretat=heretat)
            if efectiu and camp in ("pov", "lloc", "personatges"):
                noms = self._noms["llocs" if camp == "lloc" else "personatges"]
                escrits = md.llista_de_text(efectiu) if camp in md.LLISTES else [efectiu.strip()]
                item.setData([noms.fila(noms.clau(n))[0] for n in escrits if n], ROL_NOMS)
            if camp == "estat" and efectiu and self.projecte is not None and not self.projecte.estat_conegut(efectiu):
                item.setToolTip(_("«{}» no és a la llista d'estats del projecte").format(efectiu))
                font = item.font()
                font.setUnderline(True)
                item.setFont(font)
            fila.append(item)
        nombre = QLocale().toString
        p = self._item(nombre(paraules), ordena=paraules)
        p.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        fila.append(p)
        if escena is None:
            objectiu = cap.text_de("objectiu") or ""
            n = int(objectiu) if objectiu.isdigit() else 0
            text = _("{} ({:.0f} %)").format(nombre(n), 100 * paraules / n) if n else ""
            o = self._item(text, propi=objectiu, ordena=paraules / n if n else -1.0, editable=obert)
            o.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            t = self._item(ordena=int(c.tancat))
            t.setCheckable(True)
            t.setEnabled(not cedit)
            t.setCheckState(Qt.CheckState.Checked if c.tancat else Qt.CheckState.Unchecked)
            t.setToolTip(_("tancat: si"))
        else:
            o, t = self._item(ordena=-1.0), self._item(ordena=0)
        fila += [o, t]
        return fila

    def _omple_filtres(self) -> None:
        estats = self._valors(ROL_EFECTIU, COL_ESTAT) - set(self.estats)
        alfabetic = lambda valors: sorted(valors, key=normalitza)
        for combo, valors in (
            (self.f_estat, self.estats + alfabetic(estats)),
            (self.f_pov, alfabetic(self._valors(ROL_NOMS, COL_POV))),
            (self.f_personatge, alfabetic(self._valors(ROL_NOMS, COL_POV, COL_PERSONATGES))),
            (self.f_lloc, alfabetic(self._valors(ROL_NOMS, COL_LLOC))),
        ):
            actual = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(_("Tots"), TOTS)
            for v in valors:
                combo.addItem(v, v)
            combo.addItem(_("(sense)"), SENSE)
            i = combo.findData(actual)
            combo.setCurrentIndex(i if i >= 0 else 0)
            combo.blockSignals(False)

    def _capitols(self) -> list[Capitol]:
        return self.projecte.capitols if self.projecte else []

    def _valors(self, rol: int, *columnes: int) -> set[str]:
        """Els que surten a la taula en aquestes columnes, a qualsevol fila."""
        valors: set[str] = set()
        for i in range(self.model.rowCount()):
            capitol = self.model.item(i, 0)
            for pare, fila in [(None, i)] + [(capitol, j) for j in range(capitol.rowCount())]:
                for col in columnes:
                    item = self.model.item(fila, col) if pare is None else pare.child(fila, col)
                    valor = item.data(rol)
                    valors.update([valor] if isinstance(valor, str) else valor or [])
        return valors - {""}

    # ------------------------------------------------------------ filtres i ordre

    def _filtra(self) -> None:
        self.acaba_edicio()  # el que s'escriu al Pla, abans que el filtre en tregui la peça
        self.filtre.paraules = normalitza(self.cerca.text()).split()
        self.filtre.estat = self.f_estat.currentData() or TOTS
        self.filtre.pov = self.f_pov.currentData() or TOTS
        self.filtre.personatge = self.f_personatge.currentData() or TOTS
        self.filtre.lloc = self.f_lloc.currentData() or TOTS
        self.filtre.buits = self.f_buits.currentData() or TOTS
        self.filtre.refes()
        self.vista.expandAll()
        if self.pla:
            self.vista_pla.refes()
        self._actualitza_resum()

    def _capcalera_clicada(self, col: int) -> None:
        """Ascendent, descendent i, al tercer clic, l'ordre del manuscrit."""
        if self._ordre and self._ordre[0] == col:
            self.ordena(None if self._ordre[1] == Qt.SortOrder.DescendingOrder else (col, Qt.SortOrder.DescendingOrder))
        else:
            self.ordena((col, Qt.SortOrder.AscendingOrder))

    def ordena(self, ordre: tuple[int, Qt.SortOrder] | None) -> None:
        self._ordre = ordre
        h = self.vista.header()
        if ordre is None:
            self.filtre.sort(-1)
            h.setSortIndicatorShown(False)
        else:
            self.filtre.sort(*ordre)
            h.setSortIndicatorShown(True)
            h.setSortIndicator(*ordre)

    def _actualitza_resum(self) -> None:
        if self._plana:
            self._actualitza_resum_temps()
            return
        capitols = escenes = paraules = 0
        for i in range(self.filtre.rowCount()):
            index = self.filtre.index(i, 0)
            capitols += 1
            escenes += self.filtre.rowCount(index)
            capitol = index.data(ROL_CAPITOL)
            paraules += capitol.recompte()[0] if capitol else 0
        total = len(self._capitols())
        parts = [
            ngettext("{} capítol", "{} capítols", capitols).format(capitols),
            ngettext("{} escena", "{} escenes", escenes).format(escenes),
            ngettext("{} paraula", "{} paraules", paraules).format(QLocale().toString(paraules)),
        ]
        if capitols != total:
            parts.append(_("filtrat: es veuen {} de {} capítols").format(capitols, total))
        text = " · ".join(parts)
        if self.pla and (compte := self.vista_pla.compte_d_estats()):
            # La llegenda dels colors, amb quantes peces hi ha a cada estat.
            pal = QApplication.palette()
            fons = pal.color(QPalette.ColorRole.Window)
            colors = self.vista_pla.colors_estats()
            gris = temes.barreja(fons, pal.color(QPalette.ColorRole.WindowText), 0.45)
            text = html.escape(text) + " &nbsp; " + " &nbsp; ".join(
                f'<span style="color:{colors.get(e, gris).name()}">{"■" if e else "□"}</span> {html.escape(e or _("sense estat"))} {n}'
                for e, n in compte.items())
        self.resum.setText(text)

    def actualitza_llegenda(self) -> None:
        if self.pla:
            self._actualitza_resum()

    def _actualitza_resum_temps(self) -> None:
        r = self._resum_temps or cr.Resum(0, 0, 0, 0)
        parts = [ngettext("{} amb data", "{} amb data", r.datats).format(r.datats),
                 ngettext("{} sense", "{} sense", r.sense_data).format(r.sense_data)]
        if r.no_valides:
            parts[-1] += " " + ngettext("({} no vàlida)", "({} no vàlides)", r.no_valides).format(r.no_valides)
        parts.append(ngettext("{} salt enrere", "{} salts enrere", r.salts).format(r.salts))
        if self.filtre.rowCount() != self.model.rowCount():
            parts.append(_("filtrat: es veuen {} de {}").format(self.filtre.rowCount(), self.model.rowCount()))
        self.resum.setText(_("Línia temporal") + ": " + " · ".join(parts))

    # ------------------------------------------------------------ selecció i edició

    def _capitol_de_font(self, index) -> Capitol | None:
        return self.model.index(index.row(), 0, index.parent()).data(ROL_CAPITOL)

    def actual(self) -> tuple[Capitol, int | None] | None:
        """El capítol i l'escena de la fila actual."""
        index = self.vista.currentIndex()
        if not index.isValid():
            return None
        primer = index.siblingAtColumn(0)
        capitol = primer.data(ROL_CAPITOL)
        return (capitol, primer.data(ROL_ESCENA)) if capitol is not None else None

    def seleccionades(self) -> list[tuple[Capitol, int | None]]:
        """El capítol i l'escena de cada fila seleccionada, en l'ordre en què es veuen. Si no
        n'hi ha cap de seleccionada, la fila actual. L'ordre és el del manuscrit."""
        ordre = {id(c): i for i, c in enumerate(self._capitols())}
        files = []
        for index in self.vista.selectionModel().selectedRows(0):
            capitol = index.data(ROL_CAPITOL)
            if capitol is not None:
                files.append((capitol, index.data(ROL_ESCENA)))
        if not files:
            actual = self.actual()
            return [actual] if actual is not None else []
        return sorted(files, key=lambda f: (ordre.get(id(f[0]), len(ordre)), -1 if f[1] is None else f[1]))

    def selecciona_files(self, files: list[tuple[Capitol, int | None]]) -> None:
        """Torna a seleccionar `files` (després de refer el model); la primera és l'actual."""
        indexs = [i for f in files if (i := self._index_de(*f)) is not None]
        if not indexs:
            return
        self.vista.setCurrentIndex(indexs[0])
        model = self.vista.selectionModel()
        for index in indexs[1:]:
            model.select(index, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)

    def _font_plana(self, capitol: Capitol, escena: int | None):
        """A la línia temporal, la fila (del model) d'una escena; per al capítol, la primera
        de les seves."""
        for i in range(self.model.rowCount()):
            index = self.model.index(i, 0)
            if index.data(ROL_CAPITOL) is capitol and (escena is None or index.data(ROL_ESCENA) == escena):
                return index
        return None

    def _index_de(self, capitol: Capitol, escena: int | None):
        """L'índex de la vista (columna 0) d'una fila, o None si no hi és o no es veu."""
        if self._plana:
            index = self._font_plana(capitol, escena)
            vista = self.filtre.mapFromSource(index) if index is not None else None
            return vista if vista is not None and vista.isValid() else None
        for i in range(self.model.rowCount()):
            index = self.model.index(i, 0)
            if index.data(ROL_CAPITOL) is capitol:
                if escena is not None:
                    if escena >= self.model.rowCount(index):
                        return None
                    index = self.model.index(escena, 0, index)
                vista = self.filtre.mapFromSource(index)
                return vista if vista.isValid() else None
        return None

    def selecciona(self, capitol: Capitol, escena: int | None = None, columna: int = 0) -> bool:
        if self._plana:
            index = self._font_plana(capitol, escena)
            vista = self.filtre.mapFromSource(index.siblingAtColumn(columna)) if index is not None else None
            if vista is None or not vista.isValid():
                return False
            self.vista.setCurrentIndex(vista)
            self.vista.scrollTo(vista)
            return True
        for i in range(self.model.rowCount()):
            index = self.model.index(i, 0)
            if index.data(ROL_CAPITOL) is capitol:
                if escena is not None and escena < self.model.rowCount(index):
                    index = self.model.index(escena, 0, index)
                vista = self.filtre.mapFromSource(index.siblingAtColumn(columna))
                if not vista.isValid():
                    return False
                self.vista.setCurrentIndex(vista)
                self.vista.scrollTo(vista)
                return True
        return False

    def edita(self, index, text) -> None:
        """Un valor nou d'una cel·la (de la vista o del delegat): s'emet perquè s'apliqui."""
        primer = index.siblingAtColumn(0)
        capitol, escena = primer.data(ROL_CAPITOL), primer.data(ROL_ESCENA)
        col = index.column()
        camp = "titol" if col == COL_TITOL else "objectiu" if col == COL_OBJECTIU else CAMPS.get(col)
        if capitol is not None and camp is not None:
            self.canvi.emit(capitol, escena, camp, text)

    def _item_canviat(self, item: QStandardItem) -> None:
        """La casella «Tancat»: no es canvia aquí; la finestra ho aplica (i, per obrir-lo, ho confirma)."""
        if self._omplint or item.column() != COL_TANCAT:
            return
        primer = self.model.index(item.row(), 0, item.index().parent())
        capitol = primer.data(ROL_CAPITOL)
        marcat = item.checkState() == Qt.CheckState.Checked
        self._omplint = True
        item.setCheckState(Qt.CheckState.Unchecked if marcat else Qt.CheckState.Checked)  # fins que s'apliqui
        self._omplint = False
        if capitol is not None and primer.data(ROL_ESCENA) is None:
            self.canvi.emit(capitol, None, "tancat", marcat)

    def _menu(self, pos) -> None:
        index = self.vista.indexAt(pos)
        if not index.isValid():
            return
        if self.vista.selectionModel().isRowSelected(index.row(), index.parent()):
            # Sobre una fila de la selecció: es conserva (el menú actua sobre totes).
            self.vista.selectionModel().setCurrentIndex(index, QItemSelectionModel.SelectionFlag.NoUpdate)
        else:
            self.vista.setCurrentIndex(index)
        self.menu_demanat.emit(self.vista.viewport().mapToGlobal(pos))

    def _activat(self, index) -> None:
        primer = index.siblingAtColumn(0)
        capitol = primer.data(ROL_CAPITOL)
        if capitol is not None:
            self.obre.emit(capitol, primer.data(ROL_ESCENA))

    def edita_columna(self, columna: int) -> bool:
        """Obre l'editor de la cel·la `columna` de la fila actual (el menú del botó dret)."""
        if self.pla:
            return columna in (COL_TITOL, COL_SINOPSI) and self.vista_pla.edita(
                TITOL if columna == COL_TITOL else SINOPSI)
        index = self.vista.currentIndex()
        if not index.isValid():
            return False
        cela = index.siblingAtColumn(columna)
        if not cela.flags() & Qt.ItemFlag.ItemIsEditable:
            return False
        if self.vista.isColumnHidden(columna):  # el menú també edita el que no es veu
            self.posa_columna(columna, True)
        self.vista.setCurrentIndex(cela)
        self.vista.setFocus()
        self.vista.edit(cela)
        return True

    def edita_actual(self) -> bool:
        """F2 a l'outliner: edita la cel·la actual (si es pot); al Pla, el títol."""
        if self.pla:
            return self.vista_pla.edita(TITOL)
        index = self.vista.currentIndex()
        if index.isValid() and index.flags() & Qt.ItemFlag.ItemIsEditable:
            self.vista.edit(index)
            return True
        return False
