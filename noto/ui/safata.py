"""La franja de la safata, a sota del Pla del llibre (`01 - Format.md`, §37).

Les peces que encara no se sap on van, en targetes, una al costat de l'altra. Només les mostra
i en deixa agafar: arrossegar ho porta tot `VistaPla`, també quan es comença aquí.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, QRect, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPainter, QPalette, QPen, QTextLayout, QTextOption
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QToolTip

from ..i18n import _, ngettext
from ..nucli import safata as sf
from ..nucli import sinopsi as sn
from . import temes

AMPLE, MARGE, LINIES = 220, 8, 3  # el d'una targeta, el d'entre targetes i les línies de sinopsi


@dataclass
class _Targeta:
    element: object
    escena: int | None  # None: un capítol apartat
    titol: str
    sinopsi: str
    peu: str = ""
    marc: QRect = field(default_factory=QRect)


class FranjaSafata(QAbstractScrollArea):
    def __init__(self, outliner):
        super().__init__(outliner)
        self.outliner = outliner
        self.targetes: list[_Targeta] = []
        self.actual: int | None = None
        self.ressaltada = False  # s'hi està a punt de deixar una peça
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setProperty("camp", True)
        self.viewport().setMouseTracking(True)

    def refes(self) -> None:
        p = self.outliner.projecte
        self.targetes = []
        if p is not None:
            for f in sf.capitols(p):
                n = len(f.estructura.escenes)
                self.targetes.append(_Targeta(
                    f, None, f.titol, sn.per_mostrar(f.capcalera.text_de("sinopsi") or ""),
                    _("Capítol") + (" · " + ngettext("{} escena", "{} escenes", n).format(n) if n else "")))
            if (f := sf.soltes(p)) is not None:
                for i, e in enumerate(f.estructura.escenes):
                    text = sn.per_mostrar((e.metadades or {}).get("sinopsi", ""), True)
                    self.targetes.append(_Targeta(f, i, e.titol, text))
        if self.actual is not None:
            self.actual = min(self.actual, len(self.targetes) - 1) if self.targetes else None
        self._maqueta()

    def _lletra(self, part: str) -> QFont:
        lletra = QFont(self.font())
        if part == "titol":
            lletra.setWeight(QFont.Weight.DemiBold)
        elif part == "peu" and lletra.pointSizeF() > 0:
            lletra.setPointSizeF(lletra.pointSizeF() * 0.88)
        elif part == "buida":
            lletra.setItalic(True)
        return lletra

    def _maqueta(self) -> None:
        linia = self.fontMetrics().lineSpacing()
        alt = linia * (LINIES + 2) + 16 if self.targetes else linia + 12
        x = MARGE
        for t in self.targetes:
            t.marc = QRect(x, MARGE, AMPLE, alt)
            x += AMPLE + MARGE
        barra = self.horizontalScrollBar()
        barra.setSingleStep(40)
        barra.setPageStep(self.viewport().width())
        barra.setRange(0, max(0, x - self.viewport().width()))
        # L'alçada de la barra hi és sempre que hi ha targetes: si no, ballaria en aparèixer.
        self.setFixedHeight(alt + 2 * MARGE + (barra.sizeHint().height() if self.targetes else 0) + 2)
        self.viewport().update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._maqueta()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._maqueta()

    def scrollContentsBy(self, _dx: int, _dy: int) -> None:
        self.viewport().update()

    def ressalta(self, si: bool) -> None:
        if si != self.ressaltada:
            self.ressaltada = si
            self.viewport().update()

    # ------------------------------------------------------------ pintar

    def paintEvent(self, event) -> None:
        R = QPalette.ColorRole
        pal = QApplication.palette()
        finestra, text = pal.color(R.Window), pal.color(R.WindowText)
        base, text_base, accent = pal.color(R.Base), pal.color(R.Text), pal.color(R.Accent)
        fons = temes.barreja(finestra, accent, 0.18) if self.ressaltada else temes.barreja(finestra, text, 0.09)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(event.rect(), fons)
        if not self.targetes:
            p.setPen(temes.barreja(fons, text, 0.75))
            p.setFont(self._lletra("buida"))
            r = self.viewport().rect().adjusted(MARGE, 0, -MARGE, 0)
            avis = _("Safata: arrossega aquí el que encara no saps on va")
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter),
                       p.fontMetrics().elidedText(avis, Qt.TextElideMode.ElideRight, r.width()))
        p.translate(-self.horizontalScrollBar().value(), 0)
        agafada = self.outliner.vista_pla.arrossegat
        for i, t in enumerate(self.targetes):
            es_actual = i == self.actual and self.hasFocus()
            p.setOpacity(0.35 if agafada is not None and agafada[:2] == (t.element, t.escena) else 1)
            p.setBrush(base)
            gruix = 2 if es_actual else 1
            p.setPen(QPen(accent if es_actual else temes.barreja(finestra, text, 0.18), gruix))
            m = gruix / 2
            p.drawRoundedRect(QRectF(t.marc).adjusted(m, m, -m, -m), 6, 6)
            r = t.marc.adjusted(10, 8, -10, -8)
            p.setPen(text_base)
            lletra = self._lletra("titol")
            p.setFont(lletra)
            mida = QFontMetrics(lletra)
            p.drawText(r, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop),
                       mida.elidedText(t.titol, Qt.TextElideMode.ElideRight, r.width()))
            atenuat = temes.barreja(base, text_base, 0.7)
            peu = QFontMetrics(self._lletra("peu")).lineSpacing() if t.peu else 0
            if not t.sinopsi:
                p.setPen(atenuat)
            self._pinta_sinopsi(p, r.adjusted(0, mida.lineSpacing() + 2, 0, -peu), t.sinopsi)
            if t.peu:
                p.setPen(atenuat)
                p.setFont(self._lletra("peu"))
                p.drawText(r, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom), t.peu)
        p.end()

    def _pinta_sinopsi(self, p: QPainter, r: QRect, sinopsi: str) -> None:
        """Les línies que hi caben; l'última, amb «…» si en queda."""
        lletra = self._lletra("sinopsi" if sinopsi else "buida")
        text = " ".join(sinopsi.split()) or _("Sense sinopsi")
        p.setFont(lletra)
        mida = QFontMetrics(lletra)
        caben = max(1, (r.height() + 2) // mida.lineSpacing())
        disposicio = QTextLayout(text, lletra)
        disposicio.setTextOption(QTextOption(Qt.AlignmentFlag.AlignLeft))
        disposicio.beginLayout()
        inicis = []
        while (linia := disposicio.createLine()).isValid():
            linia.setLineWidth(r.width())
            inicis.append((linia.textStart(), linia.textLength()))
        disposicio.endLayout()
        # Les posicions són en UTF-16, com a tot Qt.
        dades = text.encode("utf-16-le")
        for k, (inici, llarg) in enumerate(inicis[:caben]):
            ultima = k == caben - 1 and len(inicis) > caben
            tros = dades[2 * inici:None if ultima else 2 * (inici + llarg)].decode("utf-16-le")
            if ultima:
                tros = mida.elidedText(tros, Qt.TextElideMode.ElideRight, r.width())
            p.drawText(r.left(), r.top() + k * mida.lineSpacing() + mida.ascent(), tros)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        if self.actual is None and self.targetes:
            self.actual = 0
        self.viewport().update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.viewport().update()

    # ------------------------------------------------------------ ratolí i teclat

    def _a_sota(self, pos) -> int | None:
        punt = pos.toPoint() if hasattr(pos, "toPoint") else pos
        punt.setX(punt.x() + self.horizontalScrollBar().value())
        return next((i for i, t in enumerate(self.targetes) if t.marc.contains(punt)), None)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and self.outliner.vista_pla.vol_la_tecla(event):
            event.accept()
            return True
        return super().event(event)

    def viewportEvent(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            i = self._a_sota(event.pos())
            text = self.targetes[i].sinopsi if i is not None else ""
            QToolTip.showText(event.globalPos(), text, self.viewport())
            return True
        return super().viewportEvent(event)

    def mousePressEvent(self, event) -> None:
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.actual = self._a_sota(event.position())
        self.viewport().update()
        if event.button() == Qt.MouseButton.LeftButton and self.actual is not None:
            t = self.targetes[self.actual]
            self.outliner.vista_pla.agafa(t.element, t.escena, t.titol, event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.outliner.vista_pla.arrossega(event.globalPosition().toPoint())
        else:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor if self._a_sota(event.position()) is not None
                                      else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.outliner.vista_pla.deixa(event.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and (i := self._a_sota(event.position())) is not None:
            self.outliner.obre_de_la_safata.emit(self.targetes[i].element, self.targetes[i].escena)

    def wheelEvent(self, event) -> None:
        # La roda va de dalt a baix i la franja, de costat.
        d = event.angleDelta()
        barra = self.horizontalScrollBar()
        barra.setValue(barra.value() - (d.x() or d.y()))
        event.accept()

    def contextMenuEvent(self, event) -> None:
        if event.reason() == event.Reason.Mouse:
            self.actual = self._a_sota(event.pos())
            punt = event.globalPos()
        elif self.actual is not None:
            r = self.targetes[self.actual].marc.translated(-self.horizontalScrollBar().value(), 0)
            punt = self.viewport().mapToGlobal(r.center())
        if self.actual is not None:
            self.viewport().update()
            t = self.targetes[self.actual]
            self.outliner.menu_safata_demanat.emit(punt, t.element, t.escena)

    def keyPressEvent(self, event) -> None:
        K, tecla = Qt.Key, event.key()
        if self.outliner.vista_pla.tecla_comuna(event):
            return
        if tecla in (K.Key_Left, K.Key_Right) and self.targetes:
            i = (self.actual or 0) + (1 if tecla == K.Key_Right else -1)
            self.actual = max(0, min(i, len(self.targetes) - 1))
            r = self.targetes[self.actual].marc
            barra = self.horizontalScrollBar()
            if r.left() - MARGE < barra.value():
                barra.setValue(r.left() - MARGE)
            elif r.right() + MARGE > barra.value() + self.viewport().width():
                barra.setValue(r.right() + MARGE - self.viewport().width())
            self.viewport().update()
        elif tecla in (K.Key_Return, K.Key_Enter) and self.actual is not None:
            t = self.targetes[self.actual]
            self.outliner.obre_de_la_safata.emit(t.element, t.escena)
        else:
            super().keyPressEvent(event)
