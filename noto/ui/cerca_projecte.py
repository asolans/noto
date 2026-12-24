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
    QInputDialog,
    QLabel,
    QMessageBox,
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

from .desades import BotoDesades, Resum, demana_nom, omple_arbre
from .esquema import buida
from ..i18n import _, ngettext
from ..nucli import cerca_projecte as cp
from ..nucli.cerca import Opcions
from pathlib import Path

from ..nucli.projecte import Capitol
from ..nucli.vault import relatiu_o_cami
from .arbre import nom_visible

ESPERA_MS = 150
ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_COINCIDENCIA = Qt.ItemDataRole.UserRole + 1
ROL_ORDINAL = Qt.ItemDataRole.UserRole + 2  # quina és dins del document (des de 0)

# Font: (àmbit, si és mentre s'escriu) -> [(element, text)], la dona la finestra; None si encara
# no es pot (el vault s'està preparant: la finestra torna a cridar `refes` quan ja es pot).
Font = Callable[[str, bool], list | None]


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
    a_la_taula = Signal()  # la mateixa consulta, a la taula de resultats (§16 quater)

    def __init__(self, parent=None, preparats=None):
        """`preparats`: els textos preparats que es comparteixen (`nucli/preparat.py`)."""
        super().__init__(parent)
        self.font_textos: Font | None = None
        self.esperant = False  # la cerca espera que s'acabi la preparació del vault
        self.vault: Path | None = None
        # Les consultes desades del projecte (diccionaris, `cp.ConsultaDesada`): les dona i
        # les desa la finestra (`posicions.json`).
        self.llegeix_desades: Callable[[], list] | None = None
        self.escriu_desades: Callable[[list], None] | None = None
        self.nom_desada = ""  # la consulta desada d'on ve la del panell: el nom que es proposa en desar
        self.dins: set | None = None  # «Refina»: només es cerca en aquests documents
        self._cerca = cp.CercaProjecte(preparats)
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
        self.resum = Resum()

        # Ordre dels resultats, cercar dins dels resultats i consultes desades (fase 3).
        self.ordre = QComboBox(toolTip=_("Ordre dels documents trobats"))
        for text, ordre in ((_("Ordre de l'arbre"), cp.ARBRE), (_("Per rellevància"), cp.RELLEVANCIA),
                            (_("Per coincidències"), cp.COINCIDENCIES),
                            (_("Per títol"), cp.TITOL), (_("Per data de modificació"), cp.MODIFICAT),
                            (_("Per un camp…"), cp.PREFIX_CAMP)):
            self.ordre.addItem(text, ordre)
        self._ordre_abans = 0
        self.b_descendent = QToolButton(checkable=True, autoRaise=True)
        self.b_refina = QToolButton(text=_("Refina"), autoRaise=True, toolTip=_(
            "Les cerques següents es fan només dins dels documents trobats ara"))
        self.b_refina.clicked.connect(self.refina)
        self.b_desades = BotoDesades(_("Consultes desades"), self._omple_desades)
        self.menu_desades = self.b_desades.menu_desades
        fila_cerca = QHBoxLayout()
        fila_cerca.setContentsMargins(0, 0, 0, 0)
        fila_cerca.addWidget(self.b_desades)
        fila_cerca.addWidget(self.cerca, 1)
        eines = QHBoxLayout()
        eines.setContentsMargins(0, 0, 0, 0)
        eines.addWidget(self.ordre, 1)
        eines.addWidget(self.b_descendent)
        eines.addWidget(self.b_refina)
        self.b_taula = QToolButton(autoRaise=True, toolTip=_("Mostra-ho en una taula"))  # la icona, la finestra
        self.b_taula.setEnabled(False)
        self.b_taula.clicked.connect(self.a_la_taula)
        self.cerca.textChanged.connect(lambda t: self.b_taula.setEnabled(bool(t.strip())))
        eines.addWidget(self.b_taula)
        self.etiqueta_dins = QLabel()
        self.etiqueta_dins.setWordWrap(True)
        b_treu = QToolButton(text="✕", autoRaise=True, toolTip=_("Torna a cercar a tot arreu"))
        b_treu.clicked.connect(self.treu_refina)
        self._fila_dins = QWidget()
        fila_dins = QHBoxLayout(self._fila_dins)
        fila_dins.setContentsMargins(0, 0, 0, 0)
        fila_dins.addWidget(self.etiqueta_dins, 1)
        fila_dins.addWidget(b_treu)
        self._fila_dins.hide()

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
        capsa.addLayout(fila_cerca)
        capsa.addWidget(self.ambit)
        capsa.addLayout(opcions)
        capsa.addLayout(fila)
        capsa.addLayout(eines)
        capsa.addWidget(self._fila_dins)
        capsa.addWidget(self.resum)
        capsa.addWidget(self.llista, 1)

        self._t_cerca = QTimer(self, singleShot=True, interval=ESPERA_MS)
        self._t_cerca.timeout.connect(self._refes_escrivint)
        self.cerca.textChanged.connect(self._t_cerca.start)
        self.ambit.currentIndexChanged.connect(self.refes)
        self.cerca.textChanged.connect(self._oblida_nom)
        for c in (self.majuscules, self.accents, self.paraula, self.escenes):
            c.toggled.connect(self.refes)
        self.ordre.currentIndexChanged.connect(self._ordre_canviat)
        self.b_descendent.toggled.connect(self._descendent_canviat)
        self._descendent_canviat(False)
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
        """S'ha obert un altre projecte: fora resultats, memòria cau i «Refina»."""
        self._cerca.oblida()
        self.nom_desada = ""
        self.dins = None
        self._fila_dins.hide()
        self.resultat = None
        self.esperant = False
        buida(self.llista)
        self._posa_nom()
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
            if text.strip() != self.cerca.text().strip():
                self.nom_desada = ""
            self.cerca.blockSignals(True)
            self.cerca.setText(text)
            self.cerca.blockSignals(False)
            self.b_taula.setEnabled(bool(text.strip()))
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
        self.b_refina.setEnabled(False)
        self._t_cerca.stop()
        consulta = self.cerca.text()
        self._posa_nom()
        buida(self.llista)
        self.esperant = False
        if not consulta or self.font_textos is None:
            self.resultat = None
            self.resum.clear()
            return
        textos = self.font_textos(self.ambit.currentData(), escrivint)
        if textos is None:
            self.esperant = True
            self.resultat = None
            self.resum.setText(_("S'estan preparant les notes del vault; la cerca es farà quan s'acabi."))
            return
        self._cerca.oblida(e for e, _t in textos)
        if self.dins is not None:
            textos = [(e, t) for e, t in textos if e in self.dins]
        self.resultat = r = self._cerca.cerca(textos, consulta, self.opcions())
        opcions = self.opcions()
        r.documents = cp.ordena(r.documents, self.ordre.currentData(), self.b_descendent.isChecked(), r.cercats,
                                consulta, opcions, r.arbre, lambda c, t: self._cerca._cercador(c, t, opcions),
                                lambda c, t: self._cerca.preparats.de(c, t).camps)
        self.b_refina.setEnabled(bool(r.documents))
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
                relatiu = relatiu_o_cami(self.vault, e)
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

    # -- ordre (fase 3)

    def _ordre_canviat(self, index: int) -> None:
        ordre = self.ordre.itemData(index)
        if ordre == cp.PREFIX_CAMP:  # «Per un camp…»: quin
            clau = self.demana_camp_ordre()
            if not clau:
                self.ordre.blockSignals(True)
                self.ordre.setCurrentIndex(self._ordre_abans)
                self.ordre.blockSignals(False)
                return
            self.posa_ordre(cp.PREFIX_CAMP + clau.strip(), self.b_descendent.isChecked())
            return
        self._ordre_abans = index
        # La rellevància, les coincidències i la data, de més a menys; la resta, de menys a més.
        self.b_descendent.blockSignals(True)
        self.b_descendent.setChecked(ordre in cp.DE_MES_A_MENYS)
        self.b_descendent.blockSignals(False)
        self._descendent_canviat(self.b_descendent.isChecked(), refes=False)
        self.refes()

    def _descendent_canviat(self, descendent: bool, refes: bool = True) -> None:
        self.b_descendent.setText("↓" if descendent else "↑")
        self.b_descendent.setToolTip(_("De més a menys (descendent)") if descendent
                                     else _("De menys a més (ascendent)"))
        if refes:
            self.refes()

    def posa_ordre(self, ordre: str, descendent: bool = False) -> None:
        """Ordena els resultats per `ordre` (`cp.ORDRES` o `camp:clau`, que s'afegeix a la llista)."""
        if not cp.es_ordre(ordre):
            ordre = cp.ARBRE
        index = self.ordre.findData(ordre)
        if index < 0:  # un camp nou: abans de «Per un camp…»
            index = self.ordre.count() - 1
            self.ordre.insertItem(index, _("Per camp: {}").format(ordre[len(cp.PREFIX_CAMP):]), ordre)
        for w in (self.ordre, self.b_descendent):
            w.blockSignals(True)
        self.ordre.setCurrentIndex(index)
        self.b_descendent.setChecked(descendent)
        for w in (self.ordre, self.b_descendent):
            w.blockSignals(False)
        self._ordre_abans = index
        self._descendent_canviat(descendent)

    def demana_camp_ordre(self) -> str | None:
        clau, ok = QInputDialog.getText(self, _("Ordena per un camp"),
                                        _("Clau de la capçalera (any, data, estat, autor…):"))
        return clau.strip() if ok and clau.strip() else None

    # -- refinar (fase 3)

    def refina(self) -> None:
        """Les cerques següents, només dins dels documents trobats ara (es pot tornar a refinar)."""
        r = self.resultat
        if not r or not r.documents:
            return
        self.dins = {d.clau for d in r.documents}
        n = len(self.dins)
        self.etiqueta_dins.setText(ngettext("Només dins d'{} document trobat abans",
                                            "Només dins dels {} documents trobats abans", n).format(n))
        self._fila_dins.show()
        self.cerca.setFocus()
        self.cerca.selectAll()

    def treu_refina(self) -> None:
        self.dins = None
        self._fila_dins.hide()
        self.refes()

    def posa_consulta(self, consulta: str, ambit: str, escenes: bool) -> None:
        """La consulta de la taula de resultats: ha de trobar el mateix que allà, i per això
        sense «Refina» ni les opcions que la taula no té."""
        self.dins = None
        self._fila_dins.hide()
        for w, valor in ((self.majuscules, False), (self.accents, False), (self.paraula, False),
                         (self.escenes, escenes)):
            w.blockSignals(True)
            w.setChecked(valor)
            w.blockSignals(False)
        self.comenca(consulta, ambit=ambit)

    # -- consultes desades (fase 3)

    def desades(self) -> list[cp.ConsultaDesada]:
        return cp.llegeix_desades(self.llegeix_desades() if self.llegeix_desades else [])

    def actual(self, nom: str = "") -> cp.ConsultaDesada:
        """La consulta del panell com està ara, per desar-la."""
        o = self.opcions()
        return cp.ConsultaDesada(nom, self.cerca.text(), self.ambit.currentData(), o.majuscules, o.accents,
                                 o.paraula, self.escenes.isChecked(), self.ordre.currentData(),
                                 self.b_descendent.isChecked())

    def _omple_desades(self) -> None:
        m = self.b_desades.buida()
        a = m.addAction(_("Desa la consulta…"), self.desa_consulta)
        a.setEnabled(bool(self.cerca.text().strip()) and self.escriu_desades is not None)
        desades = self.desades()
        if not desades:
            return
        m.addSeparator()
        omple_arbre(m, desades, self.aplica_consulta, lambda c: c.consulta)
        m.addSeparator()
        omple_arbre(m.addMenu(_("Suprimeix")), desades, lambda c: self.suprimeix_desada(c.nom), lambda c: c.consulta)

    def _posa_nom(self) -> None:
        """El nom de la desada d'on ve el que es veu, davant del que s'ha trobat."""
        self.resum.posa_nom(self.actual(self.nom_desada), self.desades() if self.nom_desada else [],
                            ("consulta", "ambit", "majuscules", "accents", "paraula", "escenes"))

    def _oblida_nom(self, text: str) -> None:
        """La casella s'ha buidat: el que s'hi escrigui ja no ve de la desada."""
        if not text.strip():
            self.nom_desada = ""

    def desa_consulta(self) -> bool:
        """Desa la consulta del panell amb un nom (si ja n'hi ha una amb el mateix, pregunta)."""
        if not self.cerca.text().strip() or self.escriu_desades is None:
            return False
        nom = cp.nom_desada(self.demana_nom_consulta(self.nom_desada or cp.nom_proposat(self.cerca.text())) or "")
        if not nom:
            return False
        desades = self.desades()
        if any(c.nom.casefold() == nom.casefold() for c in desades) and not self.pregunta_sobreescriu_consulta(nom):
            return False
        self.escriu_desades([c.a_dict() for c in cp.desa_consulta(desades, self.actual(nom))])
        self.nom_desada = nom
        self._posa_nom()
        return True

    def aplica_consulta(self, c: cp.ConsultaDesada) -> None:
        """Torna a fer una consulta desada: el text, l'àmbit (si hi és), les opcions i l'ordre."""
        for w in (self.ambit, self.majuscules, self.accents, self.paraula, self.escenes, self.cerca):
            w.blockSignals(True)
        if self.ambit.findData(c.ambit) >= 0:
            self.ambit.setCurrentIndex(self.ambit.findData(c.ambit))
        self.majuscules.setChecked(c.majuscules)
        self.accents.setChecked(c.accents)
        self.paraula.setChecked(c.paraula)
        self.escenes.setChecked(c.escenes)
        self.cerca.setText(c.consulta)
        self.nom_desada = c.nom
        self.b_taula.setEnabled(bool(c.consulta.strip()))
        for w in (self.ambit, self.majuscules, self.accents, self.paraula, self.escenes, self.cerca):
            w.blockSignals(False)
        self.posa_ordre(c.ordre, c.descendent)  # també torna a cercar
        self.cerca.setFocus()

    def suprimeix_desada(self, nom: str) -> bool:
        if self.escriu_desades is None or not self.pregunta_suprimeix_consulta(nom):
            return False
        self.escriu_desades([c.a_dict() for c in cp.suprimeix_consulta(self.desades(), nom)])
        if self.nom_desada.casefold() == nom.casefold():
            self.nom_desada = ""
        self._posa_nom()
        return True

    def demana_nom_consulta(self, proposta: str) -> str | None:
        return demana_nom(self, _("Desa la consulta"), _("Nom de la consulta:"), proposta, self.desades())

    def pregunta_sobreescriu_consulta(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Desa la consulta"),
                                    _("Ja hi ha una consulta «{}». Vols substituir-la?").format(nom)) \
            == QMessageBox.StandardButton.Yes

    def pregunta_suprimeix_consulta(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Suprimeix la consulta"),
                                    _("Vols suprimir la consulta desada «{}»?").format(nom)) \
            == QMessageBox.StandardButton.Yes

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
