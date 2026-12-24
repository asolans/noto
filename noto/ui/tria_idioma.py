"""Diàleg *Tria la llengua*: la llengua del corrector i si és per al document o per al projecte."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QFormLayout, QLabel, QRadioButton, QVBoxLayout,
)

from ..i18n import _
from .estil_panell import Desplegable, paper, vesteix_dialeg


class DialegIdioma(QDialog):
    """Una llengua de `disponibles` i on s'escriu: `idioma:` del document o del projecte."""

    def __init__(self, actual: str, disponibles: list[str], idioma_projecte: str,
                 pot_document: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Llengua del corrector"))
        self.llengues = Desplegable()
        self.llengues.setEditable(True)  # una variant (es_MX, ca_ES-valencia) s'hi pot escriure
        self.llengues.addItems(disponibles)
        self.llengues.setCurrentText(actual)
        self.r_document = QRadioButton(_("Només aquest document"))
        self.r_projecte = QRadioButton(_("Tot el projecte (ara: {})").format(idioma_projecte or "—"))
        grup = QButtonGroup(self)
        grup.addButton(self.r_document)
        grup.addButton(self.r_projecte)
        self.r_document.setEnabled(pot_document)
        (self.r_document if pot_document else self.r_projecte).setChecked(True)
        nota = QLabel(_("Al projecte, els documents que en diuen una de pròpia (idioma:) la conserven."))
        nota.setWordWrap(True)
        paper(nota, "nota")
        forma = QFormLayout()
        forma.addRow(_("Llengua:"), self.llengues)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        capa = QVBoxLayout(self)
        capa.addLayout(forma)
        capa.addWidget(self.r_document)
        capa.addWidget(self.r_projecte)
        capa.addWidget(nota)
        capa.addWidget(botons)
        vesteix_dialeg(self)

    def resultat(self) -> tuple[str, bool]:
        """(llengua, True si és per a tot el projecte)."""
        return self.llengues.currentText().strip(), self.r_projecte.isChecked()
