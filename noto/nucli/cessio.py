"""El document cedit a la Pi (`01 - Format.md`, §29): mentre ho és, Noto no el canvia.

La finestra diu quin és (`cedeix`; un com a molt) i aquí es comprova. Tot el que escriu,
mou o retira un fitxer de l'usuari crida `comprova` abans de tocar res: les operacions que
en canvien uns quants, abans del primer, perquè no quedin a mitges. `fitxer.desa` també ho
fa, com a darrera xarxa. L'única escriptura permesa és la del que arriba de la Pi (`permet`).
"""

from __future__ import annotations

import contextlib
from pathlib import Path

from ..i18n import _

_cedit: Path | None = None
_pendent = False  # encara no hi ha arribat: espera que la Pi respongui


class DocumentCedit(OSError):
    """S'ha volgut canviar el document que és cedit a la Pi."""

    def __init__(self, cami: Path):
        super().__init__((
            _("«{}» és pendent d'enviar a la Pi: aquí no es pot canviar fins que torni o se'n cancel·li la cessió")
            if _pendent else
            _("«{}» és cedit a la Pi: aquí no es pot canviar fins que torni o se'n "
              "cancel·li la cessió")).format(cami.name))
        self.cami = cami


def cedeix(cami: Path | None, pendent: bool = False) -> None:
    """El document cedit és `cami`; None, ja no n'hi ha cap. `pendent`: encara no és a la Pi."""
    global _cedit, _pendent
    _cedit = None if cami is None else Path(cami)
    _pendent = pendent and cami is not None


def estat() -> str:
    """Com es diu, a la interfície, l'estat del document cedit."""
    return _("Pendent d'enviar a la Pi") if _pendent else _("Cedit a la Pi")


def es_cedit(cami) -> bool:
    return _cedit is not None and Path(cami) == _cedit


def el_conte(cami) -> bool:
    """Si `cami` és el document cedit o una carpeta que el té a dins."""
    return _cedit is not None and (es_cedit(cami) or _cedit.is_relative_to(cami))


def comprova(*camins) -> None:
    """`DocumentCedit` si algun dels camins és (o conté) el document cedit."""
    if any(el_conte(c) for c in camins):
        raise DocumentCedit(_cedit)


@contextlib.contextmanager
def permet():
    """Per desar-hi el que arriba de la Pi."""
    cedit, pendent = _cedit, _pendent
    cedeix(None)
    try:
        yield
    finally:
        cedeix(cedit, pendent)
