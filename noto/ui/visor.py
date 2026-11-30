"""Visor de PDF i d'imatges per al panell de consulta (només lectura).

Un PDF es pinta amb pypdfium2 (si hi és); una imatge, amb el que porta Qt. Les pàgines
es pinten quan es veuen i es deixen anar quan queden lluny, perquè un PDF llarg no
ompli la memòria ni trigui a obrir-se.

El text d'un PDF es pot seleccionar (arrossegant, amb doble clic una paraula i amb triple
clic la línia) i copiar (Ctrl+C). Les posicions són entre caràcters, com el cursor d'un
editor: una selecció va d'una posició a una altra, també d'una pàgina a una altra.
"""

from __future__ import annotations

import ctypes
import time
from bisect import bisect_right
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QImage, QImageReader, QKeySequence, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout, QLabel, QLineEdit, QMenu, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..i18n import _

try:
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c
except Exception:  # sense pypdfium2, o sense la seva biblioteca (un paquet mal fet): els PDF, fora
    pdfium = pdfium_c = None

# Els factors de zoom per on passen −, + i Ctrl+roda.
ZOOMS = (0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)
MARGE = 12  # al voltant de les pàgines, en píxels
ESPAI = 10  # entre pàgines
ESPERA_MAQUETA_MS = 60  # en canviar la mida del panell, es torna a maquetar quan s'atura
# Les pàgines més lluny que això (en pantalles) es deixen anar.
PANTALLES_A_LA_MEMORIA = 3
TEXTOS_A_LA_MEMORIA = 8  # pàgines amb el text llegit (per seleccionar)
# Els caràcters que van amb una paraula en fer-hi doble clic (a més de les lletres i les xifres).
DINS_DE_PARAULA = frozenset("'’-·_")


def text_net(text: str) -> str:
    """El text que dona pdfium, per copiar-lo: salts de línia `\n` i sense el guionet de final de
    línia (pdfium ja ajunta la paraula partida i hi deixa U+FFFE o U+0002)."""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\ufffe", "").replace("\x02", "").replace("\x00", "")


def pdf_disponible() -> bool:
    return pdfium is not None


def troba_pagina(text: str, etiquetes: list[str], n: int) -> int | None:
    """La pàgina (0, la primera) que vol dir `text` a la caixa «pàg.», o None.

    Primer, la numeració impresa: l'etiqueta de pàgina del PDF (`47`, `xii`, `Cover`), sense
    distingir majúscules; si n'hi ha més d'una d'igual, la primera. Si cap no hi lliga, un
    número és la posició dins del fitxer (1, la primera). `#63` és sempre la posició.
    """
    t = " ".join(text.split()).casefold()
    if not t:
        return None
    if not t.startswith("#"):
        for i, e in enumerate(etiquetes):
            if " ".join(e.split()).casefold() == t:
                return i
    t = t.removeprefix("#").strip()
    if t.isdigit() and 1 <= int(t) <= n:
        return int(t) - 1
    return None


class NoEsPotMostrar(Exception):
    """El fitxer no s'ha pogut llegir: el motiu, per a l'usuari."""


class FontImatge:
    """Una imatge: una sola pàgina. Al 100 %, un píxel de la imatge és un de la pantalla."""

    unitat = 1.0  # píxels per unitat al 100 %
    amplia = False  # «ajusta a l'amplada» no la fa més gran que la mida real
    te_text = False

    def __init__(self, cami: Path):
        lector = QImageReader(str(cami))
        lector.setAutoTransform(True)  # l'orientació de l'EXIF, com la veu qui fa la foto
        self.imatge = lector.read()
        if self.imatge.isNull():
            raise NoEsPotMostrar(lector.errorString())
        self.n = 1
        self.etiquetes: list[str] = []

    def mida(self, _i: int) -> tuple[float, float]:
        return float(self.imatge.width()), float(self.imatge.height())

    def pinta(self, _i: int, amplada: int) -> QImage:
        if amplada == self.imatge.width():
            return self.imatge
        return self.imatge.scaledToWidth(amplada, Qt.TransformationMode.SmoothTransformation)

    def tanca(self) -> None:
        pass


