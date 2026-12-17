"""Cerca a tot el projecte (Edita → Cerca a tot el projecte…), al lateral esquerre.

Ocupa el lloc de l'arbre mentre es fa servir. Els resultats s'agrupen per
document, amb el context de cada coincidència; moure-s'hi amb les fletxes obre
el document al lloc trobat sense treure el focus de la llista, i Retorn hi va.
La cerca és la del nucli (`noto.nucli.cerca_projecte`), al text que és a
memòria: el que no s'ha desat també s'hi troba.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import cerca_projecte as cp
from ..nucli.cerca import Opcions
from pathlib import Path

from ..nucli.projecte import Capitol
from .arbre import nom_visible

ESPERA_MS = 150
ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_COINCIDENCIA = Qt.ItemDataRole.UserRole + 1
ROL_ORDINAL = Qt.ItemDataRole.UserRole + 2  # quina és dins del document (des de 0)

# Font: (àmbit) -> [(element, text)], la dona la finestra.
Font = Callable[[str, bool], list]  # àmbit, si és mentre s'escriu


class DelegatCoincidencia(QStyledItemDelegate):
    """Pinta el context d'una coincidència amb el tros trobat en negreta, sempre visible."""

    def paint(self, painter, option, index) -> None:
        c = index.data(ROL_COINCIDENCIA)
        if c is None:
            super().paint(painter, option, index)
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        widget = opt.widget
        estil = widget.style() if widget is not None else None
        if estil is None:
            return
        estil.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        rect: QRect = estil.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, widget)
        normal = QFont(opt.font)
        negreta = QFont(opt.font)
        negreta.setBold(True)
        fm, fb = QFontMetrics(normal), QFontMetrics(negreta)
        seleccionat = bool(opt.state & QStyle.StateFlag.State_Selected)
        rol = QPalette.ColorRole.HighlightedText if seleccionat else QPalette.ColorRole.Text
        painter.save()
        painter.setPen(opt.palette.color(rol))
        amplada = rect.width()
        trobat = fb.elidedText(c.trobat, Qt.TextElideMode.ElideRight, amplada)
        wt = fb.horizontalAdvance(trobat)
        abans = c.abans
        if fm.horizontalAdvance(abans) + wt + fm.horizontalAdvance(c.despres) > amplada:
            # Que es vegi el tros trobat: el context de davant, com a molt un terç del que queda.
            abans = fm.elidedText(abans, Qt.TextElideMode.ElideLeft, max((amplada - wt) // 3, 0))
        if not abans.strip("…"):
            abans = ""
        wa = fm.horizontalAdvance(abans)
        despres = fm.elidedText(c.despres, Qt.TextElideMode.ElideRight, max(amplada - wa - wt, 0))
        alinea = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        x = rect.left()
        painter.setFont(normal)
        painter.drawText(QRect(x, rect.top(), wa, rect.height()), alinea, abans)
        painter.setFont(negreta)
        painter.drawText(QRect(x + wa, rect.top(), wt, rect.height()), alinea, trobat)
        painter.setFont(normal)
        painter.drawText(QRect(x + wa + wt, rect.top(), max(amplada - wa - wt, 0), rect.height()), alinea, despres)
        painter.restore()


class PanellCercaProjecte(QWidget):
    # element, consulta, opcions, quina coincidència és (des de 0), si s'hi ha d'anar (focus a l'editor)
    obre = Signal(object, str, object, int, bool)
    tanca = Signal()
    # consulta, opcions, per què se substitueix, àmbit: la finestra pregunta i ho fa
    substitueix = Signal(str, object, str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_textos: Font | None = None
        self.vault: Path | None = None
        self._cerca = cp.CercaProjecte()
        self.resultat: cp.Resultat | None = None

        titol = QLabel(_("Cerca a tot el projecte"))
        f = QFont()  # només la negreta: la mida segueix la de la interfície
        f.setBold(True)
        titol.setFont(f)
        b_tanca = QToolButton(text="✕", autoRaise=True, toolTip=_("Torna a l'arbre del projecte (Esc)"))
        b_tanca.clicked.connect(self.tanca)
        capcalera = QHBoxLayout()
        capcalera.setContentsMargins(0, 0, 0, 0)
        capcalera.addWidget(titol, 1)
        capcalera.addWidget(b_tanca)

        self.cerca = QLineEdit(placeholderText=_("Cerca a capítols i fitxes"))
        self.cerca.setToolTip(_(
            "Cerca el text tal com s'escriu. Amb «tag:nom», on surt l'etiqueta #nom (i les seves filles).\n"
            "Consultes: AND, OR, NOT i parèntesis (Anna AND (Delft OR Leiden) NOT carta), "
            "-paraula, \"frase exacta\", comodins (cas*, c?sa), etiquetes (tag:nom) i camps de la "
            "capçalera: estat:esborrany, estat:* (que hi sigui), data>=1657, pagines<100, autor<>Pere.\n"
            "Proximitat: Anna NEAR carta (a 10 paraules), NEAR/5, NEAR/S (la mateixa frase), "
            "NEAR/P (el mateix paràgraf)."))
        self.cerca.setClearButtonEnabled(True)
        self.ambit = QComboBox()
        self.ambit.addItem(_("A tot el projecte"), cp.TOT)
        self.ambit.addItem(_("Al manuscrit"), cp.MANUSCRIT)
        self.ambit.addItem(_("A les fitxes"), cp.FITXES)
        self.majuscules = QCheckBox(_("Majúscules"), toolTip=_("Distingeix majúscules i minúscules"))
        self.accents = QCheckBox(_("Accents"), toolTip=_("Distingeix les lletres amb accent i sense"))
        self.paraula = QCheckBox(_("Paraula sencera"))
        self.escenes = QCheckBox(_("Per escenes"), toolTip=_(
            "Amb una consulta, cada escena del manuscrit es mira per separat, amb els seus camps "
            "(pov, lloc, data…) i els que hereta del capítol. El preàmbul no és de cap escena."))
        opcions = QHBoxLayout()
        opcions.setContentsMargins(0, 0, 0, 0)
        for c in (self.majuscules, self.accents, self.paraula, self.escenes):
            opcions.addWidget(c)
        opcions.addStretch(1)
        self.substitucio = QLineEdit(placeholderText=_("Substitueix per"))
        self.b_substitueix = QPushButton(_("Substitueix-les &totes…"))
        self.b_substitueix.setToolTip(_(
            "A tots els documents trobats (capçalera inclosa), després de preguntar-ho. "
            "Els capítols tancats es deixen; el document obert es pot desfer amb Ctrl+Z."))
        self.b_substitueix.clicked.connect(self._substitueix)
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        fila.addWidget(self.substitucio, 1)
        fila.addWidget(self.b_substitueix)
        self._fila_substitucio = (self.substitucio, self.b_substitueix)
        self.resum = QLabel()
        self.resum.setWordWrap(True)

        self.llista = QTreeWidget()
        self.llista.setHeaderHidden(True)
        self.llista.setRootIsDecorated(True)
        self.llista.setUniformRowHeights(True)
        self.llista.setItemDelegate(DelegatCoincidencia(self.llista))
        self.llista.itemActivated.connect(lambda item: self._activa(item, ves=True))
        self.llista.itemClicked.connect(lambda item: self._activa(item, ves=False))
        self.llista.currentItemChanged.connect(self._actual_canviat)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(6, 4, 6, 4)
        capsa.setSpacing(4)
        capsa.addLayout(capcalera)
        capsa.addWidget(self.cerca)
        capsa.addWidget(self.ambit)
        capsa.addLayout(opcions)
        capsa.addLayout(fila)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)

        self._t_cerca = QTimer(self, singleShot=True, interval=ESPERA_MS)
        self._t_cerca.timeout.connect(self._refes_escrivint)
        self.cerca.textChanged.connect(self._t_cerca.start)
        self.ambit.currentIndexChanged.connect(self.refes)
        for c in (self.majuscules, self.accents, self.paraula, self.escenes):
            c.toggled.connect(self.refes)
        self.cerca.installEventFilter(self)
        self.substitucio.installEventFilter(self)
        self.llista.installEventFilter(self)
        self.mostra_substitucio(False)
        self._navegant = False  # el canvi de fila ve del teclat, no de refer la llista

    # -- dades

    def opcions(self) -> Opcions:
        return Opcions(self.majuscules.isChecked(), self.accents.isChecked(), self.paraula.isChecked(),
                       self.escenes.isChecked() and self.escenes.isEnabled())

    def _actualitza_escenes(self) -> None:
        """*Per escenes* només té sentit on hi ha capítols (no a les fitxes ni al vault)."""
        self.escenes.setEnabled(self.ambit.currentData() in (cp.TOT, cp.MANUSCRIT))

    def posa_vault(self, vault: Path | None) -> None:
        """L'àmbit «Al vault de recerca», només si el projecte en té un."""
        self.vault = vault
        hi_es = vault is not None
        index = self.ambit.findData(cp.VAULT)
        if hi_es and index < 0:
            self.ambit.addItem(_("Al vault de recerca"), cp.VAULT)
        elif not hi_es and index >= 0:
            self.ambit.removeItem(index)  # si era el triat, es torna a cercar al que queda

    def mostra_substitucio(self, mostra: bool) -> None:
        for w in self._fila_substitucio:
            w.setVisible(mostra)
        self._actualitza_boto()

    def _actualitza_boto(self) -> None:
        r = self.resultat
        self.b_substitueix.setEnabled(bool(r and r.total) and self.ambit.currentData() != cp.VAULT
                                      and cp.es_literal(self.cerca.text()))

    def _substitueix(self) -> None:
        if self._t_cerca.isActive():
            self.refes()
        if not (self.resultat and self.resultat.total) or self.ambit.currentData() == cp.VAULT \
                or not cp.es_literal(self.cerca.text()):
            return
        self.substitueix.emit(self.cerca.text(), self.opcions(), self.substitucio.text(), self.ambit.currentData())

    def oblida(self) -> None:
        """S'ha obert un altre projecte: fora resultats i memòria cau."""
        self._cerca.oblida()
        self.resultat = None
        self.llista.clear()
        self.resum.clear()
        self._actualitza_boto()

    def comenca(self, text: str | None = None, substitueix: bool = False, ambit: str | None = None) -> None:
        """El focus a la casella (amb `text`, si se'n dona) i torna a cercar. Amb `substitueix`,
        també la fila de substituir (i, si ja hi ha què cercar, el focus hi va). Amb `ambit`,
        on es cerca (si hi és)."""
        if ambit is not None and self.ambit.findData(ambit) >= 0:
            self.ambit.blockSignals(True)
            self.ambit.setCurrentIndex(self.ambit.findData(ambit))
            self.ambit.blockSignals(False)
        if text:
            self.cerca.blockSignals(True)
            self.cerca.setText(text)
            self.cerca.blockSignals(False)
        if substitueix:
            self.mostra_substitucio(True)
        casella = self.substitucio if substitueix and self.cerca.text() else self.cerca
        casella.setFocus()
        casella.selectAll()
        self.refes()

    def refes(self) -> None:
        self._refes()
        self._actualitza_boto()

    def _refes_escrivint(self) -> None:
        """Torna a cercar després d'una tecla: la font pot fer servir el que ha llegit fa poc."""
        self._refes(escrivint=True)
        self._actualitza_boto()

    def _refes(self, escrivint: bool = False) -> None:
        self._actualitza_escenes()  # l'àmbit pot haver canviat sense senyal (`comenca`)
        self._t_cerca.stop()
        consulta = self.cerca.text()
        self.llista.clear()
        if not consulta or self.font_textos is None:
            self.resultat = None
            self.resum.clear()
            return
        textos = self.font_textos(self.ambit.currentData(), escrivint)
        self._cerca.oblida(e for e, _t in textos)
        self.resultat = r = self._cerca.cerca(textos, consulta, self.opcions())
        if r.error:
            self.resum.setText(_("No s'entén la consulta: {}").format(r.error))
            return
        if not r.documents:
            self.resum.setText(_("No s'ha trobat enlloc."))
            return
        if r.total:
            resum = ngettext("{} coincidència", "{} coincidències", r.total).format(r.total)
            resum += " " + ngettext("en {} document", "en {} documents", len(r.documents)).format(len(r.documents))
        else:  # una consulta amb només NOT: documents sense res per marcar
            resum = ngettext("{} document", "{} documents", len(r.documents)).format(len(r.documents))
        if r.retallat:
            mostrades = sum(len(d.coincidencies) for d in r.documents)
            resum += " " + _("(se n'hi mostren {})").format(mostrades)
        self.resum.setText(resum)
        for doc in r.documents:
            e = doc.clau
            if isinstance(e, Path):  # una nota del vault: el camí (el vault, el posa la finestra)
                relatiu = e.relative_to(self.vault).as_posix() if self.vault and e.is_relative_to(self.vault) else str(e)
                titol, consell = e.stem, f"{nom_visible('recerca')} · {relatiu}"
            else:
                grup = _("Manuscrit") if isinstance(e, Capitol) else nom_visible(e.grup)
                titol, consell = e.titol, f"{grup} · {e.relatiu}"
            pare = QTreeWidgetItem([f"{titol}  ({doc.total})" if doc.total else titol])
            pare.setToolTip(0, consell)
            pare.setData(0, ROL_ELEMENT, e)
            f = pare.font(0)
            f.setBold(True)
            pare.setFont(0, f)
            escena, sota = None, pare
            for i, c in enumerate(doc.coincidencies):
                if c.escena is not None and (sota is pare or c.escena != escena):
                    # Per escenes: les coincidències de cada escena, sota el seu títol.
                    escena = c.escena
                    sota = QTreeWidgetItem(pare, ["### " + escena])
                    sota.setData(0, ROL_ELEMENT, e)
                    sota.setExpanded(True)
                fill = QTreeWidgetItem(sota, [c.abans + c.trobat + c.despres])
                fill.setData(0, ROL_ELEMENT, e)
                fill.setData(0, ROL_COINCIDENCIA, c)
                fill.setData(0, ROL_ORDINAL, i)
                fill.setToolTip(0, _("Línia {}").format(c.linia))
            self.llista.addTopLevelItem(pare)
            pare.setExpanded(True)
            for k in range(pare.childCount()):
                pare.child(k).setExpanded(True)

    # -- navegació

    def _activa(self, item: QTreeWidgetItem | None, ves: bool) -> None:
        if item is None:
            return
        if item.data(0, ROL_COINCIDENCIA) is None:  # el document: la primera
            if item.childCount() == 0:  # una consulta que no hi marca res: s'obre i prou
                self.obre.emit(item.data(0, ROL_ELEMENT), self.cerca.text(), self.opcions(), -1, ves)
                return
            while item.data(0, ROL_COINCIDENCIA) is None and item.childCount():  # també sota una escena
                item = item.child(0)
            self.llista.blockSignals(True)
            self.llista.setCurrentItem(item)
            self.llista.blockSignals(False)
        self.obre.emit(item.data(0, ROL_ELEMENT), self.cerca.text(), self.opcions(),
                       item.data(0, ROL_ORDINAL), ves)

    def _actual_canviat(self, actual: QTreeWidgetItem | None, _abans) -> None:
        if self._navegant and actual is not None and actual.data(0, ROL_COINCIDENCIA) is not None:
            self._activa(actual, ves=False)

    def primera(self, ves: bool = True) -> None:
        if self.llista.topLevelItemCount():
            self._activa(self.llista.topLevelItem(0), ves)

    def eventFilter(self, objecte, event) -> bool:
        if event.type() == QEvent.Type.KeyPress:
            tecla = event.key()
            if tecla == Qt.Key.Key_Escape:
                self.tanca.emit()
                return True
            if objecte is self.substitucio:
                if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self._substitueix()
                    return True
                return False
            if objecte is self.cerca:
                if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    if self._t_cerca.isActive():
                        self.refes()
                    self.primera(ves=True)
                    return True
                if tecla == Qt.Key.Key_Down and self.llista.topLevelItemCount():
                    self.llista.setFocus()
                    actual = self.llista.currentItem()
                    if actual is None or actual.data(0, ROL_COINCIDENCIA) is None:
                        primer = self.llista.topLevelItem(0)
                        self.llista.setCurrentItem(primer.child(0) if primer.childCount() else primer)
                        self._activa(self.llista.currentItem(), ves=False)
                    return True
            elif objecte is self.llista:
                self._navegant = True
                try:
                    self.llista.keyPressEvent(event)
                finally:
                    self._navegant = False
                return True
        return super().eventFilter(objecte, event)
