"""Projecte → Estadístiques…: el diari d'escriptura i el manuscrit (`noto/nucli/estadistiques.py`).

Pestanya *Diari*: un resum, l'objectiu amb la data límit (la previsió), les paraules de cada dia en un gràfic de barres i la
taula dels dies apuntats. Pestanya *Manuscrit*: capítols i paraules per estat, i
cada capítol amb les seves paraules i el seu objectiu. Pestanyes *Personatges*, *Llocs*
i *Temps*: el que diuen les metadades, i *Revisa*, on no lliguen amb el text
(`noto/nucli/historia.py`). Els colors surten de la paleta, perquè segueixin el tema.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from ..i18n import N_, _, ngettext
from ..nucli import estadistiques as est
from ..nucli import historia
from ..nucli.projecte import Projecte
from .camps import TriaData
from .divisor import Divisor
from .estil_panell import Desplegable, vesteix_dialeg

PERIODES = ((30, N_("Els darrers 30 dies")), (90, N_("Els darrers 90 dies")), (365, N_("El darrer any")),
            (None, N_("Des del primer dia")))
MESOS = (N_("gen."), N_("febr."), N_("març"), N_("abr."), N_("maig"), N_("juny"), N_("jul."), N_("ag."),
         N_("set."), N_("oct."), N_("nov."), N_("des."))


def nombre(n: int) -> str:
    """Amb punt de milers, com s'escriu en català (12.345)."""
    return f"{n:,}".replace(",", ".")


def data_curta(d: date) -> str:
    return f"{d.day} {_(MESOS[d.month - 1])}"


class GraficDies(QWidget):
    """Barres de paraules per dia. En passar-hi el ratolí, diu el dia i les paraules."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dies: list[est.Dia] = []
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

    def posa(self, dies: list[est.Dia]) -> None:
        self.dies = dies
        self.update()

    def _area(self) -> QRectF:
        fm = self.fontMetrics()
        esquerra = fm.horizontalAdvance("00.000") + 8
        return QRectF(esquerra, 8, max(self.width() - esquerra - 8, 1), max(self.height() - fm.height() - 16, 1))

    def _limits(self) -> tuple[int, int]:
        maxim = max((d.paraules for d in self.dies), default=0)
        minim = min((d.paraules for d in self.dies), default=0)
        return max(maxim, 1), min(minim, 0)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pal = self.palette()
        area = self._area()
        maxim, minim = self._limits()
        escala = area.height() / (maxim - minim)
        zero = area.bottom() + minim * escala
        fm = self.fontMetrics()
        # Eix: el zero i el màxim, amb una línia de referència.
        p.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 1))
        p.drawLine(QPointF(area.left(), zero), QPointF(area.right(), zero))
        p.setPen(QPen(pal.color(QPalette.ColorRole.Midlight), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(area.left(), area.top()), QPointF(area.right(), area.top()))
        p.setPen(pal.color(QPalette.ColorRole.PlaceholderText))
        dreta = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        p.drawText(QRectF(0, area.top() - fm.height() / 2, area.left() - 6, fm.height()), dreta, nombre(maxim))
        p.drawText(QRectF(0, zero - fm.height() / 2, area.left() - 6, fm.height()), dreta, "0")
        if not self.dies:
            p.drawText(area, Qt.AlignmentFlag.AlignCenter, _("Encara no hi ha cap dia al diari."))
            return
        n = len(self.dies)
        amplada = area.width() / n
        separacio = 1 if amplada > 3 else 0
        positiu = pal.color(QPalette.ColorRole.Highlight)
        negatiu = pal.color(QPalette.ColorRole.Mid)
        p.setPen(Qt.PenStyle.NoPen)
        for i, d in enumerate(self.dies):
            if d.paraules == 0:
                continue
            x = area.left() + i * amplada
            alt = d.paraules * escala
            p.setBrush(positiu if d.paraules > 0 else negatiu)
            p.drawRect(QRectF(x, zero - alt if alt > 0 else zero, max(amplada - separacio, 1), abs(alt)))
        # Dates a sota: el primer dia, l'últim i alguns entremig, sense que es trepitgin.
        p.setPen(pal.color(QPalette.ColorRole.PlaceholderText))
        etiqueta = fm.horizontalAdvance("00 febr.") + 12
        cada = max(1, int(etiqueta / amplada) + 1)
        y = area.bottom() + 4
        for i in range(0, n, cada):
            x = area.left() + i * amplada
            if x + etiqueta > area.right() + 4 and i:
                break
            p.drawText(QRectF(x, y, etiqueta, fm.height()), Qt.AlignmentFlag.AlignLeft, data_curta(self.dies[i].data))

    def dia_a(self, x: float) -> est.Dia | None:
        area = self._area()
        if not self.dies or not area.left() <= x <= area.right():
            return None
        i = int((x - area.left()) / (area.width() / len(self.dies)))
        return self.dies[min(i, len(self.dies) - 1)]

    def mouseMoveEvent(self, event) -> None:
        d = self.dia_a(event.position().x())
        if d is None:
            QToolTip.hideText()
            return
        text = ngettext("{}: {} paraula", "{}: {} paraules", abs(d.paraules)).format(
            d.data.strftime(_("%d/%m/%Y")), nombre(d.paraules))
        QToolTip.showText(event.globalPosition().toPoint(), text, self)


def _taula(capcaleres: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(capcaleres))
    t.setHorizontalHeaderLabels(capcaleres)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(t.fontMetrics().height() + 8)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    for i in range(1, len(capcaleres)):
        t.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
    return t


class _Nombre(QTableWidgetItem):
    """Una cel·la numèrica: es mostra amb punts de milers i s'ordena pel valor."""

    def __init__(self, valor: int | None, text: str | None = None):
        super().__init__(text if text is not None else ("—" if valor is None else nombre(valor)))
        self.valor = valor if valor is not None else -1
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, altre) -> bool:
        return self.valor < getattr(altre, "valor", 0)


