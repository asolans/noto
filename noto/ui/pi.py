"""Mode esclau (`01 - Format.md`, §29): lliurar a la Pi un document pendent d'enviar.

La Pi pot ser apagada, i ssh triga uns segons a dir-ho: cada intent va en un fil a part,
sense aturar la interfície. La resta (enviar, recollir) són ordres curtes de
`noto.nucli.pi`, que la finestra espera."""

from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QObject, Signal

from ..nucli import pi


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
