"""Preferències de l'aplicació: un sol model, desat al fitxer INI (P1), i el diàleg.

Els menús i les dreceres (F7, Ctrl+Shift+M…) canvien el mateix model que el
diàleg; per afegir una preferència nova n'hi ha prou d'afegir-la aquí.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFontComboBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _
from .config import config
from .editor import COLUMNA_CARACTERS, ESPAI_PARAGRAFS, MIDA_MAXIMA, MIDA_MINIMA

IDIOMES = [("ca", "Català"), ("es", "Castellano")]


@dataclass
class Preferencies:
    # Editor
    font_familia: str = ""  # buit: la del sistema
    font_mida: int = 0  # en punts; 0: la per defecte
    columna: int = COLUMNA_CARACTERS
    espai_paragrafs: int = ESPAI_PARAGRAFS  # % d'una línia; 0: cap
    # Escriptura
    tipografia: bool = True
    maquina_escriure: bool = False
    enfocament: bool = False
    # Corrector
    corrector: bool = True
    idioma: str = "ca"  # quan ni el document ni el projecte no en diuen
    # Desat
    autodesat_s: int = 3

    # Clau del fitxer INI de cada camp. Les de l'editor ja existien: no es canvien.
    CLAUS = {
        "font_familia": "editor/font_familia",
        "font_mida": "editor/font_mida",
        "columna": "editor/columna",
        "espai_paragrafs": "editor/espai_paragrafs",
        "tipografia": "editor/tipografia",
        "maquina_escriure": "editor/maquina_escriure",
        "enfocament": "editor/enfocament",
        "corrector": "editor/corrector",
        "idioma": "corrector/idioma",
        "autodesat_s": "desat/autodesat_s",
    }

    # Límits dels valors numèrics: el que en surt es retalla.
    LIMITS = {"espai_paragrafs": (0, 200), "font_mida": (0, MIDA_MAXIMA), "columna": (40, 200), "autodesat_s": (1, 60)}

    @classmethod
    def llegeix(cls) -> "Preferencies":
        """Llegeix el fitxer INI. Un valor que no s'entén es queda amb el per defecte."""
        cfg = config()
        p = cls()
        for f in fields(cls):
            clau = cls.CLAUS[f.name]
            if not cfg.contains(clau):
                continue
            cru = cfg.value(clau)
            defecte = getattr(p, f.name)
            try:
                if isinstance(defecte, bool):
                    valor = str(cru).strip().lower() in ("true", "1", "si", "sí", "yes")
                elif isinstance(defecte, int):
                    valor = round(float(str(cru).strip()))  # «27.1» d'abans → 27
                elif isinstance(defecte, float):
                    valor = float(str(cru).strip())
                else:
                    valor = str(cru)
            except ValueError:
                continue
            if f.name in cls.LIMITS:
                minim, maxim = cls.LIMITS[f.name]
                valor = min(maxim, max(minim, valor))
            setattr(p, f.name, valor)
        if p.idioma not in dict(IDIOMES):
            p.idioma = cls.idioma
        return p

    def desa(self) -> None:
        cfg = config()
        for f in fields(self):
            cfg.setValue(self.CLAUS[f.name], getattr(self, f.name))
        cfg.sync()


