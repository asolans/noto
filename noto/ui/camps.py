"""Ginys per editar propietats: una data amb calendari i una llista en etiquetes.

Només recullen valors (P1, «el document mana»): no guarden res, i qui els fa servir
escriu el valor al document. El panell de metadades n'és el primer usuari; són
genèrics perquè també serveixin per a les propietats d'una fitxa o d'una nota.
"""

from __future__ import annotations

from PySide6.QtCore import QDate, QEvent, QObject, QRect, QSize, QStringListModel, Qt, QTimer, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QButtonGroup,
    QCalendarWidget,
    QComboBox,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMenu,
    QRadioButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from ..i18n import N_, _
from ..nucli import dates
from ..nucli.metadades import llista_de_text
from . import icones

# La precisió d'una data (`01 - Format.md`, §5: AAAA, AAAA-MM o AAAA-MM-DD).
DIA, MES, ANY = "dia", "mes", "any"
PRECISIONS = ((DIA, N_("Dia, mes i any")), (MES, N_("Només el mes i l'any")), (ANY, N_("Només l'any")))
_FORMATS = {DIA: "yyyy-MM-dd", MES: "yyyy-MM", ANY: "yyyy"}


class TriaEstat(QComboBox):
    """L'estat d'un capítol o d'una escena: es tria de la llista del projecte, no s'hi escriu.

    El valor que ja té el document i no és a la llista hi surt com una entrada més: el document
    mana, i no s'ha de perdre només per mirar-lo."""

    def __init__(self, pare: QWidget | None = None):
        super().__init__(pare)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)

    def posa(self, estats: list[str], actual: str, buit: str) -> None:
        """`buit`: com es diu l'entrada que treu l'estat."""
        entrades = [(buit, ""), *((e, e) for e in estats)]
        if actual and actual not in estats:
            entrades.append((_("{} (no és a la llista)").format(actual), actual))
        if [(self.itemText(i), self.itemData(i)) for i in range(self.count())] != entrades:
            self.clear()
            for nom, valor in entrades:
                self.addItem(nom, valor)
        self.setCurrentIndex(self.findData(actual))

    def valor(self) -> str:
        return self.currentData() or ""

    def wheelEvent(self, event) -> None:
        event.ignore()  # la roda desplaça el panell: no ha de canviar (i desar) l'estat


def precisio_de(valor: str) -> str:
    """La precisió d'una data escrita: `1936` → any, `1936-07` (o `juliol de 1936`) → mes, la resta, dia."""
    valor = dates.iso(valor) or valor.strip()
    return ANY if len(valor) == 4 else MES if len(valor) == 7 else DIA


def data_de(valor: str) -> QDate | None:
    """`1936-07` (o `07/1936`…) → 1 de juliol de 1936. None si no és una data vàlida."""
    valor = dates.iso(valor)
    if valor is None:
        return None
    parts = [int(p) for p in valor.split("-")] + [1, 1]
    data = QDate(parts[0], parts[1], parts[2])
    return data if data.isValid() else None


def text_de_data(data: QDate, precisio: str) -> str:
    return data.toString(_FORMATS[precisio])


class _AmbIcona(QToolButton):
    """Un botó amb una icona de Noto, que es torna a pintar si canvia el tema."""

    def __init__(self, nom: str, pare: QWidget | None = None):
        super().__init__(pare)
        self._nom = nom
        self._pinta()

    def _pinta(self) -> None:
        self.setIcon(icones.icona(self._nom, self.palette().color(QPalette.ColorRole.ButtonText)))

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.PaletteChange:
            self._pinta()
        super().changeEvent(event)


