"""Finestra principal: arbre del projecte, editor i barra d'estat."""

from __future__ import annotations

import codecs
import gc
import hashlib
import html
import json
import os
import posixpath
import secrets
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path, PurePosixPath

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QFile, QFileSystemWatcher, QModelIndex, QObject, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction, QActionGroup, QDesktopServices, QFont, QIcon, QImage, QKeySequence, QPalette, QShortcut, QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QSizePolicy,
    QStackedWidget,
    QToolBar,
    QToolButton,
    QTreeWidgetItem,
    QTreeWidgetItemIterator,
    QVBoxLayout,
    QWidget,
)

from shiboken6 import isValid

from .. import APP_ID
from ..i18n import N_, _, ngettext
from ..nucli import anotacions as an
from ..nucli import aparicions as apr
from ..nucli import mencions as mn
from ..nucli import consulta as qy
from ..nucli import etiquetes as etq
from ..nucli import tasques as tq
from ..nucli import canvia_tasca as ct
from ..nucli import tasques_lectura
from ..nucli import esquema as esq
from ..nucli import escenes_ops as eo
from ..nucli import corrector as corr
from ..nucli import compilacio as comp
from ..nucli import format as fmt
from ..nucli import fitxer, gestio, sincronitzacio, versions
from ..nucli import metadades as md
from ..nucli import resum_pla
from ..nucli import safata as sf
from ..nucli import sinopsi as sn
from ..nucli import dades_projecte as dp
from ..nucli import cerca_projecte as cp
from ..nucli import cerca_web, cessio, cita, notes_peu, retall
from ..nucli import enllacos as enl
from ..nucli import paragrafs
from ..nucli import punts as pll
from ..nucli import revisio as rv
from ..nucli import vault as vlt
from ..nucli import vault_nou
from ..nucli import plantilles_vault as pv
from ..nucli import aplica_plantilla
from ..nucli import suggeriments as sg
from ..nucli import valors as vals
from ..nucli import taula as tl
from ..nucli import temes_propis as tp
from ..nucli import imatges as nucli_imatges
from ..nucli import clauer, copia_correu, idees, pi, portar, seccions
from ..nucli.preparat import Preparats
from ..nucli.cerca import Cercador, Opcions as OpcionsCerca
from ..nucli.capcalera import ClauNoInterpretada
from ..nucli.document import Document
from ..nucli.recompte import compta
from ..nucli.escenes import analitza
from ..nucli.fitxer import ConflicteExtern
from ..nucli.fitxer import codifica as fitxer_codifica
from ..nucli.noms import normalitza
from ..nucli.projecte import (
    MANUSCRIT,
    PLANTILLES,
    Capitol,
    CapitolTancat,
    CopiaEnConflicte,
    Element,
    Fitxa,
    NoEsProjecte,
    Projecte,
    clau_de_grup,
)
from ..nucli.recuperacio import Pendent, Recuperacio
from .barra_document import BarraDocument
from .barra_estat import BarraEstat
from .boto_nou import BotoNotaNova
from .sincronia import Sincronia
from .divisor import Divisor
from .portar import DialegPortar
from .carpeta_vault import DialegCarpetaVault
from .tria_idioma import DialegIdioma
from .arbre import (
    GRUP_MANUSCRIT, MIME_VAULT, ROL_CEDIT, ROL_CONFLICTES, ROL_ELEMENT, ROL_ESCENA, ROL_GRUP, ROL_VAULT, ArbreProjecte, nom_visible,
)
from .cerca import BarraCerca, a_utf16, de_utf16
from .cerca_projecte import PanellCercaProjecte
from . import revisio as revisio_ui
from .revisio import PanellMarques
from .aparicions import PanellAparicions
from . import punts as punts_ui
from .lateral_dret import Lateral
from . import mode_recerca
from .mencions import PanellMencions
from .carpetes import PanellCarpetes
from .etiquetes import TOTS_DOS, PanellEtiquetes
from .tasques import PanellTasques, omple_menu_tasca
from .esquema import PanellEsquema, buida_item
from .estil_panell import vesteix_caixa
from .config import carpeta_dades, config
from . import editor as editor_mod
from .editor import Editor
from .metadades import CAPITOL, PanellMetadades
from .outliner import (
    COL_DATA, COL_LLOC, COL_OBJECTIU, COL_PERSONATGES, COL_POV, COL_SINOPSI, COL_TITOL, PLA, Outliner
)
from .pla import DialegPeca
from .resum_pla import DialegResum
from .taula import TaulaResultats
from .temes_propis import DialegTemes
from .tira_taula import TiraTaula
from .paleta import Entrada, Paleta
from .pdf import pdf_de_html
from .correu import DialegCorreu, Enviament
from .pi import LliuramentPi, espera_la_pi
from .desades import buida_menu, demana_nom, omple_arbre
from .posicions import Composicio, Posicions
from .vault_nou import DialegVaultNou
from .vaults import Vaults
from .barra import AccioDeBarra, BARRA_PER_DEFECTE, accions_de, nom_icona, nom_net, parteix
from .preferencies import DialegPreferencies, Preferencies, font_interficie_sistema, tecles
from . import gestor_fitxers, icones, menus, temes, terminal
from .menus import submenus
from .ajuda import DialegAjuda, DialegQuantA, taula_dreceres, text_ajuda
from .compilacio import DialegCompila, resum_avisos
from .consulta import FitxerConsultat, Lloc, PanellConsulta
from .visor import FontPdf, pdf_disponible
from .xarxa import ImatgesXarxa
from .dades_projecte import DialegDadesProjecte
from .idees import DialegIdea
from .estadistiques import DialegEstadistiques
from .versions import DelDocument, DialegVersions, PanellVersions
from .projectes import CARPETA, NOU, OBRE, DialegNouProjecte, DialegProjectes, LlistaProjectes, clau_de_cami
from .un_cop import executa

ESPERA_RECOMPTE_MS = 300
# En documents grans, el recompte espera més, perquè es faci quan l'usuari
# s'atura i no mentre escriu (P8): 300 ms més 1,5 s per MB.
ESPERA_RECOMPTE_PER_MB_MS = 1500
# Un programa extern pot escriure un fitxer en diversos passos: s'espera que acabi.
ESPERA_CANVI_EXTERN_MS = 250
# L'arbre del vault (§19) es posa al dia quan fa aquesta estona que no hi ha canvis: copiar-hi
# molts fitxers d'una vegada el fa llegir un sol cop.
ESPERA_CANVI_VAULT_MS = 400
# A Windows, una carpeta vigilada no deixa moure ni canviar el nom de les que la contenen
# (tampoc des d'Obsidian): les carpetes llegides del vault es miren cada tant, per la data.
SONDEIG_VAULT_MS = 2000
VIGILA_VAULT = sys.platform != "win32"
# Cercant al vault mentre s'escriu, segons que val el que se n'ha llegit (§19): un vault gran
# no es recorre a cada tecla. Un canvi fet fora de Noto pot trigar això a sortir-hi.
VIGENCIA_VAULT = 3.0

# El diari (.fabula/diari.csv) s'apunta poc després de desar, no a cada desat automàtic.
ESPERA_DIARI_MS = 30_000
# Amb un document pendent d'enviar a la Pi (§29): cada quant es prova, i cada quants intents
# també es busca a la xarxa local (pot haver canviat d'adreça).
INTENT_PI_MS = 30_000
INTENTS_PER_CERCA = 4
# La llista de marques, si es veu, es refà quan fa aquesta estona que no s'escriu.
ESPERA_MARQUES_MS = 800
ESPERA_MENCIONS_MS = 250  # en canviar de document, abans que el panell de mencions el segueixi
# Preparar els textos en segon pla (§32): trossos d'aquesta durada, entre els quals la
# interfície respon.
TROS_PREPARACIO_MS = 15
# Si les mencions, les etiquetes o la cerca al vault es demanen abans que s'acabi, se n'hi acaba
# aquest temps de cop (un projecte petit ja n'hi té prou); si encara en queda, el panell espera la
# preparació (§32). Només el primer cop: mentre el panell ja espera, o mentre s'escriu, no.
ESPERA_PREPARACIO_MS = 100
# Les imatges de la xarxa que arriben seguides es pinten juntes (§6 bis).
ESPERA_IMATGES_MS = 150
# Desplaçar junts: mentre s'escriu, el panell segueix l'editor quan s'atura (§24).
ESPERA_SINCRONIA_MS = 300

# Mentre hi ha canvis sense desar, se'n guarda una còpia de recuperació com a molt
# cada tants mil·lisegons, encara que no es pari d'escriure (P4).
ESPERA_RECUPERACIO_MS = 5000

# El panell de metadades segueix el cursor (l'escena on és), però no a cada tecla.
ESPERA_PANELL_MS = 150

# Quants documents recorda Ves → Enrere.
MAX_HISTORIAL = 100
# Quants noms surten a la pregunta abans de retirar diverses entrades del vault.
MAX_NOMS_RETIRA = 10

# El grup de l'arbre que mostra el vault de recerca, si el projecte en té (§19).
VAULT_GRUP = "recerca"

# Amb les fletxes a l'arbre, s'obre el que queda seleccionat quan la tecla s'atura
# (mantenir-la premuda no obre tots els capítols del camí).
ESPERA_NAVEGACIO_MS = 120

# Amplada dels laterals quan es tornen a mostrar després d'haver-los plegat del tot.
AMPLADA_ARBRE = 260
AMPLADA_PANELL = 300

# La barra d'eines: identificadors d'accions; «|» és un separador i «>» empeny la resta
# cap a la dreta. Els botons dels laterals van a cada extrem, al costat del panell que
# obren. Es pot canviar a `[barra] accions` de noto.ini; `[barra] estil` és `icones`
# (per defecte), `icones_i_text` o `text`.
# Els panells del lateral dret (la clau també es desa a `finestra/panell_dret`).
PANELL_METADADES, PANELL_MENCIONS, PANELL_ETIQUETES = "metadades", "mencions", "etiquetes"
PANELL_TASQUES = "tasques"
PANELL_CARPETES = "carpetes"
PANELL_ESQUEMA = "esquema"
PANELL_VERSIONS = "versions"
# Els del lateral esquerre.
PANELL_ARBRE, PANELL_CERCA, PANELL_MARQUES, PANELL_APARICIONS = "arbre", "cerca", "marques", "aparicions"
PANELL_PUNTS = "punts"
# Cada grup de botons, separat i emmarcat, és un tema (com les seccions dels menús).
# El nom surt en passar per l'espai del grup; el decideix el primer botó del grup.
TEMES_BARRA = {
    "arbre": N_("Lateral esquerre"), "enrere": N_("Navega"), "endavant": N_("Navega"), "nou_capitol": N_("Crea"), "nova_fitxa": N_("Crea"), "nova_idea": N_("Crea"),
    "cerca": N_("Troba"), "cerca_projecte": N_("Troba"), "paleta": N_("Troba"), "outliner": N_("Vista"), "pla": N_("Vista"), "taula": N_("Taula i tasques"), "tasques": N_("Tasques"), "concentracio": N_("Vista"), "consulta": N_("Vista"),
    "desa_composicio": N_("Composició"), "restaura_composicio": N_("Composició"),
    "envia_copia_correu": N_("Còpia per correu"),
    "maquina_escriure": N_("Escriptura"), "enfocament": N_("Escriptura"),
    "corrector": N_("Llengua"), "tria_idioma": N_("Llengua"), "metadades": N_("Lateral dret"),
}
ESTIL_GRUP_BARRA = (
    "QFrame#grupBarra { background: palette(base); border: 1px solid palette(mid); border-radius: 6px; }"
    # El text d'un botó, com la seva icona: el fons és el del marc o, premut o amb el ratolí, el dels botons.
    "QFrame#grupBarra QToolButton { color: palette(text); }"
    "QFrame#grupBarra QToolButton:checked, QFrame#grupBarra QToolButton:hover, QFrame#grupBarra QToolButton:pressed"
    " { color: palette(button-text); }"
)
# El consell de cada botó: què fa (el títol és el text del menú, i la drecera s'hi afegeix).
CONSELLS_BARRA = {
    "desa_composicio": N_("Desa com ho tens ara (els documents, on ets, els panells i les mides); pregunta si vols "
                         "actualitzar la darrera composició que has fet servir o fer-ne una de nova"),
    "restaura_composicio": N_("Torna a la darrera composició que has fet servir; la fletxa obre la llista per "
                             "triar-ne una altra"),
    "envia_copia_correu": N_("Envia tot el projecte, comprimit, a la teva adreça de correu"),
    "corrector": N_("Activa o desactiva la correcció ortogràfica mentre s'escriu"),
    "tria_idioma": N_("Tria la llengua del corrector, per al document obert o per a tot el projecte"),
    "arbre": N_("Mostra o amaga el lateral esquerre, amb els capítols i les fitxes"),
    "metadades": N_("Mostra o amaga el lateral dret: les metadades del capítol i de l'escena, les mencions…"),
    "enrere": N_("Torna al document anterior, on eres; mantén-lo premut o fes-hi clic amb el botó dret per veure'n la llista"),
    "endavant": N_("Desfà l'últim Enrere; mantén-lo premut o fes-hi clic amb el botó dret per veure'n la llista"),
    "nou_capitol": N_("Crea un capítol després del seleccionat"),
    "nova_fitxa": N_("Crea una fitxa (personatge, lloc, nota…) a partir de la seva plantilla"),
    "nova_idea": N_("Apunta una idea a la carpeta d'idees, amb el document que llegeixes i el text seleccionat"),
    "cerca": N_("Cerca i substitueix al document obert"),
    "cerca_projecte": N_("Cerca a tots els capítols i fitxes, també el que no s'ha desat"),
    "paleta": N_("Troba qualsevol ordre o document escrivint-ne una part"),
    "outliner": N_("Tot el manuscrit en una taula: capítols, escenes i metadades"),
    "pla": N_("El llibre per les sinopsis: llegir-les seguides, editar-les i crear capítols i escenes"),
    "taula": N_("Els documents que troba una consulta, amb els camps que es triïn en columnes"),
    "tasques": N_("Les tasques («- [ ]») del projecte i del vault, al lateral dret"),
    "concentracio": N_("Pantalla completa, només amb el text"),
    "consulta": N_("Mostra o amaga un document, un PDF o una imatge per llegir mentre escrius"),
    "maquina_escriure": N_("La línia on s'escriu no arriba mai a baix de la pantalla"),
    "enfocament": N_("Atenua tot el text menys el paràgraf on és el cursor"),
}

CONSERVA, DESPRES = "conserva", "despres"
DESA, DESCARTA = "desa", "descarta"  # canvis sense desar, amb el desat automàtic apagat


@dataclass
class _Previa:
    """La vista prèvia de la taula: el que hi havia al panell de consulta i el que s'hi mostra."""
    abans: Lloc | None
    visible: bool  # el panell, a Visualitza
    es_veia: bool  # i de debò (en mode concentració, no)
    element: object = None
    posicio: int | None = None


class FinestraPrincipal(QMainWindow):
    def childEvent(self, event) -> None:
        vesteix_caixa(event)  # les preguntes i els avisos de Qt, amb l'aspecte dels altres diàlegs
        super().childEvent(event)

    def __init__(self, obre_darrer: bool = True):
        """Amb `obre_darrer` (el normal), en arrencar s'obre el darrer projecte o, si no n'hi
        ha, la llista de projectes. Sense, qui crea la finestra decideix què s'obre."""
        super().__init__()
        self.projecte: Projecte | None = None
        self.element: Element | None = None
        self._diccionaris: dict[str, corr.Diccionari | None] = {}
        self._paraules_projecte: set[str] = set()
        self._permet_tancat = False
        self._estadistiques: DialegEstadistiques | None = None  # no modal: només una
        self._avisat_conflicte = False
        self._resolent = False
        self._tancada = False
        self._items: dict[int, QTreeWidgetItem] = {}
        self.vault: Path | None = None  # el vault de recerca del projecte obert (§19)
        self._notes_vault: dict[Path, vlt.NotaVault] = {}  # les que s'han obert a l'editor
        self._index_vault: vlt.Index | None = None  # per resoldre els enllaços (es fa quan cal)
        self._textos_vault: vlt.Textos | None = None  # per cercar-hi (es llegeix quan cal)
        # Ves → Enrere / Endavant: (document, cursor) dels documents d'on s'ha sortit.
        self._enrere: list[tuple[Element, int]] = []
        # Porta al projecte (§22): el grup triat per a cada carpeta del vault, mentre la finestra és oberta.
        self._grups_portats: dict[str, str] = {}
        self._endavant: list[tuple[Element, int]] = []
        self._per_historial = False  # obrint un document de l'historial: no s'hi apunta

        self.arbre = ArbreProjecte()
        self.arbre.setHeaderLabels([_("Projecte"), _("Paraules")])
        self.arbre.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.arbre.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.arbre.header().setStretchLastSection(False)
        self.arbre.itemActivated.connect(lambda item, _col: self._item_activat(item, activat=True))
        self.arbre.itemClicked.connect(lambda item, _col: self._item_activat(item))
        self.arbre.itemExpanded.connect(self._desplega_vault)
        self.arbre.capitol_mogut.connect(self.mou_capitol)
        self.arbre.vault_mogut.connect(self.mou_al_vault)
        self.arbre.vault_moguts.connect(self.mou_diverses_al_vault)
        # A la cua: el gestor de fitxers espera la resposta fins que s'acaba el `dropEvent`.
        self.arbre.fitxers_deixats.connect(self.copia_al_vault, Qt.ConnectionType.QueuedConnection)
        self.arbre.vault_portat.connect(
            lambda entrada, grup: self.porta_al_projecte(entrada, MANUSCRIT if grup == GRUP_MANUSCRIT else grup))
        self._t_navega = QTimer(self, singleShot=True, interval=ESPERA_NAVEGACIO_MS)
        self._t_navega.timeout.connect(self.obre_seleccionat)
        self.arbre.navegat.connect(lambda _item: self._t_navega.start())
        self._menu_arbre_obert = False
        self.arbre.menu_demanat.connect(self._menu_arbre)
        # Supr a l'arbre mou a la paperera; a l'editor és la tecla de sempre.
        retira = QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.arbre)
        retira.setContext(Qt.ShortcutContext.WidgetShortcut)
        retira.activated.connect(self.retira_element)

        # Les imatges `![](https://…)`, llegides de la xarxa amb les imatges visibles i guardades
        # només a la memòria (§6 bis, P11): en arribar, es pinten totes juntes (`_t_imatges`).
        self.imatges_xarxa = ImatgesXarxa(self)
        # Còpia per correu: el que parla amb el sistema i amb la xarxa, que les proves substitueixen.
        self.clauer = clauer
        self.envia_correu = copia_correu.envia
        self._contrasenyes_correu: dict[str, str] = {}  # les d'aquesta sessió, per compte
        self._enviament: Enviament | None = None
        self._arribades: set[str] = set()
        self._t_imatges = QTimer(self, singleShot=True, interval=ESPERA_IMATGES_MS)
        self._t_imatges.timeout.connect(self._pinta_arribades)
        self.imatges_xarxa.arribada.connect(lambda url: self._arribades.add(url) or self._t_imatges.start())
        self._mostra_imatges_aplicat: bool | None = None
        self._tots_els_fitxers_aplicat: bool | None = None
        self.editor = Editor()
        self.editor.textChanged.connect(self._text_canviat)
        self.editor.escriptura_bloquejada.connect(self._demana_editar_tancat)
        self.editor.afegeix_al_diccionari.connect(self._afegeix_al_diccionari)
        self.editor.enllac_seguit.connect(lambda e, consulta: self.segueix_enllac(e, consulta=consulta))
        self.editor.idea_demanada.connect(lambda: self.nova_idea(consulta=False))
        self._mode_recerca = False  # Visualitza → Mode recerca: la part literària, amagada
        self._panell_abans_del_mode: str | None = None  # el del lateral dret, si el mode l'ha canviat
        self.editor.pot_portar = lambda: (self.projecte is not None and not self._mode_recerca
                                          and isinstance(self.element, vlt.NotaVault))
        self.editor.portar_demanat.connect(lambda: self.porta_seleccio(consulta=False))
        self.editor.text_per_deixar = self.enllac_per_deixar
        self.editor.resol_imatge = lambda desti: self.imatge_de(desti, self.element)
        self.editor.suggeriments = self.suggeriments_enllac
        self.editor.suggeriments_valor = self.suggeriments_valor
        self.editor.ressaltador.estat_desconegut = self._estat_desconegut
        self.editor.enllac_suggerit = self.enllac_suggerit
        self.editor.resol_imatge_md = lambda desti: self.imatge_markdown_de(desti, self.element)
        self.editor.menu_cerca = self.menu_cerca_web
        self.editor.url_seguit.connect(lambda url: self.obre_url(url))

        # Sense document obert, al mig de l'editor: crear-ne un (què, es tria al menú).
        self.boto_nou = BotoNotaNova(self.editor.viewport())
        self.boto_nou.omple = self.omple_menu_nou

        self.barra_cerca = BarraCerca(self.editor)
        self.barra_cerca.missatge.connect(lambda m: self.statusBar().showMessage(m, 3000))
        self.zona_editor = zona_editor = QWidget()
        capsa = QVBoxLayout(zona_editor)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        # Sobre l'editor, el nom del document i botons de la vista (com al panell de consulta).
        self.barra_document = BarraDocument()
        self.tira_taula = TiraTaula()  # si s'hi ha arribat des de la taula de resultats
        self.tira_taula.torna.connect(self.torna_a_la_taula)
        self.tira_taula.obre = lambda e: self._obre_de_carpeta(e.clau, e.posicio)
        capsa.addWidget(self.tira_taula)
        capsa.addWidget(self.barra_document)
        capsa.addWidget(self.editor, 1)
        capsa.addWidget(self.barra_cerca)

        self.panell = PanellMetadades()
        self.panell.canvi.connect(self._canvi_panell)
        self.panell.obre_tancat.connect(self._obre_tancat)
        self.panell.crea_fitxa.connect(self.crea_fitxa_del_panell)
        self.panell.estats_demanats.connect(self.dades_projecte)
        self.panell.origen_demanat.connect(self._segueix_origen)

        # El lateral esquerre: l'arbre o, mentre es fa servir, la cerca a tot el projecte.
        # Els textos del projecte i del vault preparats per cercar-hi, un sol cop per a la cerca,
        # les mencions i les etiquetes (§32); es preparen en segon pla en obrir el projecte.
        self._preparats = Preparats()
        self._preparacio = None  # el que queda per preparar (un generador), o None
        self._t_preparacio = QTimer(self, singleShot=True, interval=1)
        self._t_preparacio.timeout.connect(self._pas_preparacio)
        self.cerca_projecte = PanellCercaProjecte(preparats=self._preparats)
        self.cerca_projecte.font_textos = self._textos_per_cercar_al_panell
        self.cerca_projecte.obre.connect(self._obre_coincidencia)
        self.cerca_projecte.tanca.connect(self.tanca_cerca_projecte)
        self.cerca_projecte.substitueix.connect(self.substitueix_al_projecte)
        self.cerca_projecte.llegeix_desades = \
            lambda: self.posicions.consultes(self.projecte.arrel) if self.projecte is not None else []
        self.cerca_projecte.escriu_desades = \
            lambda dades: self.projecte is not None and self.posicions.recorda_consultes(self.projecte.arrel, dades)
        self.marques = PanellMarques()
        self.marques.font_textos = self._textos_de_marques
        self.marques.es_del_vault = lambda document: isinstance(document, (Path, vlt.NotaVault))
        self.marques.nom_de = self._nom_a_les_marques
        self.marques.obre.connect(self._obre_marca)
        self.marques.resol.connect(self._resol_des_del_panell)
        self.marques.resol_totes.connect(self.resol_totes)
        self.marques.tanca.connect(self.tanca_cerca_projecte)
        # Si es veu, la llista es refà quan s'atura d'escriure (es pot haver posat o tret una marca).
        self._t_marques = QTimer(self, singleShot=True, interval=ESPERA_MARQUES_MS)
        self._t_marques.timeout.connect(lambda: self._marques_visibles() and self.marques.refes())
        self.aparicions = PanellAparicions()
        self._cau_aparicions: dict[int, tuple] = {}  # id del capítol -> (fitxa, text, aparicions)
        self.aparicions.font_aparicions = self._aparicions_de
        self.aparicions.obre.connect(self._obre_aparicio)
        self.aparicions.tanca.connect(self.tanca_cerca_projecte)
        self._t_marques.timeout.connect(lambda: self._aparicions_visibles() and self.aparicions.refes())
        self.mencions = PanellMencions()
        self._posant_mencions = False
        self._obrint_mencio = False  # s'obre un document des del panell: no el segueix
        # El panell segueix el document obert, un moment després (les fletxes de l'arbre en
        # poden obrir molts seguits: només compta el darrer).
        self._t_mencions = QTimer(self, singleShot=True, interval=ESPERA_MENCIONS_MS)
        self._t_mencions.timeout.connect(self._segueix_document)
        self._cau_origen: tuple | None = None  # (element, origen, vault) → on pot ser ara la nota
        self._mencions = mn.Mencions(self._preparats)  # cada document preparat, mentre no canvia
        self._vault_mencions: list = []  # les notes del vault de la darrera vegada que s'han llegit
        self.mencions.font_mencions = self._mencions_de
        self.mencions.nom_de = self._nom_de_font
        self.mencions.obre.connect(self._obre_mencio)
        self.mencions.enllaca.connect(self.enllaca_mencions)
        self.mencions.tanca.connect(self.editor.setFocus)
        self.mencions.del_document.connect(lambda: self.mostra_mencions(self.element))
        # Mentre s'escriu, només canvia el document obert: el vault no es torna a mirar.
        self._t_marques.timeout.connect(lambda: self._mencions_visibles() and self.mencions.refes())
        self.etiquetes = PanellEtiquetes()
        self._etiquetes = etq.Index(self._preparats)  # les de cada document, mentre no canvia
        self._vault_etiquetes: list = []  # les notes del vault de la darrera vegada que s'han llegit
        self._etiquetes_refetes = False  # `mostra_etiquetes`: si en mostrar el panell ja s'han comptat
        self.etiquetes.font_etiquetes = self._etiquetes_de
        self.etiquetes.del_vault = lambda font: isinstance(font, Path)
        self.etiquetes.cerca.connect(self._cerca_etiqueta)
        self.etiquetes.tanca.connect(self.editor.setFocus)
        self.tasques = PanellTasques()
        self._tasques = tq.Index(self._preparats)  # les de cada document, mentre no canvia
        self._tasques_refetes = False  # `mostra_tasques`: si en mostrar el panell ja s'han llegit
        self.tasques.font_tasques = self._tasques_de
        self.tasques.nom_de = self._nom_a_les_marques
        self.tasques.obre.connect(self._obre_tasca)
        self.tasques.tanca.connect(self.editor.setFocus)
        self.tasques.omple_menu = self._menu_tasca
        self.tasques.opcions_canviades.connect(self._recorda_tasques)
        self._t_marques.timeout.connect(lambda: self._tasques_visibles() and self.tasques.refes())
        self.carpetes = PanellCarpetes(self._preparats)
        self.carpetes.font_textos = lambda ambit, rellegeix: self._textos_per_cercar(ambit, escrivint=not rellegeix)
        self.carpetes.de_la_cerca = self._trobats_a_la_cerca
        self.carpetes.obre.connect(self._obre_de_carpeta)
        self.carpetes.cerca.connect(self._cerca_carpeta)
        self.carpetes.tanca.connect(self.editor.setFocus)
        self._t_marques.timeout.connect(lambda: self._carpetes_visibles() and self.carpetes.refes())
        self._t_marques.timeout.connect(lambda: self._etiquetes_visibles() and self.etiquetes.refes())
        self.esquema = PanellEsquema()
        self._cau_esquema: tuple[str, esq.Esquema] | None = None  # (text, esquema) del document obert
        self.esquema.font_esquema = self._esquema_de
        self.esquema.ves.connect(self._ves_a_linia)
        self.esquema.mou.connect(self.mou_seccio)
        self.esquema.tanca.connect(self.editor.setFocus)
        self._t_marques.timeout.connect(lambda: self._esquema_visible() and self._refes_esquema())
        self.versions = PanellVersions()
        self.versions.font_versions = self._versions_de
        self.versions.recupera.connect(self._recupera_del_panell)
        self.versions.fes.connect(self._instantania_del_panell)
        self.versions.tanca.connect(self.editor.setFocus)
        self._t_marques.timeout.connect(self._refes_versions)
        # El lateral esquerre, com el dret: una barra de botons i, a sota, el panell triat. L'arbre
        # és el de partida; els altres botons passen per la mateixa acció que el menú.
        self.esquerra = Lateral(nom="esquerre")
        self.esquerra.afegeix(PANELL_ARBRE, self.arbre, "lateral_arbre", _("Arbre del projecte"))
        self.esquerra.afegeix(PANELL_CERCA, self.cerca_projecte, "cerca_projecte", _("Cerca a tot el projecte"),
                              accio=lambda: self.mostra_cerca_projecte())
        self.esquerra.afegeix(PANELL_MARQUES, self.marques, "lateral_marques",
                              _("Marques: revisió, notes per a mi i coses per fer"), accio=lambda: self.mostra_marques())
        self.punts = punts_ui.PanellPunts()  # els punts de llibre dels PDF (§38)
        self.punts.font_punts = self._grups_de_punts
        self.punts.obre.connect(lambda punt, focus: self.ves_al_punt(punt, focus))
        self.punts.obre_document.connect(self._obre_pdf_de_punts)
        self.punts.esborra.connect(self.esborra_punts)
        self.punts.canvia_nom.connect(self.canvia_nom_punt)
        self.punts.enllaca.connect(self.enllaca_punt)
        self.punts.tanca.connect(self.tanca_cerca_projecte)
        self.esquerra.afegeix(PANELL_PUNTS, self.punts, "punts_de_llibre", _("Punts de llibre dels PDF"),
                              accio=lambda: self.mostra_punts())
        self.esquerra.afegeix(PANELL_APARICIONS, self.aparicions, "lateral_aparicions",
                              _("On surt la fitxa al manuscrit"), accio=self._boto_aparicions)

        self.divisor = Divisor()
        self.divisor.addWidget(self.esquerra)
        # L'editor i l'outliner comparteixen el lloc central (Visualitza → Outliner).
        self.outliner = Outliner()
        self.outliner.canvi.connect(self._canvi_outliner)
        self.outliner.obre.connect(self._obre_des_de_outliner)
        self.outliner.fila_canviada.connect(self.actualitza_panell)
        self.outliner.nova_peca.connect(self.nova_peca)
        self.outliner.peca_moguda.connect(self.mou_peca)
        self.outliner.desfer_demanat.connect(self.desfes_moviment)
        self.outliner.obre_de_la_safata.connect(self.obre_de_la_safata)
        self.outliner.menu_safata_demanat.connect(self._obre_menu_safata)
        self._moviments: list[sf.Moviment] = []  # del Pla: els que es poden desfer
        self._desfets: list[sf.Moviment] = []  # i refer
        self.outliner.menu_demanat.connect(lambda pos: (m := self.menu_outliner()) and executa(m, pos))
        self.pila = QStackedWidget()
        self.pila.addWidget(zona_editor)
        self.pila.addWidget(self.outliner)
        self.pila.currentChanged.connect(lambda _i: self.actualitza_panell())
        # I la taula de resultats (Visualitza → Taula de resultats, §16 quater).
        self.taula = TaulaResultats(self._preparats)
        self.taula.font_textos = self._textos_per_la_taula
        self.taula.obre.connect(self._obre_de_la_taula)
        self.taula.previa.connect(self._previsualitza)
        self._previa: _Previa | None = None  # el panell de consulta mostra la fila triada de la taula
        self.taula.b_previa.setChecked(config().value("finestra/taula_previa", False) not in (False, "false"))
        self.taula.b_previa.toggled.connect(self._commuta_previa)
        self.pila.currentChanged.connect(lambda _i: self.taula_visible() or self._acaba_previa())
        self.taula.a_la_cerca.connect(self.taula_a_la_cerca)
        self.taula.avis.connect(lambda text: self.statusBar().showMessage(text, 8000))
        self.cerca_projecte.a_la_taula.connect(self.cerca_a_la_taula)
        self.taula.llegeix_desades = \
            lambda: self.posicions.taules(self.projecte.arrel) if self.projecte is not None else []
        self.taula.escriu_desades = \
            lambda dades: self.projecte is not None and self.posicions.recorda_taules(self.projecte.arrel, dades)
        self._t_marques.timeout.connect(lambda: self.taula_visible() and self.taula.refes())
        self.pila.addWidget(self.taula)
        # El panell de consulta (només lectura) va al costat o a sota de l'editor (P7).
        self.consulta = PanellConsulta()
        # El mateix document a l'editor i al panell es desplacen junts (`_sincronitza`).
        self._sincronia = Sincronia()
        self._sincronitzant = False
        # Mentre s'escriu (l'editor ha canviat i caldria refer-ne l'índex), quan s'atura.
        self._t_sincronia = QTimer(self, singleShot=True, interval=ESPERA_SINCRONIA_MS)
        self._t_sincronia.timeout.connect(lambda: self._sincronitza(True, ara=True))
        self.editor.verticalScrollBar().valueChanged.connect(lambda: self._sincronitza(True))
        for vista in (self.consulta.editor, self.consulta.lectura):
            vista.verticalScrollBar().valueChanged.connect(lambda _v, vista=vista: self._sincronitza(False, vista))
        self.consulta.tanca.connect(lambda: self.a_consulta.isChecked() and self.a_consulta.trigger())
        self.consulta.nomes_lectura.connect(lambda: self.statusBar().showMessage(
            _("El panell de consulta és només per llegir: s'escriu a l'editor."), 4000))
        self.consulta.editor.enllac_seguit.connect(
            lambda e, consulta: self.segueix_enllac(e, self.consulta.element, consulta=consulta, des_del_panell=True))
        # A la lectura (§24), un clic segueix l'enllaç al mateix panell; Ctrl+clic, a l'editor.
        self.consulta.lectura.enllac_seguit.connect(
            lambda e, ctrl: self.segueix_enllac(e, self.consulta.element, consulta=not ctrl, des_del_panell=True))
        self.consulta.font_tasques = self._font_tasques_de_la_lectura
        self.consulta.lectura.omple_menu_tasca = self._menu_tasca
        self.consulta.lectura.tasca_seguida.connect(lambda e: self._obre_tasca(e, True))
        self._t_marques.timeout.connect(self.consulta.refresca_tasques)
        self.consulta.navega.connect(lambda enrere: self.consulta_enrere() if enrere else self.consulta_endavant())
        self.consulta.historial_canviat.connect(self._actualitza_historial_consulta)
        self.consulta.obre_fora.connect(lambda cami: self.obre_fora(cami))
        self.consulta.obre_url.connect(lambda url: self.obre_url(url))
        self.consulta.deixa.connect(lambda: self._recorda_fitxer_consultat())
        for vista in (self.consulta.editor, self.consulta.lectura, self.consulta.epub, self.consulta.visor):
            vista.idea_demanada.connect(lambda: self.nova_idea(consulta=True))
        self.consulta.editor.pot_portar = lambda: (self.projecte is not None and not self._mode_recerca
                                                   and isinstance(self.consulta.element, vlt.NotaVault))
        self.consulta.editor.portar_demanat.connect(lambda: self.porta_seleccio(consulta=True))
        self.consulta.editor.resol_imatge = lambda desti: self.imatge_de(desti, self.consulta.element)
        self.consulta.editor.resol_imatge_md = lambda desti: self.imatge_markdown_de(desti, self.consulta.element)
        # Les imatges de la xarxa d'una pàgina HTML, com les de Markdown: només visibles (P11).
        self.consulta.epub.resol_xarxa = lambda url: (self.imatges_xarxa.imatge(url)
                                                      if self.prefs.mostra_imatges else None)
        self.consulta.editor.menu_cerca = self.consulta.visor.menu_cerca = self.menu_cerca_web
        self.consulta.visor.punt_triat.connect(lambda punt: self.ves_al_punt(punt))
        self.consulta.visor.punt_esborrat.connect(lambda punt: self.esborra_punts([punt]))
        self.consulta.canvia.connect(self._punts_al_visor)
        self.consulta.visor.zona_triada.connect(lambda i, zona: self.retalla_a_la_nota(i, zona))
        self.consulta.lectura.menu_cerca = self.consulta.epub.menu_cerca = self.menu_cerca_web
        self.centre = Divisor()
        self.centre.addWidget(self.pila)
        self.centre.addWidget(self.consulta)
        self._ordena_centre(False)
        self.consulta.hide()
        self.divisor.addWidget(self.centre)
        # El lateral dret: una barra de botons i, a sota, el panell triat (metadades, mencions…).
        self.dret = Lateral()
        self.dret.afegeix(PANELL_METADADES, self.panell, "panell_metadades", _("Metadades del capítol i de l'escena"))
        self.dret.afegeix(PANELL_MENCIONS, self.mencions, "mencions",
                          _("Mencions: els enllaços que porten al document i on se'n parla sense enllaç"))
        self.dret.afegeix(PANELL_ETIQUETES, self.etiquetes, "etiquetes",
                          _("Etiquetes del projecte i del vault"))
        self.dret.afegeix(PANELL_TASQUES, self.tasques, "tasques", _("Tasques del projecte i del vault"))
        self.dret.afegeix(PANELL_ESQUEMA, self.esquema, "esquema", _("Esquema: els títols del document"))
        self.dret.afegeix(PANELL_CARPETES, self.carpetes, "carpetes",
                          _("Carpetes dinàmiques: els documents agrupats pel valor d'un camp"))
        self.dret.afegeix(PANELL_VERSIONS, self.versions, "historic",
                          _("Instantànies: les versions anteriors del document"))
        self.dret.posa(config().value("finestra/panell_dret", PANELL_METADADES, str) or PANELL_METADADES)
        self.dret.canviat.connect(self._panell_dret_canviat)
        self.divisor.addWidget(self.dret)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setCollapsible(1, False)
        self.divisor.setSizes([AMPLADA_ARBRE, 820, AMPLADA_PANELL])
        # Arrossegar el divisor fins a plegar un lateral és com amagar-lo des del menú.
        self.divisor.splitterMoved.connect(lambda *_a: self._lateral_plegat())
        # Doble clic a una nansa: l'arbre s'ajusta al text, el panell torna a la seva amplada, i
        # l'editor i la consulta es reparteixen el lloc.
        self.divisor.doble_clic.connect(self._doble_clic_divisor)
        self.centre.doble_clic.connect(lambda _i: self.reparteix_centre())
        self._amplada_abans_ajust: tuple[int, int] | None = None  # (abans, ajustada)
        self.setCentralWidget(self.divisor)

        self.barra_estat = BarraEstat(self)  # a l'esquerra, els selectors de projecte i de composició
        self.setStatusBar(self.barra_estat)
        self.l_paraules = QLabel()
        self.l_paraules.setMinimumWidth(self.fontMetrics().horizontalAdvance("000.000 paraules") + 16)
        self.l_paraules.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.l_cedit = QLabel()  # la icona del document cedit a la Pi, davant de l'estat
        self.l_cedit.hide()
        self.l_estat = QLabel()
        # La llengua del corrector; un clic passa a la del diccionari següent (`idioma:` a la capçalera).
        self.b_idioma = QToolButton(autoRaise=True, focusPolicy=Qt.FocusPolicy.NoFocus)
        self.b_idioma.clicked.connect(self.canvia_idioma_corrector)
        self.b_idioma.hide()
        # El desplaçament de la màquina d'escriure, com a Phileas; un clic el canvia.
        self.b_maquina = QToolButton(autoRaise=True, focusPolicy=Qt.FocusPolicy.NoFocus)
        self.b_maquina.clicked.connect(self.canvia_maquina_mode)
        # Només amb el mode recerca: diu que hi ha coses amagades, i un clic les torna.
        self.b_mode_recerca = QToolButton(autoRaise=True, focusPolicy=Qt.FocusPolicy.NoFocus)
        self.b_mode_recerca.setText(_("Mode recerca"))
        self.b_mode_recerca.setToolTip(_("La part literària del projecte és amagada. Un clic la torna a mostrar."))
        self.b_mode_recerca.clicked.connect(lambda: self.a_mode_recerca.trigger())
        self.b_mode_recerca.hide()
        self.statusBar().addPermanentWidget(self.b_mode_recerca)
        self.statusBar().addPermanentWidget(self.b_maquina)
        self.statusBar().addPermanentWidget(self.b_idioma)
        self.statusBar().addPermanentWidget(self.l_cedit)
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
        self._t_panell = QTimer(self, singleShot=True, interval=ESPERA_PANELL_MS)
        self._t_panell.timeout.connect(self.actualitza_panell)
        self.editor.cursorPositionChanged.connect(self._t_panell.start)
        self.editor.cursorPositionChanged.connect(self._marca_esquema)

        # P3: el fitxer obert es vigila, i també es comprova en tornar a la finestra.
        self._vigilant = QFileSystemWatcher(self)
        self._vigilant.fileChanged.connect(lambda _c: self._t_extern.start())
        self._vigilant.directoryChanged.connect(lambda _c: self._t_extern.start())
        self._t_extern = QTimer(self, singleShot=True, interval=ESPERA_CANVI_EXTERN_MS)
        self._t_extern.timeout.connect(self.comprova_canvis_externs)
        # §19: les carpetes del vault que l'arbre ja ha llegit es tornen a llegir si canvien.
        self._vigilant_vault = QFileSystemWatcher(self)
        self._vigilant_vault.directoryChanged.connect(lambda _c: self._t_vault.start())
        self._t_vault = QTimer(self, singleShot=True, interval=ESPERA_CANVI_VAULT_MS)
        self._t_vault.timeout.connect(self.actualitza_arbre_vault)
        self._dates_vault: dict[Path, int] = {}  # sense vigilant: la data de cada carpeta llegida
        self._t_sondeig_vault = QTimer(self, interval=SONDEIG_VAULT_MS)
        self._t_sondeig_vault.timeout.connect(self._sondeja_vault)
        # Mode esclau (§29): el document que és a la Pi (un com a molt) o que és pendent
        # d'enviar-hi (`_pi_pendent`, l'identificador de l'enviament).
        self._pi_pendent: str | None = None
        self._pi_cami = None
        self._pi_titol = ""
        self._pi_intents = 0
        self._pi_error = ""  # el darrer que s'ha dit a la barra d'estat en no poder-lo lliurar
        self._lliurament: LliuramentPi | None = None  # l'intent que hi ha en marxa
        self._t_pi = QTimer(self, singleShot=True, interval=INTENT_PI_MS)
        self._t_pi.timeout.connect(self._prova_de_lliurar)
        self.base_pi: list[str] | None = None  # l'ordre ssh; les proves hi posen «sh -c»
        self.port_aparella = pi.PORT_APARELLA  # les proves hi posen el d'un servidor fals
        self.carpeta_pi = pi.CARPETA
        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._estat_aplicacio)

        self.projectes = LlistaProjectes(config())
        self.posicions = Posicions(carpeta_dades() / "posicions.json")
        self.posicions.avisa = self._avisa_noto_json
        self.vaults = Vaults(carpeta_dades() / "vaults.json", self.posicions)
        self.carpeta_temes = carpeta_dades() / "temes"
        self._llegeix_temes()
        self.prefs = Preferencies.llegeix()  # abans de les accions: diuen quina barra s'ha de fer
        self._accions()
        self.aplica_preferencies()
        estat_divisor = config().value("finestra/divisor")
        if isinstance(estat_divisor, QByteArray):
            self.divisor.restoreState(estat_divisor)
        self.outliner.restaura_columnes(config().value("finestra/outliner_columnes"))
        self.outliner.posa_vista(config().value("finestra/outliner_vista"))
        for accio_, clau, giny in self._laterals():
            accio_.blockSignals(True)
            accio_.setChecked(config().value(clau, True) not in (False, "false"))
            accio_.blockSignals(False)
            giny.setVisible(accio_.isChecked())
        self.a_barra.blockSignals(True)
        self.a_barra.setChecked(config().value("finestra/barra", True) not in (False, "false"))
        self.a_barra.blockSignals(False)
        self.barra.setVisible(self.a_barra.isChecked())
        lectura = config().value("finestra/consulta_lectura", False) not in (False, "false")
        self._posa_mode_lectura(lectura)
        a_sota = config().value("finestra/consulta_a_sota", False) not in (False, "false")
        self.a_consulta_a_sota.setChecked(a_sota)
        # Abans de restaurar les mides, que són per l'ordre dels panells.
        self._ordena_centre(config().value("finestra/consulta_primer", False) not in (False, "false"))
        estat_centre = config().value("finestra/centre")
        if isinstance(estat_centre, QByteArray):
            self.centre.restoreState(estat_centre)
        self.centre.setOrientation(Qt.Orientation.Vertical if a_sota else Qt.Orientation.Horizontal)
        self.consulta.hide()  # fins que s'hi posi un document
        self.editor.font_canviada.connect(self._font_canviada)
        self._actualitza_titol()
        self.resize(1200, 800)
        cfg = config()
        geometria = cfg.value("finestra/geometria")
        if isinstance(geometria, QByteArray):
            self.restoreGeometry(geometria)
        darrer = cfg.value("projecte/darrer")
        if obre_darrer and darrer and (Path(str(darrer)) / "projecte.md").is_file():
            QTimer.singleShot(0, lambda: self.projecte is None and self.obre_projecte(Path(str(darrer))))
        elif obre_darrer:
            # Sense cap projecte per obrir: la llista de projectes, per triar-ne o crear-ne un.
            QTimer.singleShot(0, lambda: self.projecte is None and self.isVisible() and self.mostra_projectes())
        QTimer.singleShot(0, self._avisa_tema_que_falta)  # després d'obrir el projecte, que també diu coses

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

        def accio(id_, text, dreceres, fn, checkable=False):
            a = QAction(text, self, checkable=checkable)
            a.setObjectName(id_)
            a.setShortcuts(tecles(*dreceres))
            a.triggered.connect(fn)
            self.addAction(a)  # també funciona amb el menú amagat
            self.accions[id_] = a
            return a

        S = QKeySequence.StandardKey

        # On va cada acció, als menús: `noto/ui/menus.py`.
        # -- Fitxer
        fitxer = self.menuBar().addMenu(_("&Fitxer"))
        accio("nou_projecte", _("&Nou projecte…"), [], self.nou_projecte)
        accio("projectes", _("&Projectes…"), ["Ctrl+Shift+O"], lambda: self.mostra_projectes())
        accio("obre_projecte", _("&Obre la carpeta d'un projecte…"), ["Ctrl+Alt+Shift+O"], self._dialeg_obre)
        self.m_recents = QMenu(_("Projectes &recents"), self)
        self.m_preferits = QMenu(_("Projectes pre&ferits"), self)
        self.m_recents.aboutToShow.connect(lambda: self._omple_menu_projectes(self.m_recents, self.projectes.recents))
        self.m_preferits.aboutToShow.connect(
            lambda: self._omple_menu_projectes(self.m_preferits, self.projectes.preferits)
        )
        self.a_preferit = accio(
            "preferit", _("Projecte pr&eferit"), [], self._commuta_preferit, checkable=True
        )
        self.a_preferit.setEnabled(False)
        self.a_desa_com = accio("desa_projecte_com", _("Desa el projecte &com…"), [S.SaveAs, "Ctrl+Shift+S"],
                                self.desa_projecte_com)
        self.a_envia_copia = accio("envia_copia_correu", _("&Envia una còpia del projecte per correu"), [],
                                   lambda: self.envia_copia_correu())
        self.a_tanca_projecte = accio("tanca_projecte", _("&Tanca el projecte"), ["Ctrl+Shift+W"],
                                      self.tanca_projecte)
        accio("desa", _("&Desa"), [S.Save], lambda: self.desa())
        self.a_tanca_document = accio("tanca_document", _("&Tanca el document"), [S.Close, "Ctrl+W"],
                                      lambda: self.tanca_document())
        accio("exporta_document", _("E&xporta el document…"), [], self.exporta_document)
        self.editor.accio_exporta = self.accions["exporta_document"]
        # Mode esclau (§29): el document obert s'escriu a la Raspberry Pi i hi torna sol.
        self.a_envia_pi = accio("envia_pi", _("Envia a la &Pi (mode esclau)"), [], self.envia_a_la_pi)
        self.a_recupera_pi = accio("recupera_pi", _("Recupera de la P&i"), [], self.recupera_de_la_pi)
        self.a_recupera_pi.setEnabled(False)
        self.a_cancella_pi = accio("cancella_pi", _("&Cancel·la la cessió a la Pi…"), [], self.cancella_cessio)
        self.a_cancella_pi.setEnabled(False)
        self.a_ves_al_cedit = accio("ves_al_cedit", _("&Ves al document cedit"), [], self.ves_al_cedit)
        self.a_ves_al_cedit.setEnabled(False)
        accio("aparella_pi", _("&Aparella amb la Pi…"), [], self.aparella_amb_la_pi)
        # Al botó dret de l'editor, el candau del capítol (no tanca el document). Al panell de
        # consulta no: no s'hi edita. Una fitxa o una nota del vault no en tenen.
        self.a_candau = QAction(self)
        self.a_candau.setObjectName("candau")
        self.a_candau.triggered.connect(lambda: self.commuta_candau())
        self.editor.accio_candau = self._accio_candau
        # On era el focus abans d'obrir un menú: les operacions d'escena (§27) actuen sobre el
        # cursor de l'editor si hi era, i si no, sobre la selecció de l'arbre o de l'outliner.
        self._focus_a_l_editor = False
        QApplication.instance().focusChanged.connect(self._focus_canviat)
        self.a_instantania = accio("instantania", _("Desa una &instantània"), ["Ctrl+Alt+S"],
                                   lambda: self.desa_instantania())
        self.a_versions = accio("versions", _("&Versions anteriors…"), ["Ctrl+Alt+V"],
                                lambda: self.mostra_versions())
        self.a_exporta_resum = accio("exporta_resum", _("Exporta el &resum del llibre…"), [], self.exporta_resum)
        self.a_compila = accio("compila", _("Co&mpila el manuscrit…"), ["Ctrl+Shift+X"], self.compila)
        self.a_retira_conflicte = accio(
            "retira_conflicte", _("Mou la còpia en conflic&te a la paperera…"), [], self.retira_conflicte
        )
        self.a_retira_conflicte.setEnabled(False)
        accio("surt", _("&Surt"), [S.Quit], self.close)

        # -- Edita
        edita = self.menuBar().addMenu(_("&Edita"))
        accio("cerca", _("&Cerca…"), [S.Find],
              lambda: self.consulta.mostra_cerca() if self._en_consulta() else self.barra_cerca.mostra())
        accio("substitueix", _("&Substitueix…"), [S.Replace], lambda: self.barra_cerca.mostra(substitueix=True))
        accio("cerca_seguent", _("Cerca la se&güent"), [S.FindNext],
              lambda: self.consulta.cerca_seguent() if self._en_consulta() else self.barra_cerca.seguent())
        accio("cerca_anterior", _("Cerca l'&anterior"), [S.FindPrevious],
              lambda: self.consulta.cerca_seguent(enrere=True) if self._en_consulta()
              else self.barra_cerca.seguent(enrere=True))
        self.a_cerca_projecte = accio("cerca_projecte", _("Cerca a tot el &projecte…"), ["Ctrl+Shift+I"],
                                      lambda: self.mostra_cerca_projecte())
        self.a_cerca_projecte.setEnabled(False)
        self.a_substitueix_projecte = accio(
            "substitueix_projecte", _("Substitueix a tot el pro&jecte…"), ["Ctrl+Alt+H"],
            lambda: self.mostra_cerca_projecte(substitueix=True))
        self.a_substitueix_projecte.setEnabled(False)
        accio("negreta", _("&Negreta\t**"), ["Ctrl+B"], lambda: self.editor.commuta_format(fmt.NEGRETA))
        accio("cursiva", _("C&ursiva\t*"), ["Ctrl+I"], lambda: self.editor.commuta_format(fmt.CURSIVA))
        accio("suggeriments", _("Mostra els &suggeriments"), ["Ctrl+Space"], self.mostra_suggeriments)
        # Com Phileas (`ed_move_par`): el paràgraf del cursor, o els de la selecció (§4 bis).
        accio("mou_paragraf_amunt", _("&Mou el paràgraf amunt"), ["Alt+Up"], lambda: self.mou_paragraf(-1))
        accio("mou_paragraf_avall", _("Mou el paràgraf a&vall"), ["Alt+Down"], lambda: self.mou_paragraf(1))
        self.a_tipografia = accio(
            "tipografia", _("&Tipografia automàtica (« » — … ’)"), [],
            lambda v: self._canvia_preferencia("tipografia", v), checkable=True,
        )
        self.a_corrector = accio(
            "corrector", _("Corrector &ortogràfic"), ["F7"],
            lambda v: self._canvia_preferencia("corrector", v), checkable=True,
        )
        self.a_idioma_corrector = accio(
            "idioma_corrector", _("Canvia la &llengua del corrector"), ["Shift+F7"],
            self.canvia_idioma_corrector,
        )
        accio("tria_idioma", _("Tria la llen&gua del corrector…"), [], self.tria_idioma)
        self.a_tancat = accio("edita_tancat", _("Perm&et editar el capítol bloquejat…"), [],
                              self._demana_editar_tancat)
        accio("preferencies", _("&Preferències…"), ["Ctrl+,"], self._dialeg_preferencies)

        # -- Marques (noto/nucli/anotacions.py)
        self.m_marques = marques = self.menuBar().addMenu(_("&Marques"))
        for seccio, llista in (
            (_("Revisió"), (
                (an.AFEGIT, _("&Afegeix text\t{++ ++}"), "Ctrl+Shift+A"),
                (an.TRET, _("&Treu text\t{-- --}"), "Ctrl+Shift+B"),
                (an.SUBSTITUCIO, _("&Substitueix\t{~~ ~> ~~}"), "Ctrl+Shift+R"),
                (an.COMENTARI, _("&Comentari\t{>> <<}"), "Ctrl+Shift+C"),
                (an.RESSALT, _("&Ressalta\t{== ==}"), "Ctrl+Shift+H"),
            )),
            (_("Per a mi"), (
                (an.NOTA, _("&Nota per a mi\t%% %%"), "Ctrl+Shift+K"),
                (an.TODO, _("T&ODO"), "Ctrl+Shift+T"),
                (an.DUBTE, _("&Dubte\t[?]"), "Ctrl+Shift+D"),
            )),
        ):
            for tipus, text, drecera in llista:
                accio(f"marca_{tipus}", text, [drecera], lambda _v=False, t=tipus: self.marca(t))
        self.a_llista_marques = accio("llista_marques", _("&Llista de marques…"), ["Ctrl+Alt+M"],
                                      lambda: self.mostra_marques())
        self.a_llista_marques.setEnabled(False)
        self.a_punts = accio("punts_de_llibre", _("&Punts de llibre…"), [], lambda: self.mostra_punts())
        self.a_punts.setEnabled(False)
        accio("marca_seguent", _("Marca s&egüent"), ["Ctrl+Alt+N"], lambda: self.salta_marca(1))
        accio("marca_anterior", _("Marca a&nterior"), ["Ctrl+Alt+P"], lambda: self.salta_marca(-1))
        accio("accepta_marca", _("Accepta o tan&ca la marca"), ["Ctrl+Alt+A"],
              lambda: self.resol_marca(True))
        accio("rebutja_marca", _("Re&butja el canvi"), ["Ctrl+Alt+R"], lambda: self.resol_marca(False))
        accio("nota_peu", _("&Insereix una nota al peu\t[^1]"), ["Ctrl+Alt+F"], lambda: self.nota_peu())
        accio("salta_nota", _("&Ves a la nota o torna al text"), ["Ctrl+Shift+F"], lambda: self.salta_nota())
        accio("renumera_notes", _("&Renumera les notes"), [], lambda: self.renumera_notes())
        self.editor.menu_marques = marques

        # -- Projecte
        projecte = self.menuBar().addMenu(_("&Projecte"))
        self.accions_projecte = [
            accio("dades_projecte", _("&Dades del projecte…"), [], self.dades_projecte),
            accio("estadistiques", _("&Estadístiques…"), [], lambda: self.mostra_estadistiques()),
            accio("separa_paragrafs", _("&Separa els paràgrafs amb una línia buida…"), [],
                  lambda: self.separa_paragrafs()),
        ]
        self.accions_projecte += [
            accio("vault_recerca", _("&Vault de recerca…"), [], self.tria_vault),
            accio("nou_vault", _("Nou vault de &recerca…"), [], self.nou_vault),
            accio("treu_vault", _("Deixa de fer servir el va&ult"), [], self.treu_vault),
            accio("etiquetes", _("E&tiquetes…"), ["Ctrl+Alt+E"], lambda: self.mostra_etiquetes()),
            accio("tasques", _("Tas&ques…"), ["Ctrl+Alt+X"], lambda: self.mostra_tasques()),
            accio("carpetes", _("Car&petes dinàmiques…"), ["Ctrl+Alt+C"], lambda: self.mostra_carpetes()),
        ]
        self.accions_projecte += [
            accio("nou_capitol", _("Capítol &nou…"), [S.New], self.nou_capitol),
            accio("nova_fitxa", _("&Fitxa nova…"), ["Ctrl+Shift+N"], lambda: self.nova_fitxa()),
            accio("nova_idea", _("&Idea nova…"), ["Ctrl+Alt+I"], lambda: self.nova_idea()),
        ]
        for vista in (self.editor, self.consulta.editor, self.consulta.lectura, self.consulta.epub,
                      self.consulta.visor):
            vista.accio_idea = self.accions["nova_idea"]
        # Idees i cites: el que es recull mentre es llegeix (Edita › Recerca).
        self.consulta.visor.accio_cita = self.consulta.epub.accio_cita = accio(
            "cita_a_la_nota", _("Ci&ta a la nota"), ["Ctrl+Alt+Q"], lambda: self.cita_a_la_nota())
        self.consulta.visor.accio_enllac = accio(
            "enllac_a_la_nota", _("&Enllaça aquí a la nota"), [], lambda: self.enllaca_a_la_nota())
        self.consulta.visor.accio_punt = accio(
            "punt_de_llibre", _("Afegeix un &punt de llibre aquí"), ["Ctrl+D"], lambda: self.afegeix_punt())
        # Retallar una zona del PDF: l'acció és del visor (n'és l'estat); aquí, la drecera i el menú.
        zona = self.consulta.visor.a_zona
        zona.setShortcuts(tecles())
        self.addAction(zona)
        self.accions["retalla_zona"] = zona
        self.accions_escena = [
            accio("escena_nova", _("&Escena nova…"), [], lambda: self.escena_nova()),
            accio("divideix_escena", _("&Divideix l'escena aquí…"), [], lambda: self.divideix_escena()),
            accio("mou_escena_capitol", _("Mou l'escena a un &altre capítol…"), [],
                  lambda: self.mou_escena_a_capitol()),
            accio("divideix_capitol", _("Divideix el &capítol en aquesta escena…"), [],
                  lambda: self.divideix_capitol()),
            accio("uneix_capitol", _("&Uneix amb el capítol següent…"), [], lambda: self.uneix_capitol()),
            accio("metadades_escena", _("Metadades de &l'escena…"), [], lambda: self.mostra_metadades_escena()),
        ]
        self.accions_projecte += self.accions_escena
        # Les que actuen sobre l'escena del cursor, al menú del botó dret de l'editor.
        self.editor.accions_escena = [self.accions[i] for i in (
            "escena_nova", "divideix_escena", "mou_escena_capitol", "metadades_escena")]
        # Només amb un capítol a l'editor: una fitxa o una nota del vault no tenen escenes.
        self.editor.te_escenes = lambda: isinstance(self.element, Capitol)
        self.accions_projecte += [
            accio("canvia_titol", _("Canvia el &títol…"), ["F2"], self.canvia_titol),
            accio("aparicions", _("&On surt la fitxa…"), ["Ctrl+Alt+U"], lambda: self.mostra_aparicions()),
            accio("mencions", _("Me&ncions del document…"), ["Ctrl+Alt+B"], lambda: self.mostra_mencions()),
            # Mouen l'escena seleccionada (o la del cursor, a l'editor) o, si no, el capítol (§27).
            accio("mou_amunt", _("Mou a&munt"), ["Alt+Shift+Up"], lambda: self.mou_capitol_pas(-1)),
            accio("mou_avall", _("Mou a&vall"), ["Alt+Shift+Down"], lambda: self.mou_capitol_pas(1)),
            accio("retira", _("Mou a la pape&rera…"), [], self.retira_element),
        ]
        # A la fitxa o la nota oberta (§19 quater); també al botó dret de l'editor.
        self.m_aplica_plantilla = QMenu(_("Aplica una &plantilla"), self)
        self.m_aplica_plantilla.setToolTipsVisible(True)
        self.m_aplica_plantilla.setEnabled(False)
        self.m_aplica_plantilla.aboutToShow.connect(self._omple_menu_aplica_plantilla)
        self.editor.menu_plantilla = self.m_aplica_plantilla
        self.m_plantilles = QMenu(_("Edita la &plantilla"), self)
        self.m_plantilles.setEnabled(False)
        self.m_plantilles.aboutToShow.connect(self._omple_menu_plantilles)
        self.accions_projecte += [self.a_compila, self.a_exporta_resum, self.a_desa_com, self.a_envia_copia, self.a_tanca_projecte, self.a_tanca_document]
        for a in self.accions_projecte:
            a.setEnabled(False)

        # -- Visualitza
        vista = self.menuBar().addMenu(_("&Visualitza"))
        self.a_outliner = accio(
            "outliner", _("&Outliner"), ["Ctrl+Shift+L"], self.mostra_outliner, checkable=True
        )
        self.a_outliner.setEnabled(False)
        self.a_pla = accio("pla", _("&Pla del llibre"), ["Ctrl+Alt+Shift+P"], self.mostra_pla)
        self.a_pla.setIconText(_("Pla"))
        self.a_pla.setEnabled(False)
        self.a_taula = accio(
            "taula", _("Taula de &resultats"), ["Ctrl+Alt+Y"], self.mostra_taula, checkable=True
        )
        self.a_taula.setIconText(_("Taula"))  # el text del botó de la barra
        self.a_taula.setEnabled(False)
        self.a_concentracio = accio(
            "concentracio", _("Mode &concentració"), ["F11"], self._concentracio, checkable=True
        )
        self.a_mode_recerca = accio(
            "mode_recerca", _("&Mode recerca"), [], self.mostra_mode_recerca, checkable=True
        )
        self.a_mode_recerca.setEnabled(False)
        self.a_plega_capcalera = accio(
            "plega_capcalera", _("Plega la capçalera &YAML i els enllaços"), ["Ctrl+Shift+Y"],
            lambda v: self._canvia_preferencia("plega_capcalera", v), checkable=True,
        )
        self.a_mostra_imatges = accio(
            "mostra_imatges", _("Mostra les &imatges"), [],
            lambda v: self._canvia_preferencia("mostra_imatges", v), checkable=True,
        )
        self.a_mostra_imatges.toggled.connect(self._consell_imatges)
        self.a_amaga_titols = accio(
            "amaga_titols", _("Amaga els # dels &títols"), [],
            lambda v: self._canvia_preferencia("amaga_titols", v), checkable=True,
        )
        self.a_amaga_format = accio(
            "amaga_format", _("Amaga els signes de &format (** * ==)"), [],
            lambda v: self._canvia_preferencia("amaga_format", v), checkable=True,
        )
        self.a_numeros_linia = accio(
            "numeros_linia", _("N&úmeros de línia"), [],
            lambda v: self._canvia_preferencia("numeros_linia", v), checkable=True,
        )
        self.a_fons_grafic = accio(
            "fons_grafic", _("Fo&ns gràfic del tema"), [],
            lambda v: self._canvia_preferencia("fons_grafic", v), checkable=True,
        )
        self.a_tots_els_fitxers = accio(
            "tots_els_fitxers", _("Mostra tots els fitxers del va&ult"), [],
            lambda v: self._canvia_preferencia("tots_els_fitxers", v), checkable=True,
        )
        # A l'outliner, si es veu; si no, a l'arbre del projecte.
        accio("plega_tot", _("Ple&ga-ho tot"), [], lambda: self.plega_tot(True))
        accio("desplega_tot", _("&Desplega-ho tot"), [], lambda: self.plega_tot(False))
        self.a_barra = accio(
            "barra_eines", _("&Barra d'eines"), [], self._mostra_barra, checkable=True
        )
        accio("personalitza_barra", _("Personalitza la barra d'eines…"), [], self.personalitza_barra)
        self.a_arbre = accio(
            "arbre", _("&Arbre del projecte"), ["F8"], self._mostra_arbre, checkable=True
        )
        self.a_panell = accio(
            "metadades", _("&Panell lateral dret (metadades, mencions)"), ["F9"], self._mostra_panell, checkable=True
        )
        accio("esquema", _("Esque&ma del document"), ["Ctrl+Alt+O"], lambda: self.mostra_esquema())
        self.a_consulta = accio(
            "consulta", _("Panell de co&nsulta"), [], self._mostra_consulta, checkable=True
        )
        self.a_consulta.setEnabled(False)
        self.a_consulta_a_sota = accio(
            "consulta_a_sota", _("Panell de consulta a dalt o a &sota"), [], self._consulta_a_sota,
            checkable=True,
        )
        self.a_consulta_costat = accio(
            "consulta_costat", _("Panell de consulta a l'altre &costat"), [],
            lambda: self.mou_consulta(vertical=False),
        )
        self.a_consulta_dalt_baix = accio(
            "consulta_dalt_baix", _("Panell de consulta a &dalt o a baix"), [],
            lambda: self.mou_consulta(vertical=True),
        )
        self.a_consulta_lectura = accio(
            "consulta_lectura", _("Panell de consulta en mode &lectura"), [], self._consulta_lectura,
            checkable=True,
        )
        # El botó de la capçalera del panell només canvia el mode del que s'hi veu; el del menú
        # també hi posa el document de l'editor. Es marquen tots dos alhora (`_posa_mode_lectura`).
        self.a_lectura_panell = QAction(self.a_consulta_lectura.text().replace("&", ""), self, checkable=True)
        self.a_lectura_panell.setObjectName("consulta_lectura")  # la icona
        self.a_lectura_panell.triggered.connect(self._posa_mode_lectura)
        # L'identificador (la clau de la drecera) es queda: el nom és Veure.
        accio("llegeix_document", _("&Veure"), ["Ctrl+Alt+L"], self.llegeix_document)
        # Sobre l'editor: Veure (el llibre obert), les imatges, els números de línia i, al final,
        # només una creu, com una pestanya.
        self.barra_document.posa_accions(
            self.accions["llegeix_document"], self.a_mostra_imatges, self.a_numeros_linia, self.a_tanca_document,
            icones={self.accions["llegeix_document"]: "veure", self.a_tanca_document: "tanca"})
        self.editor.accio_lectura = self.accions["llegeix_document"]  # al panell no: ja hi és
        # El cicle a l'inrevés: el document del panell, a l'editor (si no hi és ja).
        self.a_obre_consulta = accio("obre_consulta_a_editor", _("Obre a l'&editor"), [],
                                     self.obre_consulta_a_editor)
        self.consulta.editor.accio_obre_editor = self.consulta.lectura.accio_obre_editor = self.a_obre_consulta
        # Exportar el document del panell (un .md: no un PDF ni una imatge), al seu botó dret.
        self.a_exporta_consulta = QAction(_("E&xporta el document…"), self)
        self.a_exporta_consulta.triggered.connect(
            lambda: isinstance(self.consulta.element, Element) and self.exporta_document(self.consulta.element))
        self.consulta.editor.accio_exporta = self.consulta.lectura.accio_exporta = self.a_exporta_consulta
        # L'historial del panell: Alt+← i Alt+→ amb el teclat al panell (`PanellConsulta.eventFilter`).
        accio("consulta_enrere", _("Enrere al panell de consulta"), [], self.consulta_enrere)
        accio("consulta_endavant", _("Endavant al panell de consulta"), [], self.consulta_endavant)
        # El mateix document a l'editor i al panell: es desplacen junts (`_sincronitza`).
        self.a_sincronia = accio("sincronitza_consulta", _("Desplaça &junts l'editor i el panell"), [],
                                 self._commuta_sincronia, checkable=True)
        self.a_sincronia.setChecked(config().value("finestra/consulta_sincronitzada", True) not in (False, "false"))
        self._consell_sincronia(self.a_sincronia.isChecked())
        self.consulta.posa_accions(self.accions["consulta_enrere"], self.accions["consulta_endavant"],
                                   self.accions["retalla_zona"],
                                   self.a_obre_consulta, self.a_sincronia, self.a_lectura_panell,
                                   self.a_consulta_costat, self.a_consulta_dalt_baix)
        self._actualitza_historial_consulta()
        self.consulta.canvia.connect(self._actualitza_obre_consulta)
        self.consulta.canvia.connect(self._ruta_consulta)
        self.consulta.titol.seguit.connect(self.ves_a_ruta)
        self.barra_document.titol.seguit.connect(self.ves_a_ruta)
        self.consulta.canvia.connect(self._alinea_consulta)
        self._actualitza_obre_consulta()
        accio("desa_composicio", _("Desa la &composició…"), ["Ctrl+Alt+K"], self.desa_composicio)
        accio("desa_composicio_com", _("Desa la composició co&m a…"), [], self.desa_composicio_com)
        accio("restaura_composicio", _("&Restaura la composició"), ["Ctrl+Alt+J"], lambda: self.restaura_composicio())
        # També a la fletxa del botó de la barra d'eines.
        self.m_composicions = QMenu(_("Composicions &desades"), self)
        self.m_composicions.setToolTipsVisible(True)
        self.m_composicions.aboutToShow.connect(self._omple_menu_composicions)
        self.m_projectes = QMenu(self)
        self.m_projectes.setToolTipsVisible(True)
        self.m_projectes.aboutToShow.connect(self._omple_menu_selector_projectes)
        self.barra_estat.posa_menus(self.m_projectes, self.m_composicions)
        self.a_maquina = accio(
            "maquina_escriure", _("Mode &màquina d'escriure"), ["Ctrl+Shift+M"],
            lambda v: self._canvia_preferencia("maquina_escriure", v), checkable=True,
        )
        self.a_maquina_mode = accio(
            "maquina_mode", _("Canvia el despla&çament: salt, fixa, clàssic"), ["F10"], self.canvia_maquina_mode,
        )
        self.a_enfocament = accio(
            "enfocament", _("Mode &enfocament"), ["Ctrl+Shift+E"],
            lambda v: self._canvia_preferencia("enfocament", v), checkable=True,
        )
        # Ctrl++ (teclat català: la tecla «+»), Ctrl+= (teclats on «+» va amb majúscules)
        # i la del sistema.
        accio("amplia_lletra", _("Amp&lia la lletra"), [S.ZoomIn, "Ctrl++", "Ctrl+=", "Ctrl+Shift+="],
              lambda: self.editor.canvia_mida(1))
        accio("redueix_lletra", _("Re&dueix la lletra"), [S.ZoomOut], lambda: self.editor.canvia_mida(-1))
        accio("mida_original", _("Mida o&riginal"), ["Ctrl+0"], self.editor.restableix_mida)
        grup_tema = QActionGroup(self)
        self.accions_tema = {}
        for codi, _nom in temes.noms_de_fabrica():  # els de l'usuari, a `_omple_temes`
            a = accio(f"tema_{codi}", temes.nom_accio(codi), [],
                      lambda _v=False, codi=codi: self._canvia_preferencia("tema", codi), checkable=True)
            grup_tema.addAction(a)
            self.accions_tema[codi] = a
        accio("edita_temes", _("&Edita els temes…"), [], self.edita_temes)

        # -- Ves
        ves = self.menuBar().addMenu(_("&Ves"))
        accio("paleta", _("&Paleta d'ordres…"), ["Ctrl+P", "Ctrl+Shift+P"], lambda: self.mostra_paleta())
        accio("ves_a", _("Ves a un &document…"), ["Ctrl+O"], lambda: self.mostra_paleta(documents=True))
        accio("ves_a_arbre", _("Ves a l'&arbre del projecte"), ["Ctrl+1"], self.ves_a_arbre)
        self.a_consulta_document = accio(
            "consulta_document", _("&Consulta un document…"), ["Ctrl+Shift+J"],
            lambda: self.mostra_paleta(documents=True, consulta=True),
        )
        self.a_consulta_document.setEnabled(False)
        accio("ves_a_consulta", _("Ves al panell de c&onsulta"), ["Ctrl+2"], self.ves_a_consulta)
        accio("ves_a_pagina", _("Ves a la pà&gina del PDF…"), ["Ctrl+Alt+G"], self.ves_a_pagina)
        accio("segueix_enllac", _("&Segueix l'enllaç"), ["Alt+Return"], lambda: self.segueix_enllac())
        accio("enrere", _("&Enrere"), [S.Back], self.enrere)
        accio("endavant", _("E&ndavant"), [S.Forward], self.endavant)
        # També a la barra del document, a l'esquerra del nom, amb la llista de l'historial.
        self.barra_document.posa_navegacio(self.accions["enrere"], self.accions["endavant"])
        for id_, pila in (("enrere", self._enrere), ("endavant", self._endavant)):
            self._menu_historial(self.barra_document.boto(self.accions[id_]), pila, id_ == "enrere")

        # -- Ajuda (l'últim de la barra)
        ajuda = self.menuBar().addMenu(_("&Ajuda"))
        accio("ajuda", _("&Ajuda d'ús…"), [S.HelpContents, "F1"], self.mostra_ajuda)
        accio("quant_a", _("&Quant a Noto…"), [], self.mostra_quant_a)
        accio("quant_a_qt", _("Quant a Q&t…"), [], lambda: QMessageBox.aboutQt(self))

        menus.omple({"fitxer": fitxer, "edita": edita, "marques": marques, "projecte": projecte,
                     "visualitza": vista, "ves": ves, "ajuda": ajuda}, self.accions,
                    {"recents": self.m_recents, "preferits": self.m_preferits, "plantilles": self.m_plantilles,
                     "aplica_plantilla": self.m_aplica_plantilla, "composicions": self.m_composicions})
        self._grup_tema = grup_tema
        self.m_temes = next(m for m in submenus(self.menuBar()).values() if self.accions["edita_temes"] in m.actions())
        self.m_temes.insertActions(self.accions["edita_temes"], list(self.accions_tema.values()))
        self._fi_temes = self.m_temes.insertSeparator(self.accions["edita_temes"])
        self.m_temes.insertSeparator(self._fi_temes)  # els de l'usuari hi van al mig; sense, se'n veu un de sol

        self._crea_barra()

        # Les de fàbrica, per tornar-hi i per saber què ha canviat l'usuari.
        self.dreceres_defecte = {
            id_: [d.toString(QKeySequence.SequenceFormat.PortableText) for d in a.shortcuts()]
            for id_, a in self.accions.items()
        }
        self._omple_temes()

        sortir = QAction(self)
        sortir.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        sortir.triggered.connect(self._escapa)
        self.addAction(sortir)

    # ------------------------------------------------------------ barra d'eines

    def _crea_barra(self) -> None:
        """Botons sota el menú amb les accions principals: les mateixes accions del menú (P9),
        agrupats per temes (Crea, Troba, Vista, Escriptura) i amb els laterals als extrems."""
        self.barra = QToolBar(_("Barra d'eines"), self)
        self.barra.setObjectName("barra")
        self.barra.setMovable(False)
        self.barra.setFloatable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.barra)
        self.barra.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.barra.customContextMenuRequested.connect(self._menu_barra)
        self._barra_feta = None
        self._omple_barra()

    def _menu_barra(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction(self.accions["personalitza_barra"].text())
        if executa(menu, self.barra.mapToGlobal(pos)) is not None:
            QTimer.singleShot(0, self.personalitza_barra)  # el clic ha d'haver acabat: refà la barra

    def _omple_barra(self) -> None:
        """Els botons que diuen les preferències. Si no han canviat, no fa res."""
        p = self.prefs
        demanada = (p.barra_accions, p.barra_estil, p.barra_amb_text)
        if demanada == self._barra_feta:
            return
        self._barra_feta = demanada
        for a in self.barra.actions():  # la d'abans: l'acció de cada giny se l'endú en esborrar-se
            self.barra.removeAction(a)
            a.deleteLater()
        for boto in getattr(self, "botons_barra", {}).values():
            if isinstance(boto.defaultAction(), AccioDeBarra):
                boto.defaultAction().deixa()
        S = Qt.ToolButtonStyle
        estil = {"text": S.ToolButtonTextOnly, "icones_i_text": S.ToolButtonTextBesideIcon}.get(
            p.barra_estil, S.ToolButtonIconOnly)
        ids, amb_text = accions_de(p.barra_accions), parteix(p.barra_amb_text)
        self.botons_barra: dict[str, QToolButton] = {}
        self._grups_barra: list[QFrame] = []
        self._accions_grups_barra: dict[QFrame, QAction] = {}
        grups: list[list[str]] = [[]]
        for id_ in ids:
            if id_ in ("|", ">"):
                grups.append([id_] if id_ == ">" else [])
            elif id_ in self.accions and not any(id_ in g for g in grups):
                grups[-1].append(id_)
        primer = True
        for grup in grups:
            if grup and grup[0] == ">":
                espai = QWidget()
                espai.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                self.barra.addWidget(espai)
                grup = grup[1:]
                primer = True
            if not grup:
                continue
            if not primer:
                espai = QWidget()
                espai.setFixedWidth(10)
                self.barra.addWidget(espai)
            primer = False
            marc = QFrame()
            marc.setObjectName("grupBarra")
            marc.setToolTip(_(TEMES_BARRA[grup[0]]) if grup[0] in TEMES_BARRA else "")
            capsa = QHBoxLayout(marc)
            capsa.setContentsMargins(2, 2, 2, 2)
            capsa.setSpacing(1)
            for id_ in grup:
                a = self.accions[id_]
                boto = icones.BotoIcona()  # la icona, del color de la barra: la de l'acció és la del menú
                if id_ not in BARRA_PER_DEFECTE:
                    a = AccioDeBarra(a, boto)
                boto.setObjectName(f"barra_{id_}")
                boto.setDefaultAction(a)
                boto.setAutoRaise(True)
                boto.setToolButtonStyle(S.ToolButtonTextBesideIcon if id_ in amb_text and estil == S.ToolButtonIconOnly else estil)
                boto.setIconSize(self.barra.iconSize())
                capsa.addWidget(boto)
                self.botons_barra[id_] = boto
            self._accions_grups_barra[marc] = self.barra.addWidget(marc)
            self._grups_barra.append(marc)
        for id_, pila in (("enrere", self._enrere), ("endavant", self._endavant)):
            if (boto := self.botons_barra.get(id_)) is not None:
                self._menu_historial(boto, pila, id_ == "enrere")
        if (boto := self.botons_barra.get("restaura_composicio")) is not None:
            boto.setMenu(self.m_composicions)
            boto.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self._actualitza_historial()
        self._pinta_icones()
        self._mode_a_la_barra()

    def _menu_historial(self, boto: QToolButton, pila: list, enrere: bool) -> None:
        """Mantenir premut el botó (o el botó dret) mostra els documents de l'historial, el més
        recent a dalt; triar-ne un hi va directament, com a Obsidian."""
        menu = QMenu(boto)

        def omple() -> None:
            menu.clear()
            for n, (element, _pos) in enumerate(reversed(pila), start=1):
                accio_ = menu.addAction(element.titol.replace("&", "&&"), lambda n=n: self._salta_historial(n, enrere))
                accio_.setToolTip(element.relatiu)
                accio_.setEnabled(element.cami.exists())

        menu.aboutToShow.connect(omple)
        boto.setMenu(menu)
        boto.setPopupMode(QToolButton.ToolButtonPopupMode.DelayedPopup)
        boto.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        boto.customContextMenuRequested.connect(lambda pos: pila and menu.exec(boto.mapToGlobal(pos)))

    def _salta_historial(self, passos: int, enrere: bool = True) -> bool:
        """Va `passos` documents enrere (o endavant) d'un sol cop: els del mig passen a l'altra pila."""
        de, cap_a = (self._enrere, self._endavant) if enrere else (self._endavant, self._enrere)
        passos = min(passos, len(de))
        if passos <= 1:
            return self._navega_historial(de, cap_a)
        # Com si es fes un pas cada vegada: a l'altra pila, primer el d'ara i després els del mig.
        abans = (list(de), list(cap_a))
        if self.element is not None:
            cap_a.append((self.element, self.editor.textCursor().position()))
        for _ in range(passos - 1):
            cap_a.append(de.pop())
        if self._navega_historial(de, cap_a, apunta_actual=False):
            return True
        de[:], cap_a[:] = abans
        self._actualitza_historial()
        return False

    def _actualitza_historial(self) -> None:
        """Enrere i Endavant, actius només si hi ha on anar."""
        if "enrere" in self.accions:
            self.accions["enrere"].setEnabled(bool(self._enrere))
            self.accions["endavant"].setEnabled(bool(self._endavant))

    def _pinta_icones(self) -> None:
        """Les icones i els marcs dels grups, del color del tema (es tornen a pintar si canvia)."""
        if not hasattr(self, "botons_barra"):
            return
        menus.pinta(self.menuBar(), self.accions)  # els botons de la barra i dels panells en tenen una de pròpia
        # De la cerca a la taula de resultats, i al revés.
        for boto, nom in ((self.cerca_projecte.b_taula, "taula"), (self.taula.b_cerca, "cerca_projecte")):
            boto.setIcon(icones.icona(nom, QApplication.palette().color(QPalette.ColorRole.WindowText)))
        self.l_cedit.setPixmap(icones.icona(
            icones.CEDIT, QApplication.palette().color(QPalette.ColorRole.WindowText)).pixmap(16, 16))
        self.barra_estat.pinta(QApplication.palette().color(QPalette.ColorRole.WindowText))
        self.taula.b_previa.setIcon(icones.icona(
            "veure", QApplication.palette().color(QPalette.ColorRole.WindowText),
            QApplication.palette().color(QPalette.ColorRole.HighlightedText)))
        # La de l'aplicació: en arrencar, la de la finestra encara no ha rebut la del tema.
        # El color del text, perquè el marc té el fons del text; premut, el botó té el fons
        # dels botons i la icona, el seu color (un tema de l'usuari els pot tenir ben diferents).
        pal = QApplication.palette()
        color = pal.color(QPalette.ColorRole.Text)
        premuda = pal.color(QPalette.ColorRole.ButtonText)
        for id_, boto in self.botons_barra.items():
            if icones.existeix(nom_icona(id_)):
                boto.posa_icona(icones.icona(nom_icona(id_), color, premuda))
            else:
                boto.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        for marc in self._grups_barra:
            marc.setStyleSheet(ESTIL_GRUP_BARRA)  # torna a llegir palette(): el tema pot haver canviat

    def _actualitza_consells(self) -> None:
        """El consell emergent de cada botó: què és, la drecera (que es pot haver canviat) i què fa."""
        for id_, boto in self.botons_barra.items():
            a = self.accions[id_]
            text = nom_net(a.text())
            drecera = a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            consell = f"<b>{html.escape(text)}</b>"
            if drecera:
                consell += f"&nbsp;&nbsp;<span style='opacity:.7'>{html.escape(drecera)}</span>"
            if a.objectName() in ("desa_composicio", "restaura_composicio") and self.projecte is not None \
                    and (c := self.posicions.composicio(self.projecte.arrel)) is not None:
                consell += f"<br>«{html.escape(cp.nom_visible_desada(c.nom))}»"
            if a.objectName() in CONSELLS_BARRA:
                consell += f"<br>{html.escape(_(CONSELLS_BARRA[a.objectName()]))}"
            boto.defaultAction().setToolTip(consell)
        self._actualitza_selectors()

    def _actualitza_selectors(self) -> None:
        """Els selectors de la barra d'estat: el projecte obert i la darrera composició utilitzada."""
        b = self.barra_estat
        b.composicio.setVisible(self.projecte is not None)
        if self.projecte is None:
            b.projecte.posa(_("Cap projecte"), _("Obre un projecte"))
            return
        b.projecte.posa(self.projecte.titol, _("Canvia de projecte") + f"\n{self.projecte.arrel}")
        c = self.posicions.composicio(self.projecte.arrel)
        if c is None:
            b.composicio.posa(_("Composició"), _("Encara no hi ha cap composició desada"))
        else:
            nom = cp.nom_visible_desada(c.nom)
            b.composicio.posa(nom, _("La darrera composició utilitzada: «{}»").format(nom) + "\n"
                              + _("Tria'n una per restaurar-la"))

    def _mostra_barra(self, visible: bool) -> None:
        config().setValue("finestra/barra", visible)
        if not self.a_concentracio.isChecked():
            self.barra.setVisible(visible)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        # El tema del sistema pot canviar mentre Noto és obert (clar ↔ fosc).
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._pinta_icones()

    def createPopupMenu(self):
        # El menú de Qt per amagar barres i panells: aquí ja ho fa Visualitza → Panells.
        return None

    # ------------------------------------------------------------ paleta

    def _entrades_accions(self) -> list[Entrada]:
        entrades = []
        menus = submenus(self.menuBar())
        def accions_de(menu, cami):
            for a in menu.actions():
                if a in menus:  # un submenú (Visualitza › Temes)
                    yield from accions_de(menus[a], cami + " › " + a.text().replace("&", ""))
                else:
                    yield a, cami

        for menu in self.menuBar().actions():
            if menu not in menus:
                continue
            for a, nom_menu in accions_de(menus[menu], menu.text().replace("&", "")):
                if a.isSeparator() or not a.isEnabled() or not a.objectName():
                    continue
                titol = a.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
                if a.isCheckable():
                    titol += "  ✓" if a.isChecked() else ""
                tecla = a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
                entrades.append(Entrada(titol, " · ".join(x for x in (tecla, nom_menu) if x), a.trigger))
        return entrades

    def _entrades_composicions(self) -> list[Entrada]:
        if self.projecte is None:
            return []
        return [Entrada(_("Composició «{}»").format(cp.nom_visible_desada(c.nom)), "",
                        lambda nom=c.nom: self.restaura_composicio(nom))
                for c in self.posicions.composicions(self.projecte.arrel)]

    def _entrades_projectes(self) -> list[Entrada]:
        """Els projectes preferits i recents, a la paleta d'ordres (P9)."""
        entrades, vistos = [], set()
        actual = str(self.projecte.arrel.absolute()) if self.projecte else None
        for cami in self.projectes.preferits + self.projectes.recents:
            if cami in vistos or cami == actual:
                continue
            vistos.add(cami)
            titol, hi_es = self.projectes.descriu(cami)
            if hi_es:
                entrades.append(Entrada(_("Obre el projecte «{}»").format(titol), cami,
                                        lambda cami=cami: self.obre_projecte(Path(cami))))
        return entrades

    def _entrades_documents(self, consulta: bool = False) -> list[Entrada]:
        """Capítols, escenes i fitxes: s'obren a l'editor o, amb `consulta`, al panell de consulta."""
        if self.projecte is None:
            return []
        ves = self.consulta_element if consulta else self._ves_a
        entrades = []
        for c in self.projecte.capitols:
            entrades.append(Entrada(c.titol, _("Manuscrit"), lambda c=c: ves(c), [c.cami.stem, *c.alies]))
            for i, e in enumerate(c.escenes):
                entrades.append(Entrada(e.titol, _("escena de {}").format(c.titol), lambda c=c, i=i: ves(c, i)))
        for grup, fitxes in self.projecte.grups.items():
            for f in fitxes:
                entrades.append(Entrada(f.titol, nom_visible(grup), lambda f=f: ves(f), [f.cami.stem, *f.alies]))
        entrades += self._entrades_vault(consulta)
        return entrades

    def _entrades_vault(self, consulta: bool) -> list[Entrada]:
        """Les notes del vault de recerca, amb la carpeta on són (§19)."""
        if self.vault is None or not self.vault.is_dir():
            return []
        if self._index_vault is None:
            self._index_vault = vlt.Index(self.vault)
        self._index_vault.invalida()  # la llista d'ara: també els fitxers nous

        def fes(cami: Path) -> None:
            nota = self.nota_del_vault(cami)
            if nota is not None:
                self.consulta_element(nota) if consulta else self._ves_a(nota)

        entrades = []
        for relatiu in self._index_vault.camins():
            if vlt.tipus_de(relatiu) != vlt.NOTA:
                continue
            carpeta = relatiu.rpartition("/")[0]
            detall = nom_visible(VAULT_GRUP) + (f" · {carpeta}" if carpeta else "")
            cami = self.vault / relatiu
            entrades.append(Entrada(cami.stem, detall, lambda c=cami: fes(c)))
        return entrades

    def _ves_a(self, element: Element, escena: int | None = None) -> None:
        if self.taula_visible():
            self.mostra_taula(False)
        if element is not self.element and not self.obre_element(element):
            return
        if escena is not None:
            self._ves_a_escena(escena)
        self.editor.setFocus()

    def mostra_paleta(self, documents: bool = False, consulta: bool = False) -> Paleta:
        """Ctrl+P: ordres i projectes. Ctrl+O: documents. Ctrl+Maj+J: documents per al panell
        de consulta. (Les tecles d'Obsidian.)"""
        if consulta:
            entrades = self._entrades_documents(consulta=True)
            titol, guia = _("Consulta un document"), _("Què vols consultar?")
        elif documents:
            entrades = self._entrades_documents()
            titol, guia = _("Ves a un document"), _("Capítol, escena, fitxa o nota…")
        else:
            entrades = self._entrades_accions() + self._entrades_composicions() + self._entrades_projectes()
            titol, guia = _("Paleta d'ordres"), _("Ordre o projecte…")
        paleta = Paleta(entrades, guia, titol, self)
        paleta.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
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
        self.consulta.editor.posa_font(font)
        self.consulta.editor.posa_columna(p.columna)
        self.consulta.editor.posa_espai_paragrafs(p.espai_paragrafs)
        for vista in (self.consulta.lectura, self.consulta.epub):
            vista.posa_font(font)
            vista.posa_columna(p.columna)
        self.editor.tipografia = p.tipografia
        self.editor.posa_maquina_escriure(p.maquina_escriure, p.maquina_mode)
        mode = p.maquina_mode if p.maquina_escriure else "classic"
        self.b_maquina.setText({"salt": _("salt"), "fixa": _("fixa"), "classic": _("clàssic")}[mode])
        self.b_maquina.setToolTip({
            "salt": _("Màquina d'escriure: el text puja d'un cop quan s'arriba a baix."),
            "fixa": _("Màquina d'escriure: s'escriu sempre al mig de la pantalla."),
            "classic": _("Sense màquina d'escriure: s'escriu fins a baix de tot."),
        }[mode] + " " + _("Un clic (o F10) passa al mode següent."))
        self.editor.posa_enfocament(p.enfocament)
        self.editor.posa_plega_capcalera(p.plega_capcalera)
        self.consulta.editor.posa_plega_capcalera(p.plega_capcalera)
        self.editor.posa_mostra_imatges(p.mostra_imatges)
        self.consulta.editor.posa_mostra_imatges(p.mostra_imatges)
        if p.mostra_imatges != self._mostra_imatges_aplicat:
            if p.mostra_imatges:
                self.imatges_xarxa.oblida()  # tornar-les a mostrar torna a provar les que han fallat
            if self._mostra_imatges_aplicat is not None and self.consulta.en_lectura():
                self.consulta._pinta_lectura(conserva_posicio=True)  # amb les de la xarxa o sense
            if self._mostra_imatges_aplicat is not None and self.consulta.epub.imatges_de_la_xarxa():
                self.consulta.epub.repinta()  # una pàgina HTML, amb les de la xarxa o sense
            self._mostra_imatges_aplicat = p.mostra_imatges
        self.editor.posa_amaga_titols(p.amaga_titols)
        self.consulta.editor.posa_amaga_titols(p.amaga_titols)
        self.editor.posa_amaga_format(p.amaga_format)
        self.consulta.editor.posa_amaga_format(p.amaga_format)
        self.editor.posa_numeros_linia(p.numeros_linia)
        self.consulta.editor.posa_numeros_linia(p.numeros_linia)
        self.editor.posa_fons_grafic(p.fons_grafic)
        self.consulta.editor.posa_fons_grafic(p.fons_grafic)
        self.aplica_mida_interficie(p.mida_interficie)
        if temes.aplica(p.tema):
            # El full d'estil de l'editor no sempre deixa arribar-hi l'avís del canvi de paleta:
            # es torna a posar (el fons, palette(base)) i es refan els colors.
            for ed in (self.editor, self.consulta.editor):
                ed.setStyleSheet(ed.styleSheet())
                ed.colors_canviats()
            # Els botons amb full d'estil (premuts, palette(highlight)) es quedaven amb el tema d'abans.
            for boto in self.findChildren(QToolButton):
                if boto.styleSheet():
                    boto.setStyleSheet(boto.styleSheet())
        for accio_, valor in (
            *((a, codi == (p.tema if temes.existeix(p.tema) else temes.SISTEMA)) for codi, a in self.accions_tema.items()),
            (self.a_tipografia, p.tipografia),
            (self.a_corrector, p.corrector),
            (self.a_maquina, p.maquina_escriure),
            (self.a_enfocament, p.enfocament),
            (self.a_plega_capcalera, p.plega_capcalera),
            (self.a_mostra_imatges, p.mostra_imatges),
            (self.a_amaga_titols, p.amaga_titols),
            (self.a_amaga_format, p.amaga_format),
            (self.a_numeros_linia, p.numeros_linia),
            (self.a_fons_grafic, p.fons_grafic),
            (self.a_tots_els_fitxers, p.tots_els_fitxers),
        ):
            accio_.blockSignals(True)
            accio_.setChecked(valor)
            accio_.blockSignals(False)
        self.a_fons_grafic.setEnabled(bool(temes.fons_grafic()))  # amb un tema sense fons, no fa res
        self._consell_imatges(p.mostra_imatges)
        if p.tots_els_fitxers != self._tots_els_fitxers_aplicat:
            if self._tots_els_fitxers_aplicat is not None:  # hi entren o en surten els formats desconeguts
                self.actualitza_arbre_vault()
            self._tots_els_fitxers_aplicat = p.tots_els_fitxers
        self._t_autodesat.setInterval(p.autodesat_s * 1000)
        if not p.autodesat:
            self._t_autodesat.stop()
        for id_, a in self.accions.items():
            propi = p.dreceres.get(id_)
            a.setShortcuts(tecles(propi) if propi is not None else [QKeySequence(d) for d in self.dreceres_defecte[id_]])
        self.editor.posa_corrector(self._corrector())
        self._omple_barra()
        self._pinta_icones()
        self._actualitza_consells()

    # -- temes de l'usuari (`01 - Format.md`, §33)

    def _llegeix_temes(self) -> None:
        propis, self._temes_dolents = tp.llegeix_carpeta(self.carpeta_temes)
        temes.posa_propis(propis)

    def _omple_temes(self) -> None:
        """Els temes de l'usuari, a Visualitza → Temes: cadascun és una acció, amb drecera si se'n
        vol, com els de fàbrica."""
        for codi in [c for c in self.accions_tema if c.startswith(temes.PREFIX_PROPI)]:
            a = self.accions_tema.pop(codi)
            self._grup_tema.removeAction(a)
            self.m_temes.removeAction(a)
            self.removeAction(a)
            del self.accions[a.objectName()], self.dreceres_defecte[a.objectName()]
            a.deleteLater()
        for codi in temes.propis():
            a = QAction(temes.nom_accio(codi), self, checkable=True)
            a.setObjectName(f"tema_{codi}")
            a.triggered.connect(lambda _v=False, codi=codi: self._canvia_preferencia("tema", codi))
            self.m_temes.insertAction(self._fi_temes, a)
            self.addAction(a)
            self._grup_tema.addAction(a)
            self.accions[a.objectName()] = self.accions_tema[codi] = a
            self.dreceres_defecte[a.objectName()] = []
        self._barra_feta = None  # n'hi pot haver algun a la barra d'eines

    def _avisa_tema_que_falta(self) -> None:
        if not temes.existeix(self.prefs.tema):
            self.statusBar().showMessage(_("El tema triat no hi és o no es pot llegir: es fa servir el del sistema."), 10000)

    def edita_temes(self) -> None:
        """Visualitza → Temes → Edita els temes…: crear-ne, canviar-los, importar-los i exportar-los."""
        self._llegeix_temes()  # els fitxers també es poden tocar des de fora
        dialeg = DialegTemes(self.carpeta_temes, self.prefs.tema, self._temes_dolents, self._previsualitza_tema, self,
                             fons_visible=self.prefs.fons_grafic)
        acceptat = self.demana_temes(dialeg)
        temes.posa_previa(None)
        self._llegeix_temes()
        self._omple_temes()
        if acceptat:
            self.prefs.tema = dialeg.tema_triat()
            self.prefs.desa()
        self.aplica_preferencies()  # cancel·lat: es torna al que hi havia

    def demana_temes(self, dialeg: DialegTemes) -> bool:
        return executa(dialeg) == QDialog.DialogCode.Accepted

    def _previsualitza_tema(self, tema: str | tp.Tema) -> None:
        """Mostra a tot Noto un tema o el que s'està editant, sense desar res."""
        if isinstance(tema, tp.Tema):
            temes.posa_previa(tema)
            tema = temes.PREVIA
        self._vista_previa(replace(self.prefs, tema=tema))

    def canvia_maquina_mode(self) -> None:
        """Clàssic → salt → fixa → clàssic, com l'ordre `maquina-escriure` de Phileas."""
        p = self.prefs
        if not p.maquina_escriure:
            p.maquina_escriure, p.maquina_mode = True, editor_mod.SALT
        elif p.maquina_mode == editor_mod.SALT:
            p.maquina_mode = editor_mod.FIXA
        else:
            p.maquina_escriure = False
        self._canvia_preferencia("maquina_escriure", p.maquina_escriure)

    def _canvia_preferencia(self, nom: str, valor) -> None:
        setattr(self.prefs, nom, valor)
        self.prefs.desa()
        self.aplica_preferencies()

    @staticmethod
    def aplica_mida_interficie(mida: int) -> None:
        """La lletra de tota la interfície (menús, arbre, panells, diàlegs). L'editor i el panell
        de consulta tenen la seva (`posa_font`) i no canvien."""
        app = QApplication.instance()
        if app is None:
            return
        font = font_interficie_sistema()
        if mida:
            font.setPointSize(mida)
        if app.font() != font:
            app.setFont(font)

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

    def personalitza_barra(self) -> None:
        self._dialeg_preferencies(pestanya="barra")

    def _dialeg_preferencies(self, *_args, pestanya: str = "") -> None:
        accions = [(id_, a.text().replace("&&", "\0").replace("&", "").replace("\0", "&"), self.dreceres_defecte[id_])
                   for id_, a in self.accions.items()]
        dialeg = DialegPreferencies(self.prefs, self.editor.font_per_defecte, self, self._vista_previa, accions)
        if pestanya:
            dialeg.mostra_pestanya(pestanya)
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            self.aplica_preferencies()  # cancel·lat: es torna al que hi havia
        else:
            idioma_abans, correu_abans = self.prefs.idioma, self.prefs.compte_correu()
            self.prefs = dialeg.valors()
            self.prefs.desa()
            if dialeg.correu.tocat():
                self._desa_contrasenya_correu(correu_abans, *dialeg.correu.valors())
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
        """Esc: des de l'arbre o del panell, torna a l'editor; si no, tanca la barra de cerca
        i, si no n'hi ha, surt del mode concentració."""
        focus = QApplication.focusWidget()
        if focus is not None and self.esquerra.currentWidget() is not self.arbre and self.esquerra.isAncestorOf(focus):
            self.tanca_cerca_projecte()
        elif self.outliner_visible() and (focus is None or self.outliner.isAncestorOf(focus)):
            self.a_outliner.trigger()  # de l'outliner, a l'editor
        elif self.taula_visible() and (focus is None or self.taula.isAncestorOf(focus)):
            self.a_taula.trigger()
        elif self._en_consulta() and self.consulta.cerca_oberta():
            self.consulta.amaga_cerca()  # primer la barra de cerca del panell; després, a l'editor
        elif focus is not None and (
            focus is self.arbre or self.dret.isAncestorOf(focus) or self.consulta.isAncestorOf(focus)
        ):
            self.editor.setFocus()
        elif self.barra_cerca.oberta:
            self.barra_cerca.amaga()
        elif self.a_concentracio.isChecked():
            self.a_concentracio.trigger()

    def _laterals(self):
        """(acció, clau de configuració, giny) de cada lateral, d'esquerra a dreta."""
        return [(self.a_arbre, "finestra/arbre", self.esquerra), (self.a_panell, "finestra/metadades", self.dret)]

    def _mostra_lateral(self, giny: QWidget, clau: str, visible: bool) -> None:
        config().setValue(clau, visible)
        if self.a_concentracio.isChecked():
            return  # es veurà en sortir del mode concentració
        giny.setVisible(visible)
        if visible:
            self._desplega(giny)

    def _desplega(self, giny: QWidget) -> None:
        """Si el lateral s'havia plegat arrossegant el divisor, li torna una amplada."""
        mides = self.divisor.sizes()
        i = self.divisor.indexOf(giny)
        if mides[i] > 0:
            return
        amplada = AMPLADA_ARBRE if giny is self.esquerra else AMPLADA_PANELL
        mides[i] = amplada
        mides[1] = max(mides[1] - amplada, 200)
        self.divisor.setSizes(mides)

    def _mostra_arbre(self, visible: bool) -> None:
        """F8: amaga o mostra l'arbre del projecte (el lateral esquerre)."""
        self._mostra_lateral(self.esquerra, "finestra/arbre", visible)
        if not visible and self.esquerra.isAncestorOf(QApplication.focusWidget()):
            self.editor.setFocus()

    def _mostra_panell(self, visible: bool) -> None:
        """F9: amaga o mostra el lateral dret (el panell que hi hagi triat: metadades, mencions…)."""
        self._mostra_lateral(self.dret, "finestra/metadades", visible)
        if visible:
            self._panell_dret_canviat(self.dret.actual())
        elif self.dret.isAncestorOf(QApplication.focusWidget()):
            self.editor.setFocus()

    def mostra_panell_dret(self, clau: str) -> None:
        """Mostra el lateral dret (si era amagat, o en mode concentració) amb el panell `clau`."""
        if self.a_concentracio.isChecked():
            self.a_concentracio.trigger()
        self.dret.posa(clau)
        if not self.a_panell.isChecked():
            self.a_panell.trigger()

    def _panell_dret_canviat(self, clau: str | None) -> None:
        """S'ha triat un altre panell a la barra del lateral dret: es posa al dia. Les mencions,
        si encara no en tenen cap, les del document obert."""
        if self._mode_recerca and self._panell_abans_del_mode is not None and clau == PANELL_ESQUEMA:
            pass  # l'ha posat el mode recerca, no l'usuari
        else:
            config().setValue("finestra/panell_dret", clau)
            self._panell_abans_del_mode = None
        if clau == PANELL_METADADES:
            self.actualitza_panell()
        elif clau == PANELL_ESQUEMA and self.dret.isVisible():
            self._refes_esquema()
        elif clau == PANELL_ETIQUETES and self.dret.isVisible() and self.projecte is not None:
            self.etiquetes.refes(rellegeix=True)
            self._etiquetes_refetes = True
        elif clau == PANELL_TASQUES and self.dret.isVisible() and self.projecte is not None:
            self.tasques.refes(rellegeix=True)
            self._tasques_refetes = True
        elif clau == PANELL_CARPETES and self.dret.isVisible() and self.projecte is not None:
            self.carpetes.refes(rellegeix=True)
        elif clau == PANELL_MENCIONS and self.dret.isVisible() and not self._posant_mencions:
            if self.mencions.objectiu is None and self.element is not None and self.projecte is not None:
                self.mostra_mencions(self.element)
            else:
                self.mencions.refes(rellegeix=True)

    # ------------------------------------------------------------ cerca a tot el projecte

    def _en_consulta(self) -> bool:
        """Si el teclat és al panell de consulta (Ctrl+F i F3 hi cerquen)."""
        focus = QApplication.focusWidget()
        return self.consulta.isVisible() and focus is not None and self.consulta.isAncestorOf(focus)

    def mostra_cerca_projecte(self, text: str | None = None, substitueix: bool = False,
                              ambit: str | None = None) -> PanellCercaProjecte | None:
        """Ctrl+Maj+I: la cerca a tot el projecte, al lateral esquerre. Comença amb la
        selecció de l'editor, si n'hi ha i és d'una sola línia. Amb `substitueix` (Ctrl+Alt+H),
        també la fila per substituir."""
        if self.projecte is None:
            return None
        if self.a_concentracio.isChecked():
            self.a_concentracio.trigger()
        if not self.a_arbre.isChecked():
            self.a_arbre.trigger()
        if text is None:
            seleccionat = self.editor.textCursor().selectedText()
            text = seleccionat if seleccionat and "\u2029" not in seleccionat else None
        self.esquerra.setCurrentWidget(self.cerca_projecte)
        self.cerca_projecte.comenca(text, substitueix, ambit)
        return self.cerca_projecte

    def pregunta_substitueix(self, consulta: str, nou: str, total: int, documents: int, tancats: int) -> bool:
        text = ngettext("Vols substituir {n} coincidència de «{c}» per «{nou}»?",
                        "Vols substituir {n} coincidències de «{c}» per «{nou}» en {d} documents?",
                        total).format(n=total, c=consulta, nou=nou, d=documents)
        if tancats:
            text += "\n\n" + ngettext("{} capítol bloquejat es deixarà com és.",
                                       "{} capítols bloquejats es deixaran com són.", tancats).format(tancats)
        text += "\n\n" + _("Al document obert es pot desfer (Ctrl+Z); dels altres, en queda una instantània.")
        resposta = QMessageBox.question(self, _("Substitueix a tot el projecte"), text)
        return resposta == QMessageBox.StandardButton.Yes

    def substitueix_al_projecte(self, consulta: str, opcions: OpcionsCerca, nou: str, ambit: str = cp.TOT) -> int:
        """*Substitueix-les totes* al panell de cerca (§16): cada coincidència de `consulta`
        als documents de l'àmbit, després de preguntar-ho. El document obert, a l'editor (un
        sol pas de desfer); els altres, al fitxer, desats (P4: el primer desat en fa la
        instantània). Els capítols tancats i els documents amb canvis per desar es deixen.
        Torna quantes substitucions s'han fet."""
        if self.projecte is None or not consulta or ambit == cp.VAULT or not cp.es_literal(consulta):
            return 0
        trobats = []
        for e, text in self._textos_per_cercar(ambit):
            n = len(Cercador(text, opcions).troba(consulta))
            if n:
                trobats.append((e, n))
        if not trobats:
            self.statusBar().showMessage(_("No s'ha trobat enlloc."), 4000)
            return 0
        tancats = [e for e, _n in trobats if (isinstance(e, Capitol) and e.tancat) or self.a_la_pi(e)]
        total = sum(n for e, n in trobats if e not in tancats)
        if not total:
            self.statusBar().showMessage(_("Només és en capítols bloquejats: no s'ha canviat res."), 6000)
            return 0
        if not self.pregunta_substitueix(consulta, nou, total, len(trobats) - len(tancats), len(tancats)):
            return 0
        fetes, documents, errors = 0, 0, []
        for e, _n in trobats:
            if e in tancats:
                continue
            try:
                if e is self.element:
                    n = self._substitueix_a_l_editor(consulta, opcions, nou)
                else:
                    n = cp.substitueix_element(e, consulta, opcions, nou)
            except (cp.NoEsPotSubstituir, ConflicteExtern, CapitolTancat, OSError, ValueError) as err:
                errors.append(f"{e.relatiu}: {err}" if not isinstance(err, cp.NoEsPotSubstituir)
                              else _("{}: té canvis sense desar").format(e.relatiu))
                continue
            fetes += n
            documents += bool(n)
        self._refresca_arbre()
        self._recompte_manuscrit()
        if self.outliner_visible():
            self.outliner.omple(self.projecte)
        self.cerca_projecte.refes()
        missatge = ngettext("{} substitució", "{} substitucions", fetes).format(fetes) + " " + \
            ngettext("en {} document", "en {} documents", documents).format(documents)
        if errors:
            missatge += " · " + _("no s'ha pogut: {}").format("; ".join(errors))
        self.statusBar().showMessage(missatge, 10000)
        return fetes

    def _substitueix_a_l_editor(self, consulta: str, opcions: OpcionsCerca, nou: str) -> int:
        """Les substitucions al document obert, en un sol pas de desfer."""
        if self.editor.isReadOnly():
            raise cp.NoEsPotSubstituir(self.element.relatiu)
        text = self.editor.text_cru()
        rangs = a_utf16(text, Cercador(text, opcions).troba(consulta))
        if not rangs:
            return 0
        cursor = QTextCursor(self.editor.document())
        cursor.beginEditBlock()
        for a, b in reversed(rangs):  # del final al principi: les posicions no es mouen
            cursor.setPosition(a)
            cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(nou)
        cursor.endEditBlock()
        return len(rangs)

    def tanca_cerca_projecte(self) -> None:
        """Esc o ✕: el lateral torna a ser l'arbre, i el focus a l'editor."""
        self.esquerra.setCurrentWidget(self.arbre)
        self.editor.setFocus()

    def _textos_per_cercar(self, ambit: str, escrivint: bool = False) -> list:
        """Els textos de l'àmbit. Amb `escrivint` (el panell de cerca, després d'una tecla), el
        vault no es torna a mirar si s'ha mirat fa menys de `VIGENCIA_VAULT` segons."""
        if self.projecte is None:
            return []
        obert = self.editor.text_cru() if self.element is not None else None
        if ambit == cp.VAULT:
            return self._textos_del_vault(obert, VIGENCIA_VAULT if escrivint else 0.0)
        return cp.textos(self.projecte, ambit, self.element, obert)

    def _textos_per_cercar_al_panell(self, ambit: str, escrivint: bool = False) -> list | None:
        """Com `_textos_per_cercar`, però None si es cerca al vault i la preparació en segon pla
        no ha acabat: el panell l'espera, com les mencions i les etiquetes (§32). El projecte es
        prepara primer i és petit: no cal esperar per cercar-hi."""
        espera = 0 if escrivint or self.cerca_projecte.esperant else ESPERA_PREPARACIO_MS
        if ambit == cp.VAULT and not self._avanca_preparacio(espera):
            return None
        return self._textos_per_cercar(ambit, escrivint)

    def _textos_per_la_taula(self, ambit: str, rellegeix: bool, consulta: bool) -> list | None:
        """Els textos de la taula de resultats; None si s'ha de cercar al vault i la preparació
        en segon pla no ha acabat (§32). Sense consulta, només en cal la capçalera."""
        espera = 0 if self.taula.esperant else ESPERA_PREPARACIO_MS
        if (carpeta := tl.carpeta_de(ambit)) is not None:
            ambit = cp.VAULT
        if consulta and ambit == cp.VAULT and not self._avanca_preparacio(espera):
            return None
        textos = self._textos_per_cercar(ambit, escrivint=not rellegeix)
        return textos if carpeta is None else tl.a_la_carpeta(textos, self.vault / carpeta)

    def _textos_del_vault(self, obert: str | None, vigencia: float = 0.0, plantilles: bool = False) -> list:
        """Les notes del vault per cercar-hi; la que és oberta, amb el text de l'editor (§19).
        Les de la carpeta de plantilles (§19 bis), només amb `plantilles` (els enllaços que es
        reescriuen en moure una nota): no són a la cerca, les mencions, les etiquetes…"""
        if self.vault is None or not self.vault.is_dir():
            return []
        if self._textos_vault is None or self._textos_vault.arrel != self.vault:
            self._textos_vault = vlt.Textos(self.vault)
        textos = self._textos_vault.textos(vigencia)
        if not plantilles and (carpeta := self.carpeta_plantilles_vault()) is not None:
            textos = [(c, t) for c, t in textos if not pv.es_dins(c, carpeta)]
        if isinstance(self.element, vlt.NotaVault) and obert is not None:
            textos = [(c, obert if c == self.element.cami else t) for c, t in textos]
        return textos

    def _obre_coincidencia(self, element: Element, consulta: str, opcions: OpcionsCerca,
                           ordinal: int, ves: bool) -> bool:
        """Obre el document i hi selecciona la coincidència `ordinal` (la barra de cerca
        queda oberta amb la mateixa consulta, perquè F3 continuï pel document). Amb `ordinal`
        negatiu (una consulta que no hi marca res, §16 bis), només l'obre."""
        self.mostra_editor()
        if isinstance(element, Path):  # una nota del vault
            element = self.nota_del_vault(element)
            if element is None:
                return False
        if element is not self.element and not self.obre_element(element):
            return False
        if ordinal < 0:
            if ves:
                self.editor.setFocus()
            return True
        text = self.editor.text_cru()
        rangs = cp.rangs(text, consulta, opcions, capitol=isinstance(element, Capitol))
        if not rangs:  # el text ha canviat des que es va cercar
            self.statusBar().showMessage(_("Ja no hi és: torna a cercar."), 4000)
            return False
        (a, b), = a_utf16(text, [rangs[min(ordinal, len(rangs) - 1)]])
        cursor = self.editor.textCursor()
        cursor.setPosition(a)
        cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        if cp.es_literal(consulta):  # la barra de l'editor no entén `tag:` ni les consultes
            self.barra_cerca.posa(consulta, opcions)
        if ves:
            self.editor.setFocus()
        return True

    # ------------------------------------------------------------ marques (revisió)

    def mostra_marques(self) -> PanellMarques | None:
        """Ctrl+Alt+M: la llista de marques del manuscrit, al lateral esquerre."""
        if self.projecte is None:
            return None
        if self.a_concentracio.isChecked():
            self.a_concentracio.trigger()
        if not self.a_arbre.isChecked():
            self.a_arbre.trigger()
        self.esquerra.setCurrentWidget(self.marques)
        self.marques.comenca()
        return self.marques

    def _textos_de_marques(self, ambit: str) -> list:
        """Els documents de la llista de marques: el manuscrit, el document obert (un capítol
        o una nota del vault) o les notes del vault (pel camí; només hi compten les marques
        per a mi, §17)."""
        if self.projecte is None:
            return []
        if ambit == revisio_ui.VAULT:
            return self._textos_per_cercar(cp.VAULT)
        if ambit == revisio_ui.OBERT:
            if isinstance(self.element, (Capitol, vlt.NotaVault)):
                return [(self.element, self.editor.text_cru())]
            return []
        return self._textos_per_cercar(cp.MANUSCRIT)

    def _nom_a_les_marques(self, document) -> str:
        """Com es veu un document a la llista de marques: el títol o, d'una nota del vault, el
        camí dins del vault."""
        cami = document if isinstance(document, Path) else getattr(document, "cami", None)
        if isinstance(document, (Path, vlt.NotaVault)) and self.vault is not None \
                and cami is not None and cami.is_relative_to(self.vault):
            return cami.relative_to(self.vault).with_suffix("").as_posix()
        return document.titol

    # ------------------------------------------------------------ punts de llibre dels PDF (§38)

    def mostra_punts(self) -> "punts_ui.PanellPunts | None":
        """Marques → Punts de llibre…: la llista, al lateral esquerre."""
        if self.projecte is None:
            return None
        if self.a_concentracio.isChecked():
            self.a_concentracio.trigger()
        if not self.a_arbre.isChecked():
            self.a_arbre.trigger()
        self.esquerra.setCurrentWidget(self.punts)
        self.punts.comenca()
        return self.punts

    def _punts(self) -> list[pll.Punt]:
        return self.posicions.punts(self.projecte.arrel) if self.projecte is not None else []

    def _cami_del_punt(self, punt: pll.Punt) -> Path | None:
        return pll.cami(punt, self.projecte.arrel, self.vault)

    def _grups_de_punts(self) -> list:
        grups = []
        for fitxer_, vault, punts in pll.agrupa(self._punts()):
            cami = self._cami_del_punt(punts[0])
            grups.append(punts_ui.Grup(fitxer_, vault, cami, cami is not None and cami.is_file(), punts))
        return grups

    def _punts_al_visor(self) -> None:
        """Els senyals del PDF que hi ha al panell de consulta."""
        c, punts = self.consulta, []
        if self.projecte is not None and c.es_fitxer() and not c.es_epub():
            clau = pll.referencia(c.element.cami, self.projecte.arrel, self.vault)
            punts = next((ps for fitxer_, vault, ps in pll.agrupa(self._punts()) if (fitxer_, vault) == clau), [])
        c.visor.posa_punts(punts)

    def _refes_punts(self, tria: pll.Punt | None = None) -> None:
        self._punts_al_visor()
        self.punts.refes(tria)

    def _desa_punts(self, punts: list[pll.Punt], tria: pll.Punt | None = None) -> None:
        self.posicions.recorda_punts(self.projecte.arrel, punts)
        self._refes_punts(tria)

    def afegeix_punt(self) -> bool:
        """Edita → Recerca → Afegeix un punt de llibre aquí (Ctrl+D, i el botó dret del PDF): on
        s'ha fet clic, al text seleccionat o al que es veu a dalt del panell."""
        c, v = self.consulta, self.consulta.visor
        visible = self.projecte is not None and c.isVisibleTo(self) and c.es_fitxer() and not c.es_epub()
        lloc = v.lloc_per_punt() if visible else None
        if lloc is None:
            self.statusBar().showMessage(_("Per posar un punt de llibre, obre un PDF al panell de consulta"), 5000)
            return False
        pagina, dins, text, ancora = lloc
        punts = self._punts()
        punt = pll.nou(*pll.referencia(c.element.cami, self.projecte.arrel, self.vault), pagina, dins,
                       pll.nom_de_text(text), v.etiqueta(pagina), ancora)
        if pll.al_mateix_lloc(punts, punt) is not None:
            self.statusBar().showMessage(_("Aquí ja hi ha un punt de llibre."), 4000)
            return False
        self._desa_punts([*punts, punt], punt)
        self.statusBar().showMessage(_("Punt de llibre afegit: {}").format(punts_ui.descripcio(punt)), 5000)
        return True

    def ves_al_punt(self, punt: pll.Punt, focus: bool = True) -> bool:
        """El PDF al panell de consulta, al punt; *Enrere* del panell torna on s'era."""
        if not self._obre_pdf(self._cami_del_punt(punt), punt.fitxer, punt):
            return False
        if focus:
            self.consulta.dona_focus()
        return True

    def _obre_pdf_de_punts(self, grup, focus: bool) -> None:
        if self._obre_pdf(grup.cami, grup.fitxer) and focus:
            self.consulta.dona_focus()

    def _obre_pdf(self, cami: Path | None, nom: str, punt: pll.Punt | None = None) -> bool:
        if cami is None or not cami.is_file():
            self.statusBar().showMessage(_("{}: el document ja no és aquí.").format(nom), 5000)
            self.punts.refes()
            return False
        abans = self.consulta.on_soc()
        if not self.consulta_fitxer(cami, fora=False):
            return False
        if punt is not None:
            self.consulta.visor.ves_al_punt(punt)
        if abans is not None and not abans.mateix(self.consulta.on_soc()):
            self.consulta.apunta(abans)
        return True

    def pregunta_esborra_punts(self, nom: str, n: int) -> bool:
        return QMessageBox.question(self, _("Esborra els punts de llibre"), ngettext(
            "Vols esborrar el punt de llibre de «{}»? El PDF no es toca.",
            "Vols esborrar els {} punts de llibre de «{}»? El PDF no es toca.", n).format(
                *((nom,) if n == 1 else (n, nom)))) == QMessageBox.StandardButton.Yes

    def esborra_punts(self, punts: list[pll.Punt]) -> bool:
        """Esborra un punt o, després de preguntar-ho, tots els d'un PDF."""
        if self.projecte is None or not punts:
            return False
        if len(punts) > 1 and not self.pregunta_esborra_punts(punts[0].fitxer.rsplit("/", 1)[-1], len(punts)):
            return False
        self._desa_punts([p for p in self._punts() if p not in punts])
        self.statusBar().showMessage(
            _("Punt de llibre esborrat: {}").format(punts_ui.descripcio(punts[0])) if len(punts) == 1 else
            _("Punts de llibre esborrats: {}").format(len(punts)), 5000)
        return True

    def demana_nom_punt(self, nom: str) -> str | None:
        text, d_acord = QInputDialog.getText(self, _("Canvia el nom del punt de llibre"),
                                             _("Nom (buit, només la pàgina):"), QLineEdit.EchoMode.Normal, nom)
        return text if d_acord else None

    def canvia_nom_punt(self, punt: pll.Punt) -> bool:
        nom = self.demana_nom_punt(punt.nom)
        if nom is None or (nou := replace(punt, nom=" ".join(nom.split()))) == punt:
            return False
        self._desa_punts([nou if p == punt else p for p in self._punts()], nou)
        return True

    def enllaca_punt(self, punt: pll.Punt) -> bool:
        """Del panell: un enllaç al punt, al cursor de la nota, com *Enllaça aquí a la nota*."""
        cami = self._cami_del_punt(punt)
        if cami is None or not cami.is_file():
            self.statusBar().showMessage(_("{}: el document ja no és aquí.").format(punt.fitxer), 5000)
            return False
        return self._enllaca_pagina(cami, punt.pagina, punt.num, punt.ancora)

    # ------------------------------------------------------------ aparicions d'una fitxa

    def mostra_aparicions(self, fitxa: Element | None = None) -> PanellAparicions | None:
        """Ctrl+Alt+U, o el botó dret d'una fitxa a l'arbre: on surt al manuscrit (§25), al
        lateral esquerre. Sense `fitxa`, la seleccionada o, si no, l'oberta."""
        if self.projecte is None:
            return None
        if fitxa is None:
            seleccionat = self._element_seleccionat()
            fitxa = seleccionat if isinstance(seleccionat, Fitxa) else self.element
        if not isinstance(fitxa, Fitxa):
            self.statusBar().showMessage(_("Per veure on surt, selecciona o obre una fitxa (un personatge, un lloc…)."),
                                         5000)
            return None
        if self.a_concentracio.isChecked():
            self.a_concentracio.trigger()
        if not self.a_arbre.isChecked():
            self.a_arbre.trigger()
        self.esquerra.setCurrentWidget(self.aparicions)
        self._cau_aparicions.clear()  # els títols, els àlies o les metadades poden haver canviat
        self.aparicions.comenca(fitxa)
        return self.aparicions

    def _boto_aparicions(self) -> None:
        """El botó del lateral: la fitxa seleccionada o l'oberta; si no n'hi ha cap i el panell
        ja en mostrava una, hi torna tal com era."""
        seleccionat = self._element_seleccionat()
        if (self.aparicions.fitxa is not None and not isinstance(seleccionat, Fitxa)
                and not isinstance(self.element, Fitxa)):
            self.esquerra.setCurrentWidget(self.aparicions)
            return
        self.mostra_aparicions()

    def _aparicions_de(self, fitxa: Element) -> list:
        """Capítol per capítol, amb memòria cau: mentre s'escriu, només canvia l'obert (un
        llibre de 160.000 paraules sencer costa uns 70 ms). `mostra_aparicions` la buida."""
        if self.projecte is None:
            return []
        resultat = []
        for capitol, text in self._textos_per_cercar(cp.MANUSCRIT):
            desat = self._cau_aparicions.get(id(capitol))
            if desat is None or desat[0] is not fitxa or desat[1] != text:
                desat = (fitxa, text, apr.troba(self.projecte, fitxa, [(capitol, text)]))
                self._cau_aparicions[id(capitol)] = desat
            resultat += desat[2]
        return resultat

    # ------------------------------------------------------------ mencions d'un document

    def mostra_mencions(self, objectiu: "Element | Path | None" = None) -> PanellMencions | None:
        """Ctrl+Alt+B, o el botó dret de l'arbre: els enllaços que porten al document i les
        mencions sense enllaç, a tot el projecte i al vault (§28), al lateral dret. Sense
        `objectiu`, el seleccionat a l'arbre o, si no, l'obert. Una nota del vault, pel camí."""
        if self.projecte is None:
            return None
        if objectiu is None:
            seleccionat = self._element_seleccionat()
            objectiu = seleccionat if isinstance(seleccionat, Element) else self.element
        if isinstance(objectiu, vlt.NotaVault):
            objectiu = objectiu.cami
        if isinstance(objectiu, CopiaEnConflicte) or not isinstance(objectiu, (Element, Path)):
            self.statusBar().showMessage(_("Per veure'n les mencions, obre o selecciona un document."), 5000)
            return None
        self._posant_mencions = True  # que el canvi de panell no les calculi abans
        try:
            self.mostra_panell_dret(PANELL_MENCIONS)
        finally:
            self._posant_mencions = False
        # Si la preparació en segon pla no ha acabat, el panell l'espera (`_mencions_de`).
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.mencions.comenca(objectiu, self._nom_de_font(objectiu))
        finally:
            QApplication.restoreOverrideCursor()
        return self.mencions

    def _segueix_document(self) -> None:
        """S'ha obert un altre document amb les mencions a la vista: hi passen, sense treure el
        teclat d'on és ni tornar a mirar el vault (ja ho fa ↻ o Ctrl+Alt+B)."""
        if not self._mencions_visibles() or self.element is None or self.projecte is None:
            return
        objectiu = self.element.cami if isinstance(self.element, vlt.NotaVault) else self.element
        if isinstance(objectiu, CopiaEnConflicte) or objectiu == self.mencions.objectiu:
            return
        self.mencions.posa(objectiu, self._nom_de_font(objectiu), rellegeix=False)

    # ------------------------------------------------------------ etiquetes (§30)

    def mostra_etiquetes(self) -> PanellEtiquetes | None:
        """Ctrl+Alt+E: les etiquetes del projecte i del vault, al lateral dret."""
        if self.projecte is None:
            return None
        self._etiquetes_refetes = False
        self.mostra_panell_dret(PANELL_ETIQUETES)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            # Si en mostrar-lo ja s'han tornat a comptar, no es torna a mirar el vault.
            self.etiquetes.comenca(refes=not self._etiquetes_refetes)
        finally:
            QApplication.restoreOverrideCursor()
        return self.etiquetes

    def _comenca_preparacio(self, descongela: bool = False) -> None:
        """Oblida els textos preparats i, si hi ha projecte, els torna a preparar en segon pla:
        quan s'obren les mencions o les etiquetes, o es cerca, ja hi són (§32).

        `descongela`, en obrir o tancar un projecte: el que s'havia congelat (`_pas_preparacio`)
        torna al recol·lector, perquè el model del projecte d'abans (amb referències circulars)
        s'hi pugui alliberar; la recollida que això costa es fa en un moment que ja és lent. Els
        textos preparats no en tenen: s'alliberen sense descongelar res (en triar el vault)."""
        self._t_preparacio.stop()
        if descongela:
            gc.unfreeze()
        self._preparats.oblida()
        self._etiquetes.oblida()
        self._tasques.oblida()
        self._preparacio = self._passos_preparacio() if self.projecte is not None else None
        if self._preparacio is not None:
            self._t_preparacio.start()

    def _passos_preparacio(self):
        """Un pas per document: el projecte i, si n'hi ha, les notes del vault. L'obert, amb el
        text de l'editor, com la cerca i les mencions: si es tornés a llegir del disc, el
        vigilant ja no hi veuria un canvi de fora."""
        obert = self.editor.text_cru() if self.element is not None else None
        for e, text in cp.textos(self.projecte, cp.TOT, self.element, obert):
            self._prepara_text(e, text)
            yield
        if self.vault is None or not self.vault.is_dir():
            return
        if self._textos_vault is None or self._textos_vault.arrel != self.vault:
            self._textos_vault = vlt.Textos(self.vault)
        for cami, text in self._textos_vault.a_poc_a_poc():
            if text is not None:
                self._prepara_text(cami, text)
            yield

    def _prepara_text(self, font, text: str) -> None:
        self._etiquetes.de(font, text)  # primer: en llegir la capçalera, ja en deixa els camps
        self._preparats.de(font, text).prepara()
        self._tasques.de(font, text)

    def _pas_preparacio(self) -> None:
        """Un tros de la preparació en segon pla; el següent, quan la interfície hagi respost."""
        if self._preparacio is None:
            return
        self._avanca_preparacio(TROS_PREPARACIO_MS)
        # Amb un vault gran, els textos preparats són centenars de milers d'objectes: cada
        # recollida completa del recol·lector de Python els recorreria (fins a 0,1 s, que
        # s'encallaria enmig d'una tecla). Es recull el que s'ha fet en aquest tros, que és poc,
        # i es congela: les recollides següents ja no ho tornen a mirar (§32).
        gc.collect()
        gc.freeze()
        if self._preparacio is not None:
            self._t_preparacio.start()
        else:  # ara ja hi són
            if self.mencions.esperant is not None and self.mencions.isVisibleTo(self):
                self.mencions.refes(rellegeix=self.mencions.esperant)
            if self.etiquetes.esperant is not None and self.etiquetes.isVisibleTo(self):
                self.etiquetes.refes(rellegeix=self.etiquetes.esperant)
            if self.tasques.esperant is not None and self.tasques.isVisibleTo(self):
                self.tasques.refes(rellegeix=self.tasques.esperant)
            if self.cerca_projecte.esperant and self.cerca_projecte.isVisibleTo(self):
                self.cerca_projecte.refes()
            if self.taula.esperant and self.taula_visible():
                self.taula.refes()

    def _avanca_preparacio(self, ms: float) -> bool:
        """Prepara durant `ms` mil·lisegons, com a molt. Torna si ja s'ha acabat."""
        if self._preparacio is None:
            return True
        fi = time.monotonic() + ms / 1000
        try:
            while time.monotonic() < fi:
                next(self._preparacio)
        except StopIteration:
            self._preparacio = None
        if self._preparacio is None and self.consulta.te_tasques():  # la lectura les esperava
            QTimer.singleShot(0, self.consulta.refresca_tasques)
        return self._preparacio is None

    def preparacio_acabada(self) -> bool:
        return self._preparacio is None

    def _etiquetes_visibles(self) -> bool:
        return self.dret.actual() == PANELL_ETIQUETES and self.etiquetes.isVisible()

    def _etiquetes_de(self, rellegeix: bool, ambit: str = TOTS_DOS) -> dict | None:
        """Les etiquetes del projecte (amb el text de l'editor), del vault o de tots dos. Sense `rellegeix`,
        les notes del vault són les de la darrera vegada (mentre s'escriu, només canvia l'obert).
        None si la preparació en segon pla no ha acabat: el panell l'espera, com les mencions."""
        if self.projecte is None:
            return {}
        espera = 0 if self.etiquetes.esperant is not None else ESPERA_PREPARACIO_MS
        if not self._avanca_preparacio(espera):
            return None
        obert = self.editor.text_cru() if self.element is not None else None
        textos = cp.textos(self.projecte, cp.TOT, self.element, obert)
        if rellegeix or not self._vault_etiquetes:
            self._vault_etiquetes = self._textos_del_vault(None)
            vives = [e for e, _t in textos] + [c for c, _t in self._vault_etiquetes]
            self._etiquetes.oblida(vives)
            self._preparats.oblida(vives)
        vault = self._vault_etiquetes
        if isinstance(self.element, vlt.NotaVault) and obert is not None:
            vault = [(c, obert if c == self.element.cami else t) for c, t in vault]
        if ambit == cp.VAULT:
            textos = []
        elif ambit == cp.TOT:
            vault = []
        return self._etiquetes.recompte(textos + vault)

    def _documents_canviats(self) -> None:
        """Hi ha documents que ja no hi són (suprimits aquí o des de fora del vault): els panells
        que compten tots els documents es tornen a fer amb el disc, no amb el que recordaven."""
        if self.projecte is None:
            return
        if self.dret.actual() == PANELL_ETIQUETES and self.etiquetes.isVisibleTo(self):
            self.etiquetes.refes(rellegeix=True)
        else:
            self._vault_etiquetes = []  # en tornar-lo a mostrar, es tornarà a llegir
        if self.dret.actual() == PANELL_TASQUES and self.tasques.isVisibleTo(self):
            self.tasques.refes(rellegeix=True)
        if self.dret.actual() == PANELL_CARPETES and self.carpetes.isVisibleTo(self):
            self.carpetes.refes(rellegeix=True)
        if self.taula_visible():
            self.taula.refes(rellegeix=True)
        self.consulta.refresca_tasques(rellegeix=True)

    def _cerca_etiqueta(self, cami: str, nomes_vault: bool) -> None:
        """S'ha triat una etiqueta al panell: la cerca a tot el projecte, `tag:nom` (§16). Si
        només surt al vault, s'hi cerca."""
        self.mostra_cerca_projecte(etq.PREFIX_CONSULTA + cami,
                                   ambit=cp.VAULT if nomes_vault and self.vault is not None else cp.TOT)

    # ------------------------------------------------------------ tasques (§34)

    def mostra_tasques(self) -> PanellTasques | None:
        """Ctrl+Alt+X: les tasques `- [ ]` del projecte i del vault, al lateral dret."""
        if self.projecte is None:
            return None
        self._tasques_refetes = False
        self.mostra_panell_dret(PANELL_TASQUES)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            # Si en mostrar-lo ja s'han tornat a llegir, no es torna a mirar el vault.
            self.tasques.comenca(refes=not self._tasques_refetes)
        finally:
            QApplication.restoreOverrideCursor()
        return self.tasques

    def _tasques_visibles(self) -> bool:
        return self.dret.actual() == PANELL_TASQUES and self.tasques.isVisible()

    def _tasques_de(self, rellegeix: bool, ambit: str, esperar: bool = True) -> "list[tq.Entrada] | None":
        """Les tasques del projecte, del vault o de tots dos, amb el text de l'editor. Sense
        `rellegeix` (mentre s'escriu), el vault només es torna a mirar passats `VIGENCIA_VAULT`
        segons. None si la preparació en segon pla no ha acabat: el panell l'espera."""
        if self.projecte is None:
            return []
        espera = 0 if self.tasques.esperant is not None or not esperar else ESPERA_PREPARACIO_MS
        if not self._avanca_preparacio(espera):
            return None
        if (carpeta := tl.carpeta_de(ambit)) is not None:
            return self._tasques.totes(tl.a_la_carpeta(
                self._textos_per_cercar(cp.VAULT, escrivint=not rellegeix), self.vault / carpeta))
        textos = self._textos_per_cercar(cp.TOT) if ambit != cp.VAULT else []
        if ambit != cp.TOT:
            textos = textos + self._textos_per_cercar(cp.VAULT, escrivint=not rellegeix)
        return self._tasques.totes(textos)

    def _menu_tasca(self, menu: QMenu, entrada: tq.Entrada) -> None:
        """El botó dret sobre una tasca, al panell o a la taula d'un bloc ```tasks."""
        omple_menu_tasca(menu, entrada, self.tasques.avui(), lambda: self._obre_tasca(entrada, True),
                         lambda funcio: self.canvia_tasca(entrada, funcio), self.demana_dies)

    def demana_dies(self) -> int | None:
        dies, fet = QInputDialog.getInt(self, _("Ajorna la tasca"), _("Quants dies, a partir de la data que té "
                                        "o, si ja ha passat, d'avui:"), 10, 1, 3650)
        return dies if fet else None

    def canvia_tasca(self, entrada: tq.Entrada, funcio: "Callable[[str], str]") -> bool:
        """Canvia la línia d'una tasca (`canvia_tasca.py`) allà on és escrita. La del document
        obert, a l'editor (es pot desfer); les altres, al fitxer, amb instantània."""
        nom = self._nom_a_les_marques(entrada.font)
        fet = False
        try:
            fet = bool(self._reescriu_document(entrada.font, lambda text: ct.canvia(text, entrada.tasca, funcio)))
            missatge = _("S'ha canviat la tasca a «{}».").format(nom) if fet \
                else _("{}: el text ha canviat").format(nom)
        except cp.NoEsPotSubstituir:
            missatge = _("{}: té canvis sense desar o és bloquejat").format(nom)
        except (ConflicteExtern, CapitolTancat, OSError, UnicodeDecodeError, ValueError) as e:
            missatge = f"{nom}: {e}"
        if fet and entrada.tasca.repeticio and entrada.tasca.oberta \
                and (nova := ct.llegeix(funcio(entrada.tasca.linia))) is not None and nova.estat == tq.FETA:
            missatge += " " + _("Es repeteix ({}): Noto no crea la següent, s'ha d'escriure a mà.").format(
                entrada.tasca.repeticio)
        if self.consulta.element is not None:
            self.consulta.refresca()
        self.consulta.refresca_tasques(rellegeix=True)
        if self.tasques.isVisibleTo(self):
            self.tasques.refes(rellegeix=True)
        self.statusBar().showMessage(missatge, 10000)
        return fet

    def _recorda_tasques(self) -> None:
        """L'àmbit del panell de tasques i si s'hi veuen les que no tenen data, per projecte."""
        if self.projecte is not None:
            self.posicions.recorda_tasques(self.projecte.arrel, self.tasques.opcions())

    def _font_tasques_de_la_lectura(self, rellegeix: bool) -> "tasques_lectura.FontTasques | None":
        """Les tasques dels blocs ```tasks del document del panell de consulta: les del vault, si
        n'és una nota (com a Obsidian), i les del projecte i del vault, si és del projecte."""
        element = self.consulta.element
        if self.projecte is None or element is None:
            return None
        ambit = cp.VAULT if isinstance(element, vlt.NotaVault) else TOTS_DOS
        return tasques_lectura.FontTasques(
            entrades=lambda: self._tasques_de(rellegeix, ambit, esperar=False),
            cami_de=lambda font: vlt.relatiu_o_cami(self.vault, font) if isinstance(font, Path) else font.relatiu,
            nom_de=self._nom_a_les_marques, avui=self.tasques.avui, cami=element.relatiu)

    def _obre_tasca(self, entrada: tq.Entrada, ves: bool) -> bool:
        """Obre el document de la tasca (si cal) i hi selecciona la línia."""
        self.mostra_editor()
        font = entrada.font
        element = self.nota_del_vault(font) if isinstance(font, Path) else font
        if element is None or (element is not self.element and not self.obre_element(element)):
            return False
        text = self.editor.text_cru()
        lloc = tq.localitza(text, entrada.tasca)
        if lloc is None:
            self.statusBar().showMessage(_("Ja no hi és: el document ha canviat."), 4000)
            return False
        self._selecciona_rang(text, *lloc)
        if ves:
            self.editor.setFocus()
        return True

    # ------------------------------------------------------------ carpetes dinàmiques (§16 ter)

    def mostra_carpetes(self, clau: str | None = None) -> PanellCarpetes | None:
        """Ctrl+Alt+C: els documents agrupats pel valor d'un camp, al lateral dret."""
        if self.projecte is None:
            return None
        self.mostra_panell_dret(PANELL_CARPETES)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if clau is not None:
                self.carpetes.camp.setEditText(clau)
            self.carpetes.comenca()
        finally:
            QApplication.restoreOverrideCursor()
        return self.carpetes

    def _carpetes_visibles(self) -> bool:
        return self.dret.actual() == PANELL_CARPETES and self.carpetes.isVisible()

    def _trobats_a_la_cerca(self) -> set | None:
        """Els documents que ha trobat la cerca a tot el projecte, si n'hi ha una."""
        r = self.cerca_projecte.resultat
        if r is None or r.error or not self.cerca_projecte.cerca.text().strip():
            return None
        return {d.clau for d in r.documents}

    def _obre_de_carpeta(self, clau, posicio: int | None) -> bool:
        """S'ha triat un document (o una escena) a les carpetes: s'obre i, si és una escena, s'hi va."""
        self.mostra_editor()
        element = self.nota_del_vault(clau) if isinstance(clau, Path) else clau
        if element is None or (element is not self.element and not self.obre_element(element)):
            return False
        if posicio is not None:
            text = self.editor.text_cru()
            inicis = [u.inici for u in qy.unitats(text) if u.titol is not None]
            if inicis:
                inici = min(inicis, key=lambda i: abs(i - posicio))
                self._selecciona_rang(text, inici, inici)
                self.editor.mostra_cursor_a_dalt()
        self.editor.setFocus()
        return True

    def _obre_de_la_taula(self, clau, posicio: int | None) -> bool:
        """S'ha triat una fila de la taula: s'obre, amb la tira per tornar-hi o passar a la següent."""
        entrades = [f.entrada for f in self.taula.model.files]
        i = next((i for i, e in enumerate(entrades) if e.clau is clau and e.posicio == posicio), -1)
        obert = self._obre_de_carpeta(clau, posicio)
        self.tira_taula.posa(self.taula.nom(), entrades, i)
        self._actualitza_tira_taula()
        return obert

    def _commuta_previa(self, activa: bool) -> None:
        """El botó de la taula: la vista prèvia de la fila triada, al panell de consulta."""
        config().setValue("finestra/taula_previa", activa)
        if not activa:
            self._acaba_previa()
        elif self.taula_visible():
            self.taula.previsualitza()

    def _previsualitza(self, clau, posicio: int | None) -> bool:
        """La fila triada de la taula, al panell de consulta (una escena, al seu lloc). El teclat es
        queda a la taula. El que hi havia al panell torna en acabar (`_acaba_previa`)."""
        if not self.taula_visible() or self.projecte is None:
            return False
        c, p = self.consulta, self._previa
        element = self.nota_del_vault(clau, avisa=False) if isinstance(clau, Path) else clau
        if p is not None and element is not None and c.element is element \
                and (p.element, p.posicio) == (element, posicio):
            return c.refresca()  # la mateixa fila (la taula s'ha refet): on s'era
        if element is None or not element.cami.exists():
            self.statusBar().showMessage(_("Aquest document ja no es pot llegir."), 4000)
            return False
        if p is None:
            p = self._previa = _Previa(c.on_soc(), self.a_consulta.isChecked(), not c.isHidden())
        p.element, p.posicio = element, posicio
        if not c.mostra(element):
            return False
        if not self.a_consulta.isChecked():
            self.a_consulta.trigger()
        if self.a_concentracio.isChecked():
            c.show()
        if posicio is not None:
            text = c.editor.text_cru()
            inicis = [u.inici for u in qy.unitats(text) if u.titol is not None]
            if inicis:
                c.ves_a_escena(min(range(len(inicis)), key=lambda i: abs(inicis[i] - posicio)))
        return True

    def _acaba_previa(self) -> None:
        """Es deixa la taula o la vista prèvia: el panell de consulta, com era. Si des del panell
        s'ha anat a un altre document (un enllaç), s'hi queda."""
        p, self._previa = self._previa, None
        c = self.consulta
        if p is None or c.element is not p.element:
            return
        abans = p.abans
        if abans is None:
            c.buida()
        elif isinstance(e := abans.element, FitxerConsultat):
            if c.mostra_fitxer(e.cami, e.arrel):
                self._restaura_fitxer_consultat()  # la pàgina i el zoom
            else:
                c.buida()
        elif e is p.element or e.cami.exists() and c.mostra(e):
            c.ves_al_lloc(abans)
        else:
            c.buida()
        if self.a_consulta.isChecked() and (not p.visible or c.element is None):
            self.a_consulta.trigger()
        elif self.a_concentracio.isChecked():
            c.setVisible(p.es_veia)

    def torna_a_la_taula(self) -> bool:
        """El botó de la tira: la taula, amb la fila de l'últim resultat que s'ha obert."""
        if (entrada := self.tira_taula.actual()) is not None:
            self.taula.selecciona(entrada)
        return self.mostra_taula(True)

    def _actualitza_tira_taula(self) -> None:
        if self.tira_taula.activa:
            self.tira_taula.segueix(self.element)
            self.tira_taula.setVisible(not self.a_concentracio.isChecked())

    def _cerca_carpeta(self, consulta: str, ambit: str, escenes: bool) -> None:
        """Doble clic a una carpeta: la seva consulta, a la cerca (§16 bis)."""
        self.cerca_projecte.escenes.setChecked(escenes)
        self.mostra_cerca_projecte(consulta, ambit=ambit)

    # ------------------------------------------------------------ esquema del document (§31)

    def mostra_esquema(self) -> PanellEsquema:
        """Ctrl+Alt+O: els títols del document obert, al lateral dret."""
        self.mostra_panell_dret(PANELL_ESQUEMA)
        self.esquema.comenca()
        self._marca_esquema()
        return self.esquema

    def _esquema_visible(self) -> bool:
        return self.dret.actual() == PANELL_ESQUEMA and self.esquema.isVisible()

    def _esquema_de(self):
        """(títol, esquema) del document de l'editor, o None si no n'hi ha cap obert."""
        if self.element is None:
            return None
        text = self.editor.text_cru()
        if self._cau_esquema is None or self._cau_esquema[0] != text:
            self._cau_esquema = (text, esq.troba(text))
        nom = self._nom_de_font(self.element.cami) if isinstance(self.element, vlt.NotaVault) else self.element.titol
        return nom, self._cau_esquema[1]

    def _refes_esquema(self) -> None:
        self.esquema.refes()
        self._marca_esquema()

    def _marca_esquema(self) -> None:
        """La secció on és el cursor, marcada al panell."""
        if self._esquema_visible() and self.element is not None:
            self.esquema.marca_linia(self.editor.textCursor().blockNumber())

    def mou_seccio(self, k: int, direccio: int) -> bool:
        """Alt+↑/↓ a l'esquema: la secció `k` (amb les subseccions) per sobre de l'anterior del
        mateix nivell o per sota de la següent, a l'editor i en un sol pas de desfer (§31). El
        teclat es queda a l'esquema, amb la secció moguda triada."""
        if self.element is None:
            return False
        if self.editor.isReadOnly():
            self.statusBar().showMessage(_("Aquest document no es pot canviar."), 4000)
            return False
        text = self.editor.text_cru()
        esquema = esq.troba(text)
        if not 0 <= k < len(esquema.titols):
            return False
        m = esq.mou(text, esquema, k, direccio)
        if m is None:
            self.statusBar().showMessage(_("Ja és la primera secció del seu nivell.") if direccio < 0
                                         else _("Ja és la darrera secció del seu nivell."), 4000)
            return False
        (a, b), = a_utf16(text, [(m.inici, m.fi)])
        cursor = QTextCursor(self.editor.document())
        cursor.beginEditBlock()
        cursor.setPosition(a)
        cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(m.nou)
        cursor.endEditBlock()
        nou = self.editor.text_cru()
        (t, _t), = a_utf16(nou, [(m.titol, m.titol)])
        cursor = self.editor.textCursor()
        cursor.setPosition(t)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self._refes_esquema()
        self.statusBar().showMessage(_("Secció moguda (Ctrl+Z, a l'editor, ho desfà)."), 4000)
        return True

    def _ves_a_linia(self, linia: int, focus: bool) -> None:
        """Porta l'editor a l'inici de la línia `linia` (un títol de l'esquema)."""
        if self.element is None:
            return
        self.mostra_editor()
        bloc = self.editor.document().findBlockByNumber(linia)
        if not bloc.isValid():
            return
        cursor = self.editor.textCursor()
        cursor.setPosition(bloc.position())
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        if focus:
            self.editor.setFocus()

    def _nom_de_font(self, font: "Element | Path") -> str:
        if isinstance(font, Path):
            nom = font.name
            return nom[:-3] if nom[-3:].lower() == ".md" else nom
        return font.titol

    def _mencions_visibles(self) -> bool:
        return self.dret.actual() == PANELL_MENCIONS and self.mencions.isVisible()

    def _textos_de_mencions(self, rellegeix: bool) -> list:
        """El projecte (amb el text de l'editor) i el vault. Sense `rellegeix`, les notes del
        vault són les de la darrera vegada (mentre s'escriu, només canvia l'obert)."""
        obert = self.editor.text_cru() if self.element is not None else None
        textos = cp.textos(self.projecte, cp.TOT, self.element, obert)
        if rellegeix or not self._vault_mencions:
            self._vault_mencions = self._textos_del_vault(None)
            if self._index_vault is not None:
                # Els fitxers nous, una sola vegada: els que s'acaben de veure en llegir el vault.
                if self._textos_vault is not None and self._textos_vault.arrel == self._index_vault.arrel:
                    self._index_vault.posa_camins(self._textos_vault.camins)
                else:
                    self._index_vault.invalida()
            vives = [e for e, _t in textos] + [c for c, _t in self._vault_mencions]
            self._mencions.oblida(vives)
            self._preparats.oblida(vives)
        vault = self._vault_mencions
        if isinstance(self.element, vlt.NotaVault) and obert is not None:
            vault = [(c, obert if c == self.element.cami else t) for c, t in vault]
        return textos + vault

    def _noms_i_clau(self, objectiu: "Element | Path") -> tuple[list[str], list[str], object]:
        """Els noms per cercar-lo, els noms per escriure un enllaç que hi porti (a part del
        que es menciona) i el filtre ràpid dels enllaços (`mencions.Mencions.troba`)."""
        if isinstance(objectiu, Path):
            nota = self._notes_vault.get(objectiu)
            alies = nota.alies if nota is not None else []
            if nota is None:
                try:
                    alies = vlt.NotaVault.llegeix(objectiu, self.vault or objectiu.parent, "").alies
                except (OSError, UnicodeDecodeError):
                    alies = []
            nom = objectiu.name.casefold()
            es_nota = vlt.tipus_de(objectiu.name) == vlt.NOTA

            def clau(desti: str) -> bool:
                d = posixpath.basename(posixpath.normpath(desti.strip().replace("\\", "/")))
                if vlt.tipus_de(d) is None:
                    d += ".md"
                return d.casefold() == nom

            try:
                sencer = objectiu.relative_to(self.vault).as_posix() if self.vault else objectiu.name
            except ValueError:
                sencer = objectiu.name
            per_enllac = [objectiu.stem if es_nota else objectiu.name, sencer[:-3] if es_nota else sencer]
            return (mn.noms(objectiu.stem, alies) if es_nota else []), per_enllac, clau
        claus = {normalitza(n) for n in [objectiu.cami.stem, objectiu.titol, *objectiu.alies] if n}

        def clau(desti: str) -> bool:
            nom = desti.strip().rsplit("/", 1)[-1]
            if nom.casefold().endswith(".md"):
                nom = nom[:-3]
            return normalitza(nom) in claus

        return mn.noms(objectiu.titol, objectiu.alies), [objectiu.titol, objectiu.cami.stem], clau

    def _resol_de(self, desti: str, font: "Element | Path"):
        return self._destinacio(desti, font if isinstance(font, Path) else None, refresca=False)

    def _mencions_de(self, objectiu: "Element | Path", rellegeix: bool) -> mn.Resultat | None:
        """None si la preparació en segon pla no ha acabat: el panell l'espera, en lloc de
        preparar-ho tot de cop (uns 5 s amb 30.000 notes), i es refà en acabar (§32)."""
        if self.projecte is None:
            return mn.Resultat()
        espera = 0 if self.mencions.esperant is not None else ESPERA_PREPARACIO_MS
        if not self._avanca_preparacio(espera):
            return None
        noms_, _per_enllac, clau = self._noms_i_clau(objectiu)
        textos = self._textos_de_mencions(rellegeix)
        resultat = self._mencions.troba(objectiu, noms_, textos, clau, self._resol_de)
        # Una fitxa portada del vault: també els enllaços a la nota d'on ve (§28). Els de la
        # mateixa fitxa no hi compten.
        nota = self.nota_d_origen(objectiu) if isinstance(objectiu, Element) else None
        if nota is not None:
            _noms, _per_enllac, clau = self._noms_i_clau(nota)
            a_la_nota = self._mencions.troba(
                nota, [], [(f, t) for f, t in textos if f is not objectiu], clau, self._resol_de)
            resultat.nota = nota
            resultat.recerca, resultat.total_recerca = a_la_nota.enllacos, a_la_nota.total_enllacos
        return resultat

    def _obre_mencio(self, mencio: mn.Mencio, ves: bool) -> bool:
        """Obre el document on és (si cal) i hi selecciona la menció o l'enllaç."""
        self.mostra_editor()
        font = mencio.font
        element = self.nota_del_vault(font) if isinstance(font, Path) else font
        if element is None:
            return False
        if element is not self.element:
            self._obrint_mencio = True
            try:
                if not self.obre_element(element):
                    return False
            finally:
                self._obrint_mencio = False
        text = self.editor.text_cru()
        if text[mencio.inici:mencio.fi] != mencio.context.trobat:
            self.statusBar().showMessage(_("Ja no hi és: el document ha canviat."), 4000)
            return False
        self._selecciona_rang(text, mencio.inici, mencio.fi)
        if ves:
            self.editor.setFocus()
        return True

    def pregunta_enllaca_mencions(self, mencions: int, documents: int) -> bool:
        resposta = QMessageBox.question(
            self, _("Converteix en enllaç"),
            ngettext("Es convertirà {} menció en enllaç", "Es convertiran {} mencions en enllaç", mencions).format(mencions)
            + " " + ngettext("en {} document.", "en {} documents.", documents).format(documents) + "\n\n"
            + _("Abans es desa una còpia de cada document a les instantànies."))
        return resposta == QMessageBox.StandardButton.Yes

    def _reescriu_document(self, font, canvia: "Callable[[str], tuple[str, int]]") -> int:
        """Aplica `canvia` (el text, amb salts `\\n` → el nou i quants canvis) a un document del
        projecte o del vault. L'obert, a l'editor (un sol pas de desfer); un altre, al fitxer, amb
        instantània (P4). Torna quants canvis. `NoEsPotSubstituir`, `CapitolTancat`,
        `ConflicteExtern`… si no s'hi pot escriure."""
        obert = self.element is not None and (
            font is self.element or (isinstance(font, Path) and isinstance(self.element, vlt.NotaVault)
                                     and self.element.cami == font))
        cessio.comprova(font if isinstance(font, Path) else font.cami)
        if obert:
            if self.editor.isReadOnly():
                raise cp.NoEsPotSubstituir(self._nom_de_font(font))
            nou, n = canvia(self.editor.text_cru())
            if n:
                self._substitueix_text(nou)
        elif isinstance(font, Path):
            llegit = fitxer.llegeix(font)
            crlf = "\r\n" in llegit.text
            nou, n = canvia(llegit.text.replace("\r\n", "\n"))
            if n:
                relatiu = font.relative_to(self.vault).as_posix()
                versions.desa(self.vault, relatiu, fitxer.codifica(llegit.text, llegit.bom))
                fitxer.desa(font, nou.replace("\n", "\r\n") if crlf else nou,
                            empremta=llegit.empremta, bom=llegit.bom)
                self._notes_vault.pop(font, None)  # la d'abans ja no hi és
        else:
            if font.modificat:
                raise cp.NoEsPotSubstituir(font.relatiu)
            if font.ha_canviat_al_disc():
                font.recarrega()
            if isinstance(font, Capitol) and font.tancat:
                raise CapitolTancat(font.relatiu)
            actual = font.document.text()
            crlf = "\r\n" in actual
            nou, n = canvia(actual.replace("\r\n", "\n") if crlf else actual)
            if n:
                font.document = Document.de_text(nou.replace("\n", "\r\n") if crlf else nou)
                font.desa()
        return n

    def enllaca_mencions(self, mencions: list) -> int:
        """Converteix les mencions sense enllaç en `[[…]]` que porten al document del panell
        (§28). La del document obert, a l'editor (un sol pas de desfer); les altres, al fitxer,
        amb instantània (P4). Un capítol tancat o un document amb canvis per desar es deixen.
        Si n'hi ha més d'una, abans es pregunta. Torna quantes s'han convertit."""
        objectiu = self.mencions.objectiu
        mencions = [m for m in mencions if not m.enllac]
        if objectiu is None or not mencions or self.projecte is None:
            return 0
        _noms, per_enllac, _clau = self._noms_i_clau(objectiu)
        per_font: dict = {}
        sense = []
        for m in mencions:
            nou = mn.enllac_per(m.context.trobat, per_enllac,
                                lambda c, f=m.font: self._resol_de(c, f) == objectiu)
            if nou is None:
                sense.append(m)
                continue
            per_font.setdefault(m.font, []).append((m.inici, m.fi, m.context.trobat, nou))
        fonts = list(per_font)
        n_total = sum(len(v) for v in per_font.values())
        if n_total > 1 and not self.pregunta_enllaca_mencions(n_total, len(fonts)):
            return 0
        fetes, errors = 0, []
        for font in fonts:
            canvis = per_font[font]
            try:
                n = self._reescriu_document(font, lambda text, canvis=canvis: mn.enllaca(text, canvis))
            except cp.NoEsPotSubstituir:
                errors.append(_("{}: té canvis sense desar o és bloquejat").format(self._nom_de_font(font)))
                continue
            except (ConflicteExtern, CapitolTancat, OSError, UnicodeDecodeError, ValueError) as err:
                errors.append(f"{self._nom_de_font(font)}: {err}")
                continue
            fetes += n
            if n < len(canvis):
                errors.append(_("{}: el text ha canviat").format(self._nom_de_font(font)))
        if sense:
            errors.append(ngettext("{} no té cap enllaç que hi porti", "{} no tenen cap enllaç que hi porti",
                                   len(sense)).format(len(sense)))
        if self.consulta.element is not None:
            self.consulta.refresca()
        self.mencions.refes(rellegeix=True)
        missatge = ngettext("{} menció convertida en enllaç", "{} mencions convertides en enllaç", fetes).format(fetes)
        if errors:
            missatge += " · " + _("no s'ha pogut: {}").format("; ".join(errors))
        self.statusBar().showMessage(missatge, 10000)
        return fetes

    def _aparicions_visibles(self) -> bool:
        return self.esquerra.currentWidget() is self.aparicions and self.aparicions.isVisible()

    def _obre_aparicio(self, aparicio: "apr.Aparicio", ves: bool) -> bool:
        """Obre el capítol (si cal) i hi selecciona la primera menció de la unitat o, si
        només hi és per les metadades, el títol de l'escena."""
        self.mostra_editor()
        capitol = aparicio.capitol
        if capitol is not self.element and not self.obre_element(capitol):
            return False
        text = self.editor.text_cru()
        ara = [a for a in apr.troba(self.projecte, self.aparicions.fitxa, [(capitol, text)])
               if a.ordinal == aparicio.ordinal]
        if not ara:
            self.statusBar().showMessage(_("Ja no hi és: el capítol ha canviat."), 4000)
            return False
        self._selecciona_rang(text, ara[0].inici, ara[0].fi)
        if ves:
            self.editor.setFocus()
        return True

    def _marques_visibles(self) -> bool:
        return self.esquerra.currentWidget() is self.marques and self.marques.isVisible()

    def _marques_de_l_editor(self) -> tuple[str, list[rv.Marca]]:
        """Les marques del document obert; d'una nota del vault, només les per a mi (§17)."""
        text = self.editor.text_cru()
        return text, rv.troba(text, vault=isinstance(self.element, vlt.NotaVault))

    def _selecciona_rang(self, text: str, inici: int, fi: int) -> None:
        (a, b), = a_utf16(text, [(inici, fi)])
        cursor = self.editor.textCursor()
        cursor.setPosition(a)
        cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()

    def _marca_del_panell(self, capitol, ordinal: int) -> tuple[str, rv.Marca] | None:
        """Obre el capítol o la nota del vault (si cal) i hi torna a trobar la marca `ordinal`
        del panell."""
        self.mostra_editor()
        if isinstance(capitol, Path):  # una nota del vault
            capitol = self.nota_del_vault(capitol)
            if capitol is None:
                return None
        if capitol is not self.element and not self.obre_element(capitol):
            return None
        text, marques = self._marques_de_l_editor()
        marques = self.marques.filtra(marques)
        if not marques:
            self.statusBar().showMessage(_("Ja no hi és: el capítol ha canviat."), 4000)
            return None
        return text, marques[min(ordinal, len(marques) - 1)]

    def _obre_marca(self, capitol: Capitol, _marca, ordinal: int, ves: bool) -> bool:
        trobada = self._marca_del_panell(capitol, ordinal)
        if trobada is None:
            return False
        text, m = trobada
        self._selecciona_rang(text, m.inici, m.fi)
        if ves:
            self.editor.setFocus()
        return True

    def _pot_resoldre(self) -> bool:
        if self.element is None:
            return False
        if self.editor.isReadOnly():
            self._demana_editar_tancat()  # el capítol tancat demana confirmació
        return not self.editor.isReadOnly()

    def _aplica_canvi(self, text: str, canvi: rv.Canvi) -> None:
        (a, b), = a_utf16(text, [(canvi.inici, canvi.fi)])
        cursor = QTextCursor(self.editor.document())
        cursor.beginEditBlock()
        cursor.setPosition(a)
        cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(canvi.text)
        cursor.endEditBlock()
        cursor.setPosition(a + len(canvi.text.encode("utf-16-le")) // 2)
        self.editor.setTextCursor(cursor)

    def _resol_des_del_panell(self, capitol: Capitol, _marca, ordinal: int, accepta: bool) -> bool:
        trobada = self._marca_del_panell(capitol, ordinal)
        if trobada is None or not self._pot_resoldre():
            return False
        text, m = trobada
        if not accepta and m.tipus not in rv.REVISIO:
            return False
        self._aplica_canvi(text, rv.resol(text, m, accepta))
        self.marques.refes(conserva=(capitol, ordinal))
        if (seguent := self.marques.actual()) is not None and revisio_ui.mateix(seguent[0], capitol):
            self._obre_marca(capitol, seguent[1], seguent[2], ves=False)
        return True

    def resol_marca(self, accepta: bool) -> bool:
        """Ctrl+Alt+A / Ctrl+Alt+R: accepta o rebutja la marca on és el cursor."""
        if self.element is None:
            return False
        text, marques = self._marques_de_l_editor()
        pos = de_utf16(text, self.editor.textCursor().selectionStart())
        m = rv.a_la_posicio(marques, pos)
        if m is None:
            self.statusBar().showMessage(_("El cursor no és en cap marca."), 4000)
            return False
        if not accepta and m.tipus not in rv.REVISIO:
            self.statusBar().showMessage(_("Només es pot rebutjar un afegit, un tret o una substitució."), 5000)
            return False
        if not self._pot_resoldre():
            return False
        self._aplica_canvi(text, rv.resol(text, m, accepta))
        if self._marques_visibles():
            self.marques.refes()
        return True

    def salta_marca(self, pas: int) -> bool:
        """Ctrl+Alt+N / Ctrl+Alt+P: selecciona la marca següent o l'anterior del capítol."""
        if self.element is None:
            return False
        text, marques = self._marques_de_l_editor()
        if not marques:
            self.statusBar().showMessage(_("Aquest document no té cap marca."), 4000)
            return False
        cursor = self.editor.textCursor()
        if pas > 0:
            pos = de_utf16(text, cursor.selectionEnd() if cursor.hasSelection() else cursor.position())
            m = next((m for m in marques if m.inici >= pos), None)
            if m is None:
                m = marques[0]
                self.statusBar().showMessage(_("S'ha tornat a començar pel principi"), 3000)
        else:
            pos = de_utf16(text, cursor.selectionStart())
            m = next((m for m in reversed(marques) if m.fi <= pos), None)
            if m is None:
                m = marques[-1]
                self.statusBar().showMessage(_("S'ha tornat a començar pel final"), 3000)
        self._selecciona_rang(text, m.inici, m.fi)
        return True

    def resol_totes(self, capitol: Capitol, accepta: bool) -> bool:
        """Accepta o rebutja totes les revisions del capítol, en un sol pas de desfer."""
        self.mostra_editor()
        if capitol is not self.element and not self.obre_element(capitol):
            return False
        text, marques = self._marques_de_l_editor()
        n = sum(m.tipus in rv.REVISIO for m in marques)
        if not n or not self._pot_resoldre():
            return False
        pregunta = (_("Vols acceptar les {} revisions de «{}»?") if accepta
                    else _("Vols rebutjar les {} revisions de «{}»?")).format(n, capitol.titol)
        if QMessageBox.question(self, _("Revisió"), pregunta + "\n" + _("Es pot desfer amb Ctrl+Z.")) \
                != QMessageBox.StandardButton.Yes:
            return False
        self._substitueix_text(rv.resol_totes(text, marques, accepta))
        if self._marques_visibles():
            self.marques.refes()
        return True

    # ------------------------------------------------------------ panell de consulta

    def _mostra_consulta(self, visible: bool) -> None:
        """Visualitza → Panell de consulta. Si encara no hi ha res, s'hi posa el document obert."""
        if not visible and self._previa is not None:  # s'ha tancat el panell: ja no es vol la vista prèvia
            self._previa.visible = False
            self.taula.b_previa.setChecked(False)
        if visible and self.consulta.element is None:
            if self.element is None:
                self.a_consulta.setChecked(False)
                return
            self.consulta.mostra(self.element)
        if visible and not self.a_concentracio.isChecked():
            self.consulta.show()
            if self.centre.sizes()[self.centre.indexOf(self.consulta)] == 0:  # plegat arrossegant el divisor
                self._centre_a_meitats()
        else:
            if not visible and self.consulta.isAncestorOf(QApplication.focusWidget()):
                self.editor.setFocus()
            self.consulta.setVisible(visible and not self.a_concentracio.isChecked())
        self._ajusta_centre()
        if visible:
            self._alinea_consulta()

    def _posa_mode_lectura(self, actiu: bool) -> None:
        """El panell de consulta en mode lectura (el document formatat, com es llegirà, §24) o
        amb el text tal com és al fitxer. És el botó de la capçalera del panell."""
        config().setValue("finestra/consulta_lectura", actiu)
        self._consell_lectura(actiu)
        for a in (self.a_consulta_lectura, self.a_lectura_panell):
            a.blockSignals(True)
            a.setChecked(actiu)
            a.blockSignals(False)
        self.consulta.posa_lectura(actiu)
        self._alinea_consulta()

    def _consulta_lectura(self, actiu: bool) -> None:
        """Visualitza → Panell de consulta en mode lectura: en marcar-lo, el panell s'obre amb
        el document de l'editor, formatat; en desmarcar-lo, torna al text del fitxer."""
        if actiu and self.element is not None:
            self.llegeix_document()
        else:
            self._posa_mode_lectura(actiu)

    def _actualitza_obre_consulta(self) -> None:
        """Obre a l'editor (capçalera del panell, botó dret i menú Visualitza): només amb un
        document de text al panell (no un PDF ni una imatge) que no sigui ja el de l'editor."""
        if not hasattr(self, "a_obre_consulta"):
            return
        e = self.consulta.element
        pot = isinstance(e, Element) and e is not self.element
        self.a_obre_consulta.setEnabled(pot)
        if hasattr(self, "a_exporta_consulta"):
            self.a_exporta_consulta.setEnabled(isinstance(e, Element))
        if (boto := self.consulta.botons.get("obre_consulta_a_editor")) is not None:
            boto.setVisible(pot)
        # Retallar una zona, només amb un PDF o una imatge al panell.
        fitxer = self.consulta.es_fitxer() and self.consulta.visor.font is not None
        zona = self.consulta.visor.a_zona
        if not fitxer:
            zona.setChecked(False)
        zona.setEnabled(fitxer)
        if (boto := self.consulta.botons.get("retalla_zona")) is not None:
            boto.setVisible(fitxer)
        # Desplaçar junts, només amb el mateix document (de text) a tots dos llocs.
        mateix = isinstance(e, Element) and e is self.element
        if (boto := self.consulta.botons.get("sincronitza_consulta")) is not None:
            boto.setVisible(mateix)
        if mateix:
            self._alinea_consulta()

    def obre_consulta_a_editor(self) -> bool:
        """El document del panell de consulta, a l'editor; el panell el continua mostrant."""
        e = self.consulta.element
        if not isinstance(e, Element) or e is self.element:
            return False
        self.mostra_editor()
        return self.obre_element(e)

    def llegeix_document(self) -> bool:
        """Ctrl+Alt+L (i el menú del botó dret de l'editor): el document de l'editor,
        formatat, al panell de consulta."""
        if self.element is None:
            self.statusBar().showMessage(_("No hi ha cap document obert per llegir."), 4000)
            return False
        self._posa_mode_lectura(True)
        return self.consulta_element(self.element)

    def _consulta_a_sota(self, a_sota: bool) -> None:
        config().setValue("finestra/consulta_a_sota", a_sota)
        self.centre.setOrientation(Qt.Orientation.Vertical if a_sota else Qt.Orientation.Horizontal)
        self._centre_a_meitats()

    def _centre_a_meitats(self) -> None:
        total = sum(self.centre.sizes())
        self.centre.setSizes([total - total // 2, total // 2])

    def _ajusta_centre(self) -> None:
        """Sense document a l'editor (ni l'outliner), el panell de consulta, si es veu, ocupa
        tot el centre; l'editor torna, amb la mida que tenia, en obrir-ne un o amagar el panell."""
        sol = self.element is None and self._editor_al_centre() and not self.consulta.isHidden()
        if sol and self.pila.isAncestorOf(QApplication.focusWidget()):
            self.consulta.setFocus()
        self.pila.setVisible(not sol)

    def consulta_primer(self) -> bool:
        """El panell de consulta és a l'esquerra (o a dalt) de l'editor."""
        return self.centre.indexOf(self.consulta) == 0

    def mou_consulta(self, vertical: bool) -> None:
        """Els botons ⇄ (`vertical` fals) i ⇅ de la capçalera del panell. Si ja és en aquesta
        direcció, passa a l'altra banda de l'editor (esquerra ↔ dreta, dalt ↔ baix); si no, hi
        gira i es queda a la mateixa banda (l'esquerra és dalt, la dreta és baix)."""
        primer = self.consulta_primer()
        if self.a_consulta_a_sota.isChecked() == vertical:
            primer = not primer
            config().setValue("finestra/consulta_primer", primer)
            self._ordena_centre(primer)
        else:
            self.a_consulta_a_sota.setChecked(vertical)  # Visualitza → a dalt o a sota
            self._consulta_a_sota(vertical)
        if self.consulta.element is not None and not self.a_consulta.isChecked():
            self.a_consulta.trigger()  # es vol veure on va

    def _ordena_centre(self, consulta_primer: bool) -> None:
        """El panell de consulta abans o després de l'editor, cadascun amb la mida que tenia.
        L'editor no es pot plegar arrossegant el divisor, i és el que s'eixampla."""
        if (self.centre.indexOf(self.consulta) == 0) != consulta_primer:
            mides = self.centre.sizes()
            self.centre.insertWidget(0 if consulta_primer else 1, self.consulta)
            self.centre.setSizes(mides[::-1])
        i_pila = self.centre.indexOf(self.pila)
        for i in range(self.centre.count()):
            self.centre.setCollapsible(i, i != i_pila)
            self.centre.setStretchFactor(i, 1 if i == i_pila else 0)

    def consulta_element(self, element: Element, escena: int | None = None) -> bool:
        """Posa el capítol (o l'escena) o la fitxa al panell de consulta i el mostra."""
        if not self.consulta.mostra(element, escena):
            QMessageBox.warning(self, _("No s'ha pogut consultar"), element.relatiu)
            return False
        if not self.a_consulta.isChecked():
            self.a_consulta.trigger()
        if self.a_concentracio.isChecked():  # s'ha demanat expressament: també es veu
            self.consulta.show()
        return True

    def consulta_fitxer(self, cami: Path, pagina: int | None = None, seccio: str | None = None,
                        ancora: tuple[str, str] | None = None, fora: bool = True) -> bool:
        """Un PDF, una imatge o un EPUB, al panell de consulta; amb `pagina` (0, la primera), s'hi
        va (si ja hi era, sense tornar-lo a llegir; un EPUB no té pàgines). Si no s'hi pot mostrar
        (un format que Qt no llegeix, un PDF malmès o sense pypdfium2, un EPUB amb DRM), amb el
        programa del sistema, sense la pàgina (amb `fora=False`, només s'avisa). D'un EPUB, `seccio` és el títol d'una entrada de
        l'índex, on es va (com `#page=` en un PDF). D'un PDF, `ancora` (`cita.llegeix_ancora`)
        és el text de la pàgina on es va, seleccionat; si no hi és, la pàgina."""
        arrel = self.vault if self.vault is not None and cami.is_relative_to(self.vault) else cami.parent
        nou = not (self.consulta.es_fitxer() and self.consulta.element.cami == cami)
        if not self.consulta.mostra_fitxer(cami, arrel):
            if not fora:
                self.statusBar().showMessage(
                    _("{} no es pot mostrar al panell de consulta: doble clic per obrir-lo amb el programa del "
                      "sistema.").format(cami.name), 6000)
                return False
            self.statusBar().showMessage(
                _("{} no es pot mostrar al panell de consulta: s'obre amb el programa del sistema.").format(cami.name),
                6000)
            return self.obre_fora(cami)
        if nou:
            self._restaura_fitxer_consultat()
        if not self.a_consulta.isChecked():
            self.a_consulta.trigger()
        if self.a_concentracio.isChecked():
            self.consulta.show()
        if self.consulta.es_epub():
            if seccio and not self.consulta.epub.ves_a_titol(seccio):
                self.statusBar().showMessage(_("«{}» no és a l'índex del llibre.").format(seccio), 5000)
        elif pagina is not None:
            if not (ancora and self.consulta.visor.ves_al_text(pagina, *ancora)):
                self.consulta.visor.situa(pagina)
                if ancora:
                    self.statusBar().showMessage(
                        _("El text de l'enllaç no és a la pàgina {}: es mostra la pàgina.").format(
                            self.consulta.visor.etiqueta(pagina)), 5000)
        return True

    def _recorda_fitxer_consultat(self) -> None:
        """La pàgina (i el zoom) del PDF o la imatge del panell, o on s'és de l'EPUB, per tornar-hi
        quan es torni a consultar."""
        c = self.consulta
        if (on := c.posicio_fitxer()) is not None:
            self.posicions.recorda_pagina(c.element.arrel, c.element.relatiu, *on, c.zoom_fitxer())

    def _restaura_fitxer_consultat(self) -> None:
        c = self.consulta
        if c.es_fitxer() and (on := self.posicions.pagina(c.element.arrel, c.element.relatiu)) is not None:
            c.restaura_fitxer(*on)

    def _referencia(self, e) -> dict | None:
        """Com es desa un document (del projecte o del vault) a `noto.json` o `.noto/estat.json`: {"relatiu",
        "vault"}, o None si no és de cap dels dos."""
        if e is None or self.projecte is None:
            return None
        del_vault = isinstance(e, (FitxerConsultat, vlt.NotaVault))
        if not del_vault and e.cami.is_relative_to(self.projecte.arrel):
            return {"relatiu": e.relatiu, "vault": False}
        if del_vault and self.vault is not None and e.cami.is_relative_to(self.vault):
            return {"relatiu": e.cami.relative_to(self.vault).as_posix(), "vault": True}
        return None

    def _de_referencia(self, d: dict | None) -> Element | Path | None:
        """El que diu `_referencia`: l'element del projecte o la nota del vault, o el camí d'un
        altre fitxer del vault. None si ja no hi és."""
        if not isinstance(d, dict) or not isinstance(d.get("relatiu"), str):
            return None
        if d.get("vault") is True:
            cami = self.vault / d["relatiu"] if self.vault is not None else None
            if cami is None or not cami.is_file() or not cami.resolve().is_relative_to(self.vault.resolve()):
                return None
            return self.nota_del_vault(cami) if vlt.tipus_de(cami) == vlt.NOTA else cami
        return next((e for e in self.projecte.elements() if e.relatiu == d["relatiu"]), None)

    def _estat_consulta(self) -> dict | None:
        """Què hi ha al panell de consulta, on s'és i si es veu."""
        c = self.consulta
        dades = self._referencia(c.element)
        if dades is not None:
            dades["visible"] = self.a_consulta.isChecked()
            dades["posicio"] = None if c.es_fitxer() else c.editor.cursorForPosition(QPoint(0, 0)).position()
        return dades

    def _recorda_consulta(self) -> None:
        """En deixar el projecte: què hi ha al panell de consulta, on s'és i si es veu."""
        if self.projecte is None:
            return
        self._acaba_previa()
        self._recorda_fitxer_consultat()
        self.posicions.recorda_consulta(self.projecte.arrel, self._estat_consulta())

    def _restaura_consulta(self) -> None:
        """En obrir el projecte: el panell de consulta com es va deixar (`_recorda_consulta`).
        El que ja no hi és, o no es pot mostrar al panell, no s'obre (tampoc fora)."""
        d = self.posicions.consulta(self.projecte.arrel)
        if d is not None:
            self._posa_consulta(d)

    def _posa_consulta(self, d: dict) -> bool:
        """Posa al panell el que diu `d` (`_estat_consulta`; si és un PDF o una imatge i porta
        `pagina`, s'hi va) i el mostra si `visible`. False si no s'hi ha pogut posar."""
        c = self.consulta
        que = self._de_referencia(d)
        if isinstance(que, Path):
            if not self.es_visible_al_panell(que) or not c.mostra_fitxer(que, self.vault):
                return False
            if isinstance(d.get("pagina"), int):
                zoom = d.get("zoom")
                c.restaura_fitxer(d["pagina"], float(d.get("dins") or 0.0),
                                  float(zoom) if isinstance(zoom, (int, float)) and zoom > 0 else None)
            else:
                self._restaura_fitxer_consultat()
        elif que is None or not c.mostra(que):
            if que is not None:
                c.buida()
            return False
        if d.get("visible") and not self.a_consulta.isChecked():
            self.a_consulta.trigger()
        if isinstance(d.get("posicio"), int) and d["posicio"] > 0 and not c.es_fitxer():
            element = c.element

            def ves() -> None:
                if c.element is element:
                    cursor = c.editor.textCursor()
                    cursor.setPosition(min(d["posicio"], c.editor.document().characterCount() - 1))
                    c.editor.setTextCursor(cursor)
                    c.editor.mostra_cursor_a_dalt()
            ves()
            QTimer.singleShot(0, ves)  # quan el panell ja té la mida
        return True

    # ------------------------------------------------------------ composició

    def _omple_menu_composicions(self) -> None:
        """Les composicions desades (la darrera que s'ha fet servir, marcada) i què s'hi pot fer."""
        m = self.m_composicions
        buida_menu(m)
        totes = self.posicions.composicions(self.projecte.arrel) if self.projecte is not None else []
        if totes:
            omple_arbre(m, totes, lambda c: self.restaura_composicio(c.nom), self._consell_composicio,
                        self.posicions.composicio(self.projecte.arrel).nom)
        else:
            m.addAction(_("Encara no n'hi ha cap")).setEnabled(False)
        m.addSeparator()
        for id_ in ("desa_composicio", "desa_composicio_com"):
            m.addAction(self.accions[id_])
        if totes:
            m.addSeparator()
            omple_arbre(m.addMenu(_("Canvia el nom")), totes, lambda c: self.canvia_nom_composicio(c.nom),
                        self._consell_composicio)
            omple_arbre(m.addMenu(_("Suprimeix")), totes, lambda c: self.suprimeix_composicio(c.nom),
                        self._consell_composicio)

    @staticmethod
    def _consell_composicio(c: Composicio) -> str:
        """Els documents que hi ha."""
        return "\n".join(d["relatiu"] for d in (c.dades.get("document"), c.dades.get("consulta"))
                         if isinstance(d, dict) and isinstance(d.get("relatiu"), str))

    def desa_composicio(self) -> dict | None:
        """Visualitza → Desa la composició…: com està tot ara. Pregunta si ha d'anar a la darrera
        composició que s'ha fet servir o a una de nova; si encara no n'hi ha cap, en demana el nom."""
        if self.projecte is None:
            return None
        actual = self.posicions.composicio(self.projecte.arrel)
        tria = self.pregunta_desa_composicio(actual) if actual is not None else "nova"
        if tria == "actualitza":
            return self._desa_composicio(actual.nom)
        return self.desa_composicio_com() if tria == "nova" else None

    def desa_composicio_com(self) -> dict | None:
        """Visualitza → Desa la composició com a…: amb un altre nom."""
        if self.projecte is None:
            return None
        nom = cp.nom_desada(self.demana_nom_composicio(
            _("Desa la composició"), cp.nom_proposat(self.element.titol) if self.element is not None else "") or "")
        if not nom:
            return None
        if self.posicions.composicio(self.projecte.arrel, nom) is not None \
                and not self.pregunta_sobreescriu_composicio(nom):
            return None
        return self._desa_composicio(nom)

    def _desa_composicio(self, nom: str) -> dict:
        dades = self._composicio_d_ara()
        self.posicions.recorda_composicio(self.projecte.arrel, nom, dades)
        self._actualitza_consells()
        self.statusBar().showMessage(_("S'ha desat la composició «{}».").format(cp.nom_visible_desada(nom)), 6000)
        return dades

    def canvia_nom_composicio(self, vell: str) -> bool:
        nou = cp.nom_desada(self.demana_nom_composicio(_("Canvia el nom de la composició"), vell) or "")
        if not nou or nou == vell:
            return False
        if nou.casefold() != vell.casefold() and self.posicions.composicio(self.projecte.arrel, nou) is not None \
                and not self.pregunta_sobreescriu_composicio(nou):
            return False
        self.posicions.canvia_nom_composicio(self.projecte.arrel, vell, nou)
        self._actualitza_consells()
        return True

    def suprimeix_composicio(self, nom: str) -> bool:
        if not self.pregunta_suprimeix_composicio(nom):
            return False
        self.posicions.suprimeix_composicio(self.projecte.arrel, nom)
        self._actualitza_consells()
        return True

    def demana_nom_composicio(self, titol: str, proposta: str) -> str | None:
        return demana_nom(self, titol, _("Nom de la composició:"), proposta,
                          self.posicions.composicions(self.projecte.arrel))

    def pregunta_desa_composicio(self, actual: Composicio) -> str | None:
        """On es desa com està tot ara: "actualitza" (a `actual`, que es perd com era), "nova" o None
        (enlloc). El botó per defecte és el que no substitueix res."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Question)
        caixa.setWindowTitle(_("Desa la composició"))
        caixa.setTextFormat(Qt.TextFormat.PlainText)
        caixa.setText(_("Vols actualitzar la composició «{}» o fer-ne una de nova?").format(
            cp.nom_visible_desada(actual.nom)))
        documents = self._consell_composicio(actual)
        caixa.setInformativeText((_("Ara hi ha desat:") + f"\n{documents}\n\n" if documents else "")
                                 + _("Si l'actualitzes, es perd com era."))
        actualitza = caixa.addButton(_("&Actualitza"), QMessageBox.ButtonRole.DestructiveRole)
        nova = caixa.addButton(_("Fes-ne una de &nova"), QMessageBox.ButtonRole.AcceptRole)
        cancella = caixa.addButton(_("&Cancel·la"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(nova)
        caixa.setEscapeButton(cancella)
        executa(caixa)
        boto = caixa.clickedButton()
        return "actualitza" if boto is actualitza else "nova" if boto is nova else None

    def pregunta_sobreescriu_composicio(self, nom: str) -> bool:
        S = QMessageBox.StandardButton
        return QMessageBox.question(self, _("Desa la composició"),
                                    _("Ja hi ha una composició «{}». Vols substituir-la?").format(nom),
                                    S.Yes | S.No, S.No) == S.Yes

    def pregunta_suprimeix_composicio(self, nom: str) -> bool:
        return QMessageBox.question(self, _("Suprimeix la composició"),
                                    _("Vols suprimir la composició desada «{}»?").format(nom)) \
            == QMessageBox.StandardButton.Yes

    def _composicio_d_ara(self) -> dict:
        """El document obert i el panell de consulta (amb on s'és a cadascun), què hi ha al centre,
        els laterals i les mides."""
        document = self._referencia(self.element)
        if document is not None:
            document["cursor"] = self.editor.textCursor().position()
            document["dalt"] = self.editor.cursorForPosition(QPoint(0, 0)).position()
        consulta = self._estat_consulta()
        if consulta is not None and (on := self.consulta.posicio_fitxer()) is not None:
            consulta["pagina"], consulta["dins"] = on
            consulta["zoom"] = self.consulta.zoom_fitxer()
        dades = {"document": document, "consulta": consulta, "divisor": self.divisor.sizes(),
                 "centre": self.centre.sizes(), "consulta_a_sota": self.a_consulta_a_sota.isChecked(),
                 "consulta_primer": self.consulta_primer(),
                 "vista": "outliner" if self.outliner_visible() else "taula" if self.taula_visible() else "editor"}
        if self.outliner_visible():
            dades["outliner"] = self.outliner.nom_vista()
        if self.taula_visible():
            dades["taula"] = self.taula.actual(self.taula.nom_desada).a_dict()
        for clau, (accio_, _clau, giny) in zip(("esquerra", "dret"), self._laterals()):
            dades[clau] = {"panell": giny.actual(), "visible": accio_.isChecked()}
        return dades

    def restaura_composicio(self, nom: str | None = None) -> bool:
        """Visualitza → Restaura la composició: torna a la que es diu `nom` o, sense, a la darrera
        que s'ha fet servir. El que ja no hi és es deixa com està."""
        if self.projecte is None:
            return False
        composicio = self.posicions.composicio(self.projecte.arrel, nom)
        if composicio is None:
            self.statusBar().showMessage(_("Encara no s'ha desat cap composició en aquest projecte."), 6000)
            return False
        d = composicio.dades
        # On és el panell, abans de les mides.
        if isinstance(d.get("consulta_a_sota"), bool) and d["consulta_a_sota"] != self.a_consulta_a_sota.isChecked():
            self.a_consulta_a_sota.setChecked(d["consulta_a_sota"])
            self._consulta_a_sota(d["consulta_a_sota"])
        if isinstance(d.get("consulta_primer"), bool) and d["consulta_primer"] != self.consulta_primer():
            config().setValue("finestra/consulta_primer", d["consulta_primer"])
            self._ordena_centre(d["consulta_primer"])
        falten = []
        document = d.get("document")
        element = self._de_referencia(document)
        if isinstance(element, Element):
            if element is not self.element and not self.obre_element(element):
                return False
            self._posa_cursor(self.editor, document.get("dalt"), document.get("cursor"))
        elif isinstance(document, dict):
            falten.append(document.get("relatiu", ""))
        self.posicions.tria_composicio(self.projecte.arrel, composicio.nom)
        self._actualitza_consells()
        self._restaura_vista(d)
        consulta = d.get("consulta")
        if isinstance(consulta, dict):
            if not self._posa_consulta(consulta):
                falten.append(str(consulta.get("relatiu", "")))
            if not consulta.get("visible") and self.a_consulta.isChecked():
                self.a_consulta.trigger()
        elif self.a_consulta.isChecked():
            self.a_consulta.trigger()  # no n'hi havia
        self._previa = None  # en deixar la taula, el panell es queda com diu la composició
        self._restaura_laterals(d)
        mides = lambda m, n: isinstance(m, list) and len(m) == n and all(  # noqa: E731
            isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in m)

        def posa_mides() -> None:
            for divisor, clau in ((self.divisor, "divisor"), (self.centre, "centre")):
                if mides(d.get(clau), divisor.count()):
                    divisor.setSizes(d[clau])
            for _accio, _clau, giny in self._laterals():
                if giny.isVisible():  # desada en mode concentració, no en tenia cap
                    self._desplega(giny)
        posa_mides()
        QTimer.singleShot(0, posa_mides)
        if falten:
            self.statusBar().showMessage(_("Ja no hi és: {}").format(", ".join(falten)), 8000)
        else:
            self.statusBar().showMessage(_("Composició «{}»").format(cp.nom_visible_desada(composicio.nom)), 4000)
        return True

    def _restaura_vista(self, d: dict) -> None:
        """Al centre, l'editor, l'outliner o la taula de resultats, com diu la composició `d`."""
        vista = d.get("vista")
        if vista == "outliner" and not self._mode_recerca:
            if d.get("outliner"):
                self.outliner.posa_vista(d["outliner"])
            if not self.outliner_visible():
                self.mostra_outliner(True)
        elif vista == "taula":
            dades = d.get("taula")
            # Una taula sense nom és vàlida aquí, però no entre les desades.
            taula = tl.TaulaDesada.de_dict({**dades, "nom": dades.get("nom") or "-"}) if isinstance(dades, dict) else None
            if taula is not None:
                taula.nom = dades.get("nom") or ""
                self.taula.aplica_taula(taula)
            if not self.taula_visible():
                self.mostra_taula(True)
        else:
            self.mostra_editor()

    def _restaura_laterals(self, d: dict) -> None:
        """El panell de cada lateral, i si es veu. Les composicions velles no ho diuen."""
        for clau, (accio_, _clau, giny) in zip(("esquerra", "dret"), self._laterals()):
            lateral = d.get(clau)
            if not isinstance(lateral, dict):
                continue
            panell = lateral.get("panell")
            literari = self._mode_recerca and panell in (PANELL_APARICIONS, PANELL_METADADES)
            sense_fitxa = panell == PANELL_APARICIONS and self.aparicions.fitxa is None
            if isinstance(panell, str) and not literari and not sense_fitxa:
                giny.posa(panell)
            if isinstance(lateral.get("visible"), bool) and lateral["visible"] != accio_.isChecked():
                accio_.trigger()
        if self.esquerra.actual() == PANELL_PUNTS:
            self.punts.refes()
        if self.esquerra.actual() == PANELL_MARQUES and self.marques.isVisible():
            focus = QApplication.focusWidget()
            self.marques.comenca()
            if focus is not None:
                focus.setFocus()

    def _posa_cursor(self, editor, dalt, cursor) -> None:
        """`dalt` (el primer caràcter que es veia) a dalt de tot i el cursor a `cursor`; també
        quan l'editor ja té la mida bona."""
        es_posicio = lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0  # noqa: E731

        def ves() -> None:
            darrer = editor.document().characterCount() - 1
            c = editor.textCursor()
            if es_posicio(dalt):
                c.setPosition(min(dalt, darrer))
                editor.setTextCursor(c)
                editor.mostra_cursor_a_dalt()
            if es_posicio(cursor):
                c.setPosition(min(cursor, darrer))
                editor.setTextCursor(c)  # si es veu, no es desplaça
        ves()
        QTimer.singleShot(0, ves)

    def es_visible_al_panell(self, cami: Path) -> bool:
        """Un PDF, una imatge, un EPUB o una pàgina HTML, que (amb la preferència) s'obren al panell
        de consulta."""
        if not self.prefs.visor_intern:
            return False
        tipus = vlt.tipus_de(cami)
        return tipus in (vlt.IMATGE, vlt.EPUB, vlt.HTML) or (tipus == vlt.PDF and pdf_disponible())

    def _obre_fitxer(self, cami: Path, pagina: int | None = None, seccio: str | None = None,
                     ancora: tuple[str, str] | None = None) -> bool:
        """Un fitxer que no és una nota: al panell de consulta (a `pagina`, si és un PDF, i al
        text `ancora`, o al capítol `seccio`, si és un EPUB) o amb el programa del sistema
        (sense on)."""
        if not self.es_visible_al_panell(cami):
            return self.obre_fora(cami)
        return self.consulta_fitxer(cami, pagina, seccio, ancora)

    def _icona_veure(self) -> QIcon:
        """La de Veure (l'ull), per als menús."""
        return self._icona_menu("veure")

    def _consulta_seleccionat(self) -> bool:
        """Botó dret de l'arbre → Veure: el capítol (o l'escena) o la fitxa, formatat al panell
        de consulta, com Veure amb el document de l'editor."""
        item = self._item_seleccionat()
        element = item.data(0, ROL_ELEMENT) if item is not None else None
        if element is None:
            return False
        self._posa_mode_lectura(True)
        return self.consulta_element(element, item.data(0, ROL_ESCENA))

    def ves_a_consulta(self) -> None:
        """Ctrl+2: el focus al panell de consulta, per desplaçar-s'hi amb el teclat."""
        if self.consulta.element is None and self.element is not None:
            self.consulta.mostra(self.element)
        if self.consulta.element is None:
            return
        if not self.a_consulta.isChecked():
            self.a_consulta.trigger()
        self.consulta.show()
        self.consulta.dona_focus()

    def ves_a_pagina(self) -> bool:
        """Ctrl+Alt+G: la caixa «pàg.» del PDF que hi ha al panell de consulta (la numeració impresa)."""
        c = self.consulta
        if not c.es_fitxer() or c.visor.font is None or c.visor.font.n <= 1:
            self.statusBar().showMessage(_("Al panell de consulta no hi ha cap PDF."), 4000)
            return False
        if not self.a_consulta.isChecked():
            self.a_consulta.trigger()
        c.show()
        c.visor.enfoca_pagina()
        return True

    def _doble_clic_divisor(self, index: int) -> None:
        if index == self.divisor.indexOf(self.centre):
            self.ajusta_arbre()
        elif index == self.divisor.indexOf(self.dret):
            self._posa_amplada(self.dret, AMPLADA_PANELL)

    def amplada_justa_arbre(self) -> int:
        """L'amplada perquè hi càpiga la fila més llarga de les que es veuen (amb el sagnat) i
        la columna de les paraules; com a molt, la meitat de la finestra."""
        a = self.arbre
        capcalera = a.header()
        # Un sagnat de marge: amb la mida justa que diu Qt, l'arbre encara escurça el text.
        necessaria = (a.sizeHintForColumn(0) + max(capcalera.sectionSizeHint(1), a.sizeHintForColumn(1))
                      + 2 * a.frameWidth() + a.indentation())
        barra = a.verticalScrollBar()
        if barra.isVisible():
            necessaria += barra.width()
        return max(self.esquerra.minimumSizeHint().width(), min(necessaria, self.width() // 2))

    def ajusta_arbre(self) -> None:
        """Doble clic al divisor de l'arbre: l'amplada justa per al text que s'hi veu. Si ja la
        té (d'un doble clic anterior), torna a la que tenia abans."""
        if self.esquerra.currentWidget() is not self.arbre or not self.esquerra.isVisible():
            return
        actual = self.divisor.sizes()[self.divisor.indexOf(self.esquerra)]
        if self._amplada_abans_ajust is not None and self._amplada_abans_ajust[1] == actual:
            abans = self._amplada_abans_ajust[0]
            self._amplada_abans_ajust = None
            self._posa_amplada(self.esquerra, abans)
            return
        justa = self.amplada_justa_arbre()
        self._posa_amplada(self.esquerra, justa)
        self._amplada_abans_ajust = (actual, self.divisor.sizes()[self.divisor.indexOf(self.esquerra)])

    def _posa_amplada(self, giny: QWidget, amplada: int) -> None:
        """Una amplada per a un lateral: la diferència la posa o la treu el centre."""
        if not giny.isVisible():
            return
        mides = self.divisor.sizes()
        i, c = self.divisor.indexOf(giny), self.divisor.indexOf(self.centre)
        delta = amplada - mides[i]
        delta = min(delta, mides[c] - 200)  # el centre no es menja
        mides[i] += delta
        mides[c] -= delta
        self.divisor.setSizes(mides)

    def reparteix_centre(self) -> None:
        """Doble clic al divisor de l'editor i la consulta: meitat i meitat."""
        mides = self.centre.sizes()
        total = sum(mides)
        if len(mides) == 2 and all(mides):
            self.centre.setSizes([total - total // 2, total // 2])

    def _lateral_plegat(self) -> None:
        mides = self.divisor.sizes()
        for accio_, clau, giny in self._laterals():
            if giny.isVisible() and mides[self.divisor.indexOf(giny)] == 0:
                accio_.blockSignals(True)
                accio_.setChecked(False)
                accio_.blockSignals(False)
                giny.setVisible(False)
                config().setValue(clau, False)

    def _concentracio(self, actiu: bool) -> None:
        self.esquerra.setVisible(not actiu and self.a_arbre.isChecked())
        self.dret.setVisible(not actiu and self.a_panell.isChecked())
        self.consulta.setVisible(not actiu and self.a_consulta.isChecked())
        self._ajusta_centre()
        for accio_, _clau, giny in self._laterals():
            if not actiu and accio_.isChecked():
                self._desplega(giny)
        self.statusBar().setVisible(not actiu)
        self.menuBar().setVisible(not actiu)
        self.barra_document.setVisible(not actiu)
        self._actualitza_tira_taula()
        self.barra.setVisible(not actiu and self.a_barra.isChecked())
        if actiu:
            self.showFullScreen()
        else:
            self.showNormal()
        self.editor.setFocus()

    # ------------------------------------------------------------ mode recerca

    def mostra_mode_recerca(self, actiu: bool) -> None:
        """Visualitza → Mode recerca: amaga la part literària (`mode_recerca.py`), o la torna. Es
        recorda per projecte."""
        if self.projecte is None:
            self.a_mode_recerca.setChecked(False)
            return
        self.posicions.recorda_mode_recerca(self.projecte.arrel, actiu)
        self._posa_mode_recerca(actiu)
        if not actiu:
            return
        if self.vault is None and VAULT_GRUP not in self.projecte.grups:
            self.statusBar().showMessage(
                _("El projecte no té cap vault de recerca: tria'l o crea'l a Projecte → Recerca."), 8000)
        else:
            self.statusBar().showMessage(_("Mode recerca: la part literària és amagada."), 5000)

    def _posa_mode_recerca(self, actiu: bool) -> None:
        """Només el que es veu. El document obert, encara que sigui un capítol, no es tanca."""
        self.a_mode_recerca.setChecked(actiu)
        if actiu == self._mode_recerca:
            return
        if actiu and self.outliner_visible():
            self.mostra_outliner(False)
        self._mode_recerca = actiu
        for id_ in mode_recerca.LITERARIES:
            self.accions[id_].setVisible(not actiu)
        self.m_plantilles.menuAction().setVisible(not actiu)
        menus.amaga_buits(self.menuBar())
        menus.canvia_titol(self.menuBar(), "nova_fitxa",
                           N_("Document seleccionat") if actiu else N_("Capítol o fitxa seleccionats"))
        self._mode_a_la_barra()
        self._mode_a_l_arbre()
        self.esquerra.mostra_boto(PANELL_APARICIONS, not actiu)
        self.dret.mostra_boto(PANELL_METADADES, not actiu)
        if actiu:
            if self.esquerra.actual() == PANELL_APARICIONS:
                self.esquerra.posa(PANELL_ARBRE)
            if self.dret.actual() == PANELL_METADADES:
                self._panell_abans_del_mode = PANELL_METADADES
                self.dret.posa(PANELL_ESQUEMA)
        else:
            abans, self._panell_abans_del_mode = self._panell_abans_del_mode, None
            if abans is not None and self.dret.actual() == PANELL_ESQUEMA:
                self.dret.posa(abans)
        self.b_mode_recerca.setVisible(actiu)

    def _mode_a_la_barra(self) -> None:
        amagades = mode_recerca.LITERARIES if self._mode_recerca else frozenset()
        for id_, boto in self.botons_barra.items():
            boto.setVisible(id_ not in amagades)
        for marc, accio_ in self._accions_grups_barra.items():
            accio_.setVisible(any(not b.isHidden() for b in marc.findChildren(QToolButton)))

    def _mode_a_l_arbre(self) -> None:
        """Els grups literaris hi són, però amagats: la resta de Noto els troba com sempre. Les
        còpies en conflicte es veuen en tots dos modes (P4)."""
        for i in range(self.arbre.topLevelItemCount()):
            g = self.arbre.topLevelItem(i)
            g.setHidden(self._mode_recerca and not g.data(0, ROL_CONFLICTES)
                        and g.data(0, ROL_GRUP) not in mode_recerca.GRUPS)
        # Cap ordre no ha d'anar a una fila triada que ja no es veu.
        item = self.arbre.currentItem()
        while item is not None and item.parent() is not None:
            item = item.parent()
        if item is not None and item.isHidden():
            self.arbre.clearSelection()
            self.arbre.setCurrentIndex(QModelIndex())

    # ------------------------------------------------------------ projecte

    def obre_projecte(self, arrel: Path) -> bool:
        if not self.deixa_document():
            return False
        self._recorda_consulta()
        self.apunta_diari()
        if not arrel.is_dir():
            QMessageBox.warning(self, _("Obre un projecte"), _("La carpeta {} no existeix.").format(arrel))
            return False
        try:
            projecte = Projecte.obre(arrel)
        except NoEsProjecte:
            QMessageBox.warning(
                self, _("Obre un projecte"),
                _("{} no és un projecte Fàbula: no hi ha cap projecte.md.").format(arrel),
            )
            return False
        self._tanca_estadistiques()
        self._recorda_cessio()  # abans d'omplir l'arbre, que el marca
        self._oblida_moviments()
        self.projecte = projecte
        self.element = None
        noto_json_be = self.posicions.obre(arrel, self.vaults)  # abans de demanar-ne res (§35)
        self.vault = self.vaults.de(arrel)
        self._notes_vault.clear()
        self._textos_vault = None
        self._index_vault = None
        self._enrere.clear()
        self._grups_portats.clear()
        self._endavant.clear()
        self._actualitza_historial()
        self._total_en_obrir = projecte.paraules
        self._diccionaris.clear()
        noms = [e.titol for e in projecte.elements()] + [a for e in projecte.elements() for a in e.alies]
        self._paraules_projecte = corr.paraules_de_noms(noms)
        try:
            self._paraules_projecte |= set(corr.DiccionariPersonal(projecte.arrel).paraules())
        except (OSError, UnicodeDecodeError):
            pass
        config().setValue("projecte/darrer", str(arrel))
        self.projectes.obert(arrel)
        self.a_preferit.setEnabled(True)
        self.a_preferit.setChecked(self.projectes.es_preferit(arrel))
        for a in self.accions_projecte:
            a.setEnabled(True)
        self.m_plantilles.setEnabled(True)
        self.a_outliner.setEnabled(True)
        self.a_pla.setEnabled(True)
        self.a_taula.setEnabled(True)
        self.a_consulta.setEnabled(True)
        self.a_consulta_document.setEnabled(True)
        self.a_cerca_projecte.setEnabled(True)
        self.a_substitueix_projecte.setEnabled(True)
        self.a_llista_marques.setEnabled(True)
        self.a_punts.setEnabled(True)
        self.cerca_projecte.oblida()
        self.cerca_projecte.posa_vault(self.vault)
        self.carpetes.posa_vault(self.vault)
        self.taula.posa_vault(self.vault)
        self.marques.posa_vault(self.vault)
        self.etiquetes.posa_vault(self.vault)
        self.tasques.posa_vault(self.vault)
        self.tasques.posa_opcions(self.posicions.tasques(arrel))
        self.carpetes.oblida()
        self.taula.oblida()
        self.tira_taula.buida()
        self.marques.oblida()
        self.aparicions.oblida()
        self.punts.oblida()
        self._refes_punts()
        self._cau_aparicions.clear()
        self.mencions.oblida()
        self._mencions.oblida()
        self._vault_mencions = []
        self.etiquetes.oblida()
        self.tasques.oblida()
        self._etiquetes.oblida()
        self._vault_etiquetes = []
        self._comenca_preparacio(descongela=True)
        self.esquema.oblida()
        self.versions.oblida()
        self._cau_esquema = None
        if self._tasques_visibles():  # quan s'acabi d'obrir
            QTimer.singleShot(0, lambda: self._tasques_visibles() and self.tasques.refes(rellegeix=True))
        if self._etiquetes_visibles():
            QTimer.singleShot(0, lambda: self._etiquetes_visibles() and self.etiquetes.refes(rellegeix=True))
        if self._carpetes_visibles():
            QTimer.singleShot(0, lambda: self._carpetes_visibles() and self.carpetes.refes(rellegeix=True))
        self.consulta.buida()  # era d'un altre projecte
        self.consulta.buida_historial()
        self.consulta.hide()
        if self.a_consulta.isChecked():
            self.a_consulta.setChecked(False)
        self._ajusta_centre()
        self.a_mode_recerca.setEnabled(True)
        self._posa_mode_recerca(self.posicions.mode_recerca(arrel))
        self._omple_arbre()
        if self.outliner_visible():
            self.outliner.omple(projecte)
        elif self.taula_visible():
            self.mostra_taula(False)
        if projecte.errors:
            QMessageBox.warning(
                self, _("Fitxers que no s'han pogut llegir"),
                "\n".join(f"{e.relatiu}: {e.missatge}" for e in projecte.errors),
            )
        self._avisa_conflictes()
        QTimer.singleShot(0, self.ofereix_recuperacio)  # quan la finestra ja es veu
        self._actualitza_pi()  # si n'hi ha un de cedit, només es marca: no es parla amb la Pi (§29)
        # El document on s'havia deixat d'escriure o, si no n'hi ha (o ja no hi és), el primer.
        darrer = self.posicions.darrer(projecte.arrel)
        primer = next((e for e in projecte.elements() if darrer is not None and e.relatiu == darrer), None)
        darrer_vault = self.posicions.darrer_vault(projecte.arrel)  # o una nota de recerca, si va ser l'última
        if darrer_vault is not None and self.vault is not None and (self.vault / darrer_vault).is_file() \
                and vlt.tipus_de(self.vault / darrer_vault) == vlt.NOTA:
            primer = self.nota_del_vault(self.vault / darrer_vault) or primer
        if primer is None and not self._mode_recerca:
            primer = projecte.capitols[0] if projecte.capitols else (projecte.fitxes or [None])[0]
        if primer is not None:
            self.obre_element(primer)
        else:
            self.editor.posa_text("")
            self._actualitza_titol()
        self._restaura_consulta()
        self._actualitza_consells()  # la composició del botó
        if not noto_json_be:
            self._avisa_noto_json()
        return True

    def _avisa_noto_json(self) -> None:
        """El que es recorda del projecte no s'ha pogut desar a dins (§35)."""
        self.statusBar().showMessage(
            _("No s'ha pogut llegir o escriure la configuració del projecte (noto.json): el que canviïs "
              "de les composicions, les cerques o les taules desades no es conservarà."), 12000)

    def _omple_arbre(self) -> None:
        self.arbre.clear()
        self._items.clear()
        p = self.projecte
        manuscrit = QTreeWidgetItem([_("Manuscrit"), str(p.paraules)])
        ArbreProjecte.marca_manuscrit(manuscrit)
        self.arbre.addTopLevelItem(manuscrit)
        for c in p.capitols:
            item = QTreeWidgetItem(manuscrit)
            ArbreProjecte.marca_capitol(item)
            item.setData(0, ROL_ELEMENT, c)
            self._items[id(c)] = item
            self._omple_capitol(item, c)
        manuscrit.setExpanded(True)
        grups = list(p.grups)
        if self.vault is not None and VAULT_GRUP not in grups:
            grups = sorted([*grups, VAULT_GRUP], key=clau_de_grup)
        for grup in grups:
            g = QTreeWidgetItem([nom_visible(grup), ""])
            g.setToolTip(0, grup + "/")
            ArbreProjecte.marca_fix(g)
            g.setData(0, ROL_GRUP, grup)
            self.arbre.addTopLevelItem(g)
            if grup == VAULT_GRUP and self.vault is not None:
                self._omple_grup_vault(g)
                continue
            for f in p.grups[grup]:
                item = QTreeWidgetItem(g, [f.titol, ""])
                ArbreProjecte.marca_fix(item)
                item.setData(0, ROL_ELEMENT, f)
                item.setToolTip(0, f.relatiu)
                self._posa_cedit(item, f.cami)
                self._items[id(f)] = item

        self._omple_conflictes()
        self._mode_a_l_arbre()

    # ------------------------------------------------------------ vault de recerca (§19)

    def _omple_grup_vault(self, g: QTreeWidgetItem) -> None:
        """El grup Recerca, quan el projecte té un vault: el vault, que es llegeix en desplegar-lo."""
        if not self.vault.is_dir():
            g.setText(0, _("{} (no es troba el vault)").format(nom_visible(VAULT_GRUP)))
            g.setToolTip(0, _("No es troba el vault de recerca: {}").format(self.vault))
            return
        g.setToolTip(0, _("Vault de recerca: {}").format(self.vault))
        g.setData(0, ROL_VAULT, vlt.Entrada(self.vault, None))
        ArbreProjecte.marca_vault(g, carpeta=True, arrel=True)  # s'hi pot deixar el que s'arrossega
        QTreeWidgetItem(g, ["…", ""])  # perquè es pugui desplegar: s'omple en fer-ho

    def _desplega_vault(self, item: QTreeWidgetItem) -> None:
        """Una carpeta del vault es llegeix la primera vegada que es desplega."""
        entrada = item.data(0, ROL_VAULT)
        if not isinstance(entrada, vlt.Entrada) or not entrada.carpeta:
            return
        if item.childCount() != 1 or item.child(0).data(0, ROL_VAULT) is not None:
            return  # ja s'havia llegit
        buida_item(item)
        for e in vlt.llista(entrada.cami, self.prefs.tots_els_fitxers):
            self._fill_vault(item, e)
        if item.childCount() == 0:
            self._buit_vault(item)
        if VIGILA_VAULT:
            if str(entrada.cami) not in self._vigilant_vault.directories():
                self._vigilant_vault.addPath(str(entrada.cami))
        else:
            self._dates_vault[entrada.cami] = self._data_carpeta(entrada.cami)
            self._t_sondeig_vault.start()

    def _fill_vault(self, item: QTreeWidgetItem, e: "vlt.Entrada", posicio: int | None = None) -> None:
        fill = QTreeWidgetItem([e.nom, ""])
        if posicio is None:
            item.addChild(fill)
        else:
            item.insertChild(posicio, fill)
        ArbreProjecte.marca_vault(fill, e.carpeta)
        fill.setData(0, ROL_VAULT, e)
        fill.setToolTip(0, vlt.relatiu_o_cami(self.vault, e.cami))
        self._posa_cedit(fill, e.cami)
        if e.carpeta:
            if e.cami == self.carpeta_plantilles_vault():
                font = fill.font(0)
                font.setItalic(True)
                fill.setFont(0, font)
                fill.setToolTip(0, _("{}: la carpeta de plantilles").format(fill.toolTip(0)))
            QTreeWidgetItem(fill, ["…", ""])

    @staticmethod
    def _buit_vault(item: QTreeWidgetItem) -> None:
        buit = QTreeWidgetItem(item, [_("(buit)"), ""])
        buit.setFlags(Qt.ItemFlag.NoItemFlags)
        buit.setData(0, ROL_VAULT, False)  # no és el marcador: no s'ha de tornar a llegir

    def _carpetes_desplegades_vault(self) -> list[Path]:
        """Les carpetes del vault desplegades a l'arbre, de les de fora cap endins."""
        desplegades = []
        pila = [self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())]
        while pila:
            item = pila.pop()
            entrada = item.data(0, ROL_VAULT)
            if isinstance(entrada, vlt.Entrada) and entrada.carpeta and item.isExpanded():
                desplegades.append(entrada.cami)
            pila.extend(item.child(i) for i in range(item.childCount()))
        return sorted(desplegades, key=lambda c: len(c.parts))

    def _desplega_carpetes_vault(self, carpetes: list[Path]) -> None:
        voldria = set(carpetes)
        pila = [self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())]
        while pila:
            item = pila.pop(0)
            entrada = item.data(0, ROL_VAULT)
            if isinstance(entrada, vlt.Entrada) and entrada.carpeta and entrada.cami in voldria:
                item.setExpanded(True)  # la llegeix
                pila.extend(item.child(i) for i in range(item.childCount()))
            elif item.parent() is None:
                pila.extend(item.child(i) for i in range(item.childCount()))

    def _item_del_vault(self, cami: Path) -> QTreeWidgetItem | None:
        """L'element de l'arbre d'un fitxer del vault: es despleguen les carpetes on és."""
        if self.vault is None or not cami.is_relative_to(self.vault):
            return None
        item = next((self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())
                     if self._entrada_vault(self.arbre.topLevelItem(i)) is not None), None)
        parts = cami.relative_to(self.vault).parts
        actual = self.vault
        for part in parts:
            if item is None:
                return None
            item.setExpanded(True)  # la llegeix, si encara no s'havia llegit
            actual = actual / part
            item = next((item.child(i) for i in range(item.childCount())
                         if (e := self._entrada_vault(item.child(i))) is not None and e.cami == actual), None)
        return item

    @staticmethod
    def _entrada_vault(item: QTreeWidgetItem | None) -> "vlt.Entrada | None":
        entrada = item.data(0, ROL_VAULT) if item is not None else None
        return entrada if isinstance(entrada, vlt.Entrada) else None

    def _obre_del_vault(self, entrada: "vlt.Entrada", activat: bool) -> bool:
        """Una nota s'obre a l'editor; un PDF, un llibre o una imatge, al panell de consulta (amb
        la preferència), també amb un sol clic; un document, amb el programa del sistema, només
        si s'activa (doble clic o Retorn). Passar-hi amb les fletxes només obre les notes."""
        if entrada.carpeta:
            return False
        if entrada.tipus == vlt.NOTA:
            nota = self.nota_del_vault(entrada.cami)
            if nota is None:
                return False
            self.mostra_editor()
            return nota is self.element or self.obre_element(nota)
        if not activat:
            return self.es_visible_al_panell(entrada.cami) and self.consulta_fitxer(entrada.cami, fora=False)
        if entrada.tipus == vlt.ALTRE and vlt.es_executable(entrada.cami):
            return self.mostra_al_gestor(entrada.cami)  # obrir-lo l'executaria
        return self._obre_fitxer(entrada.cami)

    def _consulta_del_vault(self, entrada: "vlt.Entrada") -> bool:
        """Botó dret del vault → Veure: la nota, formatada al panell de consulta; un PDF o una
        imatge, al visor."""
        if entrada.tipus != vlt.NOTA:
            return self.consulta_fitxer(entrada.cami)
        nota = self.nota_del_vault(entrada.cami)
        if nota is None:
            return False
        self._posa_mode_lectura(True)
        return self.consulta_element(nota)

    def _exporta_del_vault(self, entrada: "vlt.Entrada") -> bool:
        """Botó dret del vault → Exporta el document: la nota, com des del panell de consulta."""
        nota = self.nota_del_vault(entrada.cami)
        return nota is not None and self.exporta_document(nota)

    def nota_del_vault(self, cami: Path, avisa: bool = True) -> "vlt.NotaVault | None":
        """La nota del vault, sempre el mateix objecte per a un mateix fitxer (com els elements
        del projecte): així es conserva què s'ha desat i la instantània de la sessió."""
        nota = self._notes_vault.get(cami)
        if nota is not None and (nota.cami.exists() or nota is self.element):
            return nota
        try:
            nota = vlt.NotaVault.llegeix(cami, self.vault if self.vault and cami.is_relative_to(self.vault)
                                         else cami.parent, "")
        except (OSError, UnicodeDecodeError) as e:
            if avisa:
                QMessageBox.warning(self, _("No s'ha pogut obrir"), f"{cami}: {e}")
            return None
        self._notes_vault[cami] = nota
        return nota

    def paperera_del_sistema(self, cami: Path) -> bool:
        """Mou el fitxer a la paperera del sistema (a part, perquè les proves no hi toquin)."""
        resultat = QFile.moveToTrash(str(cami))
        return bool(resultat[0] if isinstance(resultat, tuple) else resultat)

    def pregunta_retira_del_vault(self, text: str) -> bool:
        return QMessageBox.question(self, _("Mou a la paperera"), text) == QMessageBox.StandardButton.Yes

    def retira_del_vault(self, entrada: "vlt.Entrada") -> bool:
        """Botó dret → Mou a la paperera (o Supr): un fitxer o una carpeta del vault van a la
        paperera del sistema o a `.trash/`, com ho faria Obsidian (§19). No s'esborra res."""
        return self.retira_diverses_del_vault([entrada])

    def retira_diverses_del_vault(self, entrades: list["vlt.Entrada"]) -> bool:
        """Botó dret → Mou a la paperera (o Supr) amb diverses entrades triades: com
        `retira_del_vault`, amb una sola pregunta. Una que falla no atura les altres, i es diu."""
        if self.vault is None:
            return False
        entrades = [e for e in entrades if e.cami != self.vault and e.cami.exists()]
        if not entrades or self._avisa_cedit(*(e.cami for e in entrades)):
            return False
        relatiu = lambda e: e.cami.relative_to(self.vault).as_posix()  # noqa: E731
        local = vlt.paperera(self.vault) == vlt.PAPERERA_LOCAL
        on = _(".trash/ del vault") if local else _("la paperera del sistema")
        if len(entrades) == 1:
            nom = relatiu(entrades[0])
            que = _("la carpeta «{}» i tot el que hi ha a dins").format(nom) if entrades[0].carpeta else f"«{nom}»"
            text = _("Es mourà {} a {}. No s'esborra: s'hi pot recuperar.").format(que, on)
        else:
            text = self._text_retira_diverses([relatiu(e) + ("/" if e.carpeta else "") for e in entrades], on)
        if not self.pregunta_retira_del_vault(text):
            return False
        dins = lambda c, v: c == v or c.is_relative_to(v)  # noqa: E731
        if self.element is not None and any(dins(self.element.cami, e.cami) for e in entrades) \
                and not self.deixa_document():
            return False
        retirats, a_trash, errors = [], [], []
        for entrada in entrades:
            trets = self._deixa_de_vigilar(entrada.cami)
            try:
                if local or not self.paperera_del_sistema(entrada.cami):
                    a_trash.append(vlt.a_trash(self.vault, entrada.cami))
            except OSError as e:
                self._torna_a_vigilar(trets)
                errors.append((entrada, e))
                continue
            retirats.append(entrada)
        if retirats:
            self._s_ha_retirat_del_vault([e.cami for e in retirats])
            if len(entrades) == 1:
                if a_trash:
                    on = a_trash[0].relative_to(self.vault).as_posix()
                missatge = _("{} s'ha mogut a {}.").format(relatiu(entrades[0]), on)
            else:
                if a_trash and not local:  # la del sistema no els ha volgut tots
                    on = _(".trash/ del vault") if len(a_trash) == len(retirats) else \
                        _("la paperera del sistema i a .trash/ del vault")
                n = len(retirats)
                missatge = ngettext("S'ha mogut {} element a {}.", "S'han mogut {} elements a {}.", n).format(n, on)
            self.statusBar().showMessage(missatge, 8000)
        if errors:
            QMessageBox.warning(self, _("No s'ha pogut moure a la paperera"), str(errors[0][1]) if len(entrades) == 1 else
                                "\n".join(f"{relatiu(entrada)}: {e}" for entrada, e in errors))
        return bool(retirats)

    @staticmethod
    def _text_retira_diverses(noms: list[str], on: str) -> str:
        """La pregunta abans de retirar diverses entrades, amb els noms (els primers, si n'hi ha molts)."""
        n = len(noms)
        text = ngettext("Es mourà {} element a {}. No s'esborra: s'hi pot recuperar.",
                        "Es mouran {} elements a {}. No s'esborren: s'hi poden recuperar.", n).format(n, on)
        if any(nom.endswith("/") for nom in noms):
            text += " " + _("Les carpetes hi van amb tot el que tenen a dins.")
        llista = [f"• {nom}" for nom in noms[:MAX_NOMS_RETIRA]]
        if (queden := n - len(llista)) > 0:
            llista.append(ngettext("… i {} més", "… i {} més", queden).format(queden))
        return text + "\n\n" + "\n".join(llista)

    def _s_ha_retirat_del_vault(self, camins: list[Path]) -> None:
        """Després de retirar `camins`: el que hi havia obert, la consulta, l'índex i l'arbre."""
        dins = lambda c: any(c == v or c.is_relative_to(v) for v in camins)  # noqa: E731
        vei, carpeta = self._vei_al_vault(camins[0], dins), camins[0].parent
        focus_a_l_arbre = self.focusWidget() is self.arbre
        obert = self.element is not None and dins(self.element.cami)
        if self.consulta.element is not None and dins(self.consulta.element.cami):
            self.consulta.buida()
            if self.a_consulta.isChecked():
                self.a_consulta.trigger()
        for cami in [c for c in self._notes_vault if dins(c)]:
            del self._notes_vault[cami]
        if obert:
            self.recuperacio.esborra(self.element.arrel, self.element.relatiu)
            self._t_recuperacio.stop()
            self.element = None
        if self._index_vault is not None:
            self._index_vault.invalida()
        self._refresca_arbre()
        self._refes_punts()  # els del que s'ha retirat hi queden, «no trobat»
        self._documents_canviats()
        if obert and not self.enrere():  # el document d'abans o, si no n'hi ha, el primer
            primer = (self.projecte.capitols or self.projecte.fitxes or [None])[0]
            if primer is not None:
                self.obre_element(primer)
            else:
                self.editor.posa_text("")
                self._actualitza_titol()
        # L'arbre es queda a la carpeta del que s'ha retirat, encara que s'hagi obert un altre document.
        item = (self._item_del_vault(vei) if vei is not None else None) or self._item_del_vault(carpeta)
        if item is not None:
            self.arbre.setCurrentItem(item)
            self.arbre.scrollToItem(item)
        if focus_a_l_arbre:
            self.arbre.setFocus()  # tornar al document d'abans el porta a l'editor

    def _vei_al_vault(self, cami: Path, retirat) -> Path | None:
        """El que queda al costat de `cami` a la seva carpeta de l'arbre: el següent que no
        s'ha retirat o, si no n'hi ha, l'anterior."""
        pare = self._item_del_vault(cami.parent)
        if pare is None:
            return None
        fills = [e.cami for i in range(pare.childCount()) if (e := self._entrada_vault(pare.child(i))) is not None]
        if cami not in fills:
            return None
        on = fills.index(cami)
        return next((c for c in [*fills[on + 1:], *reversed(fills[:on])] if not retirat(c)), None)

    def _nom_de_carpeta_vault(self, carpeta: Path) -> str:
        return carpeta.relative_to(self.vault).as_posix() + "/" if carpeta != self.vault else _("l'arrel del vault")

    def avisa_no_es_pot_moure(self, text: str) -> None:
        QMessageBox.warning(self, _("No s'ha pogut moure"), text)

    def pregunta_mou_amb_enllacos(self, relatiu: str, afectats: list) -> bool | None:
        """Abans de moure: els enllaços que portarien a un altre lloc (o enlloc) i com quedarien
        (§19), com ho pregunta Obsidian. True: es mou i s'actualitzen; False: es mou sense
        tocar-los; None: no es mou."""
        return self._pregunta_enllacos(
            _("Mou"), _("Si es mou «{}», aquests enllaços portaran a un altre lloc o enlloc.").format(relatiu),
            _("Mou i &actualitza els enllaços"), _("Mou &sense actualitzar-los"), afectats)

    def pregunta_canvia_nom_amb_enllacos(self, relatiu: str, nom: str, afectats: list) -> bool | None:
        """Com `pregunta_mou_amb_enllacos`, abans de canviar el nom de `relatiu` per `nom`."""
        return self._pregunta_enllacos(
            _("Canvia el nom"),
            _("Si «{}» passa a dir-se «{}», aquests enllaços portaran a un altre lloc o enlloc.").format(relatiu, nom),
            _("Canvia el nom i &actualitza els enllaços"), _("Canvia el nom &sense actualitzar-los"), afectats)

    def _pregunta_enllacos(self, titol: str, que: str, si: str, no: str, afectats: list) -> bool | None:
        mostrats = afectats[:12]
        linies = "\n".join(
            f"• {e.nota.relative_to(self.vault).as_posix()}: {e.text} → "
            + (e.nou if e.nou is not None else _("(no es pot reescriure)")) for e in mostrats)
        if len(afectats) > len(mostrats):
            linies += "\n" + _("… i {} més").format(len(afectats) - len(mostrats))
        caixa = QMessageBox(QMessageBox.Icon.Question, titol, que + " " + _(
            "Es poden actualitzar (abans, cada nota es desa a .versions/):\n\n{}").format(linies), parent=self)
        actualitza = caixa.addButton(si, QMessageBox.ButtonRole.AcceptRole)
        sense = caixa.addButton(no, QMessageBox.ButtonRole.DestructiveRole)
        caixa.addButton(QMessageBox.StandardButton.Cancel)
        caixa.setDefaultButton(actualitza)
        executa(caixa)
        return True if caixa.clickedButton() is actualitza else False if caixa.clickedButton() is sense else None

    def enllac_per_deixar(self, mime) -> str | None:
        """L'enllaç `[[…]]` que s'escriu en deixar a l'editor un fitxer arrossegat del grup
        Recerca (§19), o None si no s'hi pot deixar: només a una nota del mateix vault."""
        if not mime.hasFormat(MIME_VAULT) or not isinstance(self.element, vlt.NotaVault):
            return None
        cami = Path(bytes(mime.data(MIME_VAULT)).decode("utf-8"))
        return vlt.enllac_a(self._index_de(self.element.arrel), self.element.cami, cami)

    def _index_de(self, arrel: Path) -> "vlt.Index":
        """L'índex d'enllaços del vault d'`arrel` (el del projecte, el que ja es té)."""
        if self.vault is not None and arrel == self.vault:
            if self._index_vault is None:
                self._index_vault = vlt.Index(self.vault)
            return self._index_vault
        return vlt.Index(arrel)

    def cita_a_la_nota(self) -> bool:
        """Edita → Cita a la nota (Ctrl+Alt+Q, i el botó dret del visor i de l'EPUB): el text
        seleccionat al PDF o a l'EPUB del panell de consulta, com a cita amb la referència
        (enllaç a la pàgina o al capítol), a la nota del vault oberta a l'editor, darrere del
        paràgraf del cursor (§19). Es pot desfer."""
        c, v = self.consulta, self.consulta.visor
        es_epub = c.es_epub() and c.epub.textCursor().hasSelection()
        if not es_epub and not (c.es_fitxer() and v.font is not None and v.te_seleccio()):
            self.statusBar().showMessage(_("Per citar, selecciona text en un PDF o un EPUB del panell de consulta"),
                                         5000)
            return False
        if not isinstance(self.element, vlt.NotaVault) or self.editor.isReadOnly():
            self.statusBar().showMessage(_("Per citar, obre a l'editor una nota del vault"), 5000)
            return False
        pdf = c.element.cami
        arrel = self.element.arrel
        enllac = vlt.enllac_a(self._index_de(arrel), self.element.cami, pdf) if pdf.is_relative_to(arrel) else None
        if enllac is None:
            self.statusBar().showMessage(_("{} no és del vault de la nota: no s'hi pot enllaçar").format(pdf.name),
                                         5000)
            return False
        if es_epub:
            entrada = c.epub.entrada_a(c.epub.textCursor().selectionStart())
            ref = cita.referencia_llibre(enllac[2:-2], pdf.stem, entrada.titol if entrada else None)
            bloc = cita.bloc(c.epub.text_seleccionat(), ref)
        else:
            primera, darrera = v.pagines_seleccionades()
            ref = cita.referencia(enllac[2:-2], pdf.stem, primera + 1, v.etiqueta(primera), v.etiqueta(darrera),
                                  cita.ancora(v.text_per_ancora()))
            bloc = cita.bloc(v.text_seleccionat(), ref)
        if not bloc:
            return False
        cursor = self.editor.textCursor()
        self._insereix_bloc(cursor, bloc)
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()
        self.statusBar().showMessage(_("Cita afegida a {}").format(self.element.titol), 5000)
        return True

    def _insereix_bloc(self, cursor: QTextCursor, bloc: str) -> None:
        """Una cita o un retall, després del paràgraf del cursor, en un pas de desfer."""
        cru = self.editor.text_cru()
        on, text = cita.insercio(cru, de_utf16(cru, cursor.selectionEnd()), bloc)
        (on, _fi), = a_utf16(cru, [(on, on)])
        cursor.beginEditBlock()
        cursor.setPosition(on)
        cursor.insertText(text)
        cursor.endEditBlock()

    def enllaca_a_la_nota(self) -> bool:
        """Edita → Enllaça aquí a la nota (i el botó dret del visor sense selecció): un enllaç a la
        línia del PDF del panell (`VisorPagines.lloc_per_enllac`), `[[Llibre.pdf#page=63&text=…|
        Llibre, p. 47]]`, al cursor de la nota del vault oberta a l'editor; amb text seleccionat
        d'una línia, aquest és el que es veu de l'enllaç (§19). Es pot desfer."""
        c, v = self.consulta, self.consulta.visor
        lloc = v.lloc_per_enllac() if c.es_fitxer() else None
        if lloc is None:
            self.statusBar().showMessage(_("Per enllaçar-hi, obre un PDF al panell de consulta"), 5000)
            return False
        i, ancora = lloc
        return self._enllaca_pagina(c.element.cami, i, v.etiqueta(i), ancora)

    def _enllaca_pagina(self, pdf: Path, i: int, etiqueta: str, ancora: tuple[str, str] | None) -> bool:
        """Escriu l'enllaç a la pàgina `i` de `pdf` al cursor de la nota del vault oberta."""
        if not isinstance(self.element, vlt.NotaVault) or self.editor.isReadOnly():
            self.statusBar().showMessage(_("Per enllaçar-hi, obre a l'editor una nota del vault"), 5000)
            return False
        arrel = self.element.arrel
        enllac = vlt.enllac_a(self._index_de(arrel), self.element.cami, pdf) if pdf.is_relative_to(arrel) else None
        if enllac is None:
            self.statusBar().showMessage(_("{} no és del vault de la nota: no s'hi pot enllaçar").format(pdf.name),
                                         5000)
            return False
        cursor = self.editor.textCursor()
        seleccionat = cursor.selectedText()
        text = seleccionat if cita.es_text_d_enllac(seleccionat) else None
        ref = cita.referencia(enllac[2:-2], pdf.stem, i + 1, etiqueta, ancora=ancora, text=text)
        cursor.beginEditBlock()
        if text is None:
            cursor.setPosition(cursor.selectionEnd())
            cru = self.editor.text_cru()
            on = de_utf16(cru, cursor.position())
            ref = cita.espai_davant(cru[max(on - 1, 0):on]) + ref
        cursor.insertText(ref)
        cursor.endEditBlock()
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()
        self.statusBar().showMessage(_("Enllaç afegit a {}").format(self.element.titol), 5000)
        return True

    def retalla_a_la_nota(self, i: int, zona) -> Path | None:
        """Una zona d'un PDF o d'una imatge del panell (Alt+arrossegar, o el botó *Zona* del
        visor), desada a `Imatges/` del vault com a PNG o JPG (`retall.tria_format`) i enllaçada,
        amb la referència a la pàgina a sota, a la nota del vault oberta a l'editor, darrere del
        paràgraf del cursor (§19). Desfer treu l'enllaç; la imatge es queda. Torna el fitxer."""
        c, v = self.consulta, self.consulta.visor
        if not (c.es_fitxer() and v.font is not None):
            return None
        if not isinstance(self.element, vlt.NotaVault) or self.editor.isReadOnly():
            self.statusBar().showMessage(_("Per retallar una zona, obre a l'editor una nota del vault"), 5000)
            return None
        font = c.element.cami
        arrel = self.element.arrel
        index = self._index_de(arrel)
        enllac_font = vlt.enllac_a(index, self.element.cami, font) if font.is_relative_to(arrel) else None
        if enllac_font is None:
            self.statusBar().showMessage(_("{} no és del vault de la nota: no s'hi pot enllaçar").format(font.name),
                                         5000)
            return None
        imatge = v.retalla(i, zona)
        if imatge.isNull():
            return None
        dades = {}
        for format_, qualitat in (("png", -1), ("jpg", retall.QUALITAT_JPG)):
            memoria = QBuffer()
            memoria.open(QBuffer.OpenModeFlag.WriteOnly)
            imatge.save(memoria, format_.upper(), qualitat)
            dades[format_] = bytes(memoria.data())
        format_ = retall.tria_format(len(dades["png"]), len(dades["jpg"]))
        carpeta = retall.carpeta(arrel)
        try:
            carpeta.mkdir(exist_ok=True)
            desti = retall.nom_fitxer(carpeta, font.stem, format_)
            with open(desti, "xb") as f:  # mai no en trepitja cap
                f.write(dades[format_])
        except OSError as e:
            self.statusBar().showMessage(_("No s'ha pogut desar la imatge: {}").format(e), 8000)
            return None
        enllac = vlt.enllac_a(index, self.element.cami, desti)
        if enllac is None:  # no hauria de passar: és dins del vault
            enllac = f"[[{desti.relative_to(arrel).as_posix()}]]"
        if isinstance(v.font, FontPdf):
            ref = cita.referencia(enllac_font[2:-2], font.stem, i + 1, v.etiqueta(i))
        else:
            ref = f"[[{enllac_font[2:-2]}|{font.stem}]]"
        cursor = self.editor.textCursor()
        self._insereix_bloc(cursor, retall.bloc(enllac, ref))
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()
        self.statusBar().showMessage(_("Imatge {} afegida a {}").format(desti.name, self.element.titol), 5000)
        return desti

    def mou_al_vault(self, entrada: "vlt.Entrada", carpeta: Path) -> bool:
        """Arrossegar a l'arbre: un fitxer o una carpeta del vault a una altra carpeta del vault
        (o a l'arrel), amb el mateix nom (§19). Si hi ha enllaços que canviarien de destí, es
        reescriuen: sense preguntar si el vault té `alwaysUpdateLinks` (i tots es poden
        reescriure) i, si no, després de preguntar-ho, com Obsidian."""
        return self._trasllada_al_vault(entrada, carpeta)

    def demana_nom_vault(self, relatiu: str, actual: str) -> str | None:
        """El nom nou d'un fitxer o d'una carpeta del vault (sense l'extensió, si és un fitxer)."""
        return self.demana_titol(_("Canvia el nom"), _("Nom nou de «{}»:").format(relatiu), actual)

    def canvia_nom_al_vault(self, entrada: "vlt.Entrada") -> bool:
        """Botó dret → Canvia el nom… (o F2 amb la selecció al vault): un fitxer o una carpeta
        del vault, a la mateixa carpeta (§19). Un fitxer conserva l'extensió. És un cas de
        moure: els enllaços que canviarien de destí es reescriuen igual, i el document obert,
        la consulta, l'historial, les posicions i la recuperació segueixen el fitxer."""
        if self.vault is None or not self.vault.is_dir() or entrada.cami == self.vault \
                or not entrada.cami.is_relative_to(self.vault) or not entrada.cami.exists():
            return False
        relatiu = entrada.cami.relative_to(self.vault).as_posix()
        fitxer_ = not entrada.cami.is_dir() and entrada.cami.suffix
        actual = entrada.cami.stem if fitxer_ else entrada.cami.name
        escrit = self.demana_nom_vault(relatiu, actual)
        if escrit is None or escrit.strip() == actual:
            return False
        nom = vlt.nom_amb_extensio(entrada.cami, escrit)
        if not vlt.nom_valid(nom):
            self.avisa_no_es_pot_moure(_("«{}» no pot ser el nom d'un fitxer: no pot començar ni acabar amb "
                                         "un punt ni portar cap d'aquests caràcters: {}").format(
                escrit.strip(), " ".join(sorted(vlt.NO_VALEN_AL_NOM))))
            return False
        return self._trasllada_al_vault(entrada, entrada.cami.parent, nom)

    def _trasllada_al_vault(self, entrada: "vlt.Entrada", carpeta: Path, nom: str | None = None) -> bool:
        """Moure (`nom` None) o canviar el nom: el que tenen en comú `mou_al_vault` i
        `canvia_nom_al_vault`."""
        if self.vault is None or not self.vault.is_dir() or not entrada.cami.is_relative_to(self.vault) \
                or self._avisa_cedit(entrada.cami):
            return False
        relatiu = entrada.cami.relative_to(self.vault).as_posix()
        ja_hi_es = lambda e: _("A {} ja hi ha «{}».").format(  # noqa: E731
            self._nom_de_carpeta_vault(carpeta), e.cami.name)
        try:
            vlt.desti_de(self.vault, entrada.cami, carpeta, nom)
        except vlt.JaHiEs as e:
            self.avisa_no_es_pot_moure(ja_hi_es(e))
            return False
        except vlt.NoEsPotMoure as e:
            if nom is not None:
                self.avisa_no_es_pot_moure(f"{relatiu}: {e}")
            return False  # en moure (la mateixa carpeta, dins d'ella mateixa…), l'arbre ja no ho deixa fer
        obert_text = self.editor.text_cru() if isinstance(self.element, vlt.NotaVault) else None
        afectats = vlt.enllacos_afectats(self.vault, self._textos_del_vault(obert_text, plantilles=True), entrada.cami, carpeta,
                                         vlt.format_enllacos(self.vault), nom)
        actualitza = False
        if afectats:
            if vlt.actualitza_sempre(self.vault) and all(e.nou is not None for e in afectats):
                actualitza = True
            else:
                actualitza = (self.pregunta_mou_amb_enllacos(relatiu, afectats) if nom is None
                              else self.pregunta_canvia_nom_amb_enllacos(relatiu, nom, afectats))
                if actualitza is None:
                    return False
        dins = lambda c: c == entrada.cami or c.is_relative_to(entrada.cami)  # noqa: E731
        if self.element is not None and dins(self.element.cami) and not self.deixa_document():
            return False
        desplegades = self._carpetes_desplegades_vault()
        trets = self._deixa_de_vigilar(entrada.cami)  # el que es mou ho torna a vigilar on és ara
        try:
            desti = vlt.mou(self.vault, entrada.cami, carpeta, nom)
        except vlt.JaHiEs as e:
            self._torna_a_vigilar(trets)
            self.avisa_no_es_pot_moure(ja_hi_es(e))
            return False
        except (OSError, vlt.NoEsPotMoure) as e:
            self._torna_a_vigilar(trets)
            self.avisa_no_es_pot_moure(f"{relatiu}: {e}")
            return False
        self._segueix_al_vault(entrada.cami, desti)
        trasllada = lambda c: desti / c.relative_to(entrada.cami) if dins(c) else c  # noqa: E731
        notes, enllacos, fallades = self._reescriu_enllacos(afectats, trasllada) if actualitza else (0, 0, [])
        origens = self._segueix_origens([(entrada.cami, desti)])
        self._reomple_carpeta_vault(entrada.cami.parent)
        if carpeta != entrada.cami.parent:
            self._reomple_carpeta_vault(carpeta)
        # El que era desplegat, on és ara, i la carpeta de destí, perquè s'hi vegi el que s'hi ha deixat.
        cadena = [carpeta, *(p for p in carpeta.parents if p.is_relative_to(self.vault))]
        self._desplega_carpetes_vault([trasllada(c) for c in desplegades] + cadena)
        # La selecció es queda en el que s'ha mogut, on s'ha deixat, no al document obert (§19):
        # tornar-hi desplegaria la carpeta on es treballava abans i s'hi aniria.
        item = self._item_del_vault(desti)  # desplega el destí, perquè s'hi vegi
        if item is not None:
            self.arbre.setCurrentItem(item)
            self.arbre.scrollToItem(item)
        missatge = (_("{} s'ha mogut a {}.").format(relatiu, self._nom_de_carpeta_vault(carpeta)) if nom is None
                    else _("{} ara es diu {}.").format(relatiu, nom))
        if notes:
            missatge += " " + (_("S'ha actualitzat 1 enllaç.") if enllacos == 1 else
                               _("S'han actualitzat {} enllaços de 1 nota.").format(enllacos) if notes == 1 else
                               _("S'han actualitzat {} enllaços de {} notes.").format(enllacos, notes))
        elif afectats and not actualitza:
            missatge += " " + _("Els enllaços no s'han actualitzat.")
        self.statusBar().showMessage(missatge + origens, 10000)
        if fallades:
            QMessageBox.warning(self, _("Enllaços sense actualitzar"), "\n".join(fallades))
        return True

    def _reescriu_enllacos(self, afectats: list, trasllada) -> tuple[int, int, list[str]]:
        """Després de moure: escriu de nou els enllaços `afectats` a cada nota (on és ara). Abans,
        cada nota es desa a `.versions/` (P4); la nota oberta es canvia a l'editor, en un sol pas
        de desfer, i es desa. Torna quantes notes i enllaços s'han canviat i el que no s'ha pogut."""
        per_nota: dict[Path, list] = {}
        for e in afectats:
            per_nota.setdefault(e.nota, []).append(e)
        notes = enllacos = 0
        fallades = [_("{}: {} (no hi ha manera d'escriure'l perquè hi porti)").format(
            trasllada(e.nota).relative_to(self.vault).as_posix(), e.text) for e in afectats if e.nou is None]
        for vella, llista in per_nota.items():
            cami = trasllada(vella)
            relatiu = cami.relative_to(self.vault).as_posix()
            fets = sum(e.nou is not None for e in llista)
            if not fets:
                continue
            if cessio.es_cedit(cami):
                fallades.append(f"{relatiu}: {cessio.DocumentCedit(cami)}")
                continue
            if self.element is not None and self.element.cami == cami:
                text = self.editor.text_cru()
                nou = vlt.reescriu(text, llista)
                if nou != text:
                    cursor = self.editor.textCursor()
                    cursor.beginEditBlock()
                    self._substitueix_text(nou)
                    cursor.endEditBlock()
                    if self.desa():
                        notes, enllacos = notes + 1, enllacos + fets
                    else:
                        fallades.append(_("{}: no s'ha pogut desar").format(relatiu))
                continue
            try:
                llegit = fitxer.llegeix(cami)
                nou = vlt.reescriu_cru(llegit.text, llista)
                if nou == llegit.text:
                    continue
                versions.desa(self.vault, relatiu, fitxer.codifica(llegit.text, llegit.bom))
                fitxer.desa(cami, nou, empremta=llegit.empremta, bom=llegit.bom)
            except (OSError, UnicodeDecodeError, fitxer.ConflicteExtern) as e:
                fallades.append(f"{relatiu}: {e}")
                continue
            notes, enllacos = notes + 1, enllacos + fets
        if self.consulta.element is not None:
            self.consulta.refresca()
        return notes, enllacos, fallades

    def _segueix_al_vault(self, vell: Path, nou: Path) -> None:
        """`vell` s'ha mogut a `nou`: el document obert, el panell de consulta, les notes que es
        coneixen, l'historial, les posicions, la recuperació, les instantànies i el que es
        vigila hi passen (§19)."""
        dins = lambda c: c == vell or c.is_relative_to(vell)  # noqa: E731
        trasllada = lambda c: nou / c.relative_to(vell)  # noqa: E731
        vell_rel, nou_rel = vell.relative_to(self.vault).as_posix(), nou.relative_to(self.vault).as_posix()
        moguts: set[int] = set()
        obert = self.element is not None and dins(self.element.cami)
        if obert:
            self._t_recuperacio.stop()
            self.recuperacio.esborra(self.element.arrel, self.element.relatiu)

        def reubica(element) -> None:
            if isinstance(element, vlt.NotaVault) and id(element) not in moguts and dins(element.cami):
                element.reubica(trasllada(element.cami))
                moguts.add(id(element))

        notes = {}
        for cami, nota in self._notes_vault.items():
            reubica(nota)
            notes[nota.cami if dins(cami) else cami] = nota
        self._notes_vault = notes
        for element, _pos in self._enrere + self._endavant:
            reubica(element)
        reubica(self.element)
        consultat = self.consulta.element
        if consultat is not None and dins(consultat.cami):
            if isinstance(consultat, FitxerConsultat):
                consultat.cami = trasllada(consultat.cami)
            else:
                reubica(consultat)
            self.consulta.refresca()  # el títol i el que vigila
        self.posicions.mou(self.vault, vell_rel, nou_rel, projecte=self.projecte.arrel)
        self._refes_punts()
        try:
            versions.mou(self.vault, vell_rel, nou_rel)
        except OSError as e:  # el fitxer ja s'ha mogut: les versions es queden on eren
            QMessageBox.warning(self, _("No s'han pogut moure les versions anteriors"), f"{vell_rel}: {e}")
        self.taula.segueix_carpeta(lambda c: trasllada(c) if dins(c) else c)
        if self.tasques.segueix_carpeta(lambda c: trasllada(c) if dins(c) else c):
            self._recorda_tasques()
        if self._tasques_visibles():
            self._t_marques.start()
        self.tira_taula.trasllada(lambda c: trasllada(c) if dins(c) else c)
        if self._index_vault is not None:
            self._index_vault.invalida()
        if self._textos_vault is not None:
            self._textos_vault.mou(vell_rel, nou_rel)
        if obert:
            self._vigila(self.element)
            if self.editor.document().isModified():  # s'hi ha descartat el desat
                self.guarda_recuperacio()
            self._actualitza_titol()
            self._refes_versions()

    def _reomple_carpeta_vault(self, carpeta: Path) -> None:
        """Torna a llegir una carpeta del vault a l'arbre, si ja s'havia llegit. Les carpetes de
        dins queden plegades: les torna a desplegar `_desplega_carpetes_vault`."""
        item = self._item_del_vault(carpeta)
        if item is None or (item.childCount() == 1 and item.child(0).data(0, ROL_VAULT) is None):
            return  # no s'havia llegit: es llegirà en desplegar-la
        desplegada = item.isExpanded()
        buida_item(item)
        QTreeWidgetItem(item, ["…", ""])
        if desplegada:
            self._desplega_vault(item)

    def _estat_aplicacio(self, estat: Qt.ApplicationState) -> None:
        """En tornar a la finestra es mira si el fitxer obert o el vault han canviat."""
        if estat == Qt.ApplicationState.ApplicationActive:
            self._t_extern.start()
            if self._dates_vault or self._vigilant_vault.directories():
                self._t_vault.start()
            if self.consulta.te_tasques():  # potser se n'ha marcat alguna amb un altre programa
                QTimer.singleShot(0, lambda: self.consulta.refresca_tasques(rellegeix=True))

    def _carpetes_llegides_vault(self) -> dict[Path, QTreeWidgetItem]:
        """Les carpetes del vault que l'arbre ja ha llegit (desplegades o no), amb el seu element."""
        llegides = {}
        pila = [self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())]
        while pila:
            item = pila.pop()
            entrada = item.data(0, ROL_VAULT)
            if not (isinstance(entrada, vlt.Entrada) and entrada.carpeta):
                if item.parent() is None:
                    pila.extend(item.child(i) for i in range(item.childCount()))
                continue
            if item.childCount() == 1 and item.child(0).data(0, ROL_VAULT) is None:
                continue  # encara no s'ha llegit
            llegides[entrada.cami] = item
            pila.extend(item.child(i) for i in range(item.childCount()))
        return llegides

    def _vigila_vault(self, llegides: dict[Path, QTreeWidgetItem] | None = None) -> None:
        """Vigila les carpetes llegides del vault, i només aquestes: el que no s'ha desplegat
        no costa res. Sense vigilant (Windows), se'n guarda la data per mirar-la cada tant."""
        if llegides is None:
            llegides = self._carpetes_llegides_vault() if self.vault is not None else {}
        if not VIGILA_VAULT:
            self._dates_vault = {c: self._data_carpeta(c) for c in llegides}
            if self._dates_vault:
                self._t_sondeig_vault.start()
            else:
                self._t_sondeig_vault.stop()
            return
        volgudes = {str(c) for c in llegides}
        vigilades = set(self._vigilant_vault.directories())
        if sobren := vigilades - volgudes:
            self._vigilant_vault.removePaths(list(sobren))
        if falten := [c for c in volgudes - vigilades if Path(c).is_dir()]:
            self._vigilant_vault.addPaths(falten)

    def _deixa_de_vigilar_vault(self) -> None:
        if vigilades := self._vigilant_vault.directories():
            self._vigilant_vault.removePaths(vigilades)
        self._dates_vault.clear()
        self._t_sondeig_vault.stop()
        self._t_vault.stop()

    @staticmethod
    def _data_carpeta(carpeta: Path) -> int:
        try:
            return os.stat(carpeta).st_mtime_ns
        except OSError:
            return -1

    def _sondeja_vault(self) -> None:
        """Sense vigilant: si alguna carpeta llegida ha canviat de data, es posa al dia l'arbre.
        Només amb la finestra activa; en tornar-hi ja es mira (`_estat_aplicacio`)."""
        if QApplication.applicationState() != Qt.ApplicationState.ApplicationActive:
            return
        if any(self._data_carpeta(c) != d for c, d in self._dates_vault.items()):
            self.actualitza_arbre_vault()

    def actualitza_arbre_vault(self) -> bool:
        """Posa al dia les carpetes del vault que l'arbre ja ha llegit amb el que hi ha al disc
        (el que s'hi ha afegit, tret o canviat de nom des de fora, §19). Només s'hi afegeix i
        se'n treu el que ha canviat: el que es veu, el que és desplegat i la selecció es
        conserven. Torna si ha canviat res."""
        if self.vault is None or self.projecte is None:
            return False
        canviat = False
        llegides = self._carpetes_llegides_vault()
        # De les de fora cap endins: una carpeta que ja no hi és se'n va amb les de dins.
        for carpeta in sorted(llegides, key=lambda c: len(c.parts)):
            item = llegides[carpeta]
            if not isValid(item) or item.treeWidget() is None:
                continue  # era dins d'una que s'ha tret
            canviat |= self._actualitza_carpeta_vault(item, carpeta)
        if canviat:
            if self._index_vault is not None:
                self._index_vault.invalida()
            llegides = self._carpetes_llegides_vault()
            self._documents_canviats()
        self._vigila_vault(llegides)
        return canviat

    def _actualitza_carpeta_vault(self, item: QTreeWidgetItem, carpeta: Path) -> bool:
        if not carpeta.is_dir():
            return False  # la treu la carpeta de sobre (si és l'arrel, es queda com era)
        nous = vlt.llista(carpeta, self.prefs.tots_els_fitxers)
        claus = {(e.cami, e.tipus) for e in nous}

        def clau(fill: QTreeWidgetItem):
            e = self._entrada_vault(fill)
            return (e.cami, e.tipus) if e is not None else None

        actuals = [clau(item.child(i)) for i in range(item.childCount())]
        if actuals == [(e.cami, e.tipus) for e in nous]:
            return False
        for i in reversed(range(item.childCount())):
            if clau(item.child(i)) not in claus:  # també «(buit)»
                item.removeChild(item.child(i))  # no `takeChild`, que no l'elimina (§32 bis)
        for i, e in enumerate(nous):
            if i < item.childCount() and clau(item.child(i)) == (e.cami, e.tipus):
                continue
            self._fill_vault(item, e, i)
        if item.childCount() == 0:
            self._buit_vault(item)
        return True

    def menu_cerca_web(self, text: str, pare: QWidget) -> QMenu | None:
        """El submenú «Cerca a Internet» del menú contextual: un cercador per entrada (§23).
        None si no hi ha cap cercador vàlid o el text és buit."""
        cercadors = cerca_web.llegeix(self.prefs.cercadors)
        if not cercadors or not cerca_web.consulta(text):
            return None
        menu = QMenu(_("Cerca a &Internet"), pare)
        for c in cercadors:
            menu.addAction(c.nom.replace("&", "&&"), lambda _=False, c=c: self.obre_url(c.url(text)))
        return menu

    def obre_url(self, url: str) -> bool:
        """Obre una adreça amb el navegador del sistema (les proves la substitueixen)."""
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, _("No s'ha pogut obrir"), _("El sistema no ha pogut obrir {}.").format(url))
            return False
        return True

    def obre_fora(self, cami: Path) -> bool:
        """Obre un fitxer amb el programa que hi té associat el sistema."""
        if not cami.exists():
            QMessageBox.warning(self, _("No s'ha pogut obrir"), _("{} ja no hi és.").format(cami))
            return False
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(cami))):
            QMessageBox.warning(self, _("No s'ha pogut obrir"),
                                _("El sistema no té cap programa per obrir {}.").format(cami.name))
            return False
        return True

    def demana_vault(self) -> Path | None:
        inici = str(self.vault) if self.vault is not None else str(Path.home())
        carpeta = QFileDialog.getExistingDirectory(self, _("Vault de recerca"), inici)
        return Path(carpeta) if carpeta else None

    def tria_vault(self) -> bool:
        """Projecte → Vault de recerca…: el vault que mostra el grup Recerca (§19)."""
        if self.projecte is None:
            return False
        vault = self.demana_vault()
        if vault is None:
            return False
        self._posa_vault(vault)
        self.statusBar().showMessage(_("Vault de recerca: {}").format(vault), 5000)
        return True

    def demana_vault_nou(self) -> tuple[Path, str] | None:
        """El diàleg del vault nou: (carpeta on es crea, nom), o None. De partida, al costat del
        vault que ja hi ha o, si no, del projecte."""
        costat = self.vault if self.vault is not None else self.projecte.arrel
        dialeg = DialegVaultNou(costat.parent, vault_nou.nom_proposat(self.projecte.titol), self)
        return dialeg.valors() if executa(dialeg) == QDialog.DialogCode.Accepted else None

    def nou_vault(self) -> bool:
        """Projecte → Nou vault de recerca…: el crea, amb Inbox, plantilles d'exemple i
        manuals, i passa a ser el del projecte (§19 ter)."""
        if self.projecte is None:
            return False
        valors = self.demana_vault_nou()
        if valors is None:
            return False
        try:
            vault = vault_nou.crea(*valors, self.projecte.idioma, taula_dreceres(self._dreceres_ajuda()))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, _("No s'ha pogut crear el vault"), str(e))
            return False
        self._posa_vault(vault)
        self.statusBar().showMessage(_("S'ha creat el vault de recerca a {}").format(vault), 8000)
        return True

    def _posa_vault(self, vault: Path) -> None:
        """`vault` passa a ser el del projecte obert, i tots els panells el segueixen."""
        if vault != self.vault:
            self.vaults.posa_plantilles(self.projecte.arrel, None)  # les d'Obsidian del vault nou
        self.vaults.posa(self.projecte.arrel, vault)
        self.vault = vault
        self._index_vault = None
        self._textos_vault = None
        self._comenca_preparacio()
        self.editor.refresca_imatges()
        self.cerca_projecte.posa_vault(vault)
        self.carpetes.posa_vault(vault)
        self.taula.posa_vault(vault)
        self.marques.posa_vault(vault)
        self._refes_punts()
        self._vault_als_panells_drets(vault)
        if self._carpetes_visibles():
            self.carpetes.refes(rellegeix=True)
        if self.taula_visible():
            self.taula.refes(rellegeix=True)
        self._refresca_arbre()
        self._mostra_grup_vault()

    def _vault_als_panells_drets(self, vault: Path | None) -> None:
        """El projecte obert ha canviat de vault: les etiquetes i les tasques de l'altre ja no hi compten."""
        self._vault_etiquetes = []
        self.etiquetes.posa_vault(vault)
        if self._etiquetes_visibles():
            self.etiquetes.refes(rellegeix=True)
        self.tasques.oblida()
        self.tasques.posa_vault(vault)
        self._recorda_tasques()  # la carpeta triada era de l'altre vault
        if self._tasques_visibles():
            self.tasques.refes(rellegeix=True)
        self.consulta.refresca_tasques()

    def treu_vault(self) -> bool:
        """Projecte → Deixa de fer servir el vault: el grup Recerca torna a ser la carpeta del projecte."""
        if self.projecte is None or self.vault is None:
            return False
        self.vaults.posa(self.projecte.arrel, None)
        self.vaults.posa_plantilles(self.projecte.arrel, None)
        self.vault = None
        self._index_vault = None
        self._textos_vault = None
        self._comenca_preparacio()
        self.editor.refresca_imatges()
        self.cerca_projecte.posa_vault(None)
        self.carpetes.posa_vault(None)
        self.taula.posa_vault(None)
        if self.taula_visible():
            self.taula.refes(rellegeix=True)
        self.marques.posa_vault(None)
        self._refes_punts()
        self._vault_als_panells_drets(None)
        self._refresca_arbre()
        return True

    def _mostra_grup_vault(self) -> None:
        for i in range(self.arbre.topLevelItemCount()):
            g = self.arbre.topLevelItem(i)
            if g.data(0, ROL_GRUP) == VAULT_GRUP:
                g.setExpanded(True)
                self.arbre.scrollToItem(g)

    def _omple_conflictes(self) -> None:
        """El grup de les còpies en conflicte, al final de l'arbre i només si n'hi ha."""
        for i in reversed(range(self.arbre.topLevelItemCount())):
            if self.arbre.topLevelItem(i).data(0, ROL_CONFLICTES):
                self.arbre.invisibleRootItem().removeChild(self.arbre.topLevelItem(i))
        if not self.projecte.conflictes:
            return
        g = QTreeWidgetItem([_("⚠ Còpies en conflicte"), str(len(self.projecte.conflictes))])
        ArbreProjecte.marca_fix(g)
        g.setData(0, ROL_CONFLICTES, True)
        g.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        self.arbre.addTopLevelItem(g)
        for c in self.projecte.conflictes:
            item = QTreeWidgetItem(g, [c.cami.name, ""])
            ArbreProjecte.marca_fix(item)
            item.setData(0, ROL_ELEMENT, c)
            consell = (_("Còpia de {}: una versió que era a la Pi i no havia arribat aquí")
                       if sincronitzacio.ve_de_la_pi(c.cami.name)
                       else _("Còpia de {}, feta per una eina de sincronització"))
            item.setToolTip(0, consell.format(c.relatiu_original))
            self._items[id(c)] = item
        g.setExpanded(True)

    def _avisa_conflictes(self) -> None:
        p = self.projecte
        git = p.amb_marques_de_git()
        # Les de la Pi les fa Noto i ja ho ha dit en fer-les (`_copia_de_la_pi`): són a l'arbre.
        copies = [c for c in p.conflictes if not sincronitzacio.ve_de_la_pi(c.cami.name)]
        if not copies and not git:
            return
        linies = []
        if copies:
            linies.append(_(
                "Una eina de sincronització ha deixat còpies en conflicte. Són al final de l'arbre, "
                "només de lectura: compara-les amb l'original, copia'n el que calgui i mou-les a la paperera."
            ))
            linies += [f"  • {c.relatiu}" for c in copies]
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
        carpeta, nom, base = element.cami.parent, element.cami.name, element.cami.stem
        try:
            # Una còpia comença sempre pel nom de l'original: amb milers de notes en una carpeta,
            # els altres es descarten sense mirar-ne el patró ni fer-ne cap `Path`.
            germans = [n for n in os.listdir(carpeta) if n != nom and n.startswith(base)]
        except OSError:
            return
        for cami in (carpeta / n for n in germans if sincronitzacio.original_de(n) == nom):
            if cami not in coneguts:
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
            self, _("Mou a la paperera"),
            _("Es mourà «{}» a .paperera/. Ja n'has passat a «{}» el que calia?").format(
                copia.relatiu, copia.relatiu_original
            ),
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return False
        try:
            desti = self.projecte.retira_conflicte(copia)
        except OSError as e:
            QMessageBox.warning(self, _("No s'ha pogut moure a la paperera"), str(e))
            return False
        self._items.pop(id(copia), None)
        self._omple_conflictes()
        self.element = None
        original = next((e for e in self.projecte.elements() if e.relatiu == copia.relatiu_original), None)
        seguent = original or (self.projecte.capitols or self.projecte.fitxes or [None])[0]
        if seguent is not None:
            self.obre_element(seguent)
        self.statusBar().showMessage(
            _("{} s'ha mogut a {}.").format(copia.relatiu, desti.relative_to(self.projecte.arrel).as_posix()), 8000
        )
        return True

    # ------------------------------------------------------------ llista de projectes

    def mostra_projectes(self) -> DialegProjectes:
        """Ctrl+Maj+O: preferits i recents. També surt en arrencar si no hi ha cap projecte per obrir."""
        dialeg = DialegProjectes(self.projectes, self)
        dialeg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialeg.finished.connect(lambda resultat: self._projecte_triat(dialeg) if resultat else None)
        dialeg.open()
        return dialeg

    def _projecte_triat(self, dialeg: DialegProjectes) -> None:
        if dialeg.accio == OBRE and dialeg.cami is not None:
            self.obre_projecte(dialeg.cami)
        elif dialeg.accio == NOU:
            self.nou_projecte()
        elif dialeg.accio == CARPETA:
            self._dialeg_obre()

    def _omple_menu_projectes(self, menu: QMenu, camins: list[str]) -> None:
        menu.clear()
        for cami in camins:
            titol, hi_es = self.projectes.descriu(cami)
            a = menu.addAction(titol.replace("&", "&&") + ("" if hi_es else "  " + _("(no es troba)")))
            a.setToolTip(cami)
            a.setEnabled(hi_es)
            a.triggered.connect(lambda _c=False, cami=cami: self.obre_projecte(Path(cami)))
        if not camins:
            menu.addAction(_("(cap)")).setEnabled(False)
        menu.setToolTipsVisible(True)

    def _omple_menu_selector_projectes(self) -> None:
        """El selector de la barra d'estat: els preferits i, després, els altres recents, amb el
        projecte obert marcat; a sota, obrir-ne o crear-ne un altre."""
        m = self.m_projectes
        m.clear()
        actual = clau_de_cami(str(self.projecte.arrel.absolute())) if self.projecte is not None else None
        vistos: set[str] = set()
        for camins, estrella in ((self.projectes.preferits, "★ "), (self.projectes.recents, "")):
            m.addSeparator()
            for cami in camins:
                clau = clau_de_cami(cami)
                if clau in vistos:
                    continue
                vistos.add(clau)
                titol, hi_es = self.projectes.descriu(cami)
                a = m.addAction(estrella + titol.replace("&", "&&") + ("" if hi_es else "  " + _("(no es troba)")))
                a.setToolTip(cami)
                a.setEnabled(hi_es)
                if clau == actual:
                    a.setCheckable(True)
                    a.setChecked(True)  # ja és obert: triar-lo no fa res
                else:
                    a.triggered.connect(lambda _c=False, cami=cami: self.obre_projecte(Path(cami)))
        m.addSeparator()
        for id_ in ("projectes", "obre_projecte", "nou_projecte"):
            m.addAction(self.accions[id_])

    def _commuta_preferit(self, preferit: bool) -> None:
        if self.projecte is None:
            return
        self.projectes.posa_preferit(self.projecte.arrel, preferit)
        missatge = _("«{}» és als projectes preferits.") if preferit else _("«{}» ja no és als projectes preferits.")
        self.statusBar().showMessage(missatge.format(self.projecte.titol), 4000)

    def carpeta_per_a_projectes_nous(self) -> Path:
        desada = config().value("projectes/carpeta_nous")
        if desada and Path(str(desada)).is_dir():
            return Path(str(desada))
        if self.projecte is not None:
            return self.projecte.arrel.parent
        documents = Path.home() / "Documents"
        return documents if documents.is_dir() else Path.home()

    def demana_nou_projecte(self) -> tuple[Path, str, str, str] | None:
        """El diàleg del projecte nou: (carpeta on es crea, títol, autoria, idioma), o None."""
        dialeg = DialegNouProjecte(self.carpeta_per_a_projectes_nous(), self.prefs.idioma_per_defecte(), self)
        return dialeg.valors() if executa(dialeg) == QDialog.DialogCode.Accepted else None

    def nou_projecte(self) -> bool:
        valors = self.demana_nou_projecte()
        if valors is None:
            return False
        pare, titol, autor, idioma = valors
        try:
            arrel = gestio.crea_projecte(pare, titol, autor, idioma, primer_capitol=gestio.titol_primer_capitol(idioma))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, _("No s'ha pogut crear el projecte"), str(e))
            return False
        config().setValue("projectes/carpeta_nous", str(pare))
        if not self.obre_projecte(arrel):
            return False
        self.statusBar().showMessage(_("S'ha creat el projecte a {}").format(arrel), 8000)
        return True

    def demana_copia_projecte(self) -> tuple[Path, str] | None:
        """El diàleg de *Desa el projecte com…*: (carpeta on va la còpia, títol nou), o None."""
        dialeg = DialegNouProjecte(self.projecte.arrel.parent, self.prefs.idioma_per_defecte(), self, copia_de=self.projecte.titol)
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        pare, titol, _autor, _idioma = dialeg.valors()
        return pare, titol

    def desa_projecte_com(self) -> bool:
        """Fitxer → Desa el projecte com…: copia tot el projecte amb un títol nou i l'obre.

        Abans es desa el document obert (o es pregunta, sense el desat automàtic), perquè la
        còpia tingui el que hi ha a l'editor. Es continua a la còpia, al mateix document i lloc.
        """
        if self.projecte is None:
            return False
        valors = self.demana_copia_projecte()
        if valors is None or not self.deixa_document():
            return False
        pare, titol = valors
        origen = self.projecte.arrel
        try:
            arrel = gestio.copia_projecte(origen, pare, titol)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, _("No s'ha pogut copiar el projecte"), str(e))
            return False
        self.posicions.copia(origen, arrel)
        self.vaults.copia(origen, arrel)
        if not self.obre_projecte(arrel):
            return False
        self.statusBar().showMessage(_("S'ha desat una còpia del projecte a {}").format(arrel), 8000)
        return True

    # ------------------------------------------------------------ còpia per correu (§36)

    def configura_correu(self, rebutjada: bool = False) -> bool:
        """El compte, en enviar una còpia, si en falta alguna cosa. Es canvia a Preferències → Correu."""
        abans = self.prefs.compte_correu()
        # Si el servidor l'ha `rebutjada`, la desada no serveix: se n'ha d'escriure una altra.
        te = not rebutjada and abans.complet() and self._contrasenya_correu(abans) is not None
        valors = self.demana_correu(abans, te)
        if valors is None:
            return False
        self.prefs.posa_compte_correu(valors[0])
        self.prefs.desa()
        self._desa_contrasenya_correu(abans, *valors)
        return True

    def _desa_contrasenya_correu(self, abans: copia_correu.Compte, compte: copia_correu.Compte,
                                 contrasenya: str | None, recorda: bool) -> None:
        """Al clauer del sistema o, si no es vol o no es pot, només a la memòria, fins que es tanca
        Noto. `None` és que no canvia. La del compte d'`abans`, si és un altre, s'oblida."""
        if not compte.complet():
            contrasenya = None

        def al_clauer() -> bool:
            if abans.complet() and abans.clau != compte.clau:
                self.clauer.esborra(abans.clau)
            if not recorda:
                self.clauer.esborra(compte.clau)
            elif contrasenya is not None:
                return self.clauer.desa(compte.clau, contrasenya)
            return True

        if abans.clau != compte.clau:
            self._contrasenyes_correu.pop(abans.clau, None)
        if contrasenya is not None:
            self._contrasenyes_correu[compte.clau] = contrasenya
        if not self._espera_correu(_("S'està desant la contrasenya al clauer del sistema…"), al_clauer):
            self.avisa_correu(_("No s'ha pogut desar la contrasenya al clauer del sistema. "
                                "Noto la recordarà només fins que el tanquis."))

    def _espera_correu(self, text: str, fes):
        return espera_la_pi(self, text, fes, titol=_("Còpia de seguretat per correu"))

    def _contrasenya_correu(self, compte: copia_correu.Compte) -> str | None:
        """La d'aquesta sessió o la del clauer, que el sistema pot demanar d'obrir."""
        if compte.clau not in self._contrasenyes_correu:
            trobada = self._espera_correu(_("S'està llegint la contrasenya del clauer del sistema…"),
                                          lambda: self.clauer.llegeix(compte.clau))
            if not trobada:
                return None
            self._contrasenyes_correu[compte.clau] = trobada
        return self._contrasenyes_correu[compte.clau]

    def demana_correu(self, compte: copia_correu.Compte, te_contrasenya: bool) -> tuple[copia_correu.Compte, str | None, bool] | None:
        dialeg = DialegCorreu(compte, te_contrasenya, self)
        return dialeg.valors() if executa(dialeg) == QDialog.DialogCode.Accepted else None

    def avisa_correu(self, text: str) -> None:
        QMessageBox.warning(self, _("Còpia de seguretat per correu"), text)

    def pregunta_sense_historia(self, mida: str) -> bool:
        """La còpia sencera no cap en un correu, però sense les instantànies ni la paperera, sí."""
        resposta = QMessageBox.question(
            self, _("Còpia de seguretat per correu"),
            _("La còpia sencera fa {}, massa per a un correu. Sense les versions anteriors dels documents "
              "ni la paperera, sí que hi cap. Vols enviar-la sense?").format(mida))
        return resposta == QMessageBox.StandardButton.Yes

    def pregunta_surt_enviant(self) -> bool:
        resposta = QMessageBox.question(
            self, _("Surt"),
            _("Encara s'està enviant la còpia de seguretat per correu. Si surts ara, potser no arribarà. "
              "Vols sortir igualment?"))
        return resposta == QMessageBox.StandardButton.Yes

    def envia_copia_correu(self) -> bool:
        """El botó del sobre: desa el document, comprimeix el projecte i l'envia a l'adreça configurada.
        La primera vegada demana el compte. Surt en segon pla; torna si ha començat a enviar-se."""
        if self.projecte is None or self._enviament is not None:
            return False
        compte = self.prefs.compte_correu()
        contrasenya = self._contrasenya_correu(compte) if compte.complet() else None
        if contrasenya is None:
            if not self.configura_correu():
                return False
            compte = self.prefs.compte_correu()
            contrasenya = self._contrasenya_correu(compte)
            if contrasenya is None:
                return False
        if not self.deixa_document():
            return False
        arrel, titol = self.projecte.arrel, self.projecte.titol

        def fes():
            with tempfile.TemporaryDirectory(prefix="noto-copia-") as t:
                sencera = copia_correu.fes_copia(arrel, titol, Path(t))
                if copia_correu.hi_cap(sencera):
                    return sencera, None
                return sencera, copia_correu.fes_copia(arrel, titol, Path(t), historia=False)

        try:
            copia, sense = self._espera_correu(_("S'està comprimint el projecte…"), fes)
        except (OSError, ValueError) as e:
            self.avisa_correu(_("No s'ha pogut fer la còpia del projecte:\n\n{}").format(e))
            return False
        if sense is not None:
            mida = copia_correu.mida_visible
            if not copia_correu.hi_cap(sense):
                self.avisa_correu(_(
                    "La còpia no cap en un correu: fa {}, i {} sense les versions anteriors ni la paperera. "
                    "El màxim és d'uns {}.").format(mida(copia.mida), mida(sense.mida),
                                                   mida(copia_correu.MIDA_MAXIMA * 57 // 78)))
                return False
            if not self.pregunta_sense_historia(mida(copia.mida)):
                return False
            copia = sense
        m = copia_correu.missatge(compte, titol, copia, historia=sense is None)
        envia = self.envia_correu
        self._enviament = Enviament(lambda: envia(compte, contrasenya, m), compte.destinatari,
                                    copia_correu.mida_visible(copia.mida), self)
        self._enviament.clau, self._enviament.omesos = compte.clau, copia.omesos
        self._enviament.acabat.connect(self._correu_acabat)
        self.a_envia_copia.setEnabled(False)
        self.statusBar().showMessage(
            _("S'està enviant la còpia de «{}» a {} ({})…").format(titol, compte.destinatari, self._enviament.mida))
        self._enviament.comenca()
        return True

    def _correu_acabat(self, enviament: Enviament, error) -> None:
        if enviament is not self._enviament:
            return
        self._enviament = None
        enviament.deleteLater()
        if self._tancada:
            return
        self.a_envia_copia.setEnabled(self.projecte is not None)
        if error is None:
            self.statusBar().showMessage(
                _("S'ha enviat la còpia de seguretat a {} ({})").format(enviament.destinatari, enviament.mida), 10000)
            if enviament.omesos:
                self.avisa_correu(_("La còpia s'ha enviat, però no s'hi ha pogut incloure:\n\n{}").format(
                    "\n".join(enviament.omesos[:20])))
            return
        self.statusBar().clearMessage()
        self.avisa_correu(_("No s'ha pogut enviar la còpia de seguretat.\n\n{}").format(error))
        if error.credencials:
            # La desada no val: es torna a demanar, i el botó del diàleg la torna a enviar.
            self._contrasenyes_correu.pop(enviament.clau, None)
            if self.projecte is not None and self.configura_correu(rebutjada=True):
                self.envia_copia_correu()

    def tanca_document(self) -> bool:
        """Fitxer → Tanca el document: desa (o pregunta) i deixa l'editor buit, amb el projecte obert.
        Alt+← el torna a obrir on era."""
        if self.projecte is None or self.element is None:
            return False
        tancat = (self.element, self.editor.textCursor().position())
        if not self.deixa_document():
            return False
        for t in (self._t_recompte, self._t_autodesat, self._t_recuperacio, self._t_panell, self._t_navega):
            t.stop()
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        self.element = None
        self._permet_tancat = False
        self._avisat_conflicte = False
        self.editor.blockSignals(True)
        self.editor.posa_text("")
        self.editor.blockSignals(False)
        self.editor.document().setModified(False)
        self.editor.setReadOnly(True)  # sense document, no s'hi pot escriure res que es perdria
        self.a_tancat.setEnabled(False)
        self.a_retira_conflicte.setEnabled(False)
        self.arbre.clearSelection()
        self.arbre.setCurrentIndex(QModelIndex())
        self._enrere.append(tancat)
        del self._enrere[:-MAX_HISTORIAL]
        self._endavant.clear()
        self._actualitza_historial()
        self.l_paraules.clear()
        self.b_idioma.hide()
        self.setWindowModified(False)
        self._actualitza_titol()
        self.panell.mostra(self.projecte, None, None, editable=False)
        if self._marques_visibles():
            self.marques.refes()
        if self._aparicions_visibles():
            self.aparicions.refes()
        if self._mencions_visibles():
            self.mencions.refes()
        if self._etiquetes_visibles():
            self.etiquetes.refes()
        if self._tasques_visibles():
            self.tasques.refes()
        if self._carpetes_visibles():
            self.carpetes.refes()
        if self.taula_visible():
            self.taula.refes()
        if self._esquema_visible():
            self._refes_esquema()
        self._refes_versions()
        self._ajusta_centre()
        self.statusBar().showMessage(_("S'ha tancat «{}». Alt+← el torna a obrir.").format(tancat[0].titol), 6000)
        return True

    def tanca_projecte(self) -> bool:
        """Fitxer → Tanca el projecte: desa (o pregunta) i deixa la finestra sense cap projecte."""
        if self.projecte is None:
            return True
        if not self.deixa_document():
            return False
        self._recorda_consulta()
        self.apunta_diari()
        for t in (self._t_recompte, self._t_autodesat, self._t_recuperacio, self._t_panell, self._t_navega,
                  self._t_marques, self._t_extern):
            t.stop()
        self.mostra_editor()
        self._posa_mode_recerca(False)  # el del projecte continua recordat
        self.a_mode_recerca.setEnabled(False)
        if self.barra_cerca.oberta:
            self.barra_cerca.amaga()
        self.esquerra.setCurrentWidget(self.arbre)
        self._tanca_estadistiques()
        self._oblida_moviments()
        self.projecte = None
        self.element = None
        self.vault = None
        self._notes_vault.clear()
        self._index_vault = None
        self._textos_vault = None
        self.cerca_projecte.posa_vault(None)
        self.carpetes.posa_vault(None)
        self.taula.posa_vault(None)
        self.marques.posa_vault(None)
        self.etiquetes.posa_vault(None)
        self.tasques.posa_vault(None)
        self.carpetes.oblida()
        self.taula.oblida()
        self.tira_taula.buida()
        self._enrere.clear()
        self._endavant.clear()
        self._grups_portats.clear()
        self._actualitza_historial()
        self._permet_tancat = False
        self._avisat_conflicte = False
        self._diccionaris.clear()
        self._paraules_projecte = set()
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        self._deixa_de_vigilar_vault()
        self.arbre.clear()
        self._items.clear()
        self.outliner.omple(None)
        self.cerca_projecte.oblida()
        self.marques.oblida()
        self.aparicions.oblida()
        self.punts.oblida()
        self._refes_punts()
        self._cau_aparicions.clear()
        self.mencions.oblida()
        self._mencions.oblida()
        self._vault_mencions = []
        self.etiquetes.oblida()
        self.tasques.oblida()
        self._etiquetes.oblida()
        self._vault_etiquetes = []
        self._comenca_preparacio(descongela=True)
        self.esquema.oblida()
        self.versions.oblida()
        self._cau_esquema = None
        self.consulta.buida()
        self.consulta.buida_historial()
        self.consulta.hide()
        if self.a_consulta.isChecked():
            self.a_consulta.setChecked(False)
        self._ajusta_centre()
        self.editor.blockSignals(True)
        self.editor.posa_text("")
        self.editor.blockSignals(False)
        self.editor.setReadOnly(True)  # sense document, no s'hi pot escriure res que es perdria
        for a in (*self.accions_projecte, self.a_outliner, self.a_pla, self.a_taula, self.a_consulta, self.a_consulta_document,
                  self.a_cerca_projecte, self.a_substitueix_projecte, self.a_llista_marques, self.a_punts, self.a_preferit,
                  self.a_tancat, self.a_retira_conflicte):
            a.setEnabled(False)
        self.a_preferit.setChecked(False)
        self.m_plantilles.setEnabled(False)
        self.l_paraules.clear()
        self.b_idioma.hide()
        self.l_estat.clear()
        self.l_cedit.hide()
        config().remove("projecte/darrer")  # en tornar a obrir Noto, la llista de projectes
        self.setWindowModified(False)
        self._actualitza_titol()
        self._actualitza_consells()
        self.panell.mostra(None, None, None, editable=False)
        self.statusBar().showMessage(_("S'ha tancat el projecte. Ctrl+Shift+O obre la llista de projectes."), 8000)
        return True

    # ------------------------------------------------------------ compilació

    @staticmethod
    def _clau_compilacio(c: Capitol) -> str:
        return (c.capcalera.text_de("id") or "").strip() or c.relatiu

    def demana_compilacio(self) -> tuple[comp.Opcions, Path, list[Capitol]] | None:
        """El diàleg de la compilació: (opcions, fitxer de sortida, capítols triats), o None.
        Els capítols que no es trien es recorden per al projecte (`noto.json`, per `id:`):
        la vegada següent surten desmarcats, i els nous, marcats."""
        carpeta = Path(str(config().value("compilacio/carpeta", self.projecte.arrel.absolute().parent)))
        capitols = list(self.projecte.capitols)
        exclosos = self.posicions.exclosos_compilacio(self.projecte.arrel)
        llista = [(c.titol, (c.capcalera.text_de("estat") or "").strip(), self._clau_compilacio(c) not in exclosos)
                  for c in capitols]
        dialeg = DialegCompila(self.projecte.titol, carpeta, config(), self, llista,
                               coberta=self.posicions.coberta_epub(self.projecte.arrel))
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        opcions, desti = dialeg.valors()
        triats = dialeg.triats()
        self.posicions.recorda_coberta_epub(self.projecte.arrel, dialeg.coberta())
        self.posicions.recorda_exclosos_compilacio(
            self.projecte.arrel, {self._clau_compilacio(c) for i, c in enumerate(capitols) if i not in triats})
        return opcions, desti, [capitols[i] for i in triats]

    def compila(self) -> bool:
        """Fitxer → Compila el manuscrit: no desa ni toca cap fitxer del projecte (P3)."""
        if self.projecte is None:
            return False
        valors = self.demana_compilacio()
        if valors is None:
            return False
        opcions, desti, *triats = valors
        capitols = triats[0] if triats else None
        if self.element is not None and self.editor.document().isModified():
            self._sincronitza_model()  # el que es veu a l'editor, encara que no s'hagi desat
        if not self._desti_md_valid(desti, _("Compila el manuscrit")):
            return False
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # pandoc, amb el llibre gran, triga ~1 s
        try:
            resultat = comp.compila(self.projecte, opcions, capitols)
            with tempfile.TemporaryDirectory(prefix="noto-") as temporal:
                if desti.suffix.lower() == ".epub":
                    resultat.coberta = self._coberta_per_exportar(Path(temporal))
                comp.exporta(resultat, desti, pdf_de_html=pdf_de_html)
        except (comp.ErrorExportacio, OSError) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, _("No s'ha pogut compilar"), str(e))
            return False
        QApplication.restoreOverrideCursor()
        missatge = ngettext("S'ha compilat {} capítol a {}.", "S'han compilat {} capítols a {}.",
                            resultat.capitols).format(resultat.capitols, desti)
        if resultat.avisos:
            parts = []
            for tipus, nom in (("todo", "TODO"), ("dubte", "[?]")):
                if n := resultat.compte(tipus):
                    parts.append(f"{n} × {nom}")
            if n := resultat.compte("adjunt"):
                parts.append(ngettext("{} adjunt tret", "{} adjunts trets", n).format(n))
            caixa = QMessageBox(QMessageBox.Icon.Information, _("Compila el manuscrit"),
                                missatge + "\n\n" + _("Queda per revisar: {}.").format(", ".join(parts)),
                                QMessageBox.StandardButton.Ok, self)
            caixa.setDetailedText(resum_avisos(resultat, maxim=200))
            executa(caixa)
        self.statusBar().showMessage(missatge, 8000)
        return True

    def _coberta_per_exportar(self, temporal: Path) -> Path | None:
        """La imatge triada per a la coberta de l'EPUB (`posicions`), tal com és si pandoc la pot
        posar (JPG, PNG, GIF) i, si no (WebP, BMP, TIFF, SVG…), feta PNG a `temporal`. None si
        no n'hi ha de triada, no es troba o no es pot llegir: llavors mana la del projecte."""
        cami = self.posicions.coberta_epub(self.projecte.arrel)
        if cami is None or not cami.is_file():
            return None
        if cami.suffix.lower() in comp.FORMATS_COBERTA:
            return cami
        imatge = QImage(str(cami))
        desti = temporal / "coberta.png"
        return desti if not imatge.isNull() and imatge.save(str(desti), "PNG") else None

    def _desti_md_valid(self, desti: Path, titol: str) -> bool:
        """Un `.md` compilat no es pot desar dins del projecte ni del vault: es llegiria com
        un capítol, una fitxa o una nota."""
        if desti.suffix != ".md":
            return True
        for arrel in (self.projecte.arrel if self.projecte is not None else None, self.vault):
            if arrel is not None and desti.resolve().is_relative_to(arrel.resolve()):
                QMessageBox.warning(self, titol, _(
                    "El text compilat no es pot desar dins del projecte ni del vault com a .md: "
                    "es llegiria com un capítol, una fitxa o una nota. Tria una altra carpeta."))
                return False
        return True

    def demana_exportacio(self, element: Element) -> tuple[comp.Opcions, Path] | None:
        """El diàleg d'Exporta el document: (opcions, fitxer de sortida), o None."""
        carpeta = Path(str(config().value("compilacio/carpeta", element.arrel.absolute().parent)))
        titol_projecte = self.projecte.titol if self.projecte is not None else element.titol
        dialeg = DialegCompila(titol_projecte, carpeta, config(), self, document=element.titol,
                               capitol=isinstance(element, Capitol))
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        return dialeg.valors()

    def exporta_document(self, element: Element | None = None) -> bool:
        """Fitxer → Exporta el document (i el menú del botó dret de l'editor): el document de
        l'editor, sol, en el format que es triï (§13). Amb `element` (el botó dret del panell de
        consulta o de l'arbre), aquest: el del disc, o el de l'editor si és el mateix. No desa ni toca cap
        fitxer (P3)."""
        element = element or self.element
        if element is None:
            self.statusBar().showMessage(_("No hi ha cap document obert per exportar."), 4000)
            return False
        valors = self.demana_exportacio(element)
        if valors is None:
            return False
        opcions, desti = valors
        if element is self.element and self.editor.document().isModified():
            self._sincronitza_model()  # el que es veu a l'editor, encara que no s'hagi desat
        if not self._desti_md_valid(desti, _("Exporta el document")):
            return False
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            resultat = comp.compila_document(element, opcions, self.projecte)
            comp.exporta(resultat, desti, pdf_de_html=pdf_de_html)
        except (comp.ErrorExportacio, OSError) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, _("No s'ha pogut exportar"), str(e))
            return False
        QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(_("S'ha exportat «{}» a {}.").format(element.titol, desti), 8000)
        return True

    # ------------------------------------------------------------ gestió del projecte

    def demana_titol(self, titol_finestra: str, etiqueta: str, valor: str = "") -> str | None:
        text, ok = QInputDialog.getText(self, titol_finestra, etiqueta, QLineEdit.EchoMode.Normal, valor)
        return text.strip() if ok and text.strip() else None

    def demana_grup(self, grups: list[str], actual: str | None) -> str | None:
        """El grup d'una fitxa nova. Se'n pot escriure un de nou."""
        noms = [nom_visible(g) for g in grups]
        index = grups.index(actual) if actual in grups else 0
        text, ok = QInputDialog.getItem(
            self, _("Fitxa nova"), _("Grup (o el nom d'un de nou):"), noms, index, True
        )
        text = text.strip()
        if not ok or not text:
            return None
        # El nom que es veu és el de la carpeta amb majúscula: es torna la carpeta.
        return next((g for g in grups if g == text or nom_visible(g) == text), text)

    def _item_seleccionat(self) -> QTreeWidgetItem | None:
        return self.arbre.currentItem()

    def _element_seleccionat(self) -> Element | None:
        """L'element sobre el qual s'actua: la fila de l'outliner, si es veu; si no, el de l'arbre
        i, si no n'hi ha cap, l'obert."""
        if self._mana_l_outliner() and (actual := self.outliner.actual()) is not None:
            return actual[0]
        item = self._item_seleccionat()
        if self._entrada_vault(item) is not None:
            return None  # el vault no és del projecte: Supr, F2… no hi fan res
        element = item.data(0, ROL_ELEMENT) if item is not None else None
        return element if element is not None else self.element

    def _refresca_arbre(self, selecciona: Element | None = None) -> None:
        """Torna a omplir l'arbre i en conserva què era desplegat."""
        self.panell.oblida_llistes()  # potser hi ha fitxes noves per als desplegables
        plegats = set()
        for i in range(self.arbre.topLevelItemCount()):
            g = self.arbre.topLevelItem(i)
            if not g.isExpanded():
                plegats.add(g.data(0, ROL_GRUP))
        desplegats = {
            e.cami for e, item in ((it.data(0, ROL_ELEMENT), it) for it in self._items.values())
            if isinstance(e, Capitol) and item.isExpanded()
        }
        carpetes_vault = self._carpetes_desplegades_vault()
        self._omple_arbre()
        for i in range(self.arbre.topLevelItemCount()):
            g = self.arbre.topLevelItem(i)
            if g.data(0, ROL_GRUP) in plegats:
                g.setExpanded(False)
        self._desplega_carpetes_vault(carpetes_vault)
        self._vigila_vault()  # les carpetes que s'havien llegit i ara no, fora
        for c in self.projecte.capitols:
            if c.cami in desplegats and id(c) in self._items:
                self._items[id(c)].setExpanded(True)
        item = self._items.get(id(selecciona or self.element))
        if item is not None:
            self.arbre.setCurrentItem(item)
        if self.outliner_visible():
            self.outliner.omple(self.projecte)
            if isinstance(selecciona, Capitol):
                self.outliner.selecciona(selecciona)

    def _prepara_operacio(self) -> bool:
        """Abans de tocar fitxers: el document obert, desat."""
        return self.projecte is not None and self.deixa_document()

    def _error_operacio(self, titol: str, e: Exception) -> None:
        if isinstance(e, gestio.CalDesar):
            missatge = _("{} té canvis sense desar.").format(e)
        elif isinstance(e, FileExistsError):
            missatge = _("Ja hi ha un fitxer amb aquest nom: {}").format(e.filename or e)
        else:
            missatge = str(e)
        QMessageBox.warning(self, titol, missatge)

    def _avisa_cedit(self, *camins: Path) -> bool:
        """Si algun dels camins és (o conté) el document cedit a la Pi, ho diu i torna cert: no es
        pot canviar, moure ni retirar."""
        try:
            cessio.comprova(*camins)
        except cessio.DocumentCedit as e:
            self.avisa_pi(f"{e}.")
            return True
        return False

    def _cedit_a_la_barra(self, element: Element) -> bool:
        """El mateix, d'un document i dit a la barra d'estat."""
        if not self.a_la_pi(element):
            return False
        self.statusBar().showMessage(f"{cessio.DocumentCedit(element.cami)}.", 8000)
        return True

    def _confirma_tancat(self, element: Element, que: str) -> bool | None:
        """Per a un capítol tancat, demana permís. None vol dir que no cal."""
        if not (isinstance(element, Capitol) and element.tancat):
            return None
        resposta = QMessageBox.question(
            self, _("Capítol bloquejat"),
            _("«{}» està bloquejat (tancat: si). Vols {} igualment?").format(element.titol, que),
        )
        return resposta == QMessageBox.StandardButton.Yes

    def nou_capitol(self) -> Capitol | None:
        """Ctrl+N: un capítol nou després del seleccionat (o al final) i s'hi comença a escriure.
        Al Pla, amb la sinopsi i sense obrir-lo."""
        if self.pla_visible():
            actual = self.outliner.actual()
            n = len(self.projecte.capitols) if self.projecte is not None else 0
            if self._capitol_al_pla(actual[0] if actual is not None else None) and len(self.projecte.capitols) > n:
                return self.outliner.actual()[0]
            return None
        if not self._prepara_operacio():
            return None
        seleccionat = self._element_seleccionat()
        posicio = None
        if isinstance(seleccionat, Capitol) and seleccionat in self.projecte.capitols:
            posicio = self.projecte.capitols.index(seleccionat) + 1
        titol = self.demana_titol(_("Capítol nou"), _("Títol del capítol:"))
        if titol is None:
            return None
        try:
            capitol = gestio.nou_capitol(self.projecte, titol, posicio)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut crear el capítol"), e)
            self._refresca_arbre()  # si s'ha renumerat a mitges
            return None
        self._refresca_arbre(capitol)
        self._recompte_manuscrit()
        self.obre_element(capitol)
        self._cursor_al_final()
        return capitol

    def omple_menu_nou(self, menu: QMenu) -> None:
        """El menú del botó «Nota nova» de l'editor buit: al projecte, un capítol, una fitxa de
        cada grup o una idea; a la recerca (si n'hi ha), una nota al vault."""
        if self.projecte is None:
            return
        te_vault = self.vault is not None and self.vault.is_dir()
        if self._mode_recerca:
            if te_vault:
                menu.addAction(_("&Nota nova…"), lambda: self.nova_nota_vault())
                self._menu_plantilles_vault(menu, self.vault)
            else:
                menu.addAction(self.accions["vault_recerca"])
                menu.addAction(self.accions["nou_vault"])
            menu.addAction(self.accions["nova_idea"])
            return
        menu.addSection(_("Al projecte"))
        menu.addAction(icones.icona("nou_capitol", QApplication.palette().color(QPalette.ColorRole.WindowText)),
                       _("&Capítol…"), self.nou_capitol)
        # Amb vault, el grup Recerca de l'arbre és el vault: les seves notes van a la secció de sota.
        fora = {idees.GRUP} | ({VAULT_GRUP} if te_vault else set())
        grups = [g for g in dict.fromkeys([*self.projecte.grups, *gestio.GRUPS_DE_FABRICA]) if g not in fora]
        grups.sort(key=clau_de_grup)
        for g in grups:
            menu.addAction(_("Fitxa: {}…").format(nom_visible(g)), lambda g=g: self.nova_fitxa(grup=g))
        menu.addAction(self.accions["nova_idea"])
        if te_vault:
            menu.addSection(_("A la recerca"))
            menu.addAction(_("&Nota nova…"), lambda: self.nova_nota_vault())
            self._menu_plantilles_vault(menu, self.vault)

    def nova_fitxa(self, titol: str | None = None, grup: str | None = None) -> Fitxa | None:
        """Ctrl+Maj+N: una fitxa al grup seleccionat (o el que es triï, o `grup`). Amb `titol`
        (la d'un enllaç que no porta enlloc), el grup sempre es tria i el títol ja hi és."""
        if titol is None and grup is None and not self.outliner_visible() and (
                entrada := self._entrada_vault(self._item_seleccionat())) is not None:
            return self.nova_nota_vault(entrada.cami if entrada.carpeta else entrada.cami.parent)
        if (titol is None and grup is None and self._mode_recerca and self._item_seleccionat() is None
                and self.vault is not None and self.vault.is_dir()):
            return self.nova_nota_vault()  # els altres grups no es veuen
        if not self._prepara_operacio():
            return None
        item = self._item_seleccionat() if titol is None else None
        actual = None
        while item is not None:
            if item.data(0, ROL_GRUP) and item.data(0, ROL_GRUP) != GRUP_MANUSCRIT:
                actual = item.data(0, ROL_GRUP)
                break
            item = item.parent()
        grups = list(dict.fromkeys([*self.projecte.grups, *gestio.GRUPS_DE_FABRICA]))
        grups.sort(key=clau_de_grup)
        grup = grup or actual or self.demana_grup(grups, None)
        if grup is None:
            return None
        if titol is None:
            titol = self.demana_titol(_("Fitxa nova"), _("Títol de la fitxa ({}):").format(nom_visible(grup)))
        if titol is None:
            return None
        try:
            fitxa = gestio.nova_fitxa(self.projecte, grup, titol)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut crear la fitxa"), e)
            return None
        self._paraules_projecte |= corr.paraules_de_noms([fitxa.titol])
        self._diccionaris.clear()
        self._refresca_arbre(fitxa)
        self.obre_element(fitxa)
        self._cursor_al_final()
        return fitxa

    # ------------------------------------------------------------ portar la recerca (§22)

    def demana_portar(self, relatiu: str, grups: list[tuple[str, str]], grup: str, titol: str,
                      fragment: bool = False) -> tuple[str, str] | None:
        """On va la nota del vault (o el fragment) i amb quin títol: (grup, títol), o None si es
        cancel·la. La llista del títol porta les fitxes de cada grup."""
        fitxes = {g: [f.titol for f in llista] for g, llista in self.projecte.grups.items()}
        dialeg = DialegPortar(relatiu, grups, grup, titol, self, fitxes=fitxes, fragment=fragment)
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        return dialeg.tria()

    def pregunta_ja_portada(self, element: Element, mateixa_nota: bool, pot_afegir: bool) -> str | None:
        """Ja hi ha una fitxa (o un capítol) d'aquesta nota o amb el mateix títol: "nova", "afegeix"
        (al final de la que hi ha) o None (no es fa res)."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Question)
        caixa.setWindowTitle(_("Porta al projecte"))
        if mateixa_nota:
            caixa.setText(_("Aquesta nota ja es va portar a «{}» ({}).").format(element.titol, element.relatiu))
        else:
            caixa.setText(_("Ja hi ha «{}» ({}).").format(element.titol, element.relatiu))
        afegeix = caixa.addButton(_("&Afegeix-hi el text"), QMessageBox.ButtonRole.AcceptRole) if pot_afegir else None
        nova = caixa.addButton(_("Fes-ne una de &nova"), QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton(_("Cancel·la"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(afegeix or nova)
        executa(caixa)
        if afegeix is not None and caixa.clickedButton() is afegeix:
            return "afegeix"
        return "nova" if caixa.clickedButton() is nova else None

    def _grups_per_portar(self) -> list[tuple[str, str]]:
        grups = [g for g in dict.fromkeys([*self.projecte.grups, *gestio.GRUPS_DE_FABRICA]) if g != VAULT_GRUP]
        grups.sort(key=clau_de_grup)
        return [(MANUSCRIT, _("Manuscrit")), *((g, nom_visible(g)) for g in grups)]

    def porta_al_projecte(self, entrada: "vlt.Entrada", grup: str | None = None) -> Element | None:
        """Botó dret sobre una nota del vault → Porta al projecte… (o arrossegar-la sobre un
        grup, que és `grup`): en fa una còpia al projecte, una fitxa o un capítol amb la
        plantilla del grup, sense enllaços al vault (§22), i l'obre."""
        if self.vault is None or entrada.carpeta or entrada.tipus != vlt.NOTA \
                or not entrada.cami.is_relative_to(self.vault) or not entrada.cami.is_file():
            return None
        if not self._prepara_operacio():  # la nota, si és oberta, desada: es llegeix del disc
            return None
        relatiu = entrada.cami.relative_to(self.vault).as_posix()
        carpeta = PurePosixPath(relatiu).parent.as_posix()
        nom = entrada.cami.stem
        if grup is None:
            grup = self._grups_portats.get(carpeta) or portar.grup_proposat(relatiu, list(self.projecte.grups))
        tria = self.demana_portar(relatiu, self._grups_per_portar(), grup, portar.titol_proposat(nom))
        if tria is None:
            return None
        grup, titol = tria
        self._grups_portats[carpeta] = grup
        try:
            text = fitxer.llegeix(entrada.cami).text
        except (OSError, UnicodeDecodeError) as e:
            self._error_operacio(_("No s'ha pogut llegir la nota"), e)
            return None
        ja = portar.ja_portada(self.projecte, relatiu)
        existent = ja or portar.mateix_titol(self.projecte, grup, titol)
        if existent is not None:
            resposta = self.pregunta_ja_portada(
                existent, ja is not None, isinstance(existent, Fitxa) and not existent.nomes_lectura)
            if resposta is None:
                return None
            if resposta == "afegeix":
                return existent if self._afegeix_portat(existent, text, nom, titol) else None
        try:
            element = portar.porta(self.projecte, grup, titol, text, nom, relatiu)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut portar la nota"), e)
            self._refresca_arbre()  # si s'ha renumerat el manuscrit a mitges
            return None
        self._paraules_projecte |= corr.paraules_de_noms([element.titol])
        self._diccionaris.clear()
        self._refresca_arbre(element)
        if isinstance(element, Capitol):
            self._recompte_manuscrit()
        self.obre_element(element)
        self.statusBar().showMessage(_("Portada al projecte: {}").format(element.relatiu), 5000)
        return element

    def porta_seleccio(self, consulta: bool = False) -> Element | None:
        """Botó dret amb text seleccionat en una nota del vault (a l'editor o al panell de
        consulta) → Porta la selecció al projecte…: una fitxa o un capítol nou amb el fragment
        o, si el títol és el d'una fitxa que ja hi és, afegit al final (§22). No s'obre: es
        continua llegint on s'era."""
        editor = self.consulta.editor if consulta else self.editor
        element = self.consulta.element if consulta else self.element
        if self.projecte is None or not isinstance(element, vlt.NotaVault):
            return None
        fragment = editor.textCursor().selectedText().replace("\u2029", "\n")
        if not fragment.strip():
            return None
        relatiu, nom = element.relatiu, element.nom
        carpeta = PurePosixPath(relatiu).parent.as_posix()
        grup = self._grups_portats.get(carpeta) or portar.grup_proposat(relatiu, list(self.projecte.grups))
        tria = self.demana_portar(relatiu, self._grups_per_portar(), grup, portar.titol_proposat(nom), fragment=True)
        if tria is None:
            return None
        grup, titol = tria
        self._grups_portats[carpeta] = grup
        existent = portar.mateix_titol(self.projecte, grup, titol) if grup != MANUSCRIT else None
        if existent is not None:
            if existent is self.element:  # oberta a l'editor: s'hi afegeix allà, i es pot desfer
                return existent if self._afegeix_portat(existent, fragment, nom, titol, sencera=False) else None
            try:
                portar.afegeix(existent, fragment, nom, titol, sencera=False)
            except (OSError, ValueError, ConflicteExtern, gestio.CalDesar) as e:
                self._error_operacio(_("No s'ha pogut afegir el text"), e)
                return None
            self._refresca_arbre()
            self.statusBar().showMessage(_("Text afegit a {}").format(existent.relatiu), 5000)
            return existent
        try:
            nou = portar.porta(self.projecte, grup, titol, fragment, nom, relatiu, sencera=False)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut portar el text"), e)
            self._refresca_arbre()
            return None
        self._paraules_projecte |= corr.paraules_de_noms([nou.titol])
        self._diccionaris.clear()
        self._refresca_arbre()
        if isinstance(nou, Capitol):
            self._recompte_manuscrit()
        self.statusBar().showMessage(_("Portat al projecte: {}").format(nou.relatiu), 5000)
        return nou

    def _afegeix_portat(self, fitxa: Element, text: str, nom: str, titol: str, sencera: bool = True) -> bool:
        """El text de la nota al final de la fitxa que ja hi és: s'obre i s'hi afegeix a l'editor,
        perquè es pugui desfer."""
        if self.element is not fitxa and not self.obre_element(fitxa):
            return False
        if self._avisa_cedit(fitxa.cami):
            return False
        doc = self.editor.toPlainText()
        nou = portar.amb_el_text_afegit(doc, text, nom, titol, sencera)
        if nou == doc:
            return True
        conserva = len(doc.rstrip("\n"))
        cursor = self.editor.textCursor()
        cursor.beginEditBlock()
        (on, _fi), = a_utf16(doc, [(conserva, conserva)])
        cursor.setPosition(on)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(nou[conserva:])
        cursor.endEditBlock()
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()
        self.statusBar().showMessage(_("Text afegit a {}").format(fitxa.relatiu), 5000)
        return True

    # -- la fitxa i la nota d'on ve (`origen:`, §22)

    def nota_d_origen(self, element: "Element | None") -> Path | None:
        """La nota del vault d'on s'ha portat una fitxa o un capítol, si encara hi és."""
        if self.vault is None or element is None or isinstance(element, (vlt.NotaVault, FitxerConsultat)):
            return None
        origen = portar.origen_de(element)
        cami = self.vault / origen if origen else None
        return cami if cami is not None and cami.is_file() else None

    def _origen_proposat(self, element: Element, origen: str) -> str | None:
        """On pot ser ara una nota que no és on diu `origen:` (moguda amb Obsidian): es mira el
        vault un sol cop per document obert, no a cada recompte."""
        clau = (element, origen, self.vault)
        if self._cau_origen is None or self._cau_origen[0] != clau:
            self._cau_origen = (clau, portar.proposa_origen(origen, vlt.fitxers(self.vault)))
        return self._cau_origen[1]

    def _text_origen(self, e: "Element | None") -> str:
        """La línia de la recerca del panell de metadades (HTML), o res si el document no ve de cap
        nota o el projecte no té vault."""
        if e is None or isinstance(e, vlt.NotaVault) or self.vault is None or not self.vault.is_dir():
            return ""
        origen = portar.origen_de(e)
        if origen is None:
            return ""
        escapa = lambda t: html.escape(t, quote=False)  # noqa: E731
        if self.nota_d_origen(e) is not None:
            return _("Recerca: {}").format(f'<a href="veu">{escapa(PurePosixPath(origen).stem)}</a>')
        text = "⚠ " + _("La nota de la recerca «{}» ja no hi és.").format(escapa(origen))
        proposta = self._origen_proposat(e, origen)
        if proposta is not None:
            text += " " + _("N'hi ha una amb el mateix nom: {}.").format(
                f'<a href="proposta">{escapa(proposta)}</a>')
            if not self._es_bloquejat(e) and not e.nomes_lectura:
                text += f' <a href="actualitza">{escapa(_("És aquesta"))}</a>'
        return text

    def _segueix_origen(self, que: str) -> bool:
        """Un enllaç de la línia de la recerca del panell de metadades."""
        element = self._element_del_panell()[0]
        if que == "veu":
            return self.veu_origen(element)
        origen = portar.origen_de(element) if element is not None else None
        proposta = self._origen_proposat(element, origen) if origen and self.vault is not None else None
        if proposta is None:
            return False
        if que == "proposta":
            return self._consulta_del_vault(vlt.Entrada(self.vault / proposta, vlt.NOTA))
        try:
            fet = self._posa_origen(element, proposta)
        except (OSError, ValueError, ConflicteExtern, ClauNoInterpretada) as err:
            self._error_operacio(_("No s'ha pogut canviar l'origen"), err)
            return False
        self.actualitza_panell()
        if self._mencions_visibles():
            self.mencions.refes()
        return fet

    def veu_origen(self, element: "Element | None") -> bool:
        """La nota d'on ve la fitxa, formatada, al panell de consulta: al costat del que s'escriu."""
        nota = self.nota_d_origen(element)
        return nota is not None and self._consulta_del_vault(vlt.Entrada(nota, vlt.NOTA))

    def _obre_portada(self, element: Element) -> bool:
        """Botó dret sobre una nota del vault → la fitxa que se n'ha fet, a l'editor."""
        self.mostra_editor()
        return self.obre_element(element)

    def _posa_origen(self, element: Element, origen: str) -> bool:
        """Escriu l'`origen:` d'un element i el desa: l'obert, a l'editor (es pot desfer). Fals si
        no s'hi pot escriure (un capítol tancat, un document que és a la Pi)."""
        if self.a_la_pi(element):
            return False
        if element is not self.element:
            if isinstance(element, Capitol) and element.tancat:
                return False
            portar.posa_origen(element, origen)
            return True
        if self._bloquejat():
            return False
        self._substitueix_text(portar.amb_origen(self.editor.text_cru(), origen))
        return self.desa()

    def _segueix_origens(self, moguts: list[tuple[Path, Path]]) -> str:
        """S'han mogut fitxers o carpetes del vault: l'`origen:` de les fitxes del projecte que en
        venien els segueix, sense preguntar-ho (no és cap enllaç de l'usuari). Torna el que se
        n'ha de dir a la barra d'estat (amb un espai al davant), o res."""
        if self.projecte is None or self.vault is None:
            return ""
        parells = [(v.relative_to(self.vault).as_posix(), n.relative_to(self.vault).as_posix()) for v, n in moguts]
        self._cau_origen = None
        fets, fallades = 0, []
        for e in portar.elements(self.projecte):
            origen = portar.origen_de(e)
            nou = portar.trasllada_origen(origen, parells) if origen else None
            if nou is None:
                continue
            try:
                fet = self._posa_origen(e, nou)
            except (OSError, ValueError, ConflicteExtern, CapitolTancat, ClauNoInterpretada, gestio.CalDesar):
                fet = False
            if fet:
                fets += 1
            else:
                fallades.append(e.titol)
        if self.element is not None:
            self.actualitza_panell()
        text = ""
        if fets:
            text += " " + ngettext("S'ha posat al dia l'origen de {} fitxa.",
                                   "S'ha posat al dia l'origen de {} fitxes.", fets).format(fets)
        if fallades:
            text += " " + _("No s'ha pogut posar al dia l'origen de: {}.").format(", ".join(fallades))
        return text

    # ------------------------------------------------------------ idees

    def _idea_del_que_es_llegeix(self, consulta: bool | None) -> idees.Idea:
        """El que ja se sap de la idea: el text seleccionat i d'on ve (el document del panell de
        consulta, si s'hi és, o el de l'editor), amb un enllaç al lloc exacte (§20)."""
        if consulta is None:
            focus = QApplication.focusWidget()
            consulta = self.consulta.isVisible() and focus is not None and self.consulta.isAncestorOf(focus)
        element = self.consulta.element if consulta else self.element
        if element is None:
            return idees.Idea()
        if isinstance(element, FitxerConsultat):
            return self._idea_d_un_fitxer(element)
        if consulta and self.consulta.en_lectura():
            lectura = self.consulta.lectura
            text = lectura.text_seleccionat()
            seccio = lectura.seccio_a(lectura.textCursor().selectionStart()) if text else ""
            if seccio.casefold() == element.titol.strip().casefold():
                seccio = ""  # no diu res que no digui el document
        else:
            editor = self.consulta.editor if consulta else self.editor
            cursor = editor.textCursor()
            text = cursor.selectedText().replace("\u2029", "\n")
            cru = editor.toPlainText()
            seccio = idees.seccio_a(cru, de_utf16(cru, cursor.selectionStart()), element.titol)
            if not text and not consulta and not isinstance(element, vlt.NotaVault):
                return idees.Idea()  # s'escriu el llibre: la idea no en ve
        if isinstance(element, vlt.NotaVault):
            desti = self._desti_des_del_projecte(element.cami, element.arrel) or element.cami.stem
        else:
            desti = element.titol
        return idees.Idea(cita=text, font=idees.enllac_a_seccio(desti, seccio))

    def _idea_d_un_fitxer(self, element: FitxerConsultat) -> idees.Idea:
        """La idea d'un PDF, un EPUB, una pàgina HTML o una imatge del panell de consulta."""
        nom = element.cami.stem
        # Obsidian enllaça els PDF i les imatges amb l'extensió.
        desti = self._desti_des_del_projecte(element.cami, element.arrel) or element.cami.name
        if self.consulta.es_epub():
            epub = self.consulta.epub
            text = epub.text_seleccionat()
            entrada = epub.entrada_a(epub.textCursor().selectionStart() if text else epub.posicio())
            return idees.Idea(cita=text, font=cita.referencia_llibre(desti, nom, entrada.titol if entrada else None))
        visor = self.consulta.visor
        pagines = visor.pagines_seleccionades()
        if pagines is not None:
            primera, darrera = pagines
            ref = cita.referencia(desti, nom, primera + 1, visor.etiqueta(primera), visor.etiqueta(darrera),
                                  cita.ancora(visor.text_per_ancora()))
            # Les línies del PDF s'ajunten en paràgrafs, com a *Cita a la nota*.
            return idees.Idea(cita="\n\n".join(cita.paragrafs(visor.text_seleccionat())), font=ref)
        lloc = visor.lloc_per_enllac()  # la línia del botó dret o la pàgina que es veu
        if lloc is None:  # una imatge
            return idees.Idea(font=idees.enllac(desti))
        i, ancora = lloc
        return idees.Idea(font=cita.referencia(desti, nom, i + 1, visor.etiqueta(i), ancora=ancora))

    def _desti_des_del_projecte(self, cami: Path, arrel: Path) -> str | None:
        """El que ha d'anar dins de `[[…]]` a una fitxa perquè porti a un fitxer del vault: el
        que demana Obsidian o, si així portaria a un altre lloc (una fitxa amb el mateix nom, que
        des del projecte passa davant), el camí des de l'arrel. None si no és del vault."""
        if self.vault is None or not cami.is_relative_to(self.vault):
            return None
        enllac = vlt.enllac_a(self._index_de(self.vault), self.vault / "_.md", cami)
        if enllac is None:
            return None
        relatiu = cami.relative_to(self.vault).as_posix()
        if vlt.tipus_de(relatiu) == vlt.NOTA:
            relatiu = relatiu[:-3]
        curt = enllac[2:-2]
        return next((d for d in (curt, relatiu) if self._destinacio(d, None) == cami), curt)

    def demana_idea(self, idea: idees.Idea) -> idees.Idea | None:
        dialeg = DialegIdea(idea, self)
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        return dialeg.idea()

    def nova_idea(self, consulta: bool | None = None) -> Fitxa | None:
        """Ctrl+Alt+I (i el menú contextual amb text seleccionat): una fitxa a `idees/` amb la
        idea i d'on ve. No s'obre: es continua llegint o escrivint on s'era."""
        if self.projecte is None:
            return None
        idea = self.demana_idea(self._idea_del_que_es_llegeix(consulta))
        if idea is None:
            return None
        try:
            fitxa = idees.nova_idea(self.projecte, idea)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut desar la idea"), e)
            return None
        self._refresca_arbre()
        self.statusBar().showMessage(_("Idea desada: {}").format(fitxa.relatiu), 5000)
        return fitxa

    def canvia_titol(self) -> bool:
        """F2: el títol del capítol o de la fitxa seleccionats. A l'outliner, edita la cel·la actual.
        Amb la selecció al vault, el nom del fitxer o de la carpeta (`canvia_nom_al_vault`)."""
        if not self.outliner_visible() and (entrada := self._entrada_vault(self._item_seleccionat())) is not None:
            return self.canvia_nom_al_vault(entrada)
        if self.pla_visible():
            return self.outliner.edita_actual()
        if self.outliner_visible() and self.outliner.isAncestorOf(QApplication.focusWidget()):
            if self.outliner.vista.currentIndex().column() != COL_TITOL or self.outliner.actual() is None \
                    or self.outliner.actual()[1] is not None:
                return self.outliner.edita_actual()
        element = self._element_seleccionat()
        if element is None or element.nomes_lectura or self._avisa_cedit(element.cami) \
                or not self._prepara_operacio():
            return False
        permis = self._confirma_tancat(element, _("canviar-ne el títol"))
        if permis is False:
            return False
        titol = self.demana_titol(_("Canvia el títol"), _("Títol nou:"), element.titol)
        if titol is None:
            return False
        try:
            canviat = gestio.canvia_titol(self.projecte, element, titol, permet_tancat=bool(permis))
        except (OSError, ValueError, CapitolTancat, ConflicteExtern) as e:
            self._error_operacio(_("No s'ha pogut canviar el títol"), e)
            return False
        if not canviat:
            return False
        self._titol_canviat(element, titol)
        return True

    # ------------------------------------------------------------ instantànies

    def _pot_tenir_versions(self) -> bool:
        """Com Fàbula: les instantànies són de capítols i fitxes (i les d'una nota del vault, al
        .versions/ del vault, §19)."""
        return isinstance(self.element, (Capitol, Fitxa, vlt.NotaVault)) \
            and not isinstance(self.element, CopiaEnConflicte)

    def _versions_visibles(self) -> bool:
        return self.dret.actual() == PANELL_VERSIONS and self.versions.isVisible()

    def _refes_versions(self) -> None:
        """El panell d'instantànies, si es veu, al dia amb el document i el que hi ha a .versions/."""
        if self._versions_visibles():
            self.versions.refes()

    def _versions_de(self) -> DelDocument | None:
        if self.projecte is None or not self._pot_tenir_versions():
            return None
        e, actual = self.element, self.editor.text_cru()
        return DelDocument(e.titol, versions.versions(e.arrel, e.relatiu, versions.id_de(actual)),
                           compta(Document.de_text(actual).cos), actual)

    def _recupera_del_panell(self, versio: versions.Versio) -> None:
        if self._pot_tenir_versions():
            self.mostra_editor()
            self.recupera_versio(versio)

    def _instantania_del_panell(self) -> None:
        cami = self.desa_instantania()
        if cami is not None:
            self.versions.tria(cami)  # la nova, o la que ja hi havia, idèntica

    def _te_versions(self) -> bool:
        if self._pot_tenir_versions():
            return True
        self.statusBar().showMessage(_("Les instantànies són de capítols, fitxes i notes del vault."), 4000)
        return False

    def desa_instantania(self) -> Path | None:
        """Ctrl+Alt+S: desa (si cal) i guarda una còpia del document a .versions/."""
        if not self._te_versions() or not self.desa():
            return None
        e = self.element
        abans = versions.llista(e.arrel, e.relatiu, versions.id_de(e.document.text()))
        try:
            cami = versions.desa(e.arrel, e.relatiu, e.cami.read_bytes())
        except OSError as err:
            QMessageBox.warning(self, _("No s'ha pogut desar la instantània"), str(err))
            return None
        if cami in abans:
            self.statusBar().showMessage(_("Ja hi ha una instantània idèntica a l'actual."), 4000)
        else:
            self.statusBar().showMessage(_("Instantània de «{}» desada.").format(e.titol), 4000)
            self._refes_versions()
        return cami

    def demana_versio(self, dialeg: DialegVersions) -> versions.Versio | None:
        """Mostra les versions i torna la triada (a part, perquè les proves la puguin triar)."""
        return dialeg.triada if executa(dialeg) == QDialog.DialogCode.Accepted else None

    def mostra_versions(self, element: Element | None = None) -> bool:
        """Ctrl+Alt+V: les instantànies del document obert; se'n pot recuperar una. Amb `element`
        (botó dret de l'arbre), les seves: només s'obre a l'editor si se'n recupera una."""
        if element is None or element is self.element:
            if not self._te_versions():
                return False
            e, actual = self.element, self.editor.text_cru()
        else:
            e = element
            try:
                actual = fitxer.llegeix(e.cami).text
            except (OSError, UnicodeDecodeError) as err:
                QMessageBox.warning(self, _("No s'ha pogut obrir"), f"{e.relatiu}: {err}")
                return False
        dialeg = DialegVersions(e.titol, versions.versions(e.arrel, e.relatiu, versions.id_de(actual)),
                                compta(Document.de_text(actual).cos), self.editor.font(), self, actual=actual)
        triada = self.demana_versio(dialeg)
        if triada is None:
            return False
        if e is not self.element:
            self.mostra_editor()
            if not self.obre_element(e):
                return False
        return self.recupera_versio(triada)

    def _versions_del_vault(self, entrada: "vlt.Entrada") -> bool:
        nota = self.nota_del_vault(entrada.cami)
        return nota is not None and self.mostra_versions(nota)

    def recupera_versio(self, versio: versions.Versio) -> bool:
        """Posa la versió a l'editor (amb l'id d'ara) i desa; abans, una instantània de l'estat
        d'ara. Es desfà amb Ctrl+Z."""
        if self.editor.isReadOnly():
            self._demana_editar_tancat()
            if self.editor.isReadOnly():
                return False
        if not self.desa():
            return False
        e = self.element
        try:
            versions.desa(e.arrel, e.relatiu, e.cami.read_bytes())
            text = fitxer.llegeix(versio.cami).text.replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError) as err:
            QMessageBox.warning(self, _("No s'ha pogut recuperar la versió"), str(err))
            return False
        nou = versions.per_recuperar(self.editor.text_cru(), text)
        if nou == self.editor.text_cru():
            self.statusBar().showMessage(_("Aquesta versió és igual que el document d'ara."), 4000)
            return True
        self._substitueix_text(nou)
        self.desa()
        self._recompta()
        self.actualitza_panell()
        self._refes_versions()
        self.statusBar().showMessage(_("S'ha recuperat la versió de {}.").format(
            versio.moment.strftime(_("%d/%m/%Y %H:%M:%S"))), 5000)
        return True

    def mostra_estadistiques(self) -> DialegEstadistiques | None:
        """Projecte → Estadístiques: el diari (abans s'hi apunta el d'avui) i el manuscrit.
        No és modal: queda damunt de la finestra i s'hi pot continuar escrivint (la fitxa o
        l'escena que s'hi obre). Només n'hi ha una: tornar-la a demanar la refà amb les dades
        d'ara, al mateix lloc i a la mateixa pestanya."""
        if self.projecte is None:
            return None
        self.apunta_diari()
        abans = self._estadistiques
        dialeg = DialegEstadistiques(self.projecte, self, textos=self._textos_per_cercar(cp.MANUSCRIT))
        dialeg.unitat_triada.connect(self.ves_a_unitat)
        dialeg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialeg.setModal(False)
        if abans is not None:
            dialeg.setGeometry(abans.geometry())
            dialeg.pestanyes.setCurrentIndex(abans.pestanyes.currentIndex())
            abans.close()
        self._estadistiques = dialeg
        dialeg.finished.connect(lambda _r: self._oblida_estadistiques(dialeg))
        dialeg.show()
        dialeg.raise_()
        dialeg.activateWindow()
        return dialeg

    def _oblida_estadistiques(self, dialeg: DialegEstadistiques) -> None:
        if self._estadistiques is dialeg:
            self._estadistiques = None

    def _tanca_estadistiques(self) -> None:
        """Les estadístiques són d'un projecte: es tanquen en deixar-lo."""
        if self._estadistiques is not None:
            dialeg, self._estadistiques = self._estadistiques, None
            dialeg.close()

    def ves_a_unitat(self, capitol: Capitol, escena: int | None) -> bool:
        """Des de les estadístiques: obre el capítol (si cal) i hi posa el cursor a l'escena."""
        self.mostra_editor()
        if capitol is not self.element and not self.obre_element(capitol):
            return False
        if escena is not None:
            self._ves_a_escena(escena)
        return True

    def dades_projecte(self) -> bool:
        """Projecte → Dades del projecte: els camps de `projecte.md` i la llista d'estats."""
        if not self._prepara_operacio():
            return False
        valors = self.demana_dades_projecte()
        if valors is None:
            return False
        camps, estats, noms = valors
        if not self._prepara_operacio():  # si mentrestant s'ha escrit al document obert
            return False
        try:
            pla = dp.planifica(self.projecte, estats, noms)
        except ValueError as e:
            self._error_operacio(_("No s'han pogut desar les dades del projecte"), e)
            return False
        if pla.trets:
            llista = "\n".join(
                "• " + ngettext("«{}»: {} lloc", "«{}»: {} llocs", len(us)).format(e, len(us))
                for e, us in pla.trets.items()
            )
            resposta = QMessageBox.question(
                self, _("Estats que es fan servir"),
                _("Aquests estats surten de la llista però encara es fan servir:\n\n{}\n\n"
                  "Els capítols, les fitxes i les escenes els conservaran, i es mostraran com a desconeguts. "
                  "Vols continuar?").format(llista),
            )
            if resposta != QMessageBox.StandardButton.Yes:
                return False
        permis = False
        if pla.fitxers:
            canvis = ", ".join(f"«{a}» → «{n}»" for a, n in pla.noms.items())
            text = ngettext("Es canviarà l'estat ({}) a {} capítol o fitxa.",
                            "Es canviarà l'estat ({}) a {} capítols o fitxes.",
                            len(pla.fitxers)).format(canvis, len(pla.fitxers))
            if pla.tancats:
                text += "\n\n" + ngettext(
                    "N'hi ha {} de bloquejat (tancat: si): {}.", "N'hi ha {} de bloquejats (tancat: si): {}.",
                    len(pla.tancats)).format(len(pla.tancats), ", ".join(f"«{c.titol}»" for c in pla.tancats))
            text += "\n\n" + _("Abans de canviar-los se'n desa una còpia a .versions/. Vols continuar?")
            if QMessageBox.question(self, _("Canvi de nom d'estats"), text) != QMessageBox.StandardButton.Yes:
                return False
            permis = bool(pla.tancats)
        idioma_abans, estats_abans = self.projecte.idioma, self.projecte.estats_per_triar
        try:
            canviats = dp.aplica(self.projecte, camps, estats, noms, permet_tancat=permis)
        except (OSError, ValueError, CapitolTancat, ConflicteExtern, gestio.CalDesar) as e:
            self._error_operacio(_("No s'han pogut desar les dades del projecte"), e)
            self._refresca_arbre()
            return False
        if self.element in canviats:
            self._mostra_text(conserva_posicio=True)
            self.editor.document().setModified(False)
        elif self.projecte.estats_per_triar != estats_abans:
            self.editor.ressaltador.rehighlight()  # els estats que no són a la llista, subratllats
        if self.projecte.idioma != idioma_abans:
            self._diccionaris.clear()
            self.editor.posa_corrector(self._corrector())
        self._refresca_arbre()
        self._actualitza_titol()
        if self.outliner_visible():
            self.outliner.omple(self.projecte)
        self.actualitza_panell()
        return True

    def separa_paragrafs(self) -> bool:
        """Projecte → Separa els paràgrafs: la línia buida de Phileas als capítols d'una línia per paràgraf."""
        if not self._prepara_operacio():
            return False
        pla = paragrafs.planifica(self.projecte)
        if not pla.canvien:
            text = _("Tots els capítols i les fitxes ja separen els paràgrafs amb una línia buida.")
            if pla.tallats:
                text += "\n\n" + self._llista_tallats(pla.tallats)
            self.informa(_("Separa els paràgrafs"), text)
            return False
        if not self.pregunta_separa_paragrafs(pla):
            return False
        if not self._prepara_operacio():
            return False
        try:
            canviats = paragrafs.aplica(self.projecte, permet_tancat=True)
        except (OSError, CapitolTancat, ConflicteExtern, gestio.CalDesar) as e:
            self._error_operacio(_("No s'han pogut separar els paràgrafs"), e)
            self._refresca_arbre()
            return False
        if self.element in canviats:
            self._mostra_text(conserva_posicio=True)
            self.editor.document().setModified(False)
        self._refresca_arbre()
        self.statusBar().showMessage(ngettext(
            "S'han separat els paràgrafs d'{} fitxer (n'hi ha una instantània a .versions/).",
            "S'han separat els paràgrafs de {} fitxers (n'hi ha una instantània a .versions/).",
            len(canviats)).format(len(canviats)), 8000)
        return True

    def informa(self, titol: str, text: str) -> None:
        QMessageBox.information(self, titol, text)

    def _llista_tallats(self, tallats: list) -> str:
        return _("No es toquen els que tallen els paràgrafs en diverses línies (Markdown estricte): {}.").format(
            ", ".join(f"«{e.titol}»" for e in tallats))

    def pregunta_separa_paragrafs(self, pla: paragrafs.Pla) -> bool:
        text = ngettext(
            "{} capítol o fitxa té els paràgrafs en línies seguides, sense una línia buida entremig. "
            "Phileas i Obsidian els llegeixen com un sol paràgraf.",
            "{} capítols o fitxes tenen els paràgrafs en línies seguides, sense una línia buida entremig. "
            "Phileas i Obsidian els llegeixen com un sol paràgraf.",
            len(pla.canvien)).format(len(pla.canvien))
        text += "\n\n" + "\n".join(f"• {e.titol}" for e in pla.canvien[:15])
        if len(pla.canvien) > 15:
            text += "\n" + _("… i {} més").format(len(pla.canvien) - 15)
        if pla.tancats:
            text += "\n\n" + ngettext("N'hi ha {} de bloquejat (tancat: si).", "N'hi ha {} de bloquejats (tancat: si).",
                                        len(pla.tancats)).format(len(pla.tancats))
        if pla.tallats:
            text += "\n\n" + self._llista_tallats(pla.tallats)
        text += "\n\n" + _("A Noto es veuran igual. Abans de canviar-los se'n desa una instantània a .versions/. "
                             "Vols afegir-hi la línia buida?")
        resposta = QMessageBox.question(self, _("Separa els paràgrafs"), text)
        return resposta == QMessageBox.StandardButton.Yes

    def demana_dades_projecte(self) -> tuple[dict[str, str], list[str], dict[str, str]] | None:
        """El diàleg: (camps que canvien, llista d'estats, canvis de nom), o None."""
        dialeg = DialegDadesProjecte(self.projecte, self)
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        return dialeg.camps(), dialeg.estats(), dialeg.noms()

    def _titol_canviat(self, element: Element, titol: str) -> None:
        """Després de canviar un títol al disc: l'editor, el corrector, l'arbre i l'outliner."""
        if element is self.element:
            self._mostra_text(conserva_posicio=True)
            self.editor.document().setModified(False)
        self._paraules_projecte |= corr.paraules_de_noms([titol])
        self._diccionaris.clear()
        self.editor.posa_corrector(self._corrector())
        item = self._items.get(id(element))
        if isinstance(element, Capitol) and item is not None:
            self._omple_capitol(item, element)
        elif item is not None:
            item.setText(0, element.titol)
        self._actualitza_titol()
        if self.outliner_visible():
            self.outliner.omple(self.projecte)

    def mou_capitol(self, capitol: Capitol, posicio: int) -> bool:
        """Arrossegar a l'arbre, o Alt+Maj+↑/↓: el capítol a una altra posició, renumerant (§11)."""
        if not isinstance(capitol, Capitol) or not self._prepara_operacio():
            return False
        try:
            mogut = gestio.mou_capitol(self.projecte, capitol, posicio)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut reordenar"), e)
            self._refresca_arbre()
            return False
        if mogut:
            if self.element is not None and isinstance(self.element, Capitol):
                self._vigila(self.element)  # pot haver canviat de nom
            self._refresca_arbre(capitol)
            self._actualitza_titol()
        return mogut

    # ------------------------------------------------------------ escenes (§27)

    def _focus_canviat(self, _abans, ara) -> None:
        if ara is None or isinstance(ara, (QMenu, QMenuBar)) or not self.isAncestorOf(ara):
            return  # un menú, un diàleg o una altra finestra: no canvia on es treballava
        self._focus_a_l_editor = ara is self.editor or self.editor.isAncestorOf(ara)

    @property
    def _accio_de_l_editor(self) -> bool:
        return self._focus_a_l_editor

    def _escena_seleccionada(self) -> tuple[Capitol, int | None] | None:
        """El capítol i l'escena sobre els quals actuen les operacions d'escena: amb el focus a
        l'editor, l'escena del cursor; si no, la fila de l'outliner o de l'arbre (l'escena és
        None si la fila és el capítol)."""
        if self.projecte is None:
            return None
        if isinstance(self.element, Capitol) and (self.editor.hasFocus() or self._accio_de_l_editor):
            text = self.editor.text_cru()
            return self.element, eo.index_a(eo._estructura(text)[1], de_utf16(text, self.editor.textCursor().position()))
        if self._mana_l_outliner() and (actual := self.outliner.actual()) is not None:
            return actual
        item = self._item_seleccionat()
        element = item.data(0, ROL_ELEMENT) if item is not None else None
        if isinstance(element, Capitol) and element in self.projecte.capitols:
            return element, item.data(0, ROL_ESCENA)
        return None

    def _prepara_escena(self, capitol: Capitol) -> bool:
        """Obre el capítol a l'editor (si cal); no es pot si és tancat."""
        if self._cedit_a_la_barra(capitol):
            return False
        if capitol.tancat:
            self.statusBar().showMessage(_("«{}» és bloquejat (tancat: si): desbloqueja'l abans.").format(capitol.titol), 6000)
            return False
        if capitol is not self.element and not self.obre_element(capitol):
            return False
        return not self.editor.isReadOnly()

    def _aplica_escena(self, capitol: Capitol, resultat: "eo.Resultat") -> None:
        """Posa el text nou a l'editor (un sol pas de desfer) i el cursor on toca."""
        self._substitueix_text(resultat.text)
        text = self.editor.text_cru()
        (pos, _f), = a_utf16(text, [(resultat.cursor, resultat.cursor)])
        cursor = self.editor.textCursor()
        cursor.setPosition(pos)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self._recompta()  # l'arbre i l'outliner, de seguida
        escena = eo.index_a(eo._estructura(text)[1], resultat.cursor)
        if self.outliner_visible():
            self.outliner.omple(self.projecte)
            self.outliner.selecciona(capitol, escena)
        else:
            self._selecciona_a_l_arbre(capitol, escena)

    def _selecciona_a_l_arbre(self, capitol: Capitol, escena: int | None) -> None:
        item = self._items.get(id(capitol))
        if item is None:
            return
        if escena is not None and escena < item.childCount():
            item.setExpanded(True)
            item = item.child(escena)
        self.arbre.blockSignals(True)
        self.arbre.setCurrentItem(item)
        self.arbre.blockSignals(False)

    def demana_titol_escena(self, titol_finestra: str) -> str | None:
        return self.demana_titol(titol_finestra, _("Títol de l'escena:"))

    def _operacio_escena(self, nom: str, fer) -> bool:
        lloc = self._escena_seleccionada()
        if lloc is None:
            self.statusBar().showMessage(_("Obre o selecciona un capítol del manuscrit."), 5000)
            return False
        capitol, escena = lloc
        des_de_l_editor = capitol is self.element and (self.editor.hasFocus() or self._accio_de_l_editor)
        if not self._prepara_escena(capitol):
            return False
        text = self.editor.text_cru()
        if des_de_l_editor:
            pos = de_utf16(text, self.editor.textCursor().position())
        else:
            escenes = eo._estructura(text)[1]
            pos = escenes[escena].inici if escena is not None and escena < len(escenes) else len(text)
        try:
            resultat = fer(text, pos)
            if resultat is None:
                return False
        except eo.NoEsPot as e:
            self.statusBar().showMessage(_("{}: {}.").format(nom, _(str(e))), 6000)
            return False
        self._aplica_escena(capitol, resultat)
        self.editor.setFocus()
        return True

    def escena_nova(self) -> bool:
        """Projecte → Escena nova: després de l'escena del cursor (o de la seleccionada)."""
        if self.pla_visible() and (actual := self.outliner.actual()) is not None:
            return self.nova_peca(*actual)
        def fer(text, pos):
            titol = self.demana_titol_escena(_("Escena nova"))
            return eo.nova(text, pos, titol) if titol is not None else None
        return self._operacio_escena(_("Escena nova"), fer)

    def divideix_escena(self) -> bool:
        """Projecte → Divideix l'escena aquí: una escena nova des del paràgraf del cursor."""
        if not (isinstance(self.element, Capitol) and (self.editor.hasFocus() or self._accio_de_l_editor)):
            self.statusBar().showMessage(_("Posa el cursor a l'editor, al paràgraf on ha de començar l'escena."), 6000)
            return False

        def fer(text, pos):
            eo.divideix(text, pos, "x")  # abans de preguntar: si no es pot, no cal el títol
            titol = self.demana_titol_escena(_("Divideix l'escena"))
            return eo.divideix(text, pos, titol) if titol is not None else None
        return self._operacio_escena(_("Divideix l'escena"), fer)

    def mou_escena(self, capitol: Capitol, escena: int, pas: int) -> bool:
        """Intercanvia l'escena amb la del costat, dins del capítol (com l'esquema de Phileas)."""
        if not self._prepara_escena(capitol):
            return False
        try:
            resultat = eo.mou(self.editor.text_cru(), escena, pas)
        except eo.NoEsPot as e:
            caps = self.projecte.capitols
            vei = caps.index(capitol) + pas if capitol in caps else -1
            if 0 <= escena < len(capitol.escenes) and 0 <= vei < len(caps):
                return self._mou_a_capitol(capitol, escena, caps[vei], al_principi=pas > 0, pregunta=True)
            self.statusBar().showMessage(_("No s'ha mogut: {}.").format(_(str(e))), 5000)
            return False
        self._aplica_escena(capitol, resultat)
        return True

    def mou_capitol_pas(self, pas: int) -> bool:
        """Alt+Maj+↑/↓: l'escena seleccionada (o la del cursor, a l'editor) o, si no, el capítol."""
        if self.pla_visible() and (actual := self.outliner.actual()) is not None:
            return self._mou_peca_pas(*actual, pas)
        if (lloc := self._escena_seleccionada()) is not None and lloc[1] is not None:
            focus_editor = self.editor.hasFocus()
            fet = self.mou_escena(lloc[0], lloc[1], pas)
            if focus_editor:
                self.editor.setFocus()
            return fet
        capitol = self._element_seleccionat()
        if not isinstance(capitol, Capitol) or capitol not in self.projecte.capitols:
            return False
        nova = self.projecte.capitols.index(capitol) + pas
        if nova < 0 or nova >= len(self.projecte.capitols):
            return False
        return self.mou_capitol(capitol, nova)

    # -- entre capítols (§27, segona fase): es desa als fitxers, amb instantània, sense Ctrl+Z

    def _lloc_d_escena(self, nom: str, cal_escena: bool = True) -> tuple[Capitol, int | None] | None:
        lloc = self._escena_seleccionada()
        if lloc is None or (cal_escena and lloc[1] is None):
            self.statusBar().showMessage(
                _("{}: posa el cursor en una escena o selecciona-la.").format(nom) if cal_escena
                else _("Obre o selecciona un capítol del manuscrit."), 6000)
            return None
        return lloc

    def _cap_tancat(self, nom: str, *capitols: Capitol) -> bool:
        for c in capitols:
            if self._cedit_a_la_barra(c):
                return True
            if c.tancat:
                self.statusBar().showMessage(
                    _("{}: «{}» és bloquejat (tancat: si); desbloqueja'l abans.").format(nom, c.titol), 8000)
                return True
        return False

    def demana_capitol(self, titol_finestra: str, capitols: list[Capitol]) -> Capitol | None:
        noms = [c.titol for c in capitols]
        text, ok = QInputDialog.getItem(self, titol_finestra, _("Capítol:"), noms, 0, False)
        return capitols[noms.index(text)] if ok and text in noms else None

    def pregunta_entre_capitols(self, titol_finestra: str, text: str) -> bool:
        return QMessageBox.question(self, titol_finestra, text) == QMessageBox.StandardButton.Yes

    def _avis_tancats(self, pla: "eo.PlaEnllacos") -> str:
        n = len(pla.tancats)
        if not n:
            return ""
        return " " + ngettext(
            "Un capítol bloquejat ({}) té enllaços [[capítol#escena]] que hi porten: no es tocaran.",
            "{} capítols bloquejats tenen enllaços [[capítol#escena]] que hi porten: no es tocaran.", n
        ).format(pla.tancats[0].titol if n == 1 else n)

    @staticmethod
    def _amb_enllacos(missatge: str, pla: "eo.PlaEnllacos") -> str:
        if not pla.reescrits:
            return missatge
        return missatge + " " + ngettext("{} enllaç reescrit.", "{} enllaços reescrits.", pla.reescrits).format(
            pla.reescrits)

    @staticmethod
    def _altres(pla: "eo.PlaEnllacos", *fora) -> list[tuple[Element, str]]:
        """Els textos nous dels elements que només canvien pels enllaços."""
        return [(e, eo._amb_salt(e, t)) for e, t in pla.textos.items() if all(e is not f for f in fora)]

    def _escriu_capitols(self, nom: str, textos: list[tuple[Element, str]]) -> bool:
        """Desa els textos nous, en aquest ordre (el destí abans que l'origen: si falla a mig
        camí, una escena queda repetida, no perduda). Cada fitxer, amb la seva instantània (P4)."""
        for c, text in textos:
            abans = c.document
            c.document = Document.de_text(text)
            try:
                c.desa()
            except (OSError, ConflicteExtern) as e:
                c.document = abans
                QMessageBox.warning(self, nom, f"{c.relatiu}: {e}")
                return False
            if c is self.element:
                self._mostra_text(conserva_posicio=True)  # que l'editor no hi torni a desar el d'abans
        self.projecte.invalida_index()
        self._cau_aparicions.clear()
        return True

    def _despres_entre_capitols(self, capitol: Capitol, escena: int | None, missatge: str) -> None:
        """Mostra el resultat: el capítol obert a l'escena, l'arbre i l'outliner al dia."""
        if capitol is self.element:
            self._mostra_text()
        else:
            self.obre_element(capitol)
        self._refresca_arbre(selecciona=capitol)
        self._recompte_manuscrit()
        self._recompta()
        if escena is not None:
            self._ves_a_escena(escena)
        if self.outliner_visible():
            self.outliner.omple(self.projecte)
            self.outliner.selecciona(capitol, escena)
        else:
            self._selecciona_a_l_arbre(capitol, escena)
        self.statusBar().showMessage(missatge, 8000)

    def _mou_a_capitol(self, origen: Capitol, escena: int, desti: Capitol, al_principi: bool = False,
                       pregunta: bool = False) -> bool:
        nom = _("Mou l'escena")
        if self._cap_tancat(nom, origen, desti) or not self._prepara_operacio():
            return False
        titol = origen.escenes[escena].titol
        text = eo._text(origen)
        pla = eo.planifica_enllacos(self.projecte, eo.Trasllat(origen, desti, {eo.normalitza(titol)}),
                                    {origen: eo.rangs_d_escenes(text, escena, escena + 1)})
        avis = self._avis_tancats(pla)
        if (pregunta or avis) and not self.pregunta_entre_capitols(
                nom, (_("L'escena «{}» passarà al principi de «{}».") if al_principi
                     else _("L'escena «{}» passarà al final de «{}».")).format(titol, desti.titol) + avis):
            return False
        o = eo.amb_text(origen, pla.textos.get(origen, text))
        d = eo.amb_text(desti, pla.textos.get(desti, eo._text(desti)))
        try:
            textos = eo.mou_a_capitol(o, escena, d, al_principi)
        except eo.NoEsPot as e:
            self.statusBar().showMessage(_("{}: {}.").format(nom, _(str(e))), 6000)
            return False
        if not self._escriu_capitols(nom, [(desti, textos[d]), (origen, textos[o])]
                                     + self._altres(pla, origen, desti)):
            return False
        index = 0 if al_principi else len(desti.escenes) - 1
        self._despres_entre_capitols(desti, index, self._amb_enllacos(
            _("«{}» és ara a «{}».").format(titol, desti.titol), pla))
        return True

    def mou_escena_a_capitol(self) -> bool:
        """Projecte → Mou l'escena a un altre capítol: al final del que es tria."""
        nom = _("Mou l'escena")
        if (lloc := self._lloc_d_escena(nom)) is None:
            return False
        origen, escena = lloc
        altres = [c for c in self.projecte.capitols if c is not origen]
        if not altres:
            self.statusBar().showMessage(_("{}: no hi ha cap altre capítol.").format(nom), 6000)
            return False
        if self._cap_tancat(nom, origen):
            return False
        desti = self.demana_capitol(nom, altres)
        if desti is None:
            return False
        return self._mou_a_capitol(origen, escena, desti)

    def divideix_capitol(self) -> bool:
        """Projecte → Divideix el capítol en aquesta escena: d'aquí al final, un capítol nou."""
        nom = _("Divideix el capítol")
        if (lloc := self._lloc_d_escena(nom)) is None:
            return False
        capitol, escena = lloc
        if self._cap_tancat(nom, capitol) or not self._prepara_operacio():
            return False
        try:
            eo.divideix_capitol(capitol, escena, "x", "x")  # abans de preguntar el títol
        except eo.NoEsPot as e:
            self.statusBar().showMessage(_("{}: {}.").format(nom, _(str(e))), 6000)
            return False
        titols = [e.titol for e in capitol.escenes[escena:]]
        titol = self.demana_titol(nom, _("Títol del capítol nou, que comença a «{}»:").format(titols[0]), titols[0])
        if titol is None:
            return False
        moguts = {eo.normalitza(t) for t in titols}
        text = eo._text(capitol)
        rangs = {capitol: eo.rangs_d_escenes(text, escena)}
        # El text del capítol nou, amb els enllaços de les escenes que hi van; el de la resta,
        # quan ja existeix (el títol podria portar a un altre document).
        pla = eo.planifica_enllacos(self.projecte, eo.Trasllat(capitol, eo.NouCapitol(titol), moguts), rangs)
        avis = self._avis_tancats(pla)
        if avis and not self.pregunta_entre_capitols(nom, avis.strip()):
            return False
        reescrit = eo.amb_text(capitol, pla.textos.get(capitol, text))
        textos: dict[str, str] = {}

        def text_de(id_: str) -> str:
            _vell, textos["nou"] = eo.divideix_capitol(reescrit, escena, titol, id_)
            return textos["nou"]
        try:
            nou = gestio.nou_capitol(self.projecte, titol, self.projecte.capitols.index(capitol) + 1,
                                     text_de=text_de)
        except (OSError, ValueError) as e:
            self._error_operacio(nom, e)
            return False
        pla = eo.planifica_enllacos(self.projecte, eo.Trasllat(capitol, nou, moguts), rangs)
        vell, _nou = eo.divideix_capitol(eo.amb_text(capitol, pla.textos.get(capitol, text)), escena, titol, "x")
        if not self._escriu_capitols(nom, [(capitol, vell)] + self._altres(pla, capitol, nou)):
            return False
        self._despres_entre_capitols(nou, None, self._amb_enllacos(_("Capítol nou: «{}».").format(nou.titol), pla))
        return True

    def uneix_capitol(self) -> bool:
        """Projecte → Uneix amb el capítol següent: les seves escenes, al final d'aquest; el
        fitxer, a la paperera."""
        nom = _("Uneix els capítols")
        if (lloc := self._lloc_d_escena(nom, cal_escena=False)) is None:
            return False
        capitol = lloc[0]
        caps = self.projecte.capitols
        if caps.index(capitol) + 1 >= len(caps):
            self.statusBar().showMessage(_("{}: és l'últim capítol.").format(nom), 6000)
            return False
        seguent = caps[caps.index(capitol) + 1]
        if self._cap_tancat(nom, capitol, seguent) or not self._prepara_operacio():
            return False
        text_s = eo._text(seguent)
        preambul = eo._preambul(Document.de_text(text_s)).strip()
        trasllat = eo.Trasllat(seguent, capitol, None, " ".join(seguent.titol.split()) if preambul else None)
        pla = eo.planifica_enllacos(self.projecte, trasllat, {seguent: [(0, len(text_s))]})
        if not self.pregunta_entre_capitols(nom, _(
                "Les escenes de «{}» passaran al final de «{}», i el seu fitxer ({}) anirà a "
                ".paperera/.").format(seguent.titol, capitol.titol, seguent.relatiu) + self._avis_tancats(pla)):
            return False
        if seguent is self.element and not self.obre_element(capitol):
            return False
        try:
            text = eo.uneix(eo.amb_text(capitol, pla.textos.get(capitol, eo._text(capitol))),
                            eo.amb_text(seguent, pla.textos.get(seguent, text_s)))
        except eo.NoEsPot as e:
            self.statusBar().showMessage(_("{}: {}.").format(nom, _(str(e))), 6000)
            return False
        primera = len(capitol.escenes)
        if not self._escriu_capitols(nom, [(capitol, text)] + self._altres(pla, capitol, seguent)):
            return False
        if seguent is self.consulta.element:
            self.consulta.buida()
        try:
            gestio.retira(self.projecte, seguent)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut moure a la paperera"), e)
        self._despres_entre_capitols(capitol, primera, self._amb_enllacos(
            _("«{}» s'ha unit a «{}».").format(seguent.titol, capitol.titol), pla))
        return True

    def retira_element(self) -> bool:
        """Mou el capítol o la fitxa seleccionats a .paperera/ (P4). Un fitxer del vault va a la
        paperera que diu Obsidian; si n'hi ha diversos de triats, tots."""
        if not self.outliner_visible() and (entrades := self.arbre.seleccionades_vault()):
            return self.retira_diverses_del_vault(entrades)
        if (entrada := self._entrada_vault(self._item_seleccionat())) is not None and not self.outliner_visible():
            return self.retira_del_vault(entrada)
        element = self._element_seleccionat()
        if element is None or isinstance(element, CopiaEnConflicte):
            if isinstance(element, CopiaEnConflicte) and element is self.element:
                return self.retira_conflicte()
            return False
        if self._avisa_cedit(element.cami) or not self._prepara_operacio():
            return False
        avis = _(" Està bloquejat (tancat: si).") if isinstance(element, Capitol) and element.tancat else ""
        resposta = QMessageBox.question(
            self, _("Mou a la paperera"),
            _("Es mourà «{}» ({}) a .paperera/. No s'esborra: s'hi pot recuperar.{}").format(
                element.titol, element.relatiu, avis
            ),
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return False
        llista = self.projecte.capitols if isinstance(element, Capitol) else self.projecte.grups.get(element.grup, [])
        on = next((i for i, e in enumerate(llista) if e is element), None)
        try:
            desti = gestio.retira(self.projecte, element, permet_tancat=True)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut moure a la paperera"), e)
            return False
        obert = element is self.element
        if element is self.consulta.element:
            self.consulta.buida()
            if self.a_consulta.isChecked():
                self.a_consulta.trigger()
        # L'arbre es queda al grup: al següent, a l'anterior o, si s'ha quedat buit, al grup mateix.
        vei = llista[min(on, len(llista) - 1)] if llista and on is not None else None
        focus_a_l_arbre = self.focusWidget() is self.arbre
        if obert:
            self.element = None
            self._t_recuperacio.stop()
            self.recuperacio.esborra(self.projecte.arrel, element.relatiu)
        self._refresca_arbre(vei)
        self._recompte_manuscrit()
        self._documents_canviats()
        if obert:
            seguent = vei or (self.projecte.capitols or self.projecte.fitxes or [None])[0]
            if seguent is not None:
                self.obre_element(seguent)
            else:
                self.editor.posa_text("")
                self.l_paraules.clear()
                self.b_idioma.hide()
                self._actualitza_titol()
        if vei is None and (grup := self._item_del_grup(element)) is not None:
            self.arbre.setCurrentItem(grup)
        if focus_a_l_arbre:
            self.arbre.setFocus()
        self.statusBar().showMessage(
            _("{} s'ha mogut a {}.").format(element.relatiu, desti.relative_to(self.projecte.arrel).as_posix()), 8000
        )
        return True

    def _item_del_grup(self, element: Element) -> QTreeWidgetItem | None:
        """La fila de l'arbre del grup d'un element (el manuscrit, si és un capítol)."""
        if isinstance(element, Capitol):
            return self.arbre.manuscrit()
        return next((g for i in range(self.arbre.topLevelItemCount())
                     if (g := self.arbre.topLevelItem(i)).data(0, ROL_GRUP) == element.grup), None)

    def _recompte_manuscrit(self) -> None:
        manuscrit = self.arbre.manuscrit()
        if manuscrit is not None:
            manuscrit.setText(1, str(self.projecte.paraules))

    def _cursor_al_final(self) -> None:
        cursor = self.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    # ------------------------------------------------------------ plantilles

    def grups_amb_plantilla(self) -> list[str]:
        """El manuscrit, els grups de fàbrica i els del projecte, en l'ordre de l'arbre."""
        grups = list(dict.fromkeys([*gestio.GRUPS_DE_FABRICA, *self.projecte.grups]))
        return [MANUSCRIT, *sorted(grups, key=clau_de_grup)]

    @staticmethod
    def nom_plantilla(grup: str) -> str:
        return _("Capítol") if grup == MANUSCRIT else nom_visible(gestio.singular(grup))

    def _omple_menu_plantilles(self) -> None:
        self.m_plantilles.clear()
        if self.projecte is None:
            return
        for grup in self.grups_amb_plantilla():
            a = self.m_plantilles.addAction(self.nom_plantilla(grup), lambda g=grup: self.edita_plantilla(g))
            cami = gestio.cami_plantilla(self.projecte, grup)
            relatiu = cami.relative_to(self.projecte.arrel).as_posix()
            if cami.is_file():
                a.setToolTip(relatiu)
            elif gestio.plantilla_de_fabrica(grup) is not None:
                a.setToolTip(_("{}: encara és la de Noto; en editar-la, es copia al projecte").format(relatiu))
            else:
                a.setToolTip(_("{}: encara no n'hi ha; en editar-la, se'n crea una").format(relatiu))
        self.m_plantilles.setToolTipsVisible(True)

    def edita_plantilla(self, grup: str) -> Fitxa | None:
        """Obre a l'editor la plantilla del grup (`plantilles/…`). Si el projecte no en té,
        primer s'hi copia la de Noto: a partir d'aquí, és la que es fa servir (també Fàbula)."""
        if not self._prepara_operacio():
            return None
        try:
            cami = gestio.prepara_plantilla(self.projecte, grup)
            if self.element is not None and self.element.cami == cami:
                return self.element
            plantilla = Fitxa.llegeix(cami, self.projecte.arrel, PLANTILLES)
        except (OSError, UnicodeDecodeError) as e:
            self._error_operacio(_("No s'ha pogut obrir la plantilla"), e)
            return None
        if not self.obre_element(plantilla):
            return None
        self.arbre.setCurrentItem(None)
        self.statusBar().showMessage(
            _("Plantilla de {}: {{titol}} i {{data}} es canvien pel títol i la data de cada fitxer nou.")
            .format(self.nom_plantilla(grup).lower()), 8000)
        return plantilla

    def _menu_arbre(self, posicio) -> None:
        self._menu_arbre_obert = True  # les accions, sobre la fila de l'arbre i no la de l'outliner
        try:
            executa(self.menu_arbre(), posicio)
        finally:
            self._menu_arbre_obert = False

    def _mana_l_outliner(self) -> bool:
        """Si les accions van sobre la fila de l'outliner: es veu, i no venen del menú de l'arbre."""
        return self.outliner_visible() and not self._menu_arbre_obert

    def menu_arbre(self) -> QMenu:
        """El menú contextual de l'element seleccionat a l'arbre (a part, per a les proves).
        Va per conceptes, separats: obrir, consultar, crear, canviar, treure'n una còpia, el
        sistema, retirar i, als grups, la vista."""
        menu = QMenu(self)
        if entrades := self.arbre.seleccionades_vault():  # diverses files del vault: moure-les o retirar-les
            self._menu_vault_diverses(menu, entrades)
            return menu
        item = self._item_seleccionat()
        if (entrada := self._entrada_vault(item)) is not None or (
            item is not None and item.parent() is None and item.data(0, ROL_GRUP) == VAULT_GRUP
        ):
            self._menu_vault(menu, entrada)
            return menu
        # La fila on s'ha fet clic i prou: un grup no té element, encara que n'hi hagi un d'obert.
        element = item.data(0, ROL_ELEMENT) if item is not None else self.element
        escena = item.data(0, ROL_ESCENA) if item is not None else None
        grup = item.data(0, ROL_GRUP) if item is not None and item.parent() is None else None
        grup = MANUSCRIT if grup == GRUP_MANUSCRIT else grup
        en_conflicte = isinstance(element, CopiaEnConflicte)
        # Obrir
        if element is not None:
            menu.addAction(self._icona_veure(), _("&Veure"), self._consulta_seleccionat)
            if self.nota_d_origen(element) is not None:
                menu.addAction(self._icona_veure(), _("Veure la nota de la &recerca"),
                               lambda: self.veu_origen(element))
            if element is self.element:  # el document obert: com la creu de la barra del document
                self._accio_al_menu(menu, self.a_tanca_document, "tanca")
        # Consultar
        if element is not None and not en_conflicte:
            self._separa(menu)
            if isinstance(element, Fitxa) and not self._mode_recerca:
                menu.addAction(self._icona_menu("lateral_aparicions"), _("On &surt al manuscrit…"),
                               lambda: self.mostra_aparicions(element))
            menu.addAction(self._icona_menu("mencions"), _("Me&ncions…"), lambda: self.mostra_mencions(element))
            menu.addAction(self._icona_menu("historic"), _("Obre l'&històric de versions…"),
                           lambda: self.mostra_versions(element))
        # Crear
        self._separa(menu)
        self._accio_al_menu(menu, self.accions["nou_capitol"], "nou_capitol")
        if isinstance(element, Capitol) and element in (self.projecte.capitols if self.projecte else []):
            menu.addAction(self.accions["escena_nova"])
        self._accio_al_menu(menu, self.accions["nova_fitxa"], "nova_fitxa")
        if grup and self.projecte is not None:
            menu.addAction(_("Edita la plantilla ({})…").format(self.nom_plantilla(grup).lower()),
                           lambda: self.edita_plantilla(grup))
        # Canviar: d'una escena, només el lloc (el títol i la paperera serien del capítol sencer)
        editable = element is not None and not element.nomes_lectura
        if editable and (escena is None or isinstance(element, Capitol)):
            self._separa(menu)
            if escena is None:
                self._accio_al_menu(menu, self.accions["canvia_titol"], "llapis")
            if isinstance(element, Capitol):
                menu.addAction(self.accions["mou_amunt"])
                menu.addAction(self.accions["mou_avall"])
            if escena is None and self._te_candau(element) and not self.a_la_pi(element):  # tancar és dels documents; això, bloquejar
                menu.addAction(self._icona_menu("candau"), self._text_candau(element),
                               lambda: self.commuta_candau(element))
        # Treure'n una còpia: el document de la fila, no l'obert; el Manuscrit, compilar-lo
        if grup == MANUSCRIT:
            self._separa(menu)
            menu.addAction(self.a_compila)
        elif element is not None and not en_conflicte:
            self._separa(menu)
            menu.addAction(self._icona_menu("exporta"), _("E&xporta el document…"),
                           lambda: self.exporta_document(element))
            self._menu_pi(menu, element.cami, element)
        # Sistema
        if (carpeta := self._carpeta_del_projecte(element, grup)) is not None:
            # El document seleccionat o, des d'un grup, la seva carpeta.
            lloc = element.cami if element is not None and element.cami.exists() else carpeta
            md = element.cami if element is not None and element.cami.suffix.lower() == ".md" else None
            self._menu_sistema(menu, lloc, carpeta, md, self.projecte.arrel, _("Des de la carpeta del &projecte"))
        # Retirar
        if editable and escena is None:
            self._separa(menu)
            menu.addAction(self.accions["retira"])
        elif en_conflicte:
            self._separa(menu)
            self._accio_al_menu(menu, self.a_retira_conflicte, "retira")
        # Vista: és de tot l'arbre, i només surt als grups
        if item is None or item.parent() is None:
            self._separa(menu)
            menu.addAction(self.accions["plega_tot"])
            menu.addAction(self.accions["desplega_tot"])
        return menu

    @staticmethod
    def _separa(menu: QMenu) -> None:
        """Comença un grup del menú: un separador, si ja hi ha res."""
        if (accions := menu.actions()) and not accions[-1].isSeparator():
            menu.addSeparator()

    @staticmethod
    def _icona_menu(nom: str) -> QIcon:
        """Una icona per a un menú, del color del text del tema."""
        return icones.icona(nom, QApplication.palette().color(QPalette.ColorRole.WindowText))

    def _accio_al_menu(self, menu: QMenu, accio: QAction, icona: str) -> QAction:
        """Una acció de la finestra, amb icona només en aquest menú: als de la barra de menús, les
        de la barra d'eines hi van sense."""
        drecera = accio.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        a = menu.addAction(self._icona_menu(icona), accio.text() + (f"\t{drecera}" if drecera else ""), accio.trigger)
        a.setEnabled(accio.isEnabled())
        a.setVisible(accio.isVisible())  # el mode recerca
        return a

    def _menu_sistema(self, menu: QMenu, lloc: Path, carpeta: Path, md: Path | None, arrel: Path, text: str) -> None:
        """El grup del sistema: el gestor de fitxers a `lloc`, el terminal a `carpeta` i, si és un
        `.md`, copiar-ne el camí (`arrel` i `text`, com a `_menu_copia_cami`)."""
        self._separa(menu)
        menu.addAction(self._icona_menu("carpeta_oberta"), _("Mostra al &gestor de fitxers"),
                       lambda: self.mostra_al_gestor(lloc))
        menu.addAction(self._icona_menu("terminal"), _("Obre un &terminal aquí"), lambda: self.obre_terminal(carpeta))
        if md is not None:
            self._menu_copia_cami(menu, md, arrel, text)

    def _carpeta_del_projecte(self, element: Element | None, grup: str | None) -> Path | None:
        """On s'obre el terminal des de l'arbre del projecte: la carpeta del document, la del
        grup o, si no, la del projecte."""
        if self.projecte is None:
            return None
        if element is not None and element.cami.parent.is_dir():
            return element.cami.parent
        if grup and (self.projecte.arrel / grup).is_dir():
            return self.projecte.arrel / grup
        return self.projecte.arrel if self.projecte.arrel.is_dir() else None

    def _menu_vault_diverses(self, menu: QMenu, entrades: list["vlt.Entrada"]) -> None:
        """El botó dret amb diverses entrades del vault triades: no és el menú de sempre, només
        moure-les o copiar-les juntes, o retirar-les (§19)."""
        menu.addAction(self._icona_menu("mou_a"), _("&Mou a…"), lambda: self.mou_seleccio_vault(entrades))
        menu.addAction(self._icona_menu("copia_a"), _("Cop&ia a…"), lambda: self.copia_seleccio_vault(entrades))
        menu.addAction(self._icona_menu("carpeta_nova"), _("Crea una &subcarpeta amb els elements…"),
                       lambda: self.subcarpeta_amb(entrades))
        menu.addSeparator()
        menu.addAction(self.accions["retira"].icon(), _("Mou a la pape&rera…"),
                       lambda: self.retira_diverses_del_vault(entrades))

    def demana_carpeta_vault(self, entrades: list["vlt.Entrada"], copia: bool = False) -> Path | None:
        """La carpeta del vault on es mouen (*Mou a…*) o es copien (*Copia a…*) `entrades`, o None si es cancel·la."""
        n = len(entrades)
        que = f"«{entrades[0].cami.name}»" if n == 1 else ngettext("{} element", "{} elements", n).format(n)
        dialeg = DialegCarpetaVault(self.vault, que, [e.cami for e in entrades if e.carpeta], self, una=n == 1,
                                    copia=copia)
        pares = {e.cami.parent for e in entrades}
        dialeg.tria(pares.pop() if len(pares) == 1 else self.vault)
        return dialeg.carpeta() if executa(dialeg) == QDialog.DialogCode.Accepted else None

    def mou_seleccio_vault(self, entrades: list["vlt.Entrada"]) -> bool:
        """Botó dret → Mou a…, amb una entrada del vault o diverses de triades (§19). Una sola
        es mou com arrossegant-la (`mou_al_vault`)."""
        if self.vault is None or not self.vault.is_dir() or not entrades:
            return False
        carpeta = self.demana_carpeta_vault(entrades)
        if carpeta is None:
            return False
        if len(entrades) > 1:
            return self.mou_diverses_al_vault(entrades, carpeta)
        if entrades[0].cami.parent == carpeta:
            self.statusBar().showMessage(_("Ja és a {}.").format(self._nom_de_carpeta_vault(carpeta)), 6000)
            return False
        return self.mou_al_vault(entrades[0], carpeta)

    def copia_seleccio_vault(self, entrades: list["vlt.Entrada"]) -> list[Path]:
        """Botó dret → Copia a…, amb una entrada del vault o diverses de triades (§19): les còpies
        queden seleccionades i no s'obren. El document obert, si es copia, es desa abans (o es
        pregunta), perquè la còpia sigui el que es veu. Torna les còpies."""
        if self.vault is None or not self.vault.is_dir() or not entrades:
            return []
        carpeta = self.demana_carpeta_vault(entrades, copia=True)
        if carpeta is None:
            return []
        if self.element is not None and any(self.element.cami.is_relative_to(e.cami) for e in entrades) \
                and not self.deixa_document():
            return []
        return self.copia_al_vault([e.cami for e in entrades], carpeta, dins=True)

    def demana_nom_subcarpeta(self, carpeta: Path) -> str | None:
        return self.demana_titol(_("Subcarpeta amb els elements"), _("Nom de la carpeta nova (a {}):").format(
            self._nom_de_carpeta_vault(carpeta)))

    def subcarpeta_amb(self, entrades: list["vlt.Entrada"]) -> Path | None:
        """Botó dret → Crea una subcarpeta amb els elements…: una carpeta nova a la carpeta que
        els conté tots (la més endins) i, a dins, les entrades triades (§19). Si no s'hi mou
        res, la carpeta, buida, es treu."""
        if self.vault is None or not self.vault.is_dir():
            return None
        camins = vlt.sense_inclosos([e.cami for e in entrades])
        carpeta = vlt.carpeta_comuna(self.vault, camins)
        nom = self.demana_nom_subcarpeta(carpeta)
        if nom is None or not nom.strip():
            return None
        try:
            nova = vlt.crea_carpeta(self.vault, carpeta, nom)
        except vlt.JaHiEs as e:
            QMessageBox.warning(self, _("Carpeta nova"), _("Ja hi ha «{}».").format(
                e.cami.relative_to(self.vault).as_posix()))
            return None
        except vlt.NoEsPotMoure:
            QMessageBox.warning(self, _("Carpeta nova"), _(
                "«{}» no pot ser el nom d'una carpeta: no pot començar ni acabar amb un punt ni portar "
                "cap d'aquests caràcters: {}").format(nom.strip(), " ".join(sorted(vlt.NO_VALEN_AL_NOM - {"/"}))))
            return None
        except OSError as e:
            QMessageBox.warning(self, _("No s'ha pogut crear la carpeta"), str(e))
            return None
        self._reomple_carpeta_vault(carpeta)
        if self.mou_diverses_al_vault(entrades, nova):
            return nova
        # No s'hi ha mogut res: la carpeta (i les de sobre que s'hagin creat amb `a/b`) se'n va.
        buida = nova
        while buida != carpeta and buida.is_dir() and not any(buida.iterdir()):
            try:
                buida.rmdir()
            except OSError:
                break
            buida = buida.parent
        self._reomple_carpeta_vault(carpeta)
        return None

    def pregunta_mou_diverses_amb_enllacos(self, n: int, afectats: list) -> bool | None:
        """Com `pregunta_mou_amb_enllacos`, abans de moure `n` entrades juntes."""
        return self._pregunta_enllacos(
            _("Mou"), ngettext("Si es mou {} element, aquests enllaços portaran a un altre lloc o enlloc.",
                               "Si es mouen {} elements, aquests enllaços portaran a un altre lloc o enlloc.",
                               n).format(n),
            _("Mou i &actualitza els enllaços"), _("Mou &sense actualitzar-los"), afectats)

    def avisa_no_s_ha_copiat(self, text: str) -> None:
        QMessageBox.warning(self, _("No s'ha pogut copiar"), text)

    def copia_al_vault(self, camins: list[Path], carpeta: Path, dins: bool = False) -> list[Path]:
        """Fitxers i carpetes deixats a l'arbre des del gestor de fitxers: se'n fa una còpia a
        `carpeta` (§19). Els originals no es toquen i no se sobreescriu res. Amb `dins`, els
        originals són del mateix vault (*Copia a…*). Torna les còpies."""
        if self.vault is None or not self.vault.is_dir():
            return []
        if not camins:  # l'arrossegament en portava, però no s'ha pogut saber quins
            self.avisa_no_s_ha_copiat(_("No s'ha pogut saber quins fitxers s'han arrossegat."))
            return []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            copia = (vlt.copia_dins if dins else vlt.copia_de_fora)(self.vault, camins, carpeta)
        except vlt.NoEsPotMoure as e:
            copia = vlt.CopiaDeFora(errors=[(carpeta, str(e))])
        finally:
            QApplication.restoreOverrideCursor()
        nous = [d for _o, d in copia.fets]
        obre_filtre = False
        if nous:
            if self._index_vault is not None:
                self._index_vault.invalida()
            # Si l'arbre no l'hagués de mostrar, semblaria que la còpia ha fallat.
            obre_filtre = not dins and not self.prefs.tots_els_fitxers and copia.formats_desconeguts
            if obre_filtre:
                self._canvia_preferencia("tots_els_fitxers", True)
            self.actualitza_arbre_vault()
            items = [i for d in nous if (i := self._item_del_vault(d)) is not None]
            if items:
                self.arbre.setCurrentItem(items[0])
                for item in items[1:]:
                    item.setSelected(True)
                self.arbre.scrollToItem(items[0])
        missatges = []
        if nous:
            missatges.append(ngettext("S'ha copiat {} element a {}.", "S'han copiat {} elements a {}.", len(nous)).format(
                len(nous), self._nom_de_carpeta_vault(carpeta)))
        if canviats := copia.canviats_de_nom:
            missatges.append(_("Ja hi havia el mateix nom: {}.").format(
                ", ".join(f"{o.name} → {d.name}" for o, d in canviats)))
        if obre_filtre:
            missatges.append(_("L'arbre ara mostra tots els fitxers del vault (es canvia a Visualitza)."))
        if amagats := copia.amagats:
            missatges.append(_("No surten a l'arbre, perquè són fitxers amagats: {}.").format(
                ", ".join(d.name for d in amagats)))
        if copia.ja_hi_son:
            missatges.append(_("Ja són al vault i no s'han copiat: {}.").format(
                ", ".join(o.name for o in copia.ja_hi_son)))
        if missatges:
            self.statusBar().showMessage(" ".join(missatges), 12000)
        if copia.errors:
            self.avisa_no_s_ha_copiat("\n".join(f"{o}: {motiu}" for o, motiu in copia.errors))
        return nous

    def mou_diverses_al_vault(self, entrades: list["vlt.Entrada"], carpeta: Path) -> bool:
        """Diverses entrades del vault a `carpeta`, juntes (arrossegant-les o *Mou a…*, §19):
        com `mou_al_vault`, però amb una sola pregunta pels enllaços, calculats com si es
        moguessin totes alhora. Les que ja hi són no es mouen. Si una no es pot moure, les
        d'abans queden mogudes, els enllaços no es toquen i es diu."""
        if self.vault is None or not self.vault.is_dir() or self._avisa_cedit(*(e.cami for e in entrades)):
            return False
        try:
            trasllats = vlt.trasllats(self.vault, [e.cami for e in entrades], carpeta)
        except vlt.JaHiEs as e:
            self.avisa_no_es_pot_moure(_("A {} ja hi ha «{}».").format(self._nom_de_carpeta_vault(carpeta), e.cami.name))
            return False
        except vlt.NoEsPotMoure as e:
            self.avisa_no_es_pot_moure(str(e))
            return False
        if not trasllats:
            self.statusBar().showMessage(_("Ja són a {}.").format(self._nom_de_carpeta_vault(carpeta)), 6000)
            return False
        obert_text = self.editor.text_cru() if isinstance(self.element, vlt.NotaVault) else None
        afectats = vlt.enllacos_afectats_diversos(self.vault, self._textos_del_vault(obert_text, plantilles=True), trasllats,
                                                  vlt.format_enllacos(self.vault))
        actualitza = False
        if afectats:
            if vlt.actualitza_sempre(self.vault) and all(e.nou is not None for e in afectats):
                actualitza = True
            else:
                actualitza = self.pregunta_mou_diverses_amb_enllacos(len(trasllats), afectats)
                if actualitza is None:
                    return False
        dins = lambda c, v: c == v or c.is_relative_to(v)  # noqa: E731
        if self.element is not None and any(dins(self.element.cami, v) for v, _d in trasllats) \
                and not self.deixa_document():
            return False
        desplegades = self._carpetes_desplegades_vault()
        trets = [t for v, _d in trasllats for t in self._deixa_de_vigilar(v)]
        try:
            vlt.mou_diversos(trasllats)
            moguts, error = trasllats, None
        except vlt.MouEnPart as e:
            moguts, error = e.moguts, e
        self._torna_a_vigilar(trets)  # el que no s'ha mogut (el mogut, el vigila `_segueix_al_vault`)
        for vell, nou in moguts:
            self._segueix_al_vault(vell, nou)

        def trasllada(c: Path) -> Path:
            for vell, nou in moguts:
                if dins(c, vell):
                    return nou / c.relative_to(vell)
            return c

        # Si s'ha aturat a mig camí, els enllaços calculats per a tots no valen: no es toquen.
        notes, enllacos, fallades = (self._reescriu_enllacos(afectats, trasllada) if actualitza and error is None
                                     else (0, 0, []))
        origens = self._segueix_origens(moguts)
        for pare in dict.fromkeys(v.parent for v, _d in moguts):
            self._reomple_carpeta_vault(pare)
        self._reomple_carpeta_vault(carpeta)
        cadena = [carpeta, *(p for p in carpeta.parents if p.is_relative_to(self.vault))]
        self._desplega_carpetes_vault([trasllada(c) for c in desplegades] + cadena)
        # La selecció es queda en el que s'ha mogut, on s'ha deixat (§19).
        items = [i for _v, nou in moguts if (i := self._item_del_vault(nou)) is not None]
        if items:
            self.arbre.setCurrentItem(items[0])
            for item in items[1:]:
                item.setSelected(True)
            self.arbre.scrollToItem(items[0])
        n = len(moguts)
        missatge = ngettext("S'ha mogut {} element a {}.", "S'han mogut {} elements a {}.", n).format(
            n, self._nom_de_carpeta_vault(carpeta))
        if notes:
            missatge += " " + (_("S'ha actualitzat 1 enllaç.") if enllacos == 1 else
                               _("S'han actualitzat {} enllaços de 1 nota.").format(enllacos) if notes == 1 else
                               _("S'han actualitzat {} enllaços de {} notes.").format(enllacos, notes))
        elif afectats and moguts:
            missatge += " " + _("Els enllaços no s'han actualitzat.")
        self.statusBar().showMessage(missatge + origens, 10000)
        if error is not None:
            relatiu = error.cami.relative_to(self.vault).as_posix()
            self.avisa_no_es_pot_moure(
                ngettext("{}: {}. Abans s'havia mogut {} element; els enllaços no s'han actualitzat.",
                         "{}: {}. Abans s'havien mogut {} elements; els enllaços no s'han actualitzat.",
                         n).format(relatiu, error.error, n) if n else f"{relatiu}: {error.error}")
        if fallades:
            QMessageBox.warning(self, _("Enllaços sense actualitzar"), "\n".join(fallades))
        return bool(moguts)

    def _menu_vault(self, menu: QMenu, entrada: "vlt.Entrada | None") -> None:
        """El menú d'una entrada del vault o, sense, de l'arrel (Recerca): els mateixos grups, i
        en el mateix ordre, que el del projecte (`menu_arbre`)."""
        te_vault = self.vault is not None and self.vault.is_dir()
        arrel = entrada is None or entrada.cami == self.vault
        nota = entrada is not None and not entrada.carpeta and entrada.tipus == vlt.NOTA
        # Obrir
        if nota:
            menu.addAction(_("Obre a l'&editor"), lambda: self._obre_del_vault(entrada, activat=True))
            menu.addAction(self._icona_veure(), _("&Veure"), lambda: self._consulta_del_vault(entrada))
            if self.projecte is not None:
                # Les fitxes (o els capítols) que s'han fet amb aquesta nota (§22).
                for e in portar.portades(self.projecte, entrada.cami.relative_to(self.vault).as_posix()):
                    menu.addAction(_("Obre «{}», del projecte").format(e.titol.replace("&", "&&")),
                                   lambda e=e: self._obre_portada(e))
            if isinstance(self.element, vlt.NotaVault) and self.element.cami == entrada.cami:
                self._accio_al_menu(menu, self.a_tanca_document, "tanca")
        elif entrada is not None and not entrada.carpeta:
            if entrada.tipus in (vlt.IMATGE, vlt.EPUB, vlt.HTML) or (entrada.tipus == vlt.PDF and pdf_disponible()):
                menu.addAction(self._icona_veure(), _("&Veure"), lambda: self._consulta_del_vault(entrada))
            if entrada.tipus != vlt.ALTRE or not vlt.es_executable(entrada.cami):
                menu.addAction(self._icona_menu("obre_fora"), _("&Obre amb el programa del sistema"),
                               lambda: self.obre_fora(entrada.cami))
        # Consultar
        if nota:
            self._separa(menu)
            if self.projecte is not None:
                menu.addAction(self._icona_menu("mencions"), _("Me&ncions…"),
                               lambda: self.mostra_mencions(entrada.cami))
            menu.addAction(self._icona_menu("historic"), _("Obre l'&històric de versions…"),
                           lambda: self._versions_del_vault(entrada))
        # Crear
        if te_vault:
            self._separa(menu)
            on = self.vault if entrada is None else entrada.cami if entrada.carpeta else entrada.cami.parent
            menu.addAction(self._icona_menu("nota_nova"), _("&Nota nova…"), lambda: self.nova_nota_vault(on))
            self._menu_plantilles_vault(menu, on)
            menu.addAction(self._icona_menu("carpeta_nova"), _("&Carpeta nova…"), lambda: self.nova_carpeta_vault(on))
        # Canviar
        if te_vault and not arrel:
            self._separa(menu)
            drecera = self.accions["canvia_titol"].shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            menu.addAction(self._icona_menu("llapis"), _("Canvia el &nom…") + (f"\t{drecera}" if drecera else ""),
                           lambda: self.canvia_nom_al_vault(entrada))
            menu.addAction(self._icona_menu("mou_a"), _("&Mou a…"), lambda: self.mou_seleccio_vault([entrada]))
            menu.addAction(self._icona_menu("copia_a"), _("Cop&ia a…"),
                           lambda: self.copia_seleccio_vault([entrada]))
            if entrada.carpeta and self.projecte is not None:
                es_ara = entrada.cami == self.carpeta_plantilles_vault()
                a = menu.addAction(_("Carpeta de p&lantilles"), lambda: self.posa_carpeta_plantilles(
                    None if es_ara else entrada.cami))
                a.setCheckable(True)
                a.setChecked(es_ara)
        # Treure'n una còpia
        if nota:
            self._separa(menu)
            if te_vault and self.projecte is not None and not self._mode_recerca:
                menu.addAction(self._icona_menu("porta"), _("&Porta al projecte…"),
                               lambda: self.porta_al_projecte(entrada))
            menu.addAction(self._icona_menu("exporta"), _("E&xporta el document…"),
                           lambda: self._exporta_del_vault(entrada))
            self._menu_pi(menu, entrada.cami, None)
        # Sistema
        if entrada is not None:
            carpeta = entrada.cami if entrada.carpeta else entrada.cami.parent
        else:
            carpeta = self.vault if te_vault else self._carpeta_del_projecte(None, VAULT_GRUP)
        if carpeta is not None:
            self._menu_sistema(menu, entrada.cami if entrada is not None else carpeta, carpeta,
                               entrada.cami if nota else None, self.vault, _("Des de la carpeta del &vault"))
        # Retirar
        if not arrel:
            self._separa(menu)
            menu.addAction(self.accions["retira"].icon(), _("Mou a la pape&rera…"),
                           lambda: self.retira_del_vault(entrada))
            if entrada.carpeta:  # la vista, a partir d'aquesta carpeta
                self._separa(menu)
                menu.addAction(_("Pleg&a-ho des d'aquí"), lambda: self.plega_carpeta_vault(entrada.cami, True))
                menu.addAction(_("&Desplega-ho des d'aquí"), lambda: self.plega_carpeta_vault(entrada.cami, False))
            return
        # Només a l'arrel: el vault del projecte i la vista, que és de tot l'arbre
        self._separa(menu)
        menu.addAction(self.accions["vault_recerca"])
        menu.addAction(self.accions["nou_vault"])
        if self.vault is not None:
            menu.addAction(self.accions["treu_vault"])
        self._separa(menu)
        if te_vault:
            menu.addAction(self.a_tots_els_fitxers)
        menu.addAction(self.accions["plega_tot"])
        menu.addAction(self.accions["desplega_tot"])

    def _menu_pi(self, menu: QMenu, cami: Path, element: Element | None) -> None:
        """El submenú *Pi (mode esclau)* d'un document (§29): enviar-lo, si no n'hi ha cap de cedit, i
        recuperar-lo o cancel·lar-ne la cessió, si el cedit és ell. Sense `element`, és una nota del vault."""
        cedit = self._pi_cami == cami
        submenu = menu.addMenu(self._icona_menu("envia_pi"), _("Pi (mode esclau)"))

        def envia() -> None:
            e = element or self.nota_del_vault(cami)
            if e is not None:
                self.envia_a_la_pi(e)

        a = submenu.addAction(self.a_envia_pi.text(), envia)
        a.setEnabled(self._pi_cami is None and (element is None or not self._es_bloquejat(element)))
        a = submenu.addAction(self.a_recupera_pi.text(), self.recupera_de_la_pi)
        a.setEnabled(cedit and self._pi_pendent is None)
        a = submenu.addAction(self.a_cancella_pi.text(), self.cancella_cessio)
        a.setEnabled(cedit)

    def _menu_copia_cami(self, menu: QMenu, cami: Path, arrel: Path, text: str) -> None:
        """El submenú *Copia el camí* d'un `.md`: relatiu a `arrel` (amb `/`; `text` és el nom de
        l'entrada) o sencer, com l'escriu el sistema."""
        submenu = menu.addMenu(self._icona_menu("copia"), _("C&opia el camí"))
        submenu.addAction(text, lambda: self.copia_cami(vlt.relatiu_o_cami(arrel, cami)))
        submenu.addAction(_("Des de l'arrel del &sistema"), lambda: self.copia_cami(str(cami.absolute())))

    def copia_cami(self, cami: str) -> None:
        QApplication.clipboard().setText(cami)
        self.statusBar().showMessage(_("S'ha copiat el camí: {}").format(cami), 6000)

    def mostra_al_gestor(self, cami: Path) -> bool:
        """Botó dret → Mostra al gestor de fitxers: el gestor de fitxers de l'escriptori a la
        carpeta de `cami`, amb `cami` seleccionat si ho sap fer (les proves el substitueixen)."""
        if not cami.exists():
            QMessageBox.warning(self, _("No s'ha pogut obrir el gestor de fitxers"),
                                _("{} ja no hi és.").format(cami))
            return False
        if gestor_fitxers.mostra(cami):
            return True
        QMessageBox.warning(self, _("No s'ha pogut obrir el gestor de fitxers"),
                            _("El sistema no té cap programa per obrir {}.").format(cami.parent))
        return False

    def obre_terminal(self, carpeta: Path) -> bool:
        """Botó dret → Obre un terminal aquí: el terminal de l'escriptori, a `carpeta` (les
        proves el substitueixen)."""
        if not carpeta.is_dir():
            QMessageBox.warning(self, _("No s'ha pogut obrir el terminal"), _("{} ja no hi és.").format(carpeta))
            return False
        if terminal.obre(carpeta):
            return True
        if terminal.a_flatpak() and not terminal.flatpak_pot_sortir():
            text = _("Aquest paquet de Noto (Flatpak) no té permís per obrir programes de l'ordinador. "
                     "Es pot donar amb:\n\nflatpak override --user --talk-name=org.freedesktop.Flatpak {}"
                     ).format(APP_ID)
        else:
            text = _("No s'ha trobat cap terminal per obrir {}.").format(carpeta)
        QMessageBox.warning(self, _("No s'ha pogut obrir el terminal"), text)
        return False

    def _omple_capitol(
        self, item: QTreeWidgetItem, c: Capitol, recompte: tuple[int, list[int]] | None = None
    ) -> None:
        total, per_escena = recompte or c.recompte()
        item.setText(0, c.titol + (" 🔒" if c.tancat else ""))
        item.setText(1, str(total))
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
        consell = c.relatiu + (f"\n{_('estat')}: {c.estat}" if c.estat else "")
        item.setToolTip(0, consell)
        self._posa_cedit(item, c.cami)
        expandit = item.isExpanded()
        buida_item(item)
        for i, (e, n) in enumerate(zip(c.escenes, per_escena)):
            fill = QTreeWidgetItem(item, [e.titol, str(n)])
            ArbreProjecte.marca_fix(fill)
            fill.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
            fill.setData(0, ROL_ELEMENT, c)
            fill.setData(0, ROL_ESCENA, i)
        item.setExpanded(expandit)

    def ves_a_arbre(self) -> None:
        """Ctrl+1: el focus a l'arbre (i, si era amagat, es mostra), per navegar-hi amb les fletxes."""
        if not self.a_arbre.isChecked():
            self.a_arbre.trigger()
        if self.a_concentracio.isChecked():
            self.a_concentracio.trigger()
        self.esquerra.setCurrentWidget(self.arbre)
        if self.arbre.currentItem() is None and self.element is not None:
            item = self._items.get(id(self.element))
            if item is not None:
                self.arbre.setCurrentItem(item)
        self.arbre.setFocus()

    # ------------------------------------------------------------ ruta del document (barra i consulta)

    def ruta(self, element) -> tuple[list[tuple[str, object]], object]:
        """On és `element` a l'arbre, per a la ruta de la barra del document i del panell de
        consulta: els segments d'abans del títol (text, destí) i el destí del títol. Un destí
        és `("grup", nom)`, `("vault", camí)` o `("element", element)`; `ves_a_ruta` hi va."""
        if element is None or self.projecte is None or getattr(element, "grup", None) == PLANTILLES:
            return [], None
        cami = getattr(element, "cami", None)
        if self.vault is not None and isinstance(element, (vlt.NotaVault, FitxerConsultat)) \
                and cami is not None and cami.is_relative_to(self.vault):
            ancestres, carpeta = [(nom_visible(VAULT_GRUP), ("vault", self.vault))], self.vault
            for part in cami.relative_to(self.vault).parts[:-1]:
                carpeta = carpeta / part
                ancestres.append((part, ("vault", carpeta)))
            return ancestres, ("vault", cami)
        if isinstance(element, Capitol) and element.grup == MANUSCRIT:
            return [(_("Manuscrit"), ("grup", GRUP_MANUSCRIT))], ("element", element)
        if isinstance(element, Fitxa) and element.grup in self.projecte.grups:
            return [(nom_visible(element.grup), ("grup", element.grup))], ("element", element)
        return [], None

    def _ruta_consulta(self) -> None:
        ancestres, desti = self.ruta(self.consulta.element)
        self.consulta.titol.posa_ancestres(ancestres, desti)

    def ves_a_ruta(self, desti) -> None:
        """Un clic a un segment de la ruta: l'arbre es mostra amb aquell grup, carpeta o
        document seleccionat (i el grup o la carpeta, desplegats), i el focus hi va."""
        tipus, que = desti
        item = None
        if tipus == "grup":
            item = next((self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())
                         if self.arbre.topLevelItem(i).data(0, ROL_GRUP) == que), None)
        elif tipus == "vault":
            if que == self.vault:
                item = next((self.arbre.topLevelItem(i) for i in range(self.arbre.topLevelItemCount())
                             if self.arbre.topLevelItem(i).data(0, ROL_GRUP) == VAULT_GRUP), None)
            else:
                item = self._item_del_vault(que)
        elif tipus == "element":
            item = self._items.get(id(que))
        if item is None:
            return
        if not self.a_arbre.isChecked():
            self.a_arbre.trigger()
        self.esquerra.setCurrentWidget(self.arbre)
        entrada = self._entrada_vault(item)
        if tipus == "grup" or (entrada is not None and entrada.carpeta):
            item.setExpanded(True)
        self.arbre.setCurrentItem(item)
        self.arbre.scrollToItem(item)
        self.arbre.setFocus()

    def obre_seleccionat(self) -> bool:
        """Obre el capítol, l'escena o la fitxa seleccionats a l'arbre, sense treure-hi el focus.
        Amb l'outliner visible, un capítol o una escena s'hi seleccionen en lloc d'obrir-se."""
        self._t_navega.stop()
        item = self.arbre.currentItem()
        if (entrada := self._entrada_vault(item)) is not None:
            return entrada.tipus == vlt.NOTA and self._obre_del_vault(entrada, activat=False)
        element = item.data(0, ROL_ELEMENT) if item is not None else None
        if element is None:
            return False
        escena = item.data(0, ROL_ESCENA)
        if self.outliner_visible() and isinstance(element, Capitol):
            return self.outliner.selecciona(element, escena)
        if self.taula_visible():
            self.mostra_taula(False)
        if element is not self.element and not self.obre_element(element):
            return False
        if escena is not None:
            self._ves_a_escena(escena)
            # En obrir el capítol, les escenes de l'arbre s'han refet: es torna a seleccionar la mateixa.
            pare = self._items.get(id(element))
            if pare is not None and escena < pare.childCount():
                self.arbre.setCurrentItem(pare.child(escena))
        return True

    def _item_activat(self, item: QTreeWidgetItem, activat: bool = False) -> None:
        """Un clic obre el document i el focus es queda a l'arbre, perquè ↑ ↓ continuïn per
        l'arbre; activar-lo (doble clic o Retorn) hi entra a escriure. Un clic amb Ctrl o Maj
        només tria files (al vault, diverses), no obre res."""
        if not activat and self.arbre.clic_per_triar():
            return
        if (entrada := self._entrada_vault(item)) is not None:
            if self._obre_del_vault(entrada, activat) and entrada.tipus == vlt.NOTA and activat:
                self.editor.setFocus()
            return
        element = item.data(0, ROL_ELEMENT)
        if element is None:
            return
        if self.outliner_visible():
            if isinstance(element, Capitol):
                self.outliner.selecciona(element, item.data(0, ROL_ESCENA))
                return
        escena = item.data(0, ROL_ESCENA)  # ara: en obrir el capítol, la fila de l'escena s'elimina
        self.mostra_editor()
        if element is not self.element and not self.obre_element(element):
            return
        if escena is not None:
            self._ves_a_escena(escena)
            # En obrir el capítol, les escenes de l'arbre es refan: es torna a seleccionar la mateixa.
            pare = self._items.get(id(element))
            if pare is not None and escena < pare.childCount():
                self.arbre.setCurrentItem(pare.child(escena))
        if activat:
            self.editor.setFocus()

    def _ves_a_escena(self, index: int) -> None:
        text = self.editor.text_cru()
        doc = Document.de_text(text)
        escenes = analitza(doc.cos).escenes
        if index >= len(escenes):
            return
        pos = doc.desplacament + escenes[index].inici
        (pos, _fi), = a_utf16(text, [(pos, pos)])
        cursor = self.editor.textCursor()
        cursor.setPosition(pos)
        self.editor.setTextCursor(cursor)
        self.editor.mostra_cursor_a_dalt()

    # ------------------------------------------------------------ document

    def obre_element(self, element: Element) -> bool:
        un_altre = element is not self.element
        d_on = (self.element, self.editor.textCursor().position()) if un_altre and self.element else None
        if un_altre:
            if not self.deixa_document():
                return False
        elif not self._cal_preguntar() and not self.desa():  # el mateix: sense autodesat, es queda com és
            return False
        if not element.modificat and element.ha_canviat_al_disc():
            try:
                element.recarrega()
            except (OSError, UnicodeDecodeError) as e:
                QMessageBox.warning(self, _("No s'ha pogut obrir"), f"{element.relatiu}: {e}")
                return False
        self.element = element
        if un_altre and self.taula_visible():
            self.mostra_taula(False)
        self._ajusta_centre()
        self._permet_tancat = False
        self._avisat_conflicte = False
        self._vigila(element)
        self._busca_conflictes_nous(element)
        self.editor.ressaltador.corrector = self._corrector()  # abans del text: un sol ressaltat
        self._mostra_text()
        if un_altre:
            self._restaura_posicio()
        item = self._items.get(id(element))
        if item is None and isinstance(element, vlt.NotaVault):
            item = self._item_del_vault(element.cami)
        if item is not None and self.arbre.currentItem() is not item and (
            self.arbre.currentItem() is None or self.arbre.currentItem().data(0, ROL_ELEMENT) is not element
        ):  # una escena del mateix capítol ja és seleccionada: es deixa
            self.arbre.setCurrentItem(item)
            self.arbre.scrollToItem(item)
        self._recompta()
        self._actualitza_titol()
        self.actualitza_panell()
        if self._mencions_visibles() and not self._obrint_mencio:
            self._t_mencions.start()
        if self._esquema_visible():
            self._refes_esquema()
        if d_on is not None and not self._per_historial:
            self._enrere.append(d_on)
            del self._enrere[:-MAX_HISTORIAL]
            self._endavant.clear()
            self._actualitza_historial()
        return True

    # ------------------------------------------------------------ enllaços i historial (§19)

    def destinacio(self, desti: str, origen: Element | None) -> "Element | Path | None":
        """On porta `[[desti]]` escrit a `origen`: un element del projecte o un fitxer del vault.

        Des del projecte, primer el projecte (§6) i després el vault; des d'una nota del vault,
        al revés, i dins del vault com a Obsidian."""
        return self._destinacio(desti, origen.cami if isinstance(origen, vlt.NotaVault) else None)

    def _destinacio(self, desti: str, nota_vault: Path | None, refresca: bool = True) -> "Element | Path | None":
        """`destinacio`, amb `nota_vault`, el camí de la nota del vault on és l'enllaç (o None,
        si és del projecte). Sense `refresca`, un enllaç que no es troba al vault no en fa
        tornar a llegir la llista de fitxers (per resoldre'n molts de cop)."""
        if not desti.strip():
            return None
        del_vault = nota_vault is not None

        def al_projecte():
            return self.projecte.resol(desti) if self.projecte is not None else None

        def al_vault():
            if self.vault is None or not self.vault.is_dir():
                return None
            if self._index_vault is None:
                self._index_vault = vlt.Index(self.vault)
            if not refresca:
                trobat = self._index_vault._resol(desti, nota_vault)
                return None if trobat is None else self._index_vault.arrel / trobat
            return self._index_vault.resol(desti, nota_vault)

        if not del_vault and "/" in desti and (trobat := al_projecte()) is not None:
            # El projecte només mira el nom: un camí sencer del vault (`[[Persones/Anna]]`) hi porta,
            # encara que hi hagi una fitxa que es digui igual, si no és el camí de la fitxa.
            escrit = desti.strip().casefold().removesuffix(".md")
            if trobat.relatiu.casefold().removesuffix(".md") != escrit and self.vault is not None \
                    and self.vault.is_dir() and self._index_de(self.vault).al_cami(desti) is not None:
                return self.vault / self._index_de(self.vault).al_cami(desti)
            return trobat
        for busca in ((al_vault, al_projecte) if del_vault else (al_projecte, al_vault)):
            if (trobat := busca()) is not None:
                return trobat
        return None

    # -- desplaçar junts l'editor i el panell

    def _sincronia_activa(self) -> bool:
        """Amb el mateix document (un .md, no un PDF ni una imatge) a l'editor i al panell,
        tots dos a la vista, i l'opció marcada."""
        e = self.consulta.element
        return (self.a_sincronia.isChecked() and isinstance(e, Element) and e is self.element
                and not self.consulta.isHidden() and self._editor_al_centre())

    def _sincronitza(self, des_de_l_editor: bool, vista=None, ara: bool = False) -> None:
        """Una de les dues vistes s'ha desplaçat: l'altra la segueix. Des del panell, només si
        l'ha desplaçat l'usuari (hi té el ratolí o el teclat), no si s'ha refrescat sol."""
        if self._sincronitzant or not self._sincronia_activa():
            return
        panell = self.consulta._vista_de_text()
        if not des_de_l_editor and (vista is not panell or not (panell.underMouse() or panell.hasFocus())):
            return
        if des_de_l_editor and not ara and not self._sincronia.al_dia(self.editor.document()):
            self._t_sincronia.start()  # s'està escrivint: quan s'aturi
            return
        self._sincronitzant = True
        try:
            if des_de_l_editor:
                self._sincronia.segueix(self.editor, panell)
            else:
                self._sincronia.segueix(panell, self.editor)
        finally:
            self._sincronitzant = False

    def _alinea_consulta(self) -> None:
        """El panell, on és l'editor (en posar-hi el document, canviar el mode o tornar a
        marcar l'opció), quan Qt ja l'ha maquetat."""
        if hasattr(self, "_sincronia"):  # amb la taula al centre, l'editor no es veu: res a seguir
            QTimer.singleShot(0, lambda: self.taula_visible() or self._sincronitza(True))

    def _commuta_sincronia(self, actiu: bool) -> None:
        config().setValue("finestra/consulta_sincronitzada", actiu)
        self._consell_sincronia(actiu)
        if actiu:
            self._alinea_consulta()

    def _consell_sincronia(self, actiu: bool) -> None:
        self.a_sincronia.setToolTip(
            _("L'editor i el panell es desplacen junts. Clic: desplaça'ls per separat.") if actiu
            else _("L'editor i el panell es desplacen per separat. Clic: desplaça'ls junts.")
        )

    def _consell_lectura(self, actiu: bool) -> None:
        """El botó del mode del panell de consulta diu què es veu i què fa el clic (la icona
        també ho mostra: la pàgina formatada o el Markdown del fitxer)."""
        self.a_lectura_panell.setToolTip(
            _("Es veu el document formatat. Clic: mostra el text del fitxer.") if actiu
            else _("Es veu el text del fitxer (Markdown). Clic: mostra'l formatat.")
        )

    def _consell_imatges(self, actiu: bool) -> None:
        self.a_mostra_imatges.setToolTip(
            _("Es mostren les imatges ![[…]] i ![](…) sota la línia, també les de la xarxa. "
              "Clic: amaga-les.") if actiu
            else _("Les imatges ![[…]] i ![](…) no es mostren, i no es llegeix res de la xarxa. "
                   "Clic: mostra-les.")
        )

    # -- suggeriments de valors als camps de la capçalera (§6 quater)

    def suggeriments_valor(self, clau: str, tipus: str) -> tuple[list, bool] | None:
        """Els valors que té el camp `clau` a les altres notes del vault, i si és tancat. Només
        per a una nota del vault. None mentre els textos es preparen: no es fa esperar qui escriu.
        En un document del projecte, només l'`estat`: els de la llista del projecte."""
        if not isinstance(self.element, vlt.NotaVault):
            if clau == "estat" and self.projecte is not None and self.element is not None:
                return vals.d_estats(self.projecte.estats_per_triar), True
            return [], False
        if not self._avanca_preparacio(0):
            return None
        obert = self.element.cami
        textos = self._textos_del_vault(None, VIGENCIA_VAULT)
        return vals.proposa((self._preparats.de(c, t).camps for c, t in textos if c != obert), clau, tipus)

    def _estat_desconegut(self, estat: str) -> bool:
        """Si l'estat del capítol obert (o d'una escena) no és a la llista: l'editor el subratlla."""
        return isinstance(self.element, Capitol) and self.projecte is not None \
            and not self.projecte.estat_conegut(estat)

    def mostra_suggeriments(self) -> None:
        """Ctrl+Espai: els valors del camp on és el cursor o, dins d'un `[[`, els enllaços; en una
        tasca, els seus camps."""
        self.mostra_editor()
        self.editor.setFocus()
        if not self.editor.mostra_suggeriments():
            self.statusBar().showMessage(_("No hi ha res per suggerir aquí."), 4000)

    # -- suggeriments d'enllaços en escriure `[[` (§6 ter)

    def suggeriments_enllac(self, mode: str = sg.NOTA, nota: str = "") -> tuple[list, list]:
        """D'on es tria en escriure `[[`: els capítols i les fitxes del projecte (pel títol i
        pels àlies) i els fitxers del vault, menys el document obert; i les claus dels que
        s'han obert darrerament, primer els de la mateixa banda que el document. Amb `mode`
        `SECCIO` o `BLOC`, els títols o els blocs amb `^id` del document `nota` (buit: el
        mateix), en l'ordre del text."""
        if mode != sg.NOTA:
            return self._seccions_per_enllac(mode, nota), []
        actual = self.element
        candidats: list[sg.Suggeriment] = []
        recents_p: list[tuple] = []
        recents_v: list[tuple] = []
        if self.projecte is not None:
            for e in self.projecte.elements():
                if e is actual:
                    continue
                clau, detall = ("p", e.relatiu), nom_visible(e.grup)
                candidats.append(sg.suggeriment(e.titol, detall, clau))
                candidats.extend(sg.suggeriment(a, detall, clau, alies_de=e.titol)
                                 for a in dict.fromkeys(e.alies) if a.strip() and a != e.titol)
            recents_p = [("p", r) for r in self.posicions.recents(self.projecte.arrel)]
        if self.vault is not None and self.vault.is_dir():
            obert = actual.cami if isinstance(actual, vlt.NotaVault) else None
            plantilles = self.carpeta_plantilles_vault()
            for r in self._index_de(self.vault).camins():
                if obert is not None and self.vault / r == obert:
                    continue
                if plantilles is not None and pv.es_dins(self.vault / r, plantilles):
                    continue  # §19 bis
                carpeta, nom = posixpath.split(r)
                if vlt.tipus_de(nom) == vlt.NOTA:
                    nom = nom[:-3]
                candidats.append(sg.suggeriment(nom, carpeta or _("Recerca"), ("v", r)))
            recents_v = [("v", r) for r in self.posicions.recents(self.vault)]
        del_vault = isinstance(actual, vlt.NotaVault)
        return candidats, (recents_v + recents_p if del_vault else recents_p + recents_v)

    def _seccions_per_enllac(self, mode: str, nota: str) -> list:
        """Els títols (`SECCIO`) o els blocs amb `^id` (`BLOC`) del document on porta `nota`
        escrit al document obert (o d'aquest, si és buit), com a suggeriments."""
        text = self._text_per_enllac(nota)
        if text is None:
            return []
        if mode == sg.SECCIO:
            return [sg.suggeriment(t, "", ("s", p), valor=seccions.per_enllac(t), nivell=n)
                    for p, n, t in seccions.titols(text) if seccions.per_enllac(t)]
        return [sg.suggeriment(paragraf or f"^{id_}", f"^{id_}", ("b", p), valor=id_,
                               cerca=f"{id_} {paragraf}")
                for p, id_, paragraf in seccions.blocs(text)]

    def _text_per_enllac(self, nota: str) -> str | None:
        """El text del document on porta `[[nota]]` escrit al document obert (el de l'editor si
        és aquest o `nota` és buit; si no, el del projecte o del disc), o None."""
        actual = self.element
        if actual is None or isinstance(actual, FitxerConsultat):
            return None
        if not nota.strip():
            return self.editor.text_cru()
        nota_vault = actual.cami if isinstance(actual, vlt.NotaVault) else None
        desti = self._destinacio(nota, nota_vault, refresca=False)
        if desti is None:
            return None
        cami = desti.cami if isinstance(desti, Element) else Path(desti)
        if cami == actual.cami:
            return self.editor.text_cru()
        if isinstance(desti, Element):
            return desti.document.text()
        if vlt.tipus_de(cami) != vlt.NOTA:
            return None
        try:
            return cami.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    def enllac_suggerit(self, s: "sg.Suggeriment", nomes_desti: bool = False) -> str | None:
        """El que s'escriu entre `[[` i `]]` en triar `s`: el nom més curt que, escrit al
        document obert, hi porta (com un Ctrl+clic); d'un àlies, l'àlies si hi porta i si no
        `destí|àlies`. Amb `nomes_desti`, sense `|àlies` (darrere ja hi ha `|` o `#`)."""
        origen = self.element
        nota = origen.cami if isinstance(origen, vlt.NotaVault) else None
        tipus, relatiu = s.clau
        if tipus == "p":
            if self.projecte is None:
                return None
            objectiu = next((e for e in self.projecte.elements() if e.relatiu == relatiu), None)
            if objectiu is None:
                return None
            noms = [s.nom] if s.alies_de else []
            noms += [objectiu.titol, objectiu.cami.stem]
        else:
            if self.vault is None:
                return None
            objectiu = self.vault / relatiu
            noms = []
            if nota is not None and nota.is_relative_to(self.vault):
                propi = vlt.enllac_a(self._index_de(self.vault), nota, objectiu)
                if propi:
                    noms.append(propi[2:-2])
            sense_md = relatiu[:-3] if vlt.tipus_de(relatiu) == vlt.NOTA else relatiu
            noms += [posixpath.basename(sense_md), sense_md, relatiu]

        def porta(nom: str) -> bool:
            trobat = self._destinacio(nom, nota, refresca=False)
            return trobat is objectiu if tipus == "p" else trobat == objectiu

        desti = next((n for n in dict.fromkeys(noms) if n and porta(n)), None)
        if desti is None:
            return None
        if s.alies_de and desti != s.nom and not nomes_desti:
            return f"{desti}|{s.nom}"
        return desti

    def imatge_de(self, desti: str, origen) -> Path | None:
        """El fitxer d'imatge on porta `![[desti]]` escrit a `origen` (§6 bis), o None."""
        if origen is None or isinstance(origen, FitxerConsultat):
            return None
        trobat = self.destinacio(desti, origen)
        return trobat if isinstance(trobat, Path) and vlt.tipus_de(trobat) == vlt.IMATGE else None

    def imatge_markdown_de(self, desti: str, origen):
        """La imatge on porta `![text](desti)` escrit a `origen` (§6 bis): el fitxer (relatiu al
        document o, si no hi és, a l'arrel del vault o del projecte) o, d'una adreça `http:` o
        `https:`, la imatge llegida de la xarxa, només amb les imatges visibles (P11). None si
        no n'hi ha, o si encara no ha arribat (es demana, i `_pinta_arribades` la pintarà)."""
        if origen is None or isinstance(origen, FitxerConsultat):
            return None
        if nucli_imatges.es_de_la_xarxa(desti):
            return self.imatges_xarxa.imatge(desti.strip()) if self.prefs.mostra_imatges else None
        relatiu = nucli_imatges.cami_local(desti)
        if not relatiu or "://" in relatiu or relatiu.startswith("data:"):
            return None
        arrels = [origen.cami.parent, getattr(origen, "arrel", None),
                  self.projecte.arrel if self.projecte is not None else None]
        for arrel in arrels:
            if arrel is None:
                continue
            cami = Path(arrel) / relatiu
            if vlt.tipus_de(cami) == vlt.IMATGE and cami.is_file():
                return cami
        return None

    def _pinta_arribades(self) -> None:
        arribades, self._arribades = self._arribades, set()
        for url in arribades:
            self.editor.imatge_arribada(url)
            self.consulta.imatge_arribada(url)

    def segueix_enllac(self, enllac=None, origen: Element | None = None, consulta: bool = False,
                       des_del_panell: bool = False) -> bool:
        """Com `_segueix_enllac`; si el panell de consulta ha canviat de document o de lloc,
        Enrere al panell hi torna."""
        abans = self.consulta.on_soc()
        fet = self._segueix_enllac(enllac, origen, consulta, des_del_panell)
        if fet and abans is not None and not abans.mateix(self.consulta.on_soc()):
            self.consulta.apunta(abans)
        return fet

    def consulta_enrere(self) -> bool:
        """El document (i el lloc) del panell d'on s'ha seguit l'últim enllaç."""
        return self._navega_consulta(self.consulta.enrere, self.consulta.endavant)

    def consulta_endavant(self) -> bool:
        """Desfà l'últim Enrere del panell."""
        return self._navega_consulta(self.consulta.endavant, self.consulta.enrere)

    def _navega_consulta(self, de: list, cap_a: list) -> bool:
        try:
            while de:
                lloc = de.pop()
                if not lloc.element.cami.exists():  # retirat o esborrat des d'aleshores
                    continue
                actual = self.consulta.on_soc()
                if isinstance(lloc.element, FitxerConsultat):
                    posat = self.consulta_fitxer(lloc.element.cami)
                else:
                    posat = self.consulta_element(lloc.element)
                if not posat:
                    continue
                self.consulta.ves_al_lloc(lloc)
                if actual is not None:
                    cap_a.append(actual)
                self.consulta.dona_focus()
                return True
            self.statusBar().showMessage(_("No hi ha on anar al panell de consulta."), 3000)
            return False
        finally:
            self._actualitza_historial_consulta()

    def _actualitza_historial_consulta(self) -> None:
        """Enrere i Endavant del panell, actius si hi ha on anar. Els botons de la capçalera
        només hi són quan hi ha historial: abans, el panell no s'eixampla."""
        if "consulta_enrere" in self.accions:
            self.accions["consulta_enrere"].setEnabled(bool(self.consulta.enrere))
            self.accions["consulta_endavant"].setEnabled(bool(self.consulta.endavant))
            hi_ha = bool(self.consulta.enrere or self.consulta.endavant)
            for id_ in ("consulta_enrere", "consulta_endavant"):
                if (boto := self.consulta.botons.get(id_)) is not None:
                    boto.setVisible(hi_ha)

    def _segueix_enllac(self, enllac=None, origen: Element | None = None, consulta: bool = False,
                        des_del_panell: bool = False) -> bool:
        """Ctrl+clic o Alt+Retorn: obre on porta l'enllaç, a la secció o al bloc si en diu un.
        Una nota o un capítol, a l'editor (Alt+← hi torna) o, amb `consulta` (Ctrl+Maj+clic), al
        panell de consulta; un PDF o una imatge, al panell de consulta (amb la preferència; si no,
        com un document, amb el programa del sistema). Si no
        es troba, s'ofereix crear la nota. `des_del_panell`: l'enllaç és al panell de consulta."""
        if enllac is None:
            enllac = self.editor.enllac_al_cursor()
            if enllac is None:
                self.statusBar().showMessage(_("El cursor no és en cap enllaç [[…]]."), 4000)
                return False
        origen = origen or self.element
        if not enllac.desti:  # [[#secció]]: al mateix document, on es veu
            if not enllac.seccio or origen is None:
                return False
            if des_del_panell or (consulta and origen is self.consulta.element):
                return self._ves_a_seccio(self.consulta.editor, enllac.seccio)
            if consulta:
                return self.consulta_element(origen) and self._ves_a_seccio(self.consulta.editor, enllac.seccio)
            d_on = (self.element, self.editor.textCursor().position())
            if not self._ves_a_seccio(self.editor, enllac.seccio):
                return False
            self._enrere.append(d_on)  # Alt+← torna d'on s'ha saltat
            del self._enrere[:-MAX_HISTORIAL]
            self._endavant.clear()
            self._actualitza_historial()
            return True
        desti = self.destinacio(enllac.desti, origen)
        if desti is None:
            desti = self.crea_nota_enllacada(enllac.desti, origen)
            if desti is None:
                return False
        if isinstance(desti, Path):
            if vlt.tipus_de(desti) != vlt.NOTA:  # `#page=N&text=…`: la pàgina d'un PDF i el text (§19)
                return self._obre_fitxer(desti, enl.pagina(enllac.seccio),
                                         enllac.seccio if vlt.tipus_de(desti) in (vlt.EPUB, vlt.HTML) else None,
                                         cita.llegeix_ancora(enllac.seccio))
            desti = self.nota_del_vault(desti)
            if desti is None:
                return False
        if consulta:
            if not self.consulta_element(desti):
                return False
            if enllac.seccio:
                self._ves_a_seccio(self.consulta.editor, enllac.seccio)
            return True
        self.mostra_editor()
        if desti is not self.element and not self.obre_element(desti):
            return False
        if enllac.seccio:
            self._ves_a_seccio(self.editor, enllac.seccio)
        self.editor.setFocus()
        return True

    def _ves_a_seccio(self, editor: Editor, seccio: str) -> bool:
        """Posa el cursor de l'editor (o del panell de consulta) a la secció o al bloc, a dalt."""
        if editor is self.consulta.editor and self.consulta.en_lectura():
            if self.consulta.lectura.ves_a_seccio(seccio):
                return True
            que = _("el bloc") if seccio.startswith("^") else _("la secció")
            self.statusBar().showMessage(_("No es troba {} «{}» a la lectura.").format(que, seccio), 5000)
            return False
        text = editor.text_cru()
        posicio = seccions.posicio(text, seccio)
        if posicio is None:
            que = _("el bloc") if seccio.startswith("^") else _("la secció")
            self.statusBar().showMessage(_("No es troba {} «{}».").format(que, seccio), 5000)
            return False
        (posicio, _fi), = a_utf16(text, [(posicio, posicio)])
        cursor = editor.textCursor()
        cursor.setPosition(posicio)
        editor.setTextCursor(cursor)
        editor.mostra_cursor_a_dalt()
        return True

    # Caràcters que no pot tenir el nom d'un fitxer (a Windows) ni, per tant, una nota nova.
    _NO_VALEN_AL_NOM = set('*"\\<>:|?')

    def _parts_del_nom(self, nom: str) -> list[str] | None:
        """Els trams d'un nom de nota (`carpeta/nota`), o None (i ho diu) si no pot ser un fitxer."""
        parts = nom.replace("\\", "/").strip().strip("/").split("/")
        if any(not p.strip() or p.startswith(".") or self._NO_VALEN_AL_NOM & set(p) for p in parts):
            self.statusBar().showMessage(_("«{}» no pot ser el nom d'un fitxer.").format(nom), 6000)
            return None
        return [p.strip() for p in parts]

    def nova_nota_vault(self, carpeta: Path | None = None, plantilla: Path | None = None) -> "vlt.NotaVault | None":
        """Botó dret → Nota nova… (o Ctrl+Maj+N dins del vault): una nota buida a la carpeta del
        vault seleccionada, que s'obre a l'editor. El nom no porta `.md`: s'hi afegeix (§19).
        Amb `plantilla` (*Nota nova des de plantilla*, §19 bis), el text és el de la plantilla,
        amb les marques canviades, i el cursor va al final."""
        if self.vault is None or not self.vault.is_dir():
            return None
        carpeta = carpeta or self.vault
        text_plantilla = ""
        if plantilla is not None:
            try:
                text_plantilla = fitxer.llegeix(plantilla).text
            except (OSError, UnicodeDecodeError) as e:
                QMessageBox.warning(self, _("No s'ha pogut llegir la plantilla"), str(e))
                return None
        titol = _("Nota nova des de «{}»").format(plantilla.stem) if plantilla is not None else _("Nota nova")
        idioma = (gestio.codi_idioma(self.projecte.idioma) if self.projecte is not None else "") or "ca"
        proposat = pv.nom_proposat(self.vault, plantilla, text_plantilla, llengua=idioma) if plantilla is not None else ""
        nom = self.demana_titol(titol, _("Nom de la nota (a {}):").format(
            carpeta.relative_to(self.vault).as_posix() + "/" if carpeta != self.vault else _("l'arrel del vault")),
            proposat)
        if nom is None:
            return None
        parts = self._parts_del_nom(nom)
        if parts is None:
            return None
        if vlt.tipus_de(parts[-1]) != vlt.NOTA:
            parts[-1] += ".md"
        cami = carpeta.joinpath(*parts)
        if not cami.resolve().is_relative_to(self.vault.resolve()):
            return None
        if cami.exists() or any(p.name.casefold() == cami.name.casefold() for p in
                                (cami.parent.iterdir() if cami.parent.is_dir() else [])):
            QMessageBox.warning(self, _("Nota nova"), _("Ja hi ha un fitxer amb aquest nom: {}").format(
                cami.relative_to(self.vault).as_posix()))
            return None
        if not self._prepara_operacio():
            return None
        text = ""
        if plantilla is not None:
            format_data, format_hora = pv.formats(self.vault)
            text = pv.aplica(text_plantilla, cami.stem, format_data=format_data, format_hora=format_hora,
                             llengua=idioma)
        try:
            cami.parent.mkdir(parents=True, exist_ok=True)
            fitxer.desa(cami, text, empremta=None)
        except (OSError, ConflicteExtern) as e:
            QMessageBox.warning(self, _("No s'ha pogut crear la nota"), str(e))
            return None
        if self._index_vault is not None:
            self._index_vault.invalida()
        self._refresca_arbre()
        nota = self.nota_del_vault(cami)
        if nota is not None and self.obre_element(nota):
            if plantilla is not None:
                self.editor.moveCursor(QTextCursor.MoveOperation.End)
            self.editor.setFocus()
        return nota

    # ------------------------------------------------------------ plantilles de la recerca (§19 bis)

    def carpeta_plantilles_vault(self) -> Path | None:
        """La carpeta de plantilles del vault: la triada per al projecte o la d'Obsidian."""
        if self.projecte is None or self.vault is None:
            return None
        return pv.carpeta(self.vault, self.vaults.plantilles(self.projecte.arrel))

    def _menu_plantilles_vault(self, menu: QMenu, carpeta: Path) -> None:
        """El submenú *Nota nova des de plantilla*: una entrada per plantilla (les subcarpetes de
        la carpeta de plantilles, submenús). Sense plantilles, desactivat i amb el perquè."""
        submenu = menu.addMenu(_("Nota nova des de &plantilla"))
        submenu.setToolTipsVisible(True)
        plantilles = pv.llista(self.carpeta_plantilles_vault())
        if not plantilles:
            submenu.setEnabled(False)
            submenu.setToolTip(_("Cap carpeta del vault és la de plantilles: botó dret sobre una carpeta → "
                                 "Carpeta de plantilles.") if self.carpeta_plantilles_vault() is None else
                               _("La carpeta de plantilles no té cap nota."))
            menu.setToolTipsVisible(True)
            return
        self._llista_plantilles(submenu, plantilles, "…", lambda c: self.nova_nota_vault(carpeta, plantilla=c))

    def _llista_plantilles(self, submenu: QMenu, plantilles: list, sufix: str, fes) -> None:
        """Una entrada a `submenu` per plantilla del vault, que crida `fes` amb el camí."""
        menus: dict[tuple[str, ...], QMenu] = {(): submenu}
        for p in plantilles:
            for i in range(1, len(p.parts) + 1):
                if p.parts[:i] not in menus:
                    menus[p.parts[:i]] = menus[p.parts[:i - 1]].addMenu(p.parts[i - 1].replace("&", "&&"))
            a = menus[p.parts].addAction(p.nom.replace("&", "&&") + sufix, lambda c=p.cami: fes(c))
            a.setToolTip(p.cami.relative_to(self.vault).as_posix())

    # -- aplicar una plantilla a la fitxa o la nota oberta (§19 quater)

    def _pot_aplicar_plantilla(self) -> bool:
        """Amb una fitxa del projecte o una nota del vault a l'editor, que no sigui una plantilla."""
        e = self.element
        if e is None or e.nomes_lectura or self.a_la_pi():
            return False
        if isinstance(e, vlt.NotaVault):
            return not pv.es_dins(e.cami, self.carpeta_plantilles_vault())
        return isinstance(e, Fitxa) and e.grup != PLANTILLES

    def _omple_menu_aplica_plantilla(self) -> None:
        """Les plantilles que hi van: a una nota, les del vault; a una fitxa, les dels grups."""
        menu = self.m_aplica_plantilla
        buida_menu(menu)
        if not self._pot_aplicar_plantilla():
            return
        if isinstance(self.element, vlt.NotaVault):
            self._llista_plantilles(menu, pv.llista(self.carpeta_plantilles_vault()), "", self.aplica_plantilla)
        else:
            for grup in self.grups_amb_plantilla():
                if grup != MANUSCRIT and gestio.te_plantilla(self.projecte, grup):
                    menu.addAction(self.nom_plantilla(grup), lambda g=grup: self.aplica_plantilla(g))
        if menu.isEmpty():
            menu.addAction(_("(cap plantilla)")).setEnabled(False)

    def aplica_plantilla(self, plantilla: "Path | str") -> bool:
        """Aplica una plantilla al document obert: un grup del projecte (una fitxa) o el fitxer
        d'una plantilla del vault (una nota). La capçalera passa a ser la de la plantilla i el
        cos s'hi fusiona, a l'editor i en un sol pas de desfer. Si es perden valors de la
        capçalera, abans es pregunta."""
        if not self._pot_aplicar_plantilla() or self.editor.isReadOnly():
            return False
        e = self.element
        es_nota = isinstance(e, vlt.NotaVault)
        titol = e.cami.stem if es_nota else e.titol
        try:
            if es_nota:
                nom = Path(plantilla).stem
                format_data, format_hora = pv.formats(self.vault)
                text_plantilla = pv.aplica(
                    fitxer.llegeix(plantilla).text.replace("\r\n", "\n"), titol, format_data=format_data,
                    format_hora=format_hora, llengua=gestio.codi_idioma(self.projecte.idioma) or "ca")
            else:
                nom = self.nom_plantilla(plantilla)
                text_plantilla = gestio.text_plantilla(self.projecte, plantilla, titol)
        except (OSError, UnicodeDecodeError) as err:
            QMessageBox.warning(self, _("No s'ha pogut llegir la plantilla"), str(err))
            return False
        if text_plantilla is None:
            return False
        vell = self.editor.text_cru()
        resultat = aplica_plantilla.aplica(vell, text_plantilla, titol, posa_titol=not es_nota)
        if resultat.text == vell:
            self.statusBar().showMessage(_("El document ja segueix la plantilla «{}».").format(nom), 5000)
            return False
        if resultat.perduts and not self.pregunta_aplica_plantilla(nom, resultat.perduts):
            return False
        try:  # P4: com era al disc, a més del Ctrl+Z
            if e.cami.is_file():
                versions.desa(e.arrel, e.relatiu, e.cami.read_bytes())
        except OSError as err:
            QMessageBox.warning(self, _("No s'ha pogut desar la instantània"), str(err))
            return False
        self.mostra_editor()
        self._substitueix_text(resultat.text)
        self.statusBar().showMessage(ngettext(
            "Plantilla «{}» aplicada: {} secció afegida (Ctrl+Z ho desfà).",
            "Plantilla «{}» aplicada: {} seccions afegides (Ctrl+Z ho desfà).",
            resultat.seccions).format(nom, resultat.seccions), 8000)
        return True

    def pregunta_aplica_plantilla(self, nom: str, perduts: list[tuple[str, str]]) -> bool:
        """La capçalera té valors que la plantilla no conserva: quins, i si es continua."""
        def curt(valor: str) -> str:
            return valor if len(valor) <= 80 else valor[:79] + "…"
        text = _("La capçalera serà la de la plantilla «{}», i aquests valors es perdran:").format(nom)
        text += "\n\n" + "\n".join(f"• {clau}: {curt(valor)}" for clau, valor in perduts[:15])
        if len(perduts) > 15:
            text += "\n" + _("… i {} més").format(len(perduts) - 15)
        text += "\n\n" + _("El text no es perd. Vols aplicar-la?")
        return QMessageBox.question(self, _("Aplica una plantilla"), text) == QMessageBox.StandardButton.Yes

    def posa_carpeta_plantilles(self, carpeta: Path | None) -> None:
        """Botó dret sobre una carpeta del vault → *Carpeta de plantilles*: la fa servir (o, amb
        None, cap) per al projecte. Es desa a `noto.json`, no al vault (P6)."""
        if self.projecte is None or self.vault is None:
            return
        relativa = "" if carpeta is None else carpeta.relative_to(self.vault).as_posix()
        self.vaults.posa_plantilles(self.projecte.arrel, relativa)
        self._refresca_arbre()
        self._vault_mencions = []  # es tornaran a llegir, sense les plantilles
        self._documents_canviats()
        if self._carpetes_visibles():
            self.carpetes.refes(rellegeix=True)
        if self.taula_visible():
            self.taula.refes(rellegeix=True)
        self.statusBar().showMessage(
            _("Carpeta de plantilles: {}").format(relativa) if carpeta is not None
            else _("La recerca ja no té carpeta de plantilles."), 5000)

    def nova_carpeta_vault(self, carpeta: Path | None = None) -> Path | None:
        """Botó dret → Carpeta nova…: una carpeta buida dins de la carpeta del vault
        seleccionada (o a l'arrel), que queda seleccionada a l'arbre (§19). El nom pot portar
        subcarpetes (`a/b`). Per treure-la, *Mou a la paperera…*."""
        if self.vault is None or not self.vault.is_dir():
            return None
        carpeta = carpeta or self.vault
        nom = self.demana_titol(_("Carpeta nova"), _("Nom de la carpeta (a {}):").format(
            self._nom_de_carpeta_vault(carpeta)))
        if nom is None or not nom.strip():
            return None
        try:
            nova = vlt.crea_carpeta(self.vault, carpeta, nom)
        except vlt.JaHiEs as e:
            QMessageBox.warning(self, _("Carpeta nova"), _("Ja hi ha «{}».").format(
                e.cami.relative_to(self.vault).as_posix()))
            return None
        except vlt.NoEsPotMoure:
            QMessageBox.warning(self, _("Carpeta nova"), _(
                "«{}» no pot ser el nom d'una carpeta: no pot començar ni acabar amb un punt ni portar "
                "cap d'aquests caràcters: {}").format(nom.strip(), " ".join(sorted(vlt.NO_VALEN_AL_NOM - {"/"}))))
            return None
        except OSError as e:
            QMessageBox.warning(self, _("No s'ha pogut crear la carpeta"), str(e))
            return None
        self._refresca_arbre()
        if (item := self._item_del_vault(nova)) is not None:
            self.arbre.setCurrentItem(item)
        self.statusBar().showMessage(_("S'ha creat {}.").format(self._nom_de_carpeta_vault(nova)), 6000)
        return nova

    def carpeta_notes_noves(self, origen: Element | None) -> Path:
        """On crea Obsidian les notes noves (`.obsidian/app.json`, *Default location for new
        notes*): a l'arrel del vault (el normal), a la carpeta de la nota d'on es ve o en una
        carpeta triada."""
        try:
            config_ = json.loads((self.vault / ".obsidian" / "app.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            config_ = {}
        lloc = config_.get("newFileLocation") if isinstance(config_, dict) else None
        if lloc == "current" and isinstance(origen, vlt.NotaVault) and origen.cami.is_relative_to(self.vault):
            return origen.cami.parent
        if lloc == "folder" and isinstance(carpeta := config_.get("newFileFolderPath"), str) and carpeta.strip("/"):
            desti = self.vault / carpeta.strip("/")
            # Es comprova resolt, però es torna dins de self.vault tal com és: el camí del vault
            # pot passar per un enllaç simbòlic o, a Windows, tenir noms curts (RUNNER~1).
            if desti.resolve().is_relative_to(self.vault.resolve()):
                return desti
        return self.vault

    def pregunta_crea_nota(self, nom: str, on: str) -> bool:
        resposta = QMessageBox.question(
            self, _("Nota nova"), _("No hi ha cap «{}». Vols crear-la a {}?").format(nom, on))
        return resposta == QMessageBox.StandardButton.Yes

    def crea_nota_enllacada(self, desti: str, origen: Element | None) -> "Path | Element | None":
        """Un enllaç que no porta enlloc: s'ofereix crear la nota, al vault (on ho faria Obsidian)
        o, si el projecte no en té, com una fitxa del projecte."""
        nom = desti.strip()
        tipus = vlt.tipus_de(nom)
        if tipus not in (None, vlt.NOTA):  # un PDF o una imatge no es creen
            self.statusBar().showMessage(_("No es troba «{}», ni al projecte ni al vault.").format(nom), 6000)
            return None
        parts = self._parts_del_nom(nom)
        if parts is None:
            return None
        if self.vault is None or not self.vault.is_dir():
            if self.projecte is None or not self.pregunta_crea_nota(nom, _("una fitxa del projecte")):
                return None
            return self.nova_fitxa(titol=parts[-1])
        base = self.vault if len(parts) > 1 else self.carpeta_notes_noves(origen)
        if tipus is None:
            parts[-1] += ".md"
        cami = base.joinpath(*parts)
        if not cami.resolve().is_relative_to(self.vault.resolve()):
            return None
        relatiu = cami.relative_to(self.vault).as_posix()
        if not cami.exists():
            if not self.pregunta_crea_nota(cami.stem, _("{} (al vault)").format(relatiu)):
                return None
            try:
                cami.parent.mkdir(parents=True, exist_ok=True)
                fitxer.desa(cami, "", empremta=None)
            except (OSError, ConflicteExtern) as e:
                QMessageBox.warning(self, _("No s'ha pogut crear la nota"), str(e))
                return None
            self.statusBar().showMessage(_("Nota nova: {}").format(relatiu), 5000)
        if self._index_vault is not None:
            self._index_vault.invalida()
        self._refresca_arbre()
        return cami

    def enrere(self) -> bool:
        """Alt+←: el document d'on s'ha vingut, al mateix lloc."""
        return self._navega_historial(self._enrere, self._endavant)

    def endavant(self) -> bool:
        """Alt+→: desfà l'últim Enrere."""
        return self._navega_historial(self._endavant, self._enrere)

    def _navega_historial(self, de: list, cap_a: list, apunta_actual: bool = True) -> bool:
        try:
            return self._navega_historial_(de, cap_a, apunta_actual)
        finally:
            self._actualitza_historial()

    def _navega_historial_(self, de: list, cap_a: list, apunta_actual: bool) -> bool:
        while de:
            element, posicio = de.pop()
            if not element.cami.exists():  # retirat o esborrat des d'aleshores
                continue
            actual = (self.element, self.editor.textCursor().position()) if self.element else None
            self._per_historial = True
            try:
                obert = element is self.element or self.obre_element(element)
            finally:
                self._per_historial = False
            if not obert:
                de.append((element, posicio))
                return False
            if self.taula_visible():
                self.mostra_taula(False)
            if apunta_actual and actual is not None and actual[0] is not element:
                cap_a.append(actual)
            cursor = self.editor.textCursor()
            cursor.setPosition(min(posicio, self.editor.document().characterCount() - 1))
            self.editor.setTextCursor(cursor)
            self.editor.centerCursor()
            self.editor.setFocus()
            return True
        self.statusBar().showMessage(_("No hi ha cap document on tornar."), 3000)
        return False

    def _recorda_posicio(self) -> None:
        """Apunta on és el cursor del document obert, per tornar-hi en obrir-lo (també en un altre moment)."""
        if self.projecte is not None and self.element is not None:
            arrel = self.element.arrel
            # El projecte apunta si el darrer document era seu o del vault; d'una altra nota, res.
            projecte = self.projecte.arrel if arrel in (self.projecte.arrel, self.vault) else None
            self.posicions.recorda(arrel, self.element.relatiu, self.editor.textCursor().position(), projecte)

    def _restaura_posicio(self) -> None:
        """Torna el cursor on era quan es va deixar el document, al mig de la pantalla."""
        posicio = self.posicions.cursor(self.element.arrel, self.element.relatiu)
        if not posicio:
            return
        cursor = self.editor.textCursor()
        cursor.setPosition(min(posicio, self.editor.document().characterCount() - 1))
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()

    def plega_tot(self, plega: bool) -> None:
        """Visualitza → Plega-ho tot / Desplega-ho tot: a l'outliner, si es veu; si no, a l'arbre."""
        vista = self.outliner.vista if self._mana_l_outliner() else self.arbre
        if plega:
            vista.collapseAll()
        else:
            vista.expandAll()

    def plega_carpeta_vault(self, carpeta: Path, plega: bool) -> None:
        """Botó dret sobre una carpeta del vault → Plega-ho (o Desplega-ho) des d'aquí: la carpeta
        i totes les de dins. Desplegant, es llegeixen les que encara no s'havien llegit."""
        item = self._item_del_vault(carpeta)
        if item is None:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self.arbre.setUpdatesEnabled(False)
        try:
            vistes: set[Path] = set()  # un enllaç simbòlic pot tornar a una carpeta de més amunt
            pila = [item]
            while pila:
                actual = pila.pop()
                entrada = self._entrada_vault(actual)
                if entrada is None or not entrada.carpeta:
                    continue
                if not plega:
                    if (real := entrada.cami.resolve()) in vistes:
                        continue
                    vistes.add(real)
                actual.setExpanded(not plega)  # en desplegar-la, `_desplega_vault` la llegeix
                pila.extend(actual.child(i) for i in range(actual.childCount()))
        finally:
            self.arbre.setUpdatesEnabled(True)
            QApplication.restoreOverrideCursor()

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
            c.setPosition(min(cursor, self.editor.document().characterCount() - 1))
            self.editor.setTextCursor(c)
            self.editor.verticalScrollBar().setValue(desplacament)
        self.editor.setReadOnly(self._bloquejat() or self.element.nomes_lectura)
        self.a_tancat.setEnabled(self._es_tancat())
        self.a_retira_conflicte.setEnabled(isinstance(self.element, CopiaEnConflicte))
        self._refes_versions()  # també quan el text ve del disc i el de l'editor va a .versions/

    # ------------------------------------------------------------ canvis externs

    def _vigila(self, element: Element) -> None:
        """Vigila el fitxer i la seva carpeta: qui desa de manera atòmica hi posa un fitxer nou."""
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        camins = [str(element.cami.parent)] + ([str(element.cami)] if element.cami.exists() else [])
        self._vigilant.addPaths(camins)

    def _deixa_de_vigilar(self, cami: Path) -> list[tuple[QFileSystemWatcher, list[str]]]:
        """Abans de moure o retirar `cami`: deixa de vigilar-hi res a dins (l'editor i el panell
        de consulta). A Windows, una carpeta vigilada no deixa moure cap carpeta que la contingui.
        Torna què s'ha tret, per tornar-ho a posar (`_torna_a_vigilar`) si no es mou."""
        trets = []
        for vigilant in (self._vigilant, self.consulta._vigilant, self._vigilant_vault):
            dins = [c for c in vigilant.files() + vigilant.directories()
                    if Path(c) == cami or Path(c).is_relative_to(cami)]
            if dins:
                vigilant.removePaths(dins)
                trets.append((vigilant, dins))
        return trets

    @staticmethod
    def _torna_a_vigilar(trets: list[tuple[QFileSystemWatcher, list[str]]]) -> None:
        for vigilant, camins in trets:
            if existents := [c for c in camins if Path(c).exists()]:
                vigilant.addPaths(existents)

    def comprova_canvis_externs(self) -> None:
        """Si el fitxer obert ha canviat al disc, s'hi incorpora sense preguntar (P3).

        Els canvis de l'editor que no s'havien desat van a .versions/ (P4). Només es pregunta
        si el fitxer ha desaparegut, perquè llavors no hi ha res a carregar."""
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
        if e.cami.exists():
            sense_canvis = not self.editor.document().isModified() and not e.modificat
            if self._recarrega() and sense_canvis:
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
        self.recuperacio.esborra(self.element.arrel, self.element.relatiu)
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
        """El fitxer obert ha canviat al disc. Si hi és, s'hi incorpora (`_recarrega`); si ha
        desaparegut, es pregunta si s'ha de tornar a desar. Torna True si no queda res pendent."""
        if self.element.cami.exists():
            return self._recarrega()
        self._resolent = True
        try:
            tria = self.pregunta_conflicte()
        finally:
            self._resolent = False
        if tria == CONSERVA:
            return self.desa(sobreescriu=True)
        self._avisat_conflicte = True
        self.statusBar().showMessage(
            _("Desat automàtic aturat: el fitxer ja no és al disc. Ctrl+S per tornar-lo a desar."), 10000
        )
        return False

    def pregunta_conflicte(self) -> str:
        """El diàleg del fitxer obert que ha desaparegut del disc. Torna CONSERVA o DESPRES."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Warning)
        caixa.setWindowTitle(_("El fitxer ha canviat al disc"))
        caixa.setText(_("«{}» ja no és al disc.").format(self.element.relatiu))
        caixa.setInformativeText(_("Un altre programa l'ha mogut o esborrat. El teu text continua a l'editor."))
        conserva = caixa.addButton(_("&Torna'l a desar"), QMessageBox.ButtonRole.AcceptRole)
        despres = caixa.addButton(_("&Decideix-ho més tard"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(despres)
        executa(caixa)
        return CONSERVA if caixa.clickedButton() is conserva else DESPRES

    # ------------------------------------------------------------ metadades

    def escena_del_cursor(self) -> int | None:
        """L'índex de l'escena on és el cursor (per línies: no depèn de com compta Qt)."""
        c = self.element
        if not isinstance(c, Capitol) or not c.escenes:
            return None
        linia = self.editor.textCursor().blockNumber() - c.capcalera.text().count("\n")
        cos, index, vist, linies = c.document.cos, None, 0, 0
        for i, e in enumerate(c.escenes):
            linies += cos.count("\n", vist, e.inici)
            vist = e.inici
            if linies > linia:
                break
            index = i
        return index

    def actualitza_panell(self, recompte: tuple[int, list[int]] | None = None) -> None:
        if not self.panell.isVisible():
            return
        # El model no es torna a llegir de l'editor aquí (P8): ho fa el recompte quan
        # l'usuari s'atura, i llavors també crida aquesta funció.
        e, escena = self._element_del_panell()
        c = e if isinstance(e, Capitol) else None
        self.panell.mostra(self.projecte, c, escena, editable=not self._es_bloquejat(e),
                           paraules=recompte if e is self.element else None)
        self.panell.mostra_origen(self._text_origen(e))

    def _element_del_panell(self) -> tuple[Element | None, int | None]:
        """De què són les metadades del panell: la fila de l'outliner, si es veu; si no, el document
        obert i l'escena del cursor."""
        if self.outliner_visible():
            return self.outliner.actual() or (None, None)
        return self.element, self.escena_del_cursor()

    def _canvi_panell(self, ambit, camp: str, valor) -> None:
        """Un camp del panell: al document obert o, amb l'outliner, al capítol que mostra."""
        c = self.panell.capitol
        if c is self.element and not self.outliner_visible():
            self.aplica_metadada(ambit, camp, valor)
        elif c is not None:
            self._canvi_outliner(c, None if ambit == CAPITOL else ambit, camp, valor)

    def mostra_metadades_escena(self) -> bool:
        """Projecte → Metadades de l'escena (i el botó dret de l'editor): obre el panell de
        metadades (F9) amb l'escena del cursor i hi porta el teclat."""
        if not isinstance(self._element_del_panell()[0], Capitol):
            self.statusBar().showMessage(_("Les metadades d'escena són dels capítols: obre'n un."), 6000)
            return False
        self.mostra_panell_dret(PANELL_METADADES)
        self.actualitza_panell()
        if self.panell.escena is None:
            self.statusBar().showMessage(_("Posa el cursor dins d'una escena (després d'un títol ###)."), 6000)
            return False
        self.panell.e["estat"].setFocus()
        return True

    def crea_fitxa_del_panell(self, grup: str, titol: str) -> Fitxa | None:
        """El panell de metadades: la fitxa d'un personatge o d'un lloc que encara no en té.
        No s'obre: es continua al capítol, com amb les idees."""
        if self.projecte is None:
            return None
        try:
            fitxa = gestio.nova_fitxa(self.projecte, grup, titol)
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut crear la fitxa"), e)
            return None
        self._paraules_projecte |= corr.paraules_de_noms([fitxa.titol])
        self._diccionaris.clear()
        self._refresca_arbre()
        self.actualitza_panell()
        self.statusBar().showMessage(_("Fitxa creada: {}").format(fitxa.relatiu), 5000)
        return fitxa

    def marca(self, tipus: str) -> bool:
        """Menú Marques: posa la marca `tipus` a la selecció (o al cursor) de l'editor,
        en un sol pas de desfer."""
        if not self._pot_marcar():
            return False
        if isinstance(self.element, vlt.NotaVault) and tipus not in rv.PER_A_MI:
            self.statusBar().showMessage(_("Al vault només hi van les marques per a mi: nota, TODO i dubte."), 5000)
            return False
        cursor = self.editor.textCursor()
        inici, fi = cursor.selectionStart(), cursor.selectionEnd()
        doc = self.editor.document()
        abans = doc.characterAt(inici - 1) if inici > 0 else ""
        despres = doc.characterAt(fi)
        abans = "" if abans in (" ", "\0") else abans
        despres = "" if despres in (" ", "\0") else despres
        try:
            m = an.marca(tipus, cursor.selectedText().replace(" ", "\n"), abans, despres)
        except an.MarcaImpossible:
            self.statusBar().showMessage(_("Una marca no pot passar d'un paràgraf a un altre."), 5000)
            return False
        cursor.beginEditBlock()
        cursor.insertText(m.text)
        cursor.endEditBlock()
        # Les posicions de Qt compten en UTF-16 (un emoji en val dues).
        (a, b), = a_utf16(m.text, [(m.inici, m.fi)])
        cursor.setPosition(inici + a)
        cursor.setPosition(inici + b, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()
        return True

    def _pot_marcar(self) -> bool:
        """Si es pot escriure una marca al cursor: hi ha document, no és tancat (o l'usuari
        ho permet) i el cursor no és a la capçalera ni al codi."""
        if self.element is None:
            return False
        if self.editor.isReadOnly():
            self._demana_editar_tancat()  # el capítol tancat demana confirmació
            if self.editor.isReadOnly():
                return False
        cursor = self.editor.textCursor()
        bloc = self.editor.document().findBlock(cursor.selectionStart())
        if bloc.userState() in (editor_mod.YAML, editor_mod.CODI) or (
            bloc.blockNumber() == 0 and bloc.text().rstrip() == "---"
        ):
            self.statusBar().showMessage(_("Aquí no es pot posar cap marca: és la capçalera o codi."), 5000)
            return False
        return True

    def nota_peu(self) -> bool:
        """Menú Marques: la marca `[^n]` al cursor (després de la selecció, si n'hi ha) i la
        nota buida al final del fitxer, on queda el cursor. Un sol pas de desfer."""
        if not self._pot_marcar():
            return False
        text = self.editor.text_cru()
        pos = de_utf16(text, self.editor.textCursor().selectionEnd())
        self._aplica_insercio(text, notes_peu.insereix(text, pos))
        return True

    def salta_nota(self) -> bool:
        """Menú Marques: de la marca `[^n]` on és el cursor, al text de la nota; de la nota,
        de tornada al text, just després de la marca. Si la marca no té nota, se li crea."""
        if self.element is None:
            return False
        text = self.editor.text_cru()
        salt = notes_peu.salta(text, de_utf16(text, self.editor.textCursor().position()))
        if salt is None:
            self.statusBar().showMessage(_("El cursor no és en cap nota al peu ni en cap marca [^…]."), 5000)
            return False
        if salt.insercio is not None:
            if self.editor.isReadOnly():
                self._demana_editar_tancat()
                if self.editor.isReadOnly():
                    return False
            self._aplica_insercio(text, salt.insercio)
            self.statusBar().showMessage(_("La nota [^{}] no tenia text: s'hi pot escriure.").format(salt.etiqueta), 5000)
            return True
        (pos, _f), = a_utf16(text, [(salt.posicio, salt.posicio)])
        cursor = self.editor.textCursor()
        cursor.setPosition(pos)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self.editor.setFocus()
        return True

    def renumera_notes(self) -> bool:
        """Menú Marques: les notes del document, 1, 2, 3… per ordre d'aparició, en un sol
        pas de desfer (per si se n'ha tret una del mig)."""
        if self.element is None:
            return False
        text = self.editor.text_cru()
        nou = notes_peu.renumera(text)
        if nou == text:
            self.statusBar().showMessage(_("Les notes ja són en ordre."), 5000)
            return False
        if self.editor.isReadOnly():
            self._demana_editar_tancat()
            if self.editor.isReadOnly():
                return False
        cursor = self.editor.textCursor()
        cursor.beginEditBlock()
        self._substitueix_text(nou)
        cursor.endEditBlock()
        self.statusBar().showMessage(_("Notes renumerades."), 5000)
        return True

    def _aplica_insercio(self, text: str, ins: "notes_peu.Insercio") -> None:
        # El cursor de l'editor: en desfer, torna on era.
        cursor = self.editor.textCursor()
        cursor.beginEditBlock()
        for pos, tros in ins.trossos:  # de més avançat a menys: les posicions no es mouen
            (p, _f), = a_utf16(text, [(pos, pos)])
            cursor.setPosition(p)
            cursor.insertText(tros)
        cursor.endEditBlock()
        nou = self.editor.text_cru()
        (c, _f), = a_utf16(nou, [(ins.cursor, ins.cursor)])
        cursor.setPosition(c)
        self.editor.setTextCursor(cursor)
        self.editor.centerCursor()
        self.editor.setFocus()

    def _substitueix_text(self, nou: str) -> None:
        """Posa `nou` a l'editor canviant només el tros diferent: un sol pas de desfer i el cursor on era."""
        vell = self.editor.text_cru()

        def comu(a: str, b: str, des_del_final: bool, maxim: int) -> int:
            # Cerca binària amb comparacions de trossos: ràpid també amb el llibre en un sol fitxer.
            lo, hi = 0, maxim
            while lo < hi:
                mig = (lo + hi + 1) // 2
                igual = a[len(a) - mig:] == b[len(b) - mig:] if des_del_final else a[:mig] == b[:mig]
                lo, hi = (mig, hi) if igual else (lo, mig - 1)
            return lo

        i = comu(vell, nou, False, min(len(vell), len(nou)))
        j = comu(vell, nou, True, min(len(vell), len(nou)) - i)
        (inici, fi), = a_utf16(vell, [(i, len(vell) - j)])
        cursor = QTextCursor(self.editor.document())
        cursor.setPosition(inici)
        cursor.setPosition(fi, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(nou[i:len(nou) - j])

    def mou_paragraf(self, pas: int) -> bool:
        """Alt+↑/↓: el paràgraf del cursor (o els de la selecció) per sobre o per sota del del
        costat, en un sol pas de desfer (§4 bis). Només amb el focus a l'editor."""
        if self.element is None or self.editor.isReadOnly() or not (
                self.editor.hasFocus() or self._accio_de_l_editor):
            return False
        text = self.editor.text_cru()
        c = self.editor.textCursor()
        inici, fi = de_utf16(text, c.selectionStart()), de_utf16(text, c.selectionEnd())
        resultat = paragrafs.mou(text, inici, fi, pas)
        if resultat is None:
            return False
        nou, a, b = resultat
        self._substitueix_text(nou)
        (a16, b16), = a_utf16(nou, [(a, b)])
        c = self.editor.textCursor()
        c.setPosition(a16)
        if b16 != a16:
            c.setPosition(b16, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(c)
        self.editor.ensureCursorVisible()
        return True

    def aplica_metadada(self, ambit, camp: str, valor) -> bool:
        """Escriu un camp del panell al capítol obert (CAPITOL) o a una escena (el seu índex) i desa."""
        c = self.element
        if not isinstance(c, Capitol) or (self._es_tancat() and camp != "tancat") or self.a_la_pi():
            return False
        text = self.editor.text_cru()
        if c.document.salt == "\r\n":
            text = text.replace("\n", "\r\n")
        doc = Document.de_text(text)
        try:
            if ambit == CAPITOL:
                canviat = md.posa_capitol(doc, camp, valor)
            else:
                escenes = analitza(doc.cos).escenes
                if not isinstance(ambit, int) or ambit >= len(escenes):
                    return False
                cos = md.posa_escena(doc.cos, escenes[ambit], camp, valor, doc.salt)
                canviat, doc.cos = cos != doc.cos, cos
        except (md.ValorNoValid, ClauNoInterpretada) as e:
            if isinstance(e, ClauNoInterpretada):
                e = _("la clau «{}» té una forma que Noto no canvia (P3)").format(e)
            self.statusBar().showMessage(_("No s'ha canviat: {}").format(e), 8000)
            self.panell.mostra(self.projecte, None)  # torna a mostrar el que hi ha
            self.actualitza_panell()
            self.panell.mostra_error(ambit, camp, str(e))  # i, sota el camp, per què
            return False
        if not canviat:
            return False
        md.instantania(self.projecte.arrel, c)
        nou = doc.text()
        if c.document.salt == "\r\n":
            nou = nou.replace("\r\n", "\n")
        self._substitueix_text(nou)
        permet = self._permet_tancat
        self._permet_tancat = True  # el canvi l'ha demanat l'usuari des del panell
        try:
            desat = self.desa()
        finally:
            self._permet_tancat = permet
        if camp == "tancat":
            self._permet_tancat = False
            self.editor.setReadOnly(self._bloquejat())
            self.a_tancat.setEnabled(self._es_tancat())
            self._actualitza_titol()
        self._recompta()
        return desat

    # ------------------------------------------------------------ outliner

    def outliner_visible(self) -> bool:
        return self.pila.currentWidget() is self.outliner

    def mostra_outliner(self, visible: bool) -> bool:
        """Ctrl+Maj+L: l'outliner en lloc de l'editor (i tornar-hi)."""
        if visible:
            if self.projecte is None or not self.deixa_document():
                self.a_taula.setChecked(self.taula_visible())
                self.a_outliner.setChecked(False)
                return False
            if self.barra_cerca.oberta:
                self.barra_cerca.amaga()
            self.outliner.omple(self.projecte)
            if isinstance(self.element, Capitol):
                self.outliner.selecciona(self.element, self.escena_del_cursor())
            self.pila.setCurrentWidget(self.outliner)
            self.outliner.torna_focus()
        else:
            self.outliner.acaba_edicio()
            self.pila.setCurrentWidget(self.zona_editor)
            self.editor.setFocus()
        self.a_outliner.setChecked(visible)
        self.a_taula.setChecked(False)
        self._ajusta_centre()
        return True

    # ------------------------------------------------------------ taula de resultats (§16 quater)

    def taula_visible(self) -> bool:
        return self.pila.currentWidget() is self.taula

    def _editor_al_centre(self) -> bool:
        """Al centre hi ha l'editor, i no l'outliner ni la taula de resultats."""
        return self.pila.currentWidget() is self.zona_editor

    def mostra_editor(self) -> None:
        """Si al centre hi ha l'outliner o la taula de resultats, hi torna l'editor."""
        if self.outliner_visible():
            self.mostra_outliner(False)
        elif self.taula_visible():
            self.mostra_taula(False)

    def cerca_a_la_taula(self) -> None:
        """Botó de la cerca: la mateixa consulta, a la taula. El que la taula no té, es diu."""
        c = self.cerca_projecte
        o = c.opcions()
        self.taula.posa_consulta(c.cerca.text().strip(), c.ambit.currentData(), o.escenes)
        self.mostra_taula(True)
        if o.majuscules or o.accents or o.paraula or c.dins is not None:
            self.statusBar().showMessage(_("La taula no fa servir «Refina» ni les opcions de majúscules, accents i "
                                           "paraula sencera: hi pot haver més documents que a la cerca."), 8000)

    def taula_a_la_cerca(self) -> None:
        """Botó de la taula: la mateixa consulta, a la cerca (la taula es queda on és)."""
        t = self.taula
        ambit = t.ambit.currentData()
        carpeta = tl.carpeta_de(ambit)
        consulta = t.consulta.text().strip()
        self.cerca_projecte.posa_consulta(consulta, cp.VAULT if carpeta else ambit, t.per_escenes())
        self.mostra_cerca_projecte(consulta)
        if carpeta:
            self.statusBar().showMessage(_("La cerca és a tot el vault, no només a la carpeta «{}».").format(carpeta), 8000)

    def mostra_taula(self, visible: bool = True) -> bool:
        """Ctrl+Alt+Y: la taula de resultats en lloc de l'editor (i tornar-hi). Només llegeix: el
        document obert no cal desar-lo, i hi surt amb el text de l'editor."""
        if visible and self.projecte is None:
            self.a_taula.setChecked(False)
            return False
        # En obrir un document des de l'arbre, el teclat s'hi queda.
        focus = QApplication.focusWidget()
        era_aqui = focus is None or self.taula.isAncestorOf(focus)
        self.pila.setCurrentWidget(self.taula if visible else self.zona_editor)
        self.a_outliner.setChecked(False)
        self.a_taula.setChecked(visible)
        self._ajusta_centre()
        if not visible:
            if era_aqui:
                self.editor.setFocus()
            return True
        self.tira_taula.buida()
        if self.barra_cerca.oberta:
            self.barra_cerca.amaga()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.taula.comenca()
        finally:
            QApplication.restoreOverrideCursor()
        if self.taula.fila_actual() is not None:
            self.taula.previsualitza()
        return True

    def mostra_pla(self) -> bool:
        """Visualitza → Pla del llibre: l'outliner amb les sinopsis; si ja s'hi és, a l'editor."""
        if self.outliner_visible() and self.outliner.pla:
            return self.mostra_outliner(False)
        self.outliner.posa_vista(PLA)
        if self.outliner_visible():
            self.outliner.torna_focus()
            return True
        return self.mostra_outliner(True)

    def pla_visible(self) -> bool:
        return self._mana_l_outliner() and self.outliner.pla

    def demana_peca(self, titol_finestra: str) -> tuple[str, str] | None:
        """El títol i la sinopsi d'un capítol o d'una escena nous."""
        dialeg = DialegPeca(titol_finestra, self)
        return dialeg.valors() if executa(dialeg) else None

    def nova_peca(self, capitol: Capitol | None = None, escena: int | None = None) -> bool:
        """Al Pla: una escena de `capitol` (després d'`escena` o al final) o, sense, un capítol al
        final. Només amb el títol i la sinopsi, i sense sortir del Pla."""
        if capitol is None:
            return self._capitol_al_pla(None)
        if not self._prepara_escena(capitol):  # obre el capítol: es pot desfer amb Ctrl+Z
            return False
        peca = self.demana_peca(_("Escena nova a «{}»").format(capitol.titol))
        if peca is None:
            return False
        titol, text_sinopsi = peca
        text = self.editor.text_cru()
        escenes = eo._estructura(text)[1]
        pos = escenes[escena].inici if escena is not None and escena < len(escenes) else len(text)
        try:
            resultat = eo.nova(text, pos, titol)
        except eo.NoEsPot as e:
            self.statusBar().showMessage(_("{}: {}.").format(_("Escena nova"), _(str(e))), 6000)
            return False
        nou = resultat.text
        if text_sinopsi:
            doc = Document.de_text(nou)
            escenes = analitza(doc.cos).escenes
            e = escenes[eo.index_a(escenes, resultat.cursor - doc.desplacament)]
            doc.cos = md.posa_escena(doc.cos, e, "sinopsi", text_sinopsi)
            nou = doc.text()
        self._aplica_escena(capitol, eo.Resultat(nou, resultat.cursor + len(nou) - len(resultat.text)))
        desat = self.desa()
        self.outliner.torna_focus()
        return desat

    # -- moure al Pla (§37): es desa als fitxers, i es pot desfer amb `self._moviments`

    def _oblida_moviments(self) -> None:
        self._moviments.clear()
        self._desfets.clear()
        self.outliner.posa_desfer(None)

    def _mou_peca_pas(self, capitol: Capitol, escena: int | None, pas: int) -> bool:
        """Alt+Maj+↑/↓ al Pla. Una escena, als extrems, passa al capítol del costat."""
        caps = self.projecte.capitols
        if escena is None:
            nova = caps.index(capitol) + pas
            return 0 <= nova < len(caps) and self.mou_peca(capitol, None, None, nova)
        if 0 <= escena + pas < len(capitol.escenes):
            return self.mou_peca(capitol, escena, capitol, escena + pas)
        vei = caps.index(capitol) + pas
        if not 0 <= vei < len(caps):
            return False
        return self.mou_peca(capitol, escena, caps[vei], 0 if pas > 0 else len(caps[vei].escenes))

    def mou_peca(self, element: Element, escena: int | None, on: Capitol | str | None, posicio: int = 0) -> bool:
        """Mou un capítol o una escena del Pla o de la safata a la safata (`on` és `sf.SAFATA`), al
        manuscrit (None) o, una escena, a un capítol; a `posicio`, comptada sense la peça."""
        nom_peca = element.titol if escena is None else element.estructura.escenes[escena].titol
        nom = _("Mou «{}»").format(nom_peca)
        implicats = [element] + ([on] if isinstance(on, Capitol) else [])
        if any(self._cedit_a_la_barra(e) for e in implicats):
            return False
        if escena is not None and self._cap_tancat(nom, *(e for e in implicats if isinstance(e, Capitol))):
            return False
        if not self._prepara_operacio():
            return False
        convertits: dict[Element, Element] = {}
        afegit = ""
        abans = sf.estat(self.projecte)
        try:
            if escena is None:
                if on == sf.SAFATA:
                    convertits[element] = sf.aparta(self.projecte, element)
                elif isinstance(element, Capitol):
                    gestio.mou_capitol(self.projecte, element, posicio)
                else:
                    convertits[element] = sf.torna(self.projecte, element, posicio)
                tria = (convertits.get(element, element), None)
            else:
                desti = sf.soltes(self.projecte, crea=True) if on == sf.SAFATA else on
                abans = sf.estat(self.projecte)  # amb el fitxer de les escenes soltes, si s'acaba de fer
                fet, afegit = self._mou_escena_a(nom, element, escena, desti, None if on == sf.SAFATA else posicio)
                tria = (desti, min(posicio, len(desti.estructura.escenes) - 1))
                if not fet:
                    # Si ha fallat a mig camí, el que ja s'ha escrit es pot desfer.
                    self._apunta_moviment(sf.moviment(self.projecte, nom, abans))
                    self._despres_al_pla(convertits)
                    return False
        except (OSError, ValueError) as e:
            self._error_operacio(nom, e)
            self._despres_al_pla(convertits)
            return False
        self._apunta_moviment(sf.moviment(self.projecte, nom, abans))
        self._despres_al_pla(convertits, None if on == sf.SAFATA else tria)
        self.statusBar().showMessage(
            (_("«{}» és a la safata.").format(nom_peca) if on == sf.SAFATA else _("«{}» s'ha mogut.").format(nom_peca))
            + afegit + " " + _("Ctrl+Z, al Pla, ho desfà."), 8000)
        return True

    def _mou_escena_a(self, nom: str, origen: Element, escena: int, desti: Element,
                      posicio: int | None) -> tuple[bool, str]:
        """L'escena, a un altre punt del document o a un altre, amb els enllaços. Torna si s'ha
        fet i què cal afegir a l'avís."""
        text = eo._text(origen)
        if desti is origen:
            nou = eo.mou_dins(text, escena, posicio).text
            return self._escriu_capitols(nom, [(origen, eo._amb_salt(origen, nou))]), ""
        titol = origen.estructura.escenes[escena].titol
        pla = eo.planifica_enllacos(self.projecte, eo.Trasllat(origen, desti, {eo.normalitza(titol)}),
                                    {origen: eo.rangs_d_escenes(text, escena, escena + 1)})
        o = eo.amb_text(origen, pla.textos.get(origen, text))
        d = eo.amb_text(desti, pla.textos.get(desti, eo._text(desti)))
        textos = eo.mou_a_capitol(o, escena, d, posicio=posicio)
        fet = self._escriu_capitols(nom, [(desti, textos[d]), (origen, textos[o])] + self._altres(pla, origen, desti))
        return fet, self._amb_enllacos("", pla) + self._avis_tancats(pla)

    def _apunta_moviment(self, m: "sf.Moviment | None") -> None:
        if m is not None:
            self._moviments.append(m)  # cadascun porta el text sencer dels documents que toca
            del self._moviments[:-MAX_HISTORIAL]
            self._desfets.clear()
            self.outliner.posa_desfer(m.nom)

    def _despres_al_pla(self, convertits: dict[Element, Element], tria: tuple | None = None) -> None:
        """L'arbre i el Pla al dia. Un document que ha canviat de carpeta és un altre objecte:
        l'editor i el panell de consulta passen a tenir el nou."""
        if (nou := convertits.get(self.element)) is not None:
            pos = self.editor.textCursor().position()
            self.recuperacio.esborra(self.projecte.arrel, self.element.relatiu)
            self.element = None
            self.obre_element(nou)
            cursor = self.editor.textCursor()
            cursor.setPosition(min(pos, self.editor.document().characterCount() - 1))
            self.editor.setTextCursor(cursor)
        elif isinstance(self.element, Capitol):
            self._vigila(self.element)  # pot haver canviat de nom
        if (nou := convertits.get(self.consulta.element)) is not None:
            self.consulta_element(nou)
        self._cau_aparicions.clear()
        self._refresca_arbre()
        self._recompte_manuscrit()
        self._recompta()
        self._documents_canviats()
        self._actualitza_titol()
        if self.outliner_visible():
            if tria is not None:
                self.outliner.selecciona(*tria)
            if self.outliner.pla:
                self.outliner.vista_pla.mostra_actual()
            self.outliner.torna_focus()

    def desfes_moviment(self, refes: bool = False) -> bool:
        """Ctrl+Z i Ctrl+Maj+Z al Pla: l'últim moviment, si els fitxers són com els va deixar."""
        origen, desti = (self._desfets, self._moviments) if refes else (self._moviments, self._desfets)
        if not origen:
            self.statusBar().showMessage(_("No hi ha cap moviment per refer.") if refes
                                         else _("No hi ha cap moviment per desfer."), 4000)
            return False
        if not self._prepara_operacio():
            return False
        m = origen[-1]
        try:
            canviats, convertits = sf.aplica(self.projecte, m, refes)
        except (sf.NoEsPotDesfer, cessio.DocumentCedit) as e:
            # Els d'abans partien d'aquest: tampoc no es podrien desfer bé.
            self._oblida_moviments()
            self.statusBar().showMessage(
                _("{}: no es pot desfer ({}). Les instantànies hi són.").format(m.nom, e), 10000)
            return False
        except (OSError, ValueError, ConflicteExtern) as e:
            self._oblida_moviments()
            self._error_operacio(m.nom, e)
            self._despres_al_pla({})
            return False
        desti.append(origen.pop())
        self.outliner.posa_desfer(self._moviments[-1].nom if self._moviments else None)
        if self.element in canviats:
            self._mostra_text(conserva_posicio=True)
        self._despres_al_pla(convertits)
        self.statusBar().showMessage((_("Refet: {}.") if refes else _("Desfet: {}.")).format(m.nom), 5000)
        return True

    def obre_de_la_safata(self, element: Element, escena: int | None) -> None:
        """Doble clic a la safata: la peça, a l'editor."""
        if self.obre_element(element):
            self.mostra_editor()
            if escena is not None:
                self._ves_a_escena(escena)
            self.editor.setFocus()

    def demana_resum(self) -> tuple[bool, Path] | None:
        """El diàleg d'Exporta el resum: (amb les escenes, fitxer de sortida), o None."""
        carpeta = Path(str(config().value("compilacio/carpeta", self.projecte.arrel.absolute().parent)))
        dialeg = DialegResum(self.projecte, carpeta, config(), self)
        return dialeg.valors() if executa(dialeg) else None

    def exporta_resum(self) -> bool:
        """Fitxer → Exporta el resum del llibre: els títols i les sinopsis, en un document (§37).
        No desa ni toca cap fitxer del projecte (P3), llevat de la sinopsi que s'escrivia al Pla."""
        if self.projecte is None:
            return False
        self.outliner.acaba_edicio()
        valors = self.demana_resum()
        if valors is None:
            return False
        escenes, desti = valors
        if self.element is not None and self.editor.document().isModified():
            self._sincronitza_model()
        nom = _("Exporta el resum del llibre")
        if not self._desti_md_valid(desti, nom):
            return False
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            comp.exporta(resum_pla.fes(self.projecte, escenes), desti, pdf_de_html=pdf_de_html)
        except (comp.ErrorExportacio, OSError) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, _("No s'ha pogut exportar"), str(e))
            return False
        QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(_("S'ha exportat el resum a {}.").format(desti), 8000)
        return True

    def _obre_menu_safata(self, pos, element: Element, escena: int | None) -> None:
        menu = self.menu_safata(element, escena)
        executa(menu, pos)

    def menu_safata(self, element: Element, escena: int | None) -> QMenu:
        """El menú del botó dret sobre una peça de la safata."""
        menu = QMenu(self)
        cedit = self.a_la_pi(element)
        if escena is None:
            actual = self.outliner.actual()
            caps = self.projecte.capitols
            on = caps.index(actual[0]) + 1 if actual is not None and actual[0] in caps else len(caps)
            a = menu.addAction(_("Torna-la al &manuscrit, després del capítol triat"),
                               lambda: self.mou_peca(element, None, None, on))
            a.setEnabled(not cedit)
        else:
            capitol = (self.outliner.actual() or (None,))[0]
            a = menu.addAction(_("Posa-la al final de «{}»").format(capitol.titol) if capitol is not None
                               else _("Posa-la al final del capítol triat"),
                               lambda: self.mou_peca(element, escena, capitol, len(capitol.escenes)))
            a.setEnabled(not cedit and capitol is not None and not capitol.tancat)
        menu.addAction(_("&Obre a l'editor"), lambda: self.obre_de_la_safata(element, escena))
        return menu

    def _capitol_al_pla(self, despres: Capitol | None) -> bool:
        """Un capítol nou després de `despres` (o al final), que no s'obre a l'editor."""
        if not self._prepara_operacio():
            return False
        peca = self.demana_peca(_("Capítol nou"))
        if peca is None:
            return False
        titol, text_sinopsi = peca
        caps = self.projecte.capitols
        posicio = caps.index(despres) + 1 if despres in caps else None
        try:
            capitol = gestio.nou_capitol(self.projecte, titol, posicio, afegits={"sinopsi": sn.per_desar(text_sinopsi)})
        except (OSError, ValueError) as e:
            self._error_operacio(_("No s'ha pogut crear el capítol"), e)
            self._refresca_arbre()  # si s'ha renumerat a mitges
            return False
        if isinstance(self.element, Capitol):
            self._vigila(self.element)  # pot haver canviat de nom
        self._refresca_arbre(capitol)
        self._recompte_manuscrit()
        self._actualitza_titol()
        self.outliner.torna_focus()
        return True

    def _canvia_titol_escena(self, capitol: Capitol, escena: int, titol: str) -> None:
        """Al Pla: el títol d'una escena, a l'editor (es pot desfer) i al fitxer."""
        if not self._prepara_escena(capitol):
            return
        try:
            nou = eo.canvia_titol(self.editor.text_cru(), escena, titol)
        except eo.NoEsPot as e:
            self.statusBar().showMessage(_("No s'ha canviat: {}").format(_(str(e))), 6000)
            return
        self._substitueix_text(nou)
        self._recompta()
        self.desa()

    def _obre_des_de_outliner(self, capitol: Capitol, escena: int | None) -> None:
        """Retorn (o doble clic on no s'edita) a l'outliner: a l'editor, al capítol o a l'escena."""
        self.mostra_outliner(False)
        if capitol is not self.element and not self.obre_element(capitol):
            return
        if escena is not None:
            self._ves_a_escena(escena)
        self.editor.setFocus()

    def menu_outliner(self) -> QMenu | None:
        """El menú del botó dret a l'outliner, sobre la fila actual (capítol o escena)."""
        actual = self.outliner.actual()
        if actual is None or self.projecte is None:
            return None
        files = self.outliner.seleccionades()
        if len(files) > 1:
            return self._menu_outliner_files(files)
        capitol, escena = actual
        cedit = self.a_la_pi(capitol)
        editable = not capitol.tancat and not cedit
        menu = QMenu(self)
        menu.setToolTipsVisible(True)

        # L'estat: de la llista del projecte; una escena pot tornar a fer servir el del capítol.
        if escena is None:
            propi = capitol.capcalera.text_de("estat") or ""
        else:
            propi = (capitol.escenes[escena].metadades or {}).get("estat", "")
        m_estat = menu.addMenu(_("&Estat"))
        grup = QActionGroup(m_estat)
        opcions = [("", _("Sense estat") if escena is None else _("El del capítol"))]
        opcions += [(e, e) for e in self.projecte.estats_per_triar]
        if propi and not self.projecte.estat_conegut(propi):
            opcions.append((propi, _("{} (no és a la llista)").format(propi)))
        for valor, nom in opcions:
            a = m_estat.addAction(nom)
            a.setCheckable(True)
            a.setChecked(valor == propi)
            grup.addAction(a)
            a.triggered.connect(lambda _c=False, v=valor: self._canvi_outliner(capitol, escena, "estat", v))
        m_estat.setEnabled(editable)

        menu.addSeparator()
        camps = [(COL_POV, _("Edita el &POV…")), (COL_LLOC, _("Edita el &lloc…")), (COL_DATA, _("Edita la &data…")),
                 (COL_PERSONATGES, _("Edita els perso&natges…")), (COL_SINOPSI, _("Edita la &sinopsi…"))]
        if escena is None:
            camps.append((COL_OBJECTIU, _("Edita l'o&bjectiu…")))
        if self.outliner.pla:  # les altres metadades, al panell (F9)
            camps = [(COL_TITOL, _("Edita el &títol")), (COL_SINOPSI, _("Edita la &sinopsi"))]
        for col, text in camps:
            a = menu.addAction(text, lambda c=col: self.outliner.edita_columna(c))
            a.setEnabled(editable)
            if not editable:
                a.setToolTip(cessio.estat() if cedit else _("El capítol és bloquejat: desbloqueja'l abans"))
        if escena is None:
            menu.addSeparator()
            menu.addAction(self._icona_menu("candau"), self._text_candau(capitol),
                           lambda: self.commuta_candau(capitol)).setEnabled(not cedit)

        menu.addSeparator()
        menu.addAction(_("&Obre a l'editor"), lambda: self._obre_des_de_outliner(capitol, escena))
        menu.addAction(_("&Consulta al panell"), lambda: self.consulta_element(capitol, escena))
        menu.addSeparator()
        ids = ("canvia_titol", "mou_amunt", "mou_avall", "escena_nova", "uneix_capitol", "retira") if escena is None \
            else ("mou_amunt", "mou_avall", "escena_nova", "mou_escena_capitol", "divideix_capitol")
        for id_ in ids:
            if not self.outliner.pla or id_ != "canvia_titol":
                menu.addAction(self.accions[id_])  # actuen sobre la fila seleccionada
            if self.outliner.pla and id_ == "mou_avall":
                menu.addAction(_("A&parta a la safata"), lambda: self.mou_peca(capitol, escena, sf.SAFATA)) \
                    .setEnabled(not cedit and (escena is None or editable))
            if self.outliner.pla and id_ == "escena_nova" and escena is None:
                menu.addAction(self.accions["nou_capitol"])
        if self.outliner.pla:
            return menu
        menu.addSeparator()
        menu.addAction(self.accions["plega_tot"])
        menu.addAction(self.accions["desplega_tot"])
        return menu

    def _menu_outliner_files(self, files: list[tuple[Capitol, int | None]]) -> QMenu:
        """El botó dret amb diverses files seleccionades a l'outliner: l'estat de totes alhora
        (les dels capítols tancats no es toquen)."""
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        escenes = any(e is not None for _c, e in files)
        m_estat = menu.addMenu(_("&Estat de les {} files").format(len(files)))
        opcions = [("", _("Sense estat (les escenes, el del capítol)") if escenes else _("Sense estat"))]
        opcions += [(e, e) for e in self.projecte.estats_per_triar]
        for valor, nom in opcions:
            m_estat.addAction(nom, lambda v=valor: self.estat_a_files(files, v))
        if all(c.tancat or self.a_la_pi(c) for c, _e in files):
            m_estat.setEnabled(False)
            m_estat.menuAction().setToolTip(_("Els capítols són bloquejats: desbloqueja'ls abans"))
        menu.addSeparator()
        menu.addAction(self.accions["plega_tot"])
        menu.addAction(self.accions["desplega_tot"])
        return menu

    def estat_a_files(self, files: list[tuple[Capitol, int | None]], valor: str) -> int:
        """L'estat `valor` (buit: sense estat) a cada fila (capítol o escena) de `files`, com si
        s'editessin una per una: el capítol obert, a l'editor (es pot desfer); els altres, al
        disc. Les dels capítols tancats es deixen. Torna quantes han canviat."""
        if self.projecte is None:
            return 0
        canviades, tancades, errors = 0, 0, []
        for capitol, escena in files:
            if capitol.tancat or self.a_la_pi(capitol):
                tancades += 1
                continue
            if escena is None:
                abans = capitol.capcalera.text_de("estat") or ""
            elif escena < len(capitol.escenes):
                abans = (capitol.escenes[escena].metadades or {}).get("estat", "")
            else:
                continue
            if abans == valor:
                continue
            try:
                if capitol is self.element:
                    self.aplica_metadada(CAPITOL if escena is None else escena, "estat", valor)
                elif md.aplica(self.projecte.arrel, capitol, escena, "estat", valor):
                    item = self._items.get(id(capitol))
                    if item is not None:
                        self._omple_capitol(item, capitol)
                canviades += 1
            except (md.ValorNoValid, ValueError, ClauNoInterpretada, CapitolTancat, ConflicteExtern, OSError) as e:
                if isinstance(e, ClauNoInterpretada):
                    e = _("la clau «{}» té una forma que Noto no canvia (P3)").format(e)
                errors.append(f"{capitol.titol}: {e}")
        self.outliner.omple(self.projecte)
        self.outliner.selecciona_files(files)
        parts = [ngettext("{} fila canviada", "{} files canviades", canviades).format(canviades)]
        if tancades:
            parts.append(ngettext("{} d'un capítol bloquejat", "{} de capítols bloquejats", tancades).format(tancades))
        if errors:
            parts.append(_("no s'ha pogut: {}").format("; ".join(errors)))
        self.statusBar().showMessage(" · ".join(parts), 8000)
        return canviades

    def _canvi_outliner(self, capitol: Capitol, escena: int | None, camp: str, valor) -> None:
        """Una cel·la de l'outliner, un camp del panell o el candau: s'escriu al capítol (a l'editor,
        si és l'obert)."""
        focus = QApplication.focusWidget()
        al_panell = focus is not None and self.panell.isAncestorOf(focus)
        try:
            cessio.comprova(capitol.cami)
            if camp == "titol" and escena is not None:
                self._canvia_titol_escena(capitol, escena, valor)
                return
            if camp == "titol":
                if capitol is self.element and not self.desa():
                    return
                if gestio.canvia_titol(self.projecte, capitol, valor):
                    self._titol_canviat(capitol, valor.strip())
                return
            obrir = camp == "tancat" and not valor and capitol.tancat
            if obrir and not self.pregunta_obre_tancat(capitol):
                return
            if capitol is self.element:
                self.aplica_metadada(CAPITOL if escena is None else escena, camp, valor)
                return
            if md.aplica(self.projecte.arrel, capitol, escena, camp, valor, permet_tancat=obrir):
                item = self._items.get(id(capitol))
                if item is not None:
                    self._omple_capitol(item, capitol)
        except (md.ValorNoValid, ValueError, ClauNoInterpretada, CapitolTancat, gestio.CalDesar,
                ConflicteExtern, OSError) as e:
            if isinstance(e, ClauNoInterpretada):
                e = _("la clau «{}» té una forma que Noto no canvia (P3)").format(e)
            self.statusBar().showMessage(_("No s'ha canviat: {}").format(e), 8000)
            if camp != "titol" and self.panell.isVisible() and self.panell.capitol is capitol and al_panell:
                ambit = CAPITOL if escena is None else escena
                self.panell.mostra(self.projecte, None)  # torna a mostrar el que hi ha
                self.actualitza_panell()
                self.panell.mostra_error(ambit, camp, str(e))  # i, sota el camp, per què
                focus.setFocus()  # amagar-lo un moment li ha pres el teclat
        finally:
            vista = self.outliner.vista_pla if self.outliner.pla else self.outliner.vista
            editor = QApplication.focusWidget()
            if editor is not None and not vista.isAncestorOf(editor):
                editor = None
            if self.outliner_visible():
                self.outliner.omple(self.projecte)
            if self.outliner.pla:
                if self.outliner_visible() and not al_panell:
                    QTimer.singleShot(0, self.outliner.torna_focus)
            elif self.outliner_visible() and not al_panell:  # del panell, el teclat hi continua
                # Refer el model tanca l'editor de la cel·la, i el focus se n'anava al panell de
                # metadades: F2 o escriure ja no editaven res. Torna a la llista, a la mateixa cel·la.
                # Qt mou el focus quan l'editor es destrueix de debò, que pot ser després del
                # temporitzador: per això també es torna a posar llavors.
                QTimer.singleShot(0, vista.setFocus)
                if editor is not None:
                    editor.destroyed.connect(lambda *_: vista.setFocus())

    def pregunta_obre_tancat(self, capitol: Capitol) -> bool:
        """Si es treu «tancat: si» del capítol (a part, per a les proves)."""
        resposta = QMessageBox.question(
            self, _("Capítol bloquejat"),
            _("Vols desbloquejar «{}»? Es traurà «tancat: si» i s'hi podrà tornar a escriure.").format(capitol.titol),
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _obre_tancat(self) -> None:
        """Desmarcar «tancat» al panell: com escriure-hi, cal confirmar-ho."""
        c = self.panell.capitol
        if c is not None and c.tancat:
            self.commuta_candau(c)

    def _accio_candau(self) -> QAction | None:
        """El candau del botó dret de l'editor: «Bloqueja el capítol» o «Desbloqueja…», segons
        com sigui. Només amb un capítol a l'editor (no una fitxa, una plantilla ni el vault)."""
        c = self.element
        if not self._te_candau(c) or self.a_la_pi(c):
            return None
        self.a_candau.setText(self._text_candau(c))
        self.a_candau.setIcon(icones.icona("candau", QApplication.palette().color(QPalette.ColorRole.WindowText)))
        return self.a_candau

    @staticmethod
    def _te_candau(element: "Element | None") -> bool:
        return isinstance(element, Capitol) and not element.nomes_lectura and element.grup != PLANTILLES

    @staticmethod
    def _text_candau(capitol: Capitol) -> str:
        return _("&Desbloqueja el capítol…") if capitol.tancat else _("&Bloqueja el capítol")

    def commuta_candau(self, capitol: Capitol | None = None) -> bool:
        """Bloqueja un capítol (`tancat: si`, el candau; per defecte, el de l'editor) o, amb
        confirmació, el desbloqueja. Si és obert, el document ho continua sent."""
        c = self.element if capitol is None else capitol
        if not isinstance(c, Capitol):
            return False
        abans = c.tancat
        self._canvi_outliner(c, None, "tancat", not abans)
        return c.tancat != abans

    # ------------------------------------------------------------ corrector

    def _idioma_heretat(self) -> str:
        """L'idioma del document que no en diu cap: el del projecte o el de les preferències."""
        return ((self.projecte.idioma if self.projecte else None) or self.prefs.idioma_per_defecte()).strip()

    def _idioma(self) -> str:
        propi = self.element.capcalera.text_de("idioma") if self.element else None
        return (propi or "").strip() or self._idioma_heretat()

    def _corrector(self) -> corr.Diccionari | None:
        """El diccionari del document obert, o None. També posa el botó de la llengua a la barra
        d'estat: sempre que hi ha un document, en gris si el corrector és apagat."""
        if self.element is None:
            self.b_idioma.hide()
            return None
        idioma = self._idioma()
        consell = _("Un clic (o Maj+F7) passa a la llengua següent ({}) i l'escriu a la capçalera "
                    "del document (idioma:).").format(", ".join(corr.disponibles()))
        self.b_idioma.show()
        if not self.prefs.corrector:
            self.b_idioma.setText(idioma)
            paleta = QPalette(self.palette())
            paleta.setColor(QPalette.ColorRole.ButtonText, self.palette().color(QPalette.ColorRole.PlaceholderText))
            self.b_idioma.setPalette(paleta)
            self.b_idioma.setToolTip(_("Llengua del document. El corrector és apagat (F7).") + " " + consell)
            return None
        self.b_idioma.setPalette(self.palette())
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
        self.b_idioma.setText(idioma if d else f"{idioma} ✗")
        self.b_idioma.setToolTip(_("Llengua del corrector.") + " " + consell)
        return d

    def _pot_canviar_idioma(self) -> bool:
        return self.element is not None and not self.editor.isReadOnly() and self.projecte is not None

    def _no_es_pot_canviar_idioma(self) -> None:
        if self.element is None:
            self.statusBar().showMessage(_("Obre un document per canviar-ne la llengua."), 8000)
        elif self.editor.isReadOnly():
            self.statusBar().showMessage(_("El document és bloquejat: no se'n pot canviar la llengua."), 8000)

    def canvia_idioma_corrector(self) -> bool:
        """Posa a la capçalera del document (`idioma:`) la llengua següent, en un sol pas de
        desfer. Si és la del projecte, en treu la clau: el document la torna a heretar."""
        if not self._pot_canviar_idioma():
            self._no_es_pot_canviar_idioma()
            return False
        nou = corr.idioma_seguent(self._idioma(), list(corr.disponibles()))
        if nou is None:
            self.statusBar().showMessage(_("No hi ha cap diccionari instal·lat."), 8000)
            return False
        return self._posa_idioma_document(nou)

    def _posa_idioma_document(self, nou: str) -> bool:
        """`idioma: nou` a la capçalera del document, o sense la clau si és la llengua del projecte."""
        doc = Document.de_text(self.editor.text_cru())
        try:
            if nou == self._idioma_heretat() or (
                    nou == corr.llengua(nou) and corr.llengua(nou) == corr.llengua(self._idioma_heretat())):
                doc.capcalera.treu("idioma")
            else:
                doc.capcalera.posa("idioma", nou)
        except (ValueError, ClauNoInterpretada) as e:
            if isinstance(e, ClauNoInterpretada):
                e = _("la clau «{}» té una forma que Noto no canvia (P3)").format(e)
            self.statusBar().showMessage(_("No s'ha canviat: {}").format(e), 8000)
            return False
        if doc.text() != self.editor.text_cru():
            self._substitueix_text(doc.text())
            self._sincronitza_model()
        self.editor.posa_corrector(self._corrector())
        return True

    def tria_idioma(self) -> bool:
        """Barra d'eines: tria la llengua del corrector, per al document obert o per a tot el projecte."""
        if self.projecte is None:
            return False
        idioma_projecte = (self.projecte.idioma or "").strip()
        actual = self._idioma() if self.element is not None else idioma_projecte
        disponibles = list(corr.disponibles())
        triat = self.demana_idioma(actual, disponibles, idioma_projecte, self._pot_canviar_idioma())
        if triat is None:
            return False
        nou, al_projecte = triat
        if not nou:
            return False
        if not al_projecte:
            if not self._pot_canviar_idioma():
                self._no_es_pot_canviar_idioma()
                return False
            return self._posa_idioma_document(nou)
        if nou == idioma_projecte or not self._prepara_operacio():
            return nou == idioma_projecte
        try:
            dp.aplica(self.projecte, {"idioma": nou})
        except (OSError, ValueError, ConflicteExtern, gestio.CalDesar) as e:
            self._error_operacio(_("No s'ha pogut canviar la llengua del projecte"), e)
            return False
        self._diccionaris.clear()
        if self.element is not None:
            self.editor.posa_corrector(self._corrector())
        return True

    def demana_idioma(self, actual: str, disponibles: list[str], idioma_projecte: str,
                      pot_document: bool) -> tuple[str, bool] | None:
        """El diàleg: (llengua, True si és per a tot el projecte), o None."""
        dialeg = DialegIdioma(actual, disponibles, idioma_projecte, pot_document, self)
        if executa(dialeg) != QDialog.DialogCode.Accepted:
            return None
        return dialeg.resultat()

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

    def _bloquejat(self) -> bool:
        """Si a l'editor no s'hi pot escriure: un capítol tancat o un document que és a la Pi."""
        return self._es_tancat() or self.a_la_pi()

    def _es_bloquejat(self, element: "Element | None") -> bool:
        """El mateix, d'un element qualsevol: el permís per editar un capítol bloquejat és de l'obert."""
        if element is self.element:
            return self._bloquejat()
        return (isinstance(element, Capitol) and element.tancat) or self.a_la_pi(element)

    # ------------------------------------------------------------ mode esclau (§29)

    @property
    def _pi_cami(self) -> Path | None:
        """El document cedit a la Pi. El nucli també ho sap (`cessio`): no el deixa canviar."""
        return self._cami_cedit

    @_pi_cami.setter
    def _pi_cami(self, cami: Path | None) -> None:
        if cami is None:
            self._pi_pendent = None
        self._cami_cedit = cami
        cessio.cedeix(cami, pendent=self._pi_pendent is not None)

    def _posa_cedit(self, item: QTreeWidgetItem, cami: Path) -> None:
        """La icona i el consell («Cedit a la Pi») d'una fila de l'arbre, o sense."""
        cedit = cessio.es_cedit(cami)
        if bool(item.data(0, ROL_CEDIT)) != cedit:
            item.setData(0, ROL_CEDIT, cedit)
        consell = item.toolTip(0)
        for marca in (_("Cedit a la Pi"), _("Pendent d'enviar a la Pi")):
            consell = consell.removesuffix("\n" + marca)
        if cedit:
            consell += "\n" + cessio.estat()
        if consell != item.toolTip(0):
            item.setToolTip(0, consell)

    def _marca_cedits_a_l_arbre(self) -> None:
        """Posa o treu la marca a l'arbre, sense refer-lo."""
        it = QTreeWidgetItemIterator(self.arbre)
        while (item := it.value()) is not None:
            element, entrada = item.data(0, ROL_ELEMENT), item.data(0, ROL_VAULT)
            if element is not None and item.data(0, ROL_ESCENA) is None:
                self._posa_cedit(item, element.cami)
            elif isinstance(entrada, vlt.Entrada) and not entrada.carpeta:
                self._posa_cedit(item, entrada.cami)
            it += 1

    def a_la_pi(self, element: Element | None = None) -> bool:
        """Si el document (per defecte, l'obert) és a la Pi: aquí no s'hi escriu."""
        e = self.element if element is None else element
        return self._pi_cami is not None and e is not None and e.cami == self._pi_cami

    def _ordre_pi(self, adreca: str | None = None) -> list[str]:
        if self.base_pi is not None:
            return list(self.base_pi)
        return pi.ordre_ssh(adreca or self.prefs.pi_adreca or pi.ADRECA, self.prefs.pi_usuari, flatpak=terminal.a_flatpak())

    def cerca_la_pi(self) -> str | None:
        """L'adreça d'una Raspberry Pi de la xarxa local, o None (les proves la substitueixen)."""
        flatpak = terminal.a_flatpak()
        return pi.cerca(lambda a: pi.ordre_ssh(a, self.prefs.pi_usuari, flatpak=flatpak, de_prova=True))

    def _espera_la_pi(self, fes):
        """Fa `fes()`, que parla amb la Pi, en un fil a part: ssh pot trigar molts segons a dir que
        la Pi és apagada, i la finestra ha de respondre mentrestant."""
        return espera_la_pi(self, _("S'està connectant amb la Pi… Si és apagada, pot trigar uns segons a saber-se."), fes)

    def _amb_la_pi(self, fes):
        """Fa `fes(ordre ssh)`; si no s'arriba a la Pi, la busca a la xarxa local, en desa
        l'adreça a les preferències i ho torna a provar. Si no la troba, `ErrorPi`. `fes` va en un
        fil a part (`_espera_la_pi`)."""
        abans, base = self.prefs.pi_adreca, self._ordre_pi()

        def prova():  # al fil: (resultat, None, None), o l'error i l'adreça trobada
            try:
                return fes(base), None, None
            except pi.ErrorPi as err:
                if not err.sense_connexio:
                    raise
                return None, err, self.cerca_la_pi()

        resultat, error, trobada = self._espera_la_pi(prova)
        if error is None:
            return resultat
        if trobada is None:
            raise pi.ErrorPi(_("{}\n\nTampoc no s'ha trobat cap Raspberry Pi a la xarxa local. És engegada "
                               "i a la mateixa xarxa que l'ordinador?").format(error), sense_connexio=True)
        if trobada == abans:
            raise error
        self.prefs.pi_adreca = trobada
        self.prefs.desa()
        self.statusBar().showMessage(
            _("La Pi és a {}: s'ha desat a Preferències → Raspberry Pi.").format(trobada), 8000)
        base = self._ordre_pi()
        return self._espera_la_pi(lambda: fes(base))

    def avisa_pi(self, text: str) -> None:
        QMessageBox.warning(self, _("Raspberry Pi"), text)

    def pregunta_deixa_la_pi(self, titol: str, error: str) -> bool:
        """No s'ha pogut recollir el document de la Pi: si es torna a editar aquí igualment."""
        resposta = QMessageBox.question(
            self, _("Raspberry Pi"),
            _("No s'ha pogut recollir «{}» de la Pi:\n\n{}\n\nSi continues, aquí s'hi torna a poder "
              "escriure, i el que s'hagi escrit a la Pi es queda només a la Pi ({}). Vols continuar?").format(titol, error, self.carpeta_pi),
        )
        return resposta == QMessageBox.StandardButton.Yes

    def pregunta_deixa_pendent(self, titol: str, error: str) -> bool:
        """La Pi no respon: si el document es deixa pendent d'enviar."""
        resposta = QMessageBox.question(
            self, _("Raspberry Pi"),
            _("No s'ha pogut enviar «{}» a la Pi:\n\n{}\n\nEl vols deixar pendent? Aquí no s'hi podrà "
              "escriure, i Noto l'hi portarà quan la Pi sigui engegada (cal que Noto sigui obert). Es pot "
              "cancel·lar quan vulguis.").format(titol, error),
        )
        return resposta == QMessageBox.StandardButton.Yes

    def _actualitza_pi(self) -> None:
        self.a_envia_pi.setEnabled(self._pi_cami is None)
        self.a_recupera_pi.setEnabled(self._pi_cami is not None and self._pi_pendent is None)
        self.a_cancella_pi.setEnabled(self._pi_cami is not None)
        self.a_ves_al_cedit.setEnabled(self._pi_cami is not None)
        titol = self._pi_titol if self._pi_cami is not None else ""
        if len(titol) > 50:
            titol = titol[:49].rstrip() + "…"
        self.a_ves_al_cedit.setText(_("&Ves a «{}»").format(titol.replace("&", "&&")) if titol
                                    else _("&Ves al document cedit"))
        self._marca_cedits_a_l_arbre()
        if self.projecte is not None and self.outliner_visible():
            self.outliner.omple(self.projecte)
        if self.element is not None:
            self.editor.setReadOnly(self._bloquejat() or self.element.nomes_lectura)
        self._actualitza_titol()
        self.actualitza_panell()

    def pregunta_obre_projecte_cedit(self, titol: str, projecte: Path) -> bool:
        resposta = QMessageBox.question(
            self, _("Raspberry Pi"),
            _("«{}» és d'un altre projecte: {} ({}).\n\nVols obrir aquest projecte?").format(
                titol, projecte.name, projecte))
        return resposta == QMessageBox.StandardButton.Yes

    def _element_cedit(self) -> Element | None:
        """El document cedit, si és del projecte obert o del seu vault."""
        cami = self._pi_cami
        if self.projecte is None or cami is None:
            return None
        e = next((x for x in self.projecte.elements() if x.cami == cami), None)
        if e is None and self.vault is not None and cami.is_relative_to(self.vault) and cami.is_file():
            e = self.nota_del_vault(cami)
        return e

    def ves_al_cedit(self) -> bool:
        """Fitxer → Pi → Ves a «…»: obre el document cedit (o pendent d'enviar) i el selecciona a
        l'arbre. Si és d'un altre projecte, diu de quin i pregunta si s'ha d'obrir."""
        if self._pi_cami is None:
            return False
        e = self._element_cedit()
        if e is None:
            projecte = Path((self.posicions.a_la_pi() or {}).get("projecte") or self._pi_cami.parent)
            if self.projecte is None or projecte != self.projecte.arrel:
                if not self.pregunta_obre_projecte_cedit(self._pi_titol, projecte) or not self.obre_projecte(projecte):
                    return False
                e = self._element_cedit()
        if e is None:
            self.avisa_pi(_("No s'ha trobat «{}»: {}").format(self._pi_titol, self._pi_cami))
            return False
        if e is not self.element and not self.obre_element(e):
            return False
        self.mostra_editor()
        self.ves_a_ruta(("vault", e.cami) if isinstance(e, vlt.NotaVault) else ("element", e))
        return True

    def envia_a_la_pi(self, element: Element | None = None) -> bool:
        """Fitxer → Pi → Envia a la Pi: el document obert s'escriu a la Pi, i aquí queda bloquejat fins
        que es recupera (Recupera de la Pi) o se'n cancel·la la cessió. Amb `element` (el botó dret
        de l'arbre), aquest, sense obrir-lo: el del disc."""
        e = element or self.element
        if e is None:
            return False
        if self._pi_cami is not None:
            self.avisa_pi(_("«{}» ({}) ja és cedit a la Pi. Recupera'l, o cancel·la'n la cessió, abans "
                            "d'enviar-n'hi un altre.").format(self._pi_titol, self._pi_cami))
            return False
        if e.nomes_lectura or self._es_bloquejat(e):
            self.avisa_pi(_("En aquest document no s'hi pot escriure: no s'envia a la Pi."))
            return False
        if e is self.element and not self.desa():
            return False
        if self._sense_ssh_al_flatpak():
            return False
        try:
            dades = e.cami.read_bytes()
        except OSError as err:
            self.avisa_pi(_("No s'ha pogut llegir {}: {}").format(e.relatiu, err))
            return False
        nom, adreca = pi.nom_remot(e.cami.name), self.prefs.pi_adreca
        lliurament = secrets.token_hex(8)
        desconfia = self.posicions.cessio_cancellada(nom) is not None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self._amb_la_pi(lambda base: pi.envia(base, self.carpeta_pi, nom, dades,
                                                  desconfia=desconfia, lliurament=lliurament))
        except pi.CanvisALaPi:
            # Si és el que ja va arribar abans de cancel·lar la cessió, no hi ha res de nou.
            return self._copia_de_la_pi(e.cami, e.titol) and self.envia_a_la_pi(e)
        except pi.ErrorPi as err:
            QApplication.restoreOverrideCursor()
            if err.sense_permis:
                # La Pi no coneix la clau d'aquest ordinador: s'aparella i es torna a provar.
                if self.pregunta_aparella(str(err)) and self.aparella_amb_la_pi():
                    return self.envia_a_la_pi(e)
                return False
            if err.sense_connexio:
                if not self.pregunta_deixa_pendent(e.titol, str(err)):
                    return False
                self._cedeix(e, pendent=lliurament)
                self._pi_intents, self._pi_error = 1, ""  # ara mateix ja s'ha buscat a la xarxa
                self._t_pi.start()
                self.statusBar().showMessage(
                    _("«{}» és pendent d'enviar a la Pi: hi anirà quan sigui engegada.").format(e.titol), 10000)
                return True
            self.avisa_pi(_("No s'ha pogut enviar «{}» a la Pi ({}):\n\n{}").format(
                e.titol, self.prefs.pi_adreca, err))
            return False
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()
        self.posicions.recorda_cancellada(nom, None)
        self._cedeix(e)
        missatge = _("«{}» és cedit a la Pi: s'hi escriu allà, fins que el recuperis.").format(e.titol)
        if self.prefs.pi_adreca != adreca:
            missatge += " " + _("(La Pi és a {}: s'ha desat a Preferències → Raspberry Pi.)").format(self.prefs.pi_adreca)
        self.statusBar().showMessage(missatge, 10000)
        return True

    def _cedeix(self, e: Element, pendent: str | None = None) -> None:
        self._pi_pendent = pendent  # abans que el camí, que ho diu al nucli
        self._pi_cami, self._pi_titol = e.cami, e.titol
        projecte = self.projecte.arrel if self.projecte is not None else e.cami.parent
        self.posicions.recorda_a_la_pi({"projecte": projecte, "cami": e.cami, "titol": e.titol, "pendent": pendent})
        self._actualitza_pi()

    def _prova_de_lliurar(self) -> None:
        """Un intent, en segon pla, de portar a la Pi el document pendent d'enviar."""
        if self._pi_pendent is None or self._lliurament is not None or self._tancada:
            return
        cami, carpeta, lliurament = self._pi_cami, self.carpeta_pi, self._pi_pendent
        nom = pi.nom_remot(cami.name)
        try:
            dades = cami.read_bytes()
        except OSError as err:
            self._no_lliurat(str(err))
            return
        desconfia = self.posicions.cessio_cancellada(nom) is not None
        cerca = self.cerca_la_pi if self._pi_intents % INTENTS_PER_CERCA == 0 else None
        self._pi_intents += 1
        self._lliurament = LliuramentPi(
            self._ordre_pi(),
            lambda base: pi.envia(base, carpeta, nom, dades, desconfia=desconfia, lliurament=lliurament),
            lambda base: pi.cancella(base, carpeta, nom),
            self._ordre_pi, cerca, self)
        self._lliurament.acabat.connect(self._intent_acabat)
        self._lliurament.comenca()

    def _intent_acabat(self, intent: LliuramentPi, adreca: str | None, error: pi.ErrorPi | None) -> None:
        intent.deleteLater()
        if intent is not self._lliurament:  # se'n va cancel·lar la cessió mentrestant
            return
        self._lliurament = None
        if adreca is not None and not (error is not None and error.sense_connexio):
            self.prefs.pi_adreca = adreca
            self.prefs.desa()
        cami, titol = self._pi_cami, self._pi_titol
        if error is None:
            self.posicions.recorda_cancellada(pi.nom_remot(cami.name), None)
            self._pi_pendent = None
            self._pi_cami = cami  # el nucli també ha de saber que ja hi és
            dades = self.posicions.a_la_pi()
            dades.pop("pendent", None)
            self.posicions.recorda_a_la_pi(dades)
            self._actualitza_pi()
            self.statusBar().showMessage(
                _("«{}» ja és a la Pi: s'hi escriu allà, fins que el recuperis.").format(titol), 10000)
        elif isinstance(error, pi.CanvisALaPi):
            if self._copia_de_la_pi(cami, titol):
                self._prova_de_lliurar()
            else:
                self._deixa_la_pi()  # el que hi havia a la Pi s'ha de passar al document, aquí
        else:
            self._no_lliurat("" if error.sense_connexio else str(error))

    def _no_lliurat(self, motiu: str) -> None:
        """Es tornarà a provar. Que la Pi sigui apagada no es diu; un altre motiu, una vegada."""
        self._t_pi.start()
        if motiu and motiu != self._pi_error:
            self.statusBar().showMessage(
                _("«{}» continua pendent d'enviar a la Pi: {}").format(self._pi_titol, motiu), 10000)
        self._pi_error = motiu

    def _sense_ssh_al_flatpak(self) -> bool:
        if self.base_pi is None and terminal.a_flatpak() and not terminal.flatpak_pot_sortir():
            self.avisa_pi(_("Aquest paquet de Noto (Flatpak) no té permís per fer servir l'ssh de l'ordinador. "
                            "Es pot donar amb:\n\nflatpak override --user --talk-name=org.freedesktop.Flatpak {}"
                            ).format(APP_ID))
            return True
        return False

    def demana_codi_pi(self) -> str | None:
        """El codi que mostra la Pi en aparellar-se, o None si es cancel·la."""
        text, d_acord = QInputDialog.getText(
            self, _("Aparella amb la Pi"),
            _("A la Pi, tria «aparella» al menú BYOK de Phileas: s'hi mostra un codi de 6 xifres.\n"
              "La Pi i l'ordinador han de ser a la mateixa xarxa.\n\nCodi:"))
        return text if d_acord else None

    def pregunta_aparella(self, error: str) -> bool:
        """La Pi no accepta la clau d'aquest ordinador: si es vol aparellar ara."""
        resposta = QMessageBox.question(
            self, _("Raspberry Pi"),
            _("La Pi no deixa entrar aquest ordinador:\n\n{}\n\nCal aparellar-lo una vegada: a la Pi es "
              "tria «aparella» i aquí s'escriu el codi que s'hi mostra. Vols fer-ho ara?").format(error))
        return resposta == QMessageBox.StandardButton.Yes

    def clau_per_a_la_pi(self) -> str:
        """La clau pública de l'ordinador; si no en té cap, se'n crea una (les proves la substitueixen)."""
        return pi.clau_publica_flatpak() if terminal.a_flatpak() else pi.clau_publica()

    def aparella_amb_la_pi(self) -> bool:
        """Fitxer → Pi → Aparella amb la Pi: la Pi accepta la clau SSH d'aquest ordinador, amb el codi
        que mostra «aparella» (menú BYOK de Phileas). Una vegada per ordinador; sense terminal."""
        if self._sense_ssh_al_flatpak():
            return False
        codi = self.demana_codi_pi()
        if codi is None:
            return False
        if len(pi.normalitza_codi(codi)) != 6:
            self.avisa_pi(_("El codi té 6 xifres: és el que mostra la Pi."))
            return False
        self.statusBar().showMessage(_("Cercant la Pi a la xarxa local…"))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            clau = self.clau_per_a_la_pi()
            preferida = self.prefs.pi_adreca or pi.ADRECA
            adreca, nom = self._espera_la_pi(
                lambda: pi.troba_i_aparella(codi, clau, preferida=preferida, port=self.port_aparella))
        except pi.ErrorPi as err:
            QApplication.restoreOverrideCursor()
            self.statusBar().clearMessage()
            self.avisa_pi(_("No s'ha pogut aparellar l'ordinador amb la Pi:\n\n{}").format(err))
            return False
        if self.prefs.pi_adreca != adreca:
            self.prefs.pi_adreca = adreca
            self.prefs.desa()
        try:
            base = self._ordre_pi()
            self._espera_la_pi(lambda: pi.executa(base, pi.ORDRE_VERSIO, espera_s=15))
        except pi.ErrorPi as err:
            self.statusBar().clearMessage()
            self.avisa_pi(_("La Pi «{}» ({}) ja té la clau d'aquest ordinador, però l'ssh encara no hi entra:\n\n{}"
                            "\n\nSi diu que la clau de la Pi ha canviat (una targeta nova), cal oblidar l'antiga "
                            "en un terminal amb «ssh-keygen -R {}» i tornar-ho a provar.").format(nom, adreca, err, adreca))
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(
            _("Aparellat amb la Pi «{}» ({}): ja s'hi poden enviar documents.").format(nom, adreca), 10000)
        return True

    def _recorda_cessio(self) -> None:
        """El document que era cedit quan es va tancar Noto ho continua sent, sigui del projecte
        que sigui."""
        deixat = self.posicions.a_la_pi()
        if self._pi_cami is None and deixat is not None:
            self._pi_pendent = deixat.get("pendent")
            self._pi_cami, self._pi_titol = Path(deixat["cami"]), deixat["titol"]
            if self._pi_pendent is not None:
                self._pi_intents = 0
                QTimer.singleShot(0, self._prova_de_lliurar)

    def _copia_de_la_pi(self, cami: Path, titol: str) -> bool:
        """La Pi té una versió de `cami` que no ha arribat aquí: es porta al costat, com una còpia en
        conflicte, i no s'envia res (ni es trepitja res, aquí ni allà). Cert si, en portar-la,
        resulta que sí que havia arribat (abans de cancel·lar la cessió): es pot enviar."""
        nom = pi.nom_remot(cami.name)
        try:
            dades = self._amb_la_pi(lambda base: pi.recull(base, self.carpeta_pi, nom))
            if hashlib.sha256(dades).hexdigest() == self.posicions.cessio_cancellada(nom):
                self.posicions.recorda_cancellada(nom, None)
                return True
            ara = datetime.now()
            copia = cami.with_name(f"{cami.stem} (còpia en conflicte de la Pi {ara:%Y-%m-%d %H%M%S}){cami.suffix}")
            fitxer.reintenta(copia.write_bytes, dades)
            self.posicions.recorda_cancellada(nom, None)
        except (pi.ErrorPi, OSError) as err:
            self.avisa_pi(_("A la Pi hi ha una versió de «{}» que no ha arribat aquí, i no s'ha pogut portar:"
                            "\n\n{}\n\nNo s'hi ha enviat res.").format(titol, err))
            return False
        e = next((x for x in self.projecte.elements() if x.cami == cami), None) if self.projecte is not None else None
        if e is not None:  # ni una nota del vault ni un document d'un altre projecte
            self._busca_conflictes_nous(e)
        self.avisa_pi(_("A la Pi hi havia una versió de «{}» que no havia arribat aquí. No s'ha enviat: s'ha "
                        "desat al costat com a «{}». Passa'n el que calgui al document i torna'l a enviar."
                        ).format(titol, copia.name))
        return False

    def _rebut_de_la_pi(self, dades: bytes) -> str | None:
        """El que s'ha recollit de la Pi: va al fitxer i, si és l'obert, a l'editor (com un canvi extern, P3).
        Torna l'error, si no s'ha pogut desar: llavors el document no es dona per tornat."""
        cami = self._pi_cami
        if cami is None:
            return None
        try:
            llegit = fitxer.llegeix_dades(cami)
            if llegit is not None and llegit[0] == dades:
                return None
            text = dades.decode("utf-8-sig")
            with cessio.permet():
                fitxer.desa(cami, text, empremta=llegit[1] if llegit else None, bom=dades.startswith(codecs.BOM_UTF8))
        except (UnicodeDecodeError, OSError, ConflicteExtern) as err:
            return _("No s'ha pogut desar el que arriba de la Pi: {}").format(err)
        if self.element is not None and self.element.cami == cami:
            self.comprova_canvis_externs()
            return None
        e = next((x for x in self.projecte.elements() if x.cami == cami), None) if self.projecte is not None else None
        if e is not None:  # recuperat sense obrir-lo: el model i l'arbre, amb el text que ha arribat
            try:
                e.recarrega()
            except (OSError, UnicodeDecodeError):
                return None  # ja és desat al disc: es tornarà a llegir en obrir-lo
            self._titol_canviat(e, e.titol)
        return None

    def _deixa_la_pi(self) -> None:
        """S'acaba la cessió, o l'enviament pendent."""
        self._t_pi.stop()
        self._pi_cami = None
        self.posicions.recorda_a_la_pi(None)
        self._actualitza_pi()

    def _tornat_de_la_pi(self) -> None:
        titol = self._pi_titol
        self._deixa_la_pi()
        self.statusBar().showMessage(_("«{}» ha tornat de la Pi: ja s'hi pot escriure aquí.").format(titol), 8000)

    def _recull_de_la_pi(self) -> str | None:
        """Porta aquí el document tal com és a la Pi (si Phileas el té obert, el tanca: desa i surt).
        Si no es pot, l'error, i el document continua cedit."""
        nom = pi.nom_remot(self._pi_cami.name)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            dades = self._amb_la_pi(lambda base: pi.recull(base, self.carpeta_pi, nom))
        except pi.ErrorPi as err:
            return str(err)
        finally:
            QApplication.restoreOverrideCursor()
        return self._rebut_de_la_pi(dades)

    def recupera_de_la_pi(self) -> bool:
        """Fitxer → Pi → Recupera de la Pi: porta aquí el document tal com és a la Pi i s'hi torna a
        escriure aquí. A la Pi, Phileas el desa i se'n surt."""
        if self._pi_cami is None:
            return True
        if self._pi_pendent is not None:  # encara no hi ha anat
            return False
        err = self._recull_de_la_pi()
        if err is not None:
            if not self.pregunta_deixa_la_pi(self._pi_titol, err):
                return False
            self._cessio_cancellada()
            return True
        self._tornat_de_la_pi()
        return True

    def pregunta_cancella_cessio(self, titol: str) -> bool:
        resposta = QMessageBox.question(
            self, _("Cancel·la la cessió"),
            _("Vols cancel·lar la cessió de «{}» a la Pi?\n\nAquí s'hi tornarà a poder escriure, amb el text "
              "que tenia en enviar-lo. El que s'hagi escrit a la Pi no es portarà: es queda "
              "a la Pi ({}). Per portar-lo, fes servir Recupera de la Pi.").format(titol, self.carpeta_pi),
        )
        return resposta == QMessageBox.StandardButton.Yes

    def cancella_cessio(self) -> bool:
        """Fitxer → Pi → Cancel·la la cessió a la Pi: s'hi torna a escriure aquí, sense esperar la Pi ni
        portar-ne res. Si la Pi respon, Phileas hi desa el document i se'n surt; si no, es
        cancel·la igualment, sense buscar-la a la xarxa."""
        if self._pi_cami is None:
            return False
        if self._pi_pendent is not None:
            # No ha sortit d'aquí: no s'hi perd res i no cal preguntar-ho.
            intent, self._lliurament = self._lliurament, None
            if intent is None or not intent.deixa():
                titol = self._pi_titol
                self._deixa_la_pi()
                self.statusBar().showMessage(
                    _("«{}» ja no s'enviarà a la Pi: s'hi pot escriure aquí.").format(titol), 8000)
                return True
            # L'intent acaba d'arribar-hi: és una cessió com les altres.
        elif not self.pregunta_cancella_cessio(self._pi_titol):
            return False
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            base, nom = self._ordre_pi(), pi.nom_remot(self._pi_cami.name)
            self._espera_la_pi(lambda: pi.cancella(base, self.carpeta_pi, nom))
        except pi.ErrorPi:
            pass  # es cancel·la igualment: en tornar a enviar, no es trepitja res (`CanvisALaPi`)
        finally:
            QApplication.restoreOverrideCursor()
        self._cessio_cancellada()
        return True

    def _cessio_cancellada(self) -> None:
        titol, cami = self._pi_titol, self._pi_cami
        # Quin és el text d'aquí en cancel·lar: el que hi hagi de diferent a la Pi en tornar-hi a
        # enviar el document no s'ha de trepitjar.
        try:
            resum = hashlib.sha256(cami.read_bytes()).hexdigest()
        except OSError:
            resum = ""
        self.posicions.recorda_cancellada(pi.nom_remot(cami.name), resum)
        self._deixa_la_pi()
        self.statusBar().showMessage(
            _("S'ha cancel·lat la cessió de «{}»: ja s'hi pot escriure aquí.").format(titol), 8000)

    def _demana_editar_tancat(self) -> None:
        if self.a_la_pi() and self._pi_pendent is not None:
            self.statusBar().showMessage(
                _("«{}» és pendent d'enviar a la Pi. Per tornar-hi a escriure aquí, Fitxer → Pi → Cancel·la la cessió "
                  "a la Pi.").format(self._pi_titol), 6000,
            )
            return
        if self.a_la_pi():
            self.statusBar().showMessage(
                _("«{}» és cedit a la Pi: s'hi escriu allà. Per tornar-hi a escriure aquí, Fitxer → Pi → Recupera de "
                  "la Pi, o Cancel·la la cessió.").format(self._pi_titol), 6000,
            )
            return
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
            self, _("Capítol bloquejat"),
            _("«{}» està bloquejat (tancat: si). Vols editar-lo igualment?").format(self.element.titol),
        )
        if resposta == QMessageBox.StandardButton.Yes:
            self._permet_tancat = True
            self.editor.setReadOnly(False)
            self.a_tancat.setEnabled(False)
            self._actualitza_titol()
            self.actualitza_panell()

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
        if self.prefs.autodesat:
            self._t_autodesat.start()
        if not self._t_recuperacio.isActive():  # no es reinicia: compta des del primer canvi
            self._t_recuperacio.start()
        if (self._marques_visibles() or self._aparicions_visibles() or self._mencions_visibles()
                or self._etiquetes_visibles() or self._tasques_visibles() or self._esquema_visible() or self._carpetes_visibles()
                or self._versions_visibles() or self.taula_visible() or self.consulta.te_tasques()):
            self._t_marques.start()
        self._actualitza_titol()

    def _recompta(self) -> None:
        if self.element is None:
            self.l_paraules.clear()
            self.b_idioma.hide()
            return
        if self.editor.document().isModified():
            self._sincronitza_model()
            self.editor.posa_corrector(self._corrector())  # per si ha canviat `idioma:` (Ctrl+Z)
        if isinstance(self.element, Capitol):
            recompte = self.element.recompte()
            n = recompte[0]
        else:
            n = self.element.paraules
        self.l_paraules.setText(ngettext("{} paraula", "{} paraules", n).format(n))
        item = self._items.get(id(self.element))
        if isinstance(self.element, Capitol) and item is not None:
            self._omple_capitol(item, self.element, recompte)
            manuscrit = item.parent()
            manuscrit.setText(1, str(sum(int(manuscrit.child(i).text(1)) for i in range(manuscrit.childCount()))))
        elif item is not None and not self.element.nomes_lectura:
            item.setText(0, self.element.titol)
        self.actualitza_panell(recompte if isinstance(self.element, Capitol) else None)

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
            self.recuperacio.desa(e.arrel, e.relatiu, text, e.empremta.resum)
        except (OSError, ConflicteExtern) as err:
            self.statusBar().showMessage(_("No s'ha pogut guardar la còpia de recuperació: {}").format(err), 8000)

    def ofereix_recuperacio(self) -> None:
        """Si l'última sessió no es va tancar bé, ofereix recuperar els canvis que no es van desar."""
        if self.projecte is None:
            return
        pendents = [(self.projecte.arrel, p) for p in self.recuperacio.pendents(self.projecte.arrel)]
        if self.vault is not None and self.vault.is_dir():
            pendents += [(self.vault, p) for p in self.recuperacio.pendents(self.vault)]
        for arrel, pendent in pendents:
            if arrel == self.projecte.arrel:
                element = next((x for x in self.projecte.elements() if x.relatiu == pendent.relatiu), None)
            else:  # una nota del vault (§19)
                cami = arrel / pendent.relatiu
                element = self.nota_del_vault(cami) if cami.is_file() else None
            if element is not None and element.document.text() == pendent.text:
                self.recuperacio.descarta(pendent)  # ja era al disc
                continue
            if element is None or self.a_la_pi(element) or self.pregunta_recuperacio(pendent, element) is False:
                # P4: el que es descarta, o el que ja no té fitxer, va a .versions/.
                try:
                    guardat = versions.desa(arrel, pendent.relatiu, pendent.text.encode("utf-8"))
                except OSError as err:
                    self.statusBar().showMessage(str(err), 8000)
                    continue
                self.recuperacio.descarta(pendent)
                self.statusBar().showMessage(
                    _("Els canvis no desats de {} són a {}").format(
                        pendent.relatiu, guardat.relative_to(arrel).as_posix()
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
            element.titol, pendent.moment.strftime(_("%d/%m/%Y %H:%M"))
        ))
        avis = ""
        if pendent.resum_disc and pendent.resum_disc != element.empremta.resum:
            avis = _(" Des d'aleshores el fitxer ha canviat al disc; aquella versió també es guardarà a .versions/.")
        caixa.setInformativeText(_("Si no els recuperes, es guarden a .versions/.") + avis)
        recupera = caixa.addButton(_("&Recupera'ls"), QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton(_("&Guarda'ls a .versions/"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(recupera)
        executa(caixa)
        return caixa.clickedButton() is recupera

    # ------------------------------------------------------------ diari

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

        Si el fitxer ha canviat al disc, s'hi incorpora la versió del disc i el text de
        l'editor va a .versions/. Si ha desaparegut, es pregunta; el desat automàtic no
        torna a preguntar fins que l'usuari desa amb Ctrl+S.
        """
        if not autodesat:
            self.outliner.acaba_edicio()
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
        self.recuperacio.esborra(self.element.arrel, self.element.relatiu)
        self.projecte.invalida_index()
        if isinstance(self.element, Capitol) and not self._t_diari.isActive():
            self._t_diari.start()
        self._actualitza_titol()
        self._refes_versions()  # el primer desat de la sessió, i un cada hora, en fan una
        return True

    # ------------------------------------------------------------ desat manual

    def _cal_preguntar(self) -> bool:
        """Amb el desat automàtic apagat, deixar un document amb canvis demana què fer-ne."""
        return not self.prefs.autodesat and self.element is not None and self.editor.document().isModified()

    def deixa_document(self) -> bool:
        """Abans de deixar el document obert (per un altre, o per un altre projecte).

        Amb el desat automàtic, es desa; sense, es pregunta. Torna False si no es pot
        deixar (no s'ha pogut desar, o l'usuari s'hi fa enrere).
        """
        self.outliner.acaba_edicio()  # el que s'escriu al Pla
        self._recorda_posicio()
        if not self._cal_preguntar():
            return self.desa()
        tria = self.pregunta_canvis()
        if tria == DESA:
            return self.desa()
        if tria == DESCARTA:
            return self.descarta_canvis()
        return False

    def descarta_canvis(self) -> bool:
        """Torna a la versió del disc. El text de l'editor no es perd: va a .versions/ (P4)."""
        self._sincronitza_model()
        try:
            guardats = self.element.recarrega()
        except (OSError, UnicodeDecodeError) as e:
            QMessageBox.warning(self, _("No s'han pogut descartar els canvis"), f"{self.element.relatiu}: {e}")
            return False
        self.editor.document().setModified(False)
        self._t_autodesat.stop()
        self._t_recuperacio.stop()
        self.recuperacio.esborra(self.element.arrel, self.element.relatiu)
        self._mostra_text(conserva_posicio=True)
        self._recompta()
        if guardats is not None:
            self.statusBar().showMessage(_("Els canvis descartats són a {}").format(guardats.name), 8000)
        self._actualitza_titol()
        return True

    def pregunta_canvis(self) -> str | None:
        """El diàleg dels canvis sense desar. Torna DESA, DESCARTA o None (cancel·la)."""
        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Question)
        caixa.setWindowTitle(_("Canvis sense desar"))
        caixa.setText(_("«{}» té canvis sense desar.").format(self.element.titol))
        caixa.setInformativeText(_("Si no els deses, no es perden del tot: es guarden a .versions/."))
        desa = caixa.addButton(_("&Desa"), QMessageBox.ButtonRole.AcceptRole)
        descarta = caixa.addButton(_("&No desis"), QMessageBox.ButtonRole.DestructiveRole)
        caixa.addButton(_("&Cancel·la"), QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(desa)
        executa(caixa)
        boto = caixa.clickedButton()
        return DESA if boto is desa else DESCARTA if boto is descarta else None

    # ------------------------------------------------------------ ajuda

    DRECERES_AJUDA = (
        "desa", "projectes", "nou_capitol", "nova_fitxa", "nova_idea", "canvia_titol", "cerca", "substitueix", "cerca_projecte", "llista_marques", "accepta_marca", "instantania", "versions",
        "paleta", "ves_a", "ves_a_arbre", "consulta_document", "ves_a_consulta", "ves_a_pagina", "segueix_enllac", "enrere", "endavant", "outliner", "pla", "concentracio", "arbre", "metadades",
        "plega_capcalera", "maquina_escriure", "enfocament", "corrector", "compila", "preferencies", "ajuda",
    )

    def _dreceres_ajuda(self) -> list[tuple[str, str]]:
        """Les dreceres que hi ha ara (també les que ha canviat l'usuari), per a l'ajuda."""
        dreceres = []
        for id_ in self.DRECERES_AJUDA:
            if (a := self.accions.get(id_)) is not None:
                tecles_ = ", ".join(d.toString(QKeySequence.SequenceFormat.NativeText) for d in a.shortcuts())
                dreceres.append((a.text().replace("&", "").split("\t")[0], tecles_))
        return dreceres

    def mostra_ajuda(self) -> DialegAjuda:
        """F1: l'ajuda d'ús."""
        dialeg = DialegAjuda(text_ajuda(self._dreceres_ajuda()), self)
        dialeg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialeg.show()
        return dialeg

    def mostra_quant_a(self) -> DialegQuantA:
        dialeg = DialegQuantA(self)
        dialeg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialeg.open()
        return dialeg

    def _actualitza_titol(self) -> None:
        self._actualitza_obre_consulta()  # el document de l'editor ha canviat (o ja no n'hi ha)
        parts = ["Noto"]
        if self.projecte is not None:
            parts.insert(0, self.projecte.titol)
        if self.element is not None and self.element.grup == PLANTILLES:
            parts.insert(0, _("Plantilla {}").format(self.element.relatiu) + "[*]")
        elif self.element is not None:
            parts.insert(0, self.element.titol + "[*]")
        self.setWindowTitle(" — ".join(parts))
        self._actualitza_selectors()  # el títol del projecte pot haver canviat
        if self.element is None:
            self.barra_document.posa_titol("")
        elif self.element.grup == PLANTILLES:
            self.barra_document.posa_titol(_("Plantilla {}").format(self.element.relatiu), self.element.relatiu)
        else:
            ancestres, desti = self.ruta(self.element)
            self.barra_document.posa_titol(self.element.titol, self.element.relatiu, ancestres, desti)
        self.barra_document.mostra_accions(self.element is not None)
        self._actualitza_tira_taula()
        self.m_aplica_plantilla.setEnabled(self._pot_aplicar_plantilla())
        self.boto_nou.setVisible(self.projecte is not None and self.element is None)
        modificat = self.element is not None and self.editor.document().isModified()
        if self.element is not None:
            self.setWindowModified(modificat)
        self.l_cedit.setVisible(self.a_la_pi())
        if self.element is not None and self.element.nomes_lectura:
            self.l_estat.setText(_("⚠ còpia en conflicte"))
        elif self.a_la_pi():
            self.l_estat.setText(cessio.estat())
        elif self._es_tancat():
            self.l_estat.setText(_("🔒 bloquejat"))
        else:
            self.l_estat.setText(_("sense desar") if modificat else _("desat"))

    def closeEvent(self, event) -> None:
        if self._enviament is not None and not self.pregunta_surt_enviant():
            event.ignore()
            return
        self.outliner.acaba_edicio()
        self.imatges_xarxa.tanca()
        self._recorda_posicio()
        self._recorda_consulta()
        tria = DESA
        if self._cal_preguntar():
            tria = self.pregunta_canvis()
            if tria is None:
                event.ignore()
                return
        desat = self.desa() if tria == DESA else False
        if not desat and tria == DESA:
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
            if tria == DESCARTA:
                self._sincronitza_model()
            try:
                versions.desa(self.element.arrel, self.element.relatiu,
                              fitxer_codifica(self.element.document.text(), self.element.bom))
                self.recuperacio.esborra(self.element.arrel, self.element.relatiu)
            except OSError:
                pass  # es queda la còpia de recuperació
        self._t_recuperacio.stop()
        config().setValue("finestra/geometria", self.saveGeometry())
        config().setValue("finestra/divisor", self.divisor.saveState())
        config().setValue("finestra/centre", self.centre.saveState())
        config().setValue("finestra/outliner_columnes", self.outliner.estat_columnes())
        config().setValue("finestra/outliner_vista", self.outliner.nom_vista())
        self._tancada = True
        self._t_pi.stop()
        self._lliurament = None  # si l'intent hi arriba, el de la propera vegada ho veurà
        self._t_extern.stop()
        if vigilats := self._vigilant.files() + self._vigilant.directories():
            self._vigilant.removePaths(vigilats)
        event.accept()
