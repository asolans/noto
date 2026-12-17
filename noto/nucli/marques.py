"""Zones del cos que no són prosa: codi, comentaris HTML i notes `%% %%`.

Les fan servir les escenes, els enllaços i el recompte, perquè tots tres
han d'estar d'acord sobre què és text i què no (P8).
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass

from .text import contingut, linies

BLOC_CODI = "bloc-codi"
CODI = "codi"
COMENTARI = "comentari"
NOTA = "nota"  # %% … %%

_RE_OBRE_BLOC = re.compile(r"^ {0,3}(?P<tanca>`{3,}|~{3,})(?P<info>.*)$")
# La mirada endavant fa que el motor descarti de seguida les posicions que no
# comencen per `<`, `%` o `` ` `` (tres vegades més ràpid en un llibre gran).
_RE_EN_LINIA = re.compile(
    r"(?=[<%`])"
    r"(?:(?P<comentari><!--.*?-->)"
    r"|(?P<nota>%%.*?%%)"
    r"|(?P<tics>(?<!`)`+(?!`))(?P<codi>.+?)(?<!`)(?P=tics)(?!`))",
    re.S,
)
_RE_POT_OBRIR_BLOC = re.compile(r"^ {0,3}(?:`{3,}|~{3,})", re.M)
_RE_LINIA_BUIDA = re.compile(r"\n[ \t]*\r?\n")


@dataclass(frozen=True, slots=True)
class Zona:
    inici: int
    fi: int
    tipus: str


class Zones:
    """Les zones d'un text, ordenades, amb consulta ràpida per posició."""

    def __init__(self, zones: list[Zona]):
        self.zones = zones
        self._inicis = [z.inici for z in zones]

    def __iter__(self):
        return iter(self.zones)

    def __len__(self) -> int:
        return len(self.zones)

    def a(self, pos: int) -> Zona | None:
        """La zona que conté la posició, si n'hi ha."""
        i = bisect.bisect_right(self._inicis, pos) - 1
        if i >= 0 and pos < self.zones[i].fi:
            return self.zones[i]
        return None

    def es_codi_de_bloc(self, pos: int) -> bool:
        z = self.a(pos)
        return z is not None and z.tipus == BLOC_CODI


def zones(text: str) -> Zones:
    resultat: list[Zona] = []
    pos = 0
    for inici, fi in _blocs_de_codi(text):
        _en_linia(text, pos, inici, resultat)
        resultat.append(Zona(inici, fi, BLOC_CODI))
        pos = fi
    _en_linia(text, pos, len(text), resultat)
    return Zones(resultat)


def _blocs_de_codi(text: str) -> list[tuple[int, int]]:
    if not _RE_POT_OBRIR_BLOC.search(text):
        return []  # el cas habitual en la prosa: no cal mirar línia per línia
    blocs = []
    pos = 0
    obert: tuple[int, str] | None = None
    for l in linies(text):
        c = contingut(l)
        if obert is None:
            m = _RE_OBRE_BLOC.match(c)
            if m and not (m.group("tanca")[0] == "`" and "`" in m.group("info")):
                obert = (pos, m.group("tanca"))
        else:
            tanca = obert[1]
            s = c.lstrip(" ")
            if len(c) - len(s) <= 3 and s.rstrip() and set(s.rstrip()) == {tanca[0]} and len(s.rstrip()) >= len(tanca):
                blocs.append((obert[0], pos + len(l)))
                obert = None
        pos += len(l)
    if obert is not None:
        blocs.append((obert[0], len(text)))
    return blocs


def _en_linia(text: str, inici: int, fi: int, sortida: list[Zona]) -> None:
    pos = inici
    while pos < fi:
        m = _RE_EN_LINIA.search(text, pos, fi)
        if not m:
            return
        if m.group("codi") is not None:
            if _RE_LINIA_BUIDA.search(m.group(0)):
                pos = m.start() + len(m.group("tics"))
                continue
            sortida.append(Zona(m.start(), m.end(), CODI))
        elif m.group("comentari") is not None:
            sortida.append(Zona(m.start(), m.end(), COMENTARI))
        else:
            sortida.append(Zona(m.start(), m.end(), NOTA))
        pos = m.end()
