"""El diàleg de Projecte → *Nou vault de recerca…* (`01 - Format.md`, §19 ter).

Només demana el nom i on va; el crea la finestra, amb `nucli/vault_nou.py`.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
from ..nucli import vault_nou
from ..nucli.vault import nom_valid
from .estil_panell import vesteix_dialeg


class DialegVaultNou(QDialog):
    def __init__(self, carpeta: Path, nom: str, pare: QWidget | None = None):
        super().__init__(pare)
        self.setWindowTitle(_("Nou vault de recerca"))
        explicacio = QLabel(_(
            "Es crea una carpeta que també es pot obrir amb Obsidian, amb una Inbox per a les notes "
            "noves, una carpeta de plantilles amb uns quants exemples per adaptar i una altra amb els manuals."))
        explicacio.setWordWrap(True)
        self.nom = QLineEdit(nom)
        self.nom.selectAll()
        self.carpeta = QLineEdit(str(carpeta))
        tria = QPushButton(_("&Tria…"))
        tria.clicked.connect(self._tria)
        fila = QHBoxLayout()
        fila.addWidget(self.carpeta, 1)
        fila.addWidget(tria)
        self.resultat = QLabel()
        self.resultat.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.resultat.setWordWrap(True)
        form = QFormLayout()
        form.addRow(_("&Nom:"), self.nom)
        form.addRow(_("&Dins de:"), fila)
        form.labelForField(fila).setBuddy(self.carpeta)
        form.addRow("", self.resultat)
        self.botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setText(_("&Crea el vault"))
        self.botons.accepted.connect(self.accept)
        self.botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addWidget(explicacio)
        capsa.addLayout(form)
        capsa.addWidget(self.botons)
        self.nom.textChanged.connect(self._actualitza)
        self.carpeta.textChanged.connect(self._actualitza)
        self._actualitza()
        # L'explicació ocupa més d'una línia: l'alçada depèn de l'amplada.
        self.resize(520, max(capsa.heightForWidth(520), capsa.sizeHint().height()))
        vesteix_dialeg(self)

    def _tria(self) -> None:
        carpeta = QFileDialog.getExistingDirectory(self, _("On es crea el vault"), self.carpeta.text())
        if carpeta:
            self.carpeta.setText(carpeta)

    def _actualitza(self) -> None:
        nom, carpeta = self.nom.text().strip(), self.carpeta.text().strip()
        ok = bool(carpeta) and nom_valid(nom)
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)
        if ok:
            self.resultat.setText(_("Es crearà {}").format(vault_nou.desti(Path(carpeta), nom)))
        elif nom:
            self.resultat.setText(_("«{}» no pot ser el nom d'una carpeta").format(nom) if carpeta else "")
        else:
            self.resultat.setText("")

    def valors(self) -> tuple[Path, str]:
        return Path(self.carpeta.text().strip()), self.nom.text().strip()
