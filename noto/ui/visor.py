"""Visor de PDF i d'imatges per al panell de consulta (només lectura).

Un PDF es pinta amb pypdfium2 (si hi és); una imatge, amb el que porta Qt. Les pàgines
es pinten quan es veuen i es deixen anar quan queden lluny, perquè un PDF llarg no
ompli la memòria ni trigui a obrir-se.

El text d'un PDF es pot seleccionar (arrossegant, amb doble clic una paraula i amb triple
clic la línia) i copiar (Ctrl+C). Les posicions són entre caràcters, com el cursor d'un
editor: una selecció va d'una posició a una altra, també d'una pàgina a una altra.

Una zona rectangular d'una pàgina (Alt+arrossegar, o l'acció `a_zona`) es retalla com a imatge
(`retalla`) per desar-la a la nota (`zona_triada`).
"""

from __future__ import annotations

import ctypes
import time
from bisect import bisect_right
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QImage, QImageReader, QKeySequence, QPainter, QPalette, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QCheckBox,
    QHBoxLayout, QLabel, QLineEdit, QMenu, QScrollArea, QSizePolicy, QToolButton, QToolTip, QVBoxLayout, QWidget,
)

from ..i18n import _, ngettext
from ..nucli import cita
from .un_cop import executa
from ..nucli.cerca import Cercador, Opcions
from ..nucli.format import es_adreca

try:
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c
except Exception:  # sense pypdfium2, o sense la seva biblioteca (un paquet mal fet): els PDF, fora
    pdfium = pdfium_c = None

# Els factors de zoom per on passen −, + i Ctrl+roda.
ZOOMS = (0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)
MARGE = 12  # al voltant de les pàgines, en píxels
ESPAI = 10  # entre pàgines
ESPERA_MAQUETA_MS = 60
ESPERA_CERCA_MS = 200  # en escriure a la caixa de cerca, es cerca quan s'atura  # en canviar la mida del panell, es torna a maquetar quan s'atura
# Les pàgines més lluny que això (en pantalles) es deixen anar.
PANTALLES_A_LA_MEMORIA = 3
TEXTOS_A_LA_MEMORIA = 8  # pàgines amb el text llegit (per seleccionar)
# Els caràcters que van amb una paraula en fer-hi doble clic (a més de les lletres i les xifres).
DINS_DE_PARAULA = frozenset("'’-·_")
# L'àncora d'una línia (*Enllaça aquí a la nota*): si les paraules de la línia no hi porten (es
# repeteixen abans a la pàgina), les primeres des del principi de la línia, fins a tantes.
MAX_PARAULES_LINIA = 12
# L'àncora d'un enllaç (`&text=`) es busca a la pàgina de l'enllaç i, si no hi és, a les del
# costat; el final, fins a tantes pàgines després del principi.
PAGINES_ANCORA = 3
ALT_PUNT, AMPLE_PUNT = 12, 18  # el senyal d'un punt de llibre, al marge de la pàgina
AIRE_PUNT = 0.05  # en anar-hi, la part de la pàgina que es deixa veure per sobre
MIDA_ZONA = 4  # una zona més petita (en píxels, d'amplada o d'alçada) no es retalla


def text_net(text: str) -> str:
    """El text que dona pdfium, per copiar-lo: salts de línia `\n` i sense el guionet de final de
    línia (pdfium ja ajunta la paraula partida i hi deixa U+FFFE o U+0002)."""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\ufffe", "").replace("\x02", "").replace("\x00", "")


def text_per_cercar(text: str) -> tuple[str, list[int]]:
    """El text d'una pàgina per cercar-hi, i on és cada caràcter al text de pdfium: els salts de
    línia es tornen un espai (una frase continua d'una línia a l'altra) i la paraula partida a
    final de línia, sencera (pdfium hi deixa U+FFFE o U+0002 en lloc del guionet)."""
    sortida: list[str] = []
    mapa: list[int] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "\ufffe\x02":
            i += 1
            while i < n and text[i] in "\r\n":
                i += 1
            continue
        if c in "\r\n":
            if sortida and sortida[-1] != " ":
                sortida.append(" ")
                mapa.append(i)
            while i < n and text[i] in "\r\n":
                i += 1
            continue
        if c != "\x00":
            sortida.append(c)
            mapa.append(i)
        i += 1
    return "".join(sortida), mapa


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
    marge = 0  # ocupa tota l'amplada del panell; si és més petita, va al mig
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

    def retalla(self, _i: int, zona: QRectF) -> QImage:
        """La `zona` (en fraccions de la imatge, 0-1), a la mida real."""
        return self.imatge.copy(_a_pixels(zona, self.imatge.width(), self.imatge.height()))

    def tanca(self) -> None:
        pass


