"""La llista de suggeriments d'enllaços que l'editor mostra en escriure `[[` (§6 ter).

És un fill del viewport de l'editor, no una finestra: el teclat es queda a l'editor (que li
passa ↑, ↓, Retorn…) i no hi ha cap finestra emergent que el gestor de finestres hagi de
col·locar (Wayland)."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QAbstractItemView, QFrame, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate

from ..nucli.suggeriments import Suggeriment

FILES_VISIBLES = 10
AMPLADA = 360  # píxels, si l'editor en té prou


class _Delegat(QStyledItemDelegate):
    """El nom i, al costat, més petit i en gris, on és (el grup o la carpeta; d'un àlies,
    també el nom principal)."""

    def paint(self, painter, option, index: QModelIndex) -> None:
        s: Suggeriment = index.data(Qt.ItemDataRole.UserRole)
        self.initStyleOption(option, index)
        option.text = ""
        estil = option.widget.style() if option.widget else None
        if estil is not None:
            estil.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        triat = bool(option.state & QStyle.StateFlag.State_Selected)
        paleta = option.palette
        r = option.rect.adjusted(6 + 14 * max(0, s.nivell - 1), 0, -6, 0)  # els títols, sagnats
        painter.save()
        painter.setFont(option.font)
        painter.setPen(paleta.color(QPalette.ColorRole.HighlightedText if triat else QPalette.ColorRole.Text))
        metrica = painter.fontMetrics()
        detall = f"→ {s.alies_de}" if s.alies_de else ""
        if s.detall:
            detall = f"{detall} · {s.detall}" if detall else s.detall
        amplada_detall = min(metrica.horizontalAdvance(detall) + 12, r.width() // 2) if detall else 0
        nom = metrica.elidedText(s.nom, Qt.TextElideMode.ElideRight, r.width() - amplada_detall)
        painter.drawText(r, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, nom)
        if detall:
            petita = option.font
            petita.setPointSizeF(max(1.0, petita.pointSizeF() * 0.85))
            painter.setFont(petita)
            if not triat:
                painter.setPen(paleta.color(QPalette.ColorRole.PlaceholderText))
            rd = QRect(r.right() - amplada_detall + 12, r.top(), amplada_detall - 12, r.height())
            text = painter.fontMetrics().elidedText(detall, Qt.TextElideMode.ElideLeft, rd.width())
            painter.drawText(rd, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, text)
        painter.restore()

    def sizeHint(self, option, index) -> QSize:
        mida = super().sizeHint(option, index)
        return QSize(mida.width(), max(mida.height(), option.fontMetrics.height() + 6))


class LlistaSuggeriments(QListWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # el teclat, a l'editor
        self.setFrameShape(QFrame.Shape.Box)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.setItemDelegate(_Delegat(self))
        self.setAutoFillBackground(True)
        self.setBackgroundRole(QPalette.ColorRole.Base)
        self.hide()

    def posa(self, suggeriments: list[Suggeriment], tria: bool = True) -> None:
        """Amb `tria`, el primer queda triat; sense (els valors d'un camp), cap fins a ↑ o ↓."""
        self.clear()
        for s in suggeriments:
            item = QListWidgetItem(s.nom)
            item.setData(Qt.ItemDataRole.UserRole, s)
            self.addItem(item)
        self.setCurrentRow(0 if suggeriments and tria else -1)

    def triat(self) -> Suggeriment | None:
        item = self.currentItem()
        return None if item is None else item.data(Qt.ItemDataRole.UserRole)

    def mou(self, passos: int) -> None:
        """↑ (-1), ↓ (1), Re Pàg i Av Pàg (±`FILES_VISIBLES`); amb ↑ i ↓ es dona la volta."""
        n = self.count()
        if not n:
            return
        fila = self.currentRow()
        if fila < 0 and passos < 0:
            fila = n  # sense cap de triat, ↑ va al darrer
        fila += passos
        if abs(passos) == 1:
            fila %= n
        else:
            fila = max(0, min(n - 1, fila))
        self.setCurrentRow(fila)

    def situa(self, sota: QRect, area: QRect) -> None:
        """Sota el rectangle del cursor `sota` (o a sobre, si a sota no hi cap), dins d'`area`
        (el viewport de l'editor)."""
        alt_fila = max(1, self.sizeHintForRow(0)) if self.count() else 20
        alcada = alt_fila * min(FILES_VISIBLES, max(1, self.count())) + 2 * self.frameWidth()
        amplada = min(AMPLADA, area.width() - 8)
        x = max(area.left() + 4, min(sota.left(), area.right() - amplada - 4))
        y = sota.bottom() + 2
        if y + alcada > area.bottom() and sota.top() - alcada - 2 >= area.top():
            y = sota.top() - alcada - 2
        self.setGeometry(x, y, amplada, min(alcada, max(alt_fila + 2, area.bottom() - y)))
