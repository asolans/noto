"""Suggeriments de valors als camps de la capçalera d'una nota del vault (`01 - Format.md`, §6 quater).

Sense Qt: en quin camp d'un sol valor és el cursor (`camp`) i quins valors té aquell camp a les
altres notes del mateix `tipus` (`proposa`), els més usats primer. Un camp és *tancat* si els
valors s'hi repeteixen (`certesa`, `estat`, `genere`…): només llavors la llista surt sola.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Iterable

from .camps import CampValor, de_capcalera, plega_clau
from .capcalera import _RE_CLAU, _RE_ELEMENT, Capcalera, _parteix_valor, formata
from .consulta import LLISTES_AMB_COMES, trossos
from .cronologia import interval
from .escenes import _RE_CAMP, _RE_META
from .noms import normalitza, ordre_natural
from .suggeriments import Suggeriment, suggeriment

# La clau que diu de quina mena és la nota: els valors d'`estat` d'una font no són els d'una pregunta.
CLAUS_TIPUS = ("tipus", "tipo", "type")
# Claus que sempre són llistes, encara que ara siguin buides.
_LLISTES = {plega_clau(c) for c in (*LLISTES_AMB_COMES, "alies", "aliases")}
MAX_LLARGADA = 60  # un valor més llarg és un text, no un valor per triar
# Tancat: algun valor es repeteix i no n'hi ha més de tres de diferents per cada quatre notes.
MAX_DIFERENTS = 0.75


@dataclass(frozen=True)
class Camp:
    """El camp on és el cursor. `inici` i `fi` (columnes) és el que es reemplaça en triar: de
    darrere dels dos punts fins al final del valor (el comentari es conserva). `escrit` és el
    valor fins al cursor i `valor`, sencer, tots dos sense cometes. `tipus`, el de la nota."""

    clau: str
    inici: int
    fi: int
    escrit: str
    valor: str
    tipus: str = ""
    escena: bool = False  # al comentari d'una escena, no a la capçalera


def _sense_cometes(cru: str) -> str:
    cru = cru.strip()
    if cru[:1] in ("'", '"'):
        cometa, cru = cru[0], cru[1:]
        if cru.endswith(cometa):
            cru = cru[:-1]
    return cru.strip()


def tipus_de(camps: Iterable[CampValor]) -> str:
    """El `tipus` d'una nota, o buit."""
    for c in camps:
        if plega_clau(c.clau) in CLAUS_TIPUS and isinstance(c.valor, str):
            return c.valor.strip()
    return ""


def camp(linies: list[str], i: int, columna: int) -> Camp | None:
    """El camp d'un sol valor de la línia `i` de la capçalera (`linies`, amb els dos `---`), si el
    cursor (`columna`) és al valor. None a la clau, al comentari, a les llistes, als textos de
    diverses línies i als enllaços (que tenen els suggeriments de `[[`)."""
    if not 0 < i < len(linies) - 1:
        return None
    m = _RE_CLAU.match(linies[i].rstrip("\r\n"))
    if m is None or plega_clau(m.group("clau")) in _LLISTES:
        return None
    seguent = linies[i + 1]
    if seguent[:1] in (" ", "\t") and seguent.strip() or _RE_ELEMENT.match(seguent.rstrip("\r\n")):
        return None
    resta, inici = m.group("resta"), len(m.group("prefix"))
    parts = _parteix_valor(resta)
    if resta.lstrip(" \t").startswith("#"):  # sense valor, només un comentari
        cru, fi = "", inici
    elif parts is None:  # unes cometes encara per tancar
        cru, fi = resta.strip(), len(linies[i].rstrip())
    else:
        cru = parts[0]
        fi = inici + len(resta) - len(resta.lstrip(" \t")) + len(cru)
    if cru[:1] in ("[", "{", "|", ">", "&", "*", "!") or "[[" in cru:
        return None
    # Els espais que hi ha després del valor, encara són al camp («per » abans d'escriure «llegir»).
    final = fi
    linia = linies[i].rstrip("\r\n")
    while final < len(linia) and linia[final] in " \t":
        final += 1
    if not inici <= columna <= final:
        return None
    tipus = tipus_de(de_capcalera(Capcalera(list(linies))))
    return Camp(m.group("clau"), inici, fi, _sense_cometes(linia[inici:columna]), _sense_cometes(cru), tipus)