class FontPdf:
    """Un PDF, llegit a memòria: així el fitxer no queda obert (a Windows, no es podria moure)."""

    unitat = 96 / 72  # un punt del PDF, al 100 %, com a la pantalla
    amplia = True
    marge = MARGE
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
        # Per cercar: el text de cada pàgina (`text_per_cercar`) i, per opcions, el cercador.
        self._cercables: dict[int, tuple[str, list[int]]] = {}
        self._cercadors: dict[tuple[int, Opcions], Cercador] = {}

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

    def retalla(self, i: int, zona: QRectF, ppp: int = 200) -> QImage:
        """La `zona` de la pàgina `i` (en fraccions de la pàgina, 0-1), pintada a `ppp` punts
        per polzada, sigui quin sigui el zoom."""
        imatge = self.pinta(i, max(1, round(self._mides[i][0] * ppp / 72)))
        return imatge.copy(_a_pixels(zona, imatge.width(), imatge.height()))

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

    def url_a(self, i: int, x: float, y: float, amplada: int, alcada: int) -> str | None:
        """L'adreça de fora (`http:`, `https:`, `ftp:`, `mailto:`) de l'enllaç que hi ha al
        punt de la pàgina `i` pintada a `amplada` × `alcada` píxels: el d'una anotació o, si
        no n'hi ha, una adreça escrita al text. None si no n'hi ha cap."""
        t = self._text(i)
        url = t.url_a(*t.a_pagina(x, y, amplada, alcada), self.pdf.raw)
        return url if url and es_adreca(url) else None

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

    def _cercable(self, i: int) -> tuple[str, list[int]]:
        c = self._cercables.get(i)
        if c is None:
            if i in self._textos:
                text = self._textos[i].text
            else:  # sense guardar la pàgina oberta: per cercar només cal el text
                pagina = self.pdf[i]
                try:
                    textpage = pagina.get_textpage()
                    try:
                        n = textpage.count_chars()
                        text = textpage.get_text_range(0, n) if n > 0 else ""
                    finally:
                        textpage.close()
                finally:
                    pagina.close()
            c = self._cercables[i] = text_per_cercar(text)
        return c

    def cerca(self, consulta: str, opcions: Opcions = Opcions()) -> list[tuple[int, int, int]]:
        """Les coincidències de `consulta` a tot el document: (pàgina, inici, fi), en posicions
        del text de la pàgina (les de la selecció), en ordre."""
        trobats = []
        if not consulta:
            return trobats
        for i in range(self.n):
            text, mapa = self._cercable(i)
            if not text:
                continue
            cercador = self._cercadors.get((i, opcions))
            if cercador is None:
                cercador = self._cercadors[(i, opcions)] = Cercador(text, opcions)
            trobats += [(i, mapa[a], mapa[b - 1] + 1) for a, b in cercador.troba(consulta)]
        return trobats

    def cercable_entre(self, i: int, inici: int, fi: int) -> str:
        """El text de la pàgina `i` entre `inici` i `fi` (posicions de la selecció) com es
        cerca (`text_per_cercar`): sense salts de línia ni paraules partides."""
        text, mapa = self._cercable(i)
        return "".join(c for c, k in zip(text, mapa) if inici <= k < fi)

    def _cercable_de(self, primera: int, darrera: int) -> tuple[str, list[tuple[int, int]]]:
        """El text per cercar de les pàgines `primera`…`darrera`, separades per un espai i sense
        espais repetits, i on és cada caràcter: (pàgina, posició)."""
        sortida: list[str] = []
        mapa: list[tuple[int, int]] = []
        for i in range(primera, darrera + 1):
            text, posicions = self._cercable(i)
            for c, k in zip(text, posicions):
                if c.isspace():
                    if not sortida or sortida[-1] == " ":
                        continue
                    c = " "
                sortida.append(c)
                mapa.append((i, k))
            if sortida and sortida[-1] != " ":
                sortida.append(" ")
                mapa.append((i, self.caracters(i)))
        return "".join(sortida), mapa

    def troba_ancora(self, pagina: int, inici: str, fi: str = "") -> tuple[tuple[int, int], tuple[int, int]] | None:
        """On és l'àncora d'un enllaç (`cita.llegeix_ancora`): ((pàgina, inici), (pàgina, fi)),
        en posicions de la selecció, o None. `inici` es busca a la pàgina `pagina` (0, la
        primera) i, si no hi és, a l'anterior i a la següent; `fi`, darrere, fins a
        `PAGINES_ANCORA` pàgines més enllà. Si `fi` no hi és, només `inici`."""
        if not inici or not 0 <= pagina < self.n:
            return None
        for p in (pagina, pagina - 1, pagina + 1):
            if not 0 <= p < self.n:
                continue
            text, mapa = self._cercable_de(p, min(self.n - 1, p + PAGINES_ANCORA))
            cercador = Cercador(text)
            for a, b in cercador.troba(inici):
                if mapa[a][0] != p:
                    break
                final = b
                if fi:
                    final = next((d for c, d in cercador.troba(fi) if c >= a), b)
                q, k = mapa[final - 1]
                return mapa[a], (q, k + 1)
        return None

    def ancora_de_linia(self, i: int, inici: int, fi: int) -> tuple[str, str] | None:
        """L'àncora (`cita.ancora`) de la línia de la pàgina `i` entre `inici` i `fi` (amb la
        paraula partida al final, sencera), que porti al seu principi (`troba_ancora`): les
        paraules de la línia o, si es repeteixen abans a la pàgina, les primeres des del
        principi de la línia, tantes com calgui (`MAX_PARAULES_LINIA`). None si la línia no té
        text."""
        text, mapa = self._cercable(i)
        j0 = next((j for j, (c, k) in enumerate(zip(text, mapa)) if inici <= k < fi and not c.isspace()), None)
        if j0 is None:
            return None
        j1 = next((j for j in range(j0, len(text)) if mapa[j] >= fi), len(text))
        while 0 < j1 < len(text) and not text[j1].isspace() and not text[j1 - 1].isspace():
            j1 += 1  # la paraula partida a final de línia continua a la següent
        ancora = cita.ancora(text[j0:j1])

        def hi_porta(a: tuple[str, str]) -> bool:
            trobat = self.troba_ancora(i, *a)
            return trobat is not None and trobat[0] == (i, mapa[j0])

        if ancora is None or hi_porta(ancora):
            return ancora
        paraules = text[j0:].split()
        for n in range(cita.PARAULES_ANCORA, min(len(paraules), MAX_PARAULES_LINIA) + 1):
            if hi_porta(provada := (" ".join(paraules[:n]), "")):
                return provada
        return ancora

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

    def url_a(self, x: float, y: float, pdf) -> str | None:
        """L'adreça de l'enllaç al punt (en punts del PDF): la d'una anotació d'enllaç amb una
        acció URI o, si no n'hi ha, la d'una adreça escrita al text (com la troba pdfium)."""
        enllac = pdfium_c.FPDFLink_GetLinkAtPoint(self.pagina.raw, x, y)
        if enllac:
            accio = pdfium_c.FPDFLink_GetAction(enllac)
            if accio and pdfium_c.FPDFAction_GetType(accio) == pdfium_c.PDFACTION_URI:
                n = pdfium_c.FPDFAction_GetURIPath(pdf, accio, None, 0)
                if n > 1:
                    buf = ctypes.create_string_buffer(n)
                    pdfium_c.FPDFAction_GetURIPath(pdf, accio, buf, n)
                    return buf.value.decode("utf-8", "replace").strip()
            return None  # un enllaç d'una altra mena (a una pàgina): no és de fora
        web = pdfium_c.FPDFLink_LoadWebLinks(self.textpage.raw)
        if not web:
            return None
        try:
            e, d, a, b = (ctypes.c_double() for _k in range(4))
            for k in range(pdfium_c.FPDFLink_CountWebLinks(web)):
                for r in range(pdfium_c.FPDFLink_CountRects(web, k)):
                    if not pdfium_c.FPDFLink_GetRect(web, k, r, e, a, d, b):
                        continue
                    if e.value <= x <= d.value and b.value <= y <= a.value:
                        n = pdfium_c.FPDFLink_GetURL(web, k, None, 0)
                        if n <= 1:
                            return None
                        buf = (ctypes.c_ushort * n)()
                        pdfium_c.FPDFLink_GetURL(web, k, buf, n)
                        return bytes(buf)[: 2 * (n - 1)].decode("utf-16-le", "replace").strip()
        finally:
            pdfium_c.FPDFLink_CloseWebLinks(web)
        return None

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


