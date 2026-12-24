"""El diàleg de *Porta al projecte…* (`noto/nucli/portar.py`, `01 - Format.md`, §22).

Pregunta on va la nota, o el fragment seleccionat (Manuscrit o un grup de fitxes), i amb quin
títol; la llista del títol té les fitxes que el grup ja té. Aquí no s'escriu res al disc: el
diàleg torna la tria i la finestra crea la fitxa o el capítol, o hi afegeix el text.
"""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QVBoxLayout

from ..i18n import _
from ..nucli.projecte import MANUSCRIT
from .estil_panell import Desplegable, vesteix_dialeg


class DialegPortar(QDialog):
    def __init__(self, relatiu: str, grups: list[tuple[str, str]], grup: str, titol: str, parent=None,
                 fitxes: dict[str, list[str]] | None = None, fragment: bool = False):
        """`grups`: (identificador, nom visible), en l'ordre de l'arbre. `fitxes`: els títols de
        cada grup. Amb `fragment`, un títol que ja hi és vol dir afegir-hi el text, i es diu."""
        super().__init__(parent)
        self.fitxes = fitxes or {}
        self.fragment = fragment
        self.setWindowTitle(_("Porta la selecció al projecte") if fragment else _("Porta al projecte"))
        self.resize(480, 0)
        nota = QLabel(relatiu)
        nota.setWordWrap(True)
        self.c_grup = Desplegable()
        for id_, nom in grups:
            self.c_grup.addItem(nom, id_)
        self.c_grup.setCurrentIndex(max(0, self.c_grup.findData(grup)))
        self.e_titol = Desplegable(editable=True)
        self.e_titol.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self._omple_titols()
        self.e_titol.setEditText(titol)
        self.e_titol.lineEdit().selectAll()
        self.avis = QLabel()
        self.avis.setWordWrap(True)
        explicacio = QLabel(_("Es fa una còpia: els enllaços es tornen text i les imatges, una referència. "
                              "La nota del vault no canvia."))
        explicacio.setWordWrap(True)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        self.b_porta = botons.button(QDialogButtonBox.StandardButton.Ok)
        self.b_porta.setText(_("&Porta-la"))
        botons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("Cancel·la"))
        self.e_titol.editTextChanged.connect(self._actualitza)
        self.c_grup.currentIndexChanged.connect(self._grup_canviat)

        f = QFormLayout()
        f.addRow(_("Nota:"), nota)
        f.addRow(_("&On:"), self.c_grup)
        f.addRow(_("&Títol:"), self.e_titol)
        f.addRow("", self.avis)
        capsa = QVBoxLayout(self)
        capsa.addLayout(f)
        capsa.addWidget(explicacio)
        capsa.addWidget(botons)
        self._actualitza()
        self.e_titol.setFocus()
        vesteix_dialeg(self)

    def _omple_titols(self) -> None:
        text = self.e_titol.currentText()
        self.e_titol.blockSignals(True)
        self.e_titol.clear()
        self.e_titol.addItems(self.fitxes.get(self.c_grup.currentData(), []))
        self.e_titol.setEditText(text)
        self.e_titol.blockSignals(False)

    def _grup_canviat(self) -> None:
        self._omple_titols()
        self._actualitza()

    def existent(self) -> str | None:
        """El títol de la fitxa del grup que es diu com el títol escrit, si n'hi ha."""
        clau = " ".join(self.e_titol.currentText().split()).casefold()
        return next((t for t in self.fitxes.get(self.c_grup.currentData(), [])
                     if " ".join(t.split()).casefold() == clau), None) if clau else None

    def _actualitza(self) -> None:
        titol = self.e_titol.currentText().strip()
        self.b_porta.setEnabled(bool(titol))
        existent = self.existent()
        if not titol:
            self.avis.setText("")
        elif existent is not None and self.fragment:
            self.avis.setText(_("S'afegirà al final de «{}».").format(existent))
        elif existent is not None:
            self.avis.setText(_("Ja hi ha «{}»: es preguntarà què cal fer.").format(existent))
        else:
            self.avis.setText(_("Es farà una fitxa nova.") if self.c_grup.currentData() != MANUSCRIT
                              else _("Es farà un capítol nou."))

    def tria(self) -> tuple[str, str]:
        return self.c_grup.currentData(), " ".join(self.e_titol.currentText().split())