def camps_escena(linia: str) -> list[tuple[Camp, int]]:
    """Els camps del comentari de metadades d'una escena (§5), cadascun amb la columna on s'acaba
    el seu tros (els espais de darrere del valor encara són al camp). Buida si no ho és."""
    m = _RE_META.fullmatch(linia.rstrip("\r\n"))
    if m is None:
        return []
    resultat, pos = [], m.start("interior")
    for tros in m.group("interior").split(";"):
        c = _RE_CAMP.fullmatch(tros.strip())
        if c is not None:
            inici = pos + tros.index(":") + 1
            fi = max(inici, pos + len(tros.rstrip()))
            valor = c.group("valor").strip()
            resultat.append((Camp(c.group("clau"), inici, fi, valor, valor, escena=True), pos + len(tros)))
        pos += len(tros) + 1
    return resultat


def camp_escena(linia: str, columna: int) -> Camp | None:
    """El camp del comentari d'una escena, si el cursor és al valor."""
    for c, final in camps_escena(linia):
        if c.inici <= columna <= final:
            return replace(c, escrit=linia[c.inici:columna].strip())
    return None


def tram_estat(linia: str, escena: bool = False) -> tuple[int, int, str] | None:
    """On és i quin és l'`estat` d'una línia de la capçalera (o del comentari d'una escena).
    None si no en té o és buit."""
    if escena:
        c = next((c for c, _f in camps_escena(linia) if c.clau == "estat"), None)
        if c is None or not c.valor:
            return None
        return c.fi - len(c.valor), c.fi, c.valor
    m = _RE_CLAU.match(linia.rstrip("\r\n"))
    if m is None or m.group("clau") != "estat":
        return None
    parts = _parteix_valor(m.group("resta"))
    if parts is None or not (valor := _sense_cometes(parts[0])):
        return None
    inici = len(m.group("prefix")) + len(m.group("resta")) - len(m.group("resta").lstrip(" \t"))
    return inici, inici + len(parts[0]), valor


def d_estats(estats: list[str]) -> list[Suggeriment]:
    """Els estats del projecte per triar, en el seu ordre."""
    return [suggeriment(e, "", ("c", e), valor=e) for e in estats]


def _valors(notes: Iterable[list[CampValor]], clau: str) -> list[str] | None:
    """El valor de `clau` de cada nota que en té un de sol. None si és un camp de llistes,
    d'enllaços o de dates: no és per triar-hi un valor."""
    resultat, altres = [], 0
    for camps in notes:
        for c in camps:
            if plega_clau(c.clau) != clau:
                continue
            if c.valor in (None, "", []):
                break
            v = c.valor.strip() if isinstance(c.valor, str) else ""
            data = v and not v.isdigit() and interval(v) is not None
            if not v or "[[" in v or data or len(trossos(v, c.clau)) != 1:
                altres += 1
            elif len(v) <= MAX_LLARGADA:
                resultat.append(v)
            else:
                altres += 1
            break
    return None if altres > len(resultat) else resultat


def proposa(notes: Iterable[list[CampValor]], clau: str, tipus: str = "") -> tuple[list[Suggeriment], bool]:
    """Els valors de `clau` a les `notes` (els camps de cadascuna, sense la que s'escriu), els més
    usats primer, amb quantes notes el tenen (`detall`); i si el camp és tancat.

    Només els de les notes del mateix `tipus`; si cap d'aquest tipus no en té, els de totes. Que
    sigui tancat es mira amb totes: amb dues o tres notes no es podria saber."""
    k = plega_clau(clau)
    notes = list(notes)
    tots = _valors(notes, k)
    if not tots:
        return [], False
    propis = tots
    if tipus and k not in CLAUS_TIPUS:
        t = normalitza(tipus)
        propis = _valors([c for c in notes if normalitza(tipus_de(c)) == t], k) or tots
    diferents = len({normalitza(v) for v in tots})
    tancat = diferents < len(tots) and diferents <= MAX_DIFERENTS * len(tots)
    formes: dict[str, dict[str, int]] = {}
    for v in propis:
        f = formes.setdefault(normalitza(v), {})
        f[v] = f.get(v, 0) + 1
    comptes = [(max(f, key=lambda x: (f[x], x)), sum(f.values())) for f in formes.values()]
    comptes.sort(key=lambda x: (-x[1], ordre_natural(x[0])))
    return [suggeriment(v, str(n), ("c", v), valor=v) for v, n in comptes], tancat


def text_per_escriure(valor: str, escena: bool = False) -> str:
    """El que va darrere dels dos punts: un espai i el valor, amb cometes si YAML les demana (al
    comentari d'una escena, mai: no és YAML)."""
    return " " + (valor if escena else formata(valor))
