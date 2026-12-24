"""El diàleg de *Mou a…* i *Copia a…* per a una o diverses entrades del vault triades a l'arbre (`01 - Format.md`, §19).

També serveix per triar la carpeta on cerca la taula de resultats (§16 quater).

Mostra les carpetes del vault (sense les amagades ni les que es mouen, ni el que tenen a dins) i
torna la triada. Aquí no es mou ni es copia res: ho fa la finestra.
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from ..i18n import _
from ..nucli.noms import ordre_natural
from .estil_panell import vesteix_dialeg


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
