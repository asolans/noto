"""On surt una fitxa (Projecte → On surt…, i el botó dret de l'arbre), al lateral esquerre.

Llista les escenes (i els preàmbuls) del manuscrit on surt un personatge, un lloc o
qualsevol fitxa, agrupades per capítol, amb el motiu: les metadades (POV, lloc,
personatges; les del capítol, marcades), els enllaços i les mencions. Moure-s'hi
amb les fletxes porta l'editor a cada lloc sense treure el focus de la llista;
Retorn hi va. El nucli és `noto.nucli.aparicions`.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from .esquema import buida
from ..i18n import N_, _, ngettext
from ..nucli import aparicions as ap

ROL_APARICIO = Qt.ItemDataRole.UserRole

NOMS = {ap.POV: N_("POV"), ap.LLOC: N_("lloc"), ap.PERSONATGE: N_("personatge")}

# Font: (fitxa) -> [Aparicio], la dona la finestra.
Font = Callable[[object], list]


def descripcio(a: ap.Aparicio) -> str:
    """El motiu, com es veu a la llista: «POV (del capítol) · 2 mencions»."""
    parts = []
    for m in a.motius:
        if m in NOMS:
            parts.append(_("{} (del capítol)").format(_(NOMS[m])) if m in a.heretats else _(NOMS[m]))
    if a.mencions:
        parts.append(ngettext("{} menció", "{} mencions", a.mencions).format(a.mencions))
    return " · ".join(parts)


def text_resum(r: ap.Resum) -> str:
    if not r.unitats:
        return _("No surt enlloc del manuscrit.")
    text = ngettext("{} aparició", "{} aparicions", r.unitats).format(r.unitats) + " " + ngettext(
        "en {} capítol", "en {} capítols", r.capitols).format(r.capitols)
    if r.pov:
        text += " · " + ngettext("POV en {}", "POV en {}", r.pov).format(r.pov)
    return text


class PanellAparicions(QWidget):
    # l'aparició, si s'hi ha d'anar (focus a l'editor)
    obre = Signal(object, bool)
    tanca = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_aparicions: Font | None = None
        self.fitxa = None
        self.aparicions: list[ap.Aparicio] = []

        self.titol = QLabel()
        self.titol.setWordWrap(True)
        f = QFont()  # només la negreta: la mida segueix la de la interfície
        f.setBold(True)
        self.titol.setFont(f)
        b_tanca = QToolButton(text="✕", autoRaise=True, toolTip=_("Torna a l'arbre del projecte (Esc)"))
        b_tanca.clicked.connect(self.tanca)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(self.titol, 1)
        capcalera.addWidget(b_tanca)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setHeaderHidden(True)
        self.llista.setUniformRowHeights(True)
        self.llista.itemActivated.connect(lambda item: self._ves(item, ves=True))
        self.llista.itemClicked.connect(lambda item: self._ves(item, ves=False))

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(6, 4, 6, 4)
        capsa.setSpacing(4)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)

        self.llista.installEventFilter(self)
        self._navegant = False
        self.llista.currentItemChanged.connect(self._actual_canviat)

    def oblida(self) -> None:
        self.fitxa = None
        self.aparicions = []
        buida(self.llista)
        self.titol.clear()
        self.resum.clear()

    def posa(self, fitxa) -> None:
        self.fitxa = fitxa
        self.refes()

    def refes(self) -> None:
        """Torna a cercar-la; si n'hi havia una de seleccionada, deixa la del mateix lloc."""
        if self.fitxa is None:
            return
        abans = self.actual()
        self.titol.setText(_("On surt «{}»").format(self.fitxa.titol))
        self.aparicions = self.font_aparicions(self.fitxa) if self.font_aparicions else []
        self.llista.blockSignals(True)
        buida(self.llista)
        pare = None
        seleccio = None
        for a in self.aparicions:
            if pare is None or pare.data(0, ROL_APARICIO) is not a.capitol:
                pare = QTreeWidgetItem([a.capitol.titol])
                pare.setData(0, ROL_APARICIO, a.capitol)
                f = pare.font(0)
                f.setBold(True)
                pare.setFont(0, f)
                self.llista.addTopLevelItem(pare)
                pare.setExpanded(True)
            nom = a.escena if a.escena is not None else (
                _("(tot el capítol)") if a.sencer else _("(abans de la primera escena)"))
            fill = QTreeWidgetItem(pare, [f"{nom} — {descripcio(a)}"])
            fill.setData(0, ROL_APARICIO, a)
            fill.setToolTip(0, f"{a.capitol.titol} › {nom}\n{descripcio(a)}")
            if abans is not None and abans.capitol is a.capitol and abans.ordinal == a.ordinal:
                seleccio = fill
        if seleccio is not None:
            self.llista.setCurrentItem(seleccio)
        self.llista.blockSignals(False)
        self.resum.setText(text_resum(ap.resum(self.aparicions)))

    def actual(self) -> ap.Aparicio | None:
        item = self.llista.currentItem()
        dada = item.data(0, ROL_APARICIO) if item is not None else None
        return dada if isinstance(dada, ap.Aparicio) else None

    def _ves(self, item: QTreeWidgetItem | None, ves: bool) -> None:
        if item is None:
            return
        if not isinstance(item.data(0, ROL_APARICIO), ap.Aparicio):
            if item.childCount() == 0:
                return
            item = item.child(0)
            self.llista.setCurrentItem(item)
        self.obre.emit(item.data(0, ROL_APARICIO), ves)

    def _actual_canviat(self, actual, _abans) -> None:
        if self._navegant and actual is not None and isinstance(actual.data(0, ROL_APARICIO), ap.Aparicio):
            self._ves(actual, ves=False)

    def comenca(self, fitxa) -> None:
        self.posa(fitxa)
        self.llista.setFocus()
        if self.llista.currentItem() is None and self.llista.topLevelItemCount():
            primer = self.llista.topLevelItem(0)
            self.llista.setCurrentItem(primer.child(0) if primer.childCount() else primer)

    def eventFilter(self, objecte, event) -> bool:
        if objecte is self.llista and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            self._navegant = True
            try:
                self.llista.keyPressEvent(event)
            finally:
                self._navegant = False
            return True
        return super().eventFilter(objecte, event)
