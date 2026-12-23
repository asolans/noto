"""Consultes de la cerca a tot el projecte i al vault (`01 - Format.md`, §16 bis).

Una cerca normal busca el text tal com s'escriu (`cerca.py`). Una **consulta** combina
condicions, com les bases de dades documentals d'abans (askSam): paraules i frases, `AND`,
`OR`, `NOT` i parèntesis, comodins (`*`, `?`), proximitat (`NEAR`, `NEAR/5`, `NEAR/S`, `NEAR/P`), etiquetes
(`tag:nom`) i camps de la capçalera YAML, amb comparacions de números i de dates
(`data>=1657`, `pagines<100`).

La unitat és el document: una consulta diu quins documents hi encaixen i, de cadascun, on
són les condicions que s'hi compleixen (per mostrar-les i anar-hi). Al manuscrit, la unitat
pot ser l'escena (`unitats`, `avalua_unitats`), amb els camps propis i els heretats del capítol. Les regles de comparació
del text són les de la cerca normal (majúscules, accents, tipografia, paraula sencera).

Perquè una cerca de sempre no canviï de sentit, només és una consulta si ho sembla
(`es_consulta`): amb un operador en majúscules, un camp amb valor (`estat:esborrany`) o un
comodí enganxat a una paraula (`cas*`, `c?sa`). Sense Qt.
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from typing import Callable

from . import etiquetes as et
from .capcalera import parteix_enllacos
from .cerca import Cercador, Opcions, plega
from .cronologia import interval
from .document import Document
from .escenes import analitza as analitza_escenes
from ..i18n import _

AND, OR, NOT = "AND", "OR", "NOT"
OPERADORS = (AND, OR, NOT)
# Proximitat: `NEAR` (a 10 paraules com a molt), `NEAR/5`, `NEAR/S` (la mateixa frase) i
# `NEAR/P` (el mateix paràgraf).
NEAR = "NEAR"
DISTANCIA = 10
PARAULES, FRASE, PARAGRAF = "paraules", "frase", "paragraf"
_RE_NEAR = re.compile(r"NEAR(?:/(?P<arg>\d+|S|P))?")
# Abreviatures que no acaben una frase (sense el punt, en minúscules).
ABREVIATURES = frozenset("""sr sra srta sres dr dra drs st sta sant mn mossèn núm num pàg pag p pp vol
    cap ed eds fig cf vg vegeu op cit ibid aprox av pl tel prof mr mrs ms n s c""".split())
# Les comparacions d'un camp, les de dos caràcters primer.
COMPARACIONS = (">=", "<=", "<>", ":", "=", ">", "<")

# Les cometes que tanquen una frase. La tipografia automàtica pot haver posat les angulars.
_OBRE = {'"': '"', "«": "»", "“": "”"}
_DE_PARAULA = r"[\w·̀-ͯ]"
_RE_CAMP = re.compile(r"(?P<clau>[^\W\d][\w\-]*)(?P<op>>=|<=|<>|:|=|>|<)(?P<valor>.*)", re.S)
_RE_COMODI = re.compile(rf"\*(?={_DE_PARAULA})|(?<={_DE_PARAULA})\*|(?<={_DE_PARAULA})\?(?={_DE_PARAULA})")
_RE_CAMP_FRASE = re.compile(r"(?:^|[\s(-])[^\W\d][\w\-]*(?:>=|<=|<>|:|=|>|<)[\"«“]")
_RE_NUMERO = re.compile(r"[+-]?\d+(?:[.,]\d+)?")
_RE_DIFUSA = re.compile(rf"(?P<paraula>.*{_DE_PARAULA}.*)~(?P<n>\d+)?")
PER_LLARGADA = -1  # `paraula~`: la tolerància la dona la llargada
MAXIM_DIFUSA = 3


class ErrorConsulta(ValueError):
    """La consulta no s'entén: el missatge diu per què."""


# ---------------------------------------------------------------- l'arbre de la consulta


