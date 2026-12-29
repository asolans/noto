"""El diàleg de Fitxer → Compila el manuscrit (`noto/nucli/compilacio.py`).

Les opcions triades es recorden a `[compilacio]` de `noto.ini` (P1); el
fitxer de sortida, per projecte no, perquè només és un camí. Els perfils (un nom per a
un joc d'opcions, §13) també hi són, a la clau `perfils`, i serveixen per a tots els
projectes.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QInputDialog,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import N_, _
from ..nucli import compilacio as comp
from ..nucli import etiquetes as et
from ..nucli.noms import slug
from .estil_panell import Casella, Desplegable, vesteix_dialeg
from .un_cop import executa

ESCENES = [
    (comp.ESCENES_SEPARADOR, N_("Una ratlla entre escenes (* * *)")),
    (comp.ESCENES_TITOLS, N_("El títol de cada escena")),
    (comp.ESCENES_RES, N_("Res: el text continua")),
]
PARAGRAFS = [
    (comp.PARAGRAFS_AUTO, N_("Automàtic, per a cada capítol")),
    (comp.PARAGRAFS_LINIA, N_("Cada línia és un paràgraf (com a l'editor)")),
    (comp.PARAGRAFS_MARKDOWN, N_("Una línia buida separa els paràgrafs (Markdown)")),
]
PDFS = [
    (comp.PDF_LLIBRE_15X23, N_("Llibre de 15 × 23 cm")),
    (comp.PDF_LLIBRE_14X21, N_("Llibre de 14 × 21 cm")),
    (comp.PDF_LLIBRE_A5, N_("Llibre en A5")),
    (comp.PDF_ENVIAR, N_("Manuscrit per enviar (A4, interlineat doble)")),
]
ETIQUETES = [
    (et.SIGNE, N_("Sense el signe #")),
    (et.CONSERVA, N_("Tal com són")),
    (et.TREU, N_("Fora")),
]


class DialegCompila(QDialog):
    """`capitols`: (títol, estat, triat) de cada capítol, en l'ordre del manuscrit; sense,
    no es mostra la llista i es compilen tots.

    Amb `document` (el títol del document de l'editor) és *Exporta el document*: un sol
    document, sense la llista, sense el títol de cada capítol ni el salt de pàgina; les
    escenes, només si `capitol`. El nom del fitxer és el del document."""

    def __init__(self, titol_projecte: str, carpeta: Path, cfg: QSettings, parent=None,
                 capitols: list[tuple[str, str, bool]] | None = None,
                 document: str | None = None, capitol: bool = True, coberta: Path | None = None):
        super().__init__(parent)
        self.document = document
        self._coberta = coberta
        self.titol = _("Exporta el document") if document is not None else _("Compila el manuscrit")
        self.setWindowTitle(self.titol)
        self.cfg = cfg
        self.te_pandoc = comp.pandoc() is not None

        self.c_format = Desplegable()
        for ext, nom in comp.FORMATS.items():
            self.c_format.addItem(f"{nom} (.{ext})", ext)
            if ext != "md" and not self.te_pandoc:
                self.c_format.model().item(self.c_format.count() - 1).setEnabled(False)
        self.c_escenes = Desplegable()
        for valor, text in ESCENES:
            self.c_escenes.addItem(_(text), valor)
        self.c_paragrafs = Desplegable()
        for valor, text in PARAGRAFS:
            self.c_paragrafs.addItem(_(text), valor)
        self.c_paragrafs.setToolTip(_(
            "Automàtic: si un capítol talla els paràgrafs en diverses línies, es llegeix com a "
            "Markdown; si no, cada línia és un paràgraf, com es veu a l'editor."
        ))
        self.c_etiquetes = Desplegable()
        for valor, text in ETIQUETES:
            self.c_etiquetes.addItem(_(text), valor)
        self.c_etiquetes.setToolTip(_(
            "Què es fa amb les #etiquetes del text: «va a #Delft» queda «va a Delft», tal com és "
            "o «va a». Una línia que només té etiquetes se'n va sencera."
        ))
        self.c_pdf = Desplegable()
        for valor, text in PDFS:
            self.c_pdf.addItem(_(text), valor)
        self.c_pdf.setToolTip(_(
            "L'aspecte del PDF. Llibre: portada, capítols en pàgina senar, titolets i folis. "
            "Manuscrit per enviar: el format que demanen editorials i concursos."
        ))
        # La coberta de l'EPUB del manuscrit: qualsevol imatge (la finestra la recorda per al projecte).
        self.e_coberta = QLineEdit()
        self.e_coberta.setReadOnly(True)
        self.e_coberta.setPlaceholderText(_("La del projecte (coberta.jpg) o una amb el títol"))
        self.b_tria_coberta = QPushButton(_("Tria…"))
        self.b_tria_coberta.clicked.connect(self.tria_coberta)
        self.b_treu_coberta = QPushButton(_("Treu"))
        self.b_treu_coberta.setToolTip(_("Sense imatge triada: la del projecte (coberta.jpg) o una amb el títol"))
        self.b_treu_coberta.clicked.connect(lambda: self.posa_coberta(None))
        fila_cob = QHBoxLayout()
        fila_cob.setContentsMargins(0, 0, 0, 0)
        fila_cob.addWidget(self.e_coberta, 1)
        fila_cob.addWidget(self.b_tria_coberta)
        fila_cob.addWidget(self.b_treu_coberta)
        self.w_coberta = QWidget()
        self.w_coberta.setLayout(fila_cob)
        self.posa_coberta(coberta)
        self.x_titols = Casella(_("Cada capítol comença amb el seu títol"))
        self.x_salt = Casella(_("Cada capítol comença en una pàgina &nova"))
        self.x_salt.setToolTip(_(
            "Un salt de pàgina abans de cada capítol (menys el primer): Word, OpenDocument, PDF, "
            "HTML i EPUB. En Markdown hi queden uns blocs que pandoc entén."
        ))
        self.x_marques = Casella(_("Conserva les &marques de revisió"))
        self.x_marques.setToolTip(_("Per revisar: {++…++}, {--…--}, {~~…~>…~~}, {==…==} i {>>…<<} hi queden "
                                    "tal com són, en lloc d'acceptar-les."))
        self.x_notes = Casella(_("Conserva les notes per &a mi (%% %%)"))
        self.x_notes.setToolTip(_("Per revisar: les notes %%…%% hi queden tal com són, en lloc de treure-les."))

        # Perfils: un nom per a un joc d'opcions, per a tots els projectes.
        self.perfils = comp.llegeix_perfils(cfg.value("compilacio/perfils", ""))
        self.c_perfil = Desplegable()
        self.l_modificat = QLabel()
        self.b_desa_perfil = QPushButton(_("Desa com a perfi&l…"))
        self.b_desa_perfil.clicked.connect(self.desa_perfil)
        self.b_suprimeix_perfil = QPushButton(_("S&uprimeix"))
        self.b_suprimeix_perfil.setToolTip(_("Esborra el perfil triat"))
        self.b_suprimeix_perfil.clicked.connect(self.suprimeix_perfil)
        fila_p = QHBoxLayout()
        fila_p.setContentsMargins(0, 0, 0, 0)
        fila_p.addWidget(self.c_perfil, 1)
        fila_p.addWidget(self.l_modificat)
        fila_p.addWidget(self.b_desa_perfil)
        fila_p.addWidget(self.b_suprimeix_perfil)
        w_perfil = QWidget()
        w_perfil.setLayout(fila_p)

        self.e_desti = QLineEdit()
        self.e_desti.setMinimumWidth(360)  # que el camí es llegeixi sencer
        b_tria = QPushButton(_("&Tria…"))
        b_tria.clicked.connect(self._tria)
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        fila.addWidget(self.e_desti, 1)
        fila.addWidget(b_tria)
        w_desti = QWidget()
        w_desti.setLayout(fila)

        form = QFormLayout()
        form.addRow(_("Pe&rfil:"), w_perfil)
        form.labelForField(w_perfil).setBuddy(self.c_perfil)
        form.addRow(_("&Format:"), self.c_format)
        form.addRow(_("&Escenes:"), self.c_escenes)
        form.addRow(_("&Paràgrafs:"), self.c_paragrafs)
        form.addRow(_("Eti&quetes:"), self.c_etiquetes)
        form.addRow(_("As&pecte del PDF:"), self.c_pdf)
        form.addRow(_("Co&berta:"), self.w_coberta)
        form.labelForField(self.w_coberta).setBuddy(self.b_tria_coberta)
        self._form = form
        form.addRow("", self.x_titols)
        form.addRow("", self.x_salt)
        form.addRow("", self.x_marques)
        form.addRow("", self.x_notes)
        form.addRow(_("&Desa a:"), w_desti)
        form.labelForField(w_desti).setBuddy(self.e_desti)  # Alt+D va al camp, no al contenidor

        # Quins capítols: tots marcats, si no es diu altra cosa.
        self.l_capitols = QListWidget()
        self.l_capitols.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for titol, estat, triat in capitols or []:
            item = QListWidgetItem(f"{titol}  ·  {estat}" if estat else titol)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if triat else Qt.CheckState.Unchecked)
            self.l_capitols.addItem(item)
        self.l_capitols.itemChanged.connect(self._actualitza_compila)
        self.e_capitols = QLabel()
        b_tots = QPushButton(_("Tots"))
        b_tots.clicked.connect(lambda: self.marca(True))
        b_cap = QPushButton(_("Cap"))
        b_cap.clicked.connect(lambda: self.marca(False))
        b_estat = QPushButton(_("Per e&stat…"))
        b_estat.setToolTip(_("Marca només els capítols amb els estats triats"))
        self._estats = sorted({e for _t, e, _x in capitols or [] if e})
        b_estat.setEnabled(bool(self._estats))
        b_estat.clicked.connect(self._menu_estats)
        self._b_estat = b_estat
        fila_c = QHBoxLayout()
        fila_c.setContentsMargins(0, 0, 0, 0)
        fila_c.addWidget(self.e_capitols, 1)
        for b in (b_tots, b_cap, b_estat):
            fila_c.addWidget(b)
        w_capitols = QWidget()
        capsa_c = QVBoxLayout(w_capitols)
        capsa_c.setContentsMargins(0, 0, 0, 0)
        capsa_c.addWidget(self.l_capitols)
        capsa_c.addLayout(fila_c)
        if capitols and document is None:
            form.addRow(_("Capít&ols:"), w_capitols)
            form.labelForField(w_capitols).setBuddy(self.l_capitols)
        else:  # sense llista: amagada, però del diàleg (si no, Qt l'esborraria)
            w_capitols.setParent(self)
            w_capitols.hide()
        if document is not None:
            form.setRowVisible(self.x_titols, False)
            form.setRowVisible(self.x_salt, False)
            form.setRowVisible(self.c_escenes, capitol)
            form.setRowVisible(self.c_pdf, False)  # un sol document: l'estil senzill

        capa = QVBoxLayout(self)
        capa.addLayout(form)
        if not self.te_pandoc:
            avis = QLabel(_("Per exportar en altres formats que Markdown cal tenir instal·lat pandoc."))
            avis.setWordWrap(True)
            capa.addWidget(avis)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.b_compila = botons.addButton(_("&Exporta") if document is not None else _("&Compila"),
                                          QDialogButtonBox.ButtonRole.AcceptRole)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        capa.addWidget(botons)
        # Retorn compila: sense dir-ho, el primer botó (desar el perfil) seria el per defecte.
        self.b_compila.setDefault(True)
        self.c_format.setFocus()

        # Valors recordats.
        self._tria_dades(self.c_escenes, cfg.value("compilacio/escenes", comp.ESCENES_SEPARADOR))
        self._tria_dades(self.c_paragrafs, cfg.value("compilacio/paragrafs", comp.PARAGRAFS_AUTO))
        self._tria_dades(self.c_etiquetes, cfg.value("compilacio/etiquetes", et.SIGNE))
        self._tria_dades(self.c_pdf, cfg.value("compilacio/pdf", comp.PDF_LLIBRE_15X23))
        self.x_titols.setChecked(cfg.value("compilacio/titols", True) not in (False, "false"))
        self.x_salt.setChecked(cfg.value("compilacio/salt_de_pagina", False) in (True, "true"))
        self.x_marques.setChecked(cfg.value("compilacio/conserva_marques", False) in (True, "true"))
        self.x_notes.setChecked(cfg.value("compilacio/conserva_notes", False) in (True, "true"))
        format_ = cfg.value("compilacio/format", "md")
        if format_ != "md" and not self.te_pandoc:
            format_ = "md"
        self._tria_dades(self.c_format, format_)
        nom = slug(document if document is not None else titol_projecte) or slug(titol_projecte)
        self.e_desti.setText(str(carpeta / f"{nom}.{self.format()}"))
        self.c_format.currentIndexChanged.connect(self._canvia_extensio)
        self.c_format.currentIndexChanged.connect(self._mostra_pdf)
        self._mostra_pdf()
        self.e_desti.textChanged.connect(self._actualitza_compila)
        self._actualitza_compila()
        # El darrer perfil triat, sense tocar les opcions (són les darreres que s'han fet servir).
        self._omple_perfils(str(cfg.value("compilacio/perfil", "") or ""))
        self.c_perfil.activated.connect(lambda _i: self.aplica_perfil(self.perfil()))
        for combo in (self.c_format, self.c_escenes, self.c_paragrafs, self.c_etiquetes, self.c_pdf):
            combo.currentIndexChanged.connect(self._actualitza_perfil)
        for x in (self.x_titols, self.x_salt, self.x_marques, self.x_notes):
            x.toggled.connect(self._actualitza_perfil)
        self._actualitza_perfil()
        vesteix_dialeg(self)

    # -- perfils

    def perfil(self) -> str | None:
        return self.c_perfil.currentData()

    def _omple_perfils(self, actual: str | None) -> None:
        self.c_perfil.blockSignals(True)
        self.c_perfil.clear()
        self.c_perfil.addItem(_("(cap)"), None)
        for nom in self.perfils:
            self.c_perfil.addItem(nom, nom)
        i = self.c_perfil.findData(actual) if actual else 0
        self.c_perfil.setCurrentIndex(max(i, 0))
        self.c_perfil.blockSignals(False)

    def valors_perfil(self) -> dict:
        return comp.perfil_a_dict(self.format(), self.opcions())

    def aplica_perfil(self, nom: str | None) -> None:
        """Posa les opcions del perfil al diàleg."""
        if nom is None or nom not in self.perfils:
            self._actualitza_perfil()
            return
        format_, o = comp.perfil_de_dict(self.perfils[nom], self.te_pandoc)
        self._tria_dades(self.c_format, format_)
        self._tria_dades(self.c_escenes, o.escenes)
        self._tria_dades(self.c_paragrafs, o.paragrafs)
        self._tria_dades(self.c_etiquetes, o.etiquetes)
        self._tria_dades(self.c_pdf, o.pdf)
        self.x_titols.setChecked(o.titols_capitol)
        self.x_salt.setChecked(o.salt_de_pagina)
        self.x_marques.setChecked(o.conserva_marques)
        self.x_notes.setChecked(o.conserva_notes)
        self._actualitza_perfil()

    def _visibles(self, dades: dict) -> dict:
        """El que es veu al diàleg (exportant un document, el títol i el salt no hi són)."""
        dades = dict(dades)
        if self.document is not None:
            dades.pop("titols_capitol", None)
            dades.pop("salt_de_pagina", None)
            dades.pop("pdf", None)
            if not self.c_escenes.isVisibleTo(self):
                dades.pop("escenes", None)
        return dades

    def modificat(self) -> bool:
        nom = self.perfil()
        if nom is None or nom not in self.perfils:
            return False
        format_, o = comp.perfil_de_dict(self.perfils[nom], self.te_pandoc)
        return self._visibles(comp.perfil_a_dict(format_, o)) != self._visibles(self.valors_perfil())

    def _actualitza_perfil(self, *_args) -> None:
        self.l_modificat.setText(_("(modificat)") if self.modificat() else "")
        self.b_suprimeix_perfil.setEnabled(self.perfil() is not None)
        self.c_perfil.setEnabled(bool(self.perfils))

    def demana_nom_perfil(self, nom: str) -> str | None:
        text, ok = QInputDialog.getText(self, _("Desa com a perfil"), _("Nom del perfil:"), text=nom)
        return " ".join(text.split()) if ok and text.strip() else None

    def pregunta_sobreescriu_perfil(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Desa com a perfil"), _(
            "Ja hi ha un perfil «{}». Vols posar-hi aquestes opcions?").format(nom)) == QMessageBox.StandardButton.Yes

    def pregunta_suprimeix_perfil(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Suprimeix el perfil"), _(
            "Vols esborrar el perfil «{}»? Les opcions del diàleg no canvien.").format(nom)) == QMessageBox.StandardButton.Yes

    def desa_perfil(self) -> bool:
        actual = self.perfil()
        nom = self.demana_nom_perfil(actual or "")
        if nom is None:
            return False
        if nom in self.perfils and nom != actual and not self.pregunta_sobreescriu_perfil(nom):
            return False
        self.perfils[nom] = self.valors_perfil()
        self.perfils = comp.llegeix_perfils(comp.escriu_perfils(self.perfils))  # en ordre
        self.cfg.setValue("compilacio/perfils", comp.escriu_perfils(self.perfils))
        self._omple_perfils(nom)
        self._actualitza_perfil()
        return True

    def suprimeix_perfil(self) -> bool:
        nom = self.perfil()
        if nom is None or not self.pregunta_suprimeix_perfil(nom):
            return False
        self.perfils.pop(nom, None)
        self.cfg.setValue("compilacio/perfils", comp.escriu_perfils(self.perfils))
        self._omple_perfils(None)
        self._actualitza_perfil()
        return True

    def triats(self) -> list[int]:
        """Els índexs (en l'ordre del manuscrit) dels capítols marcats."""
        return [i for i in range(self.l_capitols.count())
                if self.l_capitols.item(i).checkState() == Qt.CheckState.Checked]

    def marca(self, marcat: bool, estats: set[str] | None = None) -> None:
        """Marca (o desmarca) tots els capítols; amb `estats`, marca només els que en tenen un."""
        for i in range(self.l_capitols.count()):
            item = self.l_capitols.item(i)
            si = marcat if estats is None else self._estat(i) in estats
            item.setCheckState(Qt.CheckState.Checked if si else Qt.CheckState.Unchecked)

    def _estat(self, i: int) -> str:
        text = self.l_capitols.item(i).text()
        return text.rsplit("  ·  ", 1)[1] if "  ·  " in text else ""

    def _menu_estats(self) -> None:
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        for e in self._estats:
            menu.addAction(e, lambda e=e: self.marca(True, {e}))
        executa(menu, self._b_estat.mapToGlobal(self._b_estat.rect().bottomLeft()))

    def _actualitza_compila(self, *_args) -> None:
        n, total = len(self.triats()), self.l_capitols.count()
        self.e_capitols.setText(_("{} de {}").format(n, total))
        self.b_compila.setEnabled(bool(self.e_desti.text().strip()) and (total == 0 or n > 0))

    @staticmethod
    def _tria_dades(combo: QComboBox, valor) -> None:
        i = combo.findData(valor)
        if i >= 0:
            combo.setCurrentIndex(i)

    def format(self) -> str:
        return self.c_format.currentData()

    def _mostra_pdf(self, *_args) -> None:
        """L'aspecte del PDF, només per al PDF del manuscrit; la coberta, només per a l'EPUB."""
        self._form.setRowVisible(self.c_pdf, self.document is None and self.format() == "pdf")
        self._form.setRowVisible(self.w_coberta, self.document is None and self.format() == "epub")

    # -- coberta de l'EPUB

    def coberta(self) -> Path | None:
        return self._coberta

    def posa_coberta(self, cami: Path | None) -> None:
        self._coberta = cami
        self.e_coberta.setText(str(cami) if cami else "")
        falta = cami is not None and not cami.is_file()
        self.e_coberta.setToolTip(_("No es troba: es farà servir la del projecte o una amb el títol")
                                  if falta else (str(cami) if cami else ""))
        if falta:
            self.e_coberta.setText(_("{} (no es troba)").format(cami))
        self.b_treu_coberta.setEnabled(cami is not None)

    def demana_imatge_coberta(self) -> Path | None:
        """El diàleg per triar la imatge de la coberta (les proves el substitueixen)."""
        formats = sorted({bytes(f).decode("ascii", "ignore").lower()
                          for f in QImageReader.supportedImageFormats()} | {"jpg", "jpeg", "png", "gif"})
        filtre = _("Imatges") + " (" + " ".join(f"*.{f}" for f in formats if f) + ")"
        inici = str(self._coberta.parent) if self._coberta else str(Path(self.e_desti.text()).parent)
        cami, _filtre = QFileDialog.getOpenFileName(self, _("Imatge de la coberta"), inici, filtre)
        return Path(cami) if cami else None

    def tria_coberta(self) -> None:
        if (cami := self.demana_imatge_coberta()) is not None:
            self.posa_coberta(cami)

    def _canvia_extensio(self) -> None:
        text = self.e_desti.text().strip()
        if text:
            self.e_desti.setText(str(Path(text).with_suffix("." + self.format())))

    def _tria(self) -> None:
        ext = self.format()
        cami, _filtre = QFileDialog.getSaveFileName(
            self, self.titol, self.e_desti.text(), f"{comp.FORMATS[ext]} (*.{ext})"
        )
        if cami:
            if Path(cami).suffix.lower() != "." + ext:
                cami += "." + ext
            self.e_desti.setText(cami)

    def opcions(self) -> comp.Opcions:
        return comp.Opcions(
            escenes=self.c_escenes.currentData(),
            paragrafs=self.c_paragrafs.currentData(),
            titols_capitol=self.x_titols.isChecked(),
            salt_de_pagina=self.x_salt.isChecked(),
            conserva_marques=self.x_marques.isChecked(),
            conserva_notes=self.x_notes.isChecked(),
            etiquetes=self.c_etiquetes.currentData(),
            pdf=self.c_pdf.currentData(),
        )

    def desti(self) -> Path:
        cami = Path(self.e_desti.text().strip()).expanduser()
        if cami.suffix.lower() != "." + self.format():
            cami = cami.with_suffix("." + self.format())
        return cami

    def recorda(self) -> None:
        self.cfg.setValue("compilacio/format", self.format())
        self.cfg.setValue("compilacio/escenes", self.c_escenes.currentData())
        self.cfg.setValue("compilacio/paragrafs", self.c_paragrafs.currentData())
        self.cfg.setValue("compilacio/titols", self.x_titols.isChecked())
        self.cfg.setValue("compilacio/salt_de_pagina", self.x_salt.isChecked())
        self.cfg.setValue("compilacio/conserva_marques", self.x_marques.isChecked())
        self.cfg.setValue("compilacio/conserva_notes", self.x_notes.isChecked())
        self.cfg.setValue("compilacio/etiquetes", self.c_etiquetes.currentData())
        self.cfg.setValue("compilacio/pdf", self.c_pdf.currentData())
        self.cfg.setValue("compilacio/perfil", self.perfil() or "")
        self.cfg.setValue("compilacio/carpeta", str(self.desti().parent))

    def valors(self) -> tuple[comp.Opcions, Path]:
        self.recorda()
        return self.opcions(), self.desti()


def resum_avisos(resultat: comp.Resultat, maxim: int = 12) -> str:
    """Els avisos, per mostrar-los després de compilar (text pla)."""
    noms = {"todo": "TODO", "dubte": "[?]", "adjunt": _("adjunt tret")}
    linies = [f"{a.relatiu}:{a.linia} — {noms[a.tipus]}: {a.text}" for a in resultat.avisos[:maxim]]
    if len(resultat.avisos) > maxim:
        linies.append(_("… i {} més").format(len(resultat.avisos) - maxim))
    return "\n".join(linies)
