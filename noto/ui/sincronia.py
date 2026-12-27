"""Desplaçament sincronitzat: l'editor i el panell de consulta amb el mateix document (§24).

Les dues vistes no tenen les mateixes línies: el panell pot mostrar el fitxer del disc (sense
els canvis per desar) o la lectura formatada (sense capçalera YAML, comentaris ni marques).
Per això els paràgrafs s'aparellen pel text, amb una clau feta de les primeres paraules
(`clau`): un paràgraf de l'editor va al de la mateixa clau a l'altra vista (la mateixa
ocurrència, si es repeteix). Si no en té cap (la capçalera, un comentari, un paràgraf que
s'acaba d'escriure), es busca l'anterior que sí que en té.

On s'és, es diu (bloc de dalt de tot, fracció del bloc que ja ha passat): l'editor
(`QPlainTextEdit`) es desplaça per línies, i la lectura (`QTextEdit`), per píxels.
"""

from __future__ import annotations

import re

from PySide6.QtGui import QTextBlock, QTextDocument
from PySide6.QtWidgets import QAbstractScrollArea, QPlainTextEdit

from ..nucli.tasques_lectura import ESQUEMA_TASCA

_PARAULA = re.compile(r"[^\W_]+")
PARAULES_CLAU = 6


def clau(text: str) -> str:
    """Les primeres paraules del paràgraf, en minúscula i sense marques (`**`, `[[`, `#`…)."""
    return " ".join(_PARAULA.findall(text.lower())[:PARAULES_CLAU])


class Index:
    """Les claus dels paràgrafs d'un document, per número de bloc."""

    def __init__(self, doc: QTextDocument):
        self.revisio = doc.revision()
        self.claus: list[str] = []
        self.ocurrencia: list[int] = []  # quantes vegades ha sortit abans la mateixa clau
        self.blocs: dict[str, list[int]] = {}
        b = doc.firstBlock()
        while b.isValid():
            k = clau(b.text()) if not _es_tasca(b) else ""
            llista = self.blocs.setdefault(k, []) if k else []
            self.ocurrencia.append(len(llista))
            llista.append(b.blockNumber())
            self.claus.append(k)
            b = b.next()


def _es_tasca(b: QTextBlock) -> bool:
    """Si el bloc és la tasca d'una taula d'un bloc ```tasks (§34): és una còpia, i s'aparellaria
    amb la línia on és escrita, si és al mateix document."""
    it = b.begin()
    return not it.atEnd() and it.fragment().charFormat().anchorHref().startswith(ESQUEMA_TASCA + ":")


class Sincronia:
    """Guarda els índexs (es refan quan el document canvia) i fa el pas d'una vista a l'altra."""

    def __init__(self):
        self._index: dict[int, tuple[QTextDocument, Index]] = {}

    def al_dia(self, doc: QTextDocument) -> bool:
        """Si l'índex de `doc` ja és fet i el document no ha canviat (refer-lo vol temps en un
        llibre sencer en un fitxer: ~50 ms per 160.000 paraules)."""
        desat = self._index.get(id(doc))
        return desat is not None and desat[0] is doc and desat[1].revisio == doc.revision()

    def index(self, doc: QTextDocument) -> Index:
        desat = self._index.get(id(doc))
        if desat is not None and desat[0] is doc and desat[1].revisio == doc.revision():
            return desat[1]
        nou = Index(doc)
        self._index[id(doc)] = (doc, nou)
        return nou

    def segueix(self, origen: QAbstractScrollArea, desti: QAbstractScrollArea) -> None:
        """Desplaça `desti` perquè mostri a dalt el que `origen` té a dalt."""
        barra_o, barra_d = origen.verticalScrollBar(), desti.verticalScrollBar()
        if barra_o.value() <= barra_o.minimum():
            barra_d.setValue(barra_d.minimum())
            return
        if barra_o.value() >= barra_o.maximum():
            barra_d.setValue(barra_d.maximum())
            return
        bloc, fraccio = lloc(origen)
        bloc, fraccio = correspon(self.index(origen.document()), self.index(desti.document()), bloc, fraccio)
        ves(desti, bloc, fraccio)


def correspon(origen: Index, desti: Index, bloc: int, fraccio: float) -> tuple[int, float]:
    """El bloc de `desti` que correspon al `bloc` d'`origen` (o a l'anterior que té parella)."""
    i = min(bloc, len(origen.claus) - 1)
    while i >= 0:
        k = origen.claus[i]
        if k and k in desti.blocs:
            llista = desti.blocs[k]
            return llista[min(origen.ocurrencia[i], len(llista) - 1)], fraccio if i == bloc else 1.0
        i -= 1
    return 0, 0.0


def correspon_endavant(origen: Index, desti: Index, des_de: int, fins: int) -> int | None:
    """El bloc de `desti` del primer bloc d'`origen` entre `des_de` i `fins` (sense incloure'l)
    que hi té parella, o None (anar a una escena a la lectura, §24)."""
    for i in range(max(0, des_de), min(fins, len(origen.claus))):
        k = origen.claus[i]
        if k and k in desti.blocs:
            llista = desti.blocs[k]
            return llista[min(origen.ocurrencia[i], len(llista) - 1)]
    return None


def lloc(vista: QAbstractScrollArea) -> tuple[int, float]:
    """El bloc de dalt de tot de la vista i quina part n'ha passat (0 a 1)."""
    doc = vista.document()
    valor = vista.verticalScrollBar().value()
    if isinstance(vista, QPlainTextEdit):
        b = doc.findBlockByLineNumber(valor)
        b = _visible(b)
        if not b.isValid():
            return doc.blockCount() - 1, 0.0
        linies = max(1, b.lineCount())
        return b.blockNumber(), max(0.0, min(1.0, (valor - b.firstLineNumber()) / linies))
    maquetacio = doc.documentLayout()
    baix, dalt = 0, doc.blockCount() - 1  # el darrer bloc que comença a `valor` o abans
    while baix < dalt:
        mig = (baix + dalt + 1) // 2
        if maquetacio.blockBoundingRect(doc.findBlockByNumber(mig)).top() <= valor:
            baix = mig
        else:
            dalt = mig - 1
    r = maquetacio.blockBoundingRect(doc.findBlockByNumber(baix))
    return baix, max(0.0, min(1.0, (valor - r.top()) / r.height())) if r.height() > 0 else 0.0


def ves(vista: QAbstractScrollArea, bloc: int, fraccio: float) -> None:
    """Posa a dalt de tot la part `fraccio` del `bloc`."""
    doc = vista.document()
    b = doc.findBlockByNumber(bloc)
    if not b.isValid():
        return
    if isinstance(vista, QPlainTextEdit):
        b = _visible(b)
        if not b.isValid():
            return
        vista.verticalScrollBar().setValue(b.firstLineNumber() + int(fraccio * b.lineCount()))
        return
    r = doc.documentLayout().blockBoundingRect(b)
    vista.verticalScrollBar().setValue(int(r.top() + fraccio * r.height()))


def _visible(b: QTextBlock) -> QTextBlock:
    """El bloc o el primer visible que el segueix (les separacions de paràgraf s'amaguen)."""
    while b.isValid() and not b.isVisible():
        b = b.next()
    return b
