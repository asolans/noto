"""L'esquema d'un document: els seus títols, niats (`01 - Format.md`, §31).

Com l'esquema de Phileas (F2; `src/outline.c`, `outline_build`): un títol és una línia `#` a
`######` (el nivell és el nombre de `#`) o una línia de text subratllada amb `===` (nivell 1)
o `---` (nivell 2). No en són els de la capçalera YAML, dels blocs de codi ni dels comentaris.
Als capítols, els `###` de les escenes també hi surten, com un títol més: l'esquema és el
text tal com és, independent de les escenes de l'arbre del projecte.

Cada títol porta les paraules de la seva secció (fins al títol següent) i les de les
subseccions, amb el recompte de sempre (`recompte.compta`).

Només llegeix.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field

from .document import Document
from .marques import zones as calcula_zones
from .recompte import compta

_RE_ATX = re.compile(r"^ {0,3}(?P<nivell>#{1,6})(?:[ \t]+(?P<titol>.*?))??(?:[ \t]+#+)?[ \t]*$")
_RE_SUBRATLLAT = re.compile(r"^ {0,3}(?P<signe>=+|-+)[ \t]*$")
# Una línia de text que no pot dur un subratllat (una llista, una cita, una taula, codi sagnat).
_RE_NO_TITOL = re.compile(r"^(?: {4}|\t| {0,3}(?:[-*+>|]|\d{1,9}[.)])(?:[ \t]|$))")


@dataclass(frozen=True)
class Titol:
    nivell: int  # 1 a 6
    text: str  # sense els `#` ni el subratllat
    linia: int  # al text sencer, des de 0 (la capçalera YAML inclosa)
    inici: int  # on comença la línia al text sencer
    paraules: int = 0  # de la secció i les subseccions


@dataclass
class Esquema:
    titols: list[Titol] = field(default_factory=list)
    abans: int = 0  # les paraules abans del primer títol
    total: int = 0  # les de tot el document

    def on_es(self, linia: int) -> int | None:
        """L'índex del títol de la secció on és la línia `linia`, o None si és abans del primer."""
        i = bisect.bisect_right([t.linia for t in self.titols], linia) - 1
        return i if i >= 0 else None


def troba(text: str) -> Esquema:
    """L'esquema del text sencer (amb la capçalera YAML, si n'hi ha)."""
    document = Document.de_text(text)
    cos, desp = document.cos, document.desplacament
    primera_linia = text.count("\n", 0, desp)
    zs = calcula_zones(cos)
    # (posició al cos, línia al cos, nivell, títol, on acaba la línia del títol)
    trobats: list[tuple[int, int, int, str, int]] = []
    pos, anterior = 0, None  # anterior: (posició, línia, text) de la línia de text d'abans
    for n, linia in enumerate(cos.split("\n")):
        fi = pos + len(linia)
        net = linia.rstrip("\r")
        if zs.a(pos) is not None:  # dins del codi o d'un comentari
            anterior = None
        elif (m := _RE_ATX.match(net)) is not None:
            trobats.append((pos, n, len(m.group("nivell")), (m.group("titol") or "").strip(), fi))
            anterior = None
        elif anterior is not None and (m := _RE_SUBRATLLAT.match(net)) is not None:
            p, l, t = anterior
            trobats.append((p, l, 1 if m.group("signe")[0] == "=" else 2, t.strip(), fi))
            anterior = None
        elif net.strip() and not _RE_NO_TITOL.match(net):
            anterior = (pos, n, net)
        else:
            anterior = None
        pos = fi + 1
    # Les paraules pròpies de cada secció: del final del títol fins al títol següent.
    propies = []
    for i, (_p, _l, _n, _t, fi) in enumerate(trobats):
        seguent = trobats[i + 1][0] if i + 1 < len(trobats) else len(cos)
        propies.append(compta(cos[fi:seguent]))
    abans = compta(cos[: trobats[0][0]]) if trobats else compta(cos)
    titols = []
    for i, (p, l, nivell, titol, _fi) in enumerate(trobats):
        paraules = propies[i]
        for j in range(i + 1, len(trobats)):
            if trobats[j][2] <= nivell:
                break
            paraules += propies[j]
        titols.append(Titol(nivell, titol, primera_linia + l, desp + p, paraules))
    return Esquema(titols, abans, abans + sum(propies))


# ------------------------------------------------------------ moure seccions

@dataclass(frozen=True)
class Moviment:
    """Un canvi al text: `text[inici:fi]` passa a ser `nou`; el títol mogut comença a `titol`."""
    inici: int
    fi: int
    nou: str
    titol: int  # posició al text nou


def _fi(esquema: Esquema, k: int, nlinies: int) -> int:
    """La línia on acaba la secció `k` (amb les subseccions): el títol següent del mateix
    nivell o de més amunt, o el final."""
    nivell = esquema.titols[k].nivell
    for t in esquema.titols[k + 1:]:
        if t.nivell <= nivell:
            return t.linia
    return nlinies


def mou(text: str, esquema: Esquema, k: int, direccio: int) -> Moviment | None:
    """Mou la secció `k` (amb les subseccions) per sobre de l'anterior del mateix nivell
    (`direccio` < 0) o per sota de la següent, sense sortir de la secció pare, com
    `outline_move` de Phileas. None si ja és la primera o la darrera del seu nivell. Les línies
    buides del final del text s'hi queden."""
    linies = text.splitlines(keepends=True)
    nlinies = len(linies)
    while nlinies > 1 and not linies[nlinies - 1].strip("\r\n"):
        nlinies -= 1
    titols, nivell = esquema.titols, esquema.titols[k].nivell
    if direccio < 0:
        j = k
        while j > 0 and titols[j - 1].nivell > nivell:
            j -= 1
        if j == 0 or titols[j - 1].nivell != nivell:
            return None
        a, b, c = titols[j - 1].linia, titols[k].linia, _fi(esquema, k, nlinies)
    else:
        b = _fi(esquema, k, nlinies)
        j = next((i for i in range(k + 1, len(titols)) if titols[i].linia == b), None)
        if j is None or titols[j].nivell != nivell:
            return None
        a, c = titols[k].linia, _fi(esquema, j, nlinies)
    primer, segon = "".join(linies[a:b]), "".join(linies[b:c])
    if not segon.endswith("\n"):  # el darrer tros del text, sense salt de línia al final
        salt = "\r\n" if primer.endswith("\r\n") else "\n"
        segon, primer = segon + salt, primer[: -len(salt)]
    inici = sum(len(l) for l in linies[:a])
    fi = inici + len("".join(linies[a:c]))
    titol = inici if direccio < 0 else inici + len(segon)
    return Moviment(inici, fi, segon + primer, titol)
