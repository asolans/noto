"""Consultes de la cerca a tot el projecte i al vault (`01 - Format.md`, §16 bis).

Una cerca normal busca el text tal com s'escriu (`cerca.py`). Una **consulta** combina
condicions, com les bases de dades documentals d'abans (askSam): paraules i frases, `AND`,
`OR`, `NOT` i parèntesis, comodins (`*`, `?`), etiquetes (`tag:nom`) i camps de la capçalera
YAML, amb comparacions de números i de dates (`data>=1657`, `pagines<100`).

La unitat és el document: una consulta diu quins documents hi encaixen i, de cadascun, on
són les condicions que s'hi compleixen (per mostrar-les i anar-hi). Les regles de comparació
del text són les de la cerca normal (majúscules, accents, tipografia, paraula sencera).

Perquè una cerca de sempre no canviï de sentit, només és una consulta si ho sembla
(`es_consulta`): amb un operador en majúscules, un camp amb valor (`estat:esborrany`) o un
comodí enganxat a una paraula (`cas*`, `c?sa`). Sense Qt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from . import etiquetes as et
from .cerca import Cercador, Opcions, plega
from .cronologia import interval
from .document import Document
from ..i18n import _

AND, OR, NOT = "AND", "OR", "NOT"
OPERADORS = (AND, OR, NOT)
# Les comparacions d'un camp, les de dos caràcters primer.
COMPARACIONS = (">=", "<=", "<>", ":", "=", ">", "<")

# Les cometes que tanquen una frase. La tipografia automàtica pot haver posat les angulars.
_OBRE = {'"': '"', "«": "»", "“": "”"}
_DE_PARAULA = r"[\w·̀-ͯ]"
_RE_CAMP = re.compile(r"(?P<clau>[^\W\d][\w\-]*)(?P<op>>=|<=|<>|:|=|>|<)(?P<valor>.*)", re.S)
_RE_COMODI = re.compile(rf"\*(?={_DE_PARAULA})|(?<={_DE_PARAULA})\*|(?<={_DE_PARAULA})\?(?={_DE_PARAULA})")
_RE_CAMP_FRASE = re.compile(r"(?:^|[\s(-])[^\W\d][\w\-]*(?:>=|<=|<>|:|=|>|<)[\"«“]")
_RE_NUMERO = re.compile(r"[+-]?\d+(?:[.,]\d+)?")


class ErrorConsulta(ValueError):
    """La consulta no s'entén: el missatge diu per què."""


# ---------------------------------------------------------------- l'arbre de la consulta


@dataclass(eq=False)
class Terme:
    """Una paraula o una frase (entre cometes, literal: sense comodins)."""
    text: str
    frase: bool = False

    @property
    def comodi(self) -> bool:
        return not self.frase and ("*" in self.text or "?" in self.text) and bool(re.search(_DE_PARAULA, self.text))


@dataclass(eq=False)
class Etiqueta:
    nom: str  # sense `#`; buit o `*`: qualsevol etiqueta


@dataclass(eq=False)
class Camp:
    clau: str
    op: str
    valor: str  # buit amb `:`: que la clau hi sigui (i no buida)
    frase: bool = False


@dataclass(eq=False)
class No:
    fill: object


@dataclass(eq=False)
class I:
    fills: list


@dataclass(eq=False)
class O:
    fills: list


# ---------------------------------------------------------------- detectar i analitzar


def _camp(tros: str) -> re.Match | None:
    """El tros és un camp (`clau:valor`, `clau>=valor`…)? Un `http://…` no ho és."""
    m = _RE_CAMP.fullmatch(tros)
    if m is None or (m.group("op") == ":" and m.group("valor").startswith("/")):
        return None
    return m


