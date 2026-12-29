"""El diàleg de *Mou a…* i *Copia a…* per a una o diverses entrades del vault triades a l'arbre (`01 - Format.md`, §19).

També serveix per triar la carpeta on cerquen la taula de resultats (§16 quater) i el
panell de tasques (§34), que comparteixen `AmbitCarpeta`.

Mostra les carpetes del vault (sense les amagades ni les que es mouen, ni el que tenen a dins) i
torna la triada. Aquí no es mou ni es copia res: ho fa la finestra.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from ..i18n import _
from ..nucli import cerca_projecte as cp
from ..nucli import taula as tl
from ..nucli.noms import ordre_natural
from .estil_panell import vesteix_dialeg
from .un_cop import executa


def carpetes(arrel: Path, excloses: list[Path] = ()) -> list[Path]:
    """Les carpetes de `arrel` (ella inclosa), de fora cap endins i en ordre natural, sense les
    amagades (`.obsidian`…) ni `excloses` ni el que hi ha dins d'aquestes."""
    arrel = Path(arrel)
    excloses = set(map(Path, excloses))
    resultat, pila = [], [arrel]
    while pila:
        carpeta = pila.pop()
        resultat.append(carpeta)
        try:
            with os.scandir(carpeta) as it:
                filles = [Path(e.path) for e in it if e.is_dir(follow_symlinks=False) and not e.name.startswith(".")]
        except OSError:
            continue
        filles = sorted((f for f in filles if f not in excloses), key=lambda f: ordre_natural(f.name), reverse=True)
        pila.extend(filles)
    return resultat


class DialegCarpetaVault(QDialog):
    def __init__(self, arrel: Path, que: str, excloses: list[Path] = (), parent=None, una: bool = False,
                 cerca: bool = False, copia: bool = False):
        """`que`: el que es mou, per al títol (`3 elements` o, amb `una`, `«Idea.md»`).
        `excloses`: les carpetes que es mouen, que no poden ser el destí. Amb `cerca`, no es mou
        res: es tria on es cerca (la taula de resultats, §16 quater). Amb
        `copia`, els textos són els de *Copia a…*."""
        super().__init__(parent)
        self.arrel = Path(arrel)
        self.setWindowTitle(_("A la carpeta…") if cerca else _("Copia a…") if copia else _("Mou a…"))
        self.resize(420, 480)
        etiqueta = QLabel(_("La carpeta on es cerca, amb les subcarpetes:") if cerca else
                          (_("On es copia {}:") if una else _("On es copien {}:")).format(que) if copia else
                          (_("On es mou {}:") if una else _("On es mouen {}:")).format(que))
        etiqueta.setWordWrap(True)
        self.arbre = QTreeWidget()
        self.arbre.setHeaderHidden(True)
        items: dict[Path, QTreeWidgetItem] = {}
        for carpeta in carpetes(self.arrel, excloses):
            if carpeta == self.arrel:
                item = QTreeWidgetItem(self.arbre, [_("(arrel del vault)")])
            else:
                item = QTreeWidgetItem(items[carpeta.parent], [carpeta.name])
            item.setData(0, Qt.ItemDataRole.UserRole, str(carpeta))
            items[carpeta] = item
        self.arbre.expandToDepth(0)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        self.b_mou = botons.button(QDialogButtonBox.StandardButton.Ok)
        self.b_mou.setText(_("&Tria") if cerca else _("&Copia") if copia else _("&Mou") if una else _("&Mou-los"))
        botons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("Cancel·la"))
        self.arbre.currentItemChanged.connect(lambda actual, _abans: self.b_mou.setEnabled(actual is not None))
        self.arbre.itemDoubleClicked.connect(lambda _item, _col: self.accept())
        self.b_mou.setEnabled(False)
        capsa = QVBoxLayout(self)
        capsa.addWidget(etiqueta)
        capsa.addWidget(self.arbre)
        capsa.addWidget(botons)
        vesteix_dialeg(self)

    def tria(self, carpeta: Path) -> bool:
        """Selecciona `carpeta` (si hi és). Per a les proves i per començar en un lloc."""
        pila = [self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())]
        while pila:
            item = pila.pop()
            if item.data(0, Qt.ItemDataRole.UserRole) == str(carpeta):
                self.arbre.setCurrentItem(item)
                return True
            pila.extend(item.child(i) for i in range(item.childCount()))
        return False

    def carpeta(self) -> Path | None:
        item = self.arbre.currentItem()
        return Path(item.data(0, Qt.ItemDataRole.UserRole)) if item is not None else None


