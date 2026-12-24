"""La finestra emergent d'*Idea nova…* (`noto/nucli/idees.py`).

S'obre amb el que ja se sap d'on ve la idea (l'enllaç al lloc que es llegeix i el text
seleccionat) i només cal escriure-la. Aquí no s'escriu res al
disc: el diàleg torna la idea i la finestra la desa.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
)

from ..i18n import _
from ..nucli.idees import Idea, font_visible, titol_per_defecte
from .estil_panell import vesteix_dialeg


class DialegIdea(QDialog):
    def __init__(self, idea: Idea, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Idea nova"))
        self.resize(560, 0)

        self.e_text = QPlainTextEdit(idea.text)
        self.e_text.setTabChangesFocus(True)
        self.e_text.setPlaceholderText(_("La idea, tal com se t'acut."))
        self.e_text.setMinimumHeight(self.e_text.fontMetrics().lineSpacing() * 6 + 12)
        self.e_titol = QLineEdit(idea.titol)
        self.e_cita = QPlainTextEdit(idea.cita)
        self.e_cita.setTabChangesFocus(True)
        self.e_cita.setPlaceholderText(_("El text que l'ha fet venir (va a la fitxa com a cita)."))
        self.e_cita.setFixedHeight(self.e_cita.fontMetrics().lineSpacing() * 3 + 12)
        self.e_font = QLineEdit(font_visible(idea.font))
        self._font = idea.font  # l'enllaç sencer: el camp en mostra només el que es llegeix
        self.e_font.setToolTip(_("On s'ha llegit. A la fitxa és un enllaç que hi porta: [[…]]."))
        self.e_etiquetes = QLineEdit(", ".join(idea.etiquetes))
        self.e_etiquetes.setPlaceholderText(_("separades per comes"))
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        self.b_desa = botons.button(QDialogButtonBox.StandardButton.Save)
        self.b_desa.setText(_("&Desa la idea"))
        botons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("Cancel·la"))
        for senyal in (self.e_text.textChanged, self.e_cita.textChanged, self.e_titol.textChanged):
            senyal.connect(self._titol_suggerit)
        self._titol_suggerit()

        f = QFormLayout()
        f.addRow(_("&Idea:"), self.e_text)
        f.addRow(_("&Títol:"), self.e_titol)
        f.addRow(_("&Cita:"), self.e_cita)
        f.addRow(_("&Font:"), self.e_font)
        f.addRow(_("&Etiquetes:"), self.e_etiquetes)
        capsa = QVBoxLayout(self)
        capsa.addLayout(f)
        capsa.addWidget(botons)
        self.e_text.setFocus()
        vesteix_dialeg(self)

    def _titol_suggerit(self) -> None:
        """Sense títol, es fa servir el principi de la idea: es mostra com a suggeriment. Una
        idea sense res (ni títol, ni text, ni cita) no es pot desar."""
        suggerit = titol_per_defecte(self.e_text.toPlainText(), self.e_cita.toPlainText())
        self.e_titol.setPlaceholderText(suggerit or _("(el principi de la idea)"))
        self.b_desa.setEnabled(bool(suggerit or self.e_titol.text().strip()))

    def idea(self) -> Idea:
        font = self.e_font.text().strip()
        return Idea(
            titol=self.e_titol.text().strip(),
            text=self.e_text.toPlainText(),
            cita=self.e_cita.toPlainText(),
            font=self._font if font == font_visible(self._font).strip() else font,
            etiquetes=[e.strip() for e in self.e_etiquetes.text().split(",") if e.strip()],
        )
