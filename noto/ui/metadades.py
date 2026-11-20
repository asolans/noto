"""Panell de metadades: el capítol obert i l'escena on és el cursor (P7).

El panell només mostra i recull valors: quan se'n canvia un, emet `canvi` i la
finestra l'escriu al text (com una edició més, que es pot desfer) i el desa.
Un camp s'aplica en sortir-ne o amb Retorn, no a cada tecla.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QLocale, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import metadades as md
from ..nucli.projecte import Capitol, Projecte

CAPITOL = "capitol"  # l'àmbit d'un canvi; el d'una escena és el seu índex


class _SortidaDeFocus(QObject):
    """Crida `fn` quan el giny perd el focus (per al quadre de la sinopsi)."""

    def __init__(self, fn, pare):
        super().__init__(pare)
        self.fn = fn

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.FocusOut:
            self.fn()
        return False


class PanellMetadades(QScrollArea):
    canvi = Signal(object, str, object)  # àmbit (CAPITOL o índex d'escena), camp, valor
    obre_tancat = Signal()  # vol desmarcar «tancat»: la finestra ho ha de confirmar

    def __init__(self, pare: QWidget | None = None):
        super().__init__(pare)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumWidth(240)
        self._omplint = False
        self.capitol: Capitol | None = None
        self.escena: int | None = None

        contingut = QWidget()
        capsa = QVBoxLayout(contingut)
        self.buit = QLabel(_("Les metadades són dels capítols. Obre'n un per veure-les."))
        self.buit.setWordWrap(True)
        self.buit.setAlignment(Qt.AlignmentFlag.AlignTop)
        capsa.addWidget(self.buit)

        # -- capítol
        self.g_capitol = QGroupBox(_("Capítol"))
        f = QFormLayout(self.g_capitol)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.c_titol = QLabel(wordWrap=True)
        font = self.c_titol.font()
        font.setBold(True)
        self.c_titol.setFont(font)
        f.addRow(self.c_titol)
        self.c = {
            "estat": self._estat(CAPITOL),
            "pov": self._linia(CAPITOL, "pov"),
            "lloc": self._linia(CAPITOL, "lloc"),
            "data": self._linia(CAPITOL, "data", _("AAAA-MM-DD")),
            "personatges": self._linia(CAPITOL, "personatges", _("Anna, Neus")),
            "sinopsi": self._sinopsi(),
            "objectiu": self._objectiu(),
            "tancat": self._tancat(),
        }
        for camp, etiqueta in self._etiquetes():
            f.addRow(etiqueta, self.c[camp])
        self.c_progres = QLabel()
        f.addRow("", self.c_progres)
        f.addRow(self.c["tancat"])
        capsa.addWidget(self.g_capitol)

        # -- escena
        self.g_escena = QGroupBox(_("Escena"))
        f = QFormLayout(self.g_escena)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.e_titol = QLabel(wordWrap=True)
        self.e_titol.setFont(font)
        f.addRow(self.e_titol)
        self.e = {
            "estat": self._estat("escena"),
            "pov": self._linia("escena", "pov"),
            "lloc": self._linia("escena", "lloc"),
            "data": self._linia("escena", "data"),
            "personatges": self._linia("escena", "personatges"),
            "sinopsi": self._linia("escena", "sinopsi"),
        }
        for camp, etiqueta in self._etiquetes():
            if camp in self.e:
                f.addRow(etiqueta, self.e[camp])
        self.e_herencia = QLabel(_("En gris, el que l'escena hereta del capítol."), wordWrap=True)
        self.e_herencia.setEnabled(False)
        f.addRow(self.e_herencia)
        capsa.addWidget(self.g_escena)
        capsa.addStretch(1)
        self.setWidget(contingut)
        self.mostra(None, None)

    @staticmethod
    def _etiquetes():
        return (
            ("estat", _("&Estat:")), ("pov", _("&POV:")), ("lloc", _("&Lloc:")), ("data", _("&Data:")),
            ("personatges", _("Pe&rsonatges:")), ("sinopsi", _("&Sinopsi:")), ("objectiu", _("&Objectiu:")),
        )

    # -- ginys

    def _ambit(self, ambit):
        return CAPITOL if ambit == CAPITOL else self.escena

    def _emet(self, ambit, camp: str, valor) -> None:
        if not self._omplint and self.capitol is not None:
            a = self._ambit(ambit)
            if a is not None:
                self.canvi.emit(a, camp, valor)

    def _linia(self, ambit, camp: str, guia: str = "") -> QLineEdit:
        w = QLineEdit(placeholderText=guia)
        w.setObjectName(f"{ambit}_{camp}")
        w.editingFinished.connect(lambda: w.isModified() and self._emet(ambit, camp, w.text()))
        return w

    def _estat(self, ambit) -> QComboBox:
        w = QComboBox(editable=True)
        w.setObjectName(f"{ambit}_estat")
        w.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        w.activated.connect(lambda _i: self._emet(ambit, "estat", w.currentText()))
        w.lineEdit().editingFinished.connect(
            lambda: w.lineEdit().isModified() and self._emet(ambit, "estat", w.currentText())
        )
        return w

    def _sinopsi(self) -> QPlainTextEdit:
        w = QPlainTextEdit()
        w.setObjectName("capitol_sinopsi")
        w.setTabChangesFocus(True)
        w.setFixedHeight(w.fontMetrics().lineSpacing() * 4 + 12)
        w.installEventFilter(_SortidaDeFocus(
            lambda: w.document().isModified() and self._emet(CAPITOL, "sinopsi", w.toPlainText()), self
        ))
        return w

    def _objectiu(self) -> QSpinBox:
        w = QSpinBox()
        w.setObjectName("capitol_objectiu")
        w.setRange(0, 10_000_000)
        w.setSingleStep(500)
        w.setSpecialValueText("—")
        w.setSuffix(_(" paraules"))
        w.setGroupSeparatorShown(True)
        w.editingFinished.connect(lambda: self._emet(CAPITOL, "objectiu", str(w.value()) if w.value() else ""))
        return w

    def _tancat(self) -> QCheckBox:
        w = QCheckBox(_("&Tancat"))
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
        escenes = capitol.escenes if capitol is not None else []
        self.escena = escena if escena is not None and escena < len(escenes) else None
        self.buit.setVisible(capitol is None)
        self.g_capitol.setVisible(capitol is not None)
        self.g_escena.setVisible(self.escena is not None)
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

    def _posa(self, w, valor) -> None:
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

    def _estats(self, w: QComboBox, projecte: Projecte | None, actual: str) -> None:
        estats = ["", *(projecte.estats if projecte else [])]
        if [w.itemText(i) for i in range(w.count())] != estats:
            text = w.currentText()
            w.clear()
            w.addItems(estats)
            w.setCurrentText(text)
        conegut = projecte is None or projecte.estat_conegut(actual or None)
        w.setToolTip("" if conegut else _("«{}» no és a la llista d'estats del projecte").format(actual))

    def _completa(self, projecte: Projecte | None) -> None:
        if projecte is None:
            return
        grups = projecte.grups
        noms = lambda grup: sorted({n for f in grups.get(grup, []) for n in (f.titol, *f.alies)}, key=str.casefold)
        for camps in (self.c, self.e):
            for camp, grup in (("pov", "personatges"), ("lloc", "llocs")):
                completador = QCompleter(noms(grup), camps[camp])
                completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                completador.setFilterMode(Qt.MatchFlag.MatchContains)
                camps[camp].setCompleter(completador)

    def _omple_capitol(self, projecte, capitol: Capitol, editable: bool, paraules) -> None:
        cap = capitol.capcalera
        self.c_titol.setText(capitol.titol)
        if projecte is not None and getattr(self, "_completat", None) is not projecte:
            self._completa(projecte)
            self._completat = projecte
        self._estats(self.c["estat"], projecte, cap.text_de("estat") or "")
        for camp in ("estat", "pov", "lloc", "data", "sinopsi", "objectiu"):
            self._posa(self.c[camp], cap.text_de(camp) or "")
        self._posa(self.c["personatges"], ", ".join(cap.llista("personatges")))
        self._posa(self.c["tancat"], capitol.tancat)
        for camp, w in self.c.items():
            w.setEnabled(editable or camp == "tancat")
        total = paraules[0]
        objectiu = cap.text_de("objectiu") or ""
        if objectiu.isdigit() and int(objectiu) > 0:
            nombre = QLocale().toString  # 4.000, com la xifra de l'objectiu
            self.c_progres.setText(_("{} de {} paraules ({:.0f} %)").format(
                nombre(total), nombre(int(objectiu)), 100 * total / int(objectiu)))
        else:
            self.c_progres.setText(ngettext("{} paraula", "{} paraules", total).format(QLocale().toString(total)))

    def _omple_escena(self, projecte, capitol: Capitol, escena, editable: bool, paraules) -> None:
        n = paraules[1][self.escena] if self.escena < len(paraules[1]) else 0
        self.e_titol.setText(escena.titol + "  ·  " + ngettext("{} paraula", "{} paraules", n).format(n))
        propis = escena.metadades or {}
        self._estats(self.e["estat"], projecte, propis.get("estat", ""))
        cap = capitol.capcalera
        hereta = False
        for camp, w in self.e.items():
            # El que l'escena no diu, ho hereta del capítol (annex A): es veu com a guia, en gris.
            del_capitol = ", ".join(cap.llista(camp)) if camp in md.LLISTES else (cap.text_de(camp) or "")
            hereta = hereta or bool(del_capitol and camp not in propis)
            (w.lineEdit() if isinstance(w, QComboBox) else w).setPlaceholderText(del_capitol)
            self._posa(w, propis.get(camp, ""))
            w.setEnabled(editable)
        self.e_herencia.setVisible(hereta)
