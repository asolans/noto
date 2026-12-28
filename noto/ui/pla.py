"""El Pla del llibre: les sinopsis del manuscrit, per llegir-les seguides (`01 - Format.md`, §37).

Cada capítol és un panell amb el títol i la sinopsi i, al costat, les escenes en targetes.
És una altra vista de les files de l'outliner: el model, els filtres i la fila actual són els
seus, i aquí no es guarda res (P1). Es pinta tot en un sol giny (un llibre pot tenir centenars
d'escenes), i només hi ha un camp de text, el de la peça que s'edita. Els canvis surten amb
`Outliner.canvi`, com els d'una cel·la, i les peces noves, amb `Outliner.nova_peca`. Arrossegar
és comú amb la safata (`noto/ui/safata.py`) i s'acaba amb `Outliner.peca_moguda`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, QLocale, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QCursor, QFont, QFontMetrics, QKeySequence, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..i18n import _, ngettext
from ..nucli import safata as sf
from ..nucli import sinopsi as sn
from . import icones, temes
from .estil_panell import vesteix_cella, vesteix_dialeg

TITOL, SINOPSI = "titol", "sinopsi"
MARGE, FARCIMENT, ENTRE = 12, 14, 8  # el de la vista, el d'un capítol i el d'entre escenes
AMPLE_MAX = 1200  # més ample, les línies de la sinopsi serien massa llargues per llegir
AMPLE_DUES = 560  # més estret, les escenes van a sota del capítol i no al costat
PAS_RODA = 24
GRUIX_BARRA = 4  # el de la llargada
VORA_DESPLACA = 36  # arrossegant prop de dalt o de baix, la vista es desplaça


@dataclass
class _Peca:
    """Un capítol o una escena, amb els llocs on es pinta (en coordenades del contingut)."""

    capitol: object
    escena: int | None
    titol: str
    sinopsi: str
    peu: str
    editable: bool
    cedit: bool = False
    estat: str = ""  # el d'una escena, el seu o el del capítol
    part: float = 0  # la llargada, respecte del capítol o l'escena més llargs del llibre
    marc: QRect = field(default_factory=QRect)
    r_titol: QRect = field(default_factory=QRect)
    r_sinopsi: QRect = field(default_factory=QRect)
    r_peu: QRect = field(default_factory=QRect)
    r_barra: QRect = field(default_factory=QRect)
    r_nova: QRect = field(default_factory=QRect)  # «+ Escena», als capítols

    @property
    def clau(self) -> tuple:
        # El camí, i no l'objecte: tornar a llegir el projecte en fa de nous.
        return self.capitol.cami, self.escena


class _QuadreSinopsi(QPlainTextEdit):
    def __init__(self, vista: "VistaPla", text: str):
        super().__init__(text, vista.viewport())
        self.vista = vista
        self.document().setDocumentMargin(3)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and self.vista.es_seva(event):
            event.accept()  # Esc i les altres són també dreceres de la finestra
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:
        if not self.vista.tecla_d_edicio(event):
            super().keyPressEvent(event)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.vista.focus_perdut(self, event.reason())


class _CampTitol(QLineEdit):
    def __init__(self, vista: "VistaPla", text: str):
        super().__init__(text, vista.viewport())
        self.vista = vista

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and self.vista.es_seva(event):
            event.accept()
            return True
        if event.type() == QEvent.Type.KeyPress and self.vista.tecla_d_edicio(event):
            return True  # aquí i no a `keyPressEvent`: Tab hi arriba abans
        return super().event(event)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.vista.focus_perdut(self, event.reason())


class VistaPla(QAbstractScrollArea):
    def __init__(self, outliner):
        super().__init__(outliner)
        self.outliner = outliner
        self.amb_escenes = True
        self.peces: list[_Peca] = []
        self.r_nou_capitol = QRect()
        self._alcades: dict[tuple, int] = {}
        self._sobre = None  # el «+» que té el cursor a sobre
        self._editor: QWidget | None = None
        self._editat: tuple | None = None  # (clau, camp) del que s'edita
        self._peca_editada: _Peca | None = None  # per desar-la encara que el filtre la tregui
        self._abans = ""
        self._agafat: tuple | None = None  # (element, escena, títol, punt), amb el botó premut
        self.arrossegat: tuple | None = None  # el mateix, quan ja s'arrossega
        self._desti: tuple | None = None  # (on, posició, marca)
        self._fantasma = QLabel(outliner)
        self._fantasma.setObjectName("fantasma")
        self._fantasma.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._fantasma.hide()
        self._t_desplaca = QTimer(self, interval=30)
        self._t_desplaca.timeout.connect(self._desplaca_arrossegant)
        self._sortint: QWidget | None = None  # el camp que ha perdut el focus
        self._t_sortida = QTimer(self, singleShot=True, interval=0)
        self._t_sortida.timeout.connect(self._acaba_si_n_ha_sortit)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setProperty("camp", True)
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().setSingleStep(PAS_RODA)
        outliner.vista.selectionModel().currentRowChanged.connect(self._actual_canviada)

    # ------------------------------------------------------------ contingut

    def refes(self) -> None:
        """Torna a llegir les files de l'outliner (les que deixa el filtre)."""
        from .outliner import COL_SINOPSI, ROL_CAPITOL, ROL_ESCENA, ROL_PROPI

        self.peces = []
        filtre = self.outliner.filtre
        nombre = QLocale().toString

        recomptes = [c.recompte() for c in self.outliner.projecte.capitols] if self.outliner.projecte else []
        maxims = max((t for t, _e in recomptes), default=0), max((n for _t, e in recomptes for n in e), default=0)

        def peca(index) -> _Peca:
            capitol, escena = index.data(ROL_CAPITOL), index.data(ROL_ESCENA)
            total, per_escena = capitol.recompte()
            n = total if escena is None else per_escena[escena] if escena < len(per_escena) else 0
            cel = index.siblingAtColumn(COL_SINOPSI)
            peu = ngettext("{} paraula", "{} paraules", n).format(nombre(n)) if n else _("Encara sense text")
            estat = capitol.capcalera.text_de("estat") or ""
            if escena is None:
                peu += " · " + estat if estat else ""
            else:
                # El d'una escena, només el que diu de nou: les paraules i l'estat, si en té un altre.
                propi = (capitol.escenes[escena].metadades or {}).get("estat") or estat
                peu = " · ".join(t for t in (peu if n else "", propi if propi != estat else "") if t)
                estat = propi
            maxim = maxims[escena is not None]
            titol = capitol.titol if escena is None else capitol.escenes[escena].titol
            if escena is None and capitol.tancat:
                titol += "  🔒"
            editable = bool(cel.flags() & Qt.ItemFlag.ItemIsEditable)
            return _Peca(capitol, escena, titol, sn.per_mostrar(cel.data(ROL_PROPI)), peu, editable,
                         cedit=self.outliner.es_cedit(capitol), estat=estat, part=n / maxim if maxim else 0)

        for i in range(filtre.rowCount()):
            index = filtre.index(i, 0)
            self.peces.append(peca(index))
            if self.amb_escenes:
                self.peces += [peca(filtre.index(j, 0, index)) for j in range(filtre.rowCount(index))]
        if self._editor is not None and self._peca_de(self._editat[0]) is None:
            self.acaba_edicio()  # el filtre l'ha treta de la vista
        self._maqueta()
        self.outliner.safata.refes()

    def posa_escenes(self, activa: bool) -> None:
        self.acaba_edicio()
        self.amb_escenes = activa
        self.refes()
        self.outliner.actualitza_llegenda()
        self.mostra_actual()

    def _peca_de(self, clau: tuple) -> _Peca | None:
        return next((p for p in self.peces if p.clau == clau), None)

    def actual(self) -> _Peca | None:
        lloc = self.outliner.actual()
        if lloc is None:
            return None
        capitol, escena = lloc
        return self._peca_de((capitol.cami, escena)) or self._peca_de((capitol.cami, None))

    # ------------------------------------------------------------ mides

    def _lletra(self, capitol: bool, camp: str) -> QFont:
        lletra = QFont(self.font())
        if camp == TITOL:
            lletra.setWeight(QFont.Weight.DemiBold)
            if capitol and lletra.pointSizeF() > 0:
                lletra.setPointSizeF(lletra.pointSizeF() * 1.2)
        elif camp == "peu" and lletra.pointSizeF() > 0:
            lletra.setPointSizeF(lletra.pointSizeF() * 0.88)
        elif camp == "buida":
            lletra.setItalic(True)
        return lletra

    def _alcada(self, text: str, lletra: QFont, ample: int) -> int:
        clau = (text, lletra.key(), ample)
        if clau not in self._alcades:
            if len(self._alcades) > 20_000:
                self._alcades.clear()
            mida, entre = QFontMetrics(lletra), self._entre_paragrafs(lletra)
            trossos = text.split("\n")
            self._alcades[clau] = sum(
                mida.boundingRect(QRect(0, 0, ample, 1_000_000), int(Qt.TextFlag.TextWordWrap), t).height()
                for t in trossos) + entre * (len(trossos) - 1)
        return self._alcades[clau]

    @staticmethod
    def _entre_paragrafs(lletra: QFont) -> int:
        return round(QFontMetrics(lletra).lineSpacing() * 0.4)

    def _posa_peca(self, p: _Peca, x: int, y: int, ample: int) -> int:
        """Els llocs del títol, la sinopsi i el peu, un sota l'altre. Torna on s'acaba."""
        capitol = p.escena is None
        editat = self._editat[1] if self._editor is not None and self._editat[0] == p.clau else None
        lletra = self._lletra(capitol, TITOL)
        alt = self._alcada(self._titol_visible(p), lletra, ample)
        if editat == TITOL:
            alt = max(alt, self._editor.sizeHint().height())
        p.r_titol = QRect(x, y, ample, alt)
        y += alt + 4
        if editat == SINOPSI:
            alt = self._alcada_editor(ample)
        else:
            lletra = self._lletra(capitol, SINOPSI if p.sinopsi else "buida")
            alt = self._alcada(p.sinopsi or self._buida(), lletra, ample)
        p.r_sinopsi = QRect(x, y, ample, alt)
        y += alt
        p.r_peu = p.r_barra = QRect()
        if p.peu:
            alt = QFontMetrics(self._lletra(True, "peu")).lineSpacing()
            p.r_peu = QRect(x, y + 6, ample, alt)
            y += 6 + alt
        if p.part:
            p.r_barra = QRect(x, y + 3, ample, GRUIX_BARRA)
            y += 3 + GRUIX_BARRA
        return y

    def _alcada_editor(self, ample: int) -> int:
        """La del quadre de la sinopsi: el text i una línia més, perquè en escriure'n una de nova
        no salti res."""
        lletra = self._lletra(True, SINOPSI)
        linia = QFontMetrics(lletra).lineSpacing()
        alt = QFontMetrics(lletra).boundingRect(QRect(0, 0, ample - 14, 1_000_000), int(Qt.TextFlag.TextWordWrap),
                                                self._editor.toPlainText() + " ").height()
        return max(alt, 3 * linia) + linia + 12

    def _text_canviat(self) -> None:
        """Mentre s'escriu, només es torna a col·locar tot si el quadre ha de créixer o encongir-se."""
        p = self._peca_de(self._editat[0]) if self._editor is not None else None
        if p is not None and self._alcada_editor(p.r_sinopsi.width()) != p.r_sinopsi.height():
            self._maqueta()
            self._mostra_editor()

    @staticmethod
    def _buida() -> str:
        return _("Sense sinopsi")

    def _titol_visible(self, p: _Peca) -> str:
        if p.escena is not None or self.outliner.projecte is None:
            return p.titol
        capitols = self.outliner.projecte.capitols
        return f"{capitols.index(p.capitol) + 1}. {p.titol}" if p.capitol in capitols else p.titol

    def _maqueta(self) -> None:
        ample = min(self.viewport().width() - 2 * MARGE, AMPLE_MAX)
        x0 = max(MARGE, (self.viewport().width() - ample) // 2)
        dues = self.amb_escenes and ample >= AMPLE_DUES
        esquerra = round((ample - 3 * FARCIMENT) * 0.46) if dues else ample - 2 * FARCIMENT
        x_escenes = x0 + 2 * FARCIMENT + esquerra if dues else x0 + FARCIMENT
        ample_escenes = ample - 3 * FARCIMENT - esquerra if dues else esquerra
        alt_boto = self.fontMetrics().lineSpacing() + 8
        y, i = MARGE, 0
        while i < len(self.peces):
            capitol = self.peces[i]
            fi = self._posa_peca(capitol, x0 + FARCIMENT, y + FARCIMENT, esquerra)
            y2 = y + FARCIMENT if dues else fi + FARCIMENT
            i += 1
            while i < len(self.peces) and self.peces[i].escena is not None:
                e = self.peces[i]
                fi_e = self._posa_peca(e, x_escenes + 14, y2 + 8, ample_escenes - 26)
                e.marc = QRect(x_escenes, y2, ample_escenes, fi_e + 8 - y2)
                y2 = fi_e + 8 + ENTRE
                i += 1
            capitol.r_nova = QRect()
            if self.amb_escenes and capitol.editable:
                boto = self.fontMetrics().horizontalAdvance(self._text_escena()) + 20
                capitol.r_nova = QRect(x_escenes, y2, min(boto, ample_escenes), alt_boto)
                y2 += alt_boto + ENTRE
            baix = max(fi, y2 - ENTRE) if self.amb_escenes else fi
            capitol.marc = QRect(x0, y, ample, baix + FARCIMENT - y)
            y = capitol.marc.bottom() + 1 + MARGE
        self.r_nou_capitol = QRect()
        if self.outliner.projecte is not None:
            boto = self.fontMetrics().horizontalAdvance(self._text_capitol()) + 28
            self.r_nou_capitol = QRect(x0, y, min(boto, ample), alt_boto + 4)
            y += alt_boto + 4 + MARGE
        barra = self.verticalScrollBar()
        barra.setPageStep(self.viewport().height())
        barra.setRange(0, max(0, y - self.viewport().height()))
        self._situa_editor()
        self.viewport().update()

    @staticmethod
    def _text_escena() -> str:
        return "+ " + _("Escena")

    @staticmethod
    def _text_capitol() -> str:
        return "+ " + _("Capítol")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._maqueta()

    def scrollContentsBy(self, _dx: int, _dy: int) -> None:
        self._situa_editor()
        self.viewport().update()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._maqueta()
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange) and self.isVisible():
            self.outliner.actualitza_llegenda()  # els colors dels estats segueixen el tema

    def colors_estats(self) -> dict:
        """Els de les ratlles i els de la llegenda: es distingeixen dels fons de les targetes."""
        R = QPalette.ColorRole
        pal = QApplication.palette()
        return temes.colors_estats(self.outliner.estats, pal.color(R.Base), pal.color(R.Window),
                                   temes.barreja(pal.color(R.Window), pal.color(R.WindowText), 0.05))

    def compte_d_estats(self) -> dict[str, int]:
        """Quantes peces que es veuen hi ha a cada estat: les escenes i els capítols sense."""
        compte = dict.fromkeys(self.outliner.estats, 0)
        for p in self.peces:
            if p.escena is not None or not p.capitol.escenes or not self.amb_escenes:
                compte[p.estat] = compte.get(p.estat, 0) + 1
        return {k: n for k, n in compte.items() if n}

    # ------------------------------------------------------------ pintar

    def paintEvent(self, event) -> None:
        R = QPalette.ColorRole
        pal = QApplication.palette()
        finestra, text = pal.color(R.Window), pal.color(R.WindowText)
        base, text_base, accent = pal.color(R.Base), pal.color(R.Text), pal.color(R.Accent)
        vora = temes.barreja(finestra, text, 0.18)
        dy = self.verticalScrollBar().value()
        zona = event.rect().translated(0, dy)
        colors = self.colors_estats()
        actual = self.actual()
        amb_focus = self.hasFocus() or self._editor is not None
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(event.rect(), finestra)
        p.translate(0, -dy)

        def marc(r: QRect, fons, color, gruix: float, radi: int) -> None:
            p.setBrush(fons)
            p.setPen(QPen(color, gruix))
            m = gruix / 2
            p.drawRoundedRect(QRectF(r).adjusted(m, m, -m, -m), radi, radi)

        def boto(r: QRect, etiqueta: str, sobre: bool) -> None:
            marc(r, temes.barreja(finestra, text, 0.14 if sobre else 0.06), accent if sobre else vora, 1, 6)
            p.setPen(text)
            p.setFont(self.font())
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), etiqueta)

        for peca in self.peces:
            if not peca.marc.intersects(zona):
                continue
            capitol = peca.escena is None
            fons, tinta = (temes.barreja(finestra, text, 0.05), text) if capitol else (base, text_base)
            es_actual = peca is actual
            color = (accent if amb_focus else temes.barreja(finestra, text, 0.5)) if es_actual else vora
            agafada = self.arrossegat is not None and self.arrossegat[0] is peca.capitol \
                and self.arrossegat[1] in (None, peca.escena)
            p.setOpacity(0.35 if agafada else 1)
            marc(peca.marc, fons, color, 2 if es_actual else 1, 10 if capitol else 6)
            atenuat = temes.barreja(fons, tinta, 0.7)
            if peca.estat:  # una ratlla a la vora; gris, si l'estat no és a la llista del projecte
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(colors.get(peca.estat, temes.barreja(fons, tinta, 0.45)))
                p.drawRoundedRect(QRectF(peca.marc.left() + 4, peca.marc.top() + 8, 4, peca.marc.height() - 16), 2, 2)
            if not peca.r_barra.isNull():
                r = QRectF(peca.r_barra)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(temes.barreja(fons, tinta, 0.12))
                p.drawRoundedRect(r, 2, 2)
                r.setWidth(max(GRUIX_BARRA, r.width() * peca.part))
                p.setBrush(temes.barreja(fons, tinta, 0.5))
                p.drawRoundedRect(r, 2, 2)
            editat = self._editat[1] if self._editor is not None and self._editat[0] == peca.clau else None
            if editat != TITOL:
                p.setPen(tinta)
                self._pinta_text(p, peca.r_titol, self._titol_visible(peca), self._lletra(capitol, TITOL))
                if peca.cedit and capitol:
                    mida = QFontMetrics(self._lletra(True, TITOL))
                    ample = min(mida.horizontalAdvance(self._titol_visible(peca)),
                                peca.r_titol.width() - icones.amplada_cedit(mida.height()))
                    icones.pinta_cedit(p, peca.r_titol.left() + ample, peca.r_titol.top(), mida.height(), tinta)
            if editat != SINOPSI:
                p.setPen(tinta if peca.sinopsi else atenuat)
                self._pinta_text(p, peca.r_sinopsi, peca.sinopsi or self._buida(),
                                 self._lletra(capitol, SINOPSI if peca.sinopsi else "buida"))
            if peca.peu:
                p.setPen(atenuat)
                p.setFont(self._lletra(True, "peu"))
                p.drawText(peca.r_peu, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                           p.fontMetrics().elidedText(peca.peu, Qt.TextElideMode.ElideRight, peca.r_peu.width()))
            if capitol:
                if not peca.r_nova.isNull():
                    boto(peca.r_nova, self._text_escena(), self._sobre == peca.clau)
        p.setOpacity(1)
        if self._desti is not None and self._desti[2] is not None:
            marca = self._desti[2]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(accent)
            p.drawRoundedRect(QRectF(marca), 2, 2)
        if not self.r_nou_capitol.isNull():
            boto(self.r_nou_capitol, self._text_capitol(), self._sobre == "capitol")
        p.end()

    def _pinta_text(self, p: QPainter, r: QRect, text: str, lletra: QFont) -> None:
        p.setFont(lletra)
        y = r.top()
        for t in text.split("\n"):
            alt = self._alcada(t, lletra, r.width())
            p.drawText(QRect(r.left(), y, r.width(), alt + 2),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), t)
            y += alt + self._entre_paragrafs(lletra)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.viewport().update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.viewport().update()

    # ------------------------------------------------------------ la peça actual

    def _actual_canviada(self, *_index) -> None:
        if self.isVisible() and not self.outliner.omplint:
            self.mostra_actual()

    def mostra_actual(self) -> None:
        """Porta la peça actual a la vista, si no s'hi veu."""
        p = self.actual()
        if p is not None:
            barra = self.verticalScrollBar()
            # D'un capítol més alt que la finestra, el principi.
            r = p.marc if p.escena is not None else QRect(p.marc.topLeft(), p.r_peu.bottomRight())
            if r.top() - MARGE < barra.value():
                barra.setValue(r.top() - MARGE)
            elif r.bottom() + MARGE > barra.value() + self.viewport().height():
                barra.setValue(min(r.top() - MARGE, r.bottom() + MARGE - self.viewport().height()))
        self.viewport().update()

    def tria(self, peca: _Peca) -> None:
        self.outliner.selecciona(peca.capitol, peca.escena)
        self.viewport().update()

    def _mou_actual(self, pas: int) -> _Peca | None:
        if not self.peces:
            return None
        ara = self.actual()
        i = next((k for k, p in enumerate(self.peces) if p is ara), None)
        i = 0 if i is None else max(0, min(i + pas, len(self.peces) - 1))
        self.tria(self.peces[i])
        return self.peces[i]

    # ------------------------------------------------------------ ratolí i teclat

    def _a_sota(self, pos) -> tuple[_Peca | None, str | None]:
        """La peça i la part (títol, sinopsi, «nova» o cap) que hi ha en un punt del viewport."""
        punt = pos.toPoint() if hasattr(pos, "toPoint") else pos
        punt.setY(punt.y() + self.verticalScrollBar().value())
        if self.r_nou_capitol.contains(punt):
            return None, "capitol"
        # Les escenes són dins del marc del capítol i van darrere: mana l'última.
        peca = next((p for p in reversed(self.peces) if p.marc.contains(punt)), None)
        if peca is None:
            return None, None
        for part, r in (("nova", peca.r_nova), (TITOL, peca.r_titol), (SINOPSI, peca.r_sinopsi)):
            if r.contains(punt):
                return peca, part
        return peca, None

    def mousePressEvent(self, event) -> None:
        peca, part = self._a_sota(event.position())
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        if peca is not None:
            self.tria(peca)
        if event.button() == Qt.MouseButton.LeftButton and peca is not None and part != "nova":
            self.agafa(peca.capitol, peca.escena, peca.titol, event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self.deixa(event.globalPosition().toPoint()):
            return
        peca, part = self._a_sota(event.position())
        if part == "capitol":
            self.outliner.nova_peca.emit(None, None)
        elif part == "nova":
            self.outliner.nova_peca.emit(peca.capitol, None)
        elif part == SINOPSI and not peca.sinopsi:
            if not (self.editant and self._editat == (peca.clau, SINOPSI)):
                self.edita(SINOPSI)  # una de buida, amb un sol clic

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._agafat = None
        peca, part = self._a_sota(event.position())
        if part in (TITOL, SINOPSI):
            self.tria(peca)
            self.edita(part)
        elif peca is not None and part is None:
            self.outliner.obre.emit(peca.capitol, peca.escena)

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.arrossega(event.globalPosition().toPoint())
            return
        peca, part = self._a_sota(event.position())
        sobre = "capitol" if part == "capitol" else peca.clau if part == "nova" else None
        if sobre != self._sobre:
            self._sobre = sobre
            self.viewport().update()
        editable = part in (TITOL, SINOPSI) and peca.editable
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if sobre is not None else
                                  Qt.CursorShape.IBeamCursor if editable else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        if self._sobre is not None:
            self._sobre = None
            self.viewport().update()

    def contextMenuEvent(self, event) -> None:
        if event.reason() == event.Reason.Mouse:
            peca, _part = self._a_sota(event.pos())
            if peca is None:
                return
            self.tria(peca)
            self.outliner.menu_demanat.emit(event.globalPos())
        elif (peca := self.actual()) is not None:
            self.mostra_actual()
            lloc = peca.r_titol.bottomLeft()
            lloc.setY(lloc.y() - self.verticalScrollBar().value())
            self.outliner.menu_demanat.emit(self.viewport().mapToGlobal(lloc))

    # ------------------------------------------------------------ arrossegar

    def agafa(self, element, escena: int | None, titol: str, punt) -> None:
        """S'ha premut el botó sobre una peça, d'aquí o de la safata: potser s'arrossegarà."""
        fix = self.outliner.es_cedit(element) or (escena is not None and getattr(element, "tancat", False))
        self._agafat = None if fix else (element, escena, titol, punt)

    def arrossega(self, punt) -> None:
        """El cursor s'ha mogut fins a `punt` (de la pantalla) amb el botó premut."""
        if self.arrossegat is None:
            if self._agafat is None or \
                    (punt - self._agafat[3]).manhattanLength() < QApplication.startDragDistance():
                return
            agafat, self._agafat = self._agafat, None
            self.acaba_edicio()  # el que s'escrivia, desat abans de moure res
            if self.editant:
                return  # no s'ha pogut desar
            self.arrossegat = agafat[:3]
            mida = self._fantasma.fontMetrics()
            self._fantasma.setText(mida.elidedText(agafat[2], Qt.TextElideMode.ElideRight, 260))
            pal = QApplication.palette()
            fons, tinta = pal.color(QPalette.ColorRole.Highlight), pal.color(QPalette.ColorRole.HighlightedText)
            self._fantasma.setStyleSheet(f"QLabel#fantasma {{ background: {fons.name()}; color: {tinta.name()};"
                                         " border-radius: 6px; padding: 5px 10px; }")
            self._fantasma.adjustSize()
            self._fantasma.show()
            self._fantasma.raise_()
            self._t_desplaca.start()
            QApplication.setOverrideCursor(Qt.CursorShape.ClosedHandCursor)
        self._fantasma.move(self.outliner.mapFromGlobal(punt) + QPoint(14, 10))
        self._desti = self._desti_a(punt)
        self.outliner.safata.ressalta(self._desti is not None and self._desti[0] == sf.SAFATA)
        self.viewport().update()
        self.outliner.safata.viewport().update()

    def cancella_arrossegar(self) -> None:
        self._agafat = None
        if self.arrossegat is None:
            return
        self.arrossegat = self._desti = None
        self._t_desplaca.stop()
        self._fantasma.hide()
        QApplication.restoreOverrideCursor()
        self.outliner.safata.ressalta(False)
        self.viewport().update()
        self.outliner.safata.viewport().update()

    def deixa(self, punt) -> bool:
        """S'ha deixat anar el botó. Torna si s'arrossegava (i no era un clic)."""
        if self.arrossegat is None:
            self._agafat = None
            return False
        self.arrossega(punt)
        (element, escena, _titol), desti = self.arrossegat, self._desti
        self.cancella_arrossegar()
        if desti is not None:
            self.outliner.peca_moguda.emit(element, escena, desti[0], desti[1])
        return True

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.cancella_arrossegar()

    def _desplaca_arrossegant(self) -> None:
        punt = QCursor.pos()
        aqui = self.viewport().mapFromGlobal(punt)
        if not 0 <= aqui.x() < self.viewport().width() or aqui.y() >= self.viewport().height():
            return  # sobre la safata, no
        falta = min(aqui.y() - VORA_DESPLACA, 0) or max(aqui.y() - self.viewport().height() + VORA_DESPLACA, 0)
        barra = self.verticalScrollBar()
        abans = barra.value()
        barra.setValue(abans + max(-30, min(falta, 30)))
        if barra.value() != abans:
            self.arrossega(punt)

    def _desti_a(self, punt) -> tuple | None:
        """On aniria la peça que s'arrossega si es deixés a `punt`: (on, posició, la marca que s'hi
        pinta). `on` és `sf.SAFATA`, un capítol o None (el manuscrit); la posició, comptada sense
        la peça. None: no hi pot anar, o ja hi és."""
        element, escena, _titol = self.arrossegat
        safata = self.outliner.safata
        if safata.rect().contains(safata.mapFromGlobal(punt)):
            return None if element.grup == sf.SAFATA else (sf.SAFATA, 0, None)
        aqui = self.viewport().mapFromGlobal(punt)
        if not self.viewport().rect().contains(aqui) or self.outliner.projecte is None:
            return None
        y = aqui.y() + self.verticalScrollBar().value()
        capitols = [p for p in self.peces if p.escena is None]
        if escena is None:
            return self._desti_de_capitol(element, y, capitols)
        # Una escena: al capítol que hi ha a sota (entre dos, el de més a prop).
        capitol = min(capitols, key=lambda p: max(p.marc.top() - y, y - p.marc.bottom(), 0), default=None)
        if capitol is None or not capitol.editable:
            return None
        escenes = [p for p in self.peces if p.escena is not None and p.capitol is capitol.capitol]
        seguent = next((p for p in escenes if y < p.marc.center().y()), None)
        if seguent is not None:
            posicio, ratlla = seguent.escena, seguent.marc.top() - ENTRE // 2
        elif escenes:
            posicio, ratlla = escenes[-1].escena + 1, escenes[-1].marc.bottom() + ENTRE // 2
        else:  # no n'hi ha, o no es veuen
            posicio = len(capitol.capitol.escenes)
            ratlla = (capitol.r_nova.top() if not capitol.r_nova.isNull() else capitol.marc.bottom()) - ENTRE // 2
        if element is capitol.capitol:
            if posicio in (escena, escena + 1):
                return None
            posicio -= posicio > escena
        r = escenes[0].marc if escenes else capitol.r_nova if not capitol.r_nova.isNull() else capitol.r_titol
        ample = r.width() if escenes else capitol.marc.right() - FARCIMENT - r.left()
        return capitol.capitol, posicio, QRect(r.left(), ratlla - 2, ample, 4)

    def _desti_de_capitol(self, element, y: int, capitols: list[_Peca]) -> tuple | None:
        ordre = self.outliner.projecte.capitols
        seguent = next((p for p in capitols if y < p.marc.center().y()), None)
        if seguent is not None:
            posicio, ratlla, r = ordre.index(seguent.capitol), seguent.marc.top() - MARGE // 2, seguent.marc
        elif capitols:
            r = capitols[-1].marc
            posicio, ratlla = ordre.index(capitols[-1].capitol) + 1, r.bottom() + MARGE // 2
        else:
            posicio, ratlla, r = len(ordre), MARGE // 2, QRect(MARGE, 0, self.viewport().width() - 2 * MARGE, 1)
        if element in ordre:
            ara = ordre.index(element)
            if posicio in (ara, ara + 1):
                return None
            posicio -= posicio > ara
        return None, posicio, QRect(r.left(), ratlla - 2, r.width(), 4)

    def vol_la_tecla(self, event) -> bool:
        """Les que també són dreceres de la finestra, i aquí volen dir una altra cosa."""
        S = QKeySequence.StandardKey
        return (event.key() == Qt.Key.Key_Escape and self.arrossegat is not None) \
            or event.matches(S.Undo) or event.matches(S.Redo)

    def tecla_comuna(self, event) -> bool:
        """Esc mentre s'arrossega, i desfer i refer els moviments: aquí i a la safata."""
        if event.key() == Qt.Key.Key_Escape and self.arrossegat is not None:
            self.cancella_arrossegar()
        elif event.matches(QKeySequence.StandardKey.Undo):
            self.outliner.desfer_demanat.emit(False)
        elif event.matches(QKeySequence.StandardKey.Redo):
            self.outliner.desfer_demanat.emit(True)
        else:
            return False
        return True

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ShortcutOverride and self.vol_la_tecla(event):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:
        if self.tecla_comuna(event):
            return
        tecla, K = event.key(), Qt.Key
        ctrl = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        peca = self.actual()
        if tecla in (K.Key_Up, K.Key_Down) and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            self._mou_actual(1 if tecla == K.Key_Down else -1)
        elif tecla in (K.Key_Left, K.Key_Right) and peca is not None:
            if tecla == K.Key_Left and peca.escena is not None:
                self.tria(self._peca_de((peca.capitol.cami, None)))
            elif tecla == K.Key_Right and peca.escena is None and self._peca_de((peca.capitol.cami, 0)):
                self._mou_actual(1)
        elif tecla in (K.Key_Home, K.Key_End) and self.peces:
            self.tria(self.peces[0 if tecla == K.Key_Home else -1])
        elif tecla in (K.Key_Return, K.Key_Enter) and peca is not None:
            if ctrl:
                self.outliner.obre.emit(peca.capitol, peca.escena)
            else:
                self.edita(SINOPSI)
        else:
            super().keyPressEvent(event)

    # ------------------------------------------------------------ edició

    @property
    def editant(self) -> bool:
        return self._editor is not None

    def edita(self, camp: str, text: str | None = None) -> bool:
        """Obre el camp de text sobre el títol o la sinopsi de la peça actual. Amb `text`, el
        que s'hi havia escrit i no s'ha pogut desar."""
        self.acaba_edicio()
        p = self.actual()
        if p is None or not p.editable:
            return False
        net = p.titol if camp == TITOL else p.sinopsi
        self._abans = net
        self._peca_editada = p
        self._editat = (p.clau, camp)
        self._editor = vesteix_cella((_CampTitol if camp == TITOL else _QuadreSinopsi)(self, net if text is None else text))
        self._editor.setFont(self._lletra(p.escena is None, camp))
        if camp == SINOPSI:
            self._editor.setProperty("camp", True)
            self._editor.setPlaceholderText(_("Què hi passa? Retorn fa un paràgraf nou."))
            self._editor.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            cursor = self._editor.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            self._editor.setTextCursor(cursor)
            self._editor.textChanged.connect(self._text_canviat)
        else:
            self._editor.selectAll()
        self._maqueta()
        self._editor.show()
        self._editor.setFocus()
        self._mostra_editor()
        return True

    def _situa_editor(self) -> None:
        if self._editor is None or (p := self._peca_de(self._editat[0])) is None:
            return
        r = p.r_titol if self._editat[1] == TITOL else p.r_sinopsi
        self._editor.setGeometry(r.translated(0, -self.verticalScrollBar().value()).adjusted(-4, 0, 4, 0))

    def _mostra_editor(self) -> None:
        r, barra = self._editor.geometry(), self.verticalScrollBar()
        if r.bottom() + MARGE > self.viewport().height():
            barra.setValue(barra.value() + min(r.bottom() + MARGE - self.viewport().height(), r.top() - MARGE))
        elif r.top() < 0:
            barra.setValue(barra.value() + r.top() - MARGE)

    def acaba_edicio(self) -> None:
        """Tanca el camp de text i n'emet el canvi. Si no s'ha pogut desar, torna a obrir-lo amb
        el que s'hi havia escrit: una sinopsi no s'ha de perdre."""
        if self._editor is None:
            return
        editor, (clau, camp) = self._editor, self._editat
        self._editor = self._editat = None
        text = editor.text() if camp == TITOL else editor.toPlainText()
        tenia = editor.hasFocus()
        editor.hide()
        editor.deleteLater()
        if tenia:
            self.setFocus()
        p = self._peca_de(clau) or self._peca_editada
        net = " ".join(text.split()) if camp == TITOL else sn.per_mostrar(text)
        if net == self._abans or (camp == TITOL and not net):
            self._maqueta()
            return
        self.outliner.canvi.emit(p.capitol, p.escena, camp, net)
        nova = self._peca_de(clau)
        if camp == SINOPSI and nova is not None and nova.sinopsi != sn.per_mostrar(sn.per_desar(net, p.escena is not None),
                                                                                  p.escena is not None):
            self.tria(nova)
            self.edita(SINOPSI, text)
        else:
            self._maqueta()

    def focus_perdut(self, editor: QWidget, rao) -> None:
        R = Qt.FocusReason
        if editor is not self._editor or rao in (R.ActiveWindowFocusReason, R.PopupFocusReason, R.MenuBarFocusReason):
            return
        # Després del clic que s'ha endut el focus: refer la vista ara mouria el que hi ha a sota.
        self._sortint = editor
        self._t_sortida.start()

    def _acaba_si_n_ha_sortit(self) -> None:
        if self._sortint is self._editor and self._editor is not None and not self._editor.hasFocus():
            self.acaba_edicio()

    @staticmethod
    def es_seva(event) -> bool:
        K = Qt.Key
        return event.key() in (K.Key_Escape, K.Key_Tab, K.Key_Backtab) or (
            event.key() in (K.Key_Return, K.Key_Enter) and bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier))

    def tecla_d_edicio(self, event) -> bool:
        """Esc i Ctrl+Retorn acaben; Tab i Maj+Tab passen a la sinopsi del costat; al títol, Retorn
        passa a la seva sinopsi. Tot desa. Torna si la tecla és seva."""
        K, tecla = Qt.Key, event.key()
        if tecla in (K.Key_Tab, K.Key_Backtab):
            clau = self._editat[0] if self._editat is not None else None
            fila = next((i for i, p in enumerate(self.peces) if p.clau == clau), None)
            self.acaba_edicio()
            if self.editant:
                return True  # no s'ha pogut desar
            if fila is not None and self._peca_de(clau) is None:
                # El filtre l'ha treta (el de les que no tenen sinopsi): la que n'ocupa el lloc.
                fila -= tecla == K.Key_Backtab
                if 0 <= fila < len(self.peces):
                    self.tria(self.peces[fila])
                    self.edita(SINOPSI)
            elif (ara := self.actual()) is not None and self._mou_actual(1 if tecla == K.Key_Tab else -1) is not ara:
                self.edita(SINOPSI)
            return True
        if self.es_seva(event):
            self.acaba_edicio()
            return True
        if tecla in (K.Key_Return, K.Key_Enter) and self._editat is not None and self._editat[1] == TITOL:
            self.acaba_edicio()
            self.edita(SINOPSI)
            return True
        return False