class TriaData(_AmbIcona):
    """El botó del calendari, al costat d'un camp de data.

    Es tria el dia al calendari i, a sota, quina part se'n vol: el dia, només el mes o només
    l'any, perquè una data d'una novel·la sovint no és exacta. Emet `triada` amb el text.
    """

    triada = Signal(str)

    def __init__(self, camp: QLineEdit, pare: QWidget | None = None):
        super().__init__("calendari", pare)
        self.camp = camp
        self.setToolTip(_("Tria la data al calendari"))
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setStyleSheet("QToolButton::menu-indicator { image: none; width: 0; }")
        menu = QMenu(self)
        contingut = QWidget(menu)
        capsa = QVBoxLayout(contingut)
        capsa.setContentsMargins(6, 6, 6, 6)
        self.calendari = QCalendarWidget(contingut)
        self.calendari.setObjectName("calendari")
        self.calendari.setGridVisible(False)
        self.calendari.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.calendari.clicked.connect(self.tria)
        self.calendari.activated.connect(self.tria)
        # Botons d'opció, i no un desplegable: dins d'un menú, un desplegable el tancaria.
        self.precisio = QButtonGroup(contingut)
        opcions = QVBoxLayout()
        opcions.setSpacing(0)
        for clau, nom in PRECISIONS:
            boto = QRadioButton(_(nom), contingut)
            boto.setObjectName(f"precisio_{clau}")
            boto.setProperty("precisio", clau)
            self.precisio.addButton(boto)
            opcions.addWidget(boto)
        capsa.addWidget(self.calendari)
        capsa.addWidget(QLabel(_("Precisió:"), contingut))
        capsa.addLayout(opcions)
        accio = QWidgetAction(menu)
        accio.setDefaultWidget(contingut)
        menu.addAction(accio)
        menu.aboutToShow.connect(self.prepara)
        self.setMenu(menu)

    def prepara(self) -> None:
        """Abans d'obrir-lo: el calendari a la data del camp (o a la que s'hereta) i la seva precisió."""
        valor = self.camp.text() or self.camp.placeholderText()
        data = data_de(valor)
        self.calendari.setSelectedDate(data or QDate.currentDate())
        self.posa_precisio(precisio_de(valor) if data else DIA)
        self.calendari.setFocus()

    def precisio_triada(self) -> str:
        boto = self.precisio.checkedButton()
        return boto.property("precisio") if boto is not None else DIA

    def posa_precisio(self, precisio: str) -> None:
        for boto in self.precisio.buttons():
            boto.setChecked(boto.property("precisio") == precisio)

    def tria(self, data: QDate) -> str:
        text = text_de_data(data, self.precisio_triada())
        self.menu().hide()
        self.triada.emit(text)
        return text


