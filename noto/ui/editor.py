"""Editor de prosa: `QPlainTextEdit` amb Markdown viu i una columna de text centrada.

Markdown viu vol dir que els signes es veuen atenuats però no s'amaguen (P8):
el text de la pantalla és exactament el del fitxer. Les excepcions, que es poden apagar, són els `#`
dels títols i els signes de format (`**`, `*`, `==`), que s'amaguen fora de la línia del cursor
(`Editor.posa_amaga_titols` i `posa_amaga_format`), i la part dels enllaços que no és el text,
plegada amb la capçalera YAML llevat de l'enllaç del cursor (`Editor.posa_amaga_enllacos`).
"""

from __future__ import annotations

import bisect
import math
import re
from collections import OrderedDict
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QMimeData, QPoint, QPointF, QRect, QRectF, QSize, QTimer, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontDatabase,
    QImageReader,
    QImageIOHandler,
    QKeyEvent,
    QPainter,
    QPalette,
    QPixmap,
    QSyntaxHighlighter,
    QTextBlock,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtGui import QFontMetricsF, QResizeEvent, QTextDocument
from PySide6.QtWidgets import QApplication, QMenu, QPlainTextDocumentLayout, QPlainTextEdit, QStyle, QTextEdit, QWidget

from ..i18n import _
from ..nucli.corrector import RE_PARAULA, Diccionari, paraules
from ..nucli import paragrafs as pg
from ..nucli.capcalera import enllacos_entre_cometes
from ..nucli.enllacos import Enllac, a_la_columna, de_la_linia
from ..nucli import imatges as img
from ..nucli.vault import IMATGE, tipus_de
from ..nucli import format as fmt
from ..nucli import llistes
from ..nucli import etiquetes
from ..nucli.tipografia import substitucio
from ..nucli import suggeriments as sg
from ..nucli import suggeriments_tasca as sgt
from ..nucli import valors as vals
from ..nucli.temes_propis import FonsGrafic
from . import fons as fons_mod
from . import temes
from .suggeriments import FILES_VISIBLES, LlistaSuggeriments
from .un_cop import executa

COLUMNA_CARACTERS = 72
ESPAI_PARAGRAFS = 50  # % de l'alçada d'una línia entre paràgrafs
MIDA_MINIMA, MIDA_MAXIMA = 6, 48  # punts sencers, com a qualsevol aplicació
# Prosa per mesurar l'amplada d'un caràcter: la columna es compta en caràcters de
# text, espais i puntuació inclosos. No es fa servir `averageCharWidth()`, que és
# el `xAvgCharWidth` que declara la font: algunes (SF Pro Display) el calculen amb
# tots els glifs, símbols amples inclosos, i dona el triple del que fa el text.
MOSTRA_PROSA = (
    "Quan va arribar a la plaça, el mercat ja s'havia desfet: quedaven caixes buides, "
    "fulles de col i un gos que dormia al sol. Ningú no l'esperava; tampoc no ho volia. "
    "Va pujar l'escala a poc a poc, amb la bossa a la mà, pensant en què diria."
)

# Modes de la màquina d'escriure (com els de Phileas; el «clàssic» és tenir-la apagada).
SALT, FIXA = "salt", "fixa"
MODES_MAQUINA = (SALT, FIXA)
LIMIT_SALT = 0.8  # fracció de l'alçada: si el cursor la passa, el text puja i el cursor torna al mig

# Estats de bloc del ressaltador
NORMAL, YAML, COMENTARI, CODI, NOTA = range(5)

_RE_TANCA_YAML = re.compile(r"^(---|\.\.\.)\s*$")
_RE_BLOC_CODI = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_RE_TITOL = re.compile(r"^(#{1,6})([ \t].*|)$")
_RE_CLAU_YAML = re.compile(r"^([^\s#:][^:]*:)")
_RE_ADRECA = re.compile(r"\b[a-z][a-z0-9+.\-]*://\S+", re.I)
# Negreta, cursiva, les dues (`***`) i ressaltat d'Obsidian (`==`, que no és el `{== ==}` de CriticMarkup).
_RE_NEGRETA = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
# La cursiva és d'un sol signe: `**x**` no ho és (abans es pintava en cursiva en lloc de negreta).
_RE_CURSIVA = re.compile(r"(?<![*_\w])([*_])(?![*_\s])(.+?)(?<![*_\s])\1(?![*_\w])")
_RE_NEGRETA_CURSIVA = re.compile(r"(?<!\*)\*\*\*(?=[^\s*])(.+?)(?<=[^\s*])\*\*\*(?!\*)")
_RE_RESSALTAT = re.compile(r"(?<![{=])==(?=[^\s=])(.+?)(?<=[^\s=])==(?![}=])")
_RE_PER_FER = re.compile(r"\bTODO\b|\[\?\]")  # els que avisa la compilació (§13)

# Imatges `![[…]]` sota la línia (`01 - Format.md`, §6 bis): com a molt, aquesta part de
# l'alçada de l'editor (sempre es veuen senceres), i un espai d'una quarta part de línia damunt.
FRACCIO_ALCADA_IMATGE = 0.6
ESPAI_IMATGE = 0.25
MAX_IMATGES_EN_MEMORIA = 48

# Una capçalera més llarga que això no es plega (seria un fitxer sense tancar el `---`).
MAX_LINIES_CAPCALERA = 500

# La mida dels `#` amagats dels títols: no ocupen gairebé gens, i el títol queda alineat a l'esquerra.
MIDA_AMAGAT = 0.1
# La dels signes de format amagats (`**`, `==`…), un píxel: per sota d'un píxel, Qt triga desenes
# de segons a maquetar `==` i `--` (mesurat amb PySide6 6.12, 2026-12-06).
MIDA_AMAGAT_FORMAT = 1.0

# Propietat dels formats on el corrector no ha de mirar (codi, enllaços…).
NO_CORREGIR = QTextFormat.Property.UserProperty + 1

# Formats dels trossos amagats dels enllaços que es recorden (n'hi ha un per text amagat).
MAX_FORMATS_ENLLAC = 5000


def espaiat_amagat(text: str, font: QFont) -> float:
    """L'espaiat de lletra (negatiu, en píxels) que fa que `text`, amb la lletra de `font` a
    `MIDA_AMAGAT_FORMAT` punts, no ocupi gairebé res. Amb la lletra petita sola, un enllaç de
    100 caràcters deixaria un forat d'uns 60 píxels; així, de 0 a un parell (mesurat amb set
    lletres, monoespaiades i proporcionals, també amb escala 1,5 i 2; mai negatiu, que
    superposaria el text del voltant)."""
    f = QFont(font)
    f.setPointSizeF(MIDA_AMAGAT_FORMAT)
    return -QFontMetricsF(f).horizontalAdvance(text) / len(text) if text else 0.0


def _barreja(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        round(a.red() * (1 - t) + b.red() * t),
        round(a.green() * (1 - t) + b.green() * t),
        round(a.blue() * (1 - t) + b.blue() * t),
    )


def es_comentari_d_escena(bloc: QTextBlock) -> bool:
    """Si la línia és el comentari de metadades d'una escena: just sota el `###`, o amb una sola
    línia buida entremig (§5)."""
    if not bloc.text().lstrip().startswith("<!--"):
        return False
    dalt = bloc.previous()
    if dalt.isValid() and not dalt.text().strip():
        dalt = dalt.previous()
    m = _RE_TITOL.match(dalt.text()) if dalt.isValid() and dalt.userState() not in (YAML, CODI) else None
    return m is not None and len(m.group(1)) == 3


def _a_qt(text: str, columna: int) -> int:
    """La columna de Python, en UTF-16, com compta Qt: un 📅 n'ocupa dues."""
    return len(text[:columna].encode("utf-16-le")) // 2


def _de_qt(text: str, columna: int) -> int:
    return len(text.encode("utf-16-le")[: 2 * columna].decode("utf-16-le", "ignore"))


