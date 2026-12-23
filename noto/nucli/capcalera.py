"""Lector i escriptor propis de la capçalera YAML, per línies (P2, P3).

Només s'interpreten claus de primer nivell amb un text o una llista de
textos (vegeu `01 - Format.md`, §2). La resta es conserva tal com és i no es
toca mai. Canviar una clau reescriu només les seves línies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..i18n import _
from .text import contingut, salt_de

Valor = str | list[str]

DELIMITADOR = "---"
TANCAMENTS = _TANCAMENTS = ("---", "...")

_RE_CLAU = re.compile(
    r"^(?P<prefix>(?P<clau>[^\s#\-\[\]{}:,'\"!&*?|>%@`][^:]*?)[ \t]*:)(?=[ \t]|$)(?P<resta>.*)$"
)
_RE_ELEMENT = re.compile(r"^(?P<sagnat>[ \t]*)-(?:[ \t]+(?P<resta>.*))?$")
_RE_COMENTARI = re.compile(r"[ \t]#")
# Enllaços d'Obsidian escrits sense les cometes que YAML demana (`01 - Format.md`, §2).
_ENLLAC = r"\[\[[^\[\]\r\n]+\]\]"
_ENLLAC_O_CITAT = rf"(?:{_ENLLAC}|\"{_ENLLAC}\"|'{_ENLLAC}')"
_ENLLACOS = rf"{_ENLLAC_O_CITAT}(?:[ \t]*(?:[,;][ \t]*)?{_ENLLAC_O_CITAT})*(?:[ \t]*[,;])?"
_RE_ENLLAC = re.compile(_ENLLAC)
_RE_NOMES_ENLLACOS = re.compile(
    rf"[ \t]*(?:(?P<llista>\[[ \t]*{_ENLLACOS}[ \t]*\])|{_ENLLACOS})(?P<comentari>[ \t]+#.*|[ \t]*)$"
)
_INICI_ESPECIAL = set("!&*?|>'\"%@`#,[]{}")


class ClauNoInterpretada(ValueError):
    """La clau té una forma que Noto no interpreta i, per tant, no la canvia."""


@dataclass
class Entrada:
    clau: str
    inici: int  # índex de la línia de la clau dins de `Capcalera.linies`
    fi: int  # índex de la primera línia que ja no és de la clau
    valor: Valor | None  # None si no s'interpreta
    estil: str  # "text", "buit", "en-linia", "bloc" o "cru"
    prefix: str = ""  # la línia fins als dos punts inclosos
    comentari: str = ""  # el que hi ha després del valor (espais i `# …`)
    sagnat: str = ""  # sagnat dels elements d'una llista en bloc

    @property
    def interpretada(self) -> bool:
        return self.estil != "cru"


# ---------------------------------------------------------------- valors


def _parteix_valor(resta: str) -> tuple[str, str] | None:
    """Separa el valor en brut del comentari final. None si no s'entén."""
    sense = resta.lstrip(" \t")
    if not sense:
        return "", resta
    c = sense[0]
    if c in "\"'":
        fi = _fi_cometes(sense, 0)
        if fi is None:
            return None
    elif c == "[":
        fi = _fi_claudator(sense)
        if fi is None:
            return None
    else:
        m = _RE_COMENTARI.search(sense)
        cru = sense[: m.start()] if m else sense
        cru = cru.rstrip(" \t")
        return cru, sense[len(cru):]
    valor, final = sense[:fi], sense[fi:]
    if final.strip() and not re.match(r"[ \t]+#", final):
        return None
    return valor, final


def _nomes_enllacos(resta: str) -> tuple[Valor, str] | None:
    """El valor i el comentari si `resta` només té enllaços (`[[A]][[B]]`, `[[A]], [[B]]`,
    `[[[A]], [[B]]]`…): un de sol és un text; diversos, o entre claudàtors, una llista."""
    m = _RE_NOMES_ENLLACOS.match(resta)
    if m is None:
        return None
    valors = _RE_ENLLAC.findall(resta[: m.start("comentari")])
    return (valors if m.group("llista") or len(valors) > 1 else valors[0]), m.group("comentari")


