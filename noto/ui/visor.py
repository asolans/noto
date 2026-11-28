"""Visor de PDF i d'imatges per al panell de consulta (només lectura).

Un PDF es pinta amb pypdfium2 (si hi és); una imatge, amb el que porta Qt. Les pàgines
es pinten quan es veuen i es deixen anar quan queden lluny, perquè un PDF llarg no
ompli la memòria ni trigui a obrir-se.
"""

from __future__ import annotations

from bisect import bisect_right
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QImage, QImageReader, QKeySequence, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout, QLabel, QLineEdit, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..i18n import _

try:
    import pypdfium2 as pdfium
except Exception:  # sense pypdfium2, o sense la seva biblioteca (un paquet mal fet): els PDF, fora
    pdfium = None

# Els factors de zoom per on passen −, + i Ctrl+roda.
ZOOMS = (0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)
MARGE = 12  # al voltant de les pàgines, en píxels
ESPAI = 10  # entre pàgines
ESPERA_MAQUETA_MS = 60  # en canviar la mida del panell, es torna a maquetar quan s'atura
# Les pàgines més lluny que això (en pantalles) es deixen anar.
PANTALLES_A_LA_MEMORIA = 3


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

    def tanca(self) -> None:
        self.pdf.close()


def obre(cami: Path) -> FontImatge | FontPdf:
    """La font per mostrar `cami`, o NoEsPotMostrar."""
    return FontPdf(cami) if cami.suffix.lower() == ".pdf" else FontImatge(cami)


class VisorPagines(QWidget):
    """Les pàgines, una sota l'altra, amb zoom (−, +, amplada) i on s'és (pàgina x de n)."""

    zoom_canviat = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.font = None
        self.zoom: float | None = None  # None: ajusta a l'amplada
        self._pagines: list[QLabel] = []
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
        if font is not None:
            for _i in range(font.n):
                p = QLabel()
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