def _text(text: str) -> QTableWidgetItem:
    """Una cel·la de text que pot no cabre: el consell la diu sencera."""
    item = QTableWidgetItem(text)
    item.setToolTip(text)
    return item


def _edat(edat: tuple[int, int] | None) -> QTableWidgetItem:
    if edat is None:
        return _Nombre(None)
    a, b = edat
    return _Nombre(a, str(a) if a == b else f"{a}–{b}")


def _amb_titol(titol: str | None, giny: QWidget) -> QWidget:
    if titol is None:
        return giny
    bloc = QWidget()
    b = QVBoxLayout(bloc)
    b.setContentsMargins(0, 0, 0, 0)
    b.addWidget(QLabel(titol))
    b.addWidget(giny, 1)
    return bloc


def _taula_noms(capcaleres: list[str], escenes: tuple[int, ...], consells: dict[int, str]) -> QTableWidget:
    """Com `_taula`, però el nom a la seva mida, les columnes d'una escena (`escenes`) d'una
    amplada que es pot canviar i la darrera estirada. `consells`: per a les capçaleres curtes."""
    t = _taula(capcaleres)
    capcalera = t.horizontalHeader()
    capcalera.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    for i in escenes:
        capcalera.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        capcalera.resizeSection(i, t.fontMetrics().horizontalAdvance("x" * 18))
    capcalera.setSectionResizeMode(len(capcaleres) - 1, QHeaderView.ResizeMode.Stretch)
    for i, text in consells.items():
        t.horizontalHeaderItem(i).setToolTip(text)
    return t


def _omple(t: QTableWidget, files: list[list[QTableWidgetItem]]) -> None:
    t.setSortingEnabled(False)
    t.setRowCount(len(files))
    for i, fila in enumerate(files):
        for j, item in enumerate(fila):
            t.setItem(i, j, item)
    t.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)  # sense reordenar d'entrada
    t.setSortingEnabled(True)


def colors_pov(paleta: QPalette, n: int) -> list[QColor]:
    """`n` colors ben diferents, amb la saturació i la lluminositat del ressaltat del tema
    (perquè es llegeixin igual en un tema clar i en un de fosc): la tonalitat va girant."""
    base = paleta.color(QPalette.ColorRole.Highlight)
    s, v = max(base.hsvSaturation(), 110), min(max(base.value(), 150), 230)
    return [QColor.fromHsv((base.hsvHue() + i * 137) % 360, s, v) for i in range(n)]