class DialegPreferencies(QDialog):
    def __init__(self, prefs: Preferencies, font_sistema: QFont, parent=None, vista_previa=None):
        """`vista_previa(Preferencies)`, si n'hi ha, es crida a cada canvi per veure'l a l'editor."""
        super().__init__(parent)
        self._vista_previa = vista_previa
        self.setWindowTitle(_("Preferències"))
        self._font_sistema = font_sistema
        pestanyes = QTabWidget()

        # -- Editor
        editor = QWidget()
        f = QFormLayout(editor)
        self.familia = QFontComboBox()
        self.mida = QSpinBox(suffix=" pt")
        self.mida.setRange(MIDA_MINIMA, MIDA_MAXIMA)
        self.columna = QSpinBox(suffix=_(" caràcters"))
        self.columna.setRange(40, 200)
        f.addRow(_("Tipus de lletra:"), self.familia)
        f.addRow(_("Mida:"), self.mida)
        f.addRow(_("Amplada de la columna de text:"), self.columna)
        self.espai = QSpinBox(suffix=_(" % d'una línia"), singleStep=10)
        self.espai.setRange(0, 200)
        self.espai.setSpecialValueText(_("cap"))
        self.espai.setToolTip(_("Espai que es veu entre dues línies seguides. El fitxer no canvia."))
        f.addRow(_("Espai entre paràgrafs:"), self.espai)
        f.addRow(QLabel(_("Ctrl++ i Ctrl+- canvien la mida mentre escrius; Ctrl+0 la restableix.")))
        pestanyes.addTab(editor, _("Editor"))

        # -- Escriptura
        escriptura = QWidget()
        f = QFormLayout(escriptura)
        self.tipografia = QCheckBox(_("Tipografia automàtica: « » — … ’"))
        self.maquina = QCheckBox(_("Mode màquina d'escriure (Ctrl+Shift+M)"))
        self.enfocament = QCheckBox(_("Mode enfocament (Ctrl+Shift+E)"))
        for w in (self.tipografia, self.maquina, self.enfocament):
            f.addRow(w)
        pestanyes.addTab(escriptura, _("Escriptura"))

        # -- Corrector
        corrector = QWidget()
        f = QFormLayout(corrector)
        self.corrector = QCheckBox(_("Revisa l'ortografia mentre escric (F7)"))
        self.idioma = QComboBox()
        for codi, nom in IDIOMES:
            self.idioma.addItem(nom, codi)
        f.addRow(self.corrector)
        f.addRow(_("Idioma per defecte:"), self.idioma)
        nota = QLabel(_("L'idioma del document o del projecte (idioma: a la capçalera) té prioritat."))
        nota.setWordWrap(True)
        f.addRow(nota)
        pestanyes.addTab(corrector, _("Corrector"))

        # -- Desat
        desat = QWidget()
        f = QFormLayout(desat)
        self.autodesat = QSpinBox(suffix=" s")
        self.autodesat.setRange(1, 60)
        f.addRow(_("Desa automàticament després de:"), self.autodesat)
        nota = QLabel(_(
            "Noto desa sol quan deixes d'escriure aquesta estona, quan canvies de document i "
            "quan surts. Abans del primer desat de cada document en guarda una còpia a .versions/."
        ))
        nota.setWordWrap(True)
        f.addRow(nota)
        pestanyes.addTab(desat, _("Desat"))

        botons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        botons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(
            lambda: self._mostra(Preferencies())
        )

        disposicio = QVBoxLayout(self)
        disposicio.addWidget(pestanyes)
        disposicio.addWidget(botons)
        self._mostra(prefs)
        if vista_previa is not None:
            for senyal in (
                self.familia.currentFontChanged, self.mida.valueChanged,
                self.columna.valueChanged, self.espai.valueChanged,
            ):
                senyal.connect(lambda *_: self._vista_previa(self.valors()))

    def _mostra(self, p: Preferencies) -> None:
        self._mostrades = p
        self.familia.setCurrentFont(QFont(p.font_familia) if p.font_familia else self._font_sistema)
        self.mida.setValue(p.font_mida or self._font_sistema.pointSize())
        # El selector mostra el nom real de la font; si no es toca, es conserva el valor.
        self._familia_mostrada = self.familia.currentFont().family()
        self._mida_mostrada = self.mida.value()
        self.columna.setValue(p.columna)
        self.espai.setValue(p.espai_paragrafs)
        self.tipografia.setChecked(p.tipografia)
        self.maquina.setChecked(p.maquina_escriure)
        self.enfocament.setChecked(p.enfocament)
        self.corrector.setChecked(p.corrector)
        i = self.idioma.findData(p.idioma)
        self.idioma.setCurrentIndex(i if i >= 0 else 0)
        self.autodesat.setValue(p.autodesat_s)

    def valors(self) -> Preferencies:
        familia = self.familia.currentFont().family()
        mida = self.mida.value()
        return Preferencies(
            font_familia=self._mostrades.font_familia if familia == self._familia_mostrada else familia,
            font_mida=self._mostrades.font_mida if mida == self._mida_mostrada else mida,
            columna=self.columna.value(),
            espai_paragrafs=self.espai.value(),
            tipografia=self.tipografia.isChecked(),
            maquina_escriure=self.maquina.isChecked(),
            enfocament=self.enfocament.isChecked(),
            corrector=self.corrector.isChecked(),
            idioma=self.idioma.currentData(),
            autodesat_s=self.autodesat.value(),
        )
