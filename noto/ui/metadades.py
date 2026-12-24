"""Panell de metadades: el capítol obert i l'escena on és el cursor (P7).

El panell només mostra i recull valors: quan se'n canvia un, emet `canvi` i la
finestra l'escriu al text (com una edició més, que es pot desfer) i el desa. El
document mana (P1): el panell no guarda res que no sigui al fitxer.
Un camp s'aplica en sortir-ne o amb Retorn, no a cada tecla.

Per a qui no coneix el format: la data es pot triar al calendari (amb la precisió
que calgui), els personatges són etiquetes, un nom sense fitxa es pot crear des
d'aquí, i un valor que no es pot escriure ho diu sota el mateix camp.
"""

from __future__ import annotations

import html

from PySide6.QtCore import QEvent, QLocale, QObject, QPointF, QSize, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QMenu,
    QToolButton,
    QComboBox,
    QCompleter,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import dates
from ..nucli import metadades as md
from ..nucli.projecte import Capitol, Projecte
from . import temes
from .camps import CampLlista, EtiquetaCamp, Interruptor, TriaData, TriaEstat, pinta_fletxa

CAPITOL = "capitol"  # l'àmbit d'un canvi; el d'una escena és el seu índex
ESCENA = "escena"  # el grup de camps de l'escena (l'àmbit del canvi és l'índex)
GRUP_DE_CAMP = {"pov": "personatges", "lloc": "llocs", "personatges": "personatges"}


class _SortidaDeFocus(QObject):
    """Crida `fn` quan el giny perd el focus (per al quadre de la sinopsi)."""

    def __init__(self, fn, pare):
        super().__init__(pare)
        self.fn = fn

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.FocusOut:
            self.fn()
        return False


def _propietat(w: QWidget, nom: str, valor) -> None:
    """Una propietat que mira el full d'estil: cal tornar-lo a aplicar al giny quan canvia."""
    if w.property(nom) != valor:
        w.setProperty(nom, valor)
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()


class _SeguixCamp(QObject):
    """Un camp amb un botó (la data, els personatges) es veu com un de sol: el marc i el botó,
    si n'hi ha, s'activen amb el camp, i el marc es ressalta quan s'hi escriu."""

    def __init__(self, camp: QWidget, boto: QWidget | None, marc: QWidget):
        super().__init__(marc)
        self.camp, self.boto, self.marc = camp, boto, marc
        self.entrada = camp.focusProxy() or camp
        camp.installEventFilter(self)
        if self.entrada is not camp:
            self.entrada.installEventFilter(self)
        self._activa()

    def _activa(self) -> None:
        if self.boto is not None:
            self.boto.setEnabled(self.camp.isEnabled())
        _propietat(self.marc, "apagat", not self.camp.isEnabled())

    def eventFilter(self, objecte, event) -> bool:
        tipus = event.type()
        if tipus == QEvent.Type.EnabledChange and objecte is self.camp:
            self._activa()
        elif tipus in (QEvent.Type.FocusIn, QEvent.Type.FocusOut) and objecte is self.entrada:
            _propietat(self.marc, "actiu", tipus == QEvent.Type.FocusIn)
        return False