class FontPdf:
    """Un PDF, llegit a memòria: així el fitxer no queda obert (a Windows, no es podria moure)."""

    unitat = 96 / 72  # un punt del PDF, al 100 %, com a la pantalla
    amplia = True
    te_text = True

    def __init__(self, cami: Path):
        if pdfium is None:
            raise NoEsPotMostrar(_("falta pypdfium2"))
        try:
            self.dades = cami.read_bytes()
            self.pdf = pdfium.PdfDocument(self.dades)
            self.n = len(self.pdf)
            self._mides = [self.pdf.get_page_size(i) for i in range(self.n)]
            # La numeració impresa (/PageLabels), si el PDF en porta: «Cover», «i», «47»…
            etiquetes = [self.pdf.get_page_label(i) for i in range(self.n)]
            self.etiquetes = etiquetes if any(etiquetes) else []
        except (OSError, pdfium.PdfiumError) as e:
            raise NoEsPotMostrar(str(e)) from e
        if self.n == 0:
            raise NoEsPotMostrar(_("no té cap pàgina"))
        self._textos: OrderedDict[int, _TextPagina] = OrderedDict()

    def mida(self, i: int) -> tuple[float, float]:
        return self._mides[i]

    def pinta(self, i: int, amplada: int) -> QImage:
        pagina = self.pdf[i]
        try:
            bitmap = pagina.render(scale=amplada / self._mides[i][0], rev_byteorder=True, prefer_bgrx=True)
            format_ = QImage.Format.Format_RGBX8888 if bitmap.n_channels == 4 else QImage.Format.Format_RGB888
            # copy(): la imatge no pot dependre de la memòria de pdfium, que s'allibera.
            return QImage(bitmap.buffer, bitmap.width, bitmap.height, bitmap.stride, format_).copy()
        finally:
            pagina.close()

    # ---------------------------------------------------- el text (per seleccionar-lo)

    def _text(self, i: int) -> "_TextPagina":
        t = self._textos.get(i)
        if t is None:
            t = self._textos[i] = _TextPagina(self.pdf[i])
            while len(self._textos) > TEXTOS_A_LA_MEMORIA:
                self._textos.popitem(last=False)[1].tanca()
        else:
            self._textos.move_to_end(i)
        return t

    def caracters(self, i: int) -> int:
        return len(self._text(i).text)

    def posicio_a(self, i: int, x: float, y: float, amplada: int, alcada: int) -> int:
        """La posició (entre caràcters, 0..n) més propera al punt (x, y) de la pàgina `i`
        pintada a `amplada` × `alcada` píxels."""
        t = self._text(i)
        return t.posicio_a(*t.a_pagina(x, y, amplada, alcada))

    def tram_de(self, i: int, x: float, y: float, amplada: int, alcada: int, linia: bool) -> tuple[int, int]:
        """La paraula (o, amb `linia`, la línia) que hi ha al punt: (inici, fi), entre caràcters."""
        t = self._text(i)
        k = t.caracter_a(*t.a_pagina(x, y, amplada, alcada))
        if k is None:
            return 0, 0
        text, n = t.text, len(t.text)
        if linia:
            inici, fi = k, k
            while inici > 0 and text[inici - 1] not in "\r\n":
                inici -= 1
            while fi < n and text[fi] not in "\r\n":
                fi += 1
            return inici, fi
        es_de_paraula = lambda c: c.isalnum() or c in DINS_DE_PARAULA  # noqa: E731
        if not es_de_paraula(text[k]):
            return k, k + 1
        inici, fi = k, k + 1
        while inici > 0 and es_de_paraula(text[inici - 1]):
            inici -= 1
        while fi < n and es_de_paraula(text[fi]):
            fi += 1
        return inici, fi

    def text_entre(self, i: int, inici: int, fi: int) -> str:
        if fi <= inici:
            return ""
        return self._text(i).text[inici:fi]

    def rectangles(self, i: int, inici: int, fi: int, amplada: int, alcada: int) -> list[QRectF]:
        """El ressaltat del text entre `inici` i `fi`, en píxels de la pàgina pintada."""
        if fi <= inici:
            return []
        return self._text(i).rectangles(inici, fi, amplada, alcada)

    def tanca(self) -> None:
        for t in self._textos.values():
            t.tanca()
        self._textos.clear()
        self.pdf.close()


