"""Projecte → Estadístiques…: el diari d'escriptura i el manuscrit (`noto/nucli/estadistiques.py`).

Pestanya *Diari*: un resum, l'objectiu amb la data límit (la previsió), les paraules de cada dia en un gràfic de barres i la
taula dels dies apuntats. Pestanya *Manuscrit*: capítols i paraules per estat, i
cada capítol amb les seves paraules i el seu objectiu. Els colors surten de la
paleta, perquè segueixin el tema.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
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
from ..nucli.projecte import Projecte
from .divisor import Divisor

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


def _omple(t: QTableWidget, files: list[list[QTableWidgetItem]]) -> None:
    t.setSortingEnabled(False)
    t.setRowCount(len(files))
    for i, fila in enumerate(files):
        for j, item in enumerate(fila):
            t.setItem(i, j, item)
    t.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)  # sense reordenar d'entrada
    t.setSortingEnabled(True)


class DialegEstadistiques(QDialog):
    def __init__(self, projecte: Projecte, parent=None, avui: date | None = None):
        super().__init__(parent)
        self.setWindowTitle(_("Estadístiques de «{}»").format(projecte.titol))
        self.projecte = projecte
        self.avui = avui or date.today()
        self.diari = projecte.diari
        self.resize(760, 620)

        self.pestanyes = QTabWidget()
        self.pestanyes.addTab(self._pestanya_diari(), _("&Diari"))
        self.pestanyes.addTab(self._pestanya_manuscrit(), _("&Manuscrit"))
        botons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botons.rejected.connect(self.reject)
        capsa = QVBoxLayout(self)
        capsa.addWidget(self.pestanyes, 1)
        capsa.addWidget(botons)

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

        self.periode = QComboBox()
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