class FranjaPov(QWidget):
    """El llibre d'esquerra a dreta, un tram per escena (ample segons les paraules) del color
    del seu POV, amb una ratlla entre capítols i la llegenda a sota. Un clic hi porta."""

    triada = Signal(object)  # historia.Unitat

    ALCADA = 22

    def __init__(self, trams: list, parent=None):
        super().__init__(parent)
        self.trams = trams
        pov = {}
        for t in trams:
            if t.pov:
                pov[t.pov] = pov.get(t.pov, 0) + t.unitat.paraules
        self.llegenda = sorted(pov, key=lambda n: (-pov[n], n.casefold()))
        self.colors = dict(zip(self.llegenda, colors_pov(self.palette(), len(self.llegenda))))
        self.total = sum(t.unitat.paraules for t in trams)
        self.setMouseTracking(True)
        self.setMinimumHeight(self.ALCADA + self.fontMetrics().height() * 2 + 12)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _rectangles(self) -> list[tuple[QRectF, object]]:
        """Cada tram amb el seu rectangle. Una escena sense paraules té un píxel."""
        amplada = max(self.width() - 2, 1)
        pes = [max(t.unitat.paraules, 0) for t in self.trams]
        total = sum(pes) or 1
        x, resultat = 1.0, []
        for t, w in zip(self.trams, pes):
            dx = max(w / total * amplada, 1.0)
            resultat.append((QRectF(x, 1, dx, self.ALCADA), t))
            x += dx
        return resultat

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        pal = self.palette()
        p.setPen(Qt.PenStyle.NoPen)
        anterior = None
        for r, t in self._rectangles():
            p.setBrush(self.colors.get(t.pov, pal.color(QPalette.ColorRole.Midlight)))
            p.drawRect(r)
            if anterior is not None and t.unitat.capitol is not anterior:
                p.setPen(QPen(pal.color(QPalette.ColorRole.Window), 2))
                p.drawLine(QPointF(r.left(), r.top()), QPointF(r.left(), r.bottom()))
                p.setPen(Qt.PenStyle.NoPen)
            anterior = t.unitat.capitol
        # Llegenda: un quadrat i el nom de cada POV, del que té més paraules al que menys.
        fm = self.fontMetrics()
        x, y = 1.0, self.ALCADA + 8
        costat = fm.height() - 4
        for nom in self.llegenda + [""]:
            text = nom or _("Sense POV")
            amplada = costat + 6 + fm.horizontalAdvance(text) + 16
            if x + amplada > self.width() and x > 1:
                x, y = 1.0, y + fm.height() + 2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.colors.get(nom, pal.color(QPalette.ColorRole.Midlight)))
            p.drawRect(QRectF(x, y + 2, costat, costat))
            p.setPen(pal.color(QPalette.ColorRole.WindowText))
            p.drawText(QRectF(x + costat + 6, y, amplada, fm.height()), Qt.AlignmentFlag.AlignLeft, text)
            x += amplada

    def tram_a(self, x: float, y: float):
        if y > self.ALCADA + 1:
            return None
        return next((t for r, t in self._rectangles() if r.left() <= x < r.right()), None)

    def mouseMoveEvent(self, event) -> None:
        t = self.tram_a(event.position().x(), event.position().y())
        if t is None:
            QToolTip.hideText()
            return
        text = "\n".join([t.unitat.nom, _("POV: {}").format(t.pov or "—"),
                           ngettext("{} paraula", "{} paraules", t.unitat.paraules).format(nombre(t.unitat.paraules))])
        QToolTip.showText(event.globalPosition().toPoint(), text, self)

    def mousePressEvent(self, event) -> None:
        t = self.tram_a(event.position().x(), event.position().y())
        if t is not None:
            self.triada.emit(t.unitat)


