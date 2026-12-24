"""El fons gràfic de l'editor (`01 - Format.md`, §33): la quadrícula i la resplendor del tema.

Es pinta un sol cop en una imatge de la mida de l'editor i, després, només se'n copia el tros que
cal: escriure i desplaçar-se no l'han de tornar a dibuixar.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QColor, QPainter, QPixmap, QRadialGradient

from ..nucli.temes_propis import FonsGrafic

MARCADA_CADA = 5  # una línia de cada cinc es veu més
FINES = 0.6  # la intensitat de les altres, respecte de la marcada


def _color(color: str, intensitat: float) -> QColor:
    c = QColor(color)
    c.setAlphaF(min(1.0, intensitat / 100))
    return c


def pinta(mida: QSize, densitat: float, fons: QColor, grafic: FonsGrafic) -> QPixmap:
    """El fons sencer. `densitat`: píxels de la pantalla per píxel de Qt."""
    imatge = QPixmap(math.ceil(mida.width() * densitat), math.ceil(mida.height() * densitat))
    imatge.setDevicePixelRatio(densitat)
    imatge.fill(fons)
    if imatge.isNull():
        return imatge
    amplada, alcada = mida.width(), mida.height()
    pintor = QPainter(imatge)
    if (q := grafic.quadricula) is not None:
        fina, marcada = _color(q.color, q.intensitat * FINES), _color(q.color, q.intensitat)
        # La primera línia cau just fora de la vora.
        for i, x in enumerate(range(-1, amplada, q.mida)):
            pintor.fillRect(x, 0, 1, alcada, fina if i % MARCADA_CADA else marcada)
        for i, y in enumerate(range(-1, alcada, q.mida)):
            pintor.fillRect(0, y, amplada, 1, fina if i % MARCADA_CADA else marcada)
    if (r := grafic.resplendor) is not None:
        # Una el·lipse centrada una mica per sobre de la vora de dalt, que s'apaga cap a baix.
        degradat = QRadialGradient(0, 0, 1)
        degradat.setColorAt(0, _color(r.color, r.intensitat))
        degradat.setColorAt(1, _color(r.color, 0))
        pintor.translate(amplada / 2, -0.1 * alcada)
        pintor.scale(0.42 * amplada, 0.93 * alcada)
        pintor.fillRect(QRectF(-1, 0, 2, 1), degradat)
    pintor.end()
    return imatge