class DialegPeca(QDialog):
    """Un capítol o una escena nous: el títol i, si es vol, la sinopsi. No escriu res."""

    def __init__(self, titol_finestra: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titol_finestra)
        self.resize(520, 0)
        self.e_titol = QLineEdit()
        self.e_sinopsi = QPlainTextEdit()
        self.e_sinopsi.setTabChangesFocus(True)
        self.e_sinopsi.setPlaceholderText(_("Què hi passa? Retorn fa un paràgraf nou."))
        self.e_sinopsi.setFixedHeight(self.fontMetrics().lineSpacing() * 7 + 12)
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        self.b_crea = botons.button(QDialogButtonBox.StandardButton.Ok)
        self.b_crea.setText(_("&Crea"))
        self.b_crea.setEnabled(False)
        botons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("Cancel·la"))
        self.e_titol.textChanged.connect(lambda t: self.b_crea.setEnabled(bool(t.strip())))
        f = QFormLayout()
        f.addRow(_("&Títol:"), self.e_titol)
        f.addRow(_("Si&nopsi:"), self.e_sinopsi)
        capsa = QVBoxLayout(self)
        capsa.addLayout(f)
        capsa.addWidget(botons)
        vesteix_dialeg(self)

    def valors(self) -> tuple[str, str]:
        return self.e_titol.text().strip(), sn.per_mostrar(self.e_sinopsi.toPlainText())
