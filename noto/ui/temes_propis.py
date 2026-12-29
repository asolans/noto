"""Edita els temes: crear temes propis, canviar-ne els colors, importar-los i exportar-los
(`01 - Format.md`, §33).

Tot el que s'hi fa és una còpia de treball que es veu a l'instant a tot Noto: no s'escriu ni
s'esborra cap fitxer fins que s'accepta. Els temes de fàbrica i el del sistema no es canvien:
se'n fa una còpia. El tema triat a la llista és el que es fa servir en acceptar.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QLocale, QStandardPaths, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QColorDialog,
    QCheckBox,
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
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..i18n import N_, _
from ..nucli import fitxer
from ..nucli import temes_propis as tp
from . import temes
from .estil_panell import Casella, Desplegable, Nombre, vesteix_dialeg
from .un_cop import executa

NOMS_COLORS = {
    "fons": N_("Fons de l'editor:"), "text": N_("Text de l'editor:"),
    "fons_panells": N_("Fons dels panells i els menús:"), "text_panells": N_("Text dels panells i els menús:"),
    "seleccio": N_("Selecció:"), "text_seleccio": N_("Text seleccionat:"), "enllac": N_("Enllaços i escenes:"),
}
NOMS_PAUTES = {
    "quadricula": N_("Quadrícula"), "punts": N_("Punts"), "creus": N_("Creus"), "ratlles": N_("Ratlles"),
    "seyes": N_("Quadern francès (Seyès)"), "isometrica": N_("Isomètrica"), "verjurat": N_("Paper verjurat"),
}
PARTS_FONS = {"pauta": N_("&Pauta"), "resplendor": N_("&Resplendor a dalt")}
AVISOS = {
    ("text", "fons"): N_("el text de l'editor"),
    ("text_panells", "fons_panells"): N_("el text dels panells"),
    ("text_seleccio", "seleccio"): N_("el text seleccionat"),
    ("enllac", "fons"): N_("els enllaços"),
}
CODI = Qt.ItemDataRole.UserRole


class DialegTemes(QDialog):
    def __init__(self, carpeta: Path, actual: str, dolents: list[str] = (),
                 vista_previa: Callable[[str | tp.Tema], None] | None = None, parent=None,
                 fons_visible: bool = True):
        """`vista_previa` rep l'identificador d'un tema de fàbrica o el tema propi que s'edita.
        `fons_visible`: si l'editor mostra el fons gràfic (la preferència)."""
        super().__init__(parent)
        self.setWindowTitle(_("Edita els temes"))
        self.carpeta = carpeta
        self._vista_previa = vista_previa
        self._propis = dict(temes.propis())  # la còpia de treball
        self._abans = dict(self._propis)
        # El fons i els colors del ressaltat que tenia cada tema: van junts (`posa_color`).
        self._ressaltat = {codi: (t.colors["fons"], t.editor) for codi, t in self._propis.items()}
        # Les parts del fons que s'han desmarcat: si es tornen a marcar, tornen com eren.
        self._parts_tretes: dict[tuple[str, str], tp.Pauta | tp.Resplendor] = {}
        self._nous = 0

        self.llista = QListWidget()
        self.b_duplica = QPushButton(_("&Duplica"), toolTip=_("Fa un tema propi amb els colors del triat"))
        self.b_suprimeix = QPushButton(_("&Suprimeix"))
        self.b_importa = QPushButton(_("&Importa…"))
        self.b_exporta = QPushButton(_("E&xporta…"))
        for boto, fn in ((self.b_duplica, self.duplica), (self.b_suprimeix, self.suprimeix),
                         (self.b_importa, self.importa), (self.b_exporta, self.exporta)):
            boto.setAutoDefault(False)
            boto.clicked.connect(lambda _c=False, fn=fn: fn())
        esquerra = QVBoxLayout()
        esquerra.addWidget(self.llista, 1)
        for parella in ((self.b_duplica, self.b_suprimeix), (self.b_importa, self.b_exporta)):
            fila = QHBoxLayout()
            for boto in parella:
                fila.addWidget(boto)
            esquerra.addLayout(fila)

        self.nom = QLineEdit(maxLength=tp.NOM_MAXIM)
        self.nom.textEdited.connect(self._canvia_nom)
        formulari = QFormLayout()
        formulari.addRow(_("Nom:"), self.nom)
        self.mostres: dict[str, QPushButton] = {}
        self.codis: dict[str, QLineEdit] = {}
        for clau in tp.CLAUS:
            nom = _(NOMS_COLORS[clau])
            mostra = QPushButton(toolTip=_("Tria el color"))
            mostra.setAutoDefault(False)
            mostra.setAccessibleName(nom.rstrip(":"))
            mostra.clicked.connect(lambda _c=False, clau=clau: self.tria_color(clau))
            codi = QLineEdit(maxLength=7)
            codi.setAccessibleName(nom.rstrip(":"))
            codi.textEdited.connect(lambda text, clau=clau: self._escriu_color(clau, text))
            codi.editingFinished.connect(self._mostra_colors)  # un codi a mitges torna al d'abans
            fila = QHBoxLayout()
            fila.addWidget(mostra)
            fila.addWidget(codi, 1)
            formulari.addRow(nom, fila)
            self.mostres[clau], self.codis[clau] = mostra, codi
        self._posa_fons_grafic(formulari, fons_visible)
        self.nota = QLabel(wordWrap=True)
        self.nota.setTextFormat(Qt.TextFormat.PlainText)
        self.nota.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.nota.setMinimumHeight(self.fontMetrics().lineSpacing() * 5)  # que el diàleg no salti
        dreta = QWidget()
        capsa = QVBoxLayout(dreta)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.addLayout(formulari)
        capsa.addWidget(self.nota, 1)

        self.botons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botons.accepted.connect(self.accept)
        self.botons.rejected.connect(self.reject)

        cos = QHBoxLayout()
        cos.addLayout(esquerra, 2)
        cos.addWidget(dreta, 3)
        disposicio = QVBoxLayout(self)
        disposicio.addLayout(cos, 1)
        if dolents:
            avis = QLabel(_("No s'han pogut llegir aquests fitxers de la carpeta dels temes: {}.").format(
                ", ".join(dolents)), wordWrap=True)
            avis.setTextFormat(Qt.TextFormat.PlainText)
            disposicio.addWidget(avis)
        disposicio.addWidget(self.botons)
        self.resize(760, 590)

        self._omple(actual if temes.existeix(actual) else temes.SISTEMA)
        self._mostra()
        self.llista.currentItemChanged.connect(lambda *_a: self._mostra(previa=True))
        vesteix_dialeg(self)

    def _posa_fons_grafic(self, formulari: QFormLayout, visible: bool) -> None:
        """Les files del fons gràfic: una casella, el color i els nombres de cada part."""
        self.parts: dict[str, QCheckBox] = {}
        self.mostres_fons: dict[str, QPushButton] = {}
        self.nombres_fons: dict[tuple[str, str], QSpinBox] = {}
        titol = QLabel(_("Fons gràfic de l'editor:") if visible else _(
            "Fons gràfic de l'editor (ara amagat: Visualitza → Fons gràfic del tema):"), wordWrap=True)
        formulari.addRow(titol)
        for part, nom in PARTS_FONS.items():
            nom = _(nom)
            net = nom.replace("&", "")
            casella = self.parts[part] = Casella(nom)
            casella.clicked.connect(lambda actiu, part=part: self.posa_part(part, actiu))
            mostra = self.mostres_fons[part] = QPushButton(toolTip=_("Tria el color"))
            mostra.setAutoDefault(False)
            mostra.setAccessibleName(net)
            mostra.clicked.connect(lambda _c=False, part=part: self.tria_color_fons(part))
            fila = QHBoxLayout()
            fila.addWidget(mostra)
            intensitat = Nombre(suffix=" %", toolTip=_("Intensitat"))
            intensitat.setRange(tp.INTENSITAT_MINIMA, tp.INTENSITAT_MAXIMA)
            nombres = [("intensitat", intensitat)]
            if part == "pauta":
                mida = Nombre(suffix=" px", toolTip=_("Mida del dibuix"))
                mida.setRange(tp.PAS_MINIM, tp.PAS_MAXIM)
                nombres.append(("mida", mida))
            for camp, giny in nombres:
                giny.setAccessibleName(f"{net}: {giny.toolTip()}")
                giny.valueChanged.connect(lambda v, part=part, camp=camp: self.canvia_part(part, **{camp: v}))
                self.nombres_fons[part, camp] = giny
                fila.addWidget(giny)
            fila.addStretch(1)
            formulari.addRow(casella, fila)
            if part == "pauta":
                self.tipus_pauta = Desplegable()
                self.tipus_pauta.setAccessibleName(_("Dibuix de la pauta"))
                for tipus in tp.PAUTES:
                    self.tipus_pauta.addItem(_(NOMS_PAUTES[tipus]), tipus)
                self.tipus_pauta.currentIndexChanged.connect(
                    lambda _i: self.canvia_part("pauta", tipus=self.tipus_pauta.currentData()))
                formulari.addRow("", self.tipus_pauta)

    # -- la llista

    def _omple(self, triat: str) -> None:
        bloquejada = self.llista.blockSignals(True)
        self.llista.clear()
        for codi, nom in temes.noms_de_fabrica() + [(c, t.nom) for c, t in self._propis.items()]:
            item = QListWidgetItem(nom)
            item.setData(CODI, codi)
            self.llista.addItem(item)
            if codi == triat:
                self.llista.setCurrentItem(item)
        self.llista.blockSignals(bloquejada)

    def triat(self) -> str:
        return self.llista.currentItem().data(CODI)

    def tria(self, codi: str) -> None:
        for i in range(self.llista.count()):
            if self.llista.item(i).data(CODI) == codi:
                self.llista.setCurrentRow(i)

    def tema(self) -> tp.Tema | None:
        """El tema propi triat, tal com està ara, o `None` si no és propi."""
        return self._propis.get(self.triat())

    def tema_triat(self) -> str:
        """L'identificador del tema per a les preferències (després d'acceptar)."""
        return self.triat()

    def _mostra(self, previa: bool = False) -> None:
        tema = self.tema()
        propi = tema is not None
        self.nom.setText(tema.nom if propi else self.llista.currentItem().text())
        self.nom.setEnabled(propi)
        for clau in tp.CLAUS:
            self.mostres[clau].setEnabled(propi)
            self.codis[clau].setEnabled(propi)
        self.b_suprimeix.setEnabled(propi)
        self.b_exporta.setEnabled(propi)
        self._mostra_colors()
        if previa:
            self._previsualitza()

    def _mostra_colors(self) -> None:
        tema = self.tema()
        colors = (tema or temes.com_a_propi(self.triat(), "")).colors
        for clau in tp.CLAUS:
            self.mostres[clau].setIcon(_mostra_de_color(colors[clau]))
            if self.codis[clau].text().lower() != colors[clau]:
                self.codis[clau].setText(colors[clau])
        self._mostra_fons_grafic()
        self._mostra_nota(colors)

    def _mostra_fons_grafic(self) -> None:
        tema = self.tema()
        pauta = tema.grafic.pauta if tema is not None else None
        self.tipus_pauta.setEnabled(pauta is not None)
        self.tipus_pauta.blockSignals(True)
        self.tipus_pauta.setCurrentIndex(tp.PAUTES.index(pauta.tipus) if pauta is not None else 0)
        self.tipus_pauta.blockSignals(False)
        for part, casella in self.parts.items():
            valor = getattr(tema.grafic, part) if tema is not None else None
            casella.setEnabled(tema is not None)
            casella.setChecked(valor is not None)
            self.mostres_fons[part].setEnabled(valor is not None)
            self.mostres_fons[part].setIcon(_mostra_de_color(valor.color) if valor is not None else QIcon())
            for (de, camp), giny in self.nombres_fons.items():
                if de == part:
                    giny.setEnabled(valor is not None)
                    if valor is not None:
                        giny.blockSignals(True)
                        giny.setValue(getattr(valor, camp))
                        giny.blockSignals(False)

    def _mostra_nota(self, colors) -> None:
        if self.tema() is None:
            self.nota.setText(_("Els temes de fàbrica i el del sistema no es canvien. «Duplica» en fa una còpia "
                                "que sí que es pot editar."))
            return
        nombre = lambda x: QLocale().toString(x, "f", 1)  # noqa: E731
        linies = [_("Costa de llegir {}: té un contrast de {} i se'n recomana {} o més.").format(
            _(AVISOS[text, fons]), nombre(valor), nombre(next(m for a, b, m in tp.PARELLES if (a, b) == (text, fons))))
            for text, fons, valor in tp.poc_contrast(colors, self.tema().grafic)]
        self.nota.setText("\n".join(linies) or _("Els altres colors (marcs, botons, marques…) es calculen a partir "
                                                  "d'aquests."))

    def _previsualitza(self) -> None:
        if self._vista_previa is not None:
            self._vista_previa(self.tema() or self.triat())

    # -- canvis

    def _canvia_nom(self, text: str) -> None:
        if (tema := self.tema()) is not None:
            self._propis[self.triat()] = replace(tema, nom=tp.nom_net(text))
            self.llista.currentItem().setText(tp.nom_net(text))

    def _escriu_color(self, clau: str, text: str) -> None:
        text = text.strip()
        text = text if text.startswith("#") else "#" + text
        if tp.es_color(text):
            self.posa_color(clau, text)

    def tria_color(self, clau: str) -> None:
        if (tema := self.tema()) is None:
            return
        color = self.demana_color(QColor(tema.colors[clau]), _(NOMS_COLORS[clau]).rstrip(":"))
        if color is not None:
            self.posa_color(clau, color.name())

    def posa_color(self, clau: str, color: str) -> None:
        tema, codi = self.tema(), self.triat()
        if tema is None or not tp.es_color(color) or tema.colors[clau] == color.lower():
            return
        colors = {**tema.colors, clau: color.lower()}
        editor = tema.editor
        if clau == "fons":
            # Els colors propis del ressaltat (`tp.CLAUS_EDITOR`) són per al seu fons: amb un altre
            # es calculen, i tornen si es torna al d'abans.
            fons, propis = self._ressaltat[codi]
            editor = propis if colors["fons"] == fons else {}
        self._propis[codi] = replace(tema, colors=colors, editor=editor)
        self._mostra_colors()
        self._previsualitza()

    # El fons gràfic: cada part (`PARTS_FONS`) hi és o no, amb el seu color i els seus nombres.

    def posa_part(self, part: str, actiu: bool) -> None:
        tema, codi = self.tema(), self.triat()
        if tema is None or actiu == (getattr(tema.grafic, part) is not None):
            return
        if not actiu:
            self._parts_tretes[codi, part] = getattr(tema.grafic, part)
            self._canvia_fons(part, None)
            return
        # La primera vegada, colors del mateix tema, que hi van bé sempre.
        nova = self._parts_tretes.get((codi, part)) or (
            tp.Pauta(tema.colors["text"]) if part == "pauta" else tp.Resplendor(tema.colors["enllac"]))
        self._canvia_fons(part, nova)

    def canvia_part(self, part: str, **canvis) -> None:
        """Canvia el color o un nombre d'una part que hi és."""
        tema = self.tema()
        if tema is not None and (valor := getattr(tema.grafic, part)) is not None:
            self._canvia_fons(part, replace(valor, **canvis))

    def tria_color_fons(self, part: str) -> None:
        tema = self.tema()
        if tema is None or (valor := getattr(tema.grafic, part)) is None:
            return
        color = self.demana_color(QColor(valor.color), _(PARTS_FONS[part]).replace("&", ""))
        if color is not None:
            self.canvia_part(part, color=color.name())

    def _canvia_fons(self, part: str, valor: tp.Pauta | tp.Resplendor | None) -> None:
        tema = self.tema()
        self._propis[self.triat()] = replace(tema, grafic=replace(tema.grafic, **{part: valor}))
        self._mostra_colors()
        self._previsualitza()

    def _noms(self) -> list[str]:
        return [nom for _codi, nom in temes.noms_de_fabrica()] + [t.nom for t in self._propis.values()]

    def _afegeix(self, tema: tp.Tema) -> None:
        self._nous += 1
        codi = f"nou:{self._nous}"
        self._propis[codi] = tema
        self._ressaltat[codi] = (tema.colors["fons"], tema.editor)
        self._omple(codi)
        self._mostra(previa=True)

    def duplica(self) -> None:
        nom = self.llista.currentItem().text()
        nom = tp.nom_lliure(_("{} (còpia)").format(nom), self._noms())
        tema = self.tema()
        self._afegeix(replace(tema, nom=nom) if tema is not None else temes.com_a_propi(self.triat(), nom))
        self.nom.setFocus()
        self.nom.selectAll()

    def suprimeix(self) -> None:
        tema = self.tema()
        if tema is None or not self.pregunta_suprimeix(tema.nom):
            return
        fila = self.llista.currentRow()
        del self._propis[self.triat()]
        self._omple(self.llista.item(fila - 1).data(CODI))
        self._mostra(previa=True)

    # -- importar i exportar

    def importa(self) -> None:
        cami = self.demana_fitxer_per_importar()
        if cami is None:
            return
        try:
            tema = tp.llegeix_fitxer(cami)
        except tp.NoEsUnTema as e:
            self.avisa_error(_("Importa un tema"), _("No es pot importar «{}»: {}.").format(cami.name, e))
            return
        repetit = next((c for c, t in self._propis.items() if t.nom.casefold() == tema.nom.casefold()), None)
        if repetit is not None:
            if self._propis[repetit] == tema:  # ja hi és
                self.tria(repetit)
                return
            substitueix = self.pregunta_tema_repetit(tema.nom)
            if substitueix is None:
                return
            if substitueix:
                self._propis[repetit] = tema
                self._ressaltat[repetit] = (tema.colors["fons"], tema.editor)
                self._omple(repetit)
                self._mostra(previa=True)
                return
        self._afegeix(replace(tema, nom=tp.nom_lliure(tema.nom, self._noms())))

    def exporta(self) -> None:
        tema = self.tema()
        if tema is None or not self._nom_valid(tema.nom):
            return
        desti = self.demana_fitxer_per_exportar(tema.nom)
        if desti is None:
            return
        try:  # el diàleg ja ha preguntat si se substitueix
            tp.escriu(desti, tema)
        except (OSError, fitxer.ConflicteExtern) as e:
            self.avisa_error(_("Exporta el tema"), _("No s'ha pogut desar «{}»: {}").format(desti.name, e))

    # -- acceptar

    def _nom_valid(self, nom: str) -> bool:
        if not nom:
            self.avisa_error(self.windowTitle(), _("Hi ha un tema sense nom."))
            return False
        if sum(n.casefold() == nom.casefold() for n in self._noms()) > 1:
            self.avisa_error(self.windowTitle(), _("Hi ha més d'un tema amb el nom «{}».").format(nom))
            return False
        return True

    def accept(self) -> None:
        for codi, tema in self._propis.items():
            if not self._nom_valid(tema.nom):
                self.tria(codi)
                return
        triat = self.triat()
        for codi, tema in list(self._propis.items()):
            if self._abans.get(codi) == tema:
                continue
            nou = codi not in self._abans
            cami = tp.cami_nou(self.carpeta, tema.nom) if nou else self._cami(codi)
            try:
                tp.escriu(cami, tema)
            except (OSError, fitxer.ConflicteExtern) as e:
                self._omple(triat)
                self.avisa_error(self.windowTitle(), _("No s'ha pogut desar «{}»: {}").format(cami.name, e))
                return
            final = temes.PREFIX_PROPI + cami.stem
            if nou:  # si un altre falla, aquest ja és desat i no s'ha de tornar a crear
                del self._propis[codi]
                self._ressaltat[final] = self._ressaltat.pop(codi)
                triat = final if triat == codi else triat
            self._propis[final] = self._abans[final] = tema
        for codi in [c for c in self._abans if c not in self._propis]:
            try:
                fitxer.reintenta(self._cami(codi).unlink, True)
            except OSError as e:
                self._omple(triat)
                self.avisa_error(self.windowTitle(), _("No s'ha pogut suprimir «{}»: {}").format(
                    self._cami(codi).name, e))
                return
            del self._abans[codi]
        self._omple(triat)
        super().accept()

    def _cami(self, codi: str) -> Path:
        nom = codi.removeprefix(temes.PREFIX_PROPI) + tp.EXTENSIO
        # L'extensió pot ser en majúscules, si el fitxer s'hi ha posat a mà.
        return next((p for p in self.carpeta.glob("*") if p.name.casefold() == nom.casefold()), self.carpeta / nom)

    def reject(self) -> None:
        if self._propis != self._abans and not self.pregunta_descarta():
            return
        super().reject()

    # -- preguntes (les proves les substitueixen)

    def demana_color(self, color: QColor, titol: str) -> QColor | None:
        nou = QColorDialog.getColor(color, self, titol)
        return nou if nou.isValid() else None

    @staticmethod
    def _filtre_fitxers() -> str:
        return _("Temes de Noto") + " (*.json);;" + _("Tots els fitxers") + " (*)"

    def demana_fitxer_per_importar(self) -> Path | None:
        carpeta = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        cami, _filtre = QFileDialog.getOpenFileName(self, _("Importa un tema"), carpeta, self._filtre_fitxers())
        return Path(cami) if cami else None

    def demana_fitxer_per_exportar(self, nom: str) -> Path | None:
        carpeta = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        proposta = tp.cami_nou(carpeta, nom)
        cami, _filtre = QFileDialog.getSaveFileName(
            self, _("Exporta el tema"), str(proposta), self._filtre_fitxers())
        return Path(cami) if cami else None

    def pregunta_tema_repetit(self, nom: str) -> bool | None:
        """Ja hi ha un tema diferent amb aquest nom: True, se substitueix; False, es conserven tots
        dos; None, no s'importa."""
        d = QMessageBox(QMessageBox.Icon.Question, _("Importa un tema"),
                        _("Ja hi ha un tema diferent que es diu «{}».").format(nom), parent=self)
        d.setInformativeText(_("Si es conserven tots dos, l'importat porta un número al nom."))
        conserva = d.addButton(_("&Conserva tots dos"), QMessageBox.ButtonRole.AcceptRole)
        substitueix = d.addButton(_("&Substitueix"), QMessageBox.ButtonRole.DestructiveRole)
        d.addButton(_("Cancel·la"), QMessageBox.ButtonRole.RejectRole)
        d.setDefaultButton(conserva)
        executa(d)
        return True if d.clickedButton() is substitueix else False if d.clickedButton() is conserva else None

    def pregunta_suprimeix(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Suprimeix el tema"),
                                    _("Vols suprimir el tema «{}»? El fitxer s'esborra en acceptar el diàleg.").format(
                                        nom)) == QMessageBox.StandardButton.Yes

    def pregunta_descarta(self) -> bool:
        return QMessageBox.question(self, self.windowTitle(), _("Vols descartar els canvis dels temes?")) \
            == QMessageBox.StandardButton.Yes

    def avisa_error(self, titol: str, text: str) -> None:
        QMessageBox.warning(self, titol, text)


def _mostra_de_color(color: str) -> QIcon:
    imatge = QPixmap(32, 16)
    imatge.fill(QColor(color))
    pintor = QPainter(imatge)
    pintor.setPen(QColor("#808080"))  # el marc, perquè un color com el del fons del diàleg es vegi
    pintor.drawRect(0, 0, 31, 15)
    pintor.end()
    icona = QIcon(imatge)
    icona.addPixmap(imatge, QIcon.Mode.Disabled)  # els de fàbrica també es miren
    return icona