def parteix_enllacos(text: str) -> list[str] | None:
    """Els enllaços d'un text que no té res més (`[[A]], [[B]]`), o None. Una coma o un punt
    i coma de dins d'un enllaç (`[[Nassau, Maurits van]]`) no separa res."""
    if "[[" not in text or _nomes_enllacos(text) is None or _RE_COMENTARI.search(_RE_ENLLAC.sub("", text)):
        return None
    return _RE_ENLLAC.findall(text)


def _fi_cometes(s: str, i: int) -> int | None:
    """Índex just després de la cometa que tanca la que hi ha a `s[i]`."""
    q = s[i]
    j = i + 1
    while j < len(s):
        if q == '"' and s[j] == "\\":
            j += 2
            continue
        if s[j] == q:
            if q == "'" and j + 1 < len(s) and s[j + 1] == "'":
                j += 2
                continue
            return j + 1
        j += 1
    return None


def _fi_claudator(s: str) -> int | None:
    j = 1
    inici_element = True
    while j < len(s):
        c = s[j]
        if c in " \t":
            j += 1
            continue
        if c == ",":
            inici_element = True
            j += 1
            continue
        if c in "\"'" and inici_element:
            fi = _fi_cometes(s, j)
            if fi is None:
                return None
            j = fi
            continue
        if c in "[{":
            return None  # llistes niades: no s'interpreten
        if c == "]":
            return j + 1
        inici_element = False
        j += 1
    return None


def _treu_cometes(cru: str) -> str:
    if len(cru) >= 2 and cru[0] == cru[-1] == '"':
        return re.sub(
            r"\\(.)",
            lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)),
            cru[1:-1],
        )
    if len(cru) >= 2 and cru[0] == cru[-1] == "'":
        return cru[1:-1].replace("''", "'")
    return cru


def _escalar(cru: str) -> str | None:
    """Valor d'un text en brut, o None si és una estructura que no s'interpreta."""
    if cru[:1] in ("|", ">", "{", "[", "&", "*", "!"):
        return None
    if cru[:1] not in ("\"", "'") and re.search(r":(?:[ \t]|$)", cru):
        return None  # sembla un diccionari
    return _treu_cometes(cru)


def _llista_en_linia(cru: str) -> list[str] | None:
    interior = cru[1:-1]
    if not interior.strip():
        return []
    elements, actual, j = [], "", 0
    while j < len(interior):
        c = interior[j]
        if c in "\"'" and not actual.strip():
            fi = _fi_cometes(interior, j)
            if fi is None:
                return None
            actual += interior[j:fi]
            j = fi
            continue
        if c == ",":
            elements.append(actual)
            actual = ""
        else:
            actual += c
        j += 1
    elements.append(actual)
    sortida = []
    for e in elements:
        e = e.strip()
        if not e:
            continue
        v = _escalar(e)
        if v is None:
            return None
        sortida.append(v)
    return sortida


def _cal_cometes(v: str, en_llista: bool) -> bool:
    if v == "" or v != v.strip() or "\n" in v or "\r" in v or "\t" in v:
        return True
    if v[0] in _INICI_ESPECIAL or v == "-" or v.startswith("- "):
        return True
    if ": " in v or v.endswith(":") or " #" in v:
        return True
    return en_llista and any(c in v for c in ",[]{}")


def formata(v: str, en_llista: bool = False) -> str:
    """Un text tal com s'escriu a la capçalera: entre cometes només si cal."""
    if not _cal_cometes(v, en_llista):
        return v
    escapat = (
        v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    )
    return f'"{escapat}"'


def formata_llista(valors: list[str]) -> str:
    return "[" + ", ".join(formata(v, en_llista=True) for v in valors) + "]"


# ---------------------------------------------------------------- capçalera


