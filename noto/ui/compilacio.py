"""El diàleg de Fitxer → Compila el manuscrit (`noto/nucli/compilacio.py`).

Les opcions triades es recorden a `[compilacio]` de `noto.ini` (P1); el
fitxer de sortida, per projecte no, perquè només és un camí.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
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
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import N_, _
from ..nucli import compilacio as comp
from ..nucli.noms import slug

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


class DialegCompila(QDialog):
    """`capitols`: (títol, estat, triat) de cada capítol, en l'ordre del manuscrit; sense,
    no es mostra la llista i es compilen tots.

    Amb `document` (el títol del document de l'editor) és *Exporta el document*: un sol
    document, sense la llista, sense el títol de cada capítol ni el salt de pàgina; les
    escenes, només si `capitol`. El nom del fitxer és el del document."""

    def __init__(self, titol_projecte: str, carpeta: Path, cfg: QSettings, parent=None,
                 capitols: list[tuple[str, str, bool]] | None = None,
                 document: str | None = None, capitol: bool = True):
        super().__init__(parent)
        self.document = document
        self.titol = _("Exporta el document") if document is not None else _("Compila el manuscrit")
        self.setWindowTitle(self.titol)
        self.cfg = cfg
        self.te_pandoc = comp.pandoc() is not None

        self.c_format = QComboBox()
        for ext, nom in comp.FORMATS.items():
            self.c_format.addItem(f"{nom} (.{ext})", ext)
            if ext != "md" and not self.te_pandoc:
                self.c_format.model().item(self.c_format.count() - 1).setEnabled(False)
        self.c_escenes = QComboBox()
        for valor, text in ESCENES:
            self.c_escenes.addItem(_(text), valor)
        self.c_paragrafs = QComboBox()
        for valor, text in PARAGRAFS:
            self.c_paragrafs.addItem(_(text), valor)
        self.c_paragrafs.setToolTip(_(
            "Automàtic: si un capítol talla els paràgrafs en diverses línies, es llegeix com a "
            "Markdown; si no, cada línia és un paràgraf, com es veu a l'editor."
        ))
        self.x_titols = QCheckBox(_("Cada capítol comença amb el seu títol"))
        self.x_salt = QCheckBox(_("Cada capítol comença en una pàgina &nova"))
        self.x_salt.setToolTip(_(
            "Un salt de pàgina abans de cada capítol (menys el primer): Word, OpenDocument, PDF, "
            "HTML i EPUB. En Markdown hi queden uns blocs que pandoc entén."
        ))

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
        form.addRow(_("&Format:"), self.c_format)
        form.addRow(_("&Escenes:"), self.c_escenes)
        form.addRow(_("&Paràgrafs:"), self.c_paragrafs)
        form.addRow("", self.x_titols)
        form.addRow("", self.x_salt)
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
        if document is not None:
            form.setRowVisible(self.x_titols, False)
            form.setRowVisible(self.x_salt, False)
            form.setRowVisible(self.c_escenes, capitol)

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

        # Valors recordats.
        self._tria_dades(self.c_escenes, cfg.value("compilacio/escenes", comp.ESCENES_SEPARADOR))
        self._tria_dades(self.c_paragrafs, cfg.value("compilacio/paragrafs", comp.PARAGRAFS_AUTO))
        self.x_titols.setChecked(cfg.value("compilacio/titols", True) not in (False, "false"))
        self.x_salt.setChecked(cfg.value("compilacio/salt_de_pagina", False) in (True, "true"))
        format_ = cfg.value("compilacio/format", "md")
        if format_ != "md" and not self.te_pandoc:
            format_ = "md"
        self._tria_dades(self.c_format, format_)
        nom = slug(document if document is not None else titol_projecte) or slug(titol_projecte)
        self.e_desti.setText(str(carpeta / f"{nom}.{self.format()}"))
        self.c_format.currentIndexChanged.connect(self._canvia_extensio)
        self.e_desti.textChanged.connect(self._actualitza_compila)
        self._actualitza_compila()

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
        menu.exec(self._b_estat.mapToGlobal(self._b_estat.rect().bottomLeft()))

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
