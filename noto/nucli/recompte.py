"""Recompte de paraules, el mateix a tot arreu (`01 - Format.md`, §7).

És la regla de Fàbula, perquè el diari és compartit: sense capçalera, sense
comentaris HTML i sense línies de títol fora del codi, cada tros separat per
espais que té almenys una lletra o una xifra és una paraula.
"""

from __future__ import annotations

import re

from .marques import COMENTARI, zones
from .text import linies

_RE_TITOL = re.compile(r"^[ \t]{0,3}#{1,6}(?:[ \t]|\r?\n|$)")
# Trossos sense cap lletra ni xifra (`—`, `---`, `###`, `_`): no són paraules.
_RE_SENSE_PARAULA = re.compile(r"(?<!\S)(?:[^\w\s]|_)+(?!\S)")


def neteja(text: str) -> str:
    """El text que compta, amb els salts de línia al lloc."""
    z = zones(text)
    # Els comentaris es converteixen en espais per no moure cap posició.
    trossos, pos = [], 0
    for zona in z:
        if zona.tipus == COMENTARI:
            trossos.append(text[pos : zona.inici])
            trossos.append(re.sub(r"[^\r\n]", " ", text[zona.inici : zona.fi]))
            pos = zona.fi
    trossos.append(text[pos:])
    sense_comentaris = "".join(trossos)

    sortida, pos = [], 0
    for l in linies(sense_comentaris):
        if z.es_codi_de_bloc(pos) or not _RE_TITOL.match(l):
            sortida.append(l)
        pos += len(l)
    return "".join(sortida)


def compta(text: str) -> int:
    net = neteja(text)
    return len(net.split()) - len(_RE_SENSE_PARAULA.findall(net))