class Capcalera:
    """Les línies de la capçalera, delimitadors inclosos, i les claus que s'hi llegeixen.

    `linies` és buida si el document no en té. `text()` torna exactament el que
    s'ha llegit mentre no es canviï res.
    """

    def __init__(self, linies: list[str], salt: str = "\n"):
        self.linies = linies
        self.salt = salt
        self._analitza()

    # -- lectura

    @property
    def existeix(self) -> bool:
        return bool(self.linies)

    def text(self) -> str:
        return "".join(self.linies)

    def claus(self) -> list[str]:
        return list(self._entrades)

    def __contains__(self, clau: str) -> bool:
        return clau in self._entrades

    def entrada(self, clau: str) -> Entrada | None:
        return self._entrades.get(clau)

    def get(self, clau: str, defecte: Valor | None = None) -> Valor | None:
        e = self._entrades.get(clau)
        if e is None or e.valor is None:
            return defecte
        return e.valor

    def text_de(self, clau: str) -> str | None:
        """El valor com a text. Una llista es torna amb comes."""
        v = self.get(clau)
        if v is None:
            return None
        return ", ".join(v) if isinstance(v, list) else v

    def llista(self, clau: str) -> list[str]:
        """El valor com a llista. Un text se separa per comes (provisional)."""
        v = self.get(clau)
        if v is None:
            return []
        if isinstance(v, list):
            return list(v)
        enllacos = parteix_enllacos(v)
        if enllacos is not None:
            return enllacos
        return [p.strip() for p in v.split(",") if p.strip()]

    def cru(self, clau: str) -> str | None:
        """Les línies de la clau tal com són al fitxer."""
        e = self._entrades.get(clau)
        return None if e is None else "".join(self.linies[e.inici : e.fi])

    # -- escriptura

    def posa(self, clau: str, valor: Valor) -> None:
        """Escriu una clau tocant només les seves línies (P3)."""
        if not isinstance(valor, str):
            valor = [str(v) for v in valor]
        if not _RE_CLAU.match(f"{clau}: x") or clau != clau.strip():
            raise ValueError(_("nom de clau no vàlid: {!r}").format(clau))
        s = self.salt
        if not self.linies:
            self.linies = [DELIMITADOR + s, self._linia_nova(clau, valor) + s, DELIMITADOR + s]
            self._analitza()
            return
        e = self._entrades.get(clau)
        if e is None:
            self.linies.insert(len(self.linies) - 1, self._linia_nova(clau, valor) + s)
            self._analitza()
            return
        if not e.interpretada:
            raise ClauNoInterpretada(clau)
        if e.valor == valor:
            return
        eol = salt_de(self.linies[e.inici], s)
        if isinstance(valor, list) and e.estil == "bloc" and valor:
            noves = [self.linies[e.inici]] + [
                f"{e.sagnat}- {formata(v)}{eol}" for v in valor
            ]
        elif isinstance(valor, list):
            noves = [f"{e.prefix} {formata_llista(valor)}{e.comentari}{eol}"]
        else:
            fv = formata(valor)
            noves = [f"{e.prefix}{' ' + fv if fv else ''}{e.comentari}{eol}"]
        self.linies[e.inici : e.fi] = noves
        self._analitza()

    def treu(self, clau: str) -> None:
        """Esborra les línies d'una clau i res més."""
        e = self._entrades.get(clau)
        if e is None:
            return
        del self.linies[e.inici : e.fi]
        self._analitza()

    @staticmethod
    def _linia_nova(clau: str, valor: Valor) -> str:
        if isinstance(valor, list):
            return f"{clau}: {formata_llista(valor)}"
        fv = formata(valor)
        return f"{clau}: {fv}" if fv else f"{clau}:"

    # -- anàlisi

    def _analitza(self) -> None:
        self._entrades: dict[str, Entrada] = {}
        if not self.linies:
            return
        final = len(self.linies) - 1  # la línia de tancament
        i = 1
        while i < final:
            m = _RE_CLAU.match(contingut(self.linies[i]))
            if not m:
                i += 1
                continue
            fi = self._fi_continuacio(i + 1, final)
            entrada = self._entrada(m, i, fi)
            self._entrades.setdefault(entrada.clau, entrada)
            i = fi

    def _fi_continuacio(self, j: int, final: int) -> int:
        """Primera línia que ja no continua la clau anterior."""
        fi = j
        while j < final:
            c = contingut(self.linies[j])
            if not c.strip():
                j += 1
                continue
            if c[0] in " \t" or _RE_ELEMENT.match(c):
                j += 1
                fi = j
                continue
            break
        return fi

    def _entrada(self, m: re.Match, inici: int, fi: int) -> Entrada:
        clau, prefix = m.group("clau"), m.group("prefix")
        cru_entrada = Entrada(clau, inici, fi, None, "cru")
        parts = _parteix_valor(m.group("resta"))
        continuacio = [
            contingut(l) for l in self.linies[inici + 1 : fi] if contingut(l).strip()
        ]
        if parts is None:
            enllacos = _nomes_enllacos(m.group("resta"))
            if enllacos is None or continuacio:
                return cru_entrada
            valor, comentari = enllacos
            estil = "en-linia" if isinstance(valor, list) else "text"
            return Entrada(clau, inici, fi, valor, estil, prefix, comentari)
        cru, comentari = parts

        if cru == "":
            if not continuacio:
                return Entrada(clau, inici, fi, "", "buit", prefix, comentari)
            elements, sagnat = self._elements_bloc(continuacio)
            if elements is None:
                return cru_entrada
            return Entrada(clau, inici, fi, elements, "bloc", prefix, comentari, sagnat)

        if continuacio:
            return cru_entrada
        if cru.startswith("["):
            llista = _llista_en_linia(cru)
            if llista is None:
                return cru_entrada
            return Entrada(clau, inici, fi, llista, "en-linia", prefix, comentari)
        valor = _escalar(cru)
        if valor is None:
            return cru_entrada
        return Entrada(clau, inici, fi, valor, "text", prefix, comentari)

    @staticmethod
    def _elements_bloc(linies: list[str]) -> tuple[list[str] | None, str]:
        elements: list[str] = []
        sagnat = None
        for c in linies:
            m = _RE_ELEMENT.match(c)
            if not m or (sagnat is not None and m.group("sagnat") != sagnat):
                return None, ""
            sagnat = m.group("sagnat")
            resta = m.group("resta") or ""
            parts = _parteix_valor(resta)
            if parts is None:
                enllac = _nomes_enllacos(resta)
                if enllac is None or not isinstance(enllac[0], str):
                    return None, ""
                elements.append(enllac[0])
                continue
            valor = _escalar(parts[0]) if parts[0] else ""
            if valor is None:
                return None, ""
            elements.append(valor)
        return elements, sagnat or ""


