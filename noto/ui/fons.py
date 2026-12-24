"""El fons gràfic de l'editor (`01 - Format.md`, §33): la pauta i la resplendor del tema.

Es pinta un sol cop en una imatge de la mida de l'editor i, després, només se'n copia el tros que
cal: escriure i desplaçar-se no l'han de tornar a dibuixar.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient

from ..nucli.temes_propis import FonsGrafic, Pauta

MARCADA_CADA = 5  # una línia de la quadrícula de cada cinc es veu més
FINES = 0.6  # la intensitat de les altres, respecte de la marcada


def _color(color: str, intensitat: float) -> QColor:
    c = QColor(color)
    c.setAlphaF(min(1.0, intensitat / 100))
    return c


# -- les pautes: cada una omple `amplada` × `alcada` amb el pas `p.mida`. La primera línia cau just
# fora de la vora. Les que repeteixen un dibuix en cada encreuament el fan amb una línia de traços
# per fila, que pinta Qt: amb un pas petit n'hi ha desenes de milers.

def _verticals(pintor: QPainter, amplada: int, alcada: int, pas: int, color: Callable[[int], QColor]) -> None:
    for i, x in enumerate(range(-1, amplada, pas)):
        pintor.fillRect(x, 0, 1, alcada, color(i))


def _horitzontals(pintor: QPainter, amplada: int, alcada: int, pas: int, color: Callable[[int], QColor]) -> None:
    for i, y in enumerate(range(-1, alcada, pas)):
        pintor.fillRect(0, y, amplada, 1, color(i))


def _tracos(color: QColor, gruix: int, llarg: int, pas: int) -> QPen:
    """Un traç de `llarg` píxels cada `pas` (els patrons de Qt es donen en gruixos de línia)."""
    ploma = QPen(color, gruix)
    ploma.setCapStyle(Qt.PenCapStyle.FlatCap)
    ploma.setDashPattern([llarg / gruix, (pas - llarg) / gruix])
    return ploma


def _quadricula(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    fina, marcada = _color(p.color, p.intensitat * FINES), _color(p.color, p.intensitat)
    for linies in (_verticals, _horitzontals):
        linies(pintor, amplada, alcada, p.mida, lambda i: fina if i % MARCADA_CADA else marcada)


def _punts(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    # Un punt de dos píxels es veu molt menys que una línia: amb el doble d'opacitat s'hi iguala.
    pintor.setPen(_tracos(_color(p.color, p.intensitat * 2), 2, 2, p.mida))
    for y in range(p.mida, alcada + 1, p.mida):
        pintor.drawLine(p.mida - 1, y, amplada, y)


def _creus(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    brac = max(1, p.mida // 8)
    llarg = 2 * brac + 1
    pintor.setPen(_tracos(_color(p.color, p.intensitat * 1.5), 1, llarg, p.mida))
    for y in range(p.mida - 1, alcada, p.mida):
        pintor.drawLine(p.mida - 1 - brac, y, amplada, y)
    for x in range(p.mida - 1, amplada, p.mida):
        pintor.drawLine(x, p.mida - 1 - brac, x, alcada)


def _ratlles(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    color = _color(p.color, p.intensitat)
    _horitzontals(pintor, amplada, alcada, p.mida, lambda _i: color)


def _seyes(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    """Els quaderns francesos: quadres amb tres línies fines a dins, per a l'alçada de les lletres."""
    marcada, fina = _color(p.color, p.intensitat), _color(p.color, p.intensitat * 0.4)
    _verticals(pintor, amplada, alcada, p.mida, lambda _i: marcada)
    for y in range(-1, alcada, p.mida):
        pintor.fillRect(0, y, amplada, 1, marcada)
        for quart in (1, 2, 3):
            pintor.fillRect(0, y + round(quart * p.mida / 4), amplada, 1, fina)


def _isometrica(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    """Triangles equilàters, de costat `mida`: línies verticals i a 30 graus cap a cada banda."""
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(QPen(_color(p.color, p.intensitat * 0.8), 1))
    pas, puja = p.mida * math.sqrt(3) / 2, amplada / math.sqrt(3)
    for i in range(math.ceil(amplada / pas) + 1):
        pintor.drawLine(QPointF(i * pas, 0), QPointF(i * pas, alcada))
    for i in range(math.ceil((alcada + puja) / p.mida) + 1):
        y = i * p.mida
        pintor.drawLine(QPointF(0, y), QPointF(amplada, y - puja))
    # Les que baixen passen pels mateixos punts del marge esquerre.
    for i in range(-math.ceil(puja / p.mida), math.ceil(alcada / p.mida) + 1):
        y = i * p.mida
        pintor.drawLine(QPointF(0, y), QPointF(amplada, y + puja))


def _verjurat(pintor: QPainter, amplada: int, alcada: int, p: Pauta) -> None:
    """Paper verjurat: els puntizons, horitzontals i molt junts, i els corondells, verticals i
    separats, amb l'ombra de la pasta que s'hi acumulava. En un paper de debò, els puntizons són a
    un mil·límetre l'un de l'altre i els corondells, a uns vint-i-cinc."""
    puntizo, ombra = _color(p.color, p.intensitat * 0.5), _color(p.color, p.intensitat * 0.2)
    corondell = _color(p.color, p.intensitat * 0.8)
    _horitzontals(pintor, amplada, alcada, max(3, round(p.mida / 6)), lambda _i: puntizo)
    for x in range(p.mida * 2, amplada, p.mida * 4):
        pintor.fillRect(x - 3, 0, 7, alcada, ombra)
        pintor.fillRect(x, 0, 1, alcada, corondell)


_PAUTES = {"quadricula": _quadricula, "punts": _punts, "creus": _creus, "ratlles": _ratlles, "seyes": _seyes,
           "isometrica": _isometrica, "verjurat": _verjurat}


def pinta(mida: QSize, densitat: float, fons: QColor, grafic: FonsGrafic) -> QPixmap:
    """El fons sencer. `densitat`: píxels de la pantalla per píxel de Qt."""
    imatge = QPixmap(math.ceil(mida.width() * densitat), math.ceil(mida.height() * densitat))
    imatge.setDevicePixelRatio(densitat)
    imatge.fill(fons)
    if imatge.isNull():
        return imatge
    amplada, alcada = mida.width(), mida.height()
    pintor = QPainter(imatge)
    if (p := grafic.pauta) is not None:
        pintor.save()
        _PAUTES[p.tipus](pintor, amplada, alcada, p)
        pintor.restore()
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
