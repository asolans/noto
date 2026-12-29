"""La ★ de les consultes i les taules desades: el botó, el menú en arbre i la pregunta del nom.

Les seccions surten del nom (`Biografies/Fabritius, Carel`; `cerca_projecte.arbre_desades`,
§16 bis): cadascuna és un submenú, abans de les que no són a cap.
"""

from __future__ import annotations

from html import escape
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QCompleter, QInputDialog, QLabel, QLineEdit, QMenu, QToolButton, QWidget

from . import icones
from ..i18n import _
from ..nucli import cerca_projecte as cp

MIDA_ESTRELLA = 1.4  # de la lletra de la interfície


def buida_menu(menu: QMenu) -> None:
    menu.clear()
    for s in menu.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly):
        s.deleteLater()  # `clear` no treu els submenús


class BotoDesades(QToolButton):
    """La ★, a l'esquerra de la consulta. `omple` omple el menú cada cop que s'obre."""

    def __init__(self, consell: str, omple: Callable[[], None], parent=None):
        super().__init__(parent, text="★", toolTip=consell)
        self.setAccessibleName(consell)
        f = self.font()
        if f.pointSizeF() > 0:
            f.setPointSizeF(f.pointSizeF() * MIDA_ESTRELLA)
        self.setFont(f)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_desades = QMenu(self)
        self.menu_desades.setToolTipsVisible(True)
        self.menu_desades.aboutToShow.connect(omple)
        self.setMenu(self.menu_desades)

    def buida(self) -> QMenu:
        """El menú, buit i amb els colors del tema d'ara."""
        m = self.menu_desades
        buida_menu(m)
        # Amb un marc del color de la selecció i files altes, es distingeix del que hi ha a sota.
        m.setStyleSheet(estil_menu(self.palette()))
        return m


class Resum(QLabel):
    """Què s'ha trobat i, si ve d'una desada, el seu nom al davant, en negreta."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self._nom, self._text = "", ""

    def posa_nom(self, actual, desades: list, claus: tuple[str, ...]) -> None:
        """El nom d'`actual` (la consulta com està ara), si és d'una de les `desades`. Si alguna de
        les `claus`, les que decideixen què es troba, ja no és la desada, es diu."""
        d = next((d for d in desades if d.nom.casefold() == actual.nom.casefold()), None)
        self._nom = ""
        if d is not None:
            self._nom = f"<b>{escape(cp.nom_visible_desada(d.nom))}</b>"
            if any(getattr(d, c) != getattr(actual, c) for c in claus):
                self._nom += " " + escape(_("(modificada)"))
        self._pinta()

    def setText(self, text: str) -> None:
        self._text = text
        self._pinta()

    def clear(self) -> None:
        self.setText("")

    def _pinta(self) -> None:
        self.setTextFormat(Qt.TextFormat.RichText if self._nom else Qt.TextFormat.PlainText)
        super().setText(" · ".join(t for t in (self._nom, escape(self._text)) if t) if self._nom else self._text)


def estil_menu(pal: QPalette) -> str:
    def color(rol: QPalette.ColorRole, grup=QPalette.ColorGroup.Active) -> str:
        return pal.color(grup, rol).name()
    R = QPalette.ColorRole
    return (f"QMenu {{ background: {color(R.Base)}; color: {color(R.Text)}; "
            f"border: 2px solid {color(R.Highlight)}; padding: 5px; }}"
            "QMenu::item { padding: 6px 30px 6px 10px; }"
            f"QMenu::item:selected {{ background: {color(R.Highlight)}; color: {color(R.HighlightedText)}; }}"
            f"QMenu::item:disabled {{ color: {color(R.PlaceholderText)}; background: transparent; }}"
            f"QMenu::separator {{ height: 1px; background: {color(R.PlaceholderText)}; margin: 5px 8px; }}"
            "QMenu::icon { padding-left: 8px; }")


def omple_arbre(menu: QMenu, desades: list, tria: Callable[[object], object],
                consell: Callable[[object], str], marcada: str | None = None) -> None:
    """Posa les desades al menú, amb un submenú per secció. La que es diu `marcada`, amb la marca."""
    def posa(m: QMenu, seccio: cp.Seccio) -> None:
        for s in seccio.seccions:
            sub = m.addMenu(icones.icona("carpetes", menu.palette().color(QPalette.ColorRole.Text)),
                            s.nom.replace("&", "&&"))
            sub.setToolTipsVisible(True)
            posa(sub, s)
        for nom, d in seccio.desades:
            a = m.addAction(nom.replace("&", "&&"), lambda d=d: tria(d))
            a.setToolTip(consell(d))
            if marcada is not None and d.nom.casefold() == marcada.casefold():
                a.setCheckable(True)
                a.setChecked(True)
    posa(menu, cp.arbre_desades(desades))


def demana_nom(pare: QWidget, titol: str, etiqueta: str, proposta: str, desades: list) -> str | None:
    """El nom, amb la secció si se n'hi posa (mentre s'escriu, es proposen les que ja hi ha)."""
    d = QInputDialog(pare)
    d.setWindowTitle(titol)
    d.setLabelText(etiqueta + "\n" + _("(per desar-la en una secció: Secció/Nom)"))
    d.setTextValue(proposta)
    d.resize(460, d.sizeHint().height())
    if (casella := d.findChild(QLineEdit)) is not None:
        completador = QCompleter(cp.seccions_desades(desades), casella)
        completador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        casella.setCompleter(completador)
    try:
        while d.exec() == QInputDialog.DialogCode.Accepted:
            nom = d.textValue().strip()
            if not nom.endswith("/"):  # només la secció: hi falta el nom
                return cp.nom_desada(nom) or None
        return None
    finally:
        d.deleteLater()  # com `un_cop.executa`, però es pot tornar a obrir