class Ressaltador(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.tocats: int | None = None
        self.corrector: Diccionari | None = None
        # Els `#` dels títols, amagats fora de la línia del cursor (la de `bloc_cursor`, que posa l'editor).
        self.amaga_titols = False
        # Els signes de negreta, cursiva i ressaltat (`**`, `*`, `_`, `==`), igual.
        self.amaga_format = False
        # La part dels enllaços `[text](destí)` que no és el text, llevat de l'enllaç del cursor
        # (la posició al document la dona `posicio_cursor`, que posa l'editor).
        self.amaga_enllacos = False
        self.posicio_cursor: Callable[[], int] | None = None
        self._formats_enllac: dict[tuple[str, str], QTextCharFormat] = {}
        self._signes: list[tuple[int, int]] = []  # els d'aquesta línia, que `_en_linia` apunta
        self.bloc_cursor = -1
        # Si un `estat:` no és a la llista del projecte: se subratlla (el posa la finestra).
        self.estat_desconegut: Callable[[str], bool] | None = None
        # Si els títols de nivell 3 són escenes (un capítol); sense, ho són (el posa l'editor).
        self.te_escenes: Callable[[], bool] | None = None
        self._text_amb_dobles: str | None = None  # vegeu `setFormat`
        self.actualitza_colors()

    def actualitza_colors(self) -> None:
        pal = QApplication.palette()
        text = pal.color(QPalette.ColorRole.Text)
        fons = pal.color(QPalette.ColorRole.Base)
        enllac = pal.color(QPalette.ColorRole.Link)
        fosc = fons.lightness() < 128

        def fmt(color=None, negreta=False, cursiva=False, ratllat=False, fons_=None, mono=False, corregir=True):
            f = QTextCharFormat()
            if not corregir:
                f.setProperty(NO_CORREGIR, True)
            if color is not None:
                f.setForeground(color)
            if negreta:
                f.setFontWeight(QFont.Weight.Bold)
            if cursiva:
                f.setFontItalic(True)
            if ratllat:
                f.setFontStrikeOut(True)
            if fons_ is not None:
                f.setBackground(fons_)
            if mono:
                f.setFontFamilies([QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()])
            return f

        propis = temes.colors_editor()  # els del tema, si en té (un de l'usuari)
        atenuat = _barreja(text, fons, 0.55)
        verd = propis.get("afegit", QColor("#5fbf6f" if fosc else "#1f7a33"))
        vermell = QColor("#e57373" if fosc else "#b3261e")
        groc = propis.get("ressalt", _barreja(QColor("#f2c94c"), fons, 0.6))
        accent = _barreja(enllac, text, 0.25)

        def c(clau, defecte):
            return propis.get(clau, defecte)

        self.vermell = c("vermell", vermell)
        self.f_signe = fmt(c("signe", atenuat), corregir=False)
        self.f_yaml = fmt(c("yaml", atenuat), mono=True, corregir=False)
        self.f_yaml_clau = fmt(c("yaml_clau", _barreja(text, fons, 0.35)), mono=True, corregir=False)
        self.f_comentari = fmt(c("comentari", atenuat), cursiva=True, corregir=False)
        self.f_codi = fmt(c("codi", _barreja(text, fons, 0.25)), mono=True, corregir=False)
        self.f_adreca = fmt(c("adreca", atenuat), corregir=False)
        self.f_titol = fmt(propis.get("titol"), negreta=True)
        self.f_escena = fmt(c("escena", accent), negreta=True)
        # Els nivells que tenen color al tema; els altres, `format_titol`.
        self.f_titols = {n: fmt(propis[clau], negreta=True) for n in range(1, 7) if (clau := f"titol{n}") in propis}
        self.f_enllac = fmt(enllac, corregir=False)
        self.f_text_enllac = fmt(enllac)  # el text d'un enllaç plegat: és prosa, es corregeix
        self.f_etiqueta = fmt(c("etiqueta", accent), corregir=False)
        self.f_afegit = fmt(verd)
        self.f_tret = fmt(c("tret", vermell), ratllat=True)
        self.f_ressalt = fmt(propis.get("ressalt_text"), fons_=groc)
        self.f_nota_revisio = fmt(propis.get("ressalt_text", atenuat), cursiva=True, fons_=groc)
        self.f_per_fer = fmt(self.vermell, negreta=True, corregir=False)  # TODO i [?]
        self.f_negreta = fmt(propis.get("negreta"), negreta=True)
        self.f_cursiva = fmt(propis.get("cursiva"), cursiva=True)
        self.f_negreta_cursiva = fmt(propis.get("negreta"), negreta=True, cursiva=True)
        self.f_amagat = fmt(QColor(0, 0, 0, 0), corregir=False)
        self.f_amagat.setFontPointSize(MIDA_AMAGAT)
        self.f_amagat_format = fmt(QColor(0, 0, 0, 0), corregir=False)
        self.f_amagat_format.setFontPointSize(MIDA_AMAGAT_FORMAT)
        self._formats_enllac.clear()
        self.rehighlight()

    def format_titol(self, nivell: int) -> QTextCharFormat:
        """El d'un títol, segons el nivell. En un capítol, el 3 és sempre el d'una escena."""
        if nivell != 3:
            return self.f_titols.get(nivell, self.f_titol)
        if self.te_escenes is None or self.te_escenes():
            return self.f_escena
        return self.f_titols.get(3, self.f_escena)

    # -- ressaltat per línia

    def highlightBlock(self, text: str) -> None:
        # El darrer bloc que s'ha tornat a ressaltar (l'editor revisa les separacions del voltant;
        # el ressaltador va endavant, i el primer és el del canvi).
        self.tocats = self.currentBlock().blockNumber()
        self._text_amb_dobles = text if self.currentBlock().length() - 1 != len(text) else None
        self._ressalta(text)
        if not text.strip() and self.currentBlockState() != YAML:  # la capçalera plegada la governa l'editor
            # La separació s'amaga aquí, abans que Qt maqueti la línia: obrir un llibre
            # no s'ha de maquetar dues vegades. Les línies del voltant, a l'editor.
            bloc = self.currentBlock()
            visible = not es_separacio(bloc, self.document().documentLayout().bloc_nou, self.currentBlockState())
            if bloc.isVisible() != visible:
                bloc.setVisible(visible)

    # Tot el ressaltat compta en caràcters de Python, i Qt, en UTF-16: un emoji (🔴) n'ocupa dos. Es
    # tradueix aquí, i només a les línies que en tenen.

    def setFormat(self, inici: int, llargada: int, f: QTextCharFormat) -> None:
        if (text := self._text_amb_dobles) is not None:
            fi = _a_qt(text, inici + llargada)
            inici = _a_qt(text, inici)
            llargada = fi - inici
        super().setFormat(inici, llargada, f)

    def format(self, columna: int) -> QTextCharFormat:
        return super().format(columna if self._text_amb_dobles is None else _a_qt(self._text_amb_dobles, columna))

    def _ressalta(self, text: str) -> None:
        anterior = self.previousBlockState()
        bloc = self.currentBlock().blockNumber()

        if anterior == YAML or (bloc == 0 and text.rstrip() == "---"):
            self._yaml(text, bloc)
            return
        if anterior == CODI:
            self.setFormat(0, len(text), self.f_codi)
            self.setCurrentBlockState(NORMAL if _RE_BLOC_CODI.match(text) else CODI)
            return
        if _RE_BLOC_CODI.match(text):
            self.setFormat(0, len(text), self.f_codi)
            self.setCurrentBlockState(CODI)
            return

        self.setCurrentBlockState(NORMAL)
        m = _RE_TITOL.match(text)
        if m:
            self.setFormat(0, len(text), self.format_titol(len(m.group(1))))
            self.setFormat(0, len(m.group(1)), self.f_signe)
        plegats = self._enllacos_plegats(text) if self.amaga_enllacos else ()
        for e in plegats:  # abans de `_en_linia`, perquè una negreta del text s'hi vegi
            self.setFormat(e.inici + 1, e.fi_text - e.inici - 1, self.f_text_enllac)
        self._en_linia(text)
        self._multilinia(text, anterior)
        self._corregeix(text)
        if self.estat_desconegut is not None and es_comentari_d_escena(self.currentBlock()):
            self._marca_estat(text, escena=True)
        if m and self.amaga_titols and bloc != self.bloc_cursor and m.group(2).strip():
            # Els `#` i l'espai que els separa del títol (si només hi ha `#`, es veuen).
            self.setFormat(0, len(m.group(1)) + 1, self.f_amagat)
        if self.amaga_format and bloc != self.bloc_cursor:
            for inici, llargada in self._signes:
                self.setFormat(inici, llargada, self.f_amagat_format)
        for e in plegats:
            self.setFormat(e.inici, 1, self._format_amagat(text[e.inici]))
            self.setFormat(e.fi_text, e.fi - e.fi_text, self._format_amagat(text[e.fi_text:e.fi]))

    def _enllacos_plegats(self, text: str) -> list[fmt.TramEnllac]:
        """Els enllaços de la línia que es pleguen: tots menys el del cursor, que hi és a
        dins o a tocar (`[` … `)`, els dos extrems inclosos: si no, Retrocés o Supr
        esborrarien un signe que no es veu)."""
        trams = fmt.enllacos_md(text)
        if trams and self.posicio_cursor is not None:
            columna = self.posicio_cursor() - self.currentBlock().position()
            if self._text_amb_dobles is not None:
                columna = _de_qt(text, columna) if columna >= 0 else -1
            trams = [e for e in trams if not e.inici <= columna <= e.fi]
        return trams

    def _format_amagat(self, text: str) -> QTextCharFormat:
        """El format d'un tros amagat d'un enllaç: transparent, d'un punt i amb l'espaiat que
        fa que no ocupi res (`espaiat_amagat`; un per text i lletra, i es recorden)."""
        font = self.document().defaultFont()
        clau = (font.key(), text)
        f = self._formats_enllac.get(clau)
        if f is None:
            if len(self._formats_enllac) >= MAX_FORMATS_ENLLAC:
                self._formats_enllac.clear()
            f = QTextCharFormat(self.f_amagat_format)
            f.setFontLetterSpacingType(QFont.SpacingType.AbsoluteSpacing)
            f.setFontLetterSpacing(espaiat_amagat(text, font))
            self._formats_enllac[clau] = f
        return f

    def pot_amagar(self, text: str, titols: bool = True, format_: bool = True, enllacos: bool = False) -> bool:
        """Si la línia pot tenir signes que s'amaguen quan el cursor no hi és: els `#` d'un
        títol (`titols`), els de format (`format_`; una aproximació, de pressa) o enllaços
        (`enllacos`)."""
        if titols:
            m = _RE_TITOL.match(text)
            if m and m.group(2).strip():
                return True
        if enllacos and "](" in text:
            return True
        return format_ and ("*" in text or "_" in text or "==" in text)

    def te_amagats(self, text: str) -> bool:
        """`pot_amagar` amb el que ara s'amaga."""
        return self.pot_amagar(text, self.amaga_titols, self.amaga_format)

    def _corregeix(self, text: str) -> None:
        if self.corrector is None:
            return
        # És el bucle més calent en obrir un document gran: primer el diccionari
        # (amb memòria cau), i el format només per a les poques paraules dolentes.
        es_correcta = self.corrector.es_correcta
        for m in RE_PARAULA.finditer(text):
            if es_correcta(m.group()):
                continue
            inici = m.start()
            f = self.format(inici)
            if f.property(NO_CORREGIR):
                continue
            f.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
            f.setUnderlineColor(self.vermell)
            self.setFormat(inici, m.end() - inici, f)

    def _yaml(self, text: str, bloc: int) -> None:
        if bloc > 0 and _RE_TANCA_YAML.match(text):
            self.setFormat(0, len(text), self.f_yaml)
            self.setCurrentBlockState(NORMAL)
            return
        self.setFormat(0, len(text), self.f_yaml)
        m = _RE_CLAU_YAML.match(text)
        if m:
            self.setFormat(0, m.end(), self.f_yaml_clau)
            self._marca_estat(text)
        self.setCurrentBlockState(YAML)

    def _marca_estat(self, text: str, escena: bool = False) -> None:
        """Un estat que no és a la llista del projecte, subratllat com una falta."""
        if self.estat_desconegut is None:
            return
        tram = vals.tram_estat(text, escena)
        if tram is None or not self.estat_desconegut(tram[2]):
            return
        inici, fi = tram[:2]
        f = self.format(inici)
        f.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
        f.setUnderlineColor(self.vermell)
        self.setFormat(inici, fi - inici, f)

    def _marca(self, inici, fi, f, signe_inici=0, signe_fi=0):
        self.setFormat(inici, fi - inici, f)
        if signe_inici:
            self.setFormat(inici, signe_inici, self.f_signe)
        if signe_fi:
            self.setFormat(fi - signe_fi, signe_fi, self.f_signe)

    def _en_linia(self, text: str) -> None:
        signes = self._signes = []
        if "*" in text or "_" in text:
            negretes = []
            for m in _RE_NEGRETA.finditer(text):
                self._marca(m.start(), m.end(), self.f_negreta, 2, 2)
                signes += ((m.start(), 2), (m.end() - 2, 2))
                negretes.append(m.span())
            for m in _RE_CURSIVA.finditer(text):
                if any(a < m.start() and m.end() < b for a, b in negretes):
                    self._marca(m.start(), m.end(), self.f_negreta_cursiva, 1, 1)  # dins d'una negreta
                else:
                    self._marca(m.start(), m.end(), self.f_cursiva, 1, 1)
                signes += ((m.start(), 1), (m.end() - 1, 1))
            for m in _RE_NEGRETA_CURSIVA.finditer(text):
                self._marca(m.start(), m.end(), self.f_negreta_cursiva, 3, 3)
                signes += ((m.start(), 3), (m.end() - 3, 3))
        if "==" in text:
            for m in _RE_RESSALTAT.finditer(text):
                self._marca(m.start(), m.end(), self.f_ressalt, 2, 2)
                signes += ((m.start(), 2), (m.end() - 2, 2))
        if "#" in text:  # les regles d'`etiquetes.py` (§30), les de Phileas
            for m in etiquetes.RE_ETIQUETA.finditer(text):
                if etiquetes.es_valid(m.group("nom")):
                    self.setFormat(m.start(), m.end() - m.start(), self.f_etiqueta)
        for m in _RE_ADRECA.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self.f_adreca)
        for m in re.finditer(r"`[^`]+`", text):
            self._marca(m.start(), m.end(), self.f_codi, 1, 1)
        for m in re.finditer(r"!?\[\[[^\[\]\n]+?\]\]", text):
            obre = 3 if m.group(0).startswith("!") else 2
            self._marca(m.start(), m.end(), self.f_enllac, obre, 2)
        for m in re.finditer(r"\[\^[^\]\s]+\]", text):
            self.setFormat(m.start(), m.end() - m.start(), self.f_signe)
        for patro, f in (
            (r"\{\+\+.*?\+\+\}", self.f_afegit),
            (r"\{--.*?--\}", self.f_tret),
            (r"\{==.*?==\}", self.f_ressalt),
            (r"\{>>.*?<<\}", self.f_nota_revisio),
        ):
            for m in re.finditer(patro, text):
                self._marca(m.start(), m.end(), f, 3, 3)
        for m in _RE_PER_FER.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self.f_per_fer)
        for m in re.finditer(r"\{~~(.*?)~>(.*?)~~\}", text):
            self._marca(m.start(1) - 3, m.end(1) + 2, self.f_tret, 3, 2)
            self._marca(m.start(2), m.end(), self.f_afegit, 0, 3)

    def _multilinia(self, text: str, anterior: int) -> None:
        """Comentaris `<!-- -->` i notes `%% %%`, que poden ocupar diverses línies."""
        pos = 0
        estat = anterior if anterior in (COMENTARI, NOTA) else NORMAL
        while pos <= len(text):
            if estat == NORMAL:
                cands = [(text.find("<!--", pos), COMENTARI, "-->", 4), (text.find("%%", pos), NOTA, "%%", 2)]
                cands = [c for c in cands if c[0] >= 0]
                if not cands:
                    break
                inici, estat, tanca, llarg = min(cands)
                cerca_des_de = inici + llarg
            else:
                inici = pos
                tanca = "-->" if estat == COMENTARI else "%%"
                cerca_des_de = pos
            fi = text.find(tanca, cerca_des_de)
            if fi < 0:
                self.setFormat(inici, len(text) - inici, self.f_comentari)
                self.setCurrentBlockState(estat)
                return
            fi += len(tanca)
            self.setFormat(inici, fi - inici, self.f_comentari)
            estat, pos = NORMAL, fi
        self.setCurrentBlockState(NORMAL)


_RE_LLISTA_O_TAULA = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s|^\s*\|")


def _tipus_bloc(bloc) -> int:
    """El tipus de Phileas (`paragrafs.tipus`) d'una línia de l'editor, amb l'estat del ressaltador."""
    estat = bloc.userState()
    if estat == YAML:
        return pg.META
    t = pg.tipus(bloc.text(), pg.Estat(comencat=True))
    if pg.base(t) == pg.OBRE_CODI:
        return pg.OBRE_CODI if estat == CODI else pg.TANCA_CODI
    return pg.CODI if estat == CODI else t


def _buit(bloc, nou: int) -> bool:
    """Una línia buida; la que s'acaba de crear amb Retorn (`nou`) compta com a text."""
    return not bloc.text().strip() and bloc.blockNumber() != nou


def es_separacio(bloc, nou: int = -1, estat: int | None = None) -> bool:
    """Si la línia és la separació entre dos paràgrafs (`01 - Format.md`, §4 bis).

    És la primera línia buida després d'un bloc amb text, si després de les línies
    buides en ve un altre amb què no va unit. L'editor no la mostra. Les altres
    línies buides d'una tirada són línies buides de debò, i es veuen.
    """
    if not _buit(bloc, nou) or (bloc.userState() if estat is None else estat) in (YAML, CODI):
        return False
    anterior = bloc.previous()
    if not anterior.isValid() or _buit(anterior, nou):
        return False
    seguent = bloc.next()
    while seguent.isValid() and _buit(seguent, nou):
        seguent = seguent.next()
    if not seguent.isValid():
        return False  # només hi ha línies buides fins al final
    if _prosa(anterior) and _prosa(seguent) and not anterior.text().endswith(("  ", "\\")):
        return True  # el cas de cada dia: dos paràgrafs, sense classificar-los
    return not pg.unides(_tipus_bloc(anterior), _tipus_bloc(seguent))


_NO_PROSA = frozenset("-*+0123456789>|<`~=\t")


def _prosa(bloc) -> bool:
    """Una línia que segur que no va unida a cap altra (ni llista, ni cita, ni taula, ni codi…)."""
    text = bloc.text()
    return bool(text) and text[0] not in _NO_PROSA and not text.startswith("    ") \
        and text.lstrip(" ")[:1] not in _NO_PROSA and bloc.userState() not in (YAML, CODI)


def _lector(font) -> QImageReader:
    """El lector d'una imatge: un fitxer o una de la xarxa (`ImatgeXarxa`, a la memòria). El
    `QBuffer` va amb el lector (`_font`), perquè no s'esborri mentre es llegeix."""
    if isinstance(font, Path):
        return QImageReader(str(font))
    buffer = QBuffer()
    buffer.setData(QByteArray(font.dades))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    lector = QImageReader(buffer)
    lector._font = buffer
    return lector


def _mida_natural(cami) -> tuple[int, int] | None:
    """La mida d'una imatge tal com es veu (girada si la foto ho diu), sense llegir-la sencera."""
    lector = _lector(cami)
    lector.setAutoTransform(True)
    mida = lector.size()
    if not mida.isValid() or mida.isEmpty():
        return None
    if lector.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        mida.transpose()
    return mida.width(), mida.height()