def _a_pixels(zona: QRectF, amplada: int, alcada: int):
    """La `zona` en fraccions (0-1), en píxels d'una imatge `amplada` × `alcada`."""
    from PySide6.QtCore import QRect
    x0 = max(0, min(amplada - 1, int(zona.left() * amplada)))
    y0 = max(0, min(alcada - 1, int(zona.top() * alcada)))
    x1 = max(x0 + 1, min(amplada, round(zona.right() * amplada)))
    y1 = max(y0 + 1, min(alcada, round(zona.bottom() * alcada)))
    return QRect(x0, y0, x1 - x0, y1 - y0)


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
        zona = self.visor.zona_a(self.i)
        if zona is not None:
            color = self.palette().color(QPalette.ColorRole.Highlight)
            p = QPainter(self)
            p.setPen(QPen(color, 2))
            color.setAlpha(50)
            p.setBrush(color)
            p.drawRect(zona)
            p.end()
        if marques := self.visor.marques_de(self.i):
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = self.palette().color(QPalette.ColorRole.Highlight)
            p.setPen(QPen(color.darker(140), 1))
            p.setBrush(color)
            for _punt, r in marques:
                # Una cinta amb la punta cap al text, al marge esquerre.
                p.drawPolygon(QPolygonF([r.topLeft(), r.topRight(), QPointF(r.right() - r.height() / 2, r.center().y()),
                                         r.bottomRight(), r.bottomLeft()]))
            p.end()

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            punt = next((p for p, r in self.visor.marques_de(self.i) if r.contains(QPointF(event.pos()))), None)
            if punt is not None:
                QToolTip.showText(event.globalPos(), _("Punt de llibre: {}").format(
                    punt.nom or _("p. {}").format(punt.num)), self)
                return True
            QToolTip.hideText()
        return super().event(event)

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
        self.visor.menu(event.globalPos(), self.visor.url_a(self, event.pos()), (self.i, QPointF(event.pos())))