class AmbitCarpeta:
    """L'àmbit «A la carpeta…» d'un giny (la taula de resultats, el panell de tasques), amb la
    llista `ambit`, el `vault` i `_ambit_abans`. Una entrada de la llista és `cp.VAULT`, i una
    altra, `tl.PREFIX_CARPETA`, la que demana la carpeta. `_ambit_triat`: l'usuari n'ha triat un."""

    def posa_ambit(self, ambit: str) -> bool:
        """Tria l'àmbit sense refer res. Una carpeta del vault (`carpeta:Fonts`) ocupa una
        entrada de la llista, que se substitueix en triar-ne una altra. Torna si s'ha pogut."""
        carpeta = tl.carpeta_de(ambit)
        if carpeta is not None and self.vault is None:
            return False
        self.ambit.blockSignals(True)
        if carpeta is not None and self.ambit.findData(ambit) < 0:
            i = self.ambit.findData(cp.VAULT) + 1
            if tl.carpeta_de(self.ambit.itemData(i)) is not None:
                self.ambit.removeItem(i)
            self.ambit.insertItem(i, _("A la carpeta «{}»").format(carpeta.rpartition("/")[2]), ambit)
            self.ambit.setItemData(i, carpeta, Qt.ItemDataRole.ToolTipRole)
        i = self.ambit.findData(ambit)
        self.ambit.setCurrentIndex(i if i >= 0 else self.ambit.findData(self._ambit_abans))
        self._ambit_abans = self.ambit.currentData()
        self.ambit.blockSignals(False)
        self._consell_ambit()
        return i >= 0

    def _consell_ambit(self) -> None:
        self.ambit.setToolTip(tl.carpeta_de(self._ambit_abans) or "")

    def _ambit_canviat(self, _i: int) -> None:
        ambit = self.ambit.currentData()
        if ambit == tl.PREFIX_CARPETA:  # «A la carpeta…»: quina?
            triada = self.demana_carpeta(self.vault / (tl.carpeta_de(self._ambit_abans) or ""))
            if triada is None:
                self.posa_ambit(self._ambit_abans)
                return
            relatiu = triada.relative_to(self.vault).as_posix()
            ambit = cp.VAULT if relatiu == "." else tl.PREFIX_CARPETA + relatiu
        self.posa_ambit(ambit)
        self._ambit_triat()

    def demana_carpeta(self, actual: Path) -> Path | None:
        """La carpeta del vault on es cerca, o None si es cancel·la."""
        dialeg = DialegCarpetaVault(self.vault, "", parent=self, cerca=True)
        dialeg.tria(actual)
        return dialeg.carpeta() if executa(dialeg) == DialegCarpetaVault.DialogCode.Accepted else None

    def segueix_carpeta(self, trasllada: Callable[[Path], Path]) -> bool:
        """S'ha mogut o canviat de nom una carpeta del vault: si és la triada (o la conté), la segueix,
        i torna True."""
        carpeta = tl.carpeta_de(self.ambit.currentData() or "")
        if carpeta is not None and (nova := trasllada(self.vault / carpeta)) != self.vault / carpeta:
            self.posa_ambit(tl.PREFIX_CARPETA + nova.relative_to(self.vault).as_posix())
            return True
        return False