class MaquetacioProsa(QPlainTextDocumentLayout):
    """Separa visualment els paràgrafs sense tocar el text.

    Sota un paràgraf seguit de la separació (la línia buida que l'editor amaga,
    `es_separacio`) s'afegeix un espai: `proporcio` de l'alçada d'una línia
    (1,0 = com si es veiés la línia buida; 0 = res). També entre dues línies de
    text seguides (els fitxers d'una línia per paràgraf), menys a la capçalera
    YAML, als blocs de codi i entre elements de llista o files de taula.

    La línia buida que s'acaba de crear amb Retorn (`bloc_nou`) compta com un
    paràgraf mentre el cursor hi sigui: l'espai hi és des del Retorn i el text no
    salta en escriure'n la primera lletra. Si se'n surt i continua buida, és una
    línia buida de debò.
    """

    def __init__(self, document):
        super().__init__(document)
        self.proporcio = ESPAI_PARAGRAFS / 100
        self.extra = 0.0
        self.bloc_nou = -1  # número del bloc, o -1
        # Les mides de les imatges d'un bloc, per a una amplada de text, o None si no se'n
        # mostren (l'editor la posa: `Editor.mides_imatges`).
        self.imatges: Callable[[object, float], list[tuple[int, int]]] | None = None
        self.actualitza()

    def actualitza(self) -> None:
        self.extra = QFontMetricsF(self.document().defaultFont()).lineSpacing() * self.proporcio
        self.requestUpdate()

    def separa(self, bloc) -> bool:
        seguent = bloc.next()
        if self.extra <= 0 or not seguent.isValid():
            return False
        text, text_seguent = bloc.text(), seguent.text()
        nou = self.bloc_nou
        if not text.strip() and bloc.blockNumber() != nou:
            return False
        if not seguent.isVisible() and not text_seguent.strip():
            return True  # la separació amagada: l'espai és el seu
        if not text_seguent.strip():
            if seguent.blockNumber() != nou:
                return False
            # Després d'un element de llista, el Retorn sol començar-ne un altre.
            if _RE_LLISTA_O_TAULA.match(text):
                return False
        if bloc.userState() in (YAML, CODI) or seguent.userState() in (YAML, CODI):
            return False
        if bloc.blockNumber() == 0 and text.rstrip() == "---":
            return False
        if _prosa(bloc) and _prosa(seguent) and not text.endswith(("  ", "\\")):
            return True
        return not pg.unides(_tipus_bloc(bloc), _tipus_bloc(seguent))  # llistes, cites, taules…

    def alcada_imatges(self, bloc) -> float:
        """L'alçada que ocupen les imatges del bloc, sota el text (0 si no n'hi ha o no es mostren)."""
        if self.imatges is None or "![" not in bloc.text():
            return 0.0
        layout = bloc.layout()
        if layout is None or layout.lineCount() == 0:
            return 0.0
        mides = self.imatges(bloc, layout.lineAt(0).width())
        if not mides:
            return 0.0
        espai = QFontMetricsF(self.document().defaultFont()).lineSpacing() * ESPAI_IMATGE
        return sum(h + espai for _w, h in mides)

    def documentChanged(self, de, tret, afegit):
        super().documentChanged(de, tret, afegit)
        # `QPlainTextDocumentLayout` només avisa que el document ha canviat de mida si canvia el
        # nombre de línies, i l'editor no torna a calcular fins on es pot baixar. Una imatge que
        # apareix, canvia o es resol no en canvia cap: sense l'avís, no s'hi podia arribar.
        if self.imatges is None:
            return
        doc = self.document()
        bloc, darrer = doc.findBlock(de), doc.findBlock(de + afegit)
        while bloc.isValid():
            if "![" in bloc.text():
                self.documentSizeChanged.emit(self.documentSize())
                return
            if bloc == darrer:
                return
            bloc = bloc.next()

    def blockBoundingRect(self, bloc):
        r = super().blockBoundingRect(bloc)  # maqueta el bloc si cal: les línies ja hi són
        if bloc.isVisible():  # un bloc amagat (la capçalera plegada) no fa alçada
            extra = self.alcada_imatges(bloc)
            if self.separa(bloc):
                extra += self.extra
            if extra:
                r.setHeight(r.height() + extra)
        return r


MIDA_NUMEROS = 0.8  # la lletra dels números de línia, respecte de la de l'editor
VORA_NUMEROS = 6  # píxels entre el número i la vora dreta del marge


class MargeLinies(QWidget):
    """Els números de línia, al marge esquerre de l'editor (`Editor.posa_numeros_linia`).

    El número és el de la línia del fitxer (com l'esquema i `_ves_a_linia`): les línies que
    l'editor amaga (la separació entre paràgrafs, la capçalera plegada) no en tenen, i la
    numeració hi salta. Va a l'altura de la primera línia de pantalla del paràgraf.
    """

    def __init__(self, editor: "Editor"):
        super().__init__(editor)
        self.editor = editor
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def font_numeros(self) -> QFont:
        font = QFont(self.editor.font())
        font.setPointSizeF(max(6.0, font.pointSizeF() * MIDA_NUMEROS))
        return font

    def amplada(self) -> int:
        """L'amplada que necessiten els números del document (com a mínim, de dues xifres)."""
        xifres = max(2, len(str(self.editor.blockCount())))
        return math.ceil(QFontMetricsF(self.font_numeros()).horizontalAdvance("9") * xifres) + 2 * VORA_NUMEROS

    def numeros(self, dalt: float, baix: float) -> list[tuple[int, float]]:
        """(número de línia, línia de base) dels paràgrafs visibles entre `dalt` i `baix`."""
        ed = self.editor
        resultat = []
        desplacament = ed.contentOffset()
        bloc = ed.firstVisibleBlock()
        while bloc.isValid():
            geometria = ed.blockBoundingGeometry(bloc).translated(desplacament)
            if geometria.top() > baix:
                break
            layout = bloc.layout()
            if bloc.isVisible() and geometria.bottom() >= dalt and layout is not None and layout.lineCount():
                linia = layout.lineAt(0)
                resultat.append((bloc.blockNumber() + 1, geometria.top() + linia.y() + linia.ascent()))
            bloc = bloc.next()
        return resultat

    def paintEvent(self, event) -> None:
        ed = self.editor
        pintor = QPainter(self)
        pintor.setFont(self.font_numeros())
        mides = QFontMetricsF(pintor.font())
        apagat = ed.palette().color(QPalette.ColorRole.PlaceholderText)
        actual = ed.palette().color(QPalette.ColorRole.Text)
        del_cursor = ed.textCursor().blockNumber() + 1
        dreta = self.width() - VORA_NUMEROS
        for numero, base in self.numeros(event.rect().top(), event.rect().bottom()):
            text = str(numero)
            pintor.setPen(actual if numero == del_cursor else apagat)
            pintor.drawText(QPointF(dreta - mides.horizontalAdvance(text), base), text)
        pintor.end()