def enllacos_entre_cometes(linies: list[str], i: int) -> str | None:
    """La línia `i` de la capçalera (`linies`, delimitadors inclosos) amb els enllaços escrits
    com YAML demana (`llocs: [[A]][[B]]` → `llocs: ["[[A]]", "[[B]]"]`), sense el salt. None si
    ja ho són, si el valor té res més que enllaços o si Noto no interpreta la clau."""
    linia = contingut(linies[i])
    if "[[" not in linia:
        return None
    cap = Capcalera(linies)
    e = next((e for e in cap._entrades.values() if e.inici <= i < e.fi), None)
    if e is None or not e.interpretada:
        return None
    m = _RE_CLAU.match(linia) if i == e.inici else _RE_ELEMENT.match(linia)
    resta = (m.group("resta") or "") if m else ""
    if _parteix_valor(resta) is not None:
        return None  # ja és YAML que s'entén
    enllacos = _nomes_enllacos(resta)
    if enllacos is None:
        return None
    valor, comentari = enllacos
    escrit = formata_llista(valor) if isinstance(valor, list) else formata(valor)
    inici = linia[: len(linia) - len(resta)]
    return f"{inici.rstrip()} {escrit}{comentari}"


def separa(linies_text: list[str], salt: str) -> tuple[Capcalera, int]:
    """Troba la capçalera al principi de les línies.

    Torna la capçalera i l'índex de la primera línia del cos.
    """
    if not linies_text or contingut(linies_text[0]) != DELIMITADOR:
        return Capcalera([], salt), 0
    if not linies_text[0].endswith("\n"):
        return Capcalera([], salt), 0
    for j in range(1, len(linies_text)):
        if contingut(linies_text[j]) in _TANCAMENTS:
            return Capcalera(linies_text[: j + 1], salt), j + 1
    return Capcalera([], salt), 0
