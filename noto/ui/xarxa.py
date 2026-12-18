"""Les imatges de la xarxa, llegides en segon pla i guardades només a la memòria (§6 bis).

`ImatgesXarxa.imatge(url)` torna la imatge si ja hi és; si no, la demana (un fil a part) i
torna None, i quan arriba emet `arribada(url)` perquè l'editor i la lectura la pintin. Res
no va al disc (`00 - Principis.md`, P11, 2026-12-18). Una que no s'ha pogut llegir no es
torna a demanar fins que no es demana `oblida()` (Visualitza → *Mostra les imatges* de nou).
"""

from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from PySide6.QtCore import QObject, Signal

from ..nucli import xarxa

FILS = 4  # lectures alhora
MEMORIA_MAXIMA = 128 * 1024 * 1024  # bytes de totes les imatges guardades; les més velles se'n van


class ImatgeXarxa:
    """Els bytes d'una imatge llegida de la xarxa. Un sol objecte per adreça: es compara per
    identitat (fa de clau a les memòries cau de l'editor)."""

    __slots__ = ("url", "dades")

    def __init__(self, url: str, dades: bytes):
        self.url, self.dades = url, dades

    def __repr__(self) -> str:
        return f"ImatgeXarxa({self.url!r}, {len(self.dades)} bytes)"


class ImatgesXarxa(QObject):
    arribada = Signal(str)  # l'adreça d'una imatge que ja es pot pintar
    _llegida = Signal(str, object)  # del fil: l'adreça i els bytes (None si no s'ha pogut)

    def __init__(self, parent=None, llegeix: Callable[[str], bytes] = xarxa.llegeix):
        super().__init__(parent)
        self.llegeix = llegeix  # les proves la substitueixen
        self._imatges: OrderedDict[str, ImatgeXarxa] = OrderedDict()
        self._mida = 0
        self._demanades: set[str] = set()
        self._fallides: set[str] = set()
        self._fils: ThreadPoolExecutor | None = None
        self._llegida.connect(self._en_arribar)  # el senyal d'un altre fil arriba al de la interfície

    def imatge(self, url: str) -> ImatgeXarxa | None:
        """La imatge de `url` si ja s'ha llegit; si no, la demana i torna None."""
        trobada = self._imatges.get(url)
        if trobada is not None:
            self._imatges.move_to_end(url)
            return trobada
        if url not in self._demanades and url not in self._fallides:
            self._demanades.add(url)
            if self._fils is None:
                self._fils = ThreadPoolExecutor(FILS, thread_name_prefix="noto-imatges")
            self._fils.submit(self._llegeix, url)
        return None

    def esperant(self) -> bool:
        return bool(self._demanades)

    def _llegeix(self, url: str) -> None:
        try:
            dades = self.llegeix(url)
        except Exception:  # noqa: BLE001: qualsevol error vol dir que no s'ha pogut
            dades = None
        try:
            self._llegida.emit(url, dades)
        except RuntimeError:  # la finestra ja s'ha tancat
            pass

    def _en_arribar(self, url: str, dades) -> None:
        self._demanades.discard(url)
        if not dades:
            self._fallides.add(url)
            return
        self._imatges[url] = ImatgeXarxa(url, dades)
        self._mida += len(dades)
        while self._mida > MEMORIA_MAXIMA and len(self._imatges) > 1:
            self._mida -= len(self._imatges.popitem(last=False)[1].dades)
        self.arribada.emit(url)

    def oblida(self) -> None:
        """Les que no s'han pogut llegir es tornaran a demanar."""
        self._fallides.clear()

    def tanca(self) -> None:
        if self._fils is not None:
            self._fils.shutdown(wait=False, cancel_futures=True)
            self._fils = None
