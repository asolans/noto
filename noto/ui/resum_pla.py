"""El diàleg de Fitxer → Exporta el resum del llibre (`noto/nucli/resum_pla.py`)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from ..i18n import _
from ..nucli import compilacio as comp
from ..nucli import gestio, resum_pla
from ..nucli.noms import slug
from ..nucli.projecte import Projecte
from .estil_panell import Casella, Desplegable, vesteix_dialeg


class DialegResum(QDialog):
    def __init__(self, projecte: Projecte, carpeta: Path, cfg: QSettings, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(_("Exporta el resum del llibre"))
        self.resize(520, 0)
        self.c_format = Desplegable()
        for ext, nom in comp.FORMATS.items():
            if ext == "md" or comp.pandoc() is not None:
                self.c_format.addItem(f"{nom} (.{ext})", ext)
        self.c_format.setCurrentIndex(max(0, self.c_format.findData(cfg.value("resum/format", "md"))))
        self.x_escenes = Casella(_("També les &escenes"))
        self.x_escenes.setChecked(cfg.value("resum/escenes", True) not in (False, "false"))
        resum = resum_pla.RESUM.get(gestio.codi_idioma(projecte.idioma), resum_pla.RESUM["ca"])
        nom = f"{slug(projecte.titol)}-{slug(resum)}"
        self.e_desti = QLineEdit(str(carpeta / f"{nom}.{self.format()}"))
        b_tria = QPushButton(_("&Tria…"))
        b_tria.setAutoDefault(False)  # Retorn exporta
        b_tria.clicked.connect(self._tria)
        fila = QHBoxLayout()
        fila.addWidget(self.e_desti, 1)
        fila.addWidget(b_tria)
        f = QFormLayout()
        f.addRow(_("&Format:"), self.c_format)
        f.addRow("", self.x_escenes)
        f.addRow(_("&Desa a:"), fila)
        f.labelForField(fila).setBuddy(self.e_desti)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.b_exporta = botons.addButton(_("E&xporta"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.b_exporta.setDefault(True)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        capa = QVBoxLayout(self)
        capa.addLayout(f)
        capa.addWidget(botons)
        self.c_format.currentIndexChanged.connect(self._canvia_extensio)
        self.e_desti.textChanged.connect(lambda t: self.b_exporta.setEnabled(bool(t.strip())))
        vesteix_dialeg(self)

    def format(self) -> str:
        return self.c_format.currentData()

    def _canvia_extensio(self) -> None:
        if self.e_desti.text().strip():
            self.e_desti.setText(str(self.desti()))

    def _tria(self) -> None:
        ext = self.format()
        cami, _filtre = QFileDialog.getSaveFileName(
            self, self.windowTitle(), self.e_desti.text(), f"{comp.FORMATS[ext]} (*.{ext})")
        if cami:
            self.e_desti.setText(cami)
            self.e_desti.setText(str(self.desti()))

    def desti(self) -> Path:
        """El camí escrit, amb l'extensió del format."""
        cami, ext = Path(self.e_desti.text().strip()).expanduser(), "." + self.format()
        if cami.suffix.lower() == ext:
            return cami
        # Un punt al nom («Llibre v1.2») no és una extensió.
        return cami.with_suffix(ext) if cami.suffix.lower()[1:] in comp.FORMATS else cami.with_name(cami.name + ext)

    def valors(self) -> tuple[bool, Path]:
        self.cfg.setValue("resum/format", self.format())
        self.cfg.setValue("resum/escenes", self.x_escenes.isChecked())
        self.cfg.setValue("compilacio/carpeta", str(self.desti().parent))
        return self.x_escenes.isChecked(), self.desti()
