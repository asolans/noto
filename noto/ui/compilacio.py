"""El diàleg de Fitxer → Compila el manuscrit (`noto/nucli/compilacio.py`).

Les opcions triades es recorden a `[compilacio]` de `noto.ini` (P1); el
fitxer de sortida, per projecte no, perquè només és un camí.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _
from ..nucli import compilacio as comp
from ..nucli.noms import slug

ESCENES = [
    (comp.ESCENES_SEPARADOR, _("Una ratlla entre escenes (* * *)")),
    (comp.ESCENES_TITOLS, _("El títol de cada escena")),
    (comp.ESCENES_RES, _("Res: el text continua")),
]
PARAGRAFS = [
    (comp.PARAGRAFS_AUTO, _("Automàtic, per a cada capítol")),
    (comp.PARAGRAFS_LINIA, _("Cada línia és un paràgraf (com a l'editor)")),
    (comp.PARAGRAFS_MARKDOWN, _("Una línia buida separa els paràgrafs (Markdown)")),
]


class DialegCompila(QDialog):
    def __init__(self, titol_projecte: str, carpeta: Path, cfg: QSettings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Compila el manuscrit"))
        self.cfg = cfg
        self.te_pandoc = comp.pandoc() is not None

        self.c_format = QComboBox()
        for ext, nom in comp.FORMATS.items():
            self.c_format.addItem(f"{nom} (.{ext})", ext)
            if ext != "md" and not self.te_pandoc:
                self.c_format.model().item(self.c_format.count() - 1).setEnabled(False)
        self.c_escenes = QComboBox()
        for valor, text in ESCENES:
            self.c_escenes.addItem(text, valor)
        self.c_paragrafs = QComboBox()
        for valor, text in PARAGRAFS:
            self.c_paragrafs.addItem(text, valor)
        self.c_paragrafs.setToolTip(_(
            "Automàtic: si un capítol talla els paràgrafs en diverses línies, es llegeix com a "
            "Markdown; si no, cada línia és un paràgraf, com es veu a l'editor."
        ))
        self.x_titols = QCheckBox(_("Cada capítol comença amb el seu títol"))

        self.e_desti = QLineEdit()
        self.e_desti.setMinimumWidth(360)  # que el camí es llegeixi sencer
        b_tria = QPushButton(_("&Tria…"))
        b_tria.clicked.connect(self._tria)
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        fila.addWidget(self.e_desti, 1)
        fila.addWidget(b_tria)
        w_desti = QWidget()
        w_desti.setLayout(fila)

        form = QFormLayout()
        form.addRow(_("&Format:"), self.c_format)
        form.addRow(_("&Escenes:"), self.c_escenes)
        form.addRow(_("&Paràgrafs:"), self.c_paragrafs)
        form.addRow("", self.x_titols)
        form.addRow(_("&Desa a:"), w_desti)
        form.labelForField(w_desti).setBuddy(self.e_desti)  # Alt+D va al camp, no al contenidor

        capa = QVBoxLayout(self)
        capa.addLayout(form)
        if not self.te_pandoc:
            avis = QLabel(_("Per exportar en altres formats que Markdown cal tenir instal·lat pandoc."))
            avis.setWordWrap(True)
            capa.addWidget(avis)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.b_compila = botons.addButton(_("&Compila"), QDialogButtonBox.ButtonRole.AcceptRole)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        capa.addWidget(botons)

        # Valors recordats.
        self._tria_dades(self.c_escenes, cfg.value("compilacio/escenes", comp.ESCENES_SEPARADOR))
        self._tria_dades(self.c_paragrafs, cfg.value("compilacio/paragrafs", comp.PARAGRAFS_AUTO))
        self.x_titols.setChecked(cfg.value("compilacio/titols", True) not in (False, "false"))
        format_ = cfg.value("compilacio/format", "md")
        if format_ != "md" and not self.te_pandoc:
            format_ = "md"
        self._tria_dades(self.c_format, format_)
        self.e_desti.setText(str(carpeta / f"{slug(titol_projecte)}.{self.format()}"))
        self.c_format.currentIndexChanged.connect(self._canvia_extensio)
        self.e_desti.textChanged.connect(lambda t: self.b_compila.setEnabled(bool(t.strip())))

    @staticmethod
    def _tria_dades(combo: QComboBox, valor) -> None:
        i = combo.findData(valor)
        if i >= 0:
            combo.setCurrentIndex(i)

    def format(self) -> str:
        return self.c_format.currentData()

    def _canvia_extensio(self) -> None:
        text = self.e_desti.text().strip()
        if text:
            self.e_desti.setText(str(Path(text).with_suffix("." + self.format())))

    def _tria(self) -> None:
        ext = self.format()
        cami, _filtre = QFileDialog.getSaveFileName(
            self, _("Compila el manuscrit"), self.e_desti.text(), f"{comp.FORMATS[ext]} (*.{ext})"
        )
        if cami:
            if Path(cami).suffix.lower() != "." + ext:
                cami += "." + ext
            self.e_desti.setText(cami)

    def opcions(self) -> comp.Opcions:
        return comp.Opcions(
            escenes=self.c_escenes.currentData(),
            paragrafs=self.c_paragrafs.currentData(),
            titols_capitol=self.x_titols.isChecked(),
        )

    def desti(self) -> Path:
        cami = Path(self.e_desti.text().strip()).expanduser()
        if cami.suffix.lower() != "." + self.format():
            cami = cami.with_suffix("." + self.format())
        return cami

    def recorda(self) -> None:
        self.cfg.setValue("compilacio/format", self.format())
        self.cfg.setValue("compilacio/escenes", self.c_escenes.currentData())
        self.cfg.setValue("compilacio/paragrafs", self.c_paragrafs.currentData())
        self.cfg.setValue("compilacio/titols", self.x_titols.isChecked())
        self.cfg.setValue("compilacio/carpeta", str(self.desti().parent))

    def valors(self) -> tuple[comp.Opcions, Path]:
        self.recorda()
        return self.opcions(), self.desti()


def resum_avisos(resultat: comp.Resultat, maxim: int = 12) -> str:
    """Els avisos, per mostrar-los després de compilar (text pla)."""
    noms = {"todo": "TODO", "dubte": "[?]", "adjunt": _("adjunt tret")}
    linies = [f"{a.relatiu}:{a.linia} — {noms[a.tipus]}: {a.text}" for a in resultat.avisos[:maxim]]
    if len(resultat.avisos) > maxim:
        linies.append(_("… i {} més").format(len(resultat.avisos) - maxim))
    return "\n".join(linies)
