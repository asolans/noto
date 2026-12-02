"""Fitxer → Versions anteriors…: les instantànies del document obert (`noto/nucli/versions.py`).

Les mateixes que fa Fàbula (`.versions/`): a l'esquerra, cada una amb la data, les
paraules i la diferència amb el document d'ara; a la dreta, el text de la que
està seleccionada, només per llegir. *Recupera aquesta versió* la tria; qui la
posa a l'editor és la finestra (abans en desa una de l'estat d'ara).
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QVBoxLayout,
)

from ..i18n import _, ngettext
from ..nucli import fitxer
from ..nucli.versions import Versio
from .estadistiques import nombre
from .divisor import Divisor


def quan(moment: datetime, ara: datetime | None = None) -> str:
    ara = ara or datetime.now()
    if moment.date() == ara.date():
        return _("avui a les {}").format(moment.strftime("%H:%M:%S"))
    return moment.strftime(_("%d/%m/%Y %H:%M:%S"))


class DialegVersions(QDialog):
    def __init__(self, titol: str, versions: list[Versio], paraules_ara: int, font=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Versions de «{}»").format(titol))
        self.versions = versions
        self.triada: Versio | None = None
        self.resize(860, 560)

        self.llista = QListWidget()
        self.llista.setSpacing(3)
        self.llista.setAlternatingRowColors(True)
        for v in versions:
            dif = v.paraules - paraules_ara
            text = f"{quan(v.moment)}\n" + ngettext("{} paraula", "{} paraules", v.paraules).format(nombre(v.paraules))
            text += f"  ({'+' if dif > 0 else ''}{nombre(dif)})" if dif else "  " + _("(les mateixes)")
            item = QListWidgetItem(text)
            item.setToolTip(v.cami.name)
            self.llista.addItem(item)
        self.text = QPlainTextEdit(readOnly=True)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        if font is not None:
            self.text.setFont(font)
        divisor = Divisor()
        divisor.addWidget(self.llista)
        divisor.addWidget(self.text)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([260, 600])

        explica = QLabel(_(
            "Instantànies desades a .versions/, les mateixes que fa Fàbula. En recuperar-ne una, "
            "abans es desa una instantània del document tal com és ara, i es pot desfer amb Ctrl+Z."))
        explica.setWordWrap(True)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.b_recupera = botons.addButton(_("&Recupera aquesta versió"), QDialogButtonBox.ButtonRole.AcceptRole)
        botons.rejected.connect(self.reject)
        botons.accepted.connect(self._recupera)
        self.llista.currentRowChanged.connect(self._mostra)
        self.llista.itemActivated.connect(lambda _i: self._recupera())

        capsa = QVBoxLayout(self)
        capsa.addWidget(explica)
        capsa.addWidget(divisor, 1)
        capsa.addWidget(botons)
        if versions:
            self.llista.setCurrentRow(0)
        else:
            self.text.setPlainText(_("Encara no hi ha cap instantània d'aquest document."))
        self.b_recupera.setEnabled(bool(versions))
        self.llista.setFocus()

    def _mostra(self, fila: int) -> None:
        if not 0 <= fila < len(self.versions):
            return
        try:
            self.text.setPlainText(fitxer.llegeix(self.versions[fila].cami).text)
        except (OSError, UnicodeDecodeError) as e:
            self.text.setPlainText(str(e))

    def _recupera(self) -> None:
        fila = self.llista.currentRow()
        if 0 <= fila < len(self.versions):
            self.triada = self.versions[fila]
            self.accept()
