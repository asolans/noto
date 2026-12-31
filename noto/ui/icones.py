"""Les icones pròpies de Noto (`noto/dades/icones/`), del color del text del tema.

Són SVG amb traç `currentColor`: es pinten amb el color de la paleta i es tornen
a fer quan canvia el tema. Així són iguals a GNOME, KDE i Windows, encara que el
tema de l'escriptori no tingui icones.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRect, QRectF, Qt, qAddPostRoutine
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QToolButton

CARPETA = Path(__file__).resolve().parents[1] / "dades" / "icones"
MIDES = (16, 20, 24, 32, 48, 64)


def existeix(nom: str) -> bool:
    return (CARPETA / f"{nom}.svg").is_file()


def icona(nom: str, color: QColor, premuda: QColor | None = None, triada: QColor | None = None) -> QIcon:
    """La icona `nom`, pintada amb `color` i, si és un botó premut, amb `premuda`. Buida si no n'hi ha.
    `triada` és el color a la fila triada d'un menú, que té el fons de la selecció.

    Si hi ha `<nom>_off.svg`, és la del botó sense prémer (un estat que s'ha de veure d'una
    ullada: la imatge ratllada quan les imatges no es mostren)."""
    # Els menús, la barra i els panells en demanen centenars en arrencar, moltes repetides.
    return QIcon(_pinta(nom, *(None if c is None else c.name() for c in (color, premuda, triada))))


@lru_cache(maxsize=1024)
def _pinta(nom: str, color: str, premuda: str | None, triada: str | None) -> QIcon:
    try:
        svg = (CARPETA / f"{nom}.svg").read_text(encoding="utf-8")
        svg_off = (CARPETA / f"{nom}_off.svg").read_text(encoding="utf-8") if existeix(f"{nom}_off") else svg
    except OSError:
        return QIcon()
    resultat = QIcon()
    N, A = QIcon.Mode.Normal, QIcon.Mode.Active
    estats = [(color, QIcon.State.Off, svg_off, N)]
    if premuda is not None and (premuda != color or svg_off is not svg):
        estats.append((premuda, QIcon.State.On, svg, N))
    if triada is not None:
        estats.append((triada, QIcon.State.Off, svg_off, A))
    for c, estat, svg, mode in estats:
        renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", c).encode("utf-8")))
        if not renderer.isValid():
            return QIcon()
        for mida in MIDES:
            pixmap = QPixmap(mida, mida)
            pixmap.fill(Qt.GlobalColor.transparent)
            pintor = QPainter(pixmap)
            pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
            renderer.render(pintor, QRectF(0, 0, mida, mida))
            pintor.end()
            resultat.addPixmap(pixmap, mode, estat)
    return resultat


def oblida() -> None:
    """En canviar de tema: les icones porten el color a dins i no es tornarien a demanar (25 MB
    per color; editant un tema se'n proven molts, `01 - Format.md`, §32 bis)."""
    _pinta.cache_clear()


qAddPostRoutine(_pinta.cache_clear)  # cap imatge no pot sobreviure a l'aplicació


CEDIT = "cedit_pi"  # el document cedit a la Pi (`01 - Format.md`, §29)
ESPAI_CEDIT = 6  # entre el nom i la icona


def amplada_cedit(alcada: int) -> int:
    """El lloc que ocupa la marca de cedit darrere d'un nom; `alcada`, la de la lletra."""
    return alcada + ESPAI_CEDIT


def pinta_cedit(pintor: QPainter, x: int, y: int, alcada: int, color: QColor) -> None:
    """La marca de cedit, darrere d'un nom que acaba a `x`, a l'arbre i a l'outliner."""
    icona(CEDIT, color).paint(pintor, QRect(x + ESPAI_CEDIT, y, alcada, alcada))


class BotoIcona(QToolButton):
    """Un botó amb una icona pròpia, que no és la de la seva acció: el fons d'un botó premut és
    un altre, i l'acció pot ser alhora a un menú, on la icona ha de tenir el color del menú."""

    _icona: QIcon | None = None

    def posa_icona(self, icona: QIcon) -> None:
        self._icona = icona
        self.setIcon(icona)

    def actionEvent(self, event) -> None:
        super().actionEvent(event)  # si l'acció ha canviat, torna a posar-ne la icona
        if self._icona is not None:
            self.setIcon(self._icona)