def es_consulta(text: str) -> bool:
    """Si el text de la cerca és una consulta i no un text per cercar tal com és.

    Ho és amb `AND`, `OR` o `NOT` en majúscules com a paraula, un camp amb valor
    (`estat:esborrany`, `data>=1657`, `estat:*`, `lloc:"Sant Joan"`), un camp o una etiqueta
    negats (`-estat:`, `-tag:nom`), una paraula negada darrere d'una altra condició
    (`Delft -Amsterdam`), més d'una condició si una és una etiqueta (`tag:a tag:b`)
    o un comodí enganxat a una paraula (`cas*`, `*ment`, `c?sa`; un `?` al final, com a
    `què?`, no compta). Una consulta `tag:nom` sola és la de sempre (§16), no cal que ho
    sigui. El que és entre cometes no compta."""
    if _RE_CAMP_FRASE.search(text):  # lloc:"Sant Joan"
        return True
    # Una frase és una condició més (`"una frase" -res`), però el que hi ha dins no compta.
    trossos = re.sub(r'"[^"]*"?|«[^»]*»?|“[^”]*”?', " \0 ", text).split()
    for n, tros in enumerate(trossos):
        tros = tros.strip("()")
        if tros in OPERADORS:
            return True
        if n and len(tros) > 1 and tros[0] == "-" and tros[1].isalpha():
            return True  # `Delft -Amsterdam` (un `-ment` sol es cerca tal com és)
        negat = tros.startswith("-")
        m = _camp(tros.lstrip("-"))
        if m is not None:
            if m.group("clau").casefold() == "tag":
                if len(trossos) > 1 or negat:  # `tag:a tag:b`, `-tag:a`: més d'una condició
                    return True
            elif m.group("valor") or negat:
                return True
        if _RE_COMODI.search(tros):
            return True
    return False


@dataclass
class _Token:
    tipus: str  # "op", "(", ")", "-", "terme"
    valor: object = None


def _llegeix_frase(text: str, i: int) -> tuple[str, int]:
    """La frase que comença a `text[i]` (unes cometes) i on acaba. Sense tancar, fins al final."""
    tanca = _OBRE[text[i]]
    fi = text.find(tanca, i + 1)
    if fi < 0:
        return text[i + 1:], len(text)
    return text[i + 1:fi], fi + 1


def _tokens(text: str) -> list[_Token]:
    tokens: list[_Token] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if c in "()":
            tokens.append(_Token(c))
            i += 1
            continue
        if c in _OBRE:
            frase, i = _llegeix_frase(text, i)
            tokens.append(_Token("terme", Terme(frase, frase=True)))
            continue
        if c == "-" and i + 1 < n and not text[i + 1].isspace() and text[i + 1] != ")":
            tokens.append(_Token("-"))
            i += 1
            continue
        j = i
        while j < n and not text[j].isspace() and text[j] not in "()" and text[j] not in _OBRE:
            j += 1
        tros = text[i:j]
        i = j
        if tros in OPERADORS:
            tokens.append(_Token("op", tros))
            continue
        m = _camp(tros)
        if m is None:
            tokens.append(_Token("terme", Terme(tros)))
            continue
        clau, op, valor = m.group("clau"), m.group("op"), m.group("valor")
        frase = False
        if not valor and i < n and text[i] in _OBRE:  # lloc:"Sant Joan"
            valor, i = _llegeix_frase(text, i)
            frase = True
        if clau.casefold() == "tag" and op == ":":
            tokens.append(_Token("terme", Etiqueta(valor.strip().lstrip("#").strip())))
        else:
            tokens.append(_Token("terme", Camp(clau, op, valor, frase)))
    return tokens


class _Analitzador:
    """Descens recursiu. De més a menys lligat: `NOT` (i `-`), `AND` (també sense escriure'l,
    entre dues condicions seguides) i `OR`."""

    def __init__(self, tokens: list[_Token]):
        self.tokens = tokens
        self.i = 0

    def _mira(self) -> _Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def _pren(self) -> _Token:
        t = self.tokens[self.i]
        self.i += 1
        return t

    def tot(self):
        if not self.tokens:
            raise ErrorConsulta(_("La consulta és buida."))
        node = self._o()
        t = self._mira()
        if t is not None:
            raise ErrorConsulta(_("Sobra un parèntesi de tancament.") if t.tipus == ")"
                                else _("No s'entén «{}».").format(t.valor))
        return node

    def _o(self, despres_de: str | None = None):
        fills = [self._i(despres_de)]
        while (t := self._mira()) is not None and t.tipus == "op" and t.valor == OR:
            self._pren()
            fills.append(self._i(despres_de=OR))
        return fills[0] if len(fills) == 1 else O(fills)

    def _i(self, despres_de: str | None = None):
        fills = [self._u(despres_de)]
        while (t := self._mira()) is not None:
            if t.tipus == "op" and t.valor == AND:
                self._pren()
                fills.append(self._u(AND))
            elif t.tipus in ("terme", "(", "-") or (t.tipus == "op" and t.valor == NOT):
                fills.append(self._u())
            else:
                break
        return fills[0] if len(fills) == 1 else I(fills)

    def _u(self, despres_de: str | None = None):
        t = self._mira()
        if t is None or t.tipus == ")" or (t.tipus == "op" and t.valor in (AND, OR)):
            if t is not None and t.tipus == ")" and despres_de == "(":
                raise ErrorConsulta(_("Hi ha uns parèntesis buits."))
            if despres_de == "(":
                raise ErrorConsulta(_("Falta un parèntesi de tancament.") if t is None
                                    else _("Falta què cercar abans de {}.").format(t.valor))
            if despres_de is not None:
                raise ErrorConsulta(_("Falta què cercar després de {}.").format(despres_de))
            if t is not None and t.tipus == ")":
                raise ErrorConsulta(_("Sobra un parèntesi de tancament."))
            raise ErrorConsulta(_("Falta què cercar abans de {}.").format(t.valor))
        if t.tipus == "op" and t.valor == NOT or t.tipus == "-":
            self._pren()
            return No(self._u(NOT))
        if t.tipus == "(":
            self._pren()
            node = self._o("(")
            t = self._mira()
            if t is None or t.tipus != ")":
                raise ErrorConsulta(_("Falta un parèntesi de tancament."))
            self._pren()
            return node
        self._pren()
        return t.valor


