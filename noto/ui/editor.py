"""Editor de prosa: `QPlainTextEdit` amb Markdown viu i una columna de text centrada.

Markdown viu vol dir que els signes es veuen atenuats però no s'amaguen (P8):
el text de la pantalla és exactament el del fitxer.
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QPalette,
    QSyntaxHighlighter,
    QTextCharFormat,
)
from PySide6.QtWidgets import QApplication, QPlainTextEdit

COLUMNA_CARACTERS = 72

# Estats de bloc del ressaltador
NORMAL, YAML, COMENTARI, CODI, NOTA = range(5)

_RE_TANCA_YAML = re.compile(r"^(---|\.\.\.)\s*$")
_RE_BLOC_CODI = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_RE_TITOL = re.compile(r"^(#{1,6})([ \t].*|)$")
_RE_CLAU_YAML = re.compile(r"^([^\s#:][^:]*:)")


def _barreja(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        round(a.red() * (1 - t) + b.red() * t),
        round(a.green() * (1 - t) + b.green() * t),
        round(a.blue() * (1 - t) + b.blue() * t),
    )


class Ressaltador(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.actualitza_colors()

    def actualitza_colors(self) -> None:
        pal = QApplication.palette()
        text = pal.color(QPalette.ColorRole.Text)
        fons = pal.color(QPalette.ColorRole.Base)
        enllac = pal.color(QPalette.ColorRole.Link)
        fosc = fons.lightness() < 128

        def fmt(color=None, negreta=False, cursiva=False, ratllat=False, fons_=None, mono=False):
            f = QTextCharFormat()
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

        atenuat = _barreja(text, fons, 0.55)
        verd = QColor("#5fbf6f" if fosc else "#1f7a33")
        vermell = QColor("#e57373" if fosc else "#b3261e")
        groc = _barreja(QColor("#f2c94c"), fons, 0.6)
        accent = _barreja(enllac, text, 0.25)

        self.f_signe = fmt(atenuat)
        self.f_yaml = fmt(atenuat, mono=True)
        self.f_yaml_clau = fmt(_barreja(text, fons, 0.35), mono=True)
        self.f_comentari = fmt(atenuat, cursiva=True)
        self.f_codi = fmt(_barreja(text, fons, 0.25), mono=True)
        self.f_titol = fmt(negreta=True)
        self.f_escena = fmt(accent, negreta=True)
        self.f_enllac = fmt(enllac)
        self.f_etiqueta = fmt(accent)
        self.f_afegit = fmt(verd)
        self.f_tret = fmt(vermell, ratllat=True)
        self.f_ressalt = fmt(fons_=groc)
        self.f_nota_revisio = fmt(atenuat, cursiva=True, fons_=groc)
        self.f_negreta = fmt(negreta=True)
        self.f_cursiva = fmt(cursiva=True)
        self.rehighlight()

    # -- ressaltat per línia

    def highlightBlock(self, text: str) -> None:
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
            f = self.f_escena if len(m.group(1)) == 3 else self.f_titol
            self.setFormat(0, len(text), f)
            self.setFormat(0, len(m.group(1)), self.f_signe)
        self._en_linia(text)
        self._multilinia(text, anterior)

    def _yaml(self, text: str, bloc: int) -> None:
        if bloc > 0 and _RE_TANCA_YAML.match(text):
            self.setFormat(0, len(text), self.f_yaml)
            self.setCurrentBlockState(NORMAL)
            return
        self.setFormat(0, len(text), self.f_yaml)
        m = _RE_CLAU_YAML.match(text)
        if m:
            self.setFormat(0, m.end(), self.f_yaml_clau)
        self.setCurrentBlockState(YAML)

    def _marca(self, inici, fi, f, signe_inici=0, signe_fi=0):
        self.setFormat(inici, fi - inici, f)
        if signe_inici:
            self.setFormat(inici, signe_inici, self.f_signe)
        if signe_fi:
            self.setFormat(fi - signe_fi, signe_fi, self.f_signe)

    def _en_linia(self, text: str) -> None:
        for m in re.finditer(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", text):
            self._marca(m.start(), m.end(), self.f_negreta, 2, 2)
        for m in re.finditer(r"(?<![*\w])([*_])(?=\S)(.+?)(?<=\S)\1(?![*\w])", text):
            self._marca(m.start(), m.end(), self.f_cursiva, 1, 1)
        for m in re.finditer(r"(?<![\w#&])#[\w/\-]*[^\W\d_][\w/\-]*", text):
            if m.start() > 0 or not _RE_TITOL.match(text):
                self.setFormat(m.start(), m.end() - m.start(), self.f_etiqueta)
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


class Editor(QPlainTextEdit):
    """L'editor. Torna el text tal com és, espais no separables inclosos."""

    escriptura_bloquejada = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        font = QFont(self.font())
        font.setPointSizeF(max(font.pointSizeF(), 11) * 1.15)
        self.setFont(font)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.setStyleSheet("QPlainTextEdit { background: palette(base); }")
        self.document().setDocumentMargin(24)
        self.ressaltador = Ressaltador(self.document())

    def text_cru(self) -> str:
        """El text sense cap substitució.

        `toPlainText()` converteix els espais no separables (U+00A0) en espais
        normals, cosa que espatllaria la tipografia (« », xifres); per això es
        llegeix el text en brut i només es converteix el separador de paràgraf.
        """
        return self.document().toRawText().replace(" ", "\n")

    def posa_text(self, text: str) -> None:
        self.setPlainText(text)
        self.document().setModified(False)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        columna = self.fontMetrics().averageCharWidth() * COLUMNA_CARACTERS
        marge = max(0, (self.width() - columna) // 2)
        self.setViewportMargins(marge, 0, marge, 0)

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == event.Type.PaletteChange:
            self.ressaltador.actualitza_colors()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self.isReadOnly() and (
            event.text().isprintable() and event.text()
            or event.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete, Qt.Key.Key_Return, Qt.Key.Key_Enter)
        ) and not event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            self.escriptura_bloquejada.emit()
            return
        super().keyPressEvent(event)
