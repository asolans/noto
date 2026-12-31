"""El diàleg de Projecte → Dades del projecte (`noto/nucli/dades_projecte.py`).

Els camps de `projecte.md` i la llista d'estats. Aquí no s'escriu res: el
diàleg torna què ha canviat i la finestra ho desa (i ho confirma si toca
capítols). Cada estat de la llista recorda com es deia en obrir el diàleg,
perquè un canvi de nom es pugui propagar als capítols.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from ..i18n import _, ngettext
from ..nucli import dades_projecte as dp
from ..nucli import sinopsi as sn
from ..nucli.metadades import ValorNoValid
from ..nucli.projecte import Projecte
from .estil_panell import Desplegable, Nombre, vesteix_dialeg

ROL_ORIGINAL = Qt.ItemDataRole.UserRole  # el nom de l'estat en obrir el diàleg; None si és nou
IDIOMES = ["ca", "es", "en", "fr", "it", "pt", "oc"]


class DialegDadesProjecte(QDialog):
    def __init__(self, projecte: Projecte, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Dades del projecte"))
        self.resize(560, 0)
        self.abans = dp.valors(projecte)
        self.estats_abans = projecte.estats
        self._usos = {e: len(u) for e, u in dp.usos(projecte, projecte.estats).items()}

        self.e_titol = QLineEdit(self.abans["titol"] or projecte.titol)
        self.e_subtitol = QLineEdit(self.abans["subtitol"])
        self.e_autor = QLineEdit(self.abans["autor"])
        self.c_idioma = Desplegable(editable=True)
        self.c_idioma.addItems(IDIOMES)
        self.c_idioma.setCurrentText(self.abans["idioma"])
        self.c_idioma.setToolTip(_("El codi de l'idioma del llibre: el fa servir el corrector i la compilació."))
        self.s_objectiu = Nombre(minimum=0, maximum=10_000_000, singleStep=1000)
        self.s_objectiu.setSpecialValueText(_("Sense objectiu"))
        self.s_objectiu.setSuffix(_(" paraules"))
        self.s_objectiu.setGroupSeparatorShown(True)
        if self.abans["objectiu"].isdigit():
            self.s_objectiu.setValue(int(self.abans["objectiu"]))
        self.e_data = QLineEdit(self.abans["data-limit"], placeholderText=_("AAAA-MM-DD"))
        self.e_sinopsi = QPlainTextEdit(sn.per_mostrar(self.abans["sinopsi"]))
        self.e_sinopsi.setTabChangesFocus(True)
        self.e_sinopsi.setFixedHeight(self.e_sinopsi.fontMetrics().lineSpacing() * 4 + 12)
        self.e_sinopsi.setToolTip(_("Retorn fa un paràgraf nou. Al fitxer es desa en una sola línia, amb «¶» entre paràgrafs."))

        # -- estats
        self.l_estats = QListWidget()
        self.l_estats.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.l_estats.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        for e in projecte.estats:
            self._afegeix_item(e, e)
        self.l_estats.setFixedHeight(self.l_estats.sizeHintForRow(0) * 6 + 8 if projecte.estats else 120)
        b_afegeix = QPushButton(_("&Afegeix"))
        b_afegeix.clicked.connect(self._afegeix)
        self.b_treu = QPushButton(_("T&reu"))
        self.b_treu.clicked.connect(self._treu)
        self.b_amunt = QPushButton(_("A&munt"))
        self.b_amunt.clicked.connect(lambda: self._mou(-1))
        self.b_avall = QPushButton(_("A&vall"))
        self.b_avall.clicked.connect(lambda: self._mou(1))
        botons = QVBoxLayout()
        for b in (b_afegeix, self.b_treu, self.b_amunt, self.b_avall):
            botons.addWidget(b)
        botons.addStretch(1)
        fila = QHBoxLayout()
        fila.addWidget(self.l_estats, 1)
        fila.addLayout(botons)
        self.l_us = QLabel()
        self.l_us.setWordWrap(True)
        self.l_us.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        estats = QVBoxLayout()
        estats.addLayout(fila)
        estats.addWidget(self.l_us)
        self.l_estats.currentRowChanged.connect(self._seleccio)
        self.l_estats.itemChanged.connect(lambda _i: self._seleccio(self.l_estats.currentRow()))

        form = QFormLayout()
        form.addRow(_("&Títol:"), self.e_titol)
        form.addRow(_("&Subtítol:"), self.e_subtitol)
        form.addRow(_("A&utoria:"), self.e_autor)
        form.addRow(_("&Idioma:"), self.c_idioma)
        form.addRow(_("&Objectiu:"), self.s_objectiu)
        form.addRow(_("Data &límit:"), self.e_data)
        form.addRow(_("Si&nopsi:"), self.e_sinopsi)
        form.addRow(_("&Estats:"), estats)
        form.labelForField(estats).setBuddy(self.l_estats)

        nota = QLabel(_("Canviar el nom d'un estat (doble clic o F2) el canvia també als capítols, a les "
                        "fitxes i a les escenes que el fan servir. Treure'n un de la llista no toca cap fitxer."))
        nota.setWordWrap(True)
        nota.setForegroundRole(QPalette.ColorRole.PlaceholderText)

        self.botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setText(_("&Desa"))
        self.botons.accepted.connect(self._accepta)
        self.botons.rejected.connect(self.reject)
        self.e_titol.textChanged.connect(
            lambda t: self.botons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(bool(t.strip())))
        capsa = QVBoxLayout(self)
        capsa.addLayout(form)
        capsa.addWidget(nota)
        capsa.addWidget(self.botons)
        self._seleccio(self.l_estats.currentRow())
        vesteix_dialeg(self)

    def showEvent(self, event) -> None:
        # Amb la lletra gran, l'alçada de partida no compta les notes de més d'una línia, i els
        # botons dels estats sortien aixafats: es demana la que cal per a l'amplada que hi ha.
        capsa = self.layout()
        capsa.activate()
        amplada = max(self.width(), capsa.totalMinimumSize().width())
        self.resize(amplada, max(self.height(), capsa.totalHeightForWidth(amplada)))
        super().showEvent(event)

    # -- estats

    def _afegeix_item(self, text: str, original: str | None) -> QListWidgetItem:
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        item.setData(ROL_ORIGINAL, original)
        self.l_estats.addItem(item)
        return item

    def _afegeix(self) -> None:
        item = self._afegeix_item(_("estat nou"), None)
        self.l_estats.setCurrentItem(item)
        self.l_estats.editItem(item)

    def _treu(self) -> None:
        fila = self.l_estats.currentRow()
        if fila >= 0 and self.l_estats.count() > 1:
            self.l_estats.model().removeRow(fila)
        self._seleccio(self.l_estats.currentRow())

    def _mou(self, pas: int) -> None:
        fila = self.l_estats.currentRow()
        nova = fila + pas
        if fila < 0 or not 0 <= nova < self.l_estats.count():
            return
        item = self.l_estats.takeItem(fila)
        self.l_estats.insertItem(nova, item)
        self.l_estats.setCurrentRow(nova)

    def _seleccio(self, fila: int) -> None:
        item = self.l_estats.item(fila) if fila >= 0 else None
        for b in (self.b_treu, self.b_amunt, self.b_avall):
            b.setEnabled(item is not None)
        # Sense cap estat, Fàbula faria servir els de fàbrica.
        self.b_treu.setEnabled(item is not None and self.l_estats.count() > 1)
        if item is None:
            self.l_us.clear()
            return
        original = item.data(ROL_ORIGINAL)
        n = self._usos.get(original, 0) if original else 0
        text = ngettext("S'escriu en {} capítol, fitxa o escena.", "S'escriu en {} capítols, fitxes o escenes.", n)
        text = text.format(n) if n else _("No l'escriu cap capítol, fitxa ni escena.")
        if original and item.text().strip() != original:
            text = _("Abans «{}». ").format(original) + text
        self.l_us.setText(text)

    # -- resultat

    def estats(self) -> list[str]:
        return [self.l_estats.item(i).text() for i in range(self.l_estats.count())]

    def noms(self) -> dict[str, str]:
        """Els canvis de nom: nom en obrir el diàleg → nom nou."""
        noms = {}
        for i in range(self.l_estats.count()):
            item = self.l_estats.item(i)
            original, nou = item.data(ROL_ORIGINAL), " ".join(item.text().split())
            if original and nou and nou != original:
                noms[original] = nou
        return noms

    def camps(self) -> dict[str, str]:
        """Els camps que han canviat."""
        ara = {
            "titol": self.e_titol.text(),
            "subtitol": self.e_subtitol.text(),
            "autor": self.e_autor.text(),
            "idioma": self.c_idioma.currentText(),
            "objectiu": str(self.s_objectiu.value()) if self.s_objectiu.value() else "",
            "data-limit": self.e_data.text(),
            "sinopsi": self.e_sinopsi.toPlainText(),
        }
        canviats = {}
        for camp, valor in ara.items():
            net = sn.per_desar(valor) if camp == "sinopsi" else " ".join(valor.split())
            if net != self.abans[camp]:
                canviats[camp] = valor
        return canviats

    def _accepta(self) -> None:
        try:
            for camp, valor in self.camps().items():
                dp.normalitza(camp, valor)
            dp.normalitza_estats(self.estats())
        except ValorNoValid as e:
            QMessageBox.warning(self, _("Dades del projecte"), str(e))
            return
        self.accept()
