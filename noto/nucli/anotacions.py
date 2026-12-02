"""Marques que l'autor posa al text: la revisió (CriticMarkup) i les notes per a ell.

Menú *Marques* de la interfície. Aquí només hi ha el text que s'ha d'escriure
en lloc de la selecció i on ha de quedar el cursor, sense Qt (`01 - Format.md`, §14).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..i18n import _

AFEGIT = "afegit"
TRET = "tret"
SUBSTITUCIO = "substitucio"
COMENTARI = "comentari"
RESSALT = "ressalt"
NOTA = "nota"
TODO = "todo"
DUBTE = "dubte"

REVISIO = (AFEGIT, TRET, SUBSTITUCIO, COMENTARI, RESSALT)
PER_A_MI = (NOTA, TODO, DUBTE)

# Obertura i tancament de les que emboliquen la selecció.
_EMBOLCALLS = {
    AFEGIT: ("{++", "++}"),
    TRET: ("{--", "--}"),
    RESSALT: ("{==", "==}"),
    NOTA: ("%%", "%%"),
}

_RE_LINIA_BUIDA = re.compile(r"\n[ \t]*\n")


class MarcaImpossible(ValueError):
    """La selecció no es pot marcar (per exemple, passa d'un paràgraf a un altre)."""


@dataclass(frozen=True)
class Marca:
    """El text que substitueix la selecció i el que queda seleccionat dins seu
    (`inici == fi`: només el cursor)."""

    text: str
    inici: int
    fi: int


def marca(tipus: str, seleccio: str = "", abans: str = "", despres: str = "") -> Marca:
    """La marca `tipus` aplicada a `seleccio`.

    `abans` i `despres` són el caràcter que hi ha just abans i just després de la
    selecció (buits a l'inici o al final del paràgraf): el `TODO` i el `[?]` s'hi
    separen amb un espai si cal.
    """
    seleccio = seleccio.replace("\r\n", "\n")
    if _RE_LINIA_BUIDA.search(seleccio):
        # Una marca de revisió no pot passar d'un paràgraf a un altre (§13).
        raise MarcaImpossible(_("la selecció ocupa més d'un paràgraf"))
    if tipus in _EMBOLCALLS:
        obre, tanca = _EMBOLCALLS[tipus]
        return _embolcall(obre, seleccio, tanca)
    if tipus == SUBSTITUCIO:
        # El text vell és la selecció; el cursor es queda on s'escriu el nou.
        text = "{~~" + seleccio + "~>"
        if not seleccio:
            return Marca(text + "~~}", 3, 3)
        return Marca(text + "~~}", len(text), len(text))
    if tipus == COMENTARI:
        # Amb selecció, el comentari és sobre el text ressaltat (CriticMarkup).
        text = "{==" + seleccio + "==}" if seleccio else ""
        text += "{>>"
        return Marca(text + "<<}", len(text), len(text))
    if tipus == TODO:
        # Davant del que queda per fer: «TODO revisar la data».
        text = ("" if _es_espai(abans) else " ") + "TODO " + seleccio
        return Marca(text, len(text), len(text))
    if tipus == DUBTE:
        # Després del que es dubta: «Barcelona [?]».
        text = seleccio
        if text or not _es_espai(abans):
            text += " "
        text += "[?]"
        if not _es_espai(despres) and despres not in ".,;:!?)»’”":
            text += " "
        return Marca(text, len(text), len(text))
    raise ValueError(_("marca desconeguda: {}").format(tipus))


def _embolcall(obre: str, seleccio: str, tanca: str) -> Marca:
    text = obre + seleccio + tanca
    if seleccio:
        return Marca(text, len(text), len(text))
    return Marca(text, len(obre), len(obre))  # per escriure-hi a dins


def _es_espai(c: str) -> bool:
    return c == "" or c.isspace()