class _TextPagina:
    """El text d'una pàgina d'un PDF i on és cada caràcter. Els caràcters que pdfium afegeix
    (salts de línia, l'espai entre paraules que no hi és) no tenen caixa."""

    def __init__(self, pagina):
        self.pagina = pagina
        self.textpage = pagina.get_textpage()
        n = self.textpage.count_chars()
        self.text = self.textpage.get_text_range(0, n) if n > 0 else ""
        self._caixes: list[tuple[float, float, float, float] | None] | None = None

    def caixes(self) -> list[tuple[float, float, float, float] | None]:
        if self._caixes is None:
            caixes = []
            for k in range(len(self.text)):
                if self.text[k] in "\r\n":
                    caixes.append(None)
                    continue
                try:
                    e, b, d, a = self.textpage.get_charbox(k, loose=True)
                except Exception:
                    caixes.append(None)
                    continue
                caixes.append((e, b, d, a) if d > e or a > b else None)
            self._caixes = caixes
        return self._caixes

    def a_pagina(self, x: float, y: float, amplada: int, alcada: int) -> tuple[float, float]:
        """De píxels de la pàgina pintada a punts del PDF (amb la rotació i l'origen que tingui)."""
        px, py = ctypes.c_double(), ctypes.c_double()
        pdfium_c.FPDF_DeviceToPage(self.pagina.raw, 0, 0, amplada, alcada, 0, round(x), round(y), px, py)
        return px.value, py.value

    def a_pantalla(self, x: float, y: float, amplada: int, alcada: int) -> QPointF:
        dx, dy = ctypes.c_int(), ctypes.c_int()
        pdfium_c.FPDF_PageToDevice(self.pagina.raw, 0, 0, amplada, alcada, 0, x, y, dx, dy)
        return QPointF(dx.value, dy.value)

    def caracter_a(self, x: float, y: float) -> int | None:
        """El caràcter que hi ha al punt (en punts del PDF) o, si no n'hi ha cap, el més proper:
        a la mateixa línia, si n'hi ha una a aquesta alçada."""
        if not self.text:
            return None
        k = self.textpage.get_index(x, y, 1, 1)
        if k is not None and 0 <= k < len(self.text):
            return k
        caixes = [(k, c) for k, c in enumerate(self.caixes()) if c is not None]
        if not caixes:
            return None
        a_la_linia = [(k, c) for k, c in caixes if c[1] <= y <= c[3]]
        if a_la_linia:
            return min(a_la_linia, key=lambda kc: abs((kc[1][0] + kc[1][2]) / 2 - x))[0]
        dy = lambda c: 0 if c[1] <= y <= c[3] else min(abs(y - c[1]), abs(y - c[3]))  # noqa: E731
        dx = lambda c: 0 if c[0] <= x <= c[2] else min(abs(x - c[0]), abs(x - c[2]))  # noqa: E731
        return min(caixes, key=lambda kc: (dy(kc[1]), dx(kc[1])))[0]

    def posicio_a(self, x: float, y: float) -> int:
        """Davant o darrere del caràcter del punt, segons la meitat on cau."""
        k = self.caracter_a(x, y)
        if k is None:
            return 0
        caixa = self.caixes()[k]
        if caixa is not None and x > (caixa[0] + caixa[2]) / 2:
            return k + 1
        return k

    def rectangles(self, inici: int, fi: int, amplada: int, alcada: int) -> list[QRectF]:
        resultat = []
        for r in range(self.textpage.count_rects(inici, fi - inici)):
            e, b, d, a = self.textpage.get_rect(r)
            resultat.append(QRectF(self.a_pantalla(e, a, amplada, alcada),
                                   self.a_pantalla(d, b, amplada, alcada)).normalized())
        return resultat

    def tanca(self) -> None:
        self.textpage.close()
        self.pagina.close()


def obre(cami: Path) -> FontImatge | FontPdf:
    """La font per mostrar `cami`, o NoEsPotMostrar."""
    return FontPdf(cami) if cami.suffix.lower() == ".pdf" else FontImatge(cami)


class _Pagina(QLabel):
    """Una pàgina: la imatge i, a sobre, el ressaltat del text seleccionat. El ratolí el porta
    el visor."""

    def __init__(self, visor: "VisorPagines", i: int):
        super().__init__()
        self.visor, self.i = visor, i

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        rects = self.visor._ressalt(self.i)
        if rects:
            color = self.palette().color(QPalette.ColorRole.Highlight)
            color.setAlpha(100)
            p = QPainter(self)
            for r in rects:
                p.fillRect(r, color)
            p.end()

    def mousePressEvent(self, event) -> None:
        if not self.visor._premut(self, event):
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if not self.visor._arrossegat(self, event):
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self.visor._amollat()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if not self.visor._doble_clic(self, event):
            super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:
        self.visor.menu(event.globalPos())


