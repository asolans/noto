"""Finestra principal: arbre del projecte, editor i barra d'estat."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QByteArray, QFileSystemWatcher, Qt, QTimer
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import corrector as corr
from ..nucli import sincronitzacio, versions
from ..nucli.document import Document
from ..nucli.escenes import analitza
from ..nucli.fitxer import ConflicteExtern
from ..nucli.fitxer import codifica as fitxer_codifica
from ..nucli.projecte import Capitol, CopiaEnConflicte, Element, NoEsProjecte, Projecte
from ..nucli.recuperacio import Pendent, Recuperacio
from .cerca import BarraCerca
from .config import carpeta_dades, config
from .editor import Editor
from .paleta import Entrada, Paleta
from .preferencies import DialegPreferencies, Preferencies, tecles

ROL_ELEMENT = Qt.ItemDataRole.UserRole
ROL_ESCENA = Qt.ItemDataRole.UserRole + 1
ROL_CONFLICTES = Qt.ItemDataRole.UserRole + 2

ESPERA_RECOMPTE_MS = 300
# En documents grans, el recompte espera més, perquè es faci quan l'usuari
# s'atura i no mentre escriu (P8): 300 ms més 1,5 s per MB.
ESPERA_RECOMPTE_PER_MB_MS = 1500
# Un programa extern pot escriure un fitxer en diversos passos: s'espera que acabi.
ESPERA_CANVI_EXTERN_MS = 250

# El diari (.fabula/diari.csv) s'apunta poc després de desar, no a cada desat automàtic.
ESPERA_DIARI_MS = 30_000

# Mentre hi ha canvis sense desar, se'n guarda una còpia de recuperació com a molt
# cada tants mil·lisegons, encara que no es pari d'escriure (P4).
ESPERA_RECUPERACIO_MS = 5000

CONSERVA, CARREGA, DESPRES = "conserva", "carrega", "despres"


class FinestraPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.projecte: Projecte | None = None
        self.element: Element | None = None
        self._diccionaris: dict[str, corr.Diccionari | None] = {}
        self._paraules_projecte: set[str] = set()
        self._permet_tancat = False
        self._avisat_conflicte = False
        self._resolent = False
        self._tancada = False
        self._items: dict[int, QTreeWidgetItem] = {}

        self.arbre = QTreeWidget()
        self.arbre.setHeaderLabels([_("Projecte"), _("Paraules")])
        self.arbre.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.arbre.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.arbre.header().setStretchLastSection(False)
        self.arbre.itemActivated.connect(self._item_activat)
        self.arbre.itemClicked.connect(self._item_activat)

        self.editor = Editor()
        self.editor.textChanged.connect(self._text_canviat)
        self.editor.escriptura_bloquejada.connect(self._demana_editar_tancat)
        self.editor.afegeix_al_diccionari.connect(self._afegeix_al_diccionari)

        self.barra_cerca = BarraCerca(self.editor)
        self.barra_cerca.missatge.connect(lambda m: self.statusBar().showMessage(m, 3000))
        zona_editor = QWidget()
        capsa = QVBoxLayout(zona_editor)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        capsa.addWidget(self.editor, 1)
        capsa.addWidget(self.barra_cerca)

        self.divisor = QSplitter()
        self.divisor.addWidget(self.arbre)
        self.divisor.addWidget(zona_editor)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([280, 900])
        self.setCentralWidget(self.divisor)

        self.l_paraules = QLabel()
        self.l_paraules.setMinimumWidth(self.fontMetrics().horizontalAdvance("000.000 paraules") + 16)
        self.l_paraules.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.l_estat = QLabel()
        self.l_idioma = QLabel()
        self.l_avui = QLabel()
        self.l_avui.setToolTip(_("Paraules escrites avui al manuscrit, com al diari de Fàbula"))
        self.statusBar().addPermanentWidget(self.l_avui)
        self.statusBar().addPermanentWidget(self.l_idioma)
        self.statusBar().addPermanentWidget(self.l_estat)
        self.statusBar().addPermanentWidget(self.l_paraules)

        self._t_recompte = QTimer(self, singleShot=True, interval=ESPERA_RECOMPTE_MS)
        self._t_recompte.timeout.connect(self._recompta)
        self._t_autodesat = QTimer(self, singleShot=True)
        self._t_autodesat.timeout.connect(lambda: self.desa(autodesat=True))
        self._t_diari = QTimer(self, singleShot=True, interval=ESPERA_DIARI_MS)
        self._t_diari.timeout.connect(self.apunta_diari)
        self._total_en_obrir = 0
        self.recuperacio = Recuperacio(carpeta_dades() / "recuperacio")
        self._t_recuperacio = QTimer(self, singleShot=True, interval=ESPERA_RECUPERACIO_MS)
        self._t_recuperacio.timeout.connect(self.guarda_recuperacio)
        self._inici_avui: tuple[str, int] | None = None

        # P3: el fitxer obert es vigila, i també es comprova en tornar a la finestra.
        self._vigilant = QFileSystemWatcher(self)
        self._vigilant.fileChanged.connect(lambda _c: self._t_extern.start())
        self._vigilant.directoryChanged.connect(lambda _c: self._t_extern.start())
        self._t_extern = QTimer(self, singleShot=True, interval=ESPERA_CANVI_EXTERN_MS)
        self._t_extern.timeout.connect(self.comprova_canvis_externs)
        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(
                lambda estat: estat == Qt.ApplicationState.ApplicationActive and self._t_extern.start()
            )

        self._accions()
        self.prefs = Preferencies.llegeix()
        self.aplica_preferencies()
        self.editor.font_canviada.connect(self._font_canviada)
        self._actualitza_titol()
        self.resize(1200, 800)
        cfg = config()
        geometria = cfg.value("finestra/geometria")
        if isinstance(geometria, QByteArray):
            self.restoreGeometry(geometria)
        darrer = cfg.value("projecte/darrer")
        if darrer and Path(str(darrer)).is_dir():
            QTimer.singleShot(0, lambda: self.projecte is None and self.obre_projecte(Path(str(darrer))))

    # ------------------------------------------------------------ accions

    def _accions(self) -> None:
        """Totes les accions, amb un identificador estable per a les dreceres (P9)."""
        self.accions: dict[str, QAction] = {}

        def tecles(*dreceres) -> list[QKeySequence]:
            """Les dreceres, sense repeticions: una drecera repetida és ambigua i no fa res."""
            llista = []
            for d in dreceres:
                llista += QKeySequence.keyBindings(d) if isinstance(d, QKeySequence.StandardKey) else [QKeySequence(d)]
            return list({d.toString(): d for d in llista if not d.isEmpty()}.values())

        def accio(id_, text, dreceres, fn, menu, checkable=False):
            a = QAction(text, self, checkable=checkable)
            a.setObjectName(id_)
            a.setShortcuts(tecles(*dreceres))
            a.triggered.connect(fn)
            menu.addAction(a)
            self.addAction(a)  # també funciona amb el menú amagat
            self.accions[id_] = a
            return a

        S = QKeySequence.StandardKey
        fitxer = self.menuBar().addMenu(_("&Fitxer"))
        accio("obre_projecte", _("&Obre un projecte…"), [S.Open], self._dialeg_obre, fitxer)
        accio("desa", _("&Desa"), [S.Save], lambda: self.desa(), fitxer)
        fitxer.addSeparator()
        self.a_retira_conflicte = accio(
            "retira_conflicte", _("&Retira la còpia en conflicte a la paperera…"), [], self.retira_conflicte, fitxer
        )
        self.a_retira_conflicte.setEnabled(False)
        fitxer.addSeparator()
        accio("surt", _("&Surt"), [S.Quit], self.close, fitxer)

        edita = self.menuBar().addMenu(_("&Edita"))
        self.a_tancat = accio("edita_tancat", _("Permet editar el capítol tancat…"), [], self._demana_editar_tancat, edita)
        edita.addSeparator()
        accio("cerca", _("&Cerca…"), [S.Find], lambda: self.barra_cerca.mostra(), edita)
        accio("substitueix", _("&Substitueix…"), [S.Replace], lambda: self.barra_cerca.mostra(substitueix=True), edita)
        accio("cerca_seguent", _("Cerca la se&güent"), [S.FindNext], lambda: self.barra_cerca.seguent(), edita)
        accio("cerca_anterior", _("Cerca l'&anterior"), [S.FindPrevious],
              lambda: self.barra_cerca.seguent(enrere=True), edita)
        edita.addSeparator()
        self.a_tipografia = accio(
            "tipografia", _("&Tipografia automàtica (« » — … ’)"), [],
            lambda v: self._canvia_preferencia("tipografia", v), edita, checkable=True,
        )
        edita.addSeparator()
        accio("preferencies", _("&Preferències…"), ["Ctrl+,"], self._dialeg_preferencies, edita)

        vista = self.menuBar().addMenu(_("&Visualitza"))
        accio("paleta", _("&Paleta d'ordres…"), ["Ctrl+Shift+P"], lambda: self.mostra_paleta(), vista)
        accio("ves_a", _("&Ves a un document…"), ["Ctrl+P"], lambda: self.mostra_paleta(documents=True), vista)
        vista.addSeparator()
        self.a_concentracio = accio(
            "concentracio", _("Mode &concentració"), ["F11"], self._concentracio, vista, checkable=True
        )
        self.a_corrector = accio(
            "corrector", _("Corrector &ortogràfic"), ["F7"],
            lambda v: self._canvia_preferencia("corrector", v), vista, checkable=True,
        )
        vista.addSeparator()
        self.a_maquina = accio(
            "maquina_escriure", _("Mode &màquina d'escriure"), ["Ctrl+Shift+M"],
            lambda v: self._canvia_preferencia("maquina_escriure", v), vista, checkable=True,
        )
        self.a_enfocament = accio(
            "enfocament", _("Mode &enfocament"), ["Ctrl+Shift+E"],
            lambda v: self._canvia_preferencia("enfocament", v), vista, checkable=True,
        )
        vista.addSeparator()
        # Ctrl++ (teclat català: la tecla «+»), Ctrl+= (teclats on «+» va amb majúscules)
        # i la del sistema.
        accio("amplia_lletra", _("&Amplia la lletra"), [S.ZoomIn, "Ctrl++", "Ctrl+=", "Ctrl+Shift+="],
              lambda: self.editor.canvia_mida(1), vista)
        accio("redueix_lletra", _("&Redueix la lletra"), [S.ZoomOut], lambda: self.editor.canvia_mida(-1), vista)
        accio("mida_original", _("Mida &original"), ["Ctrl+0"], self.editor.restableix_mida, vista)

        # Les de fàbrica, per tornar-hi i per saber què ha canviat l'usuari.
        self.dreceres_defecte = {
            id_: [d.toString(QKeySequence.SequenceFormat.PortableText) for d in a.shortcuts()]
            for id_, a in self.accions.items()
        }

        sortir = QAction(self)
        sortir.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        sortir.triggered.connect(self._escapa)
        self.addAction(sortir)

    # ------------------------------------------------------------ paleta

    def _entrades_accions(self) -> list[Entrada]:
        entrades = []
        for menu in self.menuBar().actions():
            nom_menu = menu.text().replace("&", "")
            for a in menu.menu().actions():
                if a.isSeparator() or not a.isEnabled() or not a.objectName():
                    continue
                titol = a.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
                if a.isCheckable():
                    titol += "  ✓" if a.isChecked() else ""
                tecla = a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
                entrades.append(Entrada(titol, " · ".join(x for x in (tecla, nom_menu) if x), a.trigger))
        return entrades

    def _entrades_documents(self) -> list[Entrada]:
        if self.projecte is None:
            return []
        entrades = []
        for c in self.projecte.capitols:
            entrades.append(Entrada(c.titol, _("Manuscrit"), lambda c=c: self._ves_a(c), [c.cami.stem, *c.alies]))
            for i, e in enumerate(c.escenes):
                entrades.append(Entrada(e.titol, _("escena de {}").format(c.titol), lambda c=c, i=i: self._ves_a(c, i)))
        for grup, fitxes in self.projecte.grups.items():
            for f in fitxes:
                entrades.append(Entrada(f.titol, grup, lambda f=f: self._ves_a(f), [f.cami.stem, *f.alies]))
        return entrades

    def _ves_a(self, element: Element, escena: int | None = None) -> None:
        if element is not self.element and not self.obre_element(element):
            return
        if escena is not None:
            self._ves_a_escena(escena)
        self.editor.setFocus()

    def mostra_paleta(self, documents: bool = False) -> Paleta:
        """Ctrl+Maj+P: accions i documents. Ctrl+P: només documents."""
        if documents:
            entrades, guia = self._entrades_documents(), _("Capítol, escena o fitxa…")
        else:
            entrades, guia = self._entrades_accions() + self._entrades_documents(), _("Acció o document…")
        paleta = Paleta(entrades, guia, self)
        paleta.open()
        return paleta

    # ------------------------------------------------------------ preferències

    def aplica_preferencies(self) -> None:
        """Porta les preferències a l'editor, als menús i als temporitzadors."""
        p = self.prefs
        font = QFont(self.editor.font_per_defecte)
        if p.font_familia:
            font.setFamily(p.font_familia)
        if p.font_mida:
            font.setPointSize(p.font_mida)
        self.editor.blockSignals(True)  # no cal tornar a desar la font
        self.editor.posa_font(font)
        self.editor.blockSignals(False)
        self.editor.posa_columna(p.columna)
        self.editor.posa_espai_paragrafs(p.espai_paragrafs)
        self.editor.tipografia = p.tipografia
        self.editor.posa_maquina_escriure(p.maquina_escriure)
        self.editor.posa_enfocament(p.enfocament)
        for accio_, valor in (
            (self.a_tipografia, p.tipografia),
            (self.a_corrector, p.corrector),
            (self.a_maquina, p.maquina_escriure),
            (self.a_enfocament, p.enfocament),
        ):
            accio_.blockSignals(True)
            accio_.setChecked(valor)
            accio_.blockSignals(False)
        self._t_autodesat.setInterval(p.autodesat_s * 1000)
        for id_, a in self.accions.items():
            propi = p.dreceres.get(id_)
            a.setShortcuts(tecles(propi) if propi is not None else [QKeySequence(d) for d in self.dreceres_defecte[id_]])
        self.editor.posa_corrector(self._corrector())

    def _canvia_preferencia(self, nom: str, valor) -> None:
        setattr(self.prefs, nom, valor)
        self.prefs.desa()
        self.aplica_preferencies()

    def _vista_previa(self, prefs: Preferencies) -> None:
        """Mostra a l'editor la lletra i els espais del diàleg, sense desar res."""
        desades = self.prefs
        self.prefs = prefs
        self.editor.blockSignals(True)  # que la vista prèvia no desi la font
        try:
            self.aplica_preferencies()
        finally:
            self.editor.blockSignals(False)
            self.prefs = desades

    def _dialeg_preferencies(self) -> None:
        accions = [(id_, a.text().replace("&&", "\0").replace("&", "").replace("\0", "&"), self.dreceres_defecte[id_])
                   for id_, a in self.accions.items()]
        dialeg = DialegPreferencies(self.prefs, self.editor.font_per_defecte, self, self._vista_previa, accions)
        if dialeg.exec() != QDialog.DialogCode.Accepted:
            self.aplica_preferencies()  # cancel·lat: es torna al que hi havia
        else:
            idioma_abans = self.prefs.idioma
            self.prefs = dialeg.valors()
            self.prefs.desa()
            if self.prefs.idioma != idioma_abans:
                self._diccionaris.clear()
            self.aplica_preferencies()

    def _font_canviada(self) -> None:
        """Ctrl++ / Ctrl+- / Ctrl+0: es recorda la mida."""
        font = self.editor.font()
        per_defecte = self.editor.font_per_defecte
        self.prefs.font_familia = "" if font.family() == per_defecte.family() else font.family()
        self.prefs.font_mida = 0 if font.pointSize() == per_defecte.pointSize() else font.pointSize()
        self.prefs.desa()
        self.statusBar().showMessage(_("{} · {} pt").format(font.family(), font.pointSize()), 2000)

    def _dialeg_obre(self) -> None:
        carpeta = QFileDialog.getExistingDirectory(self, _("Obre un projecte"))
        if carpeta:
            self.obre_projecte(Path(carpeta))

    def _escapa(self) -> None:
        """Esc tanca la barra de cerca i, si no n'hi ha, surt del mode concentració."""
        if self.barra_cerca.oberta:
            self.barra_cerca.amaga()
        elif self.a_concentracio.isChecked():
            self.a_concentracio.trigger()

    def _concentracio(self, actiu: bool) -> None:
        self.arbre.setVisible(not actiu)
        self.statusBar().setVisible(not actiu)
        self.menuBar().setVisible(not actiu)
        if actiu:
            self.showFullScreen()
        else:
            self.showNormal()
        self.editor.setFocus()

    # ------------------------------------------------------------ projecte

    def obre_projecte(self, arrel: Path) -> bool:
        if not self.desa():
            return False
        self.apunta_diari()
        try:
            projecte = Projecte.obre(arrel)
        except NoEsProjecte:
            QMessageBox.warning(
                self, _("Obre un projecte"),
                _("{} no és un projecte Fàbula: no hi ha cap projecte.md.").format(arrel),
            )
            return False
        self.projecte = projecte
        self.element = None
        self._total_en_obrir = projecte.paraules
        self._inici_avui = None
        self._diccionaris.clear()
        noms = [e.titol for e in projecte.elements()] + [a for e in projecte.elements() for a in e.alies]
        self._paraules_projecte = corr.paraules_de_noms(noms)
        try:
            self._paraules_projecte |= set(corr.DiccionariPersonal(projecte.arrel).paraules())
        except (OSError, UnicodeDecodeError):
            pass
        config().setValue("projecte/darrer", str(arrel))
        self._omple_arbre()
        if projecte.errors:
            QMessageBox.warning(
                self, _("Fitxers que no s'han pogut llegir"),
                "\n".join(f"{e.relatiu}: {e.missatge}" for e in projecte.errors),
            )
        self._avisa_conflictes()
        QTimer.singleShot(0, self.ofereix_recuperacio)  # quan la finestra ja es veu
        primer = projecte.capitols[0] if projecte.capitols else (projecte.fitxes or [None])[0]
        if primer is not None:
            self.obre_element(primer)
        else:
            self.editor.posa_text("")
            self._actualitza_titol()
        return True

    def _omple_arbre(self) -> None:
        self.arbre.clear()
        self._items.clear()
        p = self.projecte
        manuscrit = QTreeWidgetItem([_("Manuscrit"), str(p.paraules)])
        self.arbre.addTopLevelItem(manuscrit)
        for c in p.capitols:
            item = QTreeWidgetItem(manuscrit)
            item.setData(0, ROL_ELEMENT, c)
            self._items[id(c)] = item
            self._omple_capitol(item, c)
        manuscrit.setExpanded(True)
        for grup, fitxes in p.grups.items():
            g = QTreeWidgetItem([grup, ""])
            self.arbre.addTopLevelItem(g)
            for f in fitxes:
                item = QTreeWidgetItem(g, [f.titol, ""])
                item.setData(0, ROL_ELEMENT, f)
                item.setToolTip(0, f.relatiu)
                self._items[id(f)] = item

        self._omple_conflictes()

    def _omple_conflictes(self) -> None:
        """El grup de les còpies en conflicte, al final de l'arbre i només si n'hi ha."""
        for i in reversed(range(self.arbre.topLevelItemCount())):
            if self.arbre.topLevelItem(i).data(0, ROL_CONFLICTES):
                self.arbre.takeTopLevelItem(i)
        if not self.projecte.conflictes:
            return
        g = QTreeWidgetItem([_("⚠ Còpies en conflicte"), str(len(self.projecte.conflictes))])
        g.setData(0, ROL_CONFLICTES, True)
        g.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        self.arbre.addTopLevelItem(g)
        for c in self.projecte.conflictes:
            item = QTreeWidgetItem(g, [c.cami.name, ""])
            item.setData(0, ROL_ELEMENT, c)
            item.setToolTip(0, _("Còpia de {}, feta per una eina de sincronització").format(c.relatiu_original))
            self._items[id(c)] = item
        g.setExpanded(True)

    def _avisa_conflictes(self) -> None:
        p = self.projecte
        git = p.amb_marques_de_git()
        if not p.conflictes and not git:
            return
        linies = []
        if p.conflictes:
            linies.append(_(
                "Una eina de sincronització ha deixat còpies en conflicte. Són al final de l'arbre, "
                "només de lectura: compara-les amb l'original, copia'n el que calgui i retira-les a la paperera."
            ))
            linies += [f"  • {c.relatiu}" for c in p.conflictes]
        if git:
            linies.append(_("Aquests fitxers tenen marques de conflicte de git (<<<<<<< ======= >>>>>>>):"))
            linies += [f"  • {e.relatiu}" for e in git]
        QMessageBox.warning(self, _("Conflictes de sincronització"), "\n".join(linies))

    def _busca_conflictes_nous(self, element: Element) -> None:
        """Si al costat del fitxer obert ha aparegut una còpia en conflicte, s'afegeix (P11)."""
        if self.projecte is None or isinstance(element, CopiaEnConflicte):
            return
        coneguts = {c.cami for c in self.projecte.conflictes}
        nous = []
        try:
            germans = list(element.cami.parent.iterdir())
        except OSError:
            return
        for cami in germans:
            if cami not in coneguts and sincronitzacio.original_de(cami.name) == element.cami.name:
                try:
                    nous.append(CopiaEnConflicte.llegeix(cami, self.projecte.arrel, element.grup))
                except (OSError, UnicodeDecodeError):
                    continue
        if nous:
            self.projecte.conflictes += nous
            self._omple_conflictes()
            self.statusBar().showMessage(
                _("Ha aparegut una còpia en conflicte de {}: {}").format(element.relatiu, nous[0].cami.name), 10000
            )

    def retira_conflicte(self) -> bool:
        """Mou a la paperera la còpia en conflicte oberta i obre l'original."""
        copia = self.element
        if not isinstance(copia, CopiaEnConflicte):
            return False
        resposta = QMessageBox.question(
            self, _("Retira la còpia en conflicte"),
            _("Es mourà «{}» a .paperera/. Ja n'has passat a «{}» el que calia?").format(
                copia.relatiu, copia.relatiu_original
            ),
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return False
        try:
            desti = self.projecte.retira_conflicte(copia)
        except OSError as e:
            QMessageBox.warning(self, _("No s'ha pogut retirar"), str(e))
            return False
        self._items.pop(id(copia), None)
        self._omple_conflictes()
        self.element = None
        original = next((e for e in self.projecte.elements() if e.relatiu == copia.relatiu_original), None)
        seguent = original or (self.projecte.capitols or self.projecte.fitxes or [None])[0]
        if seguent is not None:
            self.obre_element(seguent)
        self.statusBar().showMessage(
            _("Retirada a {}").format(desti.relative_to(self.projecte.arrel).as_posix()), 8000
        )
        return True

    def _omple_capitol(
        self, item: QTreeWidgetItem, c: Capitol, recompte: tuple[int, list[int]] | None = None
    ) -> None:
        total, per_escena = recompte or c.recompte()
        item.setText(0, c.titol + (" 🔒" if c.tancat else ""))
        item.setText(1, str(total))
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        consell = c.relatiu + (f"\n{_('estat')}: {c.estat}" if c.estat else "")
        item.setToolTip(0, consell)
        expandit = item.isExpanded()
        item.takeChildren()
        for i, (e, n) in enumerate(zip(c.escenes, per_escena)):
            fill = QTreeWidgetItem(item, [e.titol, str(n)])
            fill.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
            fill.setData(0, ROL_ELEMENT, c)
            fill.setData(0, ROL_ESCENA, i)
        item.setExpanded(expandit)

    def _item_activat(self, item: QTreeWidgetItem) -> None:
        element = item.data(0, ROL_ELEMENT)
        if element is None:
            return
        if element is not self.element and not self.obre_element(element):
            return
        escena = item.data(0, ROL_ESCENA)
        if escena is not None:
            self._ves_a_escena(escena)
        self.editor.setFocus()

    def _ves_a_escena(self, index: int) -> None:
        text = self.editor.text_cru()
        doc = Document.de_text(text)
        escenes = analitza(doc.cos).escenes
        if index >= len(escenes):
            return
        pos = doc.desplacament + escenes[index].inici
        cursor = self.editor.textCursor()
        cursor.setPosition(pos)
        self.editor.setTextCursor(cursor)
        self.editor.verticalScrollBar().setValue(cursor.blockNumber())

    # ------------------------------------------------------------ document

    def obre_element(self, element: Element) -> bool:
        if not self.desa():
            return False
        if not element.modificat and element.ha_canviat_al_disc():
            try:
                element.recarrega()
            except (OSError, UnicodeDecodeError) as e:
                QMessageBox.warning(self, _("No s'ha pogut obrir"), f"{element.relatiu}: {e}")
                return False
        self.element = element
        self._permet_tancat = False
        self._avisat_conflicte = False
        self._vigila(element)
        self._busca_conflictes_nous(element)
        self.editor.ressaltador.corrector = self._corrector()  # abans del text: un sol ressaltat
        self._mostra_text()
        item = self._items.get(id(element))
        if item is not None:
            self.arbre.setCurrentItem(item)
        self._recompta()
        self._actualitza_titol()
        return True

    def _mostra_text(self, conserva_posicio: bool = False) -> None:
        """Posa a l'editor el text de l'element obert."""
        cursor, desplacament = self.editor.textCursor().position(), self.editor.verticalScrollBar().value()
        text = self.element.document.text()
        if self.element.document.salt == "\r\n":
            text = text.replace("\r\n", "\n")
        self.editor.blockSignals(True)
        self.editor.posa_text(text)
        self.editor.blockSignals(False)
        if conserva_posicio:
            c = self.editor.textCursor()
            c.setPosition(min(cursor, len(text)))
            self.editor.setTextCursor(c)
            self.editor.verticalScrollBar().setValue(desplacament)
        self.editor.setReadOnly(self._es_tancat() or self.element.nomes_lectura)
        self.a_tancat.setEnabled(self._es_tancat())
        self.a_retira_conflicte.setEnabled(isinstance(self.element, CopiaEnConflicte))

    # ------------------------------------------------------------ canvis externs

    def _vigila(self, element: Element) -> None:
        """Vigila el fitxer i la seva carpeta: qui desa de manera atòmica hi posa un fitxer nou."""
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        camins = [str(element.cami.parent)] + ([str(element.cami)] if element.cami.exists() else [])
        self._vigilant.addPaths(camins)

    def comprova_canvis_externs(self) -> None:
        """Si el fitxer obert ha canviat al disc, el recarrega o deixa triar (P3)."""
        e = self.element
        if e is None or self._resolent or self._tancada:
            return
        if e.cami.exists() and str(e.cami) not in self._vigilant.files():
            self._vigilant.addPath(str(e.cami))  # un rename el treu de la llista
        self._busca_conflictes_nous(e)
        if not e.ha_canviat_al_disc():
            return
        if isinstance(e, CopiaEnConflicte) and not e.cami.exists():
            # Algú altre ja l'ha resolta: es treu de l'arbre i prou.
            self.projecte.conflictes.remove(e)
            self._items.pop(id(e), None)
            self._omple_conflictes()
            self.statusBar().showMessage(_("{} ja no és al disc.").format(e.relatiu), 6000)
            return
        if not self.editor.document().isModified() and not e.modificat and e.cami.exists():
            if self._recarrega():
                self.statusBar().showMessage(
                    _("{} ha canviat al disc i s'ha tornat a carregar.").format(e.relatiu), 6000
                )
        elif not self._avisat_conflicte:
            self._resol_conflicte()

    def _recarrega(self) -> bool:
        """Torna a llegir el fitxer obert; els canvis sense desar van a .versions/."""
        if self.editor.document().isModified():
            self._sincronitza_model()
        try:
            guardats = self.element.recarrega()
        except (OSError, UnicodeDecodeError) as e:
            QMessageBox.warning(self, _("No s'ha pogut tornar a carregar"), f"{self.element.relatiu}: {e}")
            return False
        self._avisat_conflicte = False
        self._t_recuperacio.stop()
        self.recuperacio.esborra(self.projecte.arrel, self.element.relatiu)
        self._mostra_text(conserva_posicio=True)
        self._recompta()
        self._actualitza_titol()
        if guardats is not None:
            self.statusBar().showMessage(
                _("S'ha carregat la versió del disc. Els teus canvis són a {}").format(
                    guardats.relative_to(self.element.arrel).as_posix()
                ), 10000,
            )
        return True

    def _resol_conflicte(self) -> bool:
        """Pregunta què cal fer amb el fitxer canviat al disc. Torna True si queda desat."""
        self._resolent = True
        try:
            tria = self.pregunta_conflicte(not self.element.cami.exists())
        finally:
            self._resolent = False
        if tria == CARREGA:
            self._recarrega()
            return True
        if tria == CONSERVA:
            return self.desa(sobreescriu=True)
        self._avisat_conflicte = True
        self.statusBar().showMessage(
            _("Desat automàtic aturat: el fitxer ha canviat al disc. Ctrl+S per decidir-ho."), 10000
        )
        return False

    def pregunta_conflicte(self, desaparegut: bool) -> str:
        """El diàleg del conflicte. Torna CONSERVA, CARREGA o DESPRES."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Warning)
        caixa.setWindowTitle(_("El fitxer ha canviat al disc"))
        if desaparegut:
            caixa.setText(_("«{}» ja no és al disc.").format(self.element.relatiu))
            caixa.setInformativeText(_("Un altre programa l'ha mogut o esborrat. El teu text continua a l'editor."))
            conserva = caixa.addButton(_("&Torna'l a desar"), QMessageBox.ButtonRole.AcceptRole)
            carrega = None
        else:
            caixa.setText(_("Un altre programa ha modificat «{}».").format(self.element.relatiu))
            caixa.setInformativeText(_(
                "No es perd res: la versió que no triïs es desa a .versions/."
            ))
            conserva = caixa.addButton(_("&Conserva els meus canvis"), QMessageBox.ButtonRole.AcceptRole)
            carrega = caixa.addButton(_("C&arrega la del disc"), QMessageBox.ButtonRole.DestructiveRole)
        despres = caixa.addButton(_("&Decideix-ho més tard"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(despres)
        caixa.exec()
        boto = caixa.clickedButton()
        return CONSERVA if boto is conserva else CARREGA if carrega is not None and boto is carrega else DESPRES

    # ------------------------------------------------------------ corrector

    def _idioma(self) -> str:
        propi = self.element.capcalera.text_de("idioma") if self.element else None
        return (propi or (self.projecte.idioma if self.projecte else None) or self.prefs.idioma).strip()

    def _corrector(self) -> corr.Diccionari | None:
        if self.element is None or not self.prefs.corrector:
            self.l_idioma.clear()
            return None
        idioma = self._idioma()
        if idioma not in self._diccionaris:
            try:
                d = corr.Diccionari.per_idioma(idioma)
                for paraula in self._paraules_projecte:
                    d.afegeix(paraula)
            except corr.CorrectorNoDisponible as e:
                d = None
                self.statusBar().showMessage(_("Corrector no disponible: {}").format(e), 8000)
            self._diccionaris[idioma] = d
        d = self._diccionaris[idioma]
        self.l_idioma.setText(idioma if d else f"{idioma} ✗")
        return d

    def _afegeix_al_diccionari(self, paraula: str) -> None:
        if self.projecte is None:
            return
        try:
            corr.DiccionariPersonal(self.projecte.arrel).afegeix(paraula)
        except (OSError, ConflicteExtern) as e:
            QMessageBox.warning(self, _("No s'ha pogut afegir la paraula"), str(e))
            return
        self._paraules_projecte.add(paraula)
        for d in self._diccionaris.values():
            if d is not None:
                d.afegeix(paraula)
        self.editor.ressaltador.rehighlight()

    def _es_tancat(self) -> bool:
        return isinstance(self.element, Capitol) and self.element.tancat and not self._permet_tancat

    def _demana_editar_tancat(self) -> None:
        if self.element is not None and self.element.nomes_lectura:
            self.statusBar().showMessage(
                _("És una còpia en conflicte: no s'hi escriu. Passa'n el que calgui a {}.").format(
                    self.element.relatiu_original
                ), 6000,
            )
            return
        if not self._es_tancat():
            return
        resposta = QMessageBox.question(
            self, _("Capítol tancat"),
            _("«{}» està tancat (tancat: si). Vols editar-lo igualment?").format(self.element.titol),
        )
        if resposta == QMessageBox.StandardButton.Yes:
            self._permet_tancat = True
            self.editor.setReadOnly(False)
            self.a_tancat.setEnabled(False)
            self._actualitza_titol()

    def _sincronitza_model(self) -> None:
        """Passa el text de l'editor al model, amb el salt de línia del fitxer."""
        text = self.editor.text_cru()
        if self.element.document.salt == "\r\n":
            text = text.replace("\n", "\r\n")
        self.element.document = Document.de_text(text)

    def _text_canviat(self) -> None:
        if self.element is None or not self.editor.document().isModified():
            return
        mida_mb = self.editor.document().characterCount() / 1_000_000
        self._t_recompte.start(ESPERA_RECOMPTE_MS + int(ESPERA_RECOMPTE_PER_MB_MS * mida_mb))
        self._t_autodesat.start()
        if not self._t_recuperacio.isActive():  # no es reinicia: compta des del primer canvi
            self._t_recuperacio.start()
        self._actualitza_titol()

    def _recompta(self) -> None:
        if self.element is None:
            self.l_paraules.clear()
            return
        if self.editor.document().isModified():
            self._sincronitza_model()
        if isinstance(self.element, Capitol):
            recompte = self.element.recompte()
            n = recompte[0]
        else:
            n = self.element.paraules
        self.l_paraules.setText(ngettext("{} paraula", "{} paraules", n).format(n))
        self._actualitza_avui()
        item = self._items.get(id(self.element))
        if isinstance(self.element, Capitol) and item is not None:
            self._omple_capitol(item, self.element, recompte)
            manuscrit = item.parent()
            manuscrit.setText(1, str(sum(int(manuscrit.child(i).text(1)) for i in range(manuscrit.childCount()))))
        elif item is not None and not self.element.nomes_lectura:
            item.setText(0, self.element.titol)

    # ------------------------------------------------------------ recuperació

    def guarda_recuperacio(self) -> None:
        """Una còpia dels canvis que encara no són al disc, per si Noto es tanca malament."""
        e = self.element
        if e is None or self.projecte is None or not self.editor.document().isModified():
            return
        text = self.editor.text_cru()
        if e.document.salt == "\r\n":
            text = text.replace("\n", "\r\n")
        try:
            self.recuperacio.desa(self.projecte.arrel, e.relatiu, text, e.empremta.resum)
        except (OSError, ConflicteExtern) as err:
            self.statusBar().showMessage(_("No s'ha pogut guardar la còpia de recuperació: {}").format(err), 8000)

    def ofereix_recuperacio(self) -> None:
        """Si l'última sessió no es va tancar bé, ofereix recuperar els canvis que no es van desar."""
        if self.projecte is None:
            return
        for pendent in self.recuperacio.pendents(self.projecte.arrel):
            element = next((x for x in self.projecte.elements() if x.relatiu == pendent.relatiu), None)
            if element is not None and element.document.text() == pendent.text:
                self.recuperacio.descarta(pendent)  # ja era al disc
                continue
            if element is None or self.pregunta_recuperacio(pendent, element) is False:
                # P4: el que es descarta, o el que ja no té fitxer, va a .versions/.
                try:
                    guardat = versions.desa(self.projecte.arrel, pendent.relatiu, pendent.text.encode("utf-8"))
                except OSError as err:
                    self.statusBar().showMessage(str(err), 8000)
                    continue
                self.recuperacio.descarta(pendent)
                self.statusBar().showMessage(
                    _("Els canvis no desats de {} són a {}").format(
                        pendent.relatiu, guardat.relative_to(self.projecte.arrel).as_posix()
                    ), 10000,
                )
                continue
            if element is not self.element and not self.obre_element(element):
                continue
            if isinstance(element, Capitol) and element.tancat:
                self._permet_tancat = True  # ja s'hi escrivia quan es va tancar malament
                self.editor.setReadOnly(False)
                self.a_tancat.setEnabled(False)
            text = pendent.text.replace("\r\n", "\n")
            cursor = self.editor.textCursor()
            cursor.select(cursor.SelectionType.Document)
            cursor.insertText(text)  # un sol pas de desfer: Ctrl+Z torna a la versió del disc
            self.recuperacio.descarta(pendent)
            self.guarda_recuperacio()
            self.statusBar().showMessage(_("S'han recuperat els canvis no desats de {}.").format(element.relatiu), 10000)

    def pregunta_recuperacio(self, pendent: Pendent, element: Element) -> bool:
        """Torna True per recuperar, False per descartar (a .versions/)."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Question)
        caixa.setWindowTitle(_("Recupera els canvis"))
        caixa.setText(_("Noto no es va tancar bé i «{}» tenia canvis sense desar ({}).").format(
            element.titol, pendent.moment.strftime("%d/%m/%Y %H:%M")
        ))
        avis = ""
        if pendent.resum_disc and pendent.resum_disc != element.empremta.resum:
            avis = _(" Des d'aleshores el fitxer ha canviat al disc; aquella versió també es guardarà a .versions/.")
        caixa.setInformativeText(_("Si no els recuperes, es guarden a .versions/.") + avis)
        recupera = caixa.addButton(_("&Recupera'ls"), QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton(_("&Guarda'ls a .versions/"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(recupera)
        caixa.exec()
        return caixa.clickedButton() is recupera

    # ------------------------------------------------------------ diari

    def _actualitza_avui(self) -> None:
        if self.projecte is None:
            self.l_avui.clear()
            return
        avui = date.today().isoformat()
        if self._inici_avui is None or self._inici_avui[0] != avui:
            try:
                inici = self.projecte.inici_del_dia(avui, self._total_en_obrir)
            except (OSError, UnicodeDecodeError):
                inici = self._total_en_obrir
            self._inici_avui = (avui, inici)
        n = self.projecte.paraules - self._inici_avui[1]
        self.l_avui.setText(_("avui: {:+d}").format(n) if n else _("avui: 0"))

    def apunta_diari(self) -> None:
        """Apunta el dia a .fabula/diari.csv (P5) si el manuscrit ha canviat."""
        self._t_diari.stop()
        if self.projecte is None:
            return
        try:
            self.projecte.apunta_diari(date.today().isoformat(), self._total_en_obrir)
        except (OSError, UnicodeDecodeError) as e:
            self.statusBar().showMessage(_("No s'ha pogut apuntar el diari: {}").format(e), 8000)

    def desa(self, autodesat: bool = False, sobreescriu: bool = False) -> bool:
        """Desa el document obert si ha canviat. Torna False si no s'ha pogut.

        Si el fitxer ha canviat al disc, es pregunta què cal fer; el desat
        automàtic no torna a preguntar fins que l'usuari desa amb Ctrl+S.
        """
        if self.element is None:
            return True
        if not self.editor.document().isModified() and not sobreescriu:
            return True
        if autodesat and self._avisat_conflicte:
            return False
        self._sincronitza_model()
        try:
            if isinstance(self.element, Capitol):
                self.element.desa(
                    permet_tancat=self._permet_tancat or not self.element.tancat, sobreescriu=sobreescriu
                )
            else:
                self.element.desa(sobreescriu=sobreescriu)
        except ConflicteExtern:
            if self._resolent:
                return False
            return self._resol_conflicte()
        except OSError as e:
            QMessageBox.critical(self, _("No s'ha pogut desar"), str(e))
            return False
        if sobreescriu:
            self._avisat_conflicte = False
            self._vigila(self.element)
        self.editor.document().setModified(False)
        self._t_recuperacio.stop()
        self.recuperacio.esborra(self.projecte.arrel, self.element.relatiu)
        self.projecte.invalida_index()
        if isinstance(self.element, Capitol) and not self._t_diari.isActive():
            self._t_diari.start()
        self._actualitza_titol()
        return True

    def _actualitza_titol(self) -> None:
        parts = ["Noto"]
        if self.projecte is not None:
            parts.insert(0, self.projecte.titol)
        if self.element is not None:
            parts.insert(0, self.element.titol + "[*]")
        self.setWindowTitle(" — ".join(parts))
        modificat = self.element is not None and self.editor.document().isModified()
        if self.element is not None:
            self.setWindowModified(modificat)
        if self.element is not None and self.element.nomes_lectura:
            self.l_estat.setText(_("⚠ còpia en conflicte"))
        elif self._es_tancat():
            self.l_estat.setText(_("🔒 tancat"))
        else:
            self.l_estat.setText(_("sense desar") if modificat else _("desat"))

    def closeEvent(self, event) -> None:
        desat = self.desa()
        if not desat:
            resposta = QMessageBox.question(
                self, _("Surt"),
                _("No s'ha pogut desar el document. Vols sortir igualment i perdre els canvis?"),
            )
            if resposta != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if desat:  # el diari compta el que és al disc, no el que es perd
            self.apunta_diari()
        elif self.element is not None and self.projecte is not None:
            # L'usuari surt sense desar: el text no es perd, va a .versions/ (P4).
            try:
                versions.desa(self.projecte.arrel, self.element.relatiu,
                              fitxer_codifica(self.element.document.text(), self.element.bom))
                self.recuperacio.esborra(self.projecte.arrel, self.element.relatiu)
            except OSError:
                pass  # es queda la còpia de recuperació
        self._t_recuperacio.stop()
        config().setValue("finestra/geometria", self.saveGeometry())
        self._tancada = True
        self._t_extern.stop()
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        event.accept()