class _AmbFletxa:
    """Un desplegable pla: la fletxa es pinta aquí (un full d'estil la voldria en un fitxer, d'un sol color)."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        pinta_fletxa(self, QPointF(self.width() - 14, self.height() / 2))


class _Desplegable(_AmbFletxa, QComboBox):
    pass


class _TriaEstat(_AmbFletxa, TriaEstat):
    pass


class _BotoFletxa(QToolButton):
    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        pinta_fletxa(self, QPointF(self.width() / 2, self.height() / 2))


def full_d_estil(pal: QPalette, punts: float) -> str:
    """Camps plans i arrodonits, amb la vora fina, i els noms petits i atenuats. Tots els colors
    són de la paleta o barreges seves: segueixen qualsevol tema, també els de l'usuari."""
    R, D = QPalette.ColorRole, QPalette.ColorGroup.Disabled
    finestra, text_finestra = pal.color(R.Window), pal.color(R.WindowText)
    fons, text = pal.color(R.Base), pal.color(R.Text)
    vora = temes.barreja(finestra, text_finestra, 0.18).name()
    vora_sobre = temes.barreja(finestra, text_finestra, 0.38).name()
    atenuat = temes.barreja(finestra, text_finestra, 0.7).name()
    accent = pal.color(R.Accent).name()
    camps = [f'{c}[camp="true"]' for c in ("QLineEdit", "QComboBox", "QPlainTextEdit", "QFrame")]
    tots = lambda estat: ", ".join(c + estat for c in camps)
    return f"""
        {tots("")} {{ background: {fons.name()}; color: {text.name()}; border: 1px solid {vora};
            border-radius: 6px; placeholder-text-color: {pal.color(R.PlaceholderText).name()};
            selection-background-color: {pal.color(R.Highlight).name()};
            selection-color: {pal.color(R.HighlightedText).name()}; }}
        QLineEdit[camp="true"], QComboBox[camp="true"] {{ padding: 4px 7px; }}
        QComboBox[camp="true"] {{ padding-right: 0; }}
        QPlainTextEdit[camp="true"] {{ padding: 2px 3px; }}
        {tots(":hover")} {{ border-color: {vora_sobre}; }}
        {tots(":focus")}, QFrame[actiu="true"] {{ border-color: {accent}; }}
        {tots(":disabled")}, QFrame[apagat="true"] {{ background: {pal.color(D, R.Base).name()};
            color: {pal.color(D, R.Text).name()}; border-color: {vora}; }}
        QComboBox[camp="true"]::drop-down {{ border: none; width: 26px; }}
        QComboBox[camp="true"]::down-arrow {{ image: none; }}
        QComboBox[camp="true"] QLineEdit, QFrame[camp="true"] QLineEdit {{ background: transparent; border: none;
            padding: 0; color: {text.name()}; placeholder-text-color: {pal.color(R.PlaceholderText).name()}; }}
        QComboBox[camp="true"] QLineEdit:disabled, QFrame[camp="true"] QLineEdit:disabled {{
            color: {pal.color(D, R.Text).name()}; }}
        QToolButton[pla="true"] {{ background: transparent; border: none; border-radius: 4px; padding: 3px; }}
        QToolButton[pla="true"]:hover, QToolButton[pla="true"]:focus, QToolButton[pla="true"]:open {{
            background: {temes.barreja(fons, text, 0.14).name()}; }}
        QToolButton[pla="true"]::menu-indicator {{ image: none; width: 0; }}
        QLabel[paper="camp"], QLabel[paper="nota"] {{ color: {atenuat}; font-size: {punts * 0.88:.1f}pt; }}
        QLabel[paper="seccio"] {{ color: {atenuat}; font-size: {punts * 0.88:.1f}pt; font-weight: 600; }}
        QLabel[paper="titol"] {{ font-size: {punts * 1.15:.1f}pt; font-weight: 600; }}
        QFrame[paper="ratlla"] {{ background: {vora}; border: none; }}
        QProgressBar {{ background: {vora}; border: none; border-radius: 2px; }}
        QProgressBar::chunk {{ background: {accent}; border-radius: 2px; }}
    """