class VisorPagines(QWidget):
    """Les pàgines, una sota l'altra, amb zoom (−, +, amplada) i on s'és (pàgina x de n)."""

    zoom_canviat = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font = None
        self.zoom: float | None = None  # None: ajusta a l'amplada
        self._pagines: list[_Pagina] = []
        self._amplades: list[int] = []  # en píxels lògics, la de cada pàgina amb el zoom d'ara
        # On comença i on acaba cada pàgina dins del contingut. Es calcula en maquetar, i no
        # es pregunta als ginys: fins que Qt no els col·loca, tots són a dalt de tot, i
        # semblaria que es veuen totes (un PDF de 800 pàgines es pintava sencer en obrir-lo).
        self._dalts: list[int] = []
        self._baixos: list[int] = []
        self._pintades: set[int] = set()
        # La pàgina on s'ha anat amb la caixa i on era el desplaçament: mentre no es mou, és la
        # pàgina actual, encara que no hagi pogut quedar a dalt (les darreres d'un document).
        self._demanada: tuple[int, int] | None = None
        # On s'ha de tornar (pàgina, fracció dins de la pàgina) quan el visor es vegi i tingui
        # la mida bona: amagat, el desplaçament no hi arriba (`restaura`).
        self._pendent: tuple[int, float] | None = None
        # La selecció de text: d'on s'ha començat a on s'és, (pàgina, posició) cadascun.
        self._ancora: tuple[int, int] | None = None
        self._cap: tuple[int, int] | None = None
        self._arrossega = False
        self._darrer_doble: tuple[float, QPoint] | None = None  # per al triple clic
        self._ressalts: dict[int, list[QRectF]] = {}
        # El submenú «Cerca a Internet» per al text seleccionat; la finestra el posa (§23).
        self.menu_cerca = None

        self.b_menys = self._boto("−", _("Redueix (Ctrl+−)"), self.redueix)
        self.b_mes = self._boto("+", _("Amplia (Ctrl++)"), self.amplia)
        self.b_amplada = self._boto(_("Amplada"), _("Ajusta a l'amplada del panell (Ctrl+0)"), self.ajusta)
        self.b_amplada.setCheckable(True)
        self.e_zoom = QLabel()
        # «pàg. [47] (63 de 799)»: la caixa diu (i s'hi escriu) la pàgina impresa, si n'hi ha.
        self.t_pagina = QLabel(_("pàg."))
        self.c_pagina = QLineEdit()
        self.c_pagina.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.c_pagina.setFixedWidth(self.c_pagina.fontMetrics().horizontalAdvance("0000000") + 12)
        self.c_pagina.setToolTip(_(
            "Ves a la pàgina (Ctrl+Alt+G): el número imprès al llibre, si el PDF el porta (també xii, "
            "Cover…), o la posició dins del fitxer. Amb # davant (#63), sempre la posició."
        ))
        self.c_pagina.returnPressed.connect(self._ves_al_text)
        # En sortir-ne sense anar enlloc, torna a dir on s'és (amb Retorn, ho fa _ves_al_text).
        self.c_pagina.editingFinished.connect(
            lambda: self.c_pagina.hasFocus() or self._actualitza_barra(forca=True))
        self.c_pagina.installEventFilter(self)
        self.e_pagina = QLabel()
        barra = QHBoxLayout()
        barra.setContentsMargins(8, 0, 8, 2)
        barra.setSpacing(4)
        for g in (self.b_menys, self.e_zoom, self.b_mes, self.b_amplada):
            barra.addWidget(g)
        barra.addStretch(1)
        for g in (self.t_pagina, self.c_pagina, self.e_pagina):
            barra.addWidget(g)

        self.contingut = QWidget()
        self._capsa = QVBoxLayout(self.contingut)
        self._capsa.setContentsMargins(MARGE, MARGE, MARGE, MARGE)
        self._capsa.setSpacing(ESPAI)
        self._capsa.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.desplacament = QScrollArea()
        self.desplacament.setWidget(self.contingut)
        self.desplacament.setWidgetResizable(True)
        self.desplacament.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        # El fons, del tema: les pàgines (blanques al PDF) s'hi destaquen.
        self.desplacament.setBackgroundRole(QPalette.ColorRole.Mid)
        self.contingut.setBackgroundRole(QPalette.ColorRole.Mid)
        self.desplacament.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.desplacament.verticalScrollBar().valueChanged.connect(self._desplacat)
        self.desplacament.horizontalScrollBar().valueChanged.connect(lambda _v: self._pinta_visibles())
        self.desplacament.viewport().installEventFilter(self)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        capsa.addLayout(barra)
        capsa.addWidget(self.desplacament, 1)

        # Ctrl++, Ctrl+− i Ctrl+0 fan zoom quan el visor té el teclat. Són les mateixes tecles que
        # la mida de la lletra de la finestra: amb un QShortcut, Qt les trobava ambigües i no feia
        # cap de les dues coses. Per això es reclamen (ShortcutOverride) a `eventFilter`.
        self.desplacament.installEventFilter(self)

        self._t_maqueta = QTimer(self, singleShot=True, interval=ESPERA_MAQUETA_MS)
        self._t_maqueta.timeout.connect(lambda: self.font is not None and self._remaqueta())
        self._actualitza_barra()

    @staticmethod
    def _boto(text: str, consell: str, fn) -> QToolButton:
        b = QToolButton()
        b.setText(text)
        b.setToolTip(consell)
        b.setAutoRaise(True)
        b.clicked.connect(fn)
        return b

    # ------------------------------------------------------------ el document

    def posa_font(self, font, conserva_posicio: bool = False) -> None:
        """Mostra `font` (FontPdf, FontImatge o None). Amb `conserva_posicio`, on s'era."""
        fraccio = self._fraccio() if conserva_posicio else 0.0
        self._pendent = None
        if self.font is not None:
            self.font.tanca()
        self.font = font
        if not conserva_posicio:
            self.zoom = None
        for p in self._pagines:
            p.setParent(None)  # fora de la capsa ara: les noves no han d'anar darrere de les velles
            p.deleteLater()
        self._pagines = []
        self._pintades.clear()
        self._ancora = self._cap = None
        self._ressalts.clear()
        if font is not None:
            for i in range(font.n):
                p = _Pagina(self, i)
                if font.te_text:
                    p.setCursor(Qt.CursorShape.IBeamCursor)
                p.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                p.setBackgroundRole(QPalette.ColorRole.Base)
                p.setAutoFillBackground(True)  # abans de pintar-la, la pàgina ja hi és
                self._capsa.addWidget(p, 0, Qt.AlignmentFlag.AlignHCenter)
                self._pagines.append(p)
        self._maqueta()
        self._ves_a_fraccio(fraccio)

    def buida(self) -> None:
        self.posa_font(None)

    # ------------------------------------------------------------ zoom

    def factor(self) -> float:
        """El zoom d'ara (1 = 100 %), també quan s'ajusta a l'amplada."""
        if self.font is None:
            return 1.0
        if self.zoom is not None:
            return self.zoom
        disponible = self.desplacament.viewport().width() - 2 * MARGE
        mes_ampla = max(self.font.mida(i)[0] for i in range(self.font.n)) * self.font.unitat
        f = max(disponible, 50) / mes_ampla
        return f if self.font.amplia else min(f, 1.0)

    def posa_zoom(self, zoom: float | None) -> None:
        self.zoom = None if zoom is None else max(ZOOMS[0], min(ZOOMS[-1], zoom))
        self._remaqueta()
        self.zoom_canviat.emit()

    def _remaqueta(self) -> None:
        fraccio = self._fraccio()
        self._maqueta()
        if self._pendent is not None:
            self._aplica_pendent()
        else:
            self._ves_a_fraccio(fraccio)

    def amplia(self) -> None:
        f = self.factor()
        self.posa_zoom(next((z for z in ZOOMS if z > f + 0.001), ZOOMS[-1]))

    def redueix(self) -> None:
        f = self.factor()
        self.posa_zoom(next((z for z in reversed(ZOOMS) if z < f - 0.001), ZOOMS[0]))

    def ajusta(self) -> None:
        self.posa_zoom(None)

    # ------------------------------------------------------------ maquetar i pintar

    def _maqueta(self) -> None:
        """La mida de cada pàgina amb el zoom d'ara; les imatges es tornen a pintar."""
        self._amplades, self._dalts, self._baixos = [], [], []
        self._demanada = None
        self._ressalts.clear()  # amb el zoom d'abans
        for i in self._pintades:
            self._pagines[i].clear()
        self._pintades.clear()
        if self.font is not None:
            f = self.factor() * self.font.unitat
            y = MARGE
            for i, p in enumerate(self._pagines):
                w, h = self.font.mida(i)
                mida = QSize(max(1, round(w * f)), max(1, round(h * f)))
                self._amplades.append(mida.width())
                self._dalts.append(y)
                self._baixos.append(y + mida.height())
                y += mida.height() + ESPAI
                p.setFixedSize(mida)
        self.contingut.adjustSize()
        self._actualitza_barra()
        QTimer.singleShot(0, self._pinta_visibles)  # quan el desplaçament ja té la mida nova

    def _pinta_visibles(self) -> None:
        if self.font is None:
            return
        vista = self.desplacament.viewport()
        dalt = self.desplacament.verticalScrollBar().value()
        alcada = vista.height()
        lluny = alcada * PANTALLES_A_LA_MEMORIA
        ratio = self.devicePixelRatioF()
        # Les que es veuen, o gairebé (mitja pantalla per dalt i per baix).
        primera = max(0, bisect_right(self._baixos, dalt - alcada // 2))
        darrera = bisect_right(self._dalts, dalt + alcada * 3 // 2)
        for i in range(primera, min(darrera, len(self._pagines))):
            if i not in self._pintades:
                imatge = self.font.pinta(i, max(1, round(self._amplades[i] * ratio)))
                pixmap = QPixmap.fromImage(imatge)
                pixmap.setDevicePixelRatio(ratio)
                self._pagines[i].setPixmap(pixmap)
                self._pintades.add(i)
        for i in [i for i in self._pintades
                  if self._baixos[i] < dalt - lluny or self._dalts[i] > dalt + alcada + lluny]:
            self._pagines[i].clear()
            self._pintades.discard(i)

    def pagines_pintades(self) -> list[int]:
        return sorted(self._pintades)

    def _desplacat(self, _valor: int) -> None:
        self._pinta_visibles()
        self._actualitza_barra()

    def pagina_actual(self) -> int:
        """La primera pàgina que es veu almenys en un terç (de la pàgina o del panell, si és
        més alta). 0, la primera. Així, després d'anar a una pàgina, és la que es diu, encara
        que sigui baixa i al mig del panell ja hi hagi la següent."""
        if not self._baixos:
            return 0
        dalt = self.desplacament.verticalScrollBar().value()
        if self._demanada is not None:
            i, on = self._demanada
            if on == dalt and i < len(self._baixos):
                return i
            self._demanada = None  # s'ha mogut: torna a ser la que es veu
        baix = dalt + self.desplacament.viewport().height()
        i = bisect_right(self._baixos, dalt)
        while i < len(self._baixos) and self._dalts[i] < baix:
            visible = min(self._baixos[i], baix) - max(self._dalts[i], dalt)
            if visible * 3 >= min(self._baixos[i] - self._dalts[i], baix - dalt):
                return i
            i += 1
        return min(bisect_right(self._baixos, dalt), len(self._baixos) - 1)

    def _actualitza_barra(self, forca: bool = False) -> None:
        actiu = self.font is not None
        for b in (self.b_menys, self.b_mes, self.b_amplada):
            b.setEnabled(actiu)
        self.b_amplada.setChecked(actiu and self.zoom is None)
        self.e_zoom.setText(f"{round(self.factor() * 100)} %" if actiu else "")
        n = len(self._pagines)
        for g in (self.t_pagina, self.c_pagina, self.e_pagina):
            g.setVisible(n > 1)
        if n <= 1:
            return
        i = self.pagina_actual()
        etiquetes = self.font.etiquetes
        if etiquetes:
            self.e_pagina.setText(_("({} de {})").format(i + 1, n))
        else:
            self.e_pagina.setText(_("de {}").format(n))
        if forca or not self.c_pagina.hasFocus():  # no es canvia el que s'està escrivint
            self.c_pagina.setText(etiquetes[i] if etiquetes and etiquetes[i] else str(i + 1))

    def etiqueta_actual(self) -> str:
        """La pàgina que es veu, amb la numeració impresa si el PDF en té; buit si només n'hi ha una."""
        if len(self._pagines) <= 1 or self.font is None:
            return ""
        i = self.pagina_actual()
        etiquetes = self.font.etiquetes
        return etiquetes[i] if etiquetes and etiquetes[i] else str(i + 1)

    def ves_a_pagina(self, i: int) -> None:
        """La pàgina `i` (0, la primera), a dalt del panell; si el document s'acaba abans, tan
        amunt com es pugui. La caixa diu `i` fins que es torna a moure."""
        if not 0 <= i < len(self._dalts):
            return
        barra = self.desplacament.verticalScrollBar()
        barra.setValue(self._dalts[i] - MARGE)
        self._demanada = (i, barra.value())
        self._pinta_visibles()
        self._actualitza_barra(forca=True)

    def enfoca_pagina(self) -> None:
        """Ctrl+Alt+G: el teclat a la caixa de la pàgina, amb el text seleccionat."""
        if self.c_pagina.isVisible():
            self.c_pagina.setFocus()
            self.c_pagina.selectAll()

    def _ves_al_text(self) -> None:
        i = troba_pagina(self.c_pagina.text(), self.font.etiquetes if self.font else [], len(self._pagines))
        if i is None:
            self.c_pagina.selectAll()  # no hi és: es pot tornar a escriure
            QApplication.beep()
            return
        self.ves_a_pagina(i)
        self.desplacament.setFocus()  # les fletxes i Re Pàg tornen a moure el document

    def posicio(self) -> tuple[int, float]:
        """On s'és: la pàgina de dalt del panell (0, la primera) i quina part se n'ha passat
        (fracció de la seva alçada). No depèn del zoom ni de l'amplada, com el `_fraccio`."""
        if self._pendent is not None:
            return self._pendent  # encara no s'hi ha pogut anar
        if not self._dalts:
            return 0, 0.0
        dalt = self.desplacament.verticalScrollBar().value()
        i = max(0, bisect_right(self._dalts, dalt) - 1)
        alcada = max(1, self._baixos[i] - self._dalts[i])
        return i, max(-1.0, min(1.0, (dalt - self._dalts[i]) / alcada))

    def restaura(self, pagina: int, dins: float, zoom: float | None) -> None:
        """Torna a on es va deixar el document (`posicio` i el zoom): ara, si es veu, i si no,
        quan es vegi."""
        if self.font is None:
            return
        self.zoom = None if zoom is None else max(ZOOMS[0], min(ZOOMS[-1], zoom))
        self._pendent = (min(max(0, pagina), self.font.n - 1), dins)
        self._maqueta()
        self._aplica_pendent()
        QTimer.singleShot(0, self._aplica_pendent)  # el desplaçament encara pot no tenir la mida nova
        self.zoom_canviat.emit()

    def _aplica_pendent(self) -> None:
        if self._pendent is None or self.font is None or not self._dalts:
            return
        i, dins = self._pendent
        self.contingut.adjustSize()
        barra = self.desplacament.verticalScrollBar()
        valor = round(self._dalts[i] + dins * (self._baixos[i] - self._dalts[i]))
        barra.setValue(valor)
        if self.desplacament.isVisible() and (barra.value() == valor or barra.maximum() > 0):
            self._pendent = None  # s'hi ha arribat (o tan avall com es pot)
        self._pinta_visibles()
        self._actualitza_barra()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._pendent is not None:
            QTimer.singleShot(0, self._aplica_pendent)

    def _fraccio(self) -> float:
        barra = self.desplacament.verticalScrollBar()
        return barra.value() / barra.maximum() if barra.maximum() > 0 else 0.0

    def _ves_a_fraccio(self, fraccio: float) -> None:
        def ves():
            barra = self.desplacament.verticalScrollBar()
            barra.setValue(round(fraccio * barra.maximum()))
            self._pinta_visibles()
            self._actualitza_barra()
        self.contingut.adjustSize()
        ves()
        QTimer.singleShot(0, ves)  # el desplaçament encara pot no tenir la mida nova

    # ------------------------------------------------------------ seleccionar el text

    def te_seleccio(self) -> bool:
        return self._ancora is not None and self._cap is not None and self._ancora != self._cap

    def _trams(self) -> list[tuple[int, int, int]]:
        """La selecció, pàgina per pàgina: (pàgina, inici, fi)."""
        if not self.te_seleccio() or self.font is None:
            return []
        (p0, k0), (p1, k1) = sorted([self._ancora, self._cap])
        trams = []
        for i in range(p0, p1 + 1):
            inici = k0 if i == p0 else 0
            fi = k1 if i == p1 else self.font.caracters(i)
            if fi > inici:
                trams.append((i, inici, fi))
        return trams

    def text_seleccionat(self) -> str:
        """El text seleccionat, net per enganxar-lo (`text_net`); les pàgines, separades per un
        salt de línia."""
        return "\n".join(text_net(self.font.text_entre(i, a, b)).strip("\n") for i, a, b in self._trams())

    def copia(self) -> bool:
        text = self.text_seleccionat()
        if not text:
            return False
        QApplication.clipboard().setText(text)
        return True

    def selecciona(self, ancora: tuple[int, int] | None, cap: tuple[int, int] | None) -> None:
        """Posa la selecció (pàgina, posició) i torna a pintar les pàgines que hi canvien."""
        abans = {i for i, _a, _b in self._trams()}
        self._ancora, self._cap = ancora, cap
        self._ressalts.clear()
        for i in abans | {i for i, _a, _b in self._trams()}:
            self._pagines[i].update()

    def selecciona_la_pagina(self) -> None:
        if self.font is None or not self.font.te_text:
            return
        i = self.pagina_actual()
        self.selecciona((i, 0), (i, self.font.caracters(i)))

    def _ressalt(self, i: int) -> list[QRectF]:
        if not self.te_seleccio():
            return []
        if i not in self._ressalts:
            tram = next(((a, b) for j, a, b in self._trams() if j == i), None)
            p = self._pagines[i]
            self._ressalts[i] = self.font.rectangles(i, *tram, p.width(), p.height()) if tram else []
        return self._ressalts[i]

    def _pagina_i_punt(self, pagina: _Pagina, pos: QPointF) -> tuple[int, QPointF]:
        """La pàgina que hi ha sota `pos` (relativa a `pagina`, que té el ratolí agafat) i on hi
        cau. Per damunt o per sota de totes, la primera o la darrera."""
        a_contingut = QPointF(pagina.mapTo(self.contingut, pos.toPoint()))
        i = max(0, min(len(self._pagines) - 1, bisect_right(self._dalts, a_contingut.y() + ESPAI / 2) - 1))
        desti = self._pagines[i]
        return i, a_contingut - QPointF(desti.pos())

    def _posicio(self, i: int, punt: QPointF) -> int:
        p = self._pagines[i]
        return self.font.posicio_a(i, punt.x(), punt.y(), p.width(), p.height())

    def _premut(self, pagina: _Pagina, event) -> bool:
        if self.font is None or not self.font.te_text or event.button() != Qt.MouseButton.LeftButton:
            return False
        self.desplacament.setFocus()
        punt = event.position()
        if self._darrer_doble is not None:  # triple clic: la línia
            quan, on = self._darrer_doble
            self._darrer_doble = None
            if time.monotonic() - quan < QApplication.styleHints().mouseDoubleClickInterval() / 1000 \
                    and (on - punt.toPoint()).manhattanLength() < QApplication.styleHints().startDragDistance():
                inici, fi = self.font.tram_de(pagina.i, punt.x(), punt.y(), pagina.width(), pagina.height(),
                                              linia=True)
                self.selecciona((pagina.i, inici), (pagina.i, fi))
                self._arrossega = False
                return True
        posicio = (pagina.i, self._posicio(pagina.i, punt))
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier and self._ancora is not None:
            self.selecciona(self._ancora, posicio)
        else:
            self.selecciona(posicio, posicio)
        self._arrossega = True
        return True

    def _arrossegat(self, pagina: _Pagina, event) -> bool:
        if not self._arrossega or not event.buttons() & Qt.MouseButton.LeftButton:
            return False
        # Si el ratolí surt per dalt o per baix, el document s'hi mou.
        vista = self.desplacament.viewport()
        y = vista.mapFromGlobal(event.globalPosition().toPoint()).y()
        barra = self.desplacament.verticalScrollBar()
        if y < 0:
            barra.setValue(barra.value() + y)
        elif y > vista.height():
            barra.setValue(barra.value() + y - vista.height())
        i, punt = self._pagina_i_punt(pagina, event.position())
        self.selecciona(self._ancora, (i, self._posicio(i, punt)))
        return True

    def _amollat(self) -> None:
        self._arrossega = False

    def _doble_clic(self, pagina: _Pagina, event) -> bool:
        if self.font is None or not self.font.te_text or event.button() != Qt.MouseButton.LeftButton:
            return False
        punt = event.position()
        inici, fi = self.font.tram_de(pagina.i, punt.x(), punt.y(), pagina.width(), pagina.height(), linia=False)
        self.selecciona((pagina.i, inici), (pagina.i, fi))
        self._arrossega = False
        self._darrer_doble = (time.monotonic(), punt.toPoint())
        return True

    def menu(self, on: QPoint | None = None) -> QMenu:
        """El menú del botó dret d'una pàgina (a part, per a les proves: sense `on`, no s'obre)."""
        menu = QMenu(self)
        copia = menu.addAction(_("&Copia") + "\t" + QKeySequence(QKeySequence.StandardKey.Copy).toString(
            QKeySequence.SequenceFormat.NativeText), self.copia)
        copia.setEnabled(self.te_seleccio())
        tot = menu.addAction(_("Selecciona la &pàgina") + "\t" + QKeySequence(
            QKeySequence.StandardKey.SelectAll).toString(QKeySequence.SequenceFormat.NativeText),
            self.selecciona_la_pagina)
        tot.setEnabled(self.font is not None and self.font.te_text)
        if self.te_seleccio() and self.menu_cerca is not None:
            cerca = self.menu_cerca(self.text_seleccionat(), menu)
            if cerca is not None:
                menu.addSeparator()
                menu.addMenu(cerca)
        if on is not None:
            menu.exec(on)
        return menu

    def _accio_de_text(self, event):
        """Ctrl+C i Ctrl+A, quan el visor té el teclat i el document té text."""
        if self.font is None or not self.font.te_text:
            return None
        if event.matches(QKeySequence.StandardKey.Copy) and self.te_seleccio():
            return self.copia
        if event.matches(QKeySequence.StandardKey.SelectAll):
            return self.selecciona_la_pagina
        return None

    def _accio_de_zoom(self, event):
        """La funció de zoom que vol dir la tecla, o None."""
        if event.matches(QKeySequence.StandardKey.ZoomIn):
            return self.amplia
        if event.matches(QKeySequence.StandardKey.ZoomOut):
            return self.redueix
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and not event.modifiers() & Qt.KeyboardModifier.AltModifier:
            return {Qt.Key.Key_Plus: self.amplia, Qt.Key.Key_Equal: self.amplia,
                    Qt.Key.Key_Minus: self.redueix, Qt.Key.Key_0: self.ajusta}.get(event.key())
        return None

    def eventFilter(self, obj, event) -> bool:
        if obj is self.desplacament and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) \
                and self.font is not None and (fn := self._accio_de_zoom(event)) is not None:
            if event.type() == QEvent.Type.KeyPress:
                fn()
            event.accept()  # la tecla és del visor, no de la drecera de la lletra
            return True
        if obj is self.desplacament and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) \
                and (fn := self._accio_de_text(event)) is not None:
            if event.type() == QEvent.Type.KeyPress:
                fn()
            event.accept()  # Ctrl+C és del visor, no de l'editor
            return True
        if obj is self.c_pagina and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) \
                and event.key() == Qt.Key.Key_Escape:
            if event.type() == QEvent.Type.ShortcutOverride:
                event.accept()  # Esc és de la caixa, no de la drecera de la finestra (tornar a l'editor)
                return True
            self._actualitza_barra(forca=True)  # deixa el que s'escrivia i torna al document
            self.desplacament.setFocus()
            return True
        if obj is self.desplacament.viewport():
            if event.type() == QEvent.Type.Resize and self.zoom is None and self.font is not None:
                self._t_maqueta.start()
            elif event.type() == QEvent.Type.Wheel and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                (self.amplia if event.angleDelta().y() > 0 else self.redueix)()
                return True
        return super().eventFilter(obj, event)
