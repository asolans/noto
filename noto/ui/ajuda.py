"""Menú Ajuda: l'ajuda d'ús (`noto/dades/ajuda.md`) i la finestra Quant a Noto.

Els colors són els de la paleta (els enllaços, el rol Link), perquè segueixin el tema.
"""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout

from .. import __version__
from .. import i18n
from ..i18n import _

DADES = Path(__file__).resolve().parents[1] / "dades"
FITXER_AJUDA = DADES / "ajuda.md"
REPOSITORI = "https://github.com/asolans/noto"
MARCA_DRECERES = "{{dreceres}}"


def text_ajuda(dreceres: list[tuple[str, str]]) -> str:
    """El Markdown de l'ajuda, amb la taula de `dreceres` (nom de l'acció, tecles) on hi ha la marca."""
    files = [f"| {nom} | {tecles or '—'} |" for nom, tecles in dreceres]
    taula = "\n".join([f"| {_('Acció')} | {_('Drecera')} |", "|---|---|", *files])
    return fitxer_ajuda().read_text(encoding="utf-8").replace(MARCA_DRECERES, taula)


def fitxer_ajuda(idioma: str | None = None) -> Path:
    """L'ajuda en l'idioma de la interfície (`ajuda.es.md`…), o la catalana si no n'hi ha."""
    traduida = DADES / f"ajuda.{idioma or i18n.idioma()}.md"
    return traduida if traduida.is_file() else FITXER_AJUDA


class DialegAjuda(QDialog):
    def __init__(self, markdown: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Ajuda de Noto"))
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        self.text.setMarkdown(markdown)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addWidget(self.text)
        capsa.addWidget(botons)
        self.resize(QSize(640, 640))


class DialegQuantA(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Quant a Noto"))
        icona = QLabel()
        icona.setPixmap(QIcon(str(DADES / "noto.svg")).pixmap(64, 64))
        icona.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.text = QLabel(
            f"<h2>Noto {html.escape(__version__)}</h2>"
            f"<p>{html.escape(_('Escriure, organitzar llibres i fer recerca, en una sola aplicació.'))}</p>"
            f"<p>{html.escape(_('Els projectes són carpetes de Markdown, compatibles amb Fàbula i Obsidian.'))}</p>"
            f"<p><b>{html.escape(_('Llicència:'))}</b> {html.escape(_('GNU GPL, versió 3 o posterior (GPL-3.0-or-later). És programari lliure: el pots fer servir, estudiar, canviar i redistribuir amb les condicions de la llicència. No té cap garantia.'))}</p>"
            f'<p><a href="{REPOSITORI}">{REPOSITORI}</a></p>'
        )
        self.text.setTextFormat(Qt.TextFormat.RichText)
        self.text.setOpenExternalLinks(True)
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        fila = QHBoxLayout()
        fila.addWidget(icona)
        fila.addWidget(self.text, 1)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addLayout(fila)
        capsa.addWidget(botons)
        # Una etiqueta amb salts de línia no diu prou bé quina alçada necessita (i a Linux el
        # text quedava tallat): amplada fixa segons la lletra, i l'alçada que li cal per a aquesta.
        amplada = self.text.fontMetrics().averageCharWidth() * 44
        self.text.setFixedWidth(amplada)
        self.text.setMinimumHeight(self.text.heightForWidth(amplada))
