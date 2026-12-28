"""Preferències de l'aplicació: un sol model, desat al fitxer INI (P1), i el diàleg.

Els menús i les dreceres (F7, Ctrl+Shift+M…) canvien el mateix model que el
diàleg; per afegir una preferència nova n'hi ha prou d'afegir-la aquí.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import i18n
from ..i18n import _
from ..nucli import copia_correu, pi
from ..nucli.cerca_web import CERCADORS_PER_DEFECTE
from . import barra, temes
from .config import config
from .correu import FormulariCorreu
from .editor import COLUMNA_CARACTERS, ESPAI_PARAGRAFS, FIXA, MIDA_MAXIMA, MIDA_MINIMA, MODES_MAQUINA, SALT
from .estil_panell import Casella, Desplegable, Nombre, paper, TriaLletra, vesteix_dialeg

IDIOMES = [("ca", "Català"), ("es", "Castellano")]
BOTO_CORREU = "envia_copia_correu"
MIDA_INTERFICIE_MAXIMA = 32  # punts; més enllà, les finestres i els diàlegs no hi caben

_font_interficie_sistema: QFont | None = None


def font_interficie_sistema() -> QFont:
    """La lletra de la interfície que dona el sistema, presa la primera vegada que es demana
    (abans que Noto la canviï amb la preferència `mida_interficie`)."""
    global _font_interficie_sistema
    if _font_interficie_sistema is None:
        _font_interficie_sistema = QFont(QApplication.font())
    return QFont(_font_interficie_sistema)


@dataclass
class Preferencies:
    # Editor
    font_familia: str = ""  # buit: la del sistema
    font_mida: int = 0  # en punts; 0: la per defecte
    columna: int = COLUMNA_CARACTERS
    espai_paragrafs: int = ESPAI_PARAGRAFS  # % d'una línia; 0: cap
    plega_capcalera: bool = False  # la capçalera YAML, plegada a l'editor (només la vista)
    mostra_imatges: bool = True  # les imatges ![[…]], sota la línia (només la vista)
    amaga_titols: bool = True  # els # dels títols, amagats fora de la línia del cursor (només la vista)
    amaga_format: bool = True  # ** * _ ==, amagats fora de la línia del cursor (només la vista)
    numeros_linia: bool = False  # el número de cada línia del fitxer, al marge esquerre
    fons_grafic: bool = True  # la pauta i la resplendor de l'editor, si el tema en té
    # Escriptura
    tipografia: bool = True
    maquina_escriure: bool = False
    maquina_mode: str = SALT  # SALT o FIXA, quan la màquina d'escriure és activa
    enfocament: bool = False
    # Corrector
    corrector: bool = True
    idioma: str = ""  # quan ni el document ni el projecte no en diuen; buit: el de la interfície
    # Desat
    autodesat: bool = True  # apagat: només es desa amb Ctrl+S (o en preguntar-ho)
    autodesat_s: int = 3
    # Aparença
    tema: str = temes.SISTEMA
    mida_interficie: int = 0  # en punts, la lletra de menús, arbre i panells; 0: la del sistema
    idioma_interficie: str = i18n.SISTEMA  # o un de `i18n.IDIOMES`; s'aplica en tornar a obrir Noto
    # Barra d'eines (`barra.py`): identificadors separats per comes
    barra_accions: str = ""  # buit: la de fàbrica
    barra_estil: str = barra.ICONES
    barra_amb_text: str = barra.AMB_TEXT_PER_DEFECTE  # amb text encara que l'estil sigui el d'icones
    # Recerca
    visor_intern: bool = True  # els PDF i les imatges, al panell de consulta (si no, fora)
    tots_els_fitxers: bool = False  # a l'arbre del vault, també els formats que Noto no coneix
    cercadors: str = CERCADORS_PER_DEFECTE  # «Nom = adreça amb %s», un per línia (§23)
    # Raspberry Pi (mode esclau, §29)
    pi_adreca: str = pi.ADRECA  # el nom o l'adreça IP de la Pi a la xarxa local
    pi_usuari: str = pi.USUARI
    # Còpia de seguretat per correu (§36). La contrasenya, al clauer.
    correu_destinatari: str = ""
    correu_remitent: str = ""
    correu_servidor: str = ""
    correu_port: int = copia_correu.PORTS[copia_correu.TLS]
    correu_seguretat: str = copia_correu.TLS
    correu_usuari: str = ""  # buit: l'adreça del remitent
    # Dreceres que l'usuari ha canviat: identificador de l'acció → tecles en format
    # portable, separades per «; » («Ctrl+Shift+M»). Buit: cap drecera.
    dreceres: dict[str, str] = field(default_factory=dict)

    # Clau del fitxer INI de cada camp. Les de l'editor ja existien: no es canvien.
    CLAUS = {
        "font_familia": "editor/font_familia",
        "font_mida": "editor/font_mida",
        "columna": "editor/columna",
        "espai_paragrafs": "editor/espai_paragrafs",
        "plega_capcalera": "editor/plega_capcalera",
        "mostra_imatges": "editor/mostra_imatges",
        "amaga_titols": "editor/amaga_titols",
        "amaga_format": "editor/amaga_format",
        "numeros_linia": "editor/numeros_linia",
        "fons_grafic": "editor/fons_grafic",
        "tipografia": "editor/tipografia",
        "maquina_escriure": "editor/maquina_escriure",
        "maquina_mode": "editor/maquina_mode",
        "enfocament": "editor/enfocament",
        "corrector": "editor/corrector",
        "idioma": "corrector/idioma",
        "autodesat": "desat/autodesat",
        "autodesat_s": "desat/autodesat_s",
        "tema": "aparenca/tema",
        "mida_interficie": "aparenca/mida_interficie",
        "idioma_interficie": "aparenca/idioma",
        "barra_accions": "barra/accions",
        "barra_estil": "barra/estil",
        "barra_amb_text": "barra/amb_text",
        "visor_intern": "recerca/visor_intern",
        "tots_els_fitxers": "recerca/tots_els_fitxers",
        "cercadors": "recerca/cercadors",
        "pi_adreca": "byok/adreca",
        "pi_usuari": "byok/usuari",
        "correu_destinatari": "correu/destinatari",
        "correu_remitent": "correu/remitent",
        "correu_servidor": "correu/servidor",
        "correu_port": "correu/port",
        "correu_seguretat": "correu/seguretat",
        "correu_usuari": "correu/usuari",
        "dreceres": "dreceres",  # un grup sencer, no una clau
    }

    # Límits dels valors numèrics: el que en surt es retalla.
    LIMITS = {"espai_paragrafs": (0, 200), "font_mida": (0, MIDA_MAXIMA), "columna": (40, 200), "autodesat_s": (1, 60),
              "mida_interficie": (0, MIDA_INTERFICIE_MAXIMA), "correu_port": (1, 65535)}

    @classmethod
    def llegeix(cls) -> "Preferencies":
        """Llegeix el fitxer INI. Un valor que no s'entén es queda amb el per defecte."""
        cfg = config()
        p = cls()
        cfg.beginGroup(cls.CLAUS["dreceres"])
        for id_ in cfg.childKeys():
            cru = cfg.value(id_)
            # QSettings llegeix com a llista un valor amb comes que no estigui entre cometes.
            p.dreceres[id_] = ", ".join(cru) if isinstance(cru, list) else str(cru or "")
        cfg.endGroup()
        for f in fields(cls):
            if f.name == "dreceres":
                continue
            clau = cls.CLAUS[f.name]
            if not cfg.contains(clau):
                continue
            cru = cfg.value(clau)
            defecte = getattr(p, f.name)
            try:
                if isinstance(defecte, bool):
                    valor = str(cru).strip().lower() in ("true", "1", "si", "sí", "yes")
                elif isinstance(defecte, int):
                    valor = round(float(str(cru).strip()))  # «27.1» d'abans → 27
                elif isinstance(defecte, float):
                    valor = float(str(cru).strip())
                elif isinstance(cru, list):  # un valor amb comes, escrit a mà sense cometes
                    valor = ", ".join(cru)
                else:
                    valor = str(cru)
            except ValueError:
                continue
            if f.name in cls.LIMITS:
                minim, maxim = cls.LIMITS[f.name]
                valor = min(maxim, max(minim, valor))
            setattr(p, f.name, valor)
        if p.idioma and p.idioma not in dict(IDIOMES):
            p.idioma = cls.idioma
        if p.maquina_mode not in MODES_MAQUINA:
            p.maquina_mode = cls.maquina_mode
        if p.idioma_interficie not in i18n.IDIOMES:
            p.idioma_interficie = cls.idioma_interficie
        # Un tema de l'usuari que no hi és no s'oblida: el fitxer pot tornar (`temes.aplica` posa el del sistema).
        if p.tema not in dict(temes.noms()) and not p.tema.startswith(temes.PREFIX_PROPI):
            p.tema = cls.tema
        if p.barra_estil not in barra.ESTILS:
            p.barra_estil = cls.barra_estil
        if p.correu_seguretat not in copia_correu.SEGURETATS:
            p.correu_seguretat = cls.correu_seguretat
        return p

    def idioma_per_defecte(self) -> str:
        """L'idioma del corrector i dels projectes nous quan no en diuen cap: el triat o, si no
        se n'ha triat cap, el de la interfície (P12)."""
        return self.idioma or i18n.idioma()

    def compte_correu(self) -> copia_correu.Compte:
        return copia_correu.Compte(self.correu_destinatari, self.correu_remitent, self.correu_servidor,
                                   self.correu_port, self.correu_seguretat, self.correu_usuari)

    def posa_compte_correu(self, c: copia_correu.Compte) -> None:
        self.correu_destinatari, self.correu_remitent, self.correu_servidor = c.destinatari, c.remitent, c.servidor
        self.correu_port, self.correu_seguretat, self.correu_usuari = c.port, c.seguretat, c.usuari

    def desa(self) -> None:
        cfg = config()
        for f in fields(self):
            if f.name == "barra_accions" and self.barra_accions:  # una llista, com quan s'escrivia a mà
                cfg.setValue(self.CLAUS[f.name], barra.parteix(self.barra_accions))
            elif f.name == "barra_accions":
                cfg.remove(self.CLAUS[f.name])
            elif f.name != "dreceres":
                cfg.setValue(self.CLAUS[f.name], getattr(self, f.name))
        cfg.remove(self.CLAUS["dreceres"])
        for id_, tecles in sorted(self.dreceres.items()):
            cfg.setValue(f"{self.CLAUS['dreceres']}/{id_}", tecles)
        cfg.sync()


