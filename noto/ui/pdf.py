"""El PDF compilat sense motor de PDF (LaTeX…): l'HTML de pandoc, pintat per Qt.

El Flatpak i el paquet de Windows porten pandoc però no cap LaTeX; `compilacio.exporta`
hi passa aquesta funció (`pdf_de_html`) i el PDF surt de `QTextDocument` i `QPdfWriter`
(QtGui: no cal cap mòdul de Qt més). Regles a `01 - Format.md`, §13.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument

# La pàgina: A4 amb marges de 25 mm, i una lletra amb serifa d'11 punts.
MARGE_MM = 25
MIDA_LLETRA = 11
RESOLUCIO = 300

# QTextDocument només entén una part del CSS: el que hi ha aquí n'és dins.
ESTIL = """
h1 { font-size: 20pt; margin-top: 0; margin-bottom: 18pt; }
h1.title { font-size: 24pt; text-align: center; margin-top: 60pt; margin-bottom: 6pt; }
p.author { text-align: center; font-size: 13pt; margin-bottom: 36pt; }
h2 { font-size: 15pt; margin-top: 18pt; margin-bottom: 8pt; }
h3 { font-size: 12pt; margin-top: 14pt; margin-bottom: 6pt; }
p { margin-top: 0; margin-bottom: 6pt; text-align: justify; }
blockquote { margin-left: 24pt; margin-right: 24pt; }
hr { margin-top: 10pt; margin-bottom: 10pt; }
section.footnotes { font-size: 9pt; }
"""


def pdf_de_html(html: str, desti: Path) -> None:
    """Desa `html` com a PDF a `desti`."""
    document = QTextDocument()
    document.setDefaultStyleSheet(ESTIL)
    font = QFont("serif", MIDA_LLETRA)
    font.setStyleHint(QFont.StyleHint.Serif)
    document.setDefaultFont(font)
    document.setHtml(html)
    escriptor = QPdfWriter(str(desti))
    escriptor.setResolution(RESOLUCIO)
    escriptor.setPageLayout(QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
        QMarginsF(MARGE_MM, MARGE_MM, MARGE_MM, MARGE_MM), QPageLayout.Unit.Millimeter))
    escriptor.setTitle(document.metaInformation(QTextDocument.MetaInformation.DocumentTitle))
    escriptor.setCreator("Noto")
    document.print_(escriptor)