class DialegEstadistiques(QDialog):
    """`textos`: (capítol, text) del manuscrit, amb el de l'editor (§16); si no, el del model.
    `unitat_triada` demana anar a una escena (capítol, índex o None)."""

    unitat_triada = Signal(object, object)

    def __init__(self, projecte: Projecte, parent=None, avui: date | None = None, textos: list | None = None):
        super().__init__(parent)
        self.setWindowTitle(_("Estadístiques de «{}»").format(projecte.titol))
        self.projecte = projecte
        self.avui = avui or date.today()
        self.diari = projecte.diari
        self.resize(960, 640)

        self.pestanyes = QTabWidget()
        self.pestanyes.addTab(self._pestanya_diari(), _("&Diari"))
        self.pestanyes.addTab(self._pestanya_manuscrit(), _("&Manuscrit"))
        self.historia = historia.Historia(projecte, textos)
        self.cobertura = self.historia.cobertura()
        self.pestanyes.addTab(self._pestanya_personatges(), _("&Personatges"))
        self.pestanyes.addTab(self._pestanya_llocs(), _("&Llocs"))
        self.pestanyes.addTab(self._pestanya_temps(), _("&Temps"))
        self.pestanyes.addTab(self._pestanya_revisa(), _("&Revisa"))
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addWidget(self.pestanyes, 1)
        capsa.addWidget(botons)
        vesteix_dialeg(self)

    # -- diari

    def _pestanya_diari(self) -> QWidget:
        r = est.resum(self.diari, self.avui)
        avui = next((d.paraules for d in est.dies(self.diari, self.avui, 1)), 0)
        xifres = [
            (_("Avui"), nombre(avui)),
            (_("Darrers 7 dies"), nombre(r.darrers_7)),
            (_("Darrers 30 dies"), nombre(r.darrers_30)),
            (_("Ratxa"), ngettext("{} dia", "{} dies", r.ratxa).format(r.ratxa)),
            (_("Mitjana per dia escrit"), nombre(r.mitjana)),
            (_("Millor dia"), f"{nombre(r.millor.paraules)} ({r.millor.data.strftime(_('%d/%m/%Y'))})" if r.millor else "—"),
        ]
        graella = QGridLayout()
        self.xifres: dict[str, QLabel] = {}
        for i, (nom, valor) in enumerate(xifres):
            l_nom = QLabel(nom)
            l_nom.setForegroundRole(QPalette.ColorRole.PlaceholderText)
            l_valor = QLabel(valor)
            f = l_valor.font()
            f.setPointSizeF(f.pointSizeF() * 1.4)
            f.setBold(True)
            l_valor.setFont(f)
            graella.addWidget(l_nom, (i // 3) * 2, i % 3)
            graella.addWidget(l_valor, (i // 3) * 2 + 1, i % 3)
            self.xifres[nom] = l_valor

        self.periode = Desplegable()
        for dies, nom in PERIODES:
            self.periode.addItem(_(nom), dies)
        self.periode.currentIndexChanged.connect(self._periode_canviat)
        fila = QHBoxLayout()
        fila.addWidget(QLabel(_("Paraules per dia:")))
        fila.addWidget(self.periode)
        fila.addStretch(1)
        self.grafic = GraficDies()

        self.t_dies = _taula([_("Dia"), _("Paraules"), _("Total al final del dia")])
        files = []
        for d in sorted(self.diari, key=lambda d: d.data, reverse=True):
            dia = QTableWidgetItem(d.data)
            files.append([dia, _Nombre(d.paraules), _Nombre(d.final)])
        _omple(self.t_dies, files)
        self.t_dies.sortItems(0, Qt.SortOrder.DescendingOrder)

        divisor = Divisor(Qt.Orientation.Vertical)
        divisor.addWidget(self.grafic)
        divisor.addWidget(self.t_dies)
        divisor.setSizes([260, 200])
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.addLayout(graella)
        previsio = est.previsio(self.projecte.objectiu, self.projecte.paraules, self.projecte.data_limit,
                                self.diari, self.avui)
        self.l_objectiu = QLabel("\n".join(est.linies_previsio(previsio)) if previsio else
                                 _("Sense objectiu de paraules: es posa a Projecte → Dades del projecte…"))
        self.l_objectiu.setWordWrap(True)
        self.l_objectiu.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        if previsio is None:
            self.l_objectiu.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        capsa.addWidget(self.l_objectiu)
        capsa.addLayout(fila)
        capsa.addWidget(divisor, 1)
        self.l_buit = QLabel(_("Noto (i Fàbula) apunten cada dia les paraules del manuscrit a "
                               ".fabula/diari.csv. Encara no n'hi ha cap."))
        self.l_buit.setWordWrap(True)
        self.l_buit.setVisible(not self.diari)
        capsa.addWidget(self.l_buit)
        self._periode_canviat()
        return w

    def _periode_canviat(self) -> None:
        self.grafic.posa(est.dies(self.diari, self.avui, self.periode.currentData()) if self.diari else [])

    # -- manuscrit

    def _pestanya_manuscrit(self) -> QWidget:
        total = self.projecte.paraules
        capitols = est.capitols(self.projecte)
        resum = ngettext("{} capítol", "{} capítols", len(capitols)).format(len(capitols))
        resum += " · " + ngettext("{} paraula", "{} paraules", total).format(nombre(total))
        if self.projecte.objectiu:
            resum += " · " + _("objectiu: {} ({} %)").format(
                nombre(self.projecte.objectiu), round(100 * total / self.projecte.objectiu))
        self.l_total = QLabel(resum)

        self.t_estats = _taula([_("Estat"), _("Capítols"), _("Paraules"), _("% del manuscrit")])
        files = []
        for e in est.estats(self.projecte):
            nom = e.estat or _("(sense estat)")
            if e.estat and not e.conegut:
                nom += " " + _("(no és a la llista)")
            pct = round(100 * e.paraules / total) if total else 0
            files.append([QTableWidgetItem(nom), _Nombre(e.capitols), _Nombre(e.paraules), _Nombre(pct, f"{pct} %")])
        _omple(self.t_estats, files)

        self.t_capitols = _taula([_("Capítol"), _("Estat"), _("Paraules"), _("Objectiu"), _("% de l'objectiu")])
        files = []
        for c in capitols:
            pct = round(100 * c.paraules / c.objectiu) if c.objectiu else None
            estat = c.estat + ("" if c.estat_conegut else " (?)") if c.estat else "—"
            files.append([QTableWidgetItem(c.titol), QTableWidgetItem(estat), _Nombre(c.paraules),
                          _Nombre(c.objectiu), _Nombre(pct, "—" if pct is None else f"{pct} %")])
        _omple(self.t_capitols, files)

        divisor = Divisor(Qt.Orientation.Vertical)
        divisor.addWidget(self.t_estats)
        divisor.addWidget(self.t_capitols)
        divisor.setSizes([150, 350])
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.addWidget(self.l_total)
        capsa.addWidget(divisor, 1)
        return w

    # -- personatges, llocs i temps (les metadades)

    def _quantes(self, n: int, que: str) -> str:
        """«El POV és a 3 de 7 escenes.»: quantes unitats tenen el camp."""
        total = self.cobertura.unitats
        return ngettext("{que} és a {n} de {total} escena.", "{que} és a {n} de {total} escenes.", total).format(
            que=que, n=nombre(n), total=nombre(total))

    def _nota(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setWordWrap(True)
        l.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return l

    def _nom(self, f: historia.Fila) -> QTableWidgetItem:
        if f.fitxa is not None:
            return self._a_fitxa(f.nom, f.fitxa)
        item = QTableWidgetItem(_("{} (sense fitxa)").format(f.nom))
        item.setToolTip(_("Surt a les metadades, però no és el títol ni un àlies de cap fitxa."))
        item.setForeground(self.palette().color(QPalette.ColorRole.PlaceholderText))
        return item

    def _a_fitxa(self, nom: str, fitxa) -> QTableWidgetItem:
        """Un nom amb fitxa: amb el color dels enllaços, i amb doble clic s'obre la fitxa
        (la taula ha de passar per `_amb_escenes`)."""
        item = QTableWidgetItem(nom)
        if fitxa is not None:
            item.setData(Qt.ItemDataRole.UserRole, fitxa)
            item.setForeground(self.palette().color(QPalette.ColorRole.Link))
            item.setToolTip(_("Doble clic: obre la fitxa"))
        return item

    @staticmethod
    def _unitat(u: historia.Unitat | None) -> QTableWidgetItem:
        """Una escena: es pot ordenar per l'ordre del text, i amb doble clic s'hi va."""
        item = _Nombre(None if u is None else u.ordre, "—" if u is None else u.nom)
        if u is not None:
            item.setToolTip(u.nom)
            item.setData(Qt.ItemDataRole.UserRole, u)
        item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return item

    def _amb_escenes(self, t: QTableWidget) -> QTableWidget:
        """Doble clic a una cel·la d'escena (o, si no, a la primera escena de la fila): hi va.
        A un nom amb fitxa: l'obre."""
        t.itemDoubleClicked.connect(lambda item: self._ves_a_fila(t, item))
        return t

    def _ves_a_fila(self, t: QTableWidget, item: QTableWidgetItem) -> None:
        u = item.data(Qt.ItemDataRole.UserRole)
        if u is None:
            fila = (t.item(item.row(), c) for c in range(t.columnCount()))
            u = next((i.data(Qt.ItemDataRole.UserRole) for i in fila if i is not None
                      and isinstance(i.data(Qt.ItemDataRole.UserRole), historia.Unitat)), None)
        if isinstance(u, historia.Unitat):
            self.ves_a(u)
        elif u is not None:  # una fitxa: s'obre
            self.unitat_triada.emit(u, None)

    def ves_a(self, u: historia.Unitat) -> None:
        self.unitat_triada.emit(u.capitol, u.escena)

    def _pct(self, paraules: int) -> _Nombre:
        total = self.historia.paraules
        pct = round(100 * paraules / total) if total else 0
        return _Nombre(pct, f"{pct} %")

    def _sense(self, text: str) -> QLabel:
        l = self._nota(text)
        l.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        return l

    def _pestanya_personatges(self) -> QWidget:
        files = self.historia.personatges()
        c = self.cobertura
        self.l_personatges = self._nota(" ".join([
            self._quantes(c.pov, _("El POV")), self._quantes(c.personatges, _("La llista de personatges"))]))
        self.franja = FranjaPov(self.historia.franja_pov())
        self.franja.setToolTip(_("El punt de vista al llarg del llibre: cada tram és una escena, tan ample com "
                                 "les seves paraules. Un clic hi porta."))
        self.franja.triada.connect(self.ves_a)
        self.t_personatges = self._amb_escenes(_taula_noms(
            [_("Personatge"), _("Escenes"), _("Capítols"), _("Mencions"), _("POV"), _("Paraules en POV"), "%",
             _("Absència"), _("Edat"), _("Primer cop"), _("Darrer cop")], (9,),
            {3: _("Vegades que el text l'esmenta pel títol o un àlies, o hi enllaça"),
             4: _("Escenes on és el punt de vista"),
             6: _("Les paraules en el seu punt de vista, en percentatge del manuscrit"),
             7: _("L'absència més llarga: escenes seguides on no surt, entre la primera i la darrera on surt"),
             8: _("Els anys que té a les escenes amb data on surt, segons «naixement:» a la seva fitxa")}))
        _omple(self.t_personatges, [
            [self._nom(f), _Nombre(f.escenes), _Nombre(f.capitols), self._mencions(f), _Nombre(f.pov),
             _Nombre(f.paraules_pov), self._pct(f.paraules_pov), _Nombre(f.absencia if f.escenes else None),
             _edat(f.edat), self._unitat(f.primer), self._unitat(f.darrer)] for f in files])
        self.t_personatges.setColumnHidden(8, not any(f.edat for f in files))

        self.t_parelles = self._amb_escenes(_taula([_("Personatge"), _("Amb"), _("Escenes juntes")]))
        self.t_parelles.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        fitxes = {f.nom: f.fitxa for f in files}
        _omple(self.t_parelles, [[self._a_fitxa(p.a, fitxes.get(p.a)), self._a_fitxa(p.b, fitxes.get(p.b)),
                                  _Nombre(p.escenes)] for p in self.historia.coincidencies()])
        divisor = Divisor(Qt.Orientation.Vertical)
        for titol, taula in ((None, self.t_personatges), (_("Qui coincideix amb qui"), self.t_parelles)):
            divisor.addWidget(_amb_titol(titol, taula))
        mides = [300, 160]
        if any(f.fitxa is not None and f.fitxa.capcalera.text_de(historia.NAIXEMENT)
               for f in files):
            divisor.addWidget(_amb_titol(_("Quina edat tenen"), self._edats_en_data()))
            mides.append(160)
        divisor.setSizes(mides)
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.addWidget(self.l_personatges)
        capsa.addWidget(self.franja)
        capsa.addWidget(divisor, 1)
        capsa.addWidget(self._sense(_("Un personatge surt a una escena si n'és el POV o és a la llista de personatges, "
                                      "seus o heretats del capítol. Doble clic al nom: obre la fitxa.")))
        return w

    def _edats_en_data(self) -> QWidget:
        """Una data (escrita, o triada al calendari) i l'edat que hi té cada personatge amb
        `naixement:` a la fitxa (§18 bis)."""
        self.e_data_edat = QLineEdit(self.historia.data_inicial())
        self.e_data_edat.setPlaceholderText(_("1936-07-18, 07/1936, 1936…"))
        self.e_data_edat.setToolTip(_("La data en què es vol saber l'edat dels personatges: un dia, un mes o un any"))
        tria = TriaData(self.e_data_edat)
        tria.triada.connect(self.e_data_edat.setText)
        self.l_data_edat = QLabel()
        self.l_data_edat.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.t_edats = self._amb_escenes(_taula_noms([_("Personatge"), _("Edat"), ""], (), {}))
        self.e_data_edat.textChanged.connect(self.mostra_edats)
        fila = QHBoxLayout()
        fila.addWidget(QLabel(_("En la data:")))
        fila.addWidget(self.e_data_edat)
        fila.addWidget(tria)
        fila.addWidget(self.l_data_edat, 1)
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.setContentsMargins(0, 0, 0, 0)
        capsa.addLayout(fila)
        capsa.addWidget(self.t_edats, 1)
        self.mostra_edats()
        return w

    def mostra_edats(self) -> None:
        text = self.e_data_edat.text()
        edats = self.historia.edats_en(text)
        if edats is None:
            self.l_data_edat.setText(_("Aquesta data no s'entén.") if text.strip() else "")
            _omple(self.t_edats, [])
            return
        self.l_data_edat.setText("")
        estats = {historia.NO_NASCUT: _("encara no ha nascut"), historia.MORT_JA: _("ja és mort (l'edat, en morir)"),
                  historia.VIU: ""}
        _omple(self.t_edats, [[self._a_fitxa(e.nom, e.fitxa), _edat(e.edat), _text(estats[e.estat])] for e in edats])

    def _pestanya_llocs(self) -> QWidget:
        files = self.historia.llocs()
        self.l_llocs = self._nota(self._quantes(self.cobertura.lloc, _("El lloc")))
        self.t_llocs = self._amb_escenes(_taula_noms(
            [_("Lloc"), _("Escenes"), _("Capítols"), _("Mencions"), _("Paraules"), "%", _("Primer cop"),
             _("Darrer cop"), _("Qui hi surt")], (6, 7),
            {3: _("Vegades que el text l'esmenta pel títol o un àlies, o hi enllaça"),
             5: _("En percentatge del manuscrit"),
             8: _("Els personatges que hi surten, els que més primer")}))
        _omple(self.t_llocs, [
            [self._nom(f), _Nombre(f.escenes), _Nombre(f.capitols), self._mencions(f), _Nombre(f.paraules),
             self._pct(f.paraules), self._unitat(f.primer), self._unitat(f.darrer), _text(", ".join(f.qui) or "—")]
            for f in files])
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.addWidget(self.l_llocs)
        capsa.addWidget(self.t_llocs, 1)
        return w

    def _pestanya_temps(self) -> QWidget:
        t = self.historia.temps()
        linies = [self._quantes(self.cobertura.data, _("La data"))]
        if t.no_valides:
            linies[0] += " " + ngettext("{} no s'entén i no compta.", "{} no s'entenen i no compten.",
                                        t.no_valides).format(t.no_valides)
        if t.primera is not None:
            linies.append(_("La història va de {} ({}) a {} ({}): {}.").format(
                t.primera.data, t.primera.nom, t.darrera.data, t.darrera.nom,
                ngettext("{} dia", "{} dies", t.dies).format(nombre(t.dies))))
            linies.append(ngettext("{} salt enrere", "{} salts enrere", len(t.salts)).format(len(t.salts))
                          + (": " + ", ".join(u.nom for u in t.salts) if t.salts else "."))
        self.l_temps = self._nota("\n".join(linies))

        self.t_elipsis = self._amb_escenes(_taula([_("Des de"), _("Fins a"), _("Dies que se salten")]))
        self.t_elipsis.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        files = []
        for e in t.elipsis:
            abans, despres = self._unitat(e.abans), self._unitat(e.despres)
            abans.setText(f"{e.abans.nom} ({e.abans.data})")
            despres.setText(f"{e.despres.nom} ({e.despres.data})")
            files.append([abans, despres, _Nombre(e.dies)])
        _omple(self.t_elipsis, files)
        self.t_periodes = _taula([_("Mes de la història") if t.per_mes else _("Any de la història"),
                                  _("Escenes"), _("Paraules"), _("% del manuscrit")])
        _omple(self.t_periodes, [[QTableWidgetItem(p.nom), _Nombre(p.escenes), _Nombre(p.paraules),
                                  self._pct(p.paraules)] for p in t.periodes])

        divisor = Divisor(Qt.Orientation.Vertical)
        for titol, taula in ((_("Les el·lipsis més llargues"), self.t_elipsis),
                             (_("On es concentra el text"), self.t_periodes)):
            divisor.addWidget(_amb_titol(titol, taula))
        divisor.setSizes([180, 260])
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.addWidget(self.l_temps)
        capsa.addWidget(divisor, 1)
        capsa.addWidget(self._sense(_("Una el·lipsi és el temps de la història que se salta entre una escena i la "
                                      "següent amb data. Cada escena compta al mes (o a l'any) on comença.")))
        return w

    @staticmethod
    def _mencions(f: historia.Fila) -> _Nombre:
        item = _Nombre(f.mencions)
        item.setToolTip(ngettext("En {} escena", "En {} escenes", f.escenes_mencio).format(f.escenes_mencio))
        return item

    def _pestanya_revisa(self) -> QWidget:
        avisos = self.historia.discrepancies() + self.historia.incoherencies()
        avisos.sort(key=lambda d: d.unitat.ordre if d.unitat is not None else len(self.historia.unitats))
        self.l_revisa = self._nota(
            ngettext("{} cosa a revisar.", "{} coses a revisar.", len(avisos)).format(len(avisos)) if avisos else
            _("Res a revisar: les metadades de les escenes lliguen amb el text, i els llocs i les dates no es "
              "contradiuen."))
        self.t_revisa = self._amb_escenes(_taula([_("Escena"), _("Personatge"), _("Què hi passa")]))
        capcalera = self.t_revisa.horizontalHeader()
        capcalera.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        capcalera.resizeSection(0, self.fontMetrics().horizontalAdvance("x" * 32))
        capcalera.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        files = []
        for d in avisos:
            if d.unitat is not None:
                escena = self._unitat(d.unitat)
            else:
                escena = _Nombre(None, _("(la fitxa)"))
                escena.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                escena.setData(Qt.ItemDataRole.UserRole, d.fitxa)
            files.append([escena, QTableWidgetItem(d.nom or "—"), _text(self._que_hi_passa(d))])
        _omple(self.t_revisa, files)
        w = QWidget()
        capsa = QVBoxLayout(w)
        capsa.addWidget(self.l_revisa)
        capsa.addWidget(self.t_revisa, 1)
        capsa.addWidget(self._sense(_(
            "Un personatge que és el POV de l'escena pot no dir-se pel nom. Amb «naixement:» "
            "i «mort:» a la fitxa, també on surt abans de néixer o després de morir. I les dates de les escenes i "
            "dels capítols que Fàbula no entendria. Doble clic: hi va.")))
        return w

    @staticmethod
    def _que_hi_passa(d: historia.Discrepancia) -> str:
        if d.tipus == historia.SENSE_MENCIO:
            return (_("És a la llista de personatges del capítol, però l'escena no l'esmenta") if d.heretat else
                    _("És a la llista de personatges, però el text no l'esmenta"))
        if d.tipus == historia.SENSE_METADADA:
            return ngettext("El text l'esmenta {} vegada, però no és el POV ni a la llista de personatges",
                            "El text l'esmenta {} vegades, però no és el POV ni a la llista de personatges",
                            d.mencions).format(d.mencions)
        if d.tipus == historia.DOS_LLOCS:
            return _("El {data} és a {lloc}, però el mateix dia també és a {altre} ({escena})").format(
                data=d.data, lloc=d.lloc, altre=d.altre_lloc, escena=d.altra.nom)
        if d.tipus == historia.FORMAT_DATA:
            de = _("La data del capítol") if d.heretat else _("La data")
            return _("{de}, «{data}», Noto l'entén, però Fàbula no: escriu-la {forma}").format(
                de=de, data=d.data, forma=d.forma)
        if d.tipus == historia.DATA_NO_VALIDA:
            de = _("La data del capítol") if d.heretat else _("La data")
            return _("{de}, «{data}», no és una data: escriu-la com 1657-10-01, 01/10/1657 o 1 d'octubre de 1657").format(
                de=de, data=d.data)
        if d.tipus == historia.ABANS_DE_NEIXER:
            return _("Hi surt abans de néixer (naixement: {})").format(d.data)
        if d.tipus == historia.DESPRES_DE_MORIR:
            return _("Hi surt després de morir (mort: {})").format(d.data)
        return _("La fitxa diu «{clau}: {valor}», que no és una data (escriu-la com 1657-10-01, 01/10/1657 o 1 "
                 "d'octubre de 1657)").format(
            clau=d.lloc, valor=d.data)