class Flux(QLayout):
    """Els ginys en fila, que salten de línia quan no hi caben (com les paraules d'un text).

    Un sol giny (`omple`) pren l'amplada que queda a la seva línia: el camp on s'escriu.
    """

    def __init__(self, pare: QWidget | None = None, espai: int = 4):
        super().__init__(pare)
        self._items = []
        self._espai = espai
        self.omple: QWidget | None = None
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, amplada: int) -> int:
        return self._disposa(QRect(0, 0, amplada, 0), True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._disposa(rect, False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        mida = QSize()
        for item in self._items:
            mida = mida.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return mida + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _disposa(self, rect: QRect, nomes_mida: bool) -> int:
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, alcada = r.x(), r.y(), 0
        for item in self._items:
            if item.isEmpty():
                continue
            mida = item.sizeHint()
            if item.widget() is not None and item.widget() is self.omple:
                mida.setWidth(max(item.minimumSize().width(), 1))
            if x > r.x() and x + mida.width() > r.right() + 1:
                x, y, alcada = r.x(), y + alcada + self._espai, 0
            amplada = mida.width()
            if item.widget() is not None and item.widget() is self.omple:
                amplada = max(amplada, r.right() + 1 - x)
            if not nomes_mida:
                item.setGeometry(QRect(x, y, amplada, mida.height()))
            x += amplada + self._espai
            alcada = max(alcada, mida.height())
        return y + alcada - rect.y() + m.bottom()


class Etiqueta(QFrame):
    """Un nom de la llista, amb la creu per treure'l. En gris si s'hereta; amb la vora
    puntejada si no té fitxa, i llavors el nom obre un menú per crear-la."""

    def __init__(self, camp: "CampLlista", nom: str, heretat: bool, sense_fitxa: bool):
        super().__init__(camp)
        self.nom = nom
        self.setObjectName("etiqueta")
        estil = "dashed" if sense_fitxa else "solid"
        self.setStyleSheet(f"QFrame#etiqueta {{ border: 1px {estil} palette(mid); border-radius: 9px; }}")
        capsa = QHBoxLayout(self)
        capsa.setContentsMargins(6, 0, 0, 0)
        capsa.setSpacing(0)
        self.boto = QToolButton(self)
        self.boto.setObjectName("nom")
        self.boto.setText(nom)
        self.boto.setAutoRaise(True)
        if heretat:
            self.boto.setForegroundRole(QPalette.ColorRole.PlaceholderText)
            self.setToolTip(_("Heretat del capítol"))
        if sense_fitxa:
            self.setToolTip(_("«{}» no té fitxa: clica-hi per crear-la").format(nom))
            menu = QMenu(self.boto)
            menu.addAction(_("&Crea la fitxa «{}»").format(nom), lambda: camp.crea.emit(nom))
            self.boto.setMenu(menu)
            self.boto.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            self.boto.setStyleSheet("QToolButton::menu-indicator { image: none; width: 0; }")
        self.treu = QToolButton(self)
        self.treu.setObjectName("treu")
        self.treu.setText("×")
        self.treu.setAutoRaise(True)
        self.treu.setToolTip(_("Treu «{}»").format(nom))
        self.treu.clicked.connect(lambda: camp.treu(nom))
        capsa.addWidget(self.boto)
        capsa.addWidget(self.treu)


class _Retroces(QObject):
    """Retrocés amb el camp buit treu l'últim nom (com a Obsidian)."""

    def __init__(self, camp: "CampLlista"):
        super().__init__(camp)
        self.camp = camp

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Backspace \
                and not self.camp.entrada.text() and self.camp.noms():
            self.camp.treu(self.camp.noms()[-1])
            return True
        return False


class _EnEntrar(QObject):
    """Un clic al camp buit, entrar-hi amb el teclat o ↓ mostren els suggeriments. No quan el
    focus torna en tancar-se la llista mateixa (Esc): es tornaria a obrir."""

    PEL_TECLAT = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)

    def __init__(self, camp: "CampLlista"):
        super().__init__(camp)
        self.camp = camp
        self._t = QTimer(self, singleShot=True, interval=0)  # quan Qt hagi acabat amb l'esdeveniment
        self._t.timeout.connect(camp.mostra_suggeriments)

    def eventFilter(self, objecte, event) -> bool:
        tipus = event.type()
        if (tipus == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton) \
                or (tipus == QEvent.Type.FocusIn and event.reason() in self.PEL_TECLAT):
            self._t.start()
        elif tipus == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Down and not self.camp.entrada.text():
            self.camp.mostra_suggeriments()
            return True
        return False


class _EscDeLaLlista(QObject):
    """Amb la llista de suggeriments oberta, Esc la tanca i prou: es reclama abans que la
    drecera de la finestra (que tornaria a l'editor)."""

    def __init__(self, camp: "CampLlista"):
        super().__init__(camp)
        self.camp = camp

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and event.key() == Qt.Key.Key_Escape:
            completador = self.camp.entrada.completer()
            if completador is not None and completador.popup().isVisible():
                event.accept()
                return True
        return False


class CampLlista(QWidget):
    """Una llista de noms (els personatges) en etiquetes, amb un camp al final per afegir-ne.

    El valor és el mateix text que la capçalera, separat per comes (`text`, `setText`). Si el
    camp no en diu cap, es mostren en gris els que s'hereten (`setPlaceholderText`): treure'n
    o afegir-ne un parteix d'aquests, com el menú de triar. Emet `canviat` amb el text nou
    quan l'usuari treu o afegeix un nom, i `crea` amb un nom que no té fitxa.
    """

    canviat = Signal(str)
    crea = Signal(str)

    def __init__(self, guia: str = "", pare: QWidget | None = None, suggereix: bool = False):
        """`suggereix`: en entrar al camp buit ja surten els noms que es poden afegir."""
        super().__init__(pare)
        self._completables: list[str] = []
        self._noms: list[str] = []
        self._heretats: list[str] = []
        self._coneguts: set[str] | None = None  # en minúscules; None: no se sap (no es marca res)
        self._etiquetes: list[Etiqueta] = []
        self.flux = Flux(self)
        self.entrada = QLineEdit(self)
        self.entrada.setObjectName("entrada")
        self.entrada.setPlaceholderText(guia or _("Afegeix…"))
        self.entrada.setMinimumWidth(self.entrada.fontMetrics().horizontalAdvance("M") * 7)
        self.entrada.editingFinished.connect(self._afegeix_entrada)
        self.entrada.textEdited.connect(self._coma)
        self.entrada.installEventFilter(_Retroces(self))
        self._esc = _EscDeLaLlista(self)
        self.entrada.installEventFilter(self._esc)
        if suggereix:
            self.entrada.installEventFilter(_EnEntrar(self))
        self.flux.omple = self.entrada
        self.flux.addWidget(self.entrada)
        politica = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        politica.setHeightForWidth(True)
        self.setSizePolicy(politica)
        self.setFocusProxy(self.entrada)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # l'etiqueta del camp (Alt+R) hi porta el teclat

    # -- valor

    def text(self) -> str:
        return ", ".join(self._noms)

    def setText(self, text: str) -> None:
        noms = llista_de_text(text)
        if noms != self._noms:
            self._noms = noms
            self._refes()

    def placeholderText(self) -> str:
        return ", ".join(self._heretats)

    def setPlaceholderText(self, text: str) -> None:
        heretats = llista_de_text(text)
        if heretats != self._heretats:
            self._heretats = heretats
            self._refes()

    def noms(self) -> list[str]:
        """Els que es veuen: els propis o, si no n'hi ha, els heretats."""
        return list(self._noms or self._heretats)

    def posa_coneguts(self, noms: set[str] | None) -> None:
        """Els noms (en minúscules) que tenen fitxa: els altres es marquen."""
        if noms != self._coneguts:
            self._coneguts = noms
            self._refes()

    def posa_completador(self, noms: list[str]) -> None:
        self._completables = list(noms)
        self._model_noms = QStringListModel(noms, self)
        completador = QCompleter(self._model_noms, self.entrada)
        completador.setMaxVisibleItems(12)
        completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completador.setFilterMode(Qt.MatchFlag.MatchContains)
        # En cua: Qt escriu el nom triat al camp després d'avisar, i hi quedaria.
        completador.activated.connect(self._triat, Qt.ConnectionType.QueuedConnection)
        self.entrada.setCompleter(completador)
        completador.popup().installEventFilter(self._esc)

    def mostra_suggeriments(self) -> None:
        """Amb el camp buit, tots els noms que encara no hi són, sense haver d'escriure res."""
        completador = self.entrada.completer()
        if completador is None or self.entrada.text() or not self.entrada.hasFocus():
            return
        posats = {n.casefold() for n in self.noms()}
        self._model_noms.setStringList([n for n in self._completables if n.casefold() not in posats])
        completador.setCompletionPrefix("")
        completador.complete()

    def _triat(self, nom: str) -> None:
        self.entrada.clear()
        self.afegeix(llista_de_text(nom))

    # -- canvis de l'usuari

    def treu(self, nom: str) -> None:
        noms = [n for n in self.noms() if n.casefold() != nom.casefold()]
        self._noms = noms
        self._refes()
        self.canviat.emit(self.text())

    def afegeix(self, nous: list[str]) -> None:
        noms = self.noms()
        plec = {n.casefold() for n in noms}
        nous = [n for n in dict.fromkeys(nous) if n.casefold() not in plec]
        if not nous:
            return
        self._noms = noms + nous
        self._refes()
        self.canviat.emit(self.text())

    def _afegeix_entrada(self) -> None:
        nous = llista_de_text(self.entrada.text())
        if nous:
            self.entrada.clear()
            self.afegeix(nous)

    def _coma(self, text: str) -> None:
        """Una coma tanca el nom que s'escrivia."""
        if "," in text:
            fet, _coma, resta = text.rpartition(",")
            self.entrada.setText(resta.lstrip())
            self.afegeix(llista_de_text(fet))
        elif text != text.lstrip():  # l'espai després de la coma
            self.entrada.setText(text.lstrip())

    # -- etiquetes

    def _refes(self) -> None:
        for e in self._etiquetes:
            self.flux.removeWidget(e)
            e.hide()  # fins que s'esborri, que no es vegi sota les noves
            e.deleteLater()
        self._etiquetes = []
        self.flux.removeWidget(self.entrada)
        heretat = not self._noms
        for nom in self.noms():
            sense = self._coneguts is not None and nom.casefold() not in self._coneguts
            e = Etiqueta(self, nom, heretat, sense)
            self._etiquetes.append(e)
            self.flux.addWidget(e)
        self.flux.addWidget(self.entrada)
        self.updateGeometry()

    def etiquetes(self) -> list[Etiqueta]:
        return list(self._etiquetes)
