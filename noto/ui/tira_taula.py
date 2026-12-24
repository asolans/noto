"""La tira sobre l'editor quan s'hi ha arribat des de la taula de resultats (§16 quater).

Un botó per tornar a la taula, on és el document dins dels resultats (`3 de 12`), l'anterior i el
següent, i una creu per treure-la. Els resultats són els que hi havia a la taula en obrir-ne un,
en aquell ordre: encara que, en editar-lo, un document deixi d'encaixar amb la consulta.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QWidget

from . import icones
from ..i18n import _
from ..nucli.carpetes import Entrada

AMPLADA_NOM = 320  # píxels: una consulta llarga s'escurça (sencera, al consell)


class TiraTaula(QWidget):
    torna = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.obre: Callable[[Entrada], bool] | None = None  # obre un resultat; False si no s'ha pogut
        self.entrades: list[Entrada] = []
        self.i = -1  # l'última que s'ha obert
        self.activa = False
        self.b_torna = QToolButton(autoRaise=True)
        self.b_torna.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.b_torna.clicked.connect(self.torna)
        self.on = QLabel()
        self.b_anterior = QToolButton(autoRaise=True, toolTip=_("El resultat anterior de la taula"))
        self.b_seguent = QToolButton(autoRaise=True, toolTip=_("El resultat següent de la taula"))
        self.b_treu = QToolButton(autoRaise=True, toolTip=_("Treu aquesta tira (el document queda obert)"))
        for b in (self.b_anterior, self.b_seguent, self.b_treu):
            b.setAccessibleName(b.toolTip())
        self.b_anterior.clicked.connect(lambda: self._passa(-1))
        self.b_seguent.clicked.connect(lambda: self._passa(1))
        self.b_treu.clicked.connect(self.buida)
        capsa = QHBoxLayout(self)
        capsa.setContentsMargins(6, 2, 6, 2)
        capsa.setSpacing(4)
        capsa.addWidget(self.b_torna)
        capsa.addSpacing(8)
        for w in (self.on, self.b_anterior, self.b_seguent):
            capsa.addWidget(w)
        capsa.addStretch(1)
        capsa.addWidget(self.b_treu)
        self._pinta_icones()
        self.hide()

    def posa(self, nom: str, entrades: list[Entrada], i: int) -> None:
        """S'ha obert la fila `i` de la taula `nom` (el de la desada o la consulta; buit, cap)."""
        self.entrades, self.i, self.activa = entrades, i, True
        text = _("Taula: {}").format(nom) if nom else _("Taula de resultats")
        curt = self.b_torna.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, AMPLADA_NOM)
        self.b_torna.setText(curt.replace("&", "&&"))
        self.b_torna.setToolTip(_("Torna a la taula de resultats, tal com era") + (f"\n{nom}" if nom else ""))

    def buida(self) -> None:
        self.entrades, self.i, self.activa = [], -1, False
        self.hide()

    def actual(self) -> Entrada | None:
        return self.entrades[self.i] if 0 <= self.i < len(self.entrades) else None

    def segueix(self, element) -> None:
        """El document de l'editor és `element`: on és dins dels resultats, si n'és un."""
        def es(e: Entrada) -> bool:
            return element is not None and (e.clau is element or isinstance(e.clau, Path) and e.clau == element.cami)

        actual = self.actual()
        i = self.i  # d'un document amb diverses escenes, la que s'ha obert
        if actual is None or not es(actual):
            i = next((i for i, e in enumerate(self.entrades) if es(e)), None)
        for w in (self.on, self.b_anterior, self.b_seguent):
            w.setVisible(i is not None)
        if i is not None:
            self.i = i
        self._mostra_on()

    def _mostra_on(self) -> None:
        self.on.setText(_("{} de {}").format(self.i + 1, len(self.entrades)))
        self.b_anterior.setEnabled(self.i > 0)
        self.b_seguent.setEnabled(self.i < len(self.entrades) - 1)

    def trasllada(self, canvi: Callable[[Path], Path]) -> None:
        """Unes notes del vault s'han mogut: els resultats les segueixen."""
        self.entrades = [replace(e, clau=canvi(e.clau)) if isinstance(e.clau, Path) else e for e in self.entrades]

    def _passa(self, pas: int) -> None:
        """L'anterior o el següent que encara hi és (se'n pot haver retirat algun)."""
        i = self.i + pas
        while 0 <= i < len(self.entrades):
            clau = self.entrades[i].clau
            if (clau if isinstance(clau, Path) else clau.cami).exists():
                if self.obre is not None and self.obre(self.entrades[i]):
                    self.i = i  # dues escenes del mateix document: `segueix` no les distingeix
                    self._mostra_on()
                return
            i += pas
        (self.b_anterior if pas < 0 else self.b_seguent).setEnabled(False)

    def _pinta_icones(self) -> None:
        color = self.palette().color(QPalette.ColorRole.WindowText)
        for b, nom in ((self.b_torna, "taula"), (self.b_anterior, "fila_anterior"),
                       (self.b_seguent, "fila_seguent"), (self.b_treu, "tanca")):
            b.setIcon(icones.icona(nom, color))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._pinta_icones()
