"""Mode esclau (`01 - Format.md`, §29): parlar amb la Pi sense aturar la interfície.

La Pi pot ser apagada, i ssh triga uns segons a dir-ho. Tot el que hi parla va en un fil a
part: el que l'usuari demana (enviar, recollir…) s'espera amb `espera_la_pi`, i els intents de
lliurar un document pendent d'enviar (`LliuramentPi`) no els espera ningú. Si la finestra
s'aturés, l'escriptori diria que Noto no respon."""

from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QEventLoop, QObject, Signal
from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QVBoxLayout, QWidget

from ..i18n import _
from ..nucli import pi
from .estil_panell import vesteix_dialeg

ESPERA_SENSE_DIALEG_S = 0.4  # si la Pi respon abans, no surt cap finestra


class DialegEspera(QDialog):
    """«Connectant amb la Pi…»: és modal, perquè res no canviï mentre s'espera, i es tanca sol."""

    acabat = Signal()  # des del fil

    def __init__(self, text: str, parent: QWidget | None = None, titol: str | None = None) -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setWindowTitle(titol or _("Raspberry Pi"))
        etiqueta = QLabel(text)
        etiqueta.setWordWrap(True)
        barra = QProgressBar(textVisible=False)
        barra.setRange(0, 0)  # no se sap quant falta
        barra.setFixedHeight(4)
        capsa = QVBoxLayout(self)
        capsa.addWidget(etiqueta)
        capsa.addWidget(barra)
        vesteix_dialeg(self)
        self.ensurePolished()
        etiqueta.ensurePolished()  # la lletra de l'estil, abans de calcular l'alçada
        self.resize(420, capsa.totalHeightForWidth(420))

    def reject(self) -> None:
        """Ni Esc ni la creu el tanquen: el que s'ha demanat a la Pi encara és en marxa."""


def espera_la_pi(parent: QWidget | None, text: str, fes: Callable, titol: str | None = None):
    """Fa `fes()` en un fil i en torna el resultat (o llança el que hagi llançat). Mentrestant la
    finestra respon a l'escriptori i es repinta. `fes` no pot tocar cap giny. També el fa servir la
    còpia per correu, amb el seu `titol`."""
    resultat, error = [], []
    dialeg: DialegEspera | None = None
    pany = threading.Lock()

    def corre() -> None:
        try:
            resultat.append(fes())
        except BaseException as err:  # noqa: BLE001: es torna a llançar al fil de la interfície
            error.append(err)
        with pany:
            fet.set()
            if dialeg is not None:
                dialeg.acabat.emit()

    fet = threading.Event()
    fil = threading.Thread(target=corre, name="noto-pi-espera", daemon=True)
    fil.start()
    if not fet.wait(ESPERA_SENSE_DIALEG_S):
        bucle = QEventLoop()
        nou = DialegEspera(text, parent, titol)
        nou.acabat.connect(bucle.quit)  # del fil a la interfície: arriba dins del bucle
        with pany:
            dialeg = nou
            pendent = not fet.is_set()
        if pendent:
            nou.show()
            bucle.exec()
        fil.join()
        nou.hide()
        nou.deleteLater()
    if error:
        raise error[0]
    return resultat[0]


class LliuramentPi(QObject):
    """Un intent. `envia(base)` hi porta el document i `cancella(base)` el fa deixar córrer;
    `cerca`, si n'hi ha, busca l'adreça de la Pi quan no s'hi arriba, i `ordre_per(adreca)` és
    l'ordre ssh per a l'adreça trobada. Res d'això no pot tocar cap giny: s'executa al fil."""

    acabat = Signal(object, object, object)  # aquest intent, l'adreça trobada (o None) i l'error (None: lliurat)

    def __init__(self, base: list[str], envia: Callable, cancella: Callable, ordre_per: Callable,
                 cerca: Callable[[], str | None] | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._base, self._envia, self._cancella = base, envia, cancella
        self._ordre_per, self._cerca = ordre_per, cerca
        self._pany = threading.Lock()
        self._deixat = self._lliurat = False

    def comenca(self) -> None:
        # daemon: tancar Noto no espera l'ssh. Si arriba a lliurar-lo, l'intent següent ho veu
        # pel senyal que deixa a la Pi (`pi.ordre_envia`, `lliurament`).
        threading.Thread(target=self._fes, name="noto-pi", daemon=True).start()

    def deixa(self) -> bool:
        """Ja no s'ha de lliurar. Cert si ja hi era: llavors l'ha de cancel·lar qui crida; si
        no, i hi arriba després, el cancel·la el mateix fil."""
        with self._pany:
            self._deixat = True
            return self._lliurat

    def _fes(self) -> None:
        trobada = error = None
        base = self._base
        try:
            try:
                self._envia(base)
            except pi.ErrorPi as err:
                if not err.sense_connexio or self._cerca is None or self._deixat:
                    raise
                trobada = self._cerca()
                if trobada is None or self._deixat:
                    raise
                base = self._ordre_per(trobada)
                self._envia(base)
            with self._pany:
                self._lliurat = not self._deixat
            if not self._lliurat:
                self._cancella(base)
        except pi.ErrorPi as err:
            error = err
        except Exception as err:  # noqa: BLE001: el fil sempre ha de dir que ha acabat
            error = pi.ErrorPi(str(err))
        try:
            self.acabat.emit(self, trobada, error)
        except RuntimeError:  # la finestra ja s'ha tancat
            pass
