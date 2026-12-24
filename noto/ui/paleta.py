"""Paleta d'ordres i salt a un document (P9): trobar una acció o un document pel nom.

Es cerca sense majúscules ni accents, i totes les paraules han de ser-hi
(«maq esc» troba «Mode màquina d’escriure»). Primer van les que comencen
igual, després les que tenen una paraula que hi comença, i després la resta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from ..nucli.noms import normalitza
from .estil_panell import vesteix_dialeg

MAXIM_VISIBLES = 200


@dataclass
class Entrada:
    titol: str
    detall: str
    fes: Callable[[], None]
    altres_noms: list[str] = field(default_factory=list)  # àlies, que també es cerquen

    def __post_init__(self):
        self.clau = normalitza(" ".join([self.titol, *self.altres_noms]))
        self._titol = normalitza(self.titol)


def ordena(entrades: list[Entrada], consulta: str) -> list[Entrada]:
    """Les entrades que responen a `consulta`, de la més a la menys semblant."""
    paraules = normalitza(consulta).split()
    if not paraules:
        return list(entrades)
    triades = []
    for i, e in enumerate(entrades):
        if not all(p in e.clau for p in paraules):
            continue
        primera = paraules[0]
        if e._titol.startswith(primera):
            puntuacio = 0
        elif any(m.startswith(primera) for m in e.clau.split()):
            puntuacio = 1
        else:
            puntuacio = 2
        triades.append((puntuacio, i, e))
    return [e for _, _, e in sorted(triades, key=lambda t: (t[0], t[1]))]


class Paleta(QDialog):
    def __init__(self, entrades: list[Entrada], text_guia: str, titol: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titol)
        self.setModal(True)
        self._entrades = entrades
        self.cercador = QLineEdit(placeholderText=text_guia, clearButtonEnabled=True)
        self.llista = QListWidget()
        self.llista.setUniformItemSizes(True)
        disposicio = QVBoxLayout(self)
        disposicio.setContentsMargins(6, 6, 6, 6)
        disposicio.addWidget(self.cercador)
        disposicio.addWidget(self.llista)
        self.cercador.textChanged.connect(self.filtra)
        self.cercador.installEventFilter(self)
        self.llista.itemActivated.connect(lambda _item: self.executa())
        self.resize(560, 380)
        self.filtra("")
        vesteix_dialeg(self, marge=10)

    def filtra(self, consulta: str) -> None:
        self.llista.clear()
        for e in ordena(self._entrades, consulta)[:MAXIM_VISIBLES]:
            item = QListWidgetItem(f"{e.titol}    {e.detall}" if e.detall else e.titol)
            item.setData(Qt.ItemDataRole.UserRole, e)
            self.llista.addItem(item)
        if self.llista.count():
            self.llista.setCurrentRow(0)

    def visibles(self) -> list[Entrada]:
        return [self.llista.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.llista.count())]

    def executa(self) -> None:
        item = self.llista.currentItem()
        self.accept()
        if item is not None:
            item.data(Qt.ItemDataRole.UserRole).fes()

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.cercador and event.type() == QEvent.Type.KeyPress:
            tecla = event.key()
            if tecla in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                self.llista.keyPressEvent(event)  # les fletxes mouen la llista sense deixar d'escriure
                return True
            if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.executa()
                return True
        return super().eventFilter(objecte, event)