@dataclass(eq=False)
class Terme:
    """Una paraula o una frase (entre cometes, literal: sense comodins). Amb `difusa` (la
    paraula acaba amb `~` o `~n`), les paraules que s'hi assemblen: fins a `difusa` canvis, o,
    si és `PER_LLARGADA`, segons la llargada (`tolerancia`)."""
    text: str
    frase: bool = False
    difusa: int | None = None
    _cau: dict = field(default_factory=dict, repr=False)  # paraula plegada -> si s'hi assembla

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
class Prop:
    """Dues condicions a prop: a `n` paraules com a molt, a la mateixa frase o al mateix paràgraf."""
    esq: object
    dre: object
    mode: str  # PARAULES, FRASE o PARAGRAF
    n: int = DISTANCIA
    nom: str = NEAR  # com s'ha escrit, per als missatges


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
    `què?`, no compta) o una paraula aproximada (`Vermer~`, `Vermer~2`). `NEAR`, `NEAR/5`, `NEAR/S` i `NEAR/P` també són operadors. Una consulta `tag:nom` sola és la de sempre (§16), no cal que ho
    sigui. El que és entre cometes no compta."""
    if _RE_CAMP_FRASE.search(text):  # lloc:"Sant Joan"
        return True
    # Una frase és una condició més (`"una frase" -res`), però el que hi ha dins no compta.
    trossos = re.sub(r'"[^"]*"?|«[^»]*»?|“[^”]*”?', " \0 ", text).split()
    for n, tros in enumerate(trossos):
        tros = tros.strip("()")
        if tros in OPERADORS or _RE_NEAR.fullmatch(tros):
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
        if _RE_COMODI.search(tros) or _RE_DIFUSA.fullmatch(tros):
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
            if i < n and text[i] == "~":
                raise ErrorConsulta(_("La cerca aproximada (~) és per a paraules soltes, no per a frases: "
                                      "«{}»").format(frase))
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
        if tros.startswith(NEAR + "/") or tros == NEAR:
            m = _RE_NEAR.fullmatch(tros)
            if m is None:
                raise ErrorConsulta(_("No s'entén «{}»: ha de ser NEAR, NEAR/5 (paraules), NEAR/S (frase) "
                                      "o NEAR/P (paràgraf).").format(tros))
            arg = m.group("arg")
            if arg is None or arg.isdigit():
                tokens.append(_Token("prop", Prop(None, None, PARAULES, int(arg) if arg else DISTANCIA, tros)))
            else:
                tokens.append(_Token("prop", Prop(None, None, FRASE if arg == "S" else PARAGRAF, 0, tros)))
            continue
        m = _camp(tros)
        if m is None:
            tokens.append(_Token("terme", _terme(tros)))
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


def _terme(tros: str) -> Terme:
    """Una paraula, amb comodins o aproximada (`paraula~`, `paraula~2`)."""
    d = _RE_DIFUSA.fullmatch(tros)
    if d is None:
        return Terme(tros)
    paraula, n = d.group("paraula"), d.group("n")
    if "*" in paraula or "?" in paraula:
        raise ErrorConsulta(_("Una paraula aproximada (~) no pot tenir comodins: «{}»").format(tros))
    if not _RE_PARAULA_SOLA.fullmatch(paraula):
        raise ErrorConsulta(_("La cerca aproximada (~) és per a paraules soltes: «{}»").format(tros))
    if n is not None and int(n) > MAXIM_DIFUSA:
        raise ErrorConsulta(_("Com a molt, {} canvis: «{}»").format(MAXIM_DIFUSA, tros))
    return Terme(paraula, difusa=int(n) if n is not None else PER_LLARGADA)


def tolerancia(paraula: str) -> int:
    """Els canvis que admet `paraula~`: cap fins a 3 lletres, 1 fins a 6 i 2 a partir de 7."""
    n = len(paraula)
    return 0 if n <= 3 else 1 if n <= 6 else 2


def distancia(a: str, b: str, maxim: int) -> int:
    """La distància d'edició entre dues paraules (inserir, treure, canviar o girar dues lletres
    del costat), o `maxim + 1` si és més gran que `maxim` (s'atura abans)."""
    if abs(len(a) - len(b)) > maxim:
        return maxim + 1
    if a == b:
        return 0
    anterior = None
    fila = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        nova = [i] + [0] * len(b)
        minim = i
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            v = min(fila[j] + 1, nova[j - 1] + 1, fila[j - 1] + cost)
            if i > 1 and j > 1 and anterior is not None and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                v = min(v, anterior[j - 2] + 1)
            nova[j] = v
            minim = min(minim, v)
        if minim > maxim:
            return maxim + 1
        anterior, fila = fila, nova
    return fila[-1] if fila[-1] <= maxim else maxim + 1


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
        fills = [self._p(despres_de)]
        while (t := self._mira()) is not None:
            if t.tipus == "op" and t.valor == AND:
                self._pren()
                fills.append(self._p(AND))
            elif t.tipus in ("terme", "(", "-") or (t.tipus == "op" and t.valor == NOT):
                fills.append(self._p())
            else:
                break
        return fills[0] if len(fills) == 1 else I(fills)

    def _p(self, despres_de: str | None = None):
        """`NEAR`: lliga més que `AND` i menys que `NOT`, d'esquerra a dreta."""
        node = self._u(despres_de)
        while (t := self._mira()) is not None and t.tipus == "prop":
            self._pren()
            op = t.valor
            dre = self._u(op.nom)
            for costat in (node, dre):
                if not _de_text(costat):
                    raise ErrorConsulta(_("{} només pot anar entre paraules, frases, etiquetes o grups "
                                          "fets amb OR.").format(op.nom))
            node = Prop(node, dre, op.mode, op.n, op.nom)
        return node

    def _u(self, despres_de: str | None = None):
        t = self._mira()
        if t is None or t.tipus in (")", "prop") or (t.tipus == "op" and t.valor in (AND, OR)):
            if t is not None and t.tipus == ")" and despres_de == "(":
                raise ErrorConsulta(_("Hi ha uns parèntesis buits."))
            if despres_de == "(":
                raise ErrorConsulta(_("Falta un parèntesi de tancament.") if t is None
                                    else _("Falta què cercar abans de {}.").format(
                                        t.valor.nom if t.tipus == "prop" else t.valor))
            if despres_de is not None:
                raise ErrorConsulta(_("Falta què cercar després de {}.").format(despres_de))
            if t is not None and t.tipus == ")":
                raise ErrorConsulta(_("Sobra un parèntesi de tancament."))
            raise ErrorConsulta(_("Falta què cercar abans de {}.").format(
                t.valor.nom if t.tipus == "prop" else t.valor))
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
    no són dins d'un `NOT`."""
    if isinstance(node, No):
        return [] if positives else fulles(node.fill, positives)
    if isinstance(node, (I, O)):
        return [f for fill in node.fills for f in fulles(fill, positives)]
    if isinstance(node, Prop):
        return fulles(node.esq, positives) + fulles(node.dre, positives)
    return [node]


def _de_text(node) -> bool:
    """Si té posicions al text, i per tant pot anar a banda i banda d'un `NEAR`: una paraula,
    una frase, una etiqueta, un altre `NEAR` o un grup d'aquestes fet amb `OR`."""
    if isinstance(node, (Terme, Etiqueta, Prop)):
        return True
    return isinstance(node, O) and all(_de_text(f) for f in node.fills)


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


_RE_ENLLAC = re.compile(r"\[\[([^\[\]|#^]+)(?:[#^][^\[\]|]*)?(?:\|[^\[\]]*)?\]\]")


def sense_enllac(valor: str) -> str:
    """El valor d'un camp que és un enllaç d'Obsidian, sense els claudàtors: `[[Breda]]`,
    `[[Breda|text]]` i `[[Breda#secció]]` són `Breda`. Un altre valor, tal com és."""
    m = _RE_ENLLAC.fullmatch(valor.strip())
    return m.group(1).strip() if m else valor


def plega_clau(clau: str) -> str:
    """Una clau de la capçalera per comparar-la: sense majúscules ni accents (`Capítol` i
    `capitol` són la mateixa), siguin quines siguin les opcions de la cerca."""
    return plega(clau.strip(), Opcions())[0]


def _compara(element: str, op: str, valor: str, frase: bool, opcions: Opcions) -> bool:
    """Si un valor del camp (`element`) compleix la condició `op valor`."""
    if op == ":":
        if not frase and ("*" in valor or "?" in valor):
            return bool(_glob(plega(valor, opcions)[0]).fullmatch(plega(element.strip(), opcions)[0]))
        return bool(Cercador(element, opcions).troba(valor))
    # Un enllaç (`"[[Breda]]"`) val pel nom de la nota, als dos costats.
    element, valor = sense_enllac(element), sense_enllac(valor)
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


LLISTES_AMB_COMES = ("personatges", "tags", "tag", "etiquetes")


def trossos(valor, clau: str = "") -> list[str]:
    """Els valors que porta un camp: els de la llista o, d'un text, cada tros separat per `;`
    (`autor: Martínez, José; Mesalles, Olga`). Sense `;`, el text és un sol valor (`Israel,
    Jonathan I`), llevat dels camps que Fàbula escriu separats per comes (`LLISTES_AMB_COMES`)."""
    if valor is None:
        return []
    if isinstance(valor, list):
        return [str(v).strip() for v in valor if str(v).strip()]
    valor = str(valor)
    enllacos = parteix_enllacos(valor)
    if enllacos is not None:
        return enllacos  # `[[Nassau, Maurits van]]` és un sol valor
    if ";" in valor:
        separador = ";"
    elif clau.strip().casefold() in LLISTES_AMB_COMES:
        separador = ","
    else:
        return [valor.strip()] if valor.strip() else []
    return [p.strip() for p in valor.split(separador) if p.strip()]


def _elements(valor, clau: str = "") -> list[str]:
    """Els valors d'una clau per comparar: els de la llista o, si és un text, el text sencer
    i, si en porta més d'un (`trossos`), cada tros."""
    if valor is None:
        return []
    if isinstance(valor, list):
        return [str(v) for v in valor if str(v).strip()]
    valor = str(valor)
    if not valor.strip():
        return []
    parts = trossos(valor, clau)
    return [valor] + (parts if len(parts) > 1 else [])


# ---------------------------------------------------------------- unitats i camps


@dataclass
class CampValor:
    """Un camp d'una unitat: la clau, el valor (un text o una llista) i on es marca."""
    clau: str
    valor: object
    rang: tuple[int, int]


@dataclass
class Unitat:
    """Un tros del document que s'avalua tot sol: una escena, o el capítol sencer si no en té."""
    titol: str | None  # el de l'escena; None, el document sencer
    inici: int  # posicions al text sencer
    fi: int
    camps: list[CampValor]
    marca: tuple[int, int] | None = None  # on es marca si hi encaixa sense res marcat (el `###`)


def camps_de_capcalera(text: str) -> list[CampValor]:
    """Els camps de la capçalera YAML, amb el valor marcat a la línia de la clau (o la clau, si
    el valor va a les línies de sota)."""
    cap = Document.de_text(text).capcalera
    if not cap.existeix:
        return []
    resultat = []
    inici = 0
    inicis = []
    for l in cap.linies:
        inicis.append(inici)
        inici += len(l)
    for nom in cap.claus():
        e = cap.entrada(nom)
        ini = inicis[e.inici]
        linia = cap.linies[e.inici].rstrip("\r\n")
        a, b = ini + len(e.prefix), ini + len(linia.rstrip())
        while a < b and text[a] in " \t":
            a += 1
        if a >= b:
            a, b = ini, ini + len(e.prefix.rstrip(":"))
        resultat.append(CampValor(nom, cap.get(nom), (a, max(b, a + 1))))
    return resultat


def unitats(text: str) -> list[Unitat]:
    """Les escenes del capítol com a unitats (`01 - Format.md`, §5), cadascuna amb els seus
    camps i, els que no diu, els del capítol (herència). El preàmbul d'un capítol amb escenes
    no és de cap unitat, com a les estadístiques (§18 bis). Sense escenes, el capítol sencer."""
    del_capitol = camps_de_capcalera(text)
    document = Document.de_text(text)
    desp = document.desplacament
    escenes = analitza_escenes(document.cos).escenes
    if not escenes:
        return [Unitat(None, 0, len(text), del_capitol)]
    resultat = []
    for e in escenes:
        propis: list[CampValor] = []
        if e.metadades:
            a = desp + e.meta_inici
            b = desp + e.meta_fi
            while b > a and text[b - 1] in "\r\n":
                b -= 1
            propis = [CampValor(k, v, (a, b)) for k, v in e.metadades.items()]
        claus = {plega_clau(c.clau) for c in propis}
        camps = propis + [c for c in del_capitol if plega_clau(c.clau) not in claus]
        fi_titol = text.find("\n", desp + e.inici)
        fi_titol = desp + e.fi if fi_titol < 0 else min(fi_titol, desp + e.fi)
        resultat.append(Unitat(e.titol, desp + e.inici, desp + e.fi, camps,
                               (desp + e.inici, max(fi_titol, desp + e.inici + 1))))
    return resultat


# ---------------------------------------------------------------- proximitat

_RE_PARAULA = re.compile(rf"{_DE_PARAULA}+")
_RE_PARAULA_SOLA = re.compile(rf"{_DE_PARAULA}+(?:['’-]{_DE_PARAULA}+)*")
_RE_BLOC = re.compile(r"[ \t]*(?:#{1,6}[ \t]|[-*+][ \t]|\d+[.)][ \t]|>|<!--)")
_RE_TITOL_MD = re.compile(r" {0,3}#{1,6}[ \t]")
_RE_FI_FRASE = re.compile(r"[.!?…]+[»\"”’)\]]*(?=\s|$)")


def limits_paragrafs(text: str) -> list[int]:
    """On comença cada paràgraf: després d'una línia buida, en un títol, un element de
    llista, una cita o un comentari, després d'un títol i on acaba la capçalera."""
    limits = [0]
    pos = 0
    anterior_buida = anterior_titol = False
    desp = Document.de_text(text).desplacament
    if desp:
        limits.append(desp)
    for linia in text.splitlines(keepends=True):
        buida = not linia.strip()
        if buida or anterior_buida or anterior_titol or _RE_BLOC.match(linia):
            limits.append(pos)
        anterior_buida, anterior_titol = buida, bool(_RE_TITOL_MD.match(linia))
        pos += len(linia)
    return sorted(set(limits))


def limits_frases(text: str) -> list[int]:
    """On comença cada frase: els paràgrafs i després d'un punt, un interrogant, una
    exclamació o uns punts suspensius (amb les cometes o el parèntesi que els tanquen), si
    el que hi ha davant del punt no és una abreviatura (`Sr.`, `pàg.`) ni una inicial (`J.`)."""
    limits = set(limits_paragrafs(text))
    for m in _RE_FI_FRASE.finditer(text):
        if text[m.start()] == "." and m.group().startswith(".") and not m.group().startswith(".."):
            abans = re.search(rf"({_DE_PARAULA}+)$", text[max(0, m.start() - 20):m.start()])
            if abans is not None:
                mot = abans.group(1)
                if mot.casefold() in ABREVIATURES or (len(mot) == 1 and mot.isupper()):
                    continue
        limits.add(m.end())
    return sorted(limits)


def _a_prop(esq: list[tuple[int, int]], dre: list[tuple[int, int]], mode: str, n: int,
            txt: "_Text") -> list[tuple[int, int]]:
    """Els rangs de banda i banda que en tenen un de l'altra a prop (sense encavalcar-se)."""
    if not esq or not dre:
        return []
    trobats: set[tuple[int, int]] = set()
    if mode == PARAULES:
        mots = txt.paraules()

        def w(p: int) -> int:  # quantes paraules comencen abans de `p`
            return bisect_left(mots, p)
        per_inici = sorted(dre)
        inicis = [a for a, _b in per_inici]
        w_inicis = [w(a) for a in inicis]
        per_fi = sorted(dre, key=lambda r: r[1])
        fins = [b for _a, b in per_fi]
        w_fins = [w(b) for b in fins]
        for x in esq:
            # Les de després: comencen on acaba `x` o més enllà, amb `n` paraules entremig com a molt.
            i0 = bisect_left(inicis, x[1])
            i1 = bisect_right(w_inicis, w(x[1]) + n, lo=i0)
            # Les d'abans: acaben on comença `x` o abans.
            j1 = bisect_right(fins, x[0])
            j0 = bisect_left(w_fins, w(x[0]) - n, hi=j1)
            if i1 > i0 or j1 > j0:
                trobats.add(x)
                trobats.update(per_inici[i0:i1])
                trobats.update(per_fi[j0:j1])
        return sorted(trobats)
    limits = txt.limits(mode)

    def tros(r: tuple[int, int]) -> int:
        return bisect_right(limits, r[0])
    grups: dict[int, tuple[list, list]] = {}
    for r in esq:
        grups.setdefault(tros(r), ([], []))[0].append(r)
    for r in dre:
        grups.setdefault(tros(r), ([], []))[1].append(r)
    for e, d in grups.values():
        if e and d and any(x[1] <= y[0] or y[1] <= x[0] for x in e for y in d):
            trobats.update(e)
            trobats.update(d)
    return sorted(trobats)


# ---------------------------------------------------------------- avaluar


class _Text:
    """El text d'un document mentre s'hi avalua una consulta, a totes les seves unitats: el que
    se'n calcula es fa una sola vegada."""

    def __init__(self, text: str, opcions: Opcions, cercador: Callable[[], Cercador] | None,
                 etiquetes: Callable[[], list] | None):
        self.text = text
        self.opcions = opcions
        self._cercador_fn = cercador
        self._etiquetes_fn = etiquetes
        self._cercador: Cercador | None = None
        self._etiquetes: list | None = None
        self._paraules: list[int] | None = None
        self._limits: dict[str, list[int]] = {}
        self._desplacament: int | None = None
        self.rangs: dict[int, list[tuple[int, int]]] = {}  # de cada fulla, a tot el text

    def cercador(self) -> Cercador:
        if self._cercador is None:
            self._cercador = self._cercador_fn() if self._cercador_fn else Cercador(self.text, self.opcions)
        return self._cercador

    def etiquetes(self) -> list:
        if self._etiquetes is None:
            self._etiquetes = self._etiquetes_fn() if self._etiquetes_fn else et.troba(self.text)
        return self._etiquetes

    def paraules(self) -> list[int]:
        if self._paraules is None:
            self._paraules = [m.start() for m in _RE_PARAULA.finditer(self.text)]
        return self._paraules

    def limits(self, mode: str) -> list[int]:
        if mode not in self._limits:
            self._limits[mode] = limits_frases(self.text) if mode == FRASE else limits_paragrafs(self.text)
        return self._limits[mode]

    @property
    def desplacament(self) -> int:
        if self._desplacament is None:
            self._desplacament = Document.de_text(self.text).desplacament
        return self._desplacament


@dataclass
class _Avaluacio:
    """Una unitat (o el document sencer) on s'avalua la consulta."""
    txt: _Text
    tros: tuple[int, int] | None  # None: tot el text
    camps: Callable[[], list[CampValor]]
    _camps: list[CampValor] | None = None
    _rangs: dict = field(default_factory=dict)

    def llista_camps(self) -> list[CampValor]:
        if self._camps is None:
            self._camps = self.camps()
        return self._camps

    def dins(self, rangs: list[tuple[int, int]], capcalera: bool = False) -> list[tuple[int, int]]:
        """Els rangs de dins de la unitat (amb `capcalera`, també els de la capçalera, que
        s'hereta: les etiquetes de `tags:`)."""
        if self.tros is None:
            return rangs
        a, b = self.tros
        desp = self.txt.desplacament if capcalera else -1
        return [r for r in rangs if (a <= r[0] and r[1] <= b) or r[1] <= desp]


def _rangs_terme(t: Terme, txt: _Text) -> list[tuple[int, int]]:
    cercador = txt.cercador()
    if t.difusa is not None:
        return _rangs_difusa(t, cercador)
    if not t.comodi:
        return cercador.troba(t.text)
    q = plega(t.text, txt.opcions)[0]
    patro = "".join(f"{_DE_PARAULA}*" if c == "*" else _DE_PARAULA if c == "?" else re.escape(c) for c in q)
    return cercador.troba_patro(re.compile(rf"(?<!{_DE_PARAULA}){patro}(?!{_DE_PARAULA})"))


def _rangs_difusa(t: Terme, cercador: Cercador) -> list[tuple[int, int]]:
    """Les paraules del text que s'assemblen a la de `t` (plegades amb les opcions). El que
    se'n decideix de cada paraula es recorda al terme, per a tots els documents de la cerca.
    Es miren les paraules diferents del text i només es busquen les que s'hi assemblen."""
    q = plega(t.text, cercador.opcions)[0]
    maxim = tolerancia(q) if t.difusa == PER_LLARGADA else t.difusa
    cau = t._cau
    semblants = []
    for paraula in cercador.paraules(_RE_PARAULA):
        s = cau.get(paraula)
        if s is None:
            s = cau[paraula] = distancia(q, paraula, maxim) <= maxim
        if s:
            semblants.append(paraula)
    if not semblants:
        return []
    semblants.sort(key=len, reverse=True)
    patro = re.compile(rf"(?<!{_DE_PARAULA})(?:{'|'.join(map(re.escape, semblants))})(?!{_DE_PARAULA})")
    return cercador.troba_patro(patro)


def _rangs_camp(c: Camp, ctx: _Avaluacio) -> list[tuple[int, int]]:
    k = plega_clau(c.clau)
    for cv in ctx.llista_camps():
        if plega_clau(cv.clau) != k:
            continue
        elements = _elements(cv.valor, cv.clau)
        if not elements:
            continue
        if c.op == ":" and (not c.valor or (c.valor == "*" and not c.frase)):
            compleix = True  # que hi sigui
        elif c.op == "<>":
            compleix = all(_compara(e, "<>", c.valor, c.frase, ctx.txt.opcions) for e in elements)
        else:
            compleix = any(_compara(e, c.op, c.valor, c.frase, ctx.txt.opcions) for e in elements)
        return [cv.rang] if compleix else []
    return []


def _rangs(node, ctx: _Avaluacio) -> list[tuple[int, int]]:
    """On es compleix una condició que té posicions (una fulla o un `NEAR`), dins de la unitat."""
    desat = ctx._rangs.get(id(node))
    if desat is not None:
        return desat
    txt = ctx.txt
    if isinstance(node, Terme):
        if id(node) not in txt.rangs:
            txt.rangs[id(node)] = _rangs_terme(node, txt)
        rangs = ctx.dins(txt.rangs[id(node)])
    elif isinstance(node, Etiqueta):
        if id(node) not in txt.rangs:
            nom = node.nom
            txt.rangs[id(node)] = sorted((e.inici, e.fi) for e in txt.etiquetes()
                                         if not nom or nom == "*" or et.coincideix(e.nom, nom))
        rangs = ctx.dins(txt.rangs[id(node)], capcalera=True)
    elif isinstance(node, Camp):
        rangs = _rangs_camp(node, ctx)
    elif isinstance(node, O):
        rangs = sorted({r for f in node.fills for r in _rangs(f, ctx)})
    elif isinstance(node, Prop):
        rangs = _a_prop(_rangs(node.esq, ctx), _rangs(node.dre, ctx), node.mode, node.n, txt)
    else:  # I, No: no tenen posicions pròpies (no poden anar a dins d'un NEAR)
        rangs = []
    ctx._rangs[id(node)] = rangs
    return rangs


def _compleix(node, ctx: _Avaluacio) -> bool:
    if isinstance(node, No):
        return not _compleix(node.fill, ctx)
    if isinstance(node, I):
        return all(_compleix(f, ctx) for f in node.fills)
    if isinstance(node, O):
        return any(_compleix(f, ctx) for f in node.fills)
    return bool(_rangs(node, ctx))


def _marques(node, ctx: _Avaluacio) -> list[tuple[int, int]]:
    """Les condicions que es marquen: les de fora de `NOT` (d'un `NEAR`, només les que són a prop)."""
    if isinstance(node, No):
        return []
    if isinstance(node, I) or (isinstance(node, O) and not _de_text(node)):
        return [r for f in node.fills for r in _marques(f, ctx)]
    return _rangs(node, ctx)


def _sense_encavalcar(rangs) -> list[tuple[int, int]]:
    # Si dues comencen al mateix lloc, la més llarga (`caf*` i `cafè` a «cafeteria»).
    resultat: list[tuple[int, int]] = []
    for a, b in sorted(set(rangs), key=lambda r: (r[0], -r[1])):
        if resultat and a < resultat[-1][1]:
            continue
        resultat.append((a, b))
    return resultat


def _avalua(arbre, txt: _Text, unitat: Unitat | None) -> list[tuple[int, int]] | None:
    if unitat is None:
        ctx = _Avaluacio(txt, None, lambda: camps_de_capcalera(txt.text))
    else:
        ctx = _Avaluacio(txt, (unitat.inici, unitat.fi), lambda: unitat.camps)
    if not _compleix(arbre, ctx):
        return None
    return _sense_encavalcar(_marques(arbre, ctx))


def avalua(arbre, clau: object, text: str, opcions: Opcions = Opcions(),
           cercador: Callable[[], Cercador] | None = None,
           etiquetes: Callable[[], list] | None = None) -> list[tuple[int, int]] | None:
    """None si el document no encaixa amb la consulta; si hi encaixa, on són les condicions
    que s'hi compleixen (fora de `NOT`), en ordre i sense encavalcar-se. Pot ser una llista
    buida: `NOT Delft` encaixa amb un document sense «Delft» i no hi marca res.

    `cercador` i `etiquetes` deixen fer servir el que ja es té preparat (`CercaProjecte`)."""
    return _avalua(arbre, _Text(text, opcions, cercador, etiquetes), None)


def rangs_de_fulles(arbre, text: str, opcions: Opcions = Opcions(),
                    cercador: Callable[[], Cercador] | None = None) -> list[list[tuple[int, int]]]:
    """De cada condició fora de `NOT` (`fulles`), on es compleix a tot el document: per saber
    quina condició ha trobat cada coincidència (la rellevància, `cerca_projecte.rellevancia`)."""
    txt = _Text(text, opcions, cercador, None)
    ctx = _Avaluacio(txt, None, lambda: camps_de_capcalera(text))
    return [_rangs(f, ctx) for f in fulles(arbre)]


def avalua_unitats(arbre, clau: object, text: str, opcions: Opcions = Opcions(),
                   cercador: Callable[[], Cercador] | None = None,
                   etiquetes: Callable[[], list] | None = None) -> list[tuple[Unitat, list[tuple[int, int]]]]:
    """Cada escena (`unitats`) que encaixa amb la consulta, amb on es compleixen les
    condicions dins de l'escena. Una escena que hi encaixa sense res per marcar a dins
    (`NOT carta`, o un camp heretat del capítol) es marca al títol, perquè s'hi pugui anar. Un capítol sense escenes és una sola unitat."""
    txt = _Text(text, opcions, cercador, etiquetes)
    resultat = []
    for u in unitats(text):
        rangs = _avalua(arbre, txt, u)
        if rangs is None:
            continue
        if u.titol is not None:  # el que és fora de l'escena (un camp o una etiqueta del capítol), no
            rangs = [r for r in rangs if u.inici <= r[0] and r[1] <= u.fi]
        if not rangs and u.marca is not None:
            rangs = [u.marca]
        resultat.append((u, rangs))
    return resultat
