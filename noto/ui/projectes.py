"""Projectes recents i preferits, i els diàlegs per triar-ne o crear-ne un.

Les llistes van al fitxer de configuració (`[projectes]` de `noto.ini`, P1):
només són camins, i el títol es llegeix de cada `projecte.md` en mostrar-les.
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _
from ..nucli import gestio
from ..nucli.noms import nom_lliure, normalitza, slug
from .estil_panell import Desplegable, vesteix_dialeg

MAXIM_RECENTS = 15
ROL_CAMI = Qt.ItemDataRole.UserRole


def clau_de_cami(cami: str) -> str:
    """Per comparar camins: a Windows, sense majúscules."""
    return os.path.normcase(os.path.normpath(cami))


class LlistaProjectes:
    """Els recents (el darrer obert, primer) i els preferits (en l'ordre en què s'hi han afegit)."""

    def __init__(self, cfg: QSettings):
        self.cfg = cfg
        if not self.recents and cfg.value("projecte/darrer"):
            self._posa("projectes/recents", [str(cfg.value("projecte/darrer"))])

    def _llegeix(self, clau: str) -> list[str]:
        valor = self.cfg.value(clau, [])
        if isinstance(valor, str):  # QSettings torna un sol element com a text
            valor = [valor] if valor else []
        return [str(v) for v in valor or [] if v]

    def _posa(self, clau: str, valors: list[str]) -> None:
        self.cfg.setValue(clau, valors)
        self.cfg.sync()

    @property
    def recents(self) -> list[str]:
        return self._llegeix("projectes/recents")

    @property
    def preferits(self) -> list[str]:
        return self._llegeix("projectes/preferits")

    @staticmethod
    def _sense(llista: list[str], cami: str) -> list[str]:
        return [c for c in llista if clau_de_cami(c) != clau_de_cami(cami)]

    def obert(self, cami: Path | str) -> None:
        cami = str(Path(cami).absolute())
        self._posa("projectes/recents", [cami, *self._sense(self.recents, cami)][:MAXIM_RECENTS])

    def es_preferit(self, cami: Path | str) -> bool:
        return any(clau_de_cami(c) == clau_de_cami(str(Path(cami).absolute())) for c in self.preferits)

    def posa_preferit(self, cami: Path | str, preferit: bool) -> None:
        cami = str(Path(cami).absolute())
        llista = self._sense(self.preferits, cami)
        self._posa("projectes/preferits", llista + [cami] if preferit else llista)

    def treu(self, cami: Path | str) -> None:
        """El treu de les dues llistes. La carpeta no es toca."""
        cami = str(Path(cami).absolute())
        self._posa("projectes/recents", self._sense(self.recents, cami))
        self._posa("projectes/preferits", self._sense(self.preferits, cami))

    @staticmethod
    def descriu(cami: str) -> tuple[str, bool]:
        """El títol per mostrar i si el projecte encara hi és."""
        arrel = Path(cami)
        hi_es = (arrel / "projecte.md").is_file()
        titol = gestio.titol_de_projecte(arrel) if hi_es else None
        return titol or arrel.name, hi_es


OBRE, NOU, CARPETA = "obre", "nou", "carpeta"


class DialegProjectes(QDialog):
    """Ctrl+Maj+O: els projectes preferits i recents, per obrir-ne un o crear-ne un de nou."""

    def __init__(self, llista: LlistaProjectes, pare: QWidget | None = None):
        super().__init__(pare)
        self.setWindowTitle(_("Projectes"))
        self.resize(640, 420)
        self.llista = llista
        self.accio: str | None = None
        self.cami: Path | None = None

        self.filtre = QLineEdit(placeholderText=_("Filtra pel títol o per la carpeta…"))
        self.filtre.setClearButtonEnabled(True)
        self.filtre.textChanged.connect(self._filtra)
        self.arbre = QTreeWidget()
        self.arbre.setHeaderLabels([_("Projecte"), _("Carpeta")])
        self.arbre.setRootIsDecorated(False)
        self.arbre.setTextElideMode(Qt.TextElideMode.ElideMiddle)  # el final del camí és el que distingeix
        self.arbre.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.arbre.itemActivated.connect(lambda _i: self._obre())
        self.arbre.currentItemChanged.connect(lambda *_a: self._actualitza_botons())

        self.b_obre = QPushButton(_("&Obre"))
        self.b_obre.setDefault(True)
        self.b_obre.clicked.connect(self._obre)
        self.b_preferit = QPushButton()
        self.b_preferit.clicked.connect(self._commuta_preferit)
        self.b_treu = QPushButton(_("&Treu de la llista"))
        self.b_treu.setToolTip(_("Només el treu de la llista: la carpeta no es toca"))
        self.b_treu.clicked.connect(self._treu)
        b_nou = QPushButton(_("&Nou projecte…"))
        b_nou.clicked.connect(lambda: self._acaba(NOU))
        b_carpeta = QPushButton(_("Obre una &carpeta…"))
        b_carpeta.clicked.connect(lambda: self._acaba(CARPETA))
        b_tanca = QPushButton(_("Tanca"))
        b_tanca.clicked.connect(self.reject)

        botons = QHBoxLayout()
        for b in (b_nou, b_carpeta):
            botons.addWidget(b)
        botons.addStretch(1)
        for b in (self.b_preferit, self.b_treu, b_tanca, self.b_obre):
            botons.addWidget(b)
        capsa = QVBoxLayout(self)
        capsa.addWidget(self.filtre)
        capsa.addWidget(self.arbre, 1)
        capsa.addLayout(botons)
        self.omple()
        self.filtre.setFocus()
        vesteix_dialeg(self)

    def omple(self) -> None:
        actual = self.cami_seleccionat()
        self.arbre.clear()
        preferits = self.llista.preferits
        recents = [c for c in self.llista.recents if not self.llista.es_preferit(c)]
        for nom, camins, estrella in ((_("Preferits"), preferits, "★ "), (_("Recents"), recents, "")):
            if not camins:
                continue
            grup = QTreeWidgetItem([nom, ""])
            grup.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = grup.font(0)
            font.setBold(True)
            grup.setFont(0, font)
            self.arbre.addTopLevelItem(grup)
            for cami in camins:
                titol, hi_es = self.llista.descriu(cami)
                item = QTreeWidgetItem([estrella + titol, cami])
                item.setData(0, ROL_CAMI, cami)
                if not hi_es:
                    item.setText(0, estrella + titol + "  " + _("(no es troba)"))
                    item.setForeground(0, self.palette().placeholderText())
                    item.setForeground(1, self.palette().placeholderText())
                self.arbre.addTopLevelItem(item)
        self._filtra(self.filtre.text())
        self._selecciona(actual)

    def _items(self) -> list[QTreeWidgetItem]:
        return [self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())]

    def _selecciona(self, cami: str | None) -> None:
        visibles = [i for i in self._items() if i.data(0, ROL_CAMI) and not i.isHidden()]
        tria = next((i for i in visibles if cami and clau_de_cami(i.data(0, ROL_CAMI)) == clau_de_cami(cami)), None)
        self.arbre.setCurrentItem(tria or (visibles[0] if visibles else None))
        self._actualitza_botons()

    def _filtra(self, text: str) -> None:
        paraules = normalitza(text).split()
        grup = None
        for item in self._items():
            cami = item.data(0, ROL_CAMI)
            if not cami:
                grup = item
                grup.setHidden(True)
                continue
            on = normalitza(item.text(0) + " " + cami)
            visible = all(p in on for p in paraules)
            item.setHidden(not visible)
            if visible and grup is not None:
                grup.setHidden(False)
        self._selecciona(self.cami_seleccionat())

    def cami_seleccionat(self) -> str | None:
        item = self.arbre.currentItem()
        return item.data(0, ROL_CAMI) if item is not None and not item.isHidden() else None

    def _actualitza_botons(self) -> None:
        cami = self.cami_seleccionat()
        hi_es = cami is not None and (Path(cami) / "projecte.md").is_file()
        self.b_obre.setEnabled(hi_es)
        self.b_treu.setEnabled(cami is not None)
        self.b_preferit.setEnabled(cami is not None)
        preferit = cami is not None and self.llista.es_preferit(cami)
        self.b_preferit.setText(_("Treu dels &preferits") if preferit else _("Afegeix als &preferits"))

    def _commuta_preferit(self) -> None:
        cami = self.cami_seleccionat()
        if cami:
            self.llista.posa_preferit(cami, not self.llista.es_preferit(cami))
            self.omple()
            self._selecciona(cami)

    def _treu(self) -> None:
        cami = self.cami_seleccionat()
        if cami:
            self.llista.treu(cami)
            self.omple()

    def _obre(self) -> None:
        cami = self.cami_seleccionat()
        if cami and (Path(cami) / "projecte.md").is_file():
            self.cami = Path(cami)
            self._acaba(OBRE)

    def _acaba(self, accio: str) -> None:
        self.accio = accio
        self.accept()


class DialegNouProjecte(QDialog):
    """El títol, l'autoria, l'idioma i on es crea la carpeta del projecte.

    Amb `copia_de` (el títol del projecte obert), és el de *Desa el projecte com…*:
    només el títol nou i on va la còpia.
    """

    def __init__(self, carpeta: Path, idioma: str, pare: QWidget | None = None, copia_de: str | None = None):
        super().__init__(pare)
        self.copia = copia_de is not None
        self.setWindowTitle(_("Desa el projecte com") if self.copia else _("Nou projecte"))
        self.resize(520, 0)
        self.titol = QLineEdit(placeholderText=_("La casa del pou"))
        self.autor = QLineEdit()
        self.idioma = Desplegable(editable=True)
        self.idioma.addItems(["ca", "es"])
        self.idioma.setCurrentText(idioma)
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
        if self.copia:
            explicacio = QLabel(_(
                "Es fa una còpia de tot el projecte «{}» (capítols, fitxes, plantilles, instantànies i "
                "diari) amb el títol nou, i es continua treballant a la còpia. L'original no canvia."
            ).format(copia_de))
            explicacio.setWordWrap(True)
            form.addRow(explicacio)
            self.titol.setText(_("{} (còpia)").format(copia_de))
            self.titol.selectAll()
        form.addRow(_("&Títol:"), self.titol)
        if not self.copia:
            form.addRow(_("&Autoria:"), self.autor)
            form.addRow(_("&Idioma:"), self.idioma)
        form.addRow(_("&Dins de:"), fila)
        # Amb una capsa (no un giny), QFormLayout no lliga l'etiqueta a res i el «&» es veuria.
        form.labelForField(fila).setBuddy(self.carpeta)
        form.addRow("", self.resultat)
        self.botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setText(
            _("&Desa la còpia") if self.copia else _("&Crea el projecte"))
        self.botons.accepted.connect(self.accept)
        self.botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addLayout(form)
        capsa.addWidget(self.botons)
        self.titol.textChanged.connect(self._actualitza)
        self.carpeta.textChanged.connect(self._actualitza)
        self._actualitza()
        vesteix_dialeg(self)

    def _tria(self) -> None:
        carpeta = QFileDialog.getExistingDirectory(
            self, _("On va la còpia") if self.copia else _("On es crea el projecte"), self.carpeta.text())
        if carpeta:
            self.carpeta.setText(carpeta)

    def _actualitza(self) -> None:
        titol, carpeta = self.titol.text().strip(), self.carpeta.text().strip()
        ok = bool(titol and carpeta)
        self.botons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)
        if ok:
            desti = nom_lliure(Path(carpeta), slug(titol), extensio="")
            self.resultat.setText(_("Es crearà {}").format(desti))
        else:
            self.resultat.setText("")

    def valors(self) -> tuple[Path, str, str, str]:
        return (Path(self.carpeta.text().strip()), self.titol.text().strip(),
                self.autor.text().strip(), self.idioma.currentText().strip())