class VisorPagines(QWidget):
    """Les pàgines, una sota l'altra, amb zoom (−, +, amplada) i on s'és (pàgina x de n)."""

    zoom_canviat = Signal()
    idea_demanada = Signal()  # «Crea una idea…» del botó dret
    url_demanat = Signal(str)  # «Obre l'enllaç al navegador», del botó dret
    # Una zona triada (Alt+arrossegar o l'acció `a_zona`): la pàgina i el rectangle, en fraccions
    # de la pàgina (0-1). La finestra la retalla (`retalla`) i la porta a la nota.
    zona_triada = Signal(int, QRectF)
    punt_triat = Signal(object)  # «Ves a un punt de llibre», del botó dret (`punts.Punt`)
    punt_esborrat = Signal(object)  # i «Esborra el punt de llibre»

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
        # On s'anava i fins on s'ha arribat, si la barra encara tenia un màxim massa petit.
        self._curt: tuple[int, int] | None = None
        # El text que s'ha de fer visible quan s'arribi al `_pendent` (`ves_al_text`).
        self._mostra_pendent: tuple[int, int, int] | None = None
        # La selecció de text: d'on s'ha començat a on s'és, (pàgina, posició) cadascun.
        self._ancora: tuple[int, int] | None = None
        self._cap: tuple[int, int] | None = None
        self._arrossega = False
        self._darrer_doble: tuple[float, QPoint] | None = None  # per al triple clic
        self._ressalts: dict[int, list[QRectF]] = {}
        # La zona que s'arrossega: la pàgina, d'on s'ha començat i on és el ratolí (en píxels de
        # la pàgina pintada).
        self._zona: tuple[int, QPointF, QPointF] | None = None
        # El submenú «Cerca a Internet» per al text seleccionat; la finestra el posa (§23).
        self.menu_cerca = None
        # «Cita a la nota» (una QAction de la finestra), al menú amb text seleccionat (§19).
        self.accio_cita = None
        self.accio_idea = None  # *Idea nova…*: si es pot fer (la posa la finestra)
        # *Enllaça aquí a la nota*, al botó dret sense selecció (la posa la finestra), i el punt
        # del botó dret (pàgina, punt) mentre el menú és obert.
        self.accio_enllac = None
        self._lloc_menu: tuple[int, QPointF] | None = None
        # Els punts de llibre d'aquest PDF (`noto.nucli.punts`, §38), que posa la finestra; l'acció
        # d'afegir-ne un, i on s'ha fet clic amb el botó dret, també amb text seleccionat.
        self.punts: list = []
        self.accio_punt = None
        self._lloc_punt: tuple[int, QPointF] | None = None

        self.b_menys = self._boto("−", _("Redueix (Ctrl+−)"), self.redueix)
        self.b_mes = self._boto("+", _("Amplia (Ctrl++)"), self.amplia)
        self.b_amplada = self._boto(_("Amplada"), _("Ajusta a l'amplada del panell (Ctrl+0)"), self.ajusta)
        self.b_amplada.setCheckable(True)
        # Retallar una zona: el botó és a la capçalera del panell de consulta (la finestra hi
        # posa aquesta acció, amb la seva drecera); Alt+arrossegar no la necessita.
        self.a_zona = QAction(_("&Retalla una zona a la nota"), self, checkable=True)
        self.a_zona.setObjectName("retalla_zona")
        self.a_zona.setToolTip(_(
            "Retalla una zona de la pàgina com a imatge de la nota oberta: activa-ho i arrossega "
            "(o arrossega amb Alt premuda). Esc ho desactiva."))
        self.a_zona.toggled.connect(self._zona_commutada)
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
        self.desplacament.verticalScrollBar().rangeChanged.connect(lambda *_r: self._acaba_d_arribar())
        self.desplacament.horizontalScrollBar().valueChanged.connect(lambda _v: self._pinta_visibles())
        self.desplacament.viewport().installEventFilter(self)

        # La barra de cerca (Ctrl+F amb el teclat al visor), amagada fins que es demana.
        self._trobats: list[tuple[int, int, int]] = []
        self._trobat: int | None = None
        self.c_cerca = QLineEdit(placeholderText=_("Cerca al PDF"))
        self.c_cerca.setClearButtonEnabled(True)
        self.b_cerca_anterior = self._boto("↑", _("Anterior (Maj+Retorn)"), lambda: self.cerca_seguent(enrere=True))
        self.b_cerca_seguent = self._boto("↓", _("Següent (Retorn)"), lambda: self.cerca_seguent())
        self.e_cerca = QLabel()
        self.x_majuscules = QCheckBox(_("Majúscules"), toolTip=_("Distingeix majúscules i minúscules"))
        self.x_accents = QCheckBox(_("Accents"), toolTip=_("Distingeix les lletres amb accent i sense"))
        self.x_paraula = QCheckBox(_("Paraula sencera"))
        b_tanca_cerca = self._boto("✕", _("Tanca (Esc)"), self.amaga_cerca)
        self.barra_cerca = QWidget()
        fila = QHBoxLayout(self.barra_cerca)
        fila.setContentsMargins(8, 0, 8, 2)
        fila.setSpacing(4)
        fila.addWidget(self.c_cerca, 1)
        for g in (self.b_cerca_anterior, self.b_cerca_seguent, self.e_cerca, self.x_majuscules, self.x_accents,
                  self.x_paraula, b_tanca_cerca):
            fila.addWidget(g)
        self.barra_cerca.hide()
        self._t_cerca = QTimer(self, singleShot=True, interval=ESPERA_CERCA_MS)
        self._t_cerca.timeout.connect(lambda: self.refes_cerca(salta=True))
        self.c_cerca.textChanged.connect(self._t_cerca.start)
        for x in (self.x_majuscules, self.x_accents, self.x_paraula):
            x.toggled.connect(lambda _c: self.refes_cerca(salta=True))
        self.c_cerca.installEventFilter(self)

        capsa = QVBoxLayout(self)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.setSpacing(0)
        capsa.addLayout(barra)
        capsa.addWidget(self.barra_cerca)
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
        self._mostra_pendent = None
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
        self._trobats, self._trobat = [], None
        self._zona = None
        if font is not None:
            for i in range(font.n):
                p = _Pagina(self, i)
                self._posa_cursor(p, Qt.CursorShape.CrossCursor if self.a_zona.isChecked() else None)
                p.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                p.setBackgroundRole(QPalette.ColorRole.Base)
                p.setAutoFillBackground(True)  # abans de pintar-la, la pàgina ja hi és
                self._capsa.addWidget(p, 0, Qt.AlignmentFlag.AlignHCenter)
                self._pagines.append(p)
            self._capsa.setContentsMargins(font.marge, font.marge, font.marge, font.marge)
            self._capsa.setAlignment(Qt.AlignmentFlag.AlignHCenter | (
                Qt.AlignmentFlag.AlignTop if font.amplia else Qt.AlignmentFlag.AlignVCenter))
        self._maqueta()
        self._ves_a_fraccio(fraccio)
        if not self.barra_cerca.isHidden():
            if font is not None and font.te_text:
                self.refes_cerca(salta=False)
            else:
                self.amaga_cerca(focus=False)

    def buida(self) -> None:
        self.posa_font(None)

    # ------------------------------------------------------------ zoom

    def factor(self) -> float:
        """El zoom d'ara (1 = 100 %), també quan s'ajusta a l'amplada."""
        if self.font is None:
            return 1.0
        if self.zoom is not None:
            return self.zoom
        if not self.font.amplia:
            return self._factor_imatge()
        disponible = self.desplacament.viewport().width() - 2 * MARGE
        mes_ampla = max(self.font.mida(i)[0] for i in range(self.font.n)) * self.font.unitat
        return max(disponible, 50) / mes_ampla

    def _factor_imatge(self) -> float:
        """El d'una imatge ajustada: tota l'amplada del panell o, si és més petita, la mida real.
        Es calcula amb la mida del panell sense barres, no amb la d'ara: si no, una imatge que hi
        cap just faria sortir la barra, s'encongiria, la barra marxaria i tornaria a començar."""
        w, h = self.font.mida(0)
        vista = self.desplacament.maximumViewportSize()
        amplada, alcada = max(vista.width(), 50), max(vista.height(), 50)
        f = min(amplada / w, 1.0)
        if round(h * f) <= alcada:
            return f
        barra = self.desplacament.verticalScrollBar().sizeHint().width()
        amb_barra = min(max(amplada - barra, 50) / w, 1.0)
        # Amb el lloc de la barra ja no caldria la barra: tan gran com hi cap sense.
        return amb_barra if round(h * amb_barra) > alcada else alcada / h

    def posa_zoom(self, zoom: float | None) -> None:
        self.zoom = None if zoom is None else max(ZOOMS[0], min(ZOOMS[-1], zoom))
        self._remaqueta()
        self.zoom_canviat.emit()

    def _remaqueta(self) -> None:
        """Amb un altre zoom o una altra amplada, la mateixa pàgina a dalt (no la mateixa
        fracció del document: amb pàgines de mides diferents, o en canviar l'alçada de la
        vista, se n'aniria a una altra)."""
        if self._pendent is None and self._dalts:
            if self._curt is not None and self._curt[1] == self.desplacament.verticalScrollBar().value():
                self._pendent = self._lloc(self._curt[0])  # on s'anava, no fins on s'ha pogut arribar
            else:
                self._pendent = self.posicio()
        self._maqueta()
        self._aplica_pendent()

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
        self._curt = None
        self._ressalts.clear()  # amb el zoom d'abans
        for i in self._pintades:
            self._pagines[i].clear()
        self._pintades.clear()
        if self.font is not None:
            f = self.factor() * self.font.unitat
            y = self.font.marge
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

    def etiqueta(self, i: int) -> str:
        """Com es diu la pàgina `i` (0, la primera): la numeració impresa, si n'hi ha, o la posició."""
        etiquetes = self.font.etiquetes if self.font is not None else None
        return etiquetes[i] if etiquetes and i < len(etiquetes) and etiquetes[i] else str(i + 1)

    def ves_a_pagina(self, i: int) -> None:
        """La pàgina `i` (0, la primera), a dalt del panell; si el document s'acaba abans, tan
        amunt com es pugui. La caixa diu `i` fins que es torna a moure."""
        if not 0 <= i < len(self._dalts):
            return
        barra = self.desplacament.verticalScrollBar()
        barra.setValue(self._dalts[i] - self.font.marge)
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
        return self._lloc(self.desplacament.verticalScrollBar().value())

    def _lloc(self, dalt: int) -> tuple[int, float]:
        """La pàgina i la part que se n'ha passat, amb `dalt` a dalt del panell."""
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
        self._mostra_pendent = None
        self._maqueta()
        self._aplica_pendent()
        QTimer.singleShot(0, self._aplica_pendent)  # el desplaçament encara pot no tenir la mida nova
        self.zoom_canviat.emit()

    def situa(self, pagina: int, dins: float = 0.0) -> None:
        """Va a la pàgina `pagina` (0, la primera; `dins`, com a `posicio`) sense tornar a
        maquetar ni a pintar el document, que ja hi és: quan Qt hagi col·locat les pàgines (un
        document que s'acaba de posar encara no les té, i en fer-ho tornaria a dalt), i si no es
        veu, quan es vegi."""
        if self.font is None:
            return
        self._pendent = (min(max(0, pagina), self.font.n - 1), dins)
        self._mostra_pendent = None
        QTimer.singleShot(0, self._aplica_pendent)

    def _aplica_pendent(self) -> None:
        if self._pendent is None or self.font is None or not self._dalts:
            return
        i, dins = self._pendent
        self.contingut.adjustSize()
        barra = self.desplacament.verticalScrollBar()
        valor = round(self._dalts[i] + dins * (self._baixos[i] - self._dalts[i]))
        barra.setValue(valor)
        self._curt = (valor, barra.value()) if barra.value() < valor else None
        if self.desplacament.isVisible() and (barra.value() == valor or barra.maximum() > 0):
            self._pendent = None  # s'hi ha arribat (o tan avall com es pot)
            if self._mostra_pendent is not None:  # l'àncora d'un enllaç (`ves_al_text`)
                mostra, self._mostra_pendent = self._mostra_pendent, None
                self._fes_visible(*mostra)
        self._pinta_visibles()
        self._actualitza_barra()

    def _acaba_d_arribar(self) -> None:
        """La barra ha canviat de mida. Si en anar a un lloc encara tenia la d'abans i s'hi ha quedat
        curt (a la darrera pàgina), s'hi acaba d'arribar, si ningú no s'ha mogut mentrestant."""
        if self._curt is None:
            return
        valor, arribat = self._curt
        barra = self.desplacament.verticalScrollBar()
        if barra.value() != arribat:
            self._curt = None
            return
        barra.setValue(valor)
        self._curt = (valor, barra.value()) if barra.value() < valor else None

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

    # ------------------------------------------------------------ cercar

    def opcions_cerca(self) -> Opcions:
        return Opcions(self.x_majuscules.isChecked(), self.x_accents.isChecked(), self.x_paraula.isChecked())

    def mostra_cerca(self, text: str | None = None) -> bool:
        """Ctrl+F amb el teclat al visor: la barra de cerca (amb `text`, o el seleccionat si és
        d'una sola línia). False si el document no té text (una imatge, un PDF escanejat)."""
        if self.font is None or not self.font.te_text:
            return False
        if text is None and self.te_seleccio():
            seleccionat = self.text_seleccionat()
            text = seleccionat if "\n" not in seleccionat else None
        if text:
            self.c_cerca.blockSignals(True)
            self.c_cerca.setText(text)
            self.c_cerca.blockSignals(False)
        self.barra_cerca.show()
        self.c_cerca.setFocus()
        self.c_cerca.selectAll()
        self.refes_cerca(salta=True)
        return True

    def amaga_cerca(self, focus: bool = True) -> None:
        self._t_cerca.stop()
        self.barra_cerca.hide()
        self._trobats, self._trobat = [], None
        if focus:
            self.desplacament.setFocus()

    def refes_cerca(self, salta: bool) -> None:
        """Torna a cercar a tot el document. Amb `salta`, va a la primera des de la pàgina que es veu."""
        self._t_cerca.stop()
        consulta = self.c_cerca.text()
        if self.font is None or not self.font.te_text or not consulta:
            self._trobats, self._trobat = [], None
        else:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # la primera, llegeix totes les pàgines
            try:
                self._trobats = self.font.cerca(consulta, self.opcions_cerca())
            finally:
                QApplication.restoreOverrideCursor()
            self._trobat = None
            if salta and self._trobats:
                actual = self.pagina_actual()
                self._ves_al_trobat(next((k for k, t in enumerate(self._trobats) if t[0] >= actual), 0))
                return
        self._actualitza_cerca()

    def cerca_seguent(self, enrere: bool = False) -> None:
        """La coincidència següent (o l'anterior), des de la que hi ha o la selecció; s'hi torna a
        començar en arribar al final."""
        if self.barra_cerca.isHidden() or not self.c_cerca.text():
            self.mostra_cerca()
            return
        if self._t_cerca.isActive():
            self.refes_cerca(salta=False)
        if not self._trobats:
            self._actualitza_cerca()
            return
        if self._trobat is not None:
            k = self._trobat + (-1 if enrere else 1)
        elif self.te_seleccio():
            (p0, k0), (p1, k1) = sorted([self._ancora, self._cap])
            if enrere:
                k = max((k for k, t in enumerate(self._trobats) if (t[0], t[2]) <= (p0, k0)), default=-1)
            else:
                k = next((k for k, t in enumerate(self._trobats) if (t[0], t[1]) >= (p1, k1)), len(self._trobats))
        else:
            actual = self.pagina_actual()
            k = next((k for k, t in enumerate(self._trobats) if t[0] >= actual), len(self._trobats))
            if enrere:
                k -= 1
        self._ves_al_trobat(k % len(self._trobats))

    def _ves_al_trobat(self, k: int) -> None:
        self._trobat = k
        i, a, b = self._trobats[k]
        self.selecciona((i, a), (i, b))
        self._fes_visible(i, a, b)
        self._actualitza_cerca()

    def ves_al_text(self, pagina: int, inici: str, fi: str = "") -> bool:
        """L'àncora d'un enllaç (`FontPdf.troba_ancora`), seleccionada i a la vista: ara, si es
        veu, i si no, quan es vegi. False (i no es mou) si no s'hi troba."""
        if self.font is None or not self.font.te_text:
            return False
        trobat = self.font.troba_ancora(pagina, inici, fi)
        if trobat is None:
            return False
        (p0, k0), (p1, k1) = trobat
        self.selecciona((p0, k0), (p1, k1))
        self._pendent = (p0, 0.0)
        self._mostra_pendent = (p0, k0, k1 if p1 == p0 else self.font.caracters(p0))
        QTimer.singleShot(0, self._aplica_pendent)
        return True

    def _fes_visible(self, i: int, a: int, b: int) -> None:
        """Que es vegi el text entre `a` i `b` de la pàgina `i`: la pàgina pintada i el text a un
        terç del panell."""
        pagina = self._pagines[i]
        rects = self.font.rectangles(i, a, b, pagina.width(), pagina.height())
        dins = int(rects[0].top()) if rects else 0
        barra = self.desplacament.verticalScrollBar()
        visible = self.desplacament.viewport().height()
        y = self._dalts[i] + dins
        if not barra.value() <= y <= barra.value() + visible - 2 * pagina.fontMetrics().height():
            barra.setValue(y - visible // 3)
        if rects:
            hbarra = self.desplacament.horizontalScrollBar()
            x = pagina.x() + int(rects[0].left())
            if not hbarra.value() <= x <= hbarra.value() + self.desplacament.viewport().width():
                hbarra.setValue(x - self.desplacament.viewport().width() // 3)
        self._pinta_visibles()

    def _actualitza_cerca(self) -> None:
        n = len(self._trobats)
        if not self.c_cerca.text():
            self.e_cerca.clear()
        elif n == 0:
            self.e_cerca.setText(_("Cap"))
        elif self._trobat is None:
            self.e_cerca.setText(ngettext("{} coincidència", "{} coincidències", n).format(n))
        else:
            i = self._trobats[self._trobat][0]
            self.e_cerca.setText(_("{} de {} (pàg. {})").format(self._trobat + 1, n, self.etiqueta(i)))
        self.c_cerca.setStyleSheet("" if n or not self.c_cerca.text() else "QLineEdit { color: palette(link); }")
        for b in (self.b_cerca_anterior, self.b_cerca_seguent):
            b.setEnabled(n > 0)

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

    def text_per_ancora(self) -> str:
        """El text seleccionat com es cerca (`FontPdf.cercable_entre`), per fer-ne l'àncora d'un
        enllaç: les pàgines, separades per un espai."""
        return " ".join(self.font.cercable_entre(i, a, b) for i, a, b in self._trams())

    def text_seleccionat(self) -> str:
        """El text seleccionat, net per enganxar-lo (`text_net`); les pàgines, separades per un
        salt de línia."""
        return "\n".join(text_net(self.font.text_entre(i, a, b)).strip("\n") for i, a, b in self._trams())

    def pagines_seleccionades(self) -> tuple[int, int] | None:
        """La primera i la darrera pàgina (0, la primera) amb text seleccionat, o None."""
        trams = self._trams()
        return (trams[0][0], trams[-1][0]) if trams else None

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
        if self.font is not None and event.button() == Qt.MouseButton.LeftButton and (
                self.a_zona.isChecked() or event.modifiers() & Qt.KeyboardModifier.AltModifier):
            self.desplacament.setFocus()
            self.selecciona(None, None)
            punt = self._dins(pagina, event.position())
            self._zona = (pagina.i, punt, punt)
            pagina.update()
            return True
        if self.font is None or not self.font.te_text or event.button() != Qt.MouseButton.LeftButton:
            return False
        self.desplacament.setFocus()
        self._trobat = None  # el següent de la cerca, des d'on es fa clic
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
        if self._zona is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._desplaca_si_surt(event)
            i, inici, _ara = self._zona
            desti = self._pagines[i]
            punt = QPointF(pagina.mapTo(desti, event.position().toPoint()))
            self._zona = (i, inici, self._dins(desti, punt))
            desti.update()
            return True
        if not self._arrossega or not event.buttons() & Qt.MouseButton.LeftButton:
            return False
        self._desplaca_si_surt(event)
        i, punt = self._pagina_i_punt(pagina, event.position())
        self.selecciona(self._ancora, (i, self._posicio(i, punt)))
        return True

    def _desplaca_si_surt(self, event) -> None:
        """Si el ratolí surt per dalt o per baix, el document s'hi mou."""
        vista = self.desplacament.viewport()
        y = vista.mapFromGlobal(event.globalPosition().toPoint()).y()
        barra = self.desplacament.verticalScrollBar()
        if y < 0:
            barra.setValue(barra.value() + y)
        elif y > vista.height():
            barra.setValue(barra.value() + y - vista.height())

    def _amollat(self) -> None:
        self._arrossega = False
        if self._zona is None:
            return
        i = self._zona[0]
        zona = self.zona_a(i)
        self._zona = None
        self._pagines[i].update()
        p = self._pagines[i]
        if zona is None or zona.width() < MIDA_ZONA or zona.height() < MIDA_ZONA or not p.width() or not p.height():
            return  # un clic, o una zona massa petita: no es retalla res
        self.a_zona.setChecked(False)  # l'acció, per a un sol retall
        self.zona_triada.emit(i, QRectF(zona.x() / p.width(), zona.y() / p.height(),
                                        zona.width() / p.width(), zona.height() / p.height()))

    # ------------------------------------------------------------ retallar una zona

    @staticmethod
    def _dins(pagina: _Pagina, punt: QPointF) -> QPointF:
        """`punt`, dins de la pàgina (la zona no en surt)."""
        return QPointF(max(0.0, min(float(pagina.width()), punt.x())),
                       max(0.0, min(float(pagina.height()), punt.y())))

    def zona_a(self, i: int) -> QRectF | None:
        """La zona que s'arrossega, si és a la pàgina `i` (en píxels de la pàgina)."""
        if self._zona is None or self._zona[0] != i:
            return None
        return QRectF(self._zona[1], self._zona[2]).normalized()

    def retalla(self, i: int, zona: QRectF) -> QImage:
        """La `zona` de la pàgina `i` (en fraccions, 0-1) com a imatge: d'un PDF, a
        `retall.PPP` punts per polzada; d'una imatge, a la mida real."""
        from ..nucli.retall import PPP
        if isinstance(self.font, FontPdf):
            return self.font.retalla(i, zona, PPP)
        return self.font.retalla(i, zona)

    def _zona_commutada(self, actiu: bool) -> None:
        cursor = Qt.CursorShape.CrossCursor if actiu else None
        for p in self._pagines:
            self._posa_cursor(p, cursor)
        if actiu:
            self.desplacament.setFocus()

    def _posa_cursor(self, pagina: _Pagina, cursor) -> None:
        if cursor is not None:
            pagina.setCursor(cursor)
        elif self.font is not None and self.font.te_text:
            pagina.setCursor(Qt.CursorShape.IBeamCursor)
        else:
            pagina.unsetCursor()

    def _doble_clic(self, pagina: _Pagina, event) -> bool:
        if self.font is None or not self.font.te_text or event.button() != Qt.MouseButton.LeftButton:
            return False
        punt = event.position()
        inici, fi = self.font.tram_de(pagina.i, punt.x(), punt.y(), pagina.width(), pagina.height(), linia=False)
        self.selecciona((pagina.i, inici), (pagina.i, fi))
        self._arrossega = False
        self._darrer_doble = (time.monotonic(), punt.toPoint())
        return True

    def url_a(self, pagina: "_Pagina", punt: QPoint) -> str | None:
        """L'adreça de fora de l'enllaç que hi ha a `punt` de la pàgina, si el document en sap."""
        url_a = getattr(self.font, "url_a", None)
        if url_a is None:
            return None
        return url_a(pagina.i, punt.x(), punt.y(), pagina.width(), pagina.height())

    def menu(self, on: QPoint | None = None, url: str | None = None,
             lloc: tuple[int, QPointF] | None = None) -> QMenu:
        """El menú del botó dret d'una pàgina (a part, per a les proves: sense `on`, no s'obre),
        amb l'enllaç de fora `url` on s'ha fet clic, si n'hi ha, i `lloc` (pàgina, punt de la
        pàgina pintada), on s'ha fet clic, per a *Enllaça aquí a la nota*."""
        menu = QMenu(self)
        self._lloc_menu, self._lloc_punt = None, lloc
        if url is not None:
            menu.addAction(_("&Obre l'enllaç al navegador"), lambda: self.url_demanat.emit(url))
            menu.addAction(_("Copia l'&adreça de l'enllaç"), lambda: QApplication.clipboard().setText(url))
            menu.addSeparator()
        copia = menu.addAction(_("&Copia") + "\t" + QKeySequence(QKeySequence.StandardKey.Copy).toString(
            QKeySequence.SequenceFormat.NativeText), self.copia)
        copia.setEnabled(self.te_seleccio())
        if self.accio_cita is not None and self.te_seleccio():
            menu.addAction(self.accio_cita)
        if self.accio_enllac is not None and not self.te_seleccio() and isinstance(self.font, FontPdf):
            self._lloc_menu = lloc
            menu.addAction(self.accio_enllac)
        if self.accio_idea is not None and self.accio_idea.isEnabled():
            text = _("Crea una &idea amb aquest text…") if self.te_seleccio() else _("Crea una &idea…")
            menu.addAction(text, self.idea_demanada.emit)
        self._menu_punts(menu, lloc)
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
            executa(menu, on)
            self._lloc_menu = self._lloc_punt = None
        return menu

    # ------------------------------------------------------------ punts de llibre (§38)

    def _menu_punts(self, menu: QMenu, lloc: tuple[int, QPointF] | None) -> None:
        if self.accio_punt is None or not isinstance(self.font, FontPdf):
            return
        menu.addSeparator()
        menu.addAction(self.accio_punt)
        if self.punts:
            sub = menu.addMenu(_("&Ves a un punt de llibre"))
            for p in self.punts:
                pagina = _("p. {}").format(p.num)
                text = f"{pagina} · {p.nom}" if p.nom else pagina
                sub.addAction(text.replace("&", "&&"), lambda p=p: self.punt_triat.emit(p))
        if (punt := self.punt_a(*lloc) if lloc is not None else None) is not None:
            nom = (punt.nom or _("p. {}").format(punt.num)).replace("&", "&&")
            menu.addAction(_("Es&borra el punt de llibre «{}»").format(nom), lambda: self.punt_esborrat.emit(punt))
        menu.addSeparator()

    def posa_punts(self, punts: list) -> None:
        """Els punts de llibre del document, per ordre; es pinten al marge."""
        canvien = {p.pagina for p in [*self.punts, *punts]}
        self.punts = list(punts)
        for i in canvien:
            if i < len(self._pagines):
                self._pagines[i].update()

    def marques_de(self, i: int) -> list[tuple[object, QRectF]]:
        """Els punts de la pàgina `i` i on se'n pinta el senyal (en píxels de la pàgina)."""
        alcada = self._pagines[i].height() if i < len(self._pagines) else 0
        dalt = lambda p: max(0.0, min(alcada - ALT_PUNT, p.dins * alcada - ALT_PUNT / 2))  # noqa: E731
        return [(p, QRectF(1, dalt(p), AMPLE_PUNT, ALT_PUNT)) for p in self.punts if p.pagina == i]

    def punt_a(self, i: int, punt: QPointF) -> object | None:
        """El punt de llibre que hi ha a l'alçada de `punt`, el més proper."""
        lluny = lambda m: abs(m[1].center().y() - punt.y())  # noqa: E731
        m = min(self.marques_de(i), key=lluny, default=None)
        return m[0] if m is not None and lluny(m) <= ALT_PUNT else None

    def lloc_per_punt(self) -> tuple[int, float, str, tuple[str, str] | None] | None:
        """On va un punt de llibre nou: (pàgina, part de l'alçada, text, àncora). El text
        seleccionat, si el botó dret s'hi ha fet a sobre (o no ve del botó dret); si no, la línia on
        s'ha fet clic, o la de dalt de tot del panell. None si no hi ha cap PDF."""
        if not isinstance(self.font, FontPdf) or not self._pagines:
            return None
        clic = self._lloc_punt
        if self.te_seleccio() and (clic is None or any(r.top() <= clic[1].y() <= r.bottom()
                                                       for r in self._ressalt(clic[0]))):
            i, _inici, _fi = self._trams()[0]
            rects = self._ressalt(i)
            y = rects[0].center().y() if rects else 0.0
            return i, y / self._pagines[i].height(), self.text_seleccionat(), cita.ancora(self.text_per_ancora())
        if clic is not None:
            i, punt = clic
        else:
            i = self.pagina_actual()
            dalt = self.desplacament.verticalScrollBar().value() - self._dalts[i]
            punt = QPointF(self._pagines[i].width() / 2, max(0, dalt) + ALT_PUNT)
        pagina = self._pagines[i]
        inici, fi = self.font.tram_de(i, punt.x(), punt.y(), pagina.width(), pagina.height(), linia=True)
        # A l'alçada de la línia que li dona el nom, si el clic hi és a sobre (o no n'hi ha hagut).
        y, rects = punt.y(), self.font.rectangles(i, inici, fi, pagina.width(), pagina.height())
        rect = next((r for r in rects if r.top() <= y <= r.bottom()), rects[0] if rects and clic is None else None)
        if rect is not None:
            y = rect.center().y()
        return (i, y / pagina.height(), text_net(self.font.text_entre(i, inici, fi)),
                self.font.ancora_de_linia(i, inici, fi) if fi > inici else None)

    def ves_al_punt(self, punt) -> None:
        """El punt a la vista, una mica per sota de dalt de tot."""
        self.situa(punt.pagina, max(0.0, punt.dins - AIRE_PUNT))

    def lloc_per_enllac(self) -> tuple[int, tuple[str, str] | None] | None:
        """On porta *Enllaça aquí a la nota*: (pàgina, àncora de la línia, `ancora_de_linia`).
        La línia és la del botó dret o, si no, la del principi de la selecció; sense cap de les
        dues, la pàgina que es veu, sense àncora. None si no hi ha cap PDF."""
        if not isinstance(self.font, FontPdf):
            return None
        if self._lloc_menu is not None:
            i, punt = self._lloc_menu
            pagina = self._pagines[i]
            inici, fi = self.font.tram_de(i, punt.x(), punt.y(), pagina.width(), pagina.height(), linia=True)
        elif self.te_seleccio():
            i, k = min(self._ancora, self._cap)
            text = self.font._text(i).text
            inici, fi = k, k
            while inici > 0 and text[inici - 1] not in "\r\n":
                inici -= 1
            while fi < len(text) and text[fi] not in "\r\n":
                fi += 1
        else:
            return self.pagina_actual(), None
        return i, (self.font.ancora_de_linia(i, inici, fi) if fi > inici else None)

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

    def _accio_d_extrem(self, event):
        """Inici i Fi (amb Ctrl o sense): el principi o el final del document, o None."""
        if event.modifiers() & ~(Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.KeypadModifier):
            return None
        return {Qt.Key.Key_Home: self.ves_al_principi, Qt.Key.Key_End: self.ves_al_final}.get(event.key())

    def ves_al_principi(self) -> None:
        barra = self.desplacament.verticalScrollBar()
        barra.setValue(barra.minimum())

    def ves_al_final(self) -> None:
        barra = self.desplacament.verticalScrollBar()
        barra.setValue(barra.maximum())

    def eventFilter(self, obj, event) -> bool:
        if obj is self.desplacament and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) \
                and event.key() == Qt.Key.Key_Escape and self.a_zona.isChecked():
            if event.type() == QEvent.Type.KeyPress:
                self.a_zona.setChecked(False)
            event.accept()  # Esc desactiva la zona, no torna a l'editor
            return True
        if obj is self.desplacament and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) \
                and self.font is not None and (fn := self._accio_d_extrem(event)) is not None:
            if event.type() == QEvent.Type.KeyPress:
                fn()
            event.accept()  # Inici i Fi són del visor
            return True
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
        if obj is self.c_cerca and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) \
                and event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.type() == QEvent.Type.ShortcutOverride:
                event.accept()  # les tecles són de la caixa, no de les dreceres de la finestra
                return True
            if event.key() == Qt.Key.Key_Escape:
                self.amaga_cerca()
            else:
                self.cerca_seguent(enrere=bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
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