def tecles(text: str) -> list[QKeySequence]:
    """«Ctrl+S; Ctrl+Shift+S» → les seqüències, sense les buides."""
    return [d for d in QKeySequence.listFromString(text, QKeySequence.SequenceFormat.PortableText) if not d.isEmpty()]


def text_de(dreceres: list[QKeySequence] | list[str]) -> str:
    seq = [QKeySequence(d) if isinstance(d, str) else d for d in dreceres]
    return QKeySequence.listToString(seq, QKeySequence.SequenceFormat.PortableText)


class DialegPreferencies(QDialog):
    def __init__(self, prefs: Preferencies, font_sistema: QFont, parent=None, vista_previa=None, accions=()):
        """`vista_previa(Preferencies)`, si n'hi ha, es crida a cada canvi per veure'l a l'editor.

        `accions` són tuples (identificador, nom, dreceres de fàbrica) per a la pestanya Dreceres.
        """
        super().__init__(parent)
        self._accions = list(accions)
        self._vista_previa = vista_previa
        self.setWindowTitle(_("Preferències"))
        self._font_sistema = font_sistema
        self.pestanyes = pestanyes = QTabWidget()
        pestanyes.setUsesScrollButtons(False)  # totes a la vista: el diàleg s'eixampla

        # -- Editor
        editor = QWidget()
        f = QFormLayout(editor)
        self.familia = TriaLletra()
        self.mida = Nombre(suffix=" pt")
        self.mida.setRange(MIDA_MINIMA, MIDA_MAXIMA)
        self.columna = Nombre(suffix=_(" caràcters"))
        self.columna.setRange(40, 200)
        f.addRow(_("Tipus de lletra:"), self.familia)
        f.addRow(_("Mida:"), self.mida)
        f.addRow(_("Amplada de la columna de text:"), self.columna)
        self.espai = Nombre(suffix=_(" % d'una línia"), singleStep=10)
        self.espai.setRange(0, 200)
        self.espai.setSpecialValueText(_("cap"))
        self.espai.setToolTip(_("Espai que es veu entre dues línies seguides. El fitxer no canvia."))
        f.addRow(_("Espai entre paràgrafs:"), self.espai)
        self.plega = Casella(_("Plega la capçalera YAML i els enllaços (Ctrl+Shift+Y)"))
        self.plega.setToolTip(_(
            "Només es veu el primer «---» i les claus de la capçalera. Es desplega mentre el cursor "
            "hi és (un clic a les claus hi entra). Dels enllaços [text](adreça) només es veu el text, "
            "llevat del que té el cursor. El fitxer no canvia."))
        f.addRow(self.plega)
        self.imatges = Casella(_("Mostra les imatges ![[…]] sota la línia"))
        self.imatges.setToolTip(_("El text no canvia: la imatge es veu sota la línia, dins dels marges."))
        f.addRow(self.imatges)
        self.titols = Casella(_("Amaga els # dels títols fora de la línia del cursor"))
        self.titols.setToolTip(_("Com a Obsidian: els # es tornen a veure quan el cursor és a la línia. El fitxer no canvia."))
        f.addRow(self.titols)
        self.format_ = Casella(_("Amaga els signes de format (** * ==) fora de la línia del cursor"))
        self.format_.setToolTip(_("Es veu la negreta, la cursiva i el ressaltat sense els signes; en entrar a la línia, hi tornen a ser. El fitxer no canvia."))
        f.addRow(self.format_)
        self.numeros = Casella(_("Mostra els números de línia"))
        self.numeros.setToolTip(_(
            "El número de cada línia del fitxer, al marge esquerre. Les línies que l'editor amaga "
            "(la separació entre paràgrafs, la capçalera plegada) no en tenen."))
        f.addRow(self.numeros)
        self.fons_grafic = Casella(_("Mostra el fons gràfic del tema, si en té"))
        self.fons_grafic.setToolTip(_("La pauta i la resplendor que es posen a Visualitza → Temes → Edita els temes…"))
        f.addRow(self.fons_grafic)
        f.addRow(QLabel(_("Ctrl++ i Ctrl+- canvien la mida mentre escrius; Ctrl+0 la restableix.")))
        pestanyes.addTab(editor, _("Editor"))

        # -- Escriptura
        escriptura = QWidget()
        f = QFormLayout(escriptura)
        self.tipografia = Casella(_("Tipografia automàtica: « » — … ’"))
        self.maquina = Casella(_("Mode màquina d'escriure (Ctrl+Shift+M)"))
        self.maquina_mode = Desplegable()
        self.maquina_mode.addItem(_("Salt: el text puja d'un cop quan s'arriba a baix"), SALT)
        self.maquina_mode.addItem(_("Línia fixa: s'escriu sempre al mig"), FIXA)
        self.maquina.toggled.connect(self.maquina_mode.setEnabled)
        self.enfocament = Casella(_("Mode enfocament (Ctrl+Shift+E)"))
        f.addRow(self.tipografia)
        f.addRow(self.maquina)
        f.addRow(_("&Desplaçament (F10):"), self.maquina_mode)
        for w in (self.enfocament,):
            f.addRow(w)
        pestanyes.addTab(escriptura, _("Escriptura"))

        # -- Corrector
        corrector = QWidget()
        f = QFormLayout(corrector)
        self.corrector = Casella(_("Revisa l'ortografia mentre escric (F7)"))
        self.idioma = Desplegable()
        self.idioma.addItem(_("El de la interfície"), "")
        for codi, nom in IDIOMES:
            self.idioma.addItem(nom, codi)
        f.addRow(self.corrector)
        f.addRow(_("Idioma per defecte:"), self.idioma)
        nota = QLabel(_("L'idioma del document o del projecte (idioma: a la capçalera) té prioritat. "
                        "També és el que es proposa per a un projecte nou."))
        nota.setWordWrap(True)
        paper(nota, "nota")
        f.addRow(nota)
        pestanyes.addTab(corrector, _("Corrector"))

        # -- Desat
        desat = QWidget()
        f = QFormLayout(desat)
        self.autodesat_actiu = Casella(_("Desa automàticament"))
        self.autodesat = Nombre(suffix=" s")
        self.autodesat.setRange(1, 60)
        self.autodesat_actiu.toggled.connect(self.autodesat.setEnabled)
        f.addRow(self.autodesat_actiu)
        f.addRow(_("Desa després de deixar d'escriure:"), self.autodesat)
        nota = QLabel(_(
            "Amb el desat automàtic, Noto desa sol quan deixes d'escriure aquesta estona, quan canvies "
            "de document i quan surts. Si l'apagues, només desa amb Ctrl+S, i en canviar de document o "
            "en sortir pregunta què fer amb els canvis. En tots dos casos es guarda una còpia de "
            "recuperació per si hi ha una fallada, i abans del primer desat de cada document se'n "
            "guarda una còpia a .versions/."
        ))
        nota.setWordWrap(True)
        paper(nota, "nota")
        f.addRow(nota)
        pestanyes.addTab(desat, _("Desat"))

        # -- Aparença
        aparenca = QWidget()
        f = QFormLayout(aparenca)
        self.tema = Desplegable()
        for codi, nom in temes.noms():
            self.tema.addItem(nom, codi)
        f.addRow(_("Tema:"), self.tema)
        nota = QLabel(_(
            "«Del sistema» fa servir els colors de l'escriptori; els altres són iguals a tot arreu. "
            "També es canvia a Visualitza → Temes, on es poden fer temes propis (Edita els temes…)."
        ))
        nota.setWordWrap(True)
        paper(nota, "nota")
        f.addRow(nota)
        self.mida_interficie = Nombre(suffix=" pt")
        self.mida_interficie.setRange(MIDA_MINIMA, MIDA_INTERFICIE_MAXIMA)
        self.mida_interficie.setToolTip(_(
            "La lletra dels menús, l'arbre del projecte, els panells i els diàlegs. "
            "La del text de l'editor es tria a la pestanya Editor."))
        f.addRow(_("Mida de la lletra de la interfície:"), self.mida_interficie)
        self.idioma_interficie = Desplegable()
        self.idioma_interficie.addItem(_("El del sistema"), i18n.SISTEMA)
        for codi, nom in i18n.IDIOMES.items():
            self.idioma_interficie.addItem(nom, codi)
        f.addRow(_("Idioma de la interfície:"), self.idioma_interficie)
        nota = QLabel(_(
            "S'aplica en tornar a obrir Noto. No canvia el corrector ni la tipografia, que segueixen "
            "l'idioma del projecte, ni els noms dels camps i de les carpetes."))
        nota.setWordWrap(True)
        paper(nota, "nota")
        f.addRow(nota)
        pestanyes.addTab(aparenca, _("Aparença"))

        # -- Barra d'eines
        self.barra = barra.PestanyaBarra(self._accions)
        pestanyes.addTab(self.barra, _("Barra"))

        # -- Recerca
        recerca = QWidget()
        f = QFormLayout(recerca)
        self.tots_els_fitxers = Casella(_("Mostra tots els fitxers del vault, també els de formats que Noto no coneix"))
        f.addRow(self.tots_els_fitxers)
        self.visor_intern = Casella(_("Obre els PDF i les imatges al panell de consulta"))
        f.addRow(self.visor_intern)
        nota = QLabel(_(
            "Si no, s'obren amb el programa del sistema, com els documents d'office. Des del menú "
            "contextual del vault sempre es pot triar on obrir-los."
        ))
        nota.setWordWrap(True)
        paper(nota, "nota")
        f.addRow(nota)
        self.cercadors = QPlainTextEdit()
        self.cercadors.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.cercadors.setToolTip(_("Un per línia: «Nom = adreça». %s és on va el text seleccionat."))
        f.addRow(QLabel(_("Cercadors de «Cerca a Internet» (menú del botó dret, amb text seleccionat):")))
        f.addRow(self.cercadors)
        defecte = QPushButton(_("Torna als cercadors de fàbrica"))
        defecte.clicked.connect(lambda: self.cercadors.setPlainText(CERCADORS_PER_DEFECTE))
        f.addRow(defecte)
        pestanyes.addTab(recerca, _("Recerca"))

        # -- Raspberry Pi (mode esclau)
        raspberry = QWidget()
        f = QFormLayout(raspberry)
        self.pi_adreca = QLineEdit()
        self.pi_adreca.setPlaceholderText(pi.ADRECA)
        f.addRow(_("Adreça de la Pi:"), self.pi_adreca)
        self.pi_usuari = QLineEdit()
        self.pi_usuari.setPlaceholderText(pi.USUARI)
        f.addRow(_("Usuari:"), self.pi_usuari)
        nota = QLabel(_(
            "Fitxer → Pi → Envia a la Pi deixa escriure el document obert a la Raspberry Pi, a la mateixa "
            "xarxa. L'adreça és el nom de la Pi (si el router el coneix) o la IP que mostra la Pi en "
            "el mode esclau; si no la troba, Noto la busca a la xarxa local i la desa aquí. La "
            "connexió és per SSH, amb les claus d'aquest ordinador."
        ))
        nota.setWordWrap(True)
        paper(nota, "nota")
        f.addRow(nota)
        pestanyes.addTab(raspberry, _("Raspberry Pi"))

        # -- Correu (còpia de seguretat, §36)
        self.pestanya_correu = QWidget()
        capsa = QVBoxLayout(self.pestanya_correu)
        self.correu = FormulariCorreu(prefs.compte_correu(), _("Deixa-la buida per no canviar-la")
                                      if prefs.compte_correu().complet() else "")
        self.boto_correu = Casella(_("Mostra el botó del sobre a la barra d'eines"))
        self.boto_correu.toggled.connect(lambda si: self.barra.posa(BOTO_CORREU, si))
        self.barra.canviada.connect(self._mira_boto_correu)
        capsa.addWidget(self.boto_correu)
        capsa.addWidget(self.correu)
        capsa.addStretch()
        pestanyes.addTab(self.pestanya_correu, _("Correu"))

        # -- Dreceres
        dreceres = QWidget()
        capsa = QVBoxLayout(dreceres)
        self.taula = QTableWidget(len(self._accions), 2)
        self.taula.setHorizontalHeaderLabels([_("Acció"), _("Drecera")])
        self.taula.verticalHeader().hide()
        self.taula.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.taula.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._editors_tecles: dict[str, QKeySequenceEdit] = {}
        for fila, (id_, nom, _defecte) in enumerate(self._accions):
            item = QTableWidgetItem(nom)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.taula.setItem(fila, 0, item)
            editor_ = QKeySequenceEdit()
            editor_.setClearButtonEnabled(True)
            editor_.setMaximumSequenceLength(1)
            self.taula.setCellWidget(fila, 1, editor_)
            self._editors_tecles[id_] = editor_
        capsa.addWidget(self.taula)
        nota = QLabel(_(
            "Fes clic a una drecera i prem les tecles noves. Si una acció en té més d'una, "
            "només se'n mostra la primera; si la canvies, es queda només la nova."
        ))
        nota.setWordWrap(True)
        paper(nota, "nota")
        capsa.addWidget(nota)
        pestanyes.addTab(dreceres, _("Dreceres"))

        botons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        botons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(
            lambda: self._mostra(Preferencies())
        )

        disposicio = QVBoxLayout(self)
        disposicio.addWidget(pestanyes)
        disposicio.addWidget(botons)
        self._mostra(prefs)
        if vista_previa is not None:
            for senyal in (
                self.familia.currentFontChanged, self.mida.valueChanged,
                self.columna.valueChanged, self.espai.valueChanged, self.tema.currentIndexChanged,
                self.plega.toggled, self.barra.canviada, self.mida_interficie.valueChanged,
            ):
                senyal.connect(lambda *_: self._vista_previa(self.valors()))
        vesteix_dialeg(self)

    def mostra_pestanya(self, nom: str) -> None:
        """Obre el diàleg per una pestanya: el nom de l'atribut que la té (`barra`)."""
        self.pestanyes.setCurrentWidget(getattr(self, nom))

    def _mostra(self, p: Preferencies) -> None:
        self._mostrades = p
        self.familia.setCurrentFont(QFont(p.font_familia) if p.font_familia else self._font_sistema)
        self.mida.setValue(p.font_mida or self._font_sistema.pointSize())
        # El selector mostra el nom real de la font; si no es toca, es conserva el valor.
        self._familia_mostrada = self.familia.currentFont().family()
        self._mida_mostrada = self.mida.value()
        self.columna.setValue(p.columna)
        self.espai.setValue(p.espai_paragrafs)
        self.plega.setChecked(p.plega_capcalera)
        self.imatges.setChecked(p.mostra_imatges)
        self.titols.setChecked(p.amaga_titols)
        self.format_.setChecked(p.amaga_format)
        self.numeros.setChecked(p.numeros_linia)
        self.fons_grafic.setChecked(p.fons_grafic)
        self.tipografia.setChecked(p.tipografia)
        self.maquina.setChecked(p.maquina_escriure)
        self.maquina_mode.setCurrentIndex(max(0, self.maquina_mode.findData(p.maquina_mode)))
        self.maquina_mode.setEnabled(p.maquina_escriure)
        self.enfocament.setChecked(p.enfocament)
        self.corrector.setChecked(p.corrector)
        i = self.idioma.findData(p.idioma)
        self.idioma.setCurrentIndex(i if i >= 0 else 0)
        self.autodesat.setValue(p.autodesat_s)
        self.autodesat_actiu.setChecked(p.autodesat)
        self.autodesat.setEnabled(p.autodesat)
        i = self.tema.findData(p.tema)
        self.tema.setCurrentIndex(i if i >= 0 else 0)
        # Com la mida de l'editor: es mostra la del sistema i, si no es toca, es conserva el 0.
        self.mida_interficie.setValue(p.mida_interficie or font_interficie_sistema().pointSize())
        self._mida_interficie_mostrada = self.mida_interficie.value()
        i = self.idioma_interficie.findData(p.idioma_interficie)
        self.idioma_interficie.setCurrentIndex(i if i >= 0 else 0)
        self.barra.mostra(p.barra_accions, p.barra_estil, p.barra_amb_text)
        self._mira_boto_correu()
        self.visor_intern.setChecked(p.visor_intern)
        self.tots_els_fitxers.setChecked(p.tots_els_fitxers)
        self.cercadors.setPlainText(p.cercadors)
        self.pi_adreca.setText(p.pi_adreca)
        self.pi_usuari.setText(p.pi_usuari)
        self._dreceres_mostrades = {}
        for id_, _nom, defecte in self._accions:
            text = p.dreceres.get(id_, text_de(defecte))
            primera = (tecles(text) or [QKeySequence()])[0]
            editor_ = self._editors_tecles[id_]
            editor_.blockSignals(True)
            editor_.setKeySequence(primera)
            editor_.blockSignals(False)
            self._dreceres_mostrades[id_] = (text, primera.toString(QKeySequence.SequenceFormat.PortableText))

    def _mira_boto_correu(self) -> None:
        """La casella diu el que hi ha a la pestanya Barra, que mana."""
        self.boto_correu.blockSignals(True)
        self.boto_correu.setChecked(self.barra.hi_es(BOTO_CORREU))
        self.boto_correu.blockSignals(False)

    def _dreceres(self, mostrades: Preferencies) -> dict[str, str]:
        """Les dreceres que no són les de fàbrica. Si no es toca una fila, es conserva el que hi havia."""
        defectes = {id_: text_de(d) for id_, _n, d in self._accions}
        resultat = {k: v for k, v in mostrades.dreceres.items() if k not in defectes}  # accions desconegudes
        for id_, editor_ in self._editors_tecles.items():
            text, primera = self._dreceres_mostrades[id_]
            ara = editor_.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
            final = text if ara == primera else ara
            if final != defectes[id_]:
                resultat[id_] = final
        return resultat

    def repetides(self) -> list[tuple[str, str, str]]:
        """(tecla, acció, acció) per a cada drecera que fan servir dues accions."""
        noms = {id_: nom.replace("&", "") for id_, nom, _d in self._accions}
        dreceres = self._dreceres(self._mostrades)
        vistes, repetides = {}, []
        for id_, _nom, defecte in self._accions:
            for d in tecles(dreceres.get(id_, text_de(defecte))):
                clau = d.toString(QKeySequence.SequenceFormat.PortableText)
                if clau in vistes:
                    repetides.append((d.toString(QKeySequence.SequenceFormat.NativeText), noms[vistes[clau]], noms[id_]))
                else:
                    vistes[clau] = id_
        return repetides

    def accept(self) -> None:
        if repetides := self.repetides():
            QMessageBox.warning(
                self, _("Dreceres repetides"),
                "\n".join(_("{}: «{}» i «{}»").format(*r) for r in repetides)
                + "\n\n" + _("Una drecera repetida no fa res. Canvia'n una abans d'acceptar."),
            )
            return
        super().accept()

    def valors(self) -> Preferencies:
        familia = self.familia.currentFont().family()
        mida = self.mida.value()
        p = Preferencies(
            font_familia=self._mostrades.font_familia if familia == self._familia_mostrada else familia,
            font_mida=self._mostrades.font_mida if mida == self._mida_mostrada else mida,
            columna=self.columna.value(),
            espai_paragrafs=self.espai.value(),
            plega_capcalera=self.plega.isChecked(),
            mostra_imatges=self.imatges.isChecked(),
            amaga_titols=self.titols.isChecked(),
            amaga_format=self.format_.isChecked(),
            numeros_linia=self.numeros.isChecked(),
            fons_grafic=self.fons_grafic.isChecked(),
            tipografia=self.tipografia.isChecked(),
            maquina_escriure=self.maquina.isChecked(),
            maquina_mode=self.maquina_mode.currentData(),
            enfocament=self.enfocament.isChecked(),
            corrector=self.corrector.isChecked(),
            idioma=self.idioma.currentData(),
            autodesat=self.autodesat_actiu.isChecked(),
            autodesat_s=self.autodesat.value(),
            tema=self.tema.currentData(),
            mida_interficie=(self._mostrades.mida_interficie
                             if self.mida_interficie.value() == self._mida_interficie_mostrada
                             else self.mida_interficie.value()),
            idioma_interficie=self.idioma_interficie.currentData(),
            barra_accions=self.barra.accions(),
            barra_estil=self.barra.valor_estil(),
            barra_amb_text=self.barra.amb_text(),
            visor_intern=self.visor_intern.isChecked(),
            tots_els_fitxers=self.tots_els_fitxers.isChecked(),
            cercadors=self.cercadors.toPlainText().strip(),
            pi_adreca=self.pi_adreca.text().strip() or pi.ADRECA,
            pi_usuari=self.pi_usuari.text().strip(),
            dreceres=self._dreceres(self._mostrades),
        )
        # «Restaura els valors per defecte» no esborra el compte (`_mostra` no el toca).
        p.posa_compte_correu(self.correu.compte())
        return p