def analitza(text: str):
    """L'arbre de la consulta. `ErrorConsulta` si no s'entén."""
    text = re.sub(r"[‘’]", "'", text)
    return _Analitzador(_tokens(text)).tot()


def fulles(node, positives: bool = True) -> list:
    """Les condicions (termes, etiquetes, camps) de l'arbre. Amb `positives`, només les que
    no són dins d'un `NOT`: les que es mostren com a coincidències."""
    if isinstance(node, No):
        return [] if positives else fulles(node.fill, positives)
    if isinstance(node, (I, O)):
        return [f for fill in node.fills for f in fulles(fill, positives)]
    return [node]


# ---------------------------------------------------------------- valors dels camps


def _numero(text: str) -> float | None:
    """Un número amb coma o punt decimal (`3`, `2,5`, `2.5`). Sense separador de milers."""
    t = text.strip()
    if not _RE_NUMERO.fullmatch(t):
        return None
    return float(t.replace(",", "."))


def _glob(patro: str) -> re.Pattern:
    """Un valor amb comodins, sencer: `*` és qualsevol cosa i `?`, un caràcter."""
    return re.compile("".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in patro), re.S)


def _compara(element: str, op: str, valor: str, frase: bool, opcions: Opcions) -> bool:
    """Si un valor del camp (`element`) compleix la condició `op valor`."""
    if op == ":":
        if not frase and ("*" in valor or "?" in valor):
            return bool(_glob(plega(valor, opcions)[0]).fullmatch(plega(element.strip(), opcions)[0]))
        return bool(Cercador(element, opcions).troba(valor))
    if op in ("=", "<>"):
        if not frase and ("*" in valor or "?" in valor):
            igual = bool(_glob(plega(valor, opcions)[0]).fullmatch(plega(element.strip(), opcions)[0]))
        else:
            a, b = _numero(element), _numero(valor)
            if a is not None and b is not None:
                igual = a == b
            elif (x := interval(element.strip())) is not None and (y := interval(valor.strip())) is not None:
                igual = y[0] <= x[0] and x[1] <= y[1]  # data=1657: qualsevol dia de 1657
            else:
                igual = plega(element.strip(), opcions)[0] == plega(valor.strip(), opcions)[0]
        return igual if op == "=" else not igual
    # >, <, >=, <=: números, dates o, si el valor no és cap de les dues coses, text.
    a, b = _numero(element), _numero(valor)
    if a is not None and b is not None:
        return {">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[op]
    y = interval(valor.strip())
    if y is not None:
        x = interval(element.strip())
        if x is None:
            return False
        # Només si és segur: `data>1657` vol dir després de tot l'any 1657.
        return {">": x[0] > y[1], "<": x[1] < y[0], ">=": x[0] >= y[0], "<=": x[1] <= y[1]}[op]
    if b is not None:
        return False  # un número contra un text que no ho és
    p, q = plega(element.strip(), opcions)[0], plega(valor.strip(), opcions)[0]
    return {">": p > q, "<": p < q, ">=": p >= q, "<=": p <= q}[op]


def _elements(valor) -> list[str]:
    """Els valors d'una clau per comparar: els de la llista o, si és un text, el text sencer
    i, si té comes, cada tros (`personatges: Anna, Pere`)."""
    if valor is None:
        return []
    if isinstance(valor, list):
        return [str(v) for v in valor if str(v).strip()]
    valor = str(valor)
    if not valor.strip():
        return []
    trossos = [p.strip() for p in valor.split(",") if p.strip()]
    return [valor] + (trossos if len(trossos) > 1 else [])


# ---------------------------------------------------------------- avaluar


@dataclass
class _Document:
    """Un document mentre s'hi avalua una consulta: el que se'n calcula es fa una sola vegada."""
    clau: object
    text: str
    opcions: Opcions
    cercador: Callable[[], Cercador]
    etiquetes: Callable[[], list]
    _capcalera: object = None
    _rangs: dict = field(default_factory=dict)

    def capcalera(self):
        if self._capcalera is None:
            self._capcalera = Document.de_text(self.text).capcalera
        return self._capcalera


def _rangs_terme(t: Terme, doc: _Document) -> list[tuple[int, int]]:
    cercador = doc.cercador()
    if not t.comodi:
        return cercador.troba(t.text)
    q = plega(t.text, doc.opcions)[0]
    patro = "".join(f"{_DE_PARAULA}*" if c == "*" else _DE_PARAULA if c == "?" else re.escape(c) for c in q)
    return cercador.troba_patro(re.compile(rf"(?<!{_DE_PARAULA}){patro}(?!{_DE_PARAULA})"))


def _rangs_camp(c: Camp, doc: _Document) -> list[tuple[int, int]]:
    cap = doc.capcalera()
    if not cap.existeix:
        return []
    k = c.clau.casefold()
    for nom in cap.claus():
        if nom.casefold() != k:
            continue
        elements = _elements(cap.get(nom))
        if not elements:
            continue
        if c.op == ":" and (not c.valor or (c.valor == "*" and not c.frase)):
            compleix = True  # que hi sigui
        elif c.op == "<>":
            compleix = all(_compara(e, "<>", c.valor, c.frase, doc.opcions) for e in elements)
        else:
            compleix = any(_compara(e, c.op, c.valor, c.frase, doc.opcions) for e in elements)
        if not compleix:
            continue
        # Es marca el valor a la línia de la clau (o la clau, si el valor va a les línies de sota).
        e = cap.entrada(nom)
        inici = sum(len(l) for l in cap.linies[:e.inici])
        linia = cap.linies[e.inici].rstrip("\r\n")
        a, b = inici + len(e.prefix), inici + len(linia.rstrip())
        while a < b and doc.text[a] in " \t":
            a += 1
        if a >= b:
            a, b = inici, inici + len(e.prefix.rstrip(":"))
        return [(a, max(b, a + 1))]
    return []


def _rangs_fulla(fulla, doc: _Document) -> list[tuple[int, int]]:
    desat = doc._rangs.get(id(fulla))
    if desat is not None:
        return desat
    if isinstance(fulla, Terme):
        rangs = _rangs_terme(fulla, doc)
    elif isinstance(fulla, Etiqueta):
        nom = fulla.nom
        rangs = sorted((e.inici, e.fi) for e in doc.etiquetes()
                       if not nom or nom == "*" or et.coincideix(e.nom, nom))
    else:
        rangs = _rangs_camp(fulla, doc)
    doc._rangs[id(fulla)] = rangs
    return rangs


def _compleix(node, doc: _Document) -> bool:
    if isinstance(node, No):
        return not _compleix(node.fill, doc)
    if isinstance(node, I):
        return all(_compleix(f, doc) for f in node.fills)
    if isinstance(node, O):
        return any(_compleix(f, doc) for f in node.fills)
    return bool(_rangs_fulla(node, doc))


def avalua(arbre, clau: object, text: str, opcions: Opcions = Opcions(),
           cercador: Callable[[], Cercador] | None = None,
           etiquetes: Callable[[], list] | None = None) -> list[tuple[int, int]] | None:
    """None si el document no encaixa amb la consulta; si hi encaixa, on són les condicions
    que s'hi compleixen (fora de `NOT`), en ordre i sense encavalcar-se. Pot ser una llista
    buida: `NOT Delft` encaixa amb un document sense «Delft» i no hi marca res.

    `cercador` i `etiquetes` deixen fer servir el que ja es té preparat (`CercaProjecte`)."""
    if cercador is None:
        preparat: list[Cercador] = []

        def cercador() -> Cercador:
            if not preparat:
                preparat.append(Cercador(text, opcions))
            return preparat[0]
    doc = _Document(clau, text, opcions, cercador, etiquetes or (lambda: et.troba(text)))
    if not _compleix(arbre, doc):
        return None
    # Si dues comencen al mateix lloc, la més llarga (`caf*` i `cafè` a «cafeteria»).
    rangs = sorted({r for f in fulles(arbre) for r in _rangs_fulla(f, doc)}, key=lambda r: (r[0], -r[1]))
    resultat: list[tuple[int, int]] = []
    for a, b in rangs:
        if resultat and a < resultat[-1][1]:
            continue
        resultat.append((a, b))
    return resultat