class PanellMetadades(QScrollArea):
    canvi = Signal(object, str, object)  # àmbit (CAPITOL o índex d'escena), camp, valor
    obre_tancat = Signal()  # vol desmarcar «tancat»: la finestra ho ha de confirmar
    origen_demanat = Signal(str)  # un enllaç de la línia de la recerca (`mostra_origen`): el seu destí
    estats_demanats = Signal()  # vol canviar la llista d'estats del projecte
    crea_fitxa = Signal(str, str)  # grup, títol: un personatge o un lloc que encara no té fitxa

    def __init__(self, pare: QWidget | None = None):
        super().__init__(pare)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._estil = ""
        # Si el panell és més estret que els camps, es pot desplaçar: mai no se'n talla un tros.
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setMinimumWidth(240)
        self._omplint = False
        self.capitol: Capitol | None = None
        self._projecte: Projecte | None = None
        self.escena: int | None = None
        self._personatges: list[str] = []
        self._coneguts: dict[str, set[str]] | None = None  # grup → títols i àlies, en minúscules
        self._error: tuple | None = None  # (capítol, escena, grup de camps, camp, missatge)
        self.avisos: dict[tuple[str, str], QLabel] = {}

        contingut = QWidget()
        capsa = QVBoxLayout(contingut)
        capsa.setContentsMargins(12, 10, 12, 12)
        capsa.setSpacing(8)
        self.buit = QLabel(_("Les metadades són dels capítols. Obre'n un per veure-les."))
        self.buit.setWordWrap(True)
        self.buit.setAlignment(Qt.AlignmentFlag.AlignTop)
        capsa.addWidget(self.buit)

        # D'on ve una fitxa (o un capítol) portada del vault (§22): l'enllaç per veure la nota.
        self.origen = QLabel(wordWrap=True)
        self.origen.setObjectName("origen")
        self.origen.setTextFormat(Qt.TextFormat.RichText)
        self.origen.linkActivated.connect(self.origen_demanat)
        capsa.addWidget(self.origen)

        # -- capítol
        self.g_capitol, f, self.c_titol = self._seccio(_("Capítol"))
        self.c = {
            "estat": self._estat(CAPITOL),
            "pov": self._desplegable(CAPITOL, "pov"),
            "lloc": self._desplegable(CAPITOL, "lloc"),
            "data": self._linia(CAPITOL, "data", _("AAAA-MM-DD")),
            "personatges": self._llista(CAPITOL),
            "sinopsi": self._sinopsi(),
            "objectiu": self._objectiu(),
            "tancat": self._tancat(),
        }
        for camp, etiqueta in self._etiquetes():
            f.addRow(self._nom_camp(etiqueta), fila := self._amb_tria(CAPITOL, camp, self.c[camp]))
            f.labelForField(fila).setBuddy(self.c[camp])  # els personatges van dins d'un contenidor
            f.addRow(self._avis(CAPITOL, camp))
        self.c_barra = QProgressBar(textVisible=False)
        self.c_barra.setFixedHeight(4)
        f.addRow(self.c_barra)
        self.c_progres = self._paper(QLabel(wordWrap=True), "nota")
        f.addRow(self.c_progres)
        f.addRow(self.c["tancat"])
        capsa.addWidget(self.g_capitol)
        # Sense escena: on són les seves metadades (per a qui no sap què és una escena `###`).
        self.sense_escena = QLabel(wordWrap=True)
        self._paper(self.sense_escena, "nota")
        self.ratlla = self._paper(QFrame(), "ratlla")
        self.ratlla.setFixedHeight(1)
        capsa.addSpacing(4)
        capsa.addWidget(self.ratlla)
        capsa.addWidget(self.sense_escena)

        # -- escena
        self.g_escena, f, self.e_titol = self._seccio(_("Escena"))
        self.e = {
            "estat": self._estat(ESCENA),
            "pov": self._desplegable(ESCENA, "pov"),
            "lloc": self._desplegable(ESCENA, "lloc"),
            "data": self._linia(ESCENA, "data"),
            "personatges": self._llista(ESCENA),
            "sinopsi": self._linia(ESCENA, "sinopsi"),
        }
        for camp, etiqueta in self._etiquetes():
            if camp in self.e:
                f.addRow(self._nom_camp(etiqueta), fila := self._amb_tria(ESCENA, camp, self.e[camp]))
                f.labelForField(fila).setBuddy(self.e[camp])
                f.addRow(self._avis(ESCENA, camp))
        self.e_herencia = QLabel(_("En gris, el que l'escena hereta del capítol."), wordWrap=True)
        self._paper(self.e_herencia, "nota")
        f.addRow(self.e_herencia)
        capsa.addWidget(self.g_escena)
        capsa.addStretch(1)
        for w in (*self.c.values(), *self.e.values()):
            if isinstance(w, (QComboBox, QPlainTextEdit)) or w is self.e["sinopsi"]:
                w.setProperty("camp", True)  # els altres van dins d'un marc (`_marc`)
        self.setWidget(contingut)
        self._posa_estil()
        self.mostra(None, None)

    # -- aspecte

    def _posa_estil(self) -> None:
        contingut = self.widget()
        if contingut is None:
            return
        font = QApplication.font()
        estil = full_d_estil(QApplication.palette(), font.pointSizeF() if font.pointSizeF() > 0 else 10)
        if estil != self._estil:
            self._estil = estil
            contingut.setStyleSheet(estil)
            sinopsi = self.c["sinopsi"]
            sinopsi.setFixedHeight(sinopsi.fontMetrics().lineSpacing() * 4 + 16)
            costat = max(16, round(self.fontMetrics().height() * 0.8))
            for boto in contingut.findChildren(QToolButton):
                if boto.property("pla"):
                    boto.setIconSize(QSize(costat, costat))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.FontChange) and getattr(self, "_estil", ""):
            self._posa_estil()

    @staticmethod
    def _paper(w: QWidget, paper: str) -> QWidget:
        """Quin paper hi fa (nom de camp, nota, títol…): el full d'estil en decideix l'aspecte."""
        w.setProperty("paper", paper)
        return w

    def _nom_camp(self, etiqueta: str) -> QLabel:
        w = self._paper(EtiquetaCamp(etiqueta.rstrip(":")), "camp")
        w.setContentsMargins(1, 8, 0, 0)  # més a prop del seu camp que del de sobre
        return w

    def _seccio(self, nom: str) -> tuple[QWidget, QFormLayout, QLabel]:
        """El capítol o l'escena: què és, el seu títol i, a sota, els camps."""
        w = QWidget()
        w.setAccessibleName(nom)
        f = self._formulari(w)
        f.addRow(self._paper(QLabel(nom), "seccio"))
        titol = self._paper(QLabel(wordWrap=True), "titol")
        f.addRow(titol)
        return w, f, titol

    @staticmethod
    def _etiquetes():
        return (
            ("estat", _("&Estat:")), ("pov", _("&POV:")), ("lloc", _("&Lloc:")), ("data", _("&Data:")),
            ("personatges", _("Pe&rsonatges:")), ("sinopsi", _("&Sinopsi:")), ("objectiu", _("&Objectiu:")),
        )

    # -- ginys

    @staticmethod
    def _formulari(pare: QWidget) -> QFormLayout:
        """L'etiqueta a sobre del camp: el panell és estret i així cada camp en té tota l'amplada."""
        f = QFormLayout(pare)
        f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f.setContentsMargins(0, 0, 0, 0)
        f.setVerticalSpacing(3)
        return f

    def _desplegable(self, ambit, camp: str) -> QComboBox:
        """POV i lloc: es tria de la llista (les fitxes del projecte) o s'escriu."""
        w = _Desplegable(editable=True)
        w.setObjectName(f"{ambit}_{camp}")
        w.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        w.setMinimumContentsLength(8)
        w.activated.connect(lambda _i: self._emet(ambit, camp, w.currentText()))
        w.lineEdit().editingFinished.connect(
            lambda: w.lineEdit().isModified() and self._emet(ambit, camp, w.currentText())
        )
        # Mentre s'hi escriu un nom, l'avís de «no té fitxa» espera que se n'acabi.
        w.lineEdit().textEdited.connect(lambda _t: self._mostra_avis(ambit, camp, ""))
        return w

    def _amb_tria(self, ambit, camp: str, w: QWidget) -> QWidget:
        """Els personatges: el camp i, al costat, un menú per marcar-los de la llista. La data:
        el camp i el calendari."""
        if camp == "data":
            return self._amb_calendari(ambit, w)
        if camp == "objectiu":  # amb full d'estil i sense fletxes, Qt no en deixaria veure el valor
            return self._marc(w)
        if camp != "personatges":
            return w
        boto = _BotoFletxa()
        boto.setObjectName(f"{ambit}_personatges_tria")
        boto.setToolTip(_("Tria els personatges de la llista"))
        boto.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(boto)
        menu.aboutToShow.connect(lambda: self._omple_tria(menu, ambit, w))
        boto.setMenu(menu)
        return self._marc(w, boto, Qt.AlignmentFlag.AlignTop)

    @staticmethod
    def _marc(w: QWidget, boto: QWidget | None = None, alineacio=Qt.AlignmentFlag(0)) -> QWidget:
        """El camp i el seu botó dins d'un sol marc."""
        capsa = QFrame()
        capsa.setProperty("camp", True)
        h = QHBoxLayout(capsa)
        h.setContentsMargins(7, 4, 3, 4)
        h.setSpacing(2)
        h.addWidget(w, 1)
        if boto is not None:
            boto.setProperty("pla", True)
            h.addWidget(boto, 0, alineacio)
        _SeguixCamp(w, boto, capsa)
        return capsa

    def _amb_calendari(self, ambit, w: QLineEdit) -> QWidget:
        boto = TriaData(w)
        boto.setObjectName(f"{ambit}_data_tria")
        boto.posa_rol(QPalette.ColorRole.Text)

        def triada(text: str) -> None:
            w.setText(text)
            self._emet(ambit, "data", text)
        boto.triada.connect(triada)
        # Mentre s'escriu, si la data encara no és vàlida, es diu a sota (sense escriure res).
        w.textEdited.connect(lambda text: self._mostra_avis(ambit, "data", self._avis_data(text)))
        return self._marc(w, boto)

    def _llista(self, ambit) -> CampLlista:
        """Els personatges, en etiquetes: es treuen amb la creu i s'afegeixen escrivint al final."""
        w = CampLlista()
        w.setObjectName(f"{ambit}_personatges")
        w.canviat.connect(lambda text: self._emet(ambit, "personatges", text))
        w.crea.connect(lambda nom: self.crea_fitxa.emit("personatges", nom))
        return w

    def _avis(self, ambit, camp: str) -> QLabel:
        """Sota cada camp: per què no s'ha escrit un valor, o que un nom no té fitxa (amb l'enllaç per crear-la)."""
        w = self._paper(QLabel(wordWrap=True), "nota")
        w.setObjectName(f"{ambit}_{camp}_avis")
        w.setTextFormat(Qt.TextFormat.RichText)
        w.setVisible(False)
        w.linkActivated.connect(lambda href: self._crea_de_l_avis(camp, href))
        self.avisos[(ambit, camp)] = w
        return w

    def _omple_tria(self, menu: QMenu, ambit, w: QLineEdit) -> None:
        menu.clear()
        actuals = md.llista_de_text(w.text() or w.placeholderText())
        plec = {n.casefold() for n in actuals}
        noms = list(dict.fromkeys([*self._personatges, *actuals]))
        if not noms:
            menu.addAction(_("No hi ha cap fitxa a Personatges")).setEnabled(False)
            return
        for nom in noms:
            a = menu.addAction(nom)
            a.setCheckable(True)
            a.setChecked(nom.casefold() in plec)
            a.toggled.connect(lambda marcat, nom=nom: self._tria_personatge(ambit, w, nom, marcat))

    def _tria_personatge(self, ambit, w: QLineEdit, nom: str, marcat: bool) -> None:
        # Si l'escena no en diu cap, es parteix dels que hereta del capítol.
        noms = md.llista_de_text(w.text() or w.placeholderText())
        noms = [n for n in noms if n.casefold() != nom.casefold()]
        if marcat:
            noms.append(nom)
        w.setText(", ".join(noms))
        self._emet(ambit, "personatges", w.text())

    def _ambit(self, ambit):
        return CAPITOL if ambit == CAPITOL else self.escena

    def _emet(self, ambit, camp: str, valor) -> None:
        if not self._omplint and self.capitol is not None:
            a = self._ambit(ambit)
            if a is not None:
                self._error = None
                self.canvi.emit(a, camp, valor)

    # -- avisos sota els camps

    def mostra_error(self, ambit, camp: str, missatge: str) -> None:
        """La finestra no ha pogut escriure el valor: es diu sota el camp, fins que es canviï."""
        grup = CAPITOL if ambit == CAPITOL else ESCENA
        self._error = (self.capitol, self.escena, grup, camp, missatge)
        self._mostra_avis(grup, camp, "⚠ " + html.escape(_("No s'ha canviat: {}").format(missatge), quote=False))

    def _mostra_avis(self, grup: str, camp: str, text: str) -> None:
        w = self.avisos.get((grup, camp))
        if w is not None:
            w.setText(text)
            w.setVisible(bool(text))

    @staticmethod
    def _avis_data(valor: str) -> str:
        if not valor.strip() or dates.iso(valor) is not None:
            return ""
        return "⚠ " + html.escape(_("No és una data: escriu-la com 1657-10-01, 01/10/1657 o 1 d'octubre de 1657, "
                                    "només el mes o l'any, o tria-la al calendari."), quote=False)

    def _avis_fitxa(self, camp: str, valor: str) -> str:
        """`«Joan» no té fitxa. Crea-la`, si el POV o el lloc no és cap fitxa del projecte."""
        grup = GRUP_DE_CAMP.get(camp)
        if not valor.strip() or self._coneguts is None or grup is None \
                or valor.strip().casefold() in self._coneguts.get(grup, set()):
            return ""
        nom = valor.strip()
        return _("«{nom}» no té fitxa. <a href=\"{href}\">Crea-la</a>").format(
            nom=html.escape(nom, quote=False), href=html.escape(nom))

    def _avis_estat(self, valor: str) -> str:
        if not valor or self._projecte is None or self._projecte.estat_conegut(valor):
            return ""
        return _("«{nom}» no és a la llista d'estats del projecte. <a href=\"estats\">Edita la llista…</a>").format(
            nom=html.escape(valor, quote=False))

    def _crea_de_l_avis(self, camp: str, nom: str) -> None:
        if camp == "estat":
            self.estats_demanats.emit()
            return
        if (grup := GRUP_DE_CAMP.get(camp)) is not None:
            self.crea_fitxa.emit(grup, html.unescape(nom))

    def _posa_avisos(self, grup: str, valors: dict[str, str]) -> None:
        """Els avisos d'un grup de camps per als valors que hi ha al document."""
        self._mostra_avis(grup, "estat", self._avis_estat(valors.get("estat", "")))
        for camp in ("pov", "lloc", "data"):
            valor = valors.get(camp, "")
            self._mostra_avis(grup, camp, self._avis_data(valor) if camp == "data" else self._avis_fitxa(camp, valor))
        for camp in self.c if grup == CAPITOL else self.e:
            if camp not in ("estat", "pov", "lloc", "data"):
                self._mostra_avis(grup, camp, "")
        if self._error is not None:
            capitol, escena, g, camp, missatge = self._error
            if capitol is self.capitol and g == grup and (g == CAPITOL or escena == self.escena):
                self._mostra_avis(g, camp, "⚠ " + html.escape(_("No s'ha canviat: {}").format(missatge), quote=False))

    def _linia(self, ambit, camp: str, guia: str = "") -> QLineEdit:
        w = QLineEdit(placeholderText=guia)
        w.setObjectName(f"{ambit}_{camp}")
        w.editingFinished.connect(lambda: w.isModified() and self._emet(ambit, camp, w.text()))
        return w

    def _estat(self, ambit) -> TriaEstat:
        """Només els estats del projecte: la llista es canvia a les dades del projecte."""
        w = _TriaEstat()
        w.setObjectName(f"{ambit}_estat")
        w.activated.connect(lambda _i: self._emet(ambit, "estat", w.valor()))
        return w

    def _sinopsi(self) -> QPlainTextEdit:
        w = QPlainTextEdit()
        w.setObjectName("capitol_sinopsi")
        w.setTabChangesFocus(True)
        w.installEventFilter(_SortidaDeFocus(
            lambda: w.document().isModified() and self._emet(CAPITOL, "sinopsi", w.toPlainText()), self
        ))
        return w

    def _objectiu(self) -> QSpinBox:
        w = QSpinBox()
        w.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)  # s'hi escriu, o amb ↑ i ↓
        w.setObjectName("capitol_objectiu")
        w.setFrame(False)
        w.setRange(0, 10_000_000)
        w.setSingleStep(500)
        w.setSpecialValueText("—")
        w.setSuffix(_(" paraules"))
        w.setGroupSeparatorShown(True)
        w.editingFinished.connect(lambda: self._emet(CAPITOL, "objectiu", str(w.value()) if w.value() else ""))
        return w

    def _tancat(self) -> QCheckBox:
        w = Interruptor(_("&Tancat"))
        w.setToolTip(_("Un capítol tancat (tancat: si) no es pot canviar sense confirmar-ho"))
        w.setObjectName("capitol_tancat")

        def canviat(marcat: bool) -> None:
            if self._omplint or self.capitol is None:
                return
            if marcat:
                self._emet(CAPITOL, "tancat", True)
            else:
                # Obrir-lo és escriure en un capítol tancat: ho decideix la finestra.
                self._omplint = True
                w.setChecked(True)
                self._omplint = False
                self.obre_tancat.emit()

        w.toggled.connect(canviat)
        return w

    # -- mostrar

    def mostra(self, projecte: Projecte | None, capitol: Capitol | None, escena: int | None = None,
               editable: bool = True, paraules: tuple[int, list[int]] | None = None) -> None:
        """Omple el panell. Els camps on s'està escrivint no es toquen."""
        self.capitol = capitol
        self._projecte = projecte
        escenes = capitol.escenes if capitol is not None else []
        self.escena = escena if escena is not None and escena < len(escenes) else None
        self.buit.setVisible(capitol is None)
        self.origen.setVisible(False)  # si en té, després ho diu `mostra_origen`
        self.g_capitol.setVisible(capitol is not None)
        self.g_escena.setVisible(self.escena is not None)
        self.sense_escena.setVisible(capitol is not None and self.escena is None)
        self.ratlla.setVisible(capitol is not None)
        if capitol is not None and self.escena is None:
            self.sense_escena.setText(
                _("Posa el cursor dins d'una escena per veure'n i canviar-ne les metadades.") if escenes
                else _("Aquest capítol no té escenes. Les escenes comencen amb un títol ### "
                       "(Projecte → Escena nova…)."))
        if capitol is None:
            return
        if paraules is None:
            paraules = capitol.recompte()  # a la memòria cau mentre el text no canvia
        self._omplint = True
        try:
            self._omple_capitol(projecte, capitol, editable, paraules)
            if self.escena is not None:
                self._omple_escena(projecte, capitol, escenes[self.escena], editable, paraules)
        finally:
            self._omplint = False

    def mostra_origen(self, text: str) -> None:
        """La línia de la recerca (HTML) del document obert; d'una fitxa, en lloc de l'avís que les
        metadades són dels capítols."""
        self.origen.setText(text)
        self.origen.setVisible(bool(text))
        self.buit.setVisible(self.capitol is None and not text)

    def _posa(self, w, valor) -> None:
        if isinstance(w, CampLlista):  # les etiquetes, sempre; el que s'hi escriu no es toca
            w.setText(valor)
            return
        if w.hasFocus() or (isinstance(w, QComboBox) and w.lineEdit().hasFocus()):
            return
        if isinstance(w, QLineEdit):
            if w.text() != valor:
                w.setText(valor)
            w.setModified(False)
        elif isinstance(w, QComboBox):
            w.setCurrentText(valor)
            w.lineEdit().setModified(False)
        elif isinstance(w, QPlainTextEdit):
            if w.toPlainText() != valor:
                w.setPlainText(valor)
            w.document().setModified(False)
        elif isinstance(w, QSpinBox):
            w.setValue(int(valor) if valor.isdigit() else 0)
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(valor))

    def _estats(self) -> list[str]:
        return self._projecte.estats_per_triar if self._projecte is not None else []

    def oblida_llistes(self) -> None:
        """Hi ha fitxes noves: les llistes (i els avisos de «no té fitxa») s'han de tornar a fer."""
        self._completat = None

    def _completa(self, projecte: Projecte | None) -> None:
        """Les llistes de POV, lloc i personatges: els títols de les fitxes (i els àlies, per completar)."""
        if projecte is None:
            return
        grups = projecte.grups
        titols = lambda grup: sorted({f.titol for f in grups.get(grup, [])}, key=str.casefold)
        noms = lambda grup: sorted({n for f in grups.get(grup, []) for n in (f.titol, *f.alies)}, key=str.casefold)
        self._personatges = titols("personatges")
        self._coneguts = {grup: {n.casefold() for n in noms(grup)} for grup in ("personatges", "llocs")}
        for w in (self.c["personatges"], self.e["personatges"]):
            w.posa_coneguts(self._coneguts["personatges"])
            w.posa_completador(noms("personatges"))
        for camps in (self.c, self.e):
            for camp, grup in (("pov", "personatges"), ("lloc", "llocs")):
                w = camps[camp]
                text = w.currentText()
                w.blockSignals(True)
                w.clear()
                w.addItems(["", *titols(grup)])
                w.setCurrentText(text)
                w.blockSignals(False)
                completador = QCompleter(noms(grup), w)
                completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                completador.setFilterMode(Qt.MatchFlag.MatchContains)
                w.setCompleter(completador)

    def _omple_capitol(self, projecte, capitol: Capitol, editable: bool, paraules) -> None:
        cap = capitol.capcalera
        self.c_titol.setText(capitol.titol)
        if projecte is not None and getattr(self, "_completat", None) is not projecte:
            self._completa(projecte)
            self._completat = projecte
        self.c["estat"].posa(self._estats(), cap.text_de("estat") or "", _("Sense estat"))
        for camp in ("pov", "lloc", "data", "sinopsi", "objectiu"):
            self._posa(self.c[camp], cap.text_de(camp) or "")
        self._posa(self.c["personatges"], ", ".join(cap.llista("personatges")))
        self._posa(self.c["tancat"], capitol.tancat)
        self._posa_avisos(CAPITOL, {camp: cap.text_de(camp) or "" for camp in ("estat", "pov", "lloc", "data")})
        for camp, w in self.c.items():
            w.setEnabled(editable or camp == "tancat")
        total = paraules[0]
        objectiu = cap.text_de("objectiu") or ""
        te_objectiu = objectiu.isdigit() and int(objectiu) > 0
        self.c_barra.setVisible(te_objectiu)
        if te_objectiu:
            self.c_barra.setValue(min(100, round(100 * total / int(objectiu))))
            nombre = QLocale().toString  # 4.000, com la xifra de l'objectiu
            self.c_progres.setText(_("{} de {} paraules ({:.0f} %)").format(
                nombre(total), nombre(int(objectiu)), 100 * total / int(objectiu)))
        else:
            self.c_progres.setText(ngettext("{} paraula", "{} paraules", total).format(QLocale().toString(total)))

    def _omple_escena(self, projecte, capitol: Capitol, escena, editable: bool, paraules) -> None:
        n = paraules[1][self.escena] if self.escena < len(paraules[1]) else 0
        self.e_titol.setText(escena.titol + "  ·  " + ngettext("{} paraula", "{} paraules", n).format(n))
        propis = escena.metadades or {}
        cap = capitol.capcalera
        heretat = cap.text_de("estat") or ""
        self.e["estat"].posa(self._estats(), propis.get("estat", ""),
                             _("El del capítol: {}").format(heretat) if heretat else _("Sense estat"))
        self.e["estat"].setEnabled(editable)
        hereta = False
        for camp, w in self.e.items():
            if camp == "estat":  # el del capítol ja el diu la primera entrada
                continue
            # El que l'escena no diu, ho hereta del capítol (annex A): es veu com a guia, en gris.
            del_capitol = ", ".join(cap.llista(camp)) if camp in md.LLISTES else (cap.text_de(camp) or "")
            hereta = hereta or bool(del_capitol and camp not in propis)
            (w.lineEdit() if isinstance(w, QComboBox) else w).setPlaceholderText(del_capitol)
            self._posa(w, propis.get(camp, ""))
            w.setEnabled(editable)
        self.e_herencia.setVisible(hereta)
        self._posa_avisos(ESCENA, propis)