class Editor(QPlainTextEdit):
    """L'editor. Torna el text tal com és, espais no separables inclosos."""

    escriptura_bloquejada = Signal()
    afegeix_al_diccionari = Signal(str)
    font_canviada = Signal()  # per desar la preferència
    enllac_seguit = Signal(object, bool)  # l'`Enllac` del Ctrl+clic; True amb Maj (al panell de consulta)
    url_seguit = Signal(str)  # una adreça de fora (Ctrl+clic o botó dret), per al navegador
    idea_demanada = Signal()  # «Crea una idea…» del menú contextual
    portar_demanat = Signal()  # «Porta la selecció al projecte…» del menú contextual (§22)

    def __init__(self, parent=None):
        super().__init__(parent)
        # La capçalera YAML plegada: (primer, darrer) bloc amagat, o None si es veu.
        self.plega_capcalera = False
        self._plegat: tuple[int, int] | None = None
        self._resum_plegat = ""
        self.menu_marques: QMenu | None = None  # el menú Marques, també al menú contextual
        # Si és activa, el menú contextual ofereix crear una idea (amb la selecció, si n'hi ha).
        self.accio_idea: QAction | None = None
        self.accions_escena: list[QAction] = []  # Escena nova, Divideix l'escena… (la finestra)
        self.te_escenes: Callable[[], bool] | None = None  # si el document en té (un capítol)
        self.accio_lectura: QAction | None = None  # llegir el document al panell de consulta
        self.accio_exporta: QAction | None = None  # exportar el document (docx, odt…)
        self.accio_obre_editor: QAction | None = None  # al panell de consulta: el document, a l'editor
        self.menu_plantilla: QMenu | None = None  # aplicar una plantilla a la fitxa o la nota (§19 quater)
        # El candau (tancar o obrir el capítol, `tancat: si`): l'acció, si el document és un capítol.
        self.accio_candau: Callable[[], QAction | None] | None = None
        # Si torna cert, el menú contextual ofereix portar la selecció al projecte (el document és
        # una nota del vault; la finestra el posa).
        self.pot_portar: Callable[[], bool] | None = None
        # El submenú «Cerca a Internet» per a un text seleccionat (o None, si no n'hi ha cap
        # cercador); la finestra el posa (§23).
        self.menu_cerca: Callable[[str, QWidget], QMenu | None] | None = None
        # El text que s'escriu si s'hi deixa el que s'arrossega (l'enllaç a un fitxer del vault),
        # o None si no és cosa seva; la finestra el posa. `_deixable` és el de l'arrossegament d'ara.
        self.text_per_deixar: Callable[[QMimeData], str | None] | None = None
        self._deixable: str | None = None
        # Imatges `![[…]]` sota la línia (§6 bis): el fitxer d'un destí (la finestra el posa;
        # el resol com un Ctrl+clic), o None si no és una imatge o no es troba.
        self.resol_imatge: Callable[[str], Path | None] | None = None
        # Imatges `![text](destí)`: el fitxer (relatiu al document) o, d'una adreça, la imatge
        # llegida de la xarxa (`ImatgeXarxa`), o None si no n'hi ha (o encara no ha arribat).
        self.resol_imatge_md: Callable[[str], object | None] | None = None
        self.mostra_imatges = False
        # Per destí: `desti` (un `![[…]]`) o ("md", desti) (un `![](…)`).
        self._imatges_resoltes: dict[object, object | None] = {}
        self._mides_naturals: dict[object, tuple[int, int] | None] = {}
        self._pixmaps: OrderedDict[tuple, QPixmap | None] = OrderedDict()
        self._te_imatges = False  # el document en té alguna de visible (per refer-les si cal)
        self._alcada_imatges = 0
        # Un document nou amb la maquetació ja posada: si es canvia la d'un document
        # que ja és a l'editor, l'editor no li passa l'amplada i les línies no s'ajusten.
        document = QTextDocument(self)
        self.maquetacio = MaquetacioProsa(document)
        document.setDocumentLayout(self.maquetacio)
        self.setDocument(document)
        document.contentsChange.connect(self._refa_bloc_anterior)
        self._refent = False
        self.columna = COLUMNA_CARACTERS
        self._amplada_caracter: tuple[str, float] = ("", 0.0)  # (QFont.key(), píxels)
        self._posant_marges = False
        self.marge_linies: MargeLinies | None = None  # els números de línia, si es mostren
        # El fons gràfic del tema: el que s'ha de pintar (o None) i la imatge, feta un sol cop.
        self.mostra_fons_grafic = True
        self._grafic: FonsGrafic | None = None
        self._imatge_fons: QPixmap | None = None
        self._mida_fons: tuple[QSize, float] | None = None
        self._xifres = 0  # les del darrer recompte, per refer l'amplada del marge si canvien
        self.font_per_defecte = QFont(self.font())
        # Una mica més gran que la del sistema, per llegir còmodament: 11 pt → 13 pt.
        self.font_per_defecte.setPointSize(round(max(self.font_per_defecte.pointSizeF(), 11) * 1.15))
        self.posa_font(self.font_per_defecte)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # la prosa no es desplaça de costat
        self.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.setStyleSheet("QPlainTextEdit { background: palette(base); }")
        self.document().setDocumentMargin(24)
        self.ressaltador = Ressaltador(self.document())
        self.ressaltador.te_escenes = lambda: self.te_escenes is None or self.te_escenes()
        # L'enllaç desplegat perquè hi ha el cursor: (bloc, columna del `[`), o None.
        self._enllac_obert: tuple[int, int] | None = None
        self._sense_cursor = False  # mentre es posa un text nou, el cursor no compta
        self.ressaltador.posicio_cursor = lambda: -1 if self._sense_cursor else self.textCursor().position()
        # Després del ressaltador, que ja haurà posat l'estat (codi, YAML) de les línies canviades.
        document.contentsChange.connect(self._canvi_separacions)
        self._pos_anterior = 0
        self._t_neteja = QTimer(self, singleShot=True, interval=0)
        self._t_neteja.timeout.connect(self._neteja_bloc_nou)
        self._bloc_deixat = -1
        self.tipografia = True
        self.maquina_escriure = False
        self.maquina_mode = SALT
        self.enfocament = False
        self._sel_enfocament: list[QTextEdit.ExtraSelection] = []
        self._sel_cerca: list[QTextEdit.ExtraSelection] = []
        self._coincidencies: list[tuple[int, int]] = []
        self._inicis_coincidencies: list[int] = []
        self._coincidencia_actual: int | None = None
        # En desplaçar-se, el ressaltat es refà després, no des de dins del senyal:
        # setExtraSelections pot moure la barra i tornar-hi a entrar (Qt peta).
        self._t_visibles = QTimer(self, singleShot=True, interval=0)
        self._t_visibles.timeout.connect(self._ressalta_visibles)
        self.verticalScrollBar().valueChanged.connect(
            lambda: (self._coincidencies or self._sel_cerca) and self._t_visibles.start()
        )
        self.cursorPositionChanged.connect(self._cursor_mogut)
        # Suggeriments d'enllaços en escriure `[[` (§6 ter). La finestra posa d'on es tria
        # (per al mode i el document del `#`: els candidats i les claus dels documents oberts
        # darrerament, del més recent al més antic) i el destí que s'escriu per a un document
        # (amb `amb_resta`, només el nom: darrere ja hi ha `|` o `#`).
        self.suggeriments: Callable[[str, str], tuple[list, list]] | None = None
        self.enllac_suggerit: Callable[[object, bool], str | None] | None = None
        # Els valors d'un camp de la capçalera (§6 quater): per a la clau i el `tipus` de la nota,
        # els candidats i si el camp és tancat; None si encara no se sap (o no és del vault).
        self.suggeriments_valor: Callable[[str, str], tuple[list, bool] | None] | None = None
        self._valors_tots = False  # la llista s'ha obert sense escriure: hi surten tots
        self._valors_demanats = False  # amb la drecera: també d'un camp que no és tancat
        self.avui: Callable[[], date] = date.today  # per als dies d'una tasca (§34)
        self.llista_suggeriments = LlistaSuggeriments(self.viewport())
        self.llista_suggeriments.itemClicked.connect(lambda _i: self._tria_suggeriment())
        self._candidats_sugg: tuple[tuple, list, list] | None = None  # ((mode, nota), candidats, recents)
        self.verticalScrollBar().valueChanged.connect(
            lambda: self.llista_suggeriments.isHidden() or self.actualitza_suggeriments())
        # La línia de la capçalera amb enllaços que s'ha escrit i encara no s'ha deixat (§2).
        self._linia_enllacos: QTextCursor | None = None
        self._t_cometes = QTimer(self, singleShot=True, interval=0)
        self._t_cometes.timeout.connect(self._posa_cometes_enllacos)
        # Després d'un canvi al text, no des de dins del senyal (es toca la maquetació).
        self._t_plegat = QTimer(self, singleShot=True, interval=0)
        self._t_plegat.timeout.connect(self._actualitza_plegat)
        document.contentsChange.connect(lambda *_a: (self.plega_capcalera or self._plegat) and self._t_plegat.start())

    def text_cru(self) -> str:
        """El text sense cap substitució.

        `toPlainText()` converteix els espais no separables (U+00A0) en espais
        normals, cosa que espatllaria la tipografia (« », xifres); per això es
        llegeix el text en brut i només es converteix el separador de paràgraf.
        """
        return self.document().toRawText().replace(" ", "\n")

    def mostra_cursor_a_dalt(self) -> None:
        """Desplaça la vista perquè la línia del cursor quedi a dalt de tot (un salt a una
        escena). No es pot fer amb el número de paràgraf: la barra de desplaçament compta
        línies de pantalla, i un paràgraf llarg n'ocupa diverses."""
        barra = self.verticalScrollBar()
        barra.setValue(barra.maximum())
        self.ensureCursorVisible()  # des de baix, la línia queda a dalt

    def posa_text(self, text: str) -> None:
        self.maquetacio.bloc_nou = -1  # en obrir un document no hi ha cap Retorn pendent
        self._plegat = None  # els blocs nous es veuen tots
        self._linia_enllacos = None
        self._oblida_imatges()  # un altre document: els destins es tornen a resoldre
        self.ressaltador.bloc_cursor = 0  # on queda el cursor després de setPlainText
        self._sense_cursor, self._enllac_obert = True, None
        try:
            self.setPlainText(text)  # les separacions s'amaguen en el canvi (_canvi_separacions)
        finally:
            self._sense_cursor = False
        self._enllac_del_cursor()
        self.tanca_suggeriments()
        self.document().setModified(False)
        self._t_plegat.stop()
        self._actualitza_plegat()

    # -- capçalera YAML plegada

    def posa_plega_capcalera(self, actiu: bool) -> None:
        """Plega la capçalera YAML: es veu només el primer `---` i, al costat, les claus que hi ha.
        Amb ella es pleguen els enllaços (`posa_amaga_enllacos`).

        És només de la vista (el text no canvia). Mentre el cursor hi és (una cerca, un clic
        al resum, Ctrl+Z), es desplega, i es torna a plegar quan en surt.
        """
        self.plega_capcalera = actiu
        self._actualitza_plegat()
        self.posa_amaga_enllacos(actiu)

    # -- enllaços plegats fins al text

    def posa_amaga_enllacos(self, actiu: bool) -> None:
        """Dels enllaços `[text](destí "títol")` es veu només el text, en el color dels enllaços,
        llevat del que té el cursor a dins o a tocar, que es veu sencer (`01 - Format.md`, §4 ter).
        El text no canvia: només la vista, com els signes de format amagats."""
        r = self.ressaltador
        if r.amaga_enllacos == actiu:
            return
        r.amaga_enllacos = actiu
        self._enllac_obert = self._enllac_del_cursor_ara() if actiu else None
        self._refa_amagats(titols=False, format_=False, enllacos=True)

    def _enllac_del_cursor_ara(self) -> tuple[int, int] | None:
        cursor = self.textCursor()
        bloc = cursor.block()
        columna = _de_qt(bloc.text(), cursor.positionInBlock())
        for e in fmt.enllacos_md(bloc.text()):
            if e.inici <= columna <= e.fi:
                return bloc.blockNumber(), e.inici
        return None

    def _enllac_del_cursor(self) -> None:
        """El cursor s'ha mogut: si ha entrat en un enllaç o n'ha sortit, es tornen a ressaltar
        les línies de l'enllaç que es desplega i del que es plega (només aquestes, sense els
        senyals del document, com els títols)."""
        if not self.ressaltador.amaga_enllacos:
            return
        nou = self._enllac_del_cursor_ara()
        anterior, self._enllac_obert = self._enllac_obert, nou
        if anterior == nou:
            return
        doc = self.document()
        numeros = sorted({e[0] for e in (anterior, nou) if e is not None})
        self._ressalta_sense_avisar([b for n in numeros if (b := doc.findBlockByNumber(n)).isValid()])

    def rang_capcalera(self) -> tuple[int, int] | None:
        """El primer i el darrer bloc de la capçalera, sense el `---` d'obertura (sí el de tancament)."""
        bloc = self.document().firstBlock()
        if bloc.text().rstrip() != "---":
            return None
        bloc = bloc.next()
        while bloc.isValid() and bloc.blockNumber() <= MAX_LINIES_CAPCALERA:
            if _RE_TANCA_YAML.match(bloc.text()):
                return (1, bloc.blockNumber()) if bloc.blockNumber() > 1 else None
            bloc = bloc.next()
        return None

    def capcalera_plegada(self) -> bool:
        return self._plegat is not None

    def _actualitza_plegat(self) -> None:
        rang = self.rang_capcalera() if self.plega_capcalera else None
        if rang is not None and rang[0] <= self.textCursor().blockNumber() <= rang[1]:
            rang = None  # s'hi està escrivint: es veu mentre el cursor hi sigui
        if rang is None and self._plegat is None:
            return
        doc = self.document()
        fins = max(rang[1] if rang else 0, self._plegat[1] if self._plegat else 0)
        canviat = False
        bloc, darrer = doc.firstBlock().next(), doc.firstBlock()
        while bloc.isValid() and bloc.blockNumber() <= fins:
            visible = rang is None or bloc.blockNumber() > rang[1]
            if bloc.isVisible() != visible:
                bloc.setVisible(visible)
                canviat = True
            darrer, bloc = bloc, bloc.next()
        self._plegat = rang
        claus = []
        if rang is not None:
            bloc = doc.firstBlock().next()
            while bloc.isValid() and bloc.blockNumber() < rang[1]:
                if m := _RE_CLAU_YAML.match(bloc.text()):
                    claus.append(m.group(1).rstrip(":").strip())
                bloc = bloc.next()
        self._resum_plegat = "▸ " + (", ".join(claus) if claus else "…")
        if canviat:
            doc.markContentsDirty(0, darrer.position() + darrer.length())
            self.viewport().update()

    def _rect_resum_plegat(self) -> QRect | None:
        """On es pinta el resum de la capçalera plegada, a la dreta del primer `---`."""
        if self._plegat is None:
            return None
        cursor = QTextCursor(self.document().firstBlock())
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        r = self.cursorRect(cursor)
        mides = self.fontMetrics()
        amplada = min(mides.horizontalAdvance(self._resum_plegat) + 8, max(0, self.viewport().width() - r.right() - 16))
        return QRect(r.right() + mides.horizontalAdvance("  "), r.top(), amplada, r.height())

    # -- imatges `![[…]]` sota la línia (§6 bis)

    # -- títols sense els `#` fora de la línia del cursor

    def posa_amaga_titols(self, actiu: bool) -> None:
        """Amaga els `#` dels títols (i l'espai que els segueix) llevat de la línia del cursor,
        com Obsidian. El text no canvia: només la vista. Els `#` amagats fan un punt de mida i
        són transparents, i el títol queda alineat a l'esquerra; en entrar-hi es tornen a veure."""
        r = self.ressaltador
        if r.amaga_titols == actiu:
            return
        r.amaga_titols = actiu
        self._refa_amagats(titols=True, format_=False)

    def posa_amaga_format(self, actiu: bool) -> None:
        """Amaga els signes de negreta, cursiva i ressaltat (`**`, `*`, `_`, `==`) llevat de la
        línia del cursor, com els `#` dels títols (`01 - Format.md`, §4 ter)."""
        r = self.ressaltador
        if r.amaga_format == actiu:
            return
        r.amaga_format = actiu
        self._refa_amagats(titols=False, format_=True)

    def _refa_amagats(self, titols: bool, format_: bool, enllacos: bool = False) -> None:
        r = self.ressaltador
        r.bloc_cursor = self.textCursor().blockNumber()
        bloc, blocs = self.document().firstBlock(), []
        while bloc.isValid():
            if bloc.userState() not in (YAML, CODI) and r.pot_amagar(bloc.text(), titols, format_, enllacos):
                blocs.append(bloc)
            bloc = bloc.next()
        self._ressalta_sense_avisar(blocs)

    def _titol_del_cursor(self) -> None:
        """El cursor ha canviat de línia: els `#` de la que deixa s'amaguen i els de la nova es veuen.

        Només es tornen a ressaltar aquestes dues línies, i només si són títols. Amb els senyals
        del document blocats: el text no ha canviat, i el desat, el recompte o la cerca no s'han
        d'assabentar de res. La maquetació sí que es refà (no és un senyal del document).
        """
        r = self.ressaltador
        nou = self.textCursor().blockNumber()
        anterior, r.bloc_cursor = r.bloc_cursor, nou
        if anterior == nou:
            return
        doc = self.document()
        self._ressalta_sense_avisar([b for b in (doc.findBlockByNumber(anterior), doc.findBlockByNumber(nou))
                                     if b.isValid() and r.te_amagats(b.text())])

    def _ressalta_sense_avisar(self, blocs) -> None:
        """Torna a ressaltar aquests blocs (només el format, no el text) sense els senyals del document."""
        if not blocs:
            return
        r, doc = self.ressaltador, self.document()
        tocats = r.tocats
        doc.blockSignals(True)
        try:
            for bloc in blocs:
                r.rehighlightBlock(bloc)
        finally:
            doc.blockSignals(False)
            r.tocats = tocats

    def posa_mostra_imatges(self, actiu: bool) -> None:
        """Mostra (o deixa de mostrar) les imatges `![[…]]` sota la línia on són. El text no
        canvia: només la vista."""
        if actiu == self.mostra_imatges:
            return
        self.mostra_imatges = actiu
        self.maquetacio.imatges = self.mides_imatges if actiu else None
        self._alcada_imatges = self._alcada_maxima_imatge()
        self._refa_imatges(tots=True)

    def refresca_imatges(self) -> None:
        """Torna a buscar i llegir les imatges (un fitxer nou, mogut o canviat)."""
        self._oblida_imatges()
        self._refa_imatges(tots=True)

    def _oblida_imatges(self) -> None:
        self._imatges_resoltes.clear()
        self._mides_naturals.clear()
        self._pixmaps.clear()
        self._te_imatges = False

    def _refa_imatges(self, tots: bool = False) -> None:
        """Torna a maquetar els blocs amb un `![`: les imatges hi han de fer més o menys alçada."""
        if not tots and not self._te_imatges:
            return
        doc = self.document()
        bloc = doc.firstBlock()
        while bloc.isValid():
            if "![" in bloc.text():
                doc.markContentsDirty(bloc.position(), bloc.length())
            bloc = bloc.next()
        self.viewport().update()

    def _alcada_maxima_imatge(self) -> int:
        linia = QFontMetricsF(self.font()).lineSpacing()
        return int(max(self.viewport().height() * FRACCIO_ALCADA_IMATGE, 4 * linia))

    def _imatges_del_bloc(self, bloc) -> list[tuple[object, tuple[int, int], tuple[int | None, int | None]]]:
        """Les imatges que es mostren d'un bloc, `![[…]]` i `![](…)` en l'ordre del text: (fitxer o
        `ImatgeXarxa`, mida natural, mida demanada)."""
        if self.resol_imatge is None or bloc.userState() in (YAML, CODI):
            return []
        text = bloc.text()
        trobades = []  # (on és, clau, mida demanada), en l'ordre del text
        for e in de_la_linia(text):
            if not e.adjunt or e.seccio is not None or tipus_de(e.desti) != IMATGE:
                continue
            if e.desti not in self._imatges_resoltes:
                cami = self.resol_imatge(e.desti)
                self._imatges_resoltes[e.desti] = cami if cami is not None and cami.is_file() else None
            trobades.append((e.inici, e.desti, e.text))
        if self.resol_imatge_md is not None and "](" in text:
            for m in img.markdown(text):
                clau = ("md", m.desti)
                if clau not in self._imatges_resoltes:
                    font = self.resol_imatge_md(m.desti)
                    if font is None and m.de_la_xarxa:
                        continue  # encara no ha arribat: quan arribi, `imatge_arribada`
                    self._imatges_resoltes[clau] = font
                trobades.append((m.inici, clau, m.mida))
        resultat = []
        for _on, clau, mida in sorted(trobades, key=lambda t: t[0]):
            cami = self._imatges_resoltes[clau]
            if cami is None:
                continue
            if cami not in self._mides_naturals:
                self._mides_naturals[cami] = _mida_natural(cami)
            natural = self._mides_naturals[cami]
            if natural is not None:
                resultat.append((cami, natural, img.mida_demanada(mida)))
        return resultat

    def imatge_arribada(self, url: str) -> None:
        """Una imatge de la xarxa que ja es pot pintar: si el document la té, s'hi veu."""
        if self.mostra_imatges and url in self.toPlainText():
            self._imatges_resoltes.pop(("md", url), None)
            self._refa_imatges(tots=True)

    def _imatges_amb_mida(self, bloc, amplada: float) -> list[tuple[Path, int, int]]:
        """Les imatges d'un bloc amb la mida amb què es pinten dins d'una columna de text `amplada`."""
        resultat = []
        for cami, natural, demanada in self._imatges_del_bloc(bloc):
            if (m := img.encaixa(natural, demanada, amplada, self._alcada_imatges)) is not None:
                resultat.append((cami, *m))
        if resultat:
            self._te_imatges = True
        return resultat

    def mides_imatges(self, bloc, amplada: float) -> list[tuple[int, int]]:
        """Per a la maquetació: només les mides."""
        return [(w, h) for _c, w, h in self._imatges_amb_mida(bloc, amplada)]

    def _pixmap(self, cami: Path, w: int, h: int) -> QPixmap | None:
        dpr = self.devicePixelRatioF()
        clau = (cami, w, h, dpr)
        if clau in self._pixmaps:
            self._pixmaps.move_to_end(clau)
            return self._pixmaps[clau]
        lector = _lector(cami)
        lector.setAutoTransform(True)
        fisica = QSize(max(1, round(w * dpr)), max(1, round(h * dpr)))
        if lector.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
            fisica.transpose()  # la mida s'aplica abans de girar-la
        lector.setScaledSize(fisica)
        imatge = lector.read()
        pixmap = None
        if not imatge.isNull():
            pixmap = QPixmap.fromImage(imatge)
            pixmap.setDevicePixelRatio(dpr)
        self._pixmaps[clau] = pixmap
        while len(self._pixmaps) > MAX_IMATGES_EN_MEMORIA:
            self._pixmaps.popitem(last=False)
        return pixmap

    def _pinta_imatges(self, rect: QRect) -> None:
        pintor = None
        espai = QFontMetricsF(self.document().defaultFont()).lineSpacing() * ESPAI_IMATGE
        vora = self.palette().color(QPalette.ColorRole.Mid)
        desplacament = self.contentOffset()
        bloc = self.firstVisibleBlock()
        while bloc.isValid():
            geometria = self.blockBoundingGeometry(bloc).translated(desplacament)
            if geometria.top() > rect.bottom():
                break
            if bloc.isVisible() and "![" in bloc.text() and geometria.bottom() >= rect.top():
                layout = bloc.layout()
                if layout is not None and layout.lineCount():
                    primera, darrera = layout.lineAt(0), layout.lineAt(layout.lineCount() - 1)
                    x = geometria.left() + primera.x()
                    y = geometria.top() + darrera.y() + darrera.height()
                    for cami, w, h in self._imatges_amb_mida(bloc, primera.width()):
                        y += espai
                        destinacio = QRectF(x + img.esquerra(primera.width(), w), y, w, h)
                        if destinacio.intersects(QRectF(rect)) and (pixmap := self._pixmap(cami, w, h)):
                            if pintor is None:
                                pintor = QPainter(self.viewport())
                            pintor.drawPixmap(destinacio.topLeft(), pixmap)
                            pintor.setPen(vora)
                            pintor.drawRect(destinacio.adjusted(-0.5, -0.5, 0.5, 0.5))
                        y += h
            bloc = bloc.next()
        if pintor is not None:
            pintor.end()

    # -- fons gràfic (§33)

    def posa_fons_grafic(self, actiu: bool) -> None:
        """Mostra el fons gràfic del tema, si en té, o el fons llis."""
        if actiu != self.mostra_fons_grafic:
            self.mostra_fons_grafic = actiu
            self._actualitza_fons()

    def _actualitza_fons(self) -> None:
        abans = self._grafic
        self._grafic = (temes.fons_grafic() or None) if self.mostra_fons_grafic else None
        self._imatge_fons = None  # també pot haver canviat el color del fons
        if (abans is None) != (self._grafic is None):
            if self._grafic is not None:
                self.updateRequest.connect(self._desplacat_amb_fons)
            else:
                self.updateRequest.disconnect(self._desplacat_amb_fons)
        if abans is not None or self._grafic is not None:
            self.update()
            self.viewport().update()

    def _desplacat_amb_fons(self, _rect: QRect, dy: int) -> None:
        # En desplaçar-se, Qt mou els píxels que ja hi ha: el fons, que és fix, s'ha de repintar.
        if dy:
            self.viewport().update()

    def _pinta_fons(self, giny: QWidget, origen: QPoint) -> None:
        """Pinta a `giny` (l'editor o el viewport, que és a `origen`) el tros de fons que li toca:
        la columna de text és al viewport, i els marges, a l'editor."""
        densitat = self.devicePixelRatioF()
        imatge = self._imatge_fons
        if imatge is None or self._mida_fons != (self.size(), densitat):
            imatge = self._imatge_fons = fons_mod.pinta(
                self.size(), densitat, self.palette().color(QPalette.ColorRole.Base), self._grafic)
            self._mida_fons = (self.size(), densitat)
        pintor = QPainter(giny)
        pintor.drawPixmap(-origen, imatge)
        pintor.end()

    def paintEvent(self, event) -> None:
        if self._grafic is not None:
            self._pinta_fons(self.viewport(), self.viewport().pos())
        super().paintEvent(event)
        if self.mostra_imatges and self._te_imatges:
            self._pinta_imatges(event.rect())
        rect = self._rect_resum_plegat()
        if rect is None or not rect.intersects(event.rect()):
            return
        pintor = QPainter(self.viewport())
        pintor.setFont(self.font())
        pintor.setPen(self.palette().color(QPalette.ColorRole.PlaceholderText))
        text = self.fontMetrics().elidedText(self._resum_plegat, Qt.TextElideMode.ElideRight, rect.width())
        pintor.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
        pintor.end()

    @staticmethod
    def _columna(cursor: QTextCursor) -> tuple[str, int]:
        """El text del bloc del cursor i la columna, en caràcters de Python (Qt compta en
        UTF-16: un emoji en val dues)."""
        text = cursor.block().text()
        return text, _de_qt(text, cursor.positionInBlock())

    def enllac_a(self, cursor: QTextCursor, fins_al_final: bool = True) -> Enllac | None:
        """L'enllaç `[[…]]` on és `cursor`, o None."""
        return a_la_columna(*self._columna(cursor), fins_al_final)

    def url_a(self, cursor: QTextCursor) -> str | None:
        """L'adreça de fora (`[text](https://…)`, `<https://…>` o `https://…`) del caràcter
        que hi ha després de `cursor`, o None (§4 ter)."""
        return fmt.url_a(*self._columna(cursor))

    def _url_al_punt(self, punt: QPoint) -> str | None:
        cursor = self.cursorForPosition(punt)
        # El caràcter de sota el ratolí: si el punt és a la meitat dreta, el cursor ja és després.
        if cursor.positionInBlock() > 0 and self.cursorRect(cursor).center().x() > punt.x():
            cursor.movePosition(QTextCursor.MoveOperation.Left)
        return self.url_a(cursor)

    def enllac_al_cursor(self) -> Enllac | None:
        return self.enllac_a(self.textCursor())

    def _enllac_al_punt(self, punt: QPoint) -> Enllac | None:
        return self.enllac_a(self.cursorForPosition(punt), fins_al_final=False)

    def mouseMoveEvent(self, event) -> None:
        super().mouseMoveEvent(event)
        punt = event.position().toPoint()
        sobre = (event.modifiers() & Qt.KeyboardModifier.ControlModifier and not event.buttons()
                 and (self._enllac_al_punt(punt) is not None or self._url_al_punt(punt) is not None))
        forma = Qt.CursorShape.PointingHandCursor if sobre else Qt.CursorShape.IBeamCursor
        if self.viewport().cursor().shape() != forma:
            self.viewport().setCursor(forma)

    # -- deixar-hi un fitxer del vault (l'enllaç, §19)

    def dragEnterEvent(self, event) -> None:
        self._deixable = None
        if self.text_per_deixar is not None and not self.isReadOnly():
            self._deixable = self.text_per_deixar(event.mimeData())
        super().dragEnterEvent(event)

    def dragLeaveEvent(self, event) -> None:
        self._deixable = None
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        deixable = self._deixable
        super().dropEvent(event)
        self._deixable = None
        if deixable is not None and event.isAccepted():
            # Una còpia, no un moviment: l'arbre no ha de creure que la fila ha marxat.
            event.setDropAction(Qt.DropAction.CopyAction)

    def posicio_visible(self, posicio: int) -> int:
        """On s'escriu el que es deixa a `posicio`: si és en una línia amagada, al final del
        paràgraf de davant (la separació) o just després de la capçalera plegada."""
        bloc = self.document().findBlock(posicio)
        if bloc.isVisible():
            return posicio
        plegat = self._plegat
        if plegat is None or not plegat[0] <= bloc.blockNumber() <= plegat[1]:
            anterior = bloc.previous()
            while anterior.isValid() and not anterior.isVisible():
                anterior = anterior.previous()
            if anterior.isValid():
                return anterior.position() + anterior.length() - 1
        seguent = bloc.next()
        while seguent.isValid() and not seguent.isVisible():
            seguent = seguent.next()
        return seguent.position() if seguent.isValid() else posicio

    def canInsertFromMimeData(self, source) -> bool:
        return self._deixable is not None or super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source) -> None:
        self._insereix_mime(source)
        self._apunta_enllacos()

    def _insereix_mime(self, source) -> None:
        if self._deixable is None:
            if not self._enganxa_enllac(source):
                super().insertFromMimeData(source)
            return
        # QPlainTextEdit ja ha posat el cursor on s'ha deixat, dins d'un sol pas de desfer.
        cursor = self.textCursor()
        cursor.setPosition(self.posicio_visible(cursor.position()))
        cursor.insertText(self._deixable)
        self.setTextCursor(cursor)
        self.setFocus()

    def _enganxa_enllac(self, source) -> bool:
        """Un URL enganxat sobre text seleccionat (d'una línia) en fa l'enllaç `[text](url)` (§4 ter)."""
        cursor = self.textCursor()
        if not cursor.hasSelection() or not source.hasText() or not fmt.es_url(source.text()) \
                or self.document().findBlock(cursor.anchor()) != cursor.block() \
                or cursor.block().userState() in (YAML, CODI) or fmt.es_url(cursor.selectedText()):
            return False
        cursor.beginEditBlock()
        cursor.insertText(fmt.enllac(cursor.selectedText(), source.text()))
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        return True

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            enllac = self._enllac_al_punt(event.position().toPoint())
            if enllac is not None:  # Ctrl+clic: es segueix l'enllaç, el cursor no es mou
                self.enllac_seguit.emit(enllac, bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
                return
            url = self._url_al_punt(event.position().toPoint())
            if url is not None:  # una adreça de fora, amb el navegador
                self.url_seguit.emit(url)
                return
        rect = self._rect_resum_plegat()
        if rect is not None and event.button() == Qt.MouseButton.LeftButton and rect.contains(event.position().toPoint()):
            # Un clic al resum hi entra: el cursor a la primera clau, i es desplega.
            cursor = QTextCursor(self.document().firstBlock().next())
            self.setTextCursor(cursor)
            return
        super().mousePressEvent(event)

    def posa_corrector(self, corrector: Diccionari | None) -> None:
        if corrector is not self.ressaltador.corrector:
            self.ressaltador.corrector = corrector
            self.ressaltador.rehighlight()

    def contextMenuEvent(self, event) -> None:
        executa(self.menu_contextual(event.pos()), event.globalPos())

    def menu_contextual(self, pos) -> QMenu:
        """El menú del botó dret a `pos`: el de Qt, amb els suggeriments del corrector, crear
        una idea (amb la selecció, si n'hi ha), visualitzar el document al panell de consulta o exportar-lo (al panell, obrir-lo a l'editor),
        cercar la selecció a Internet, les marques i, al final, tancar o obrir el capítol (el candau,
        `tancat: si`; no tanca el document)."""
        menu = self.createStandardContextMenu(pos)
        incorrecta = self._paraula_incorrecta_a(pos)
        if incorrecta is not None:
            inici, fi, paraula = incorrecta
            primera = menu.actions()[0] if menu.actions() else None
            noves: list[QAction] = []
            suggeriments = self.ressaltador.corrector.suggeriments(paraula)
            for s in suggeriments:
                a = QAction(s, menu)
                f = a.font()
                f.setBold(True)
                a.setFont(f)
                a.setEnabled(not self.isReadOnly())
                a.triggered.connect(lambda _=False, s=s: self._substitueix(inici, fi, s))
                noves.append(a)
            if not suggeriments:
                buit = QAction(_("(cap suggeriment)"), menu)
                buit.setEnabled(False)
                noves.append(buit)
            afegeix = QAction(_("Afegeix «{}» al diccionari").format(paraula), menu)
            afegeix.triggered.connect(lambda: self.afegeix_al_diccionari.emit(paraula))
            ignora = QAction(_("Ignora «{}»").format(paraula), menu)
            ignora.triggered.connect(lambda: self._ignora(paraula))
            noves += [afegeix, ignora]
            menu.insertActions(primera, noves)
            menu.insertSeparator(primera)
        url = self._url_al_punt(pos)
        if url is not None:  # l'enllaç de fora on s'ha fet clic, a dalt de tot
            primera = menu.actions()[0] if menu.actions() else None
            obre = QAction(_("&Obre l'enllaç al navegador"), menu)
            obre.triggered.connect(lambda: self.url_seguit.emit(url))
            copia = QAction(_("Copia l'&adreça de l'enllaç"), menu)
            copia.triggered.connect(lambda: QApplication.clipboard().setText(url))
            menu.insertActions(primera, [obre, copia])
            menu.insertSeparator(primera)
        if self.accio_idea is not None and self.accio_idea.isEnabled():
            menu.addSeparator()
            text = _("Crea una &idea amb aquest text…") if self.textCursor().hasSelection() else _("Crea una &idea…")
            menu.addAction(text, self.idea_demanada.emit)
        if self.textCursor().hasSelection() and self.pot_portar is not None and self.pot_portar():
            menu.addAction(_("&Porta la selecció al projecte…"), self.portar_demanat.emit)
        # Escenes (§27): actuen sobre el cursor, com des del menú Projecte.
        te_escenes = not self.isReadOnly() and (self.te_escenes is None or self.te_escenes())
        escenes = [a for a in self.accions_escena if a.isEnabled()] if te_escenes else []
        if escenes:
            menu.addSeparator()
            menu.addActions(escenes)
        # El document sencer: llegir-lo al panell de consulta i exportar-lo.
        sencer = [a for a in (self.accio_obre_editor, self.accio_lectura, self.accio_exporta)
                  if a is not None and a.isEnabled() and a.isVisible()]
        if sencer:
            menu.addSeparator()
            menu.addActions(sencer)
        if self.menu_plantilla is not None and self.menu_plantilla.isEnabled() and not self.isReadOnly():
            if not sencer:
                menu.addSeparator()
            menu.addMenu(self.menu_plantilla)
        if self.textCursor().hasSelection() and self.menu_cerca is not None:
            cerca = self.menu_cerca(self.textCursor().selectedText(), menu)
            if cerca is not None:
                menu.addSeparator()
                menu.addMenu(cerca)
        if self.menu_marques is not None:
            menu.addSeparator()
            menu.addMenu(self.menu_marques)
        if self.accio_candau is not None and (candau := self.accio_candau()) is not None and candau.isEnabled():
            menu.addSeparator()
            menu.addAction(candau)
        return menu

    def _paraula_incorrecta_a(self, pos) -> tuple[int, int, str] | None:
        if self.ressaltador.corrector is None:
            return None
        cursor = self.cursorForPosition(pos)
        bloc = cursor.block()
        columna, text = cursor.positionInBlock(), bloc.text()
        for inici, fi, paraula in paraules(text):
            inici, fi = _a_qt(text, inici), _a_qt(text, fi)
            if inici <= columna <= fi:
                if self._es_incorrecta(bloc, inici, paraula):
                    return bloc.position() + inici, bloc.position() + fi, paraula
                return None
        return None

    def _es_incorrecta(self, bloc, inici: int, paraula: str) -> bool:
        for rang in bloc.layout().formats():
            if rang.start <= inici < rang.start + rang.length and rang.format.property(NO_CORREGIR):
                return False
        return not self.ressaltador.corrector.es_correcta(paraula)

    def _substitueix(self, inici: int, fi: int, text: str) -> None:
        cursor = QTextCursor(self.document())
        cursor.setPosition(inici)
        cursor.setPosition(fi, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(text)

    def _ignora(self, paraula: str) -> None:
        if self.ressaltador.corrector is not None:
            self.ressaltador.corrector.afegeix(paraula)
            self.ressaltador.rehighlight()

    # -- separació entre paràgrafs

    def posa_espai_paragrafs(self, percentatge: int) -> None:
        """Espai entre paràgrafs, en percentatge de l'alçada d'una línia (0: cap)."""
        if self.maquetacio.proporcio == percentatge / 100:
            return
        self.maquetacio.proporcio = percentatge / 100
        self.maquetacio.actualitza()
        doc = self.document()
        doc.markContentsDirty(0, doc.characterCount())

    def _refa_blocs(self, numero: int) -> None:
        """Torna a maquetar el bloc i l'anterior (la separació depèn de tots dos)."""
        doc = self.document()
        self._refent = True
        try:
            for n in (numero - 1, numero):
                bloc = doc.findBlockByNumber(n)
                if bloc.isValid():
                    doc.markContentsDirty(bloc.position(), bloc.length())
        finally:
            self._refent = False

    def _posa_bloc_nou(self, numero: int) -> None:
        anterior = self.maquetacio.bloc_nou
        if anterior == numero:
            return
        self.maquetacio.bloc_nou = numero
        for n in (anterior, numero):
            if n >= 0:
                self._refa_blocs(n)
                self._actualitza_separacions(n - 1, n + 1)
        if anterior >= 0 and numero < 0:
            self._bloc_deixat = anterior
            self._t_neteja.start()

    def _refa_bloc_anterior(self, posicio: int, _trets: int, _afegits: int) -> None:
        """Si una línia passa a ser buida o deixa de ser-ho, la separació de
        l'anterior canvia; Qt només torna a maquetar el bloc que ha canviat."""
        if self._refent:
            return
        anterior = self.document().findBlock(posicio).previous()
        if anterior.isValid():
            self._refent = True
            try:
                self.document().markContentsDirty(anterior.position(), anterior.length())
            finally:
                self._refent = False

    # -- separació de paràgrafs (01 - Format.md, §4 bis)

    def _actualitza_separacions(self, desde: int, fins: int) -> None:
        """Amaga les separacions entre els blocs `desde` i `fins` (números) i mostra la resta."""
        doc = self.document()
        nou = self.maquetacio.bloc_nou
        bloc = doc.findBlockByNumber(max(0, desde))
        if not bloc.isValid():
            return
        primer = darrer = None
        while bloc.isValid() and bloc.blockNumber() <= fins:
            # La capçalera plegada la governa _actualitza_plegat.
            plegat = self._plegat is not None and self._plegat[0] <= bloc.blockNumber() <= self._plegat[1]
            if not plegat:
                visible = not es_separacio(bloc, nou)
                if bloc.isVisible() != visible:
                    bloc.setVisible(visible)
                    if primer is None:
                        primer = bloc.previous() if bloc.previous().isValid() else bloc
                    darrer = bloc
            bloc = bloc.next()
        if primer is not None:
            self._refent = True
            try:
                doc.markContentsDirty(primer.position(), darrer.position() + darrer.length() - primer.position())
            finally:
                self._refent = False
            self.viewport().update()

    def _canvi_separacions(self, posicio: int, _trets: int, afegits: int) -> None:
        """Després d'un canvi, les separacions de les línies buides just abans i just després.

        Les del tros canviat ja les ha posat el ressaltador; les del voltant depenen
        de les línies del costat, que potser no s'han tornat a ressaltar.
        """
        if self._refent:
            return
        doc = self.document()
        inici = doc.findBlock(posicio)
        fi = doc.findBlock(posicio + afegits)
        if not fi.isValid():
            fi = doc.lastBlock()
        desde = inici
        while desde.previous().isValid() and not desde.previous().text().strip():
            desde = desde.previous()
        fins = fi
        while fins.next().isValid() and not fins.next().text().strip():
            fins = fins.next()
        tocats = self.ressaltador.tocats
        self.ressaltador.tocats = None
        if tocats is not None and tocats > fi.blockNumber():
            # El ressaltador ha continuat (un ``` obre un bloc de codi): la tirada de després d'on ha acabat.
            fins = doc.findBlockByNumber(tocats)
            while fins.next().isValid() and not fins.next().text().strip():
                fins = fins.next()
            self._actualitza_separacions(tocats, fins.blockNumber())
            fins = fi
            while fins.next().isValid() and not fins.next().text().strip():
                fins = fins.next()
        self._actualitza_separacions(desde.blockNumber(), inici.blockNumber())
        self._actualitza_separacions(fi.blockNumber(), fins.blockNumber())

    def _neteja_bloc_nou(self) -> None:
        """Si se surt de la línia nova d'un Retorn sense escriure-hi res, en queda una línia buida.

        Retorn al final d'un paràgraf que en té un altre a sota deixa la separació a
        cada costat de la línia nova. Si s'hi escriu, és un paràgraf; si no, en queda
        una sola línia buida, com a Phileas. Al final del document, tot torna a ser com
        abans del Retorn. Va en el mateix pas de desfer que el Retorn.
        """
        numero, self._bloc_deixat = self._bloc_deixat, -1
        doc = self.document()
        bloc = doc.findBlockByNumber(numero)
        if not bloc.isValid() or bloc.text().strip() or self.maquetacio.bloc_nou >= 0 or bloc.position() == 0:
            return
        seguent = bloc.next()
        while seguent.isValid() and not seguent.text().strip():
            seguent = seguent.next()
        anterior = bloc.previous()
        if seguent.isValid():
            if bloc.next().text().strip():
                return  # a sota hi ha text sense separació (l'estil d'una línia per paràgraf)
            treu = 1  # la separació de sota sobra
        elif not anterior.text() and es_separacio(anterior, numero):
            treu = 2  # el Retorn al final del darrer paràgraf
        else:
            return
        if bloc.position() - treu < 0:
            return
        cursor = QTextCursor(doc)
        cursor.joinPreviousEditBlock()
        cursor.setPosition(bloc.position() - treu)
        cursor.setPosition(bloc.position(), QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.endEditBlock()

    def _retorn(self, event: QKeyEvent) -> bool:
        """Retorn entre paràgrafs escriu la separació (dos salts de línia). Torna si l'ha fet."""
        if event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier
                                | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier):
            return False
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.removeSelectedText()
        bloc = cursor.block()
        text, columna = self._columna(cursor)
        abans, despres = text[:columna], text[columna:]
        tipus = _tipus_bloc(bloc)
        if pg.base(tipus) in (pg.LLISTA, pg.CITA) and self._retorn_llista(cursor):
            cursor.endEditBlock()
            self.setTextCursor(cursor)
            self.ensureCursorVisible()
            return True
        units = pg.base(tipus) in (pg.META, pg.CODI, pg.OBRE_CODI, pg.LLISTA, pg.CITA, pg.TAULA, pg.SAGNAT) \
            or tipus & pg.SALT_DUR and cursor.atBlockEnd()
        salt = "\n" if units or not abans.strip() else "\n\n"
        if not despres.strip():
            # La línia nova quedarà buida: compta com a text des d'ara, perquè no es prengui per la separació.
            self._posa_bloc_nou(bloc.blockNumber() + len(salt))
        cursor.insertText(salt)
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
        return True

    def _retorn_llista(self, cursor: QTextCursor) -> bool:
        """Retorn en un element de llista o una cita (`01 - Format.md`, §4 ter): l'element següent,
        amb la marca (i els números de sota posats al dia); en un element buit, s'acaba."""
        bloc = cursor.block()
        r = llistes.retorn(*self._columna(cursor))
        if r is None:
            return False
        if r.acaba:
            # Es treu la marca; si hi havia llista a sobre, la línia buida és la separació i se
            # segueix a sota, fora de la llista.
            cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(r.linia)
            if not r.linia and bloc.previous().isValid() and bloc.previous().text().strip():
                cursor.insertText("\n")
                self._posa_bloc_nou(cursor.blockNumber())
            return True
        cursor.insertText(r.insereix)
        nou = cursor.block()
        anterior = llistes.marca(nou.text())
        if anterior is None:
            return True  # una cita: no hi ha números
        linies, b = [], nou.next()
        while b.isValid() and b.text().strip():
            linies.append(b)
            b = b.next()
        for i, llargada, marca in llistes.renumera(anterior, [b.text() for b in linies]):
            c = QTextCursor(linies[i])
            c.setPosition(linies[i].position() + llargada, QTextCursor.MoveMode.KeepAnchor)
            c.insertText(marca)
        return True

    def _treu_marca(self) -> bool:
        """Retrocés just després de la marca d'un element o del prefix d'una cita la treu sencera (§4 ter)."""
        cursor = self.textCursor()
        if cursor.hasSelection() or cursor.block().userState() in (YAML, CODI):
            return False
        tros = llistes.treu_marca(*self._columna(cursor))
        if tros is None:
            return False
        inici = cursor.block().position()
        cursor.setPosition(inici + tros[0])
        cursor.setPosition(inici + tros[1], QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        self.setTextCursor(cursor)
        return True

    def _sagna(self, enrere: bool) -> bool:
        """Tab i Maj+Tab en un element de llista: el fica dins de l'anterior o el treu (§4 ter)."""
        cursor = self.textCursor()
        bloc = cursor.block()
        if bloc.userState() in (YAML, CODI) or llistes.marca(bloc.text()) is None \
                or self.document().findBlock(cursor.anchor()) != bloc:
            return False
        primer = bloc
        while primer.previous().isValid() and primer.previous().text().strip():
            primer = primer.previous()
        blocs, b = [], primer
        while b.isValid() and b.text().strip():
            blocs.append(b)
            b = b.next()
        i = bloc.blockNumber() - primer.blockNumber()
        abans = [b.text() for b in blocs]
        noves = llistes.sagna(abans, i, enrere)
        if noves is None:
            return True  # no es pot: el Tab no escriu cap tabulació enmig d'una llista
        columna = cursor.positionInBlock()
        marca_vella = llistes.marca(abans[i]).llargada
        marca_nova = llistes.marca(noves[i]).llargada
        nova_columna = max(marca_nova, columna + marca_nova - marca_vella)
        c = QTextCursor(self.document())
        c.beginEditBlock()
        for b, vell, nou in zip(blocs, abans, noves):
            if vell != nou:
                c.setPosition(b.position())
                c.setPosition(b.position() + b.length() - 1, QTextCursor.MoveMode.KeepAnchor)
                c.insertText(nou)
        c.endEditBlock()
        cursor = QTextCursor(self.document().findBlockByNumber(primer.blockNumber() + i))
        cursor.setPosition(cursor.block().position() + nova_columna)
        self.setTextCursor(cursor)
        return True

    def _parella(self, c: str) -> bool:
        """Un signe de parella amb text seleccionat l'embolcalla; `[[` es tanca sol (§4 ter)."""
        cursor = self.textCursor()
        bloc = cursor.block()
        if bloc.userState() in (YAML, CODI):
            return False
        if cursor.hasSelection():
            parella = fmt.embolcall(c, self.tipografia)
            if parella is None or self.document().findBlock(cursor.anchor()) != bloc:
                return False
            inici, fi = cursor.selectionStart(), cursor.selectionEnd()
            text = cursor.selectedText()
            obre, tanca = parella
            cursor.beginEditBlock()
            cursor.insertText(obre + text + tanca)
            cursor.endEditBlock()
            cursor.setPosition(inici + len(obre))
            cursor.setPosition(fi + len(obre), QTextCursor.MoveMode.KeepAnchor)
            self.setTextCursor(cursor)
            return True
        linia, columna = self._columna(cursor)
        accio = fmt.tecla_enllac(linia[:columna], linia[columna:], c)
        if accio is None:
            return False
        if accio == fmt.SALTA:
            cursor.movePosition(QTextCursor.MoveOperation.Right)
        else:
            cursor.insertText(accio)
            cursor.movePosition(QTextCursor.MoveOperation.Left, n=len(accio) - 1)
        self.setTextCursor(cursor)
        return True

    def _esborra_parell_enllac(self) -> bool:
        cursor = self.textCursor()
        if cursor.hasSelection() or cursor.block().userState() in (YAML, CODI):
            return False
        text, columna = self._columna(cursor)
        if not fmt.esborra_parell_enllac(text[:columna], text[columna:]):
            return False
        cursor.beginEditBlock()
        cursor.deleteChar()
        cursor.deletePreviousChar()
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        return True

    def commuta_format(self, signe: str) -> None:
        """Ctrl+B i Ctrl+I: posa o treu `**` o `*` a la selecció (o a la paraula), en un pas de desfer."""
        if self.isReadOnly():
            self.escriptura_bloquejada.emit()
            return
        cursor = self.textCursor()
        bloc = cursor.block()
        if self.document().findBlock(cursor.anchor()) != bloc or bloc.userState() in (YAML, CODI):
            return  # d'una línia a una altra, el format no es pot partir bé
        text = bloc.text()
        inici, fi = (_de_qt(text, p - bloc.position()) for p in (cursor.selectionStart(), cursor.selectionEnd()))
        c = fmt.commuta(text, inici, fi, signe)
        cursor.beginEditBlock()
        cursor.setPosition(bloc.position() + _a_qt(text, c.inici))
        cursor.setPosition(bloc.position() + _a_qt(text, c.fi), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(c.text)
        cursor.endEditBlock()
        text = bloc.text()  # el nou: la selecció hi compta
        cursor.setPosition(bloc.position() + _a_qt(text, c.sel_inici))
        cursor.setPosition(bloc.position() + _a_qt(text, c.sel_fi), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)

    def _normalitza_llista(self) -> None:
        """`1.- ` i `1- ` a l'inici d'una línia es tornen `1. ` (§4 ter), en un pas de desfer propi."""
        cursor = self.textCursor()
        if cursor.hasSelection() or cursor.block().userState() in (YAML, CODI):
            return
        text, columna = self._columna(cursor)
        n = llistes.normalitza(text[:columna])
        if n is None:
            return
        cursor.beginEditBlock()
        cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, n.llargada)
        cursor.insertText(n.text)
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    def _apunta_enllacos(self) -> None:
        """S'ha escrit a la línia del cursor: si és de la capçalera i té enllaços, en sortir-ne
        es mirarà si els falten les cometes."""
        cursor = self.textCursor()
        if "[[" in cursor.block().text() and cursor.block().userState() == YAML:
            self._linia_enllacos = QTextCursor(cursor.block())

    def _posa_cometes_enllacos(self) -> None:
        """`llocs: [[A]][[B]]` es torna `llocs: ["[[A]]", "[[B]]"]` en sortir de la línia (§2), en
        un pas de desfer propi. Només una línia que s'acaba d'escriure, i no després de desfer
        (Ctrl+Z torna el que s'havia escrit, i es podria refer)."""
        lloc = self._linia_enllacos
        if lloc is None or lloc.blockNumber() == self.textCursor().blockNumber():
            return
        self._linia_enllacos = None
        rang = self.rang_capcalera()
        if self.isReadOnly() or self.document().isRedoAvailable() or rang is None \
                or not rang[0] <= lloc.blockNumber() < rang[1]:
            return
        linies, bloc = [], self.document().firstBlock()
        while bloc.isValid() and bloc.blockNumber() <= rang[1]:
            linies.append(bloc.text() + "\n")
            bloc = bloc.next()
        nova = enllacos_entre_cometes(linies, lloc.blockNumber())
        if nova is None:
            return
        cursor = QTextCursor(lloc.block())
        cursor.beginEditBlock()
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(nova)
        cursor.endEditBlock()

    def _esborra_separacio(self, event: QKeyEvent) -> bool:
        """Retrocés a l'inici d'un paràgraf (o Supr al final) l'ajunta amb l'altre, separació inclosa."""
        cursor = self.textCursor()
        if cursor.hasSelection():
            return False
        bloc = cursor.block()
        if event.key() == Qt.Key.Key_Backspace and cursor.atBlockStart():
            sep = bloc.previous()
        elif event.key() == Qt.Key.Key_Delete and cursor.atBlockEnd():
            sep = bloc.next()
        else:
            return False
        if not sep.isValid() or sep.isVisible() or sep.text():
            return False
        cursor.setPosition(sep.position() - 1)
        cursor.setPosition(sep.position() + 1, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        self.setTextCursor(cursor)
        return True

    def _surt_de_la_separacio(self) -> bool:
        """El cursor no es queda mai a la separació amagada: hi passa per sobre."""
        cursor = self.textCursor()
        bloc = cursor.block()
        if bloc.isVisible() or bloc.text() or not bloc.isValid():
            return False
        endavant = cursor.position() >= self._pos_anterior
        desti = bloc.next() if endavant else bloc.previous()
        if not desti.isValid():
            desti = bloc.previous() if endavant else bloc.next()
        if not desti.isValid():
            return False
        posicio = desti.position() if desti.blockNumber() > bloc.blockNumber() \
            else desti.position() + desti.length() - 1
        mode = QTextCursor.MoveMode.KeepAnchor if cursor.hasSelection() else QTextCursor.MoveMode.MoveAnchor
        cursor.setPosition(posicio, mode)
        self.setTextCursor(cursor)
        return True

    # -- màquina d'escriure i enfocament (P8)

    def posa_maquina_escriure(self, actiu: bool, mode: str | None = None) -> None:
        """La línia on s'escriu no baixa mai fins a baix de la finestra (com a Phileas).

        Amb `SALT`, s'escriu baixant i, quan el cursor passa el `LIMIT_SALT` de
        l'alçada, el text puja d'un cop i el cursor torna al mig. Amb `FIXA`, el
        cursor sempre és al mig. En tots dos casos es pot desplaçar més enllà del
        final, perquè sota el cursor hi hagi espai en blanc.
        """
        self.maquina_escriure = actiu
        if mode in MODES_MAQUINA:
            self.maquina_mode = mode
        self.setCenterOnScroll(actiu)
        if actiu:
            self._recol_loca_maquina()

    def _recol_loca_maquina(self) -> None:
        if self.maquina_mode == FIXA:
            self.centerCursor()
            return
        alcada = self.viewport().height()
        rect = self.cursorRect()
        if rect.top() < 0 or rect.bottom() > alcada * LIMIT_SALT:
            self.centerCursor()

    def posa_enfocament(self, actiu: bool) -> None:
        """El paràgraf del cursor es veu normal i la resta, atenuada."""
        self.enfocament = actiu
        self._actualitza_enfocament()

    def _cursor_mogut(self) -> None:
        if self._surt_de_la_separacio():
            return  # setTextCursor torna a cridar aquest mètode
        self._pos_anterior = self.textCursor().position()
        if self._linia_enllacos is not None:
            self._t_cometes.start()  # no des de dins del senyal: pot ser a mig canvi
        self._revisa_suggeriments()
        if self.marge_linies is not None:
            self.marge_linies.update()  # el número de la línia del cursor, més marcat
        if self.ressaltador.amaga_titols or self.ressaltador.amaga_format:
            self._titol_del_cursor()
        if self.plega_capcalera or self._plegat is not None:
            self._actualitza_plegat()
        if self.ressaltador.amaga_enllacos:
            self._enllac_del_cursor()
        if self.maquetacio.bloc_nou >= 0 and self.textCursor().blockNumber() != self.maquetacio.bloc_nou:
            self._posa_bloc_nou(-1)
        if self.maquina_escriure:
            self._recol_loca_maquina()
        if self.enfocament:
            self._actualitza_enfocament()

    def _paragraf(self) -> tuple[int, int]:
        """Inici i final del paràgraf del cursor.

        Noto tracta cada línia del fitxer com un paràgraf (`01 - Format.md`, §4 bis),
        encara que a la pantalla n'ocupi diverses.
        """
        bloc = self.textCursor().block()
        return bloc.position(), bloc.position() + bloc.length() - 1

    def _aplica_seleccions(self) -> None:
        # Les de la cerca van després: es pinten per sobre de l'enfocament.
        self.setExtraSelections(self._sel_enfocament + self._sel_cerca)

    def _actualitza_enfocament(self) -> None:
        if not self.enfocament:
            if self._sel_enfocament:
                self._sel_enfocament = []
                self._aplica_seleccions()
            return
        pal = self.palette()
        atenuat = temes.colors_editor().get(
            "enfocament", _barreja(pal.color(QPalette.ColorRole.Text), pal.color(QPalette.ColorRole.Base), 0.65))
        inici, fi = self._paragraf()
        seleccions = []
        for a, b in ((0, inici), (fi, self.document().characterCount() - 1)):
            if b <= a:
                continue
            s = QTextEdit.ExtraSelection()
            s.format.setForeground(atenuat)
            s.cursor = QTextCursor(self.document())
            s.cursor.setPosition(a)
            s.cursor.setPosition(b, QTextCursor.MoveMode.KeepAnchor)
            seleccions.append(s)
        self._sel_enfocament = seleccions
        self._aplica_seleccions()

    # -- coincidències de la cerca

    def posa_coincidencies(self, rangs: list[tuple[int, int]], actual: int | None = None) -> None:
        """Ressalta els rangs (posicions del document) i, més fort, el de l'índex `actual`.

        Només es pinten els que es veuen: Qt calcula la geometria de cada selecció
        i, amb milers de coincidències en un llibre gran, cercar es tornaria lent.
        """
        self._coincidencies = rangs
        self._inicis_coincidencies = [a for a, _b in rangs]
        self._coincidencia_actual = actual
        self._ressalta_visibles()

    def _ressalta_visibles(self) -> None:
        rangs = self._coincidencies
        if not rangs and not self._sel_cerca:
            return
        primer = self.firstVisibleBlock()
        darrer = self.cursorForPosition(self.viewport().rect().bottomRight()).block()
        desde = primer.position() if primer.isValid() else 0
        fins = darrer.position() + darrer.length() if darrer.isValid() else self.document().characterCount()
        i0 = max(0, bisect.bisect_left(self._inicis_coincidencies, desde) - 1)
        i1 = bisect.bisect_right(self._inicis_coincidencies, fins)
        pal = self.palette()
        marca = pal.color(QPalette.ColorRole.Highlight)
        suau = _barreja(marca, pal.color(QPalette.ColorRole.Base), 0.7)
        seleccions = []
        for i in range(i0, min(i1, len(rangs))):
            a, b = rangs[i]
            s = QTextEdit.ExtraSelection()
            if i == self._coincidencia_actual:
                s.format.setBackground(marca)
                s.format.setForeground(pal.color(QPalette.ColorRole.HighlightedText))
            else:
                s.format.setBackground(suau)
            s.cursor = QTextCursor(self.document())
            s.cursor.setPosition(min(a, self.document().characterCount() - 1))
            s.cursor.setPosition(min(b, self.document().characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
            seleccions.append(s)
        self._sel_cerca = seleccions
        self._aplica_seleccions()

    # -- tipus de lletra i mida

    def posa_font(self, font: QFont) -> None:
        """Canvia el tipus de lletra i la mida, i recalcula la columna de text."""
        font = QFont(font)
        font.setPointSize(min(MIDA_MAXIMA, max(MIDA_MINIMA, round(font.pointSizeF()))))
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.maquetacio.actualitza()
        if getattr(self, "ressaltador", None) and self.ressaltador.amaga_enllacos:  # l'espaiat depèn de la lletra
            self._refa_amagats(titols=False, format_=False, enllacos=True)
        self._ajusta_marges()
        self.font_canviada.emit()

    def canvia_mida(self, passos: int) -> None:
        """Amplia (+) o redueix (-) la lletra, un punt per pas."""
        font = QFont(self.font())
        # Qt ignora una mida negativa en lloc de retallar-la: es retalla aquí.
        font.setPointSize(min(MIDA_MAXIMA, max(MIDA_MINIMA, round(font.pointSizeF()) + passos)))
        self.posa_font(font)

    def restableix_mida(self) -> None:
        font = QFont(self.font())
        font.setPointSize(self.font_per_defecte.pointSize())
        self.posa_font(font)

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            passos = 1 if event.angleDelta().y() > 0 else -1 if event.angleDelta().y() < 0 else 0
            if passos:
                self.canvia_mida(passos)
            event.accept()
            return
        super().wheelEvent(event)

    def posa_columna(self, caracters: int) -> None:
        """Amplada màxima de la columna de text, en caràcters."""
        self.columna = caracters
        self._ajusta_marges()

    def amplada_caracter(self) -> float:
        """Amplada mitjana d'un caràcter de prosa amb la lletra de l'editor, en píxels."""
        clau = self.font().key()
        if self._amplada_caracter[0] != clau:
            mides = QFontMetricsF(self.font())
            self._amplada_caracter = (clau, mides.horizontalAdvance(MOSTRA_PROSA) / len(MOSTRA_PROSA))
        return self._amplada_caracter[1]

    def _marges_per(self, amplada: int) -> int:
        # La maquetació parteix les línies a l'amplada del viewport menys els marges
        # del document i el cursor: s'hi sumen perquè hi càpiguen `columna` caràcters.
        text = math.ceil(self.amplada_caracter() * self.columna)
        columna = text + 2 * math.ceil(self.document().documentMargin()) + self.cursorWidth()
        return max(0, (amplada - columna) // 2)

    def _posa_marges(self, marge: int) -> bool:
        """Canvia els marges laterals si cal. Torna cert si han canviat."""
        # La barra de desplaçament va fora dels marges i estreny el viewport: es treu
        # del marge dret, i la columna queda al mig de l'editor i amb tota l'amplada.
        barra = self.verticalScrollBar()
        transitoria = self.style().styleHint(QStyle.StyleHint.SH_ScrollBar_Transient, None, barra)
        dret = marge - (barra.width() if barra.isVisibleTo(self) and not transitoria else 0)
        dret = max(0, min(marge, dret))
        esquerre = marge
        if self.marge_linies is not None:
            # Els números van al marge esquerre: si la finestra és estreta, n'hi fan.
            esquerre = max(marge, self.marge_linies.amplada())
        actuals = self.viewportMargins()
        if self._posant_marges or (actuals.left(), actuals.right()) == (esquerre, dret):
            self._situa_marge_linies()
            return False
        self._posant_marges = True  # setViewportMargins torna a cridar resizeEvent
        try:
            self.setViewportMargins(esquerre, 0, dret, 0)
        finally:
            self._posant_marges = False
        self._situa_marge_linies()
        return True

    # -- números de línia

    def posa_numeros_linia(self, actiu: bool) -> None:
        """Mostra (o amaga) el número de cada línia del fitxer al marge esquerre."""
        if actiu == (self.marge_linies is not None):
            return
        if actiu:
            self.marge_linies = MargeLinies(self)
            self._xifres = len(str(self.blockCount()))
            self.updateRequest.connect(self._refa_marge_linies)
            self.blockCountChanged.connect(self._linies_comptades)
            self.marge_linies.show()
        else:
            self.updateRequest.disconnect(self._refa_marge_linies)
            self.blockCountChanged.disconnect(self._linies_comptades)
            self.marge_linies.deleteLater()
            self.marge_linies = None
        self._ajusta_marges()

    def _situa_marge_linies(self) -> None:
        if self.marge_linies is not None:
            r = self.contentsRect()
            self.marge_linies.setGeometry(r.left(), r.top(), self.viewportMargins().left(), r.height())

    def _refa_marge_linies(self, rect: QRect, dy: int) -> None:
        # Cada canvi a la vista (escriure, desplaçar-se, el cursor que parpelleja): només la
        # franja tocada, o tot si s'ha desplaçat.
        if self.marge_linies is None:
            return
        if dy:
            self.marge_linies.update()
        else:
            self.marge_linies.update(0, rect.y(), self.marge_linies.width(), rect.height())

    def _linies_comptades(self, linies: int) -> None:
        if self.marge_linies is None:
            return
        if len(str(linies)) != self._xifres:  # una xifra més o menys: el marge canvia d'amplada
            self._xifres = len(str(linies))
            self._ajusta_marges()
        self.marge_linies.update()

    def _ajusta_marges(self) -> None:
        if self._posa_marges(self._marges_per(self.width())):
            # L'ajust de línia es calcula amb l'amplada del viewport: cal tornar-lo
            # a calcular ara que els marges l'han fet més estret.
            QPlainTextEdit.resizeEvent(self, QResizeEvent(self.size(), self.size()))

    def resizeEvent(self, event) -> None:
        # Primer els marges i després l'ajust de línia, que fa servir l'amplada nova.
        # Amb self.width() i no event.size(): Qt també hi envia els canvis de mida
        # del viewport, que és més estret que l'editor.
        self._posa_marges(self._marges_per(self.width()))
        super().resizeEvent(event)
        if self.mostra_imatges and (alcada := self._alcada_maxima_imatge()) != self._alcada_imatges:
            self._alcada_imatges = alcada  # les imatges limitades per l'alçada canvien de mida
            if self._te_imatges:
                QTimer.singleShot(0, self._refa_imatges)
        if self._coincidencies:
            self._t_visibles.start()
        if self.maquina_escriure:
            self._recol_loca_maquina()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == event.Type.PaletteChange:
            self.colors_canviats()

    def colors_canviats(self) -> None:
        """Torna a treure els colors de la paleta: el ressaltat, l'enfocament i la cerca."""
        self.ressaltador.actualitza_colors()
        self._actualitza_enfocament()
        self._actualitza_fons()
        if self.marge_linies is not None:
            self.marge_linies.update()
        if self._coincidencies:
            self._t_visibles.start()

    # -- suggeriments d'enllaços (§6 ter)

    def _camp_del_cursor(self) -> "vals.Camp | None":
        """El camp d'un sol valor de la capçalera, o del comentari d'una escena, on és el cursor
        (§6 quater)."""
        cursor = self.textCursor()
        if self.suggeriments_valor is None or cursor.hasSelection():
            return None
        if cursor.block().userState() != YAML:
            if cursor.block().userState() == CODI or not es_comentari_d_escena(cursor.block()) \
                    or self.te_escenes is None or not self.te_escenes():
                return None
            return vals.camp_escena(*self._columna(cursor))
        rang = self.rang_capcalera()
        if rang is None or not rang[0] <= cursor.blockNumber() < rang[1]:
            return None
        linies, bloc = [], self.document().firstBlock()
        while bloc.isValid() and bloc.blockNumber() <= rang[1]:
            linies.append(bloc.text() + "\n")
            bloc = bloc.next()
        return vals.camp(linies, cursor.blockNumber(), self._columna(cursor)[1])

    @staticmethod
    def _clau_camp(camp: "vals.Camp") -> tuple:
        return (sg.VALOR, camp.clau, camp.tipus, camp.escena)

    def _revisa_suggeriments(self) -> None:
        """El cursor s'ha mogut: la llista es tanca si ja no és on s'havia obert."""
        cau = self._candidats_sugg
        if cau is not None and cau[0][0] == sg.VALOR:
            camp = self._camp_del_cursor()
            if camp is None or self._clau_camp(camp) != cau[0]:
                self.tanca_suggeriments()
        elif self._de_tasca():
            ctx = self._context_tasca(self._valors_demanats)
            if ctx is None or self._clau_tasca(ctx) != cau[0]:
                self.tanca_suggeriments()
        elif not self.llista_suggeriments.isHidden() and self._context_suggeriments() is None:
            self.tanca_suggeriments()

    def _actualitza_valors(self, camp: "vals.Camp") -> None:
        """La llista amb els valors del camp on és el cursor: tots, o els que casen amb el que
        s'ha escrit. Cap no queda triat, perquè Retorn no canviï un valor nou per un que s'hi
        assembla."""
        llista, clau = self.llista_suggeriments, self._clau_camp(camp)
        if self._candidats_sugg is None or self._candidats_sugg[0] != clau:
            trobat = self.suggeriments_valor(camp.clau, camp.tipus)
            if trobat is None:
                llista.hide()
                return
            self._candidats_sugg = (clau, *trobat)
        _clau, candidats, tancat = self._candidats_sugg
        trobats = []
        if tancat or self._valors_demanats:
            trobats = sg.filtra(candidats, "" if self._valors_tots else camp.escrit, alfabetic=False)
        if not trobats or [s.valor for s in trobats] == [camp.valor]:  # no hi ha res per triar
            llista.hide()
            return
        llista.posa(trobats, tria=False)
        self._situa_suggeriments(_a_qt(self.textCursor().block().text(), camp.inici))

    def _situa_suggeriments(self, columna: int) -> None:
        cursor = QTextCursor(self.textCursor())
        cursor.setPosition(cursor.block().position() + columna)
        self.llista_suggeriments.situa(self.cursorRect(cursor), self.viewport().rect())
        self.llista_suggeriments.show()
        self.llista_suggeriments.raise_()

    def obre_valors(self, demanats: bool = False) -> bool:
        """Tots els valors del camp on és el cursor, sense filtrar pel que ja hi ha: en fer-hi clic
        (només si és tancat) o, amb `demanats`, amb la drecera. Torna si s'ha obert la llista."""
        self.tanca_suggeriments()
        camp = None if self.isReadOnly() else self._camp_del_cursor()
        if camp is None:
            return False
        self._valors_tots, self._valors_demanats = True, demanats
        self._actualitza_valors(camp)
        return not self.llista_suggeriments.isHidden()

    def mostra_suggeriments(self) -> bool:
        """La drecera: els enllaços, dins d'un `[[`, els camps d'una tasca o els valors del camp.
        Torna si n'hi ha."""
        if self._context_suggeriments() is not None:
            self.actualitza_suggeriments(obre=True)
            return not self.llista_suggeriments.isHidden()
        if not self.isReadOnly() and (tasca := self._context_tasca(demanat=True)) is not None:
            self.tanca_suggeriments()
            self._valors_demanats = True
            self._actualitza_tasca(tasca)
            return not self.llista_suggeriments.isHidden()
        return self.obre_valors(demanats=True)

    def _tria_valor(self) -> bool:
        """Escriu el valor triat al camp, en lloc del que hi havia, en un sol pas de desfer."""
        s, camp = self.llista_suggeriments.triat(), self._camp_del_cursor()
        self.tanca_suggeriments()
        if s is None or camp is None:
            return False
        cursor = self.textCursor()
        bloc = cursor.block()
        inici, fi = (_a_qt(bloc.text(), n) for n in (camp.inici, camp.fi))
        cursor.beginEditBlock()
        cursor.setPosition(bloc.position() + inici)
        cursor.setPosition(bloc.position() + fi, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(vals.text_per_escriure(s.valor, camp.escena))
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        return True

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.obre_valors()

    def _context_suggeriments(self) -> "sg.Context | None":
        # També a la capçalera (`per_a: "[[…"`): les cometes que hi faltin es posen en sortir
        # de la línia (`_posa_cometes_enllacos`).
        cursor = self.textCursor()
        if cursor.hasSelection() or cursor.block().userState() == CODI:
            return None
        linia = cursor.block().text()
        ctx = sg.context(linia, _de_qt(linia, cursor.positionInBlock()))
        return ctx and replace(ctx, inici=_a_qt(linia, ctx.inici), fi=_a_qt(linia, ctx.fi))

    def _context_tasca(self, demanat: bool = False) -> "sgt.Context | None":
        """El camp d'una tasca que s'escriu on és el cursor (§34), amb columnes de Python."""
        cursor = self.textCursor()
        if cursor.hasSelection() or cursor.block().userState() in (CODI, YAML):
            return None
        linia = cursor.block().text()
        return sgt.context(linia, _de_qt(linia, cursor.positionInBlock()), demanat)

    @staticmethod
    def _clau_tasca(ctx: "sgt.Context") -> tuple:
        return (sg.TASCA, ctx.fase, ctx.camp, ctx.inici)

    def _de_tasca(self) -> bool:
        return self._candidats_sugg is not None and self._candidats_sugg[0][0] == sg.TASCA

    def _actualitza_tasca(self, ctx: "sgt.Context") -> None:
        linia = self.textCursor().block().text()
        trobats = sgt.proposa(linia, ctx, self.avui())
        if not trobats:
            self.tanca_suggeriments()
            return
        self._candidats_sugg = (self._clau_tasca(ctx), trobats, [])
        self.llista_suggeriments.posa(trobats)
        self._situa_suggeriments(_a_qt(linia, ctx.inici))

    def _tria_tasca(self) -> bool:
        """Escriu el camp o el dia triat, en un sol pas de desfer, i, d'un camp que té valors per
        triar, els ensenya."""
        s, ctx = self.llista_suggeriments.triat(), self._context_tasca(self._valors_demanats)
        self.tanca_suggeriments()
        if s is None or ctx is None:
            return False
        cursor = self.textCursor()
        bloc = cursor.block()
        linia, inici = bloc.text(), bloc.position()
        nova, columna = sgt.tria(linia, ctx, s)
        # Només el tros que canvia.
        i = 0
        while i < min(len(linia), len(nova)) and linia[i] == nova[i]:
            i += 1
        j = 0
        while j < min(len(linia), len(nova)) - i and linia[-1 - j] == nova[-1 - j]:
            j += 1
        cursor.beginEditBlock()
        cursor.setPosition(inici + _a_qt(linia, i))
        cursor.setPosition(inici + _a_qt(linia, len(linia) - j), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(nova[i: len(nova) - j])
        cursor.endEditBlock()
        cursor.setPosition(inici + _a_qt(nova, columna))
        self.setTextCursor(cursor)
        if ctx.fase == sgt.CAMP:
            self.actualitza_suggeriments(obre=True)
        return True

    def actualitza_suggeriments(self, obre: bool = False) -> None:
        """Torna a filtrar la llista amb el que s'ha escrit després de `[[`, i la tanca si el
        cursor ja no hi és. Amb `obre`, la mostra si no es veia (en escriure)."""
        llista = self.llista_suggeriments
        if self.suggeriments is None or self.isReadOnly() or (not obre and llista.isHidden()):
            return
        ctx = self._context_suggeriments()
        if ctx is None:
            tasca = self._context_tasca(self._valors_demanats and self._de_tasca())
            if tasca is not None:
                self._actualitza_tasca(tasca)
                return
            camp = self._camp_del_cursor()
            if camp is None:
                self.tanca_suggeriments()
                return
            if obre:  # s'hi ha escrit: ara es filtra
                self._valors_tots = False
            self._actualitza_valors(camp)
            return
        clau = (ctx.mode, ctx.nota)
        if self._candidats_sugg is None or self._candidats_sugg[0] != clau:
            self._candidats_sugg = (clau, *self.suggeriments(ctx.mode, ctx.nota))
        _clau, candidats, recents = self._candidats_sugg
        trobats = sg.filtra(candidats, ctx.text, recents, alfabetic=ctx.mode == sg.NOTA)
        if not trobats:
            llista.hide()
            return
        llista.posa(trobats)
        self._situa_suggeriments(ctx.inici)

    def tanca_suggeriments(self) -> None:
        self.llista_suggeriments.hide()
        self._candidats_sugg = None  # la propera vegada, amb els documents d'aleshores
        self._valors_tots = self._valors_demanats = False

    def _tria_suggeriment(self) -> bool:
        """Escriu el destí del suggeriment triat (el document, el títol o l'id del bloc) on
        s'escrivia, entre `[[` i `]]` (els tanca si no hi eren) i
        deixa el cursor darrere de l'enllaç. Un sol pas de desfer."""
        if self._de_valors():
            return self._tria_valor()
        if self._de_tasca():
            return self._tria_tasca()
        s, ctx = self.llista_suggeriments.triat(), self._context_suggeriments()
        self.tanca_suggeriments()
        if s is None or ctx is None:
            return False
        if s.valor:  # un títol o un bloc
            desti = s.valor
        else:
            desti = (self.enllac_suggerit(s, ctx.amb_resta) if self.enllac_suggerit is not None else None) or s.nom
        cursor = self.textCursor()
        inici = cursor.block().position()
        cursor.beginEditBlock()
        cursor.setPosition(inici + ctx.inici)
        cursor.setPosition(inici + ctx.fi, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(desti if ctx.tancat else desti + "]]")
        if ctx.tancat:
            self._salta_tancament(cursor)
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        return True

    @staticmethod
    def _salta_tancament(cursor: QTextCursor) -> None:
        """El cursor, darrere del `]]` que tanca l'enllaç on és."""
        text, columna = Editor._columna(cursor)
        j = text.find("]]", columna)
        if j >= 0:
            cursor.setPosition(cursor.block().position() + _a_qt(text, j + 2))

    def _de_valors(self) -> bool:
        """Si la llista és dels valors d'un camp, i no d'enllaços."""
        return self._candidats_sugg is not None and self._candidats_sugg[0][0] == sg.VALOR

    def _tecla_suggeriments(self, event: QKeyEvent) -> bool:
        """Les tecles de la llista oberta: ↑, ↓, Re Pàg i Av Pàg hi trien; Retorn i Tab
        escriuen el triat; Maj+Retorn deixa el que s'ha escrit (i surt de l'enllaç); Esc la
        tanca. Torna cert si la tecla era seva."""
        mods = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        tecla, llista = event.key(), self.llista_suggeriments
        if mods == Qt.KeyboardModifier.ShiftModifier and tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            ctx = self._context_suggeriments()
            self.tanca_suggeriments()
            if ctx is not None and ctx.tancat:
                cursor = self.textCursor()
                self._salta_tancament(cursor)
                self.setTextCursor(cursor)
            return True
        if mods != Qt.KeyboardModifier.NoModifier:
            return False
        passos = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1,
                  Qt.Key.Key_PageUp: -FILES_VISIBLES, Qt.Key.Key_PageDown: FILES_VISIBLES}.get(tecla)
        if passos is not None:
            llista.mou(passos)
            return True
        if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            if self._de_valors() and llista.triat() is None:
                if tecla != Qt.Key.Key_Tab:  # el que s'ha escrit val: Retorn fa el de sempre
                    self.tanca_suggeriments()
                    return False
                llista.mou(1)
                if self._valors_tots:  # encara no s'ha escrit res: Tab només hi entra
                    return True
            return self._tria_suggeriment()
        if tecla == Qt.Key.Key_Escape:
            self.tanca_suggeriments()
            return True
        return False

    def event(self, e) -> bool:
        # Amb la llista oberta, aquestes tecles són seves, encara que siguin una drecera.
        if e.type() == QEvent.Type.ShortcutOverride and not self.llista_suggeriments.isHidden() \
                and e.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_PageUp,
                                Qt.Key.Key_PageDown, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab) \
                and not e.modifiers() & ~(Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.KeypadModifier):
            e.accept()
            return True
        resultat = super().event(e)
        if e.type() == QEvent.Type.Paint and self._grafic is not None:
            self._pinta_fons(self, QPoint(0, 0))
        return resultat

    def focusOutEvent(self, event) -> None:
        self.tanca_suggeriments()
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self.llista_suggeriments.isHidden() and not self.isReadOnly() and self._tecla_suggeriments(event):
            event.accept()
            return
        revisio = self.document().revision()
        self._tecla(event)
        if self.document().revision() != revisio:
            self._apunta_enllacos()
        # Sense mirar Ctrl ni Alt: a Windows, AltGr (el `[` del teclat català) és Ctrl+Alt.
        if not self.isReadOnly() and (event.text() and event.text().isprintable() or event.key() == Qt.Key.Key_Backspace):
            self.actualitza_suggeriments(obre=True)

    def _tecla(self, event: QKeyEvent) -> None:
        if self.isReadOnly() and (
            event.text().isprintable() and event.text()
            or event.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete, Qt.Key.Key_Return, Qt.Key.Key_Enter)
        ) and not event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            self.escriptura_bloquejada.emit()
            return
        if not self.isReadOnly():
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._retorn(event):
                event.accept()
            elif event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab) \
                    and not event.modifiers() & ~(Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.KeypadModifier) \
                    and self._sagna(event.key() == Qt.Key.Key_Backtab or bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)):
                event.accept()
                return
            elif len(event.text()) == 1 and event.text() in "*_=~`[(«\"]" and self._parella(event.text()):
                event.accept()
                return
            elif event.key() == Qt.Key.Key_Backspace and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier \
                    and (self._treu_marca() or self._esborra_parell_enllac()):
                event.accept()
                return
            elif event.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete) \
                    and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier and self._esborra_separacio(event):
                event.accept()
                return
            else:
                super().keyPressEvent(event)
        else:
            super().keyPressEvent(event)
        if (
            event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier  # Maj+Retorn no fa bloc nou
            and not self.textCursor().block().text().strip()
        ):
            self._posa_bloc_nou(self.textCursor().blockNumber())
        if not self.isReadOnly() and event.text() == " ":
            self._normalitza_llista()
        if self.tipografia and len(event.text()) == 1 and event.text().isprintable():
            self._tipografia()

    def _tipografia(self) -> None:
        cursor = self.textCursor()
        if cursor.hasSelection() or cursor.block().userState() in (YAML, CODI):
            return
        text, columna = self._columna(cursor)
        s = substitucio(text[:columna])
        if s is None:
            return
        # Un pas de desfer propi: Ctrl+Z torna el que s'havia escrit tal com era.
        cursor.beginEditBlock()
        cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, s.llargada)
        cursor.insertText(s.text)
        cursor.endEditBlock()
        self.setTextCursor(cursor)
