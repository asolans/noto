"""Les consultes dels blocs ```` ```tasks ```` (`01 - Format.md`, §34).

Un subconjunt del llenguatge del connector Tasks d'Obsidian, amb la mateixa semàntica
(`src/Query` del seu codi), perquè un bloc doni el mateix als dos programes. Una instrucció per
línia; totes les línies de filtre s'han de complir:

    not done
    (due before next week) OR (priority is high)
    path includes Fonts
    sort by due reverse
    group by filename
    limit 20

El que no s'entén és un `ErrorTasques` que diu quina línia és: una línia ignorada en silenci
faria llegir una llista que no és la que s'ha demanat. Sense Qt; no toca cap fitxer.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import product
from pathlib import PurePosixPath
from typing import Callable, Iterable

from ..i18n import N_, _
from . import tasques as tq
from .tasques import Entrada, Tasca


class ErrorTasques(ValueError):
    """Una consulta que no s'entén. El missatge ja és per a qui la llegeix."""


# El camí d'un document, relatiu al vault o al projecte, amb `/` i l'extensió.
CamiDe = Callable[[object], str]


@dataclass(frozen=True, slots=True)
class _Fila:
    """Una tasca amb el que cal per avaluar-la."""
    entrada: Entrada
    cami: str

    @property
    def tasca(self) -> Tasca:
        return self.entrada.tasca

    @property
    def nom(self) -> str:
        return PurePosixPath(self.cami).name

    @property
    def carpeta(self) -> str:
        """Amb la `/` del final, com Tasks; a l'arrel, `/`."""
        pare = self.cami.rpartition("/")[0]
        return pare + "/"

    @property
    def arrel(self) -> str:
        primera, barra, _resta = self.cami.partition("/")
        return primera + "/" if barra else "/"


Filtre = Callable[[_Fila], bool]
# D'una fila, els grups on va: (clau per ordenar, el que es veu). Més d'un, amb les etiquetes.
Grup = Callable[[_Fila], list[tuple[object, str]]]


@dataclass
class Consulta:
    filtres: list[Filtre] = field(default_factory=list)
    ordres: list[tuple[Callable[[_Fila], object], bool]] = field(default_factory=list)  # (clau, al revés)
    grups: list[tuple[Grup, bool]] = field(default_factory=list)
    limit: int | None = None
    limit_grup: int | None = None
    amagats: set[str] = field(default_factory=set)  # el que diu `hide …`
    mostrats: set[str] = field(default_factory=set)  # i `show …`


@dataclass
class Resultat:
    grups: list[tuple[tuple[str, ...], list[Entrada]]]  # (títols, del grup de fora al de dins; tasques)
    total: int  # quantes compleixen els filtres, abans dels límits
    mostrades: int


# ------------------------------------------------------------ dates

# El camp de la tasca de cada nom de data de Tasks.
_DATES = {"due": "venciment", "scheduled": "programada", "start": "inici_previst", "created": "creada",
          "done": "feta", "cancelled": "cancelada"}
_SIGNES = {"venciment": "venciment", "programada": "programada", "inici_previst": "inici", "creada": "creada",
           "feta": "feta", "cancelada": "cancelada"}
_HAPPENS = ("inici_previst", "programada", "venciment")


def es_del_camp(dolenta: str, camp: str) -> bool:
    """Si una de `Tasca.dates_dolentes` («📅 2026-02-30») és del `camp`."""
    return dolenta[0] in tq.SIGNES_DATA[_SIGNES[camp]]


def _dolenta(t: Tasca, camp: str) -> bool:
    return any(es_del_camp(d, camp) for d in t.dates_dolentes)


def suma_mesos(d: date, n: int) -> date:
    """El mateix dia, `n` mesos després, o l'últim del mes si no hi és."""
    any_, mes = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(any_, mes + 1, min(d.day, calendar.monthrange(any_, mes + 1)[1]))


def _periode(unitat: str, d: date) -> tuple[date, date]:
    """La setmana (de dilluns a diumenge), el mes, el trimestre o l'any de `d`."""
    if unitat == "week":
        inici = d - timedelta(days=d.weekday())
        return inici, inici + timedelta(days=6)
    mesos = {"month": 1, "quarter": 3, "year": 12}[unitat]
    inici = date(d.year, (d.month - 1) // mesos * mesos + 1, 1)
    return inici, suma_mesos(inici, mesos) - timedelta(days=1)


_RE_RELATIU = re.compile(r"(last|this|next) (week|month|quarter|year)")
_RE_COMPTA = re.compile(r"(?:in )?(a|an|\d{1,4}) (day|week|month|year)s?( ago| from now)?")
_RE_DIES = re.compile(r"(\d{4}-\d{2}-\d{2})(?:\s+(?:to\s+)?(\d{4}-\d{2}-\d{2}))?")
_RE_NUMERAT = re.compile(r"(\d{4})(?:-(?:W(\d{2})|Q([1-4])|(\d{2})))?", re.I)


def rang(text: str, avui: date) -> tuple[date, date] | None:
    """El primer i el darrer dia que diu `text`, o None si no s'entén."""
    t = " ".join(text.lower().split())
    try:
        if t in ("today", "tomorrow", "yesterday"):
            d = avui + timedelta(days={"today": 0, "tomorrow": 1, "yesterday": -1}[t])
            return d, d
        if m := _RE_RELATIU.fullmatch(t):
            quin, unitat = {"last": -1, "this": 0, "next": 1}[m.group(1)], m.group(2)
            inici, _fi = _periode(unitat, avui)
            if unitat == "week":
                return _periode(unitat, inici + timedelta(days=7 * quin))
            return _periode(unitat, suma_mesos(inici, {"month": 1, "quarter": 3, "year": 12}[unitat] * quin))
        if m := _RE_COMPTA.fullmatch(t):
            n = 1 if m.group(1) in ("a", "an") else int(m.group(1))
            if m.group(3) == " ago":
                n = -n
            if m.group(2) in ("day", "week"):
                d = avui + timedelta(days=n * (7 if m.group(2) == "week" else 1))
            else:
                d = suma_mesos(avui, n * (12 if m.group(2) == "year" else 1))
            return d, d
        if m := _RE_DIES.fullmatch(t):
            a = date.fromisoformat(m.group(1))
            b = date.fromisoformat(m.group(2)) if m.group(2) else a
            return min(a, b), max(a, b)
        if m := _RE_NUMERAT.fullmatch(t):
            any_ = int(m.group(1))
            if m.group(2):
                return _periode("week", date.fromisocalendar(any_, int(m.group(2)), 1))
            if m.group(3):
                return _periode("quarter", date(any_, int(m.group(3)) * 3, 1))
            if m.group(4):
                return _periode("month", date(any_, int(m.group(4)), 1))
            return _periode("year", date(any_, 1, 1))
    except (ValueError, OverflowError):  # un dia o un any que no existeix
        pass
    return None


# ------------------------------------------------------------ filtres

_RE_DATA = re.compile(r"(due|scheduled|starts|created|done|cancelled|happens) "
                      r"(?:((?:on|in) or before|before|(?:on|in) or after|after|on|in) )?(.+)", re.I)
_RE_TE_DATA = re.compile(r"(has|no) (due|scheduled|start|created|done|cancelled|happens) date", re.I)
_RE_DATA_DOLENTA = re.compile(r"(due|scheduled|start|created|done|cancelled) date is invalid", re.I)
_RE_PRIORITAT = re.compile(r"priority(?: is)?(?: (above|below|not))? (lowest|low|none|medium|high|highest)", re.I)
_PRIORITATS = {"highest": tq.MAXIMA, "high": tq.ALTA, "medium": tq.MITJANA, "none": tq.NORMAL, "low": tq.BAIXA,
               "lowest": tq.MINIMA}
_RE_TEXT = re.compile(r"(description|path|folder|root|filename|recurrence|id) (includes|does not include) (.+)", re.I)
_RE_ETIQUETA = re.compile(r"(?:tag|tags) (includes?|do(?:es)? not include) (.+)", re.I)
_RE_TIPUS = re.compile(r"status\.type is (not )?(TODO|DONE|IN_PROGRESS|CANCELLED|ON_HOLD|NON_TASK)", re.I)
# L'estat de Noto de cada tipus. Noto no en té d'«en espera» ni «no és una tasca»: no n'hi ha cap.
_TIPUS = {"TODO": tq.PER_FER, "DONE": tq.FETA, "IN_PROGRESS": tq.COMENCADA, "CANCELLED": tq.CANCELADA,
          "ON_HOLD": None, "NON_TASK": None}
_TEXTOS: dict[str, Callable[[_Fila], str]] = {
    "description": lambda f: f.tasca.descripcio, "path": lambda f: f.cami, "folder": lambda f: f.carpeta,
    "root": lambda f: f.arrel, "filename": lambda f: f.nom, "recurrence": lambda f: f.tasca.repeticio,
    "id": lambda f: f.tasca.id,
}
_FIXOS: dict[str, Filtre] = {
    "done": lambda f: not f.tasca.oberta,  # també les cancel·lades, com a Tasks
    "not done": lambda f: f.tasca.oberta,
    "is recurring": lambda f: bool(f.tasca.repeticio),
    "is not recurring": lambda f: not f.tasca.repeticio,
    "has tags": lambda f: bool(f.tasca.etiquetes), "has tag": lambda f: bool(f.tasca.etiquetes),
    "no tags": lambda f: not f.tasca.etiquetes, "no tag": lambda f: not f.tasca.etiquetes,
    "has id": lambda f: bool(f.tasca.id), "no id": lambda f: not f.tasca.id,
    "has depends on": lambda f: bool(f.tasca.depen_de), "no depends on": lambda f: not f.tasca.depen_de,
    "exclude sub-items": lambda f: not re.match(r"[ \t]", f.tasca.linia.replace(">", "").removeprefix(" ")),
}


def _filtre_de_data(m: re.Match, avui: date) -> Filtre | None:
    nom, com, quan = m.group(1).lower(), (m.group(2) or "in").lower(), m.group(3)
    r = rang(quan, avui)
    if r is None:
        return None
    inici, fi = r
    prova: Callable[[date], bool]
    if com == "before":
        prova = lambda d: d < inici  # noqa: E731
    elif com == "after":
        prova = lambda d: d > fi  # noqa: E731
    elif com.endswith("or before"):
        prova = lambda d: d <= fi  # noqa: E731
    elif com.endswith("or after"):
        prova = lambda d: d >= inici  # noqa: E731
    else:
        prova = lambda d: inici <= d <= fi  # noqa: E731
    if nom == "happens":
        return lambda f: any((d := getattr(f.tasca, c)) is not None and prova(d) for c in _HAPPENS)
    camp = _DATES["start" if nom == "starts" else nom]

    def filtre(f: _Fila) -> bool:
        d = getattr(f.tasca, camp)
        if d is None:
            # Una tasca sense data d'inici es pot començar quan es vulgui (com a Tasks).
            return camp == "inici_previst" and not _dolenta(f.tasca, camp)
        return prova(d)
    return filtre


def _filtre(linia: str, avui: date) -> Filtre | None:
    """El filtre d'una línia sense `AND`, `OR` ni `NOT`, o None si no s'entén."""
    if (fix := _FIXOS.get(" ".join(linia.lower().split()))) is not None:
        return fix
    if m := _RE_TE_DATA.fullmatch(linia):
        camps = _HAPPENS if m.group(2).lower() == "happens" else (_DATES[m.group(2).lower()],)
        te = m.group(1).lower() == "has"
        return lambda f: te == any(getattr(f.tasca, c) is not None or _dolenta(f.tasca, c) for c in camps)
    if m := _RE_DATA_DOLENTA.fullmatch(linia):
        camp = _DATES[m.group(1).lower()]
        return lambda f: _dolenta(f.tasca, camp)
    if m := _RE_DATA.fullmatch(linia):
        return _filtre_de_data(m, avui)
    if m := _RE_PRIORITAT.fullmatch(linia):
        p, com = _PRIORITATS[m.group(2).lower()], (m.group(1) or "").lower()
        return {"above": lambda f: f.tasca.prioritat < p, "below": lambda f: f.tasca.prioritat > p,
                "not": lambda f: f.tasca.prioritat != p}.get(com, lambda f: f.tasca.prioritat == p)
    if m := _RE_TEXT.fullmatch(linia):
        valor, cercat, no = _TEXTOS[m.group(1).lower()], m.group(3).lower(), "not" in m.group(2).lower()
        return lambda f: (cercat in valor(f).lower()) != no
    if m := _RE_ETIQUETA.fullmatch(linia):
        cercada, no = m.group(2).lower(), "not" in m.group(1).lower()
        return lambda f: any(cercada in f"#{e}".lower() for e in f.tasca.etiquetes) != no
    if m := _RE_TIPUS.fullmatch(linia):
        estat, no = _TIPUS[m.group(2).upper()], bool(m.group(1))
        return lambda f: (f.tasca.estat == estat) != no
    return None


_RE_OPERADOR = re.compile(r"\s*(AND|OR|XOR)\b\s*")
_RE_NO = re.compile(r"\s*NOT\b\s*")


def _es_boolea(linia: str) -> bool:
    return linia.startswith("(") or bool((m := _RE_NO.match(linia)) and linia[m.end():].startswith("("))


class _Boolea:
    """`(filtre) AND (NOT (filtre) OR (filtre))`. De més a menys força: NOT, XOR, AND i OR,
    com a Tasks."""

    def __init__(self, text: str, avui: date):
        self.text, self.avui, self.i = text, avui, 0

    def tot(self) -> Filtre:
        f = self._nivell(("OR", "AND", "XOR"))
        if self.text[self.i:].strip():
            raise ErrorTasques(_("Entre dos parèntesis hi va AND, OR o XOR: «{}»").format(self.text))
        return f

    def _nivell(self, operadors: tuple[str, ...]) -> Filtre:
        if not operadors:
            return self._unitat()
        esq = self._nivell(operadors[1:])
        while (m := _RE_OPERADOR.match(self.text, self.i)) and m.group(1) == operadors[0]:
            self.i = m.end()
            esq = self._ajunta(operadors[0], esq, self._nivell(operadors[1:]))
        return esq

    @staticmethod
    def _ajunta(operador: str, a: Filtre, b: Filtre) -> Filtre:
        if operador == "OR":
            return lambda f: a(f) or b(f)
        if operador == "AND":
            return lambda f: a(f) and b(f)
        return lambda f: a(f) != b(f)

    def _unitat(self) -> Filtre:
        if m := _RE_NO.match(self.text, self.i):
            self.i = m.end()
            dins = self._unitat()
            return lambda f: not dins(f)
        while self.text[self.i : self.i + 1].isspace():
            self.i += 1
        if self.text[self.i : self.i + 1] != "(":
            raise ErrorTasques(_("Cada filtre ha d'anar entre parèntesis: «{}»").format(self.text))
        nivell, inici = 0, self.i
        for j in range(inici, len(self.text)):
            nivell += {"(": 1, ")": -1}.get(self.text[j], 0)
            if nivell == 0:
                self.i = j + 1
                return _filtre_o_boolea(self.text[inici + 1 : j].strip(), self.avui)
        raise ErrorTasques(_("Falta tancar un parèntesi: «{}»").format(self.text))


def _filtre_o_boolea(linia: str, avui: date) -> Filtre:
    if _es_boolea(linia):
        return _Boolea(linia, avui).tot()
    f = _filtre(linia, avui)
    if f is None:
        raise ErrorTasques(_("No s'entén «{}»").format(linia))
    return f


# ------------------------------------------------------------ ordre i grups

def _natural(text: str) -> list:
    """Per ordenar textos amb números: «Cap 2» abans de «Cap 10»."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"([0-9]+)", tq.plega(text)) if t]


def _clau_data(camp: str) -> Callable[[_Fila], tuple]:
    """Les que no existeixen, primer (cal arreglar-les); sense data, al final."""
    def clau(f: _Fila) -> tuple:
        if (d := getattr(f.tasca, camp)) is not None:
            return (1, d)
        return (0, date.min) if _dolenta(f.tasca, camp) else (2, date.max)
    return clau


def _clau_happens(f: _Fila) -> tuple:
    dates = [d for c in _HAPPENS if (d := getattr(f.tasca, c)) is not None]
    return (1, min(dates)) if dates else (2, date.max)


def urgencia(t: Tasca, avui: date) -> float:
    """La de Tasks (`Urgency.ts`): el venciment, si ja toca, si no es pot començar i la prioritat."""
    u = 0.0
    if t.venciment is not None:
        dies = (avui - t.venciment).days
        u += 12.0 * (1.0 if dies >= 7 else (dies + 14) * 0.8 / 21 + 0.2 if dies >= -14 else 0.2)
    if t.programada is not None and avui >= t.programada:
        u += 5.0
    if t.inici_previst is not None and avui < t.inici_previst:
        u -= 3.0
    return u + 6.0 * {tq.MAXIMA: 1.5, tq.ALTA: 1.0, tq.MITJANA: 0.65, tq.NORMAL: 0.325, tq.MINIMA: -0.3}.get(
        t.prioritat, 0.0)


_ORDRE_ESTATS = (tq.COMENCADA, tq.PER_FER, tq.FETA, tq.CANCELADA)
_RE_ORDENA = re.compile(r"sort by (\S+)(?: (\d+))?( reverse)?", re.I)
_RE_AGRUPA = re.compile(r"group by (\S+)( reverse)?", re.I)
NOMS_ESTATS = {tq.COMENCADA: N_("Començades"), tq.PER_FER: N_("Per fer"), tq.FETA: N_("Fetes"),
               tq.CANCELADA: N_("Cancel·lades")}
_SENSE_DATA = {"due": N_("Sense venciment"), "scheduled": N_("Sense programar"), "start": N_("Sense data d'inici"),
               "created": N_("Sense data de creació"), "done": N_("Sense data d'acabament"),
               "cancelled": N_("Sense data de cancel·lació"), "happens": N_("Sense data")}


def _ordre(camp: str, n: int | None, avui: date) -> Callable[[_Fila], object] | None:
    if n is not None and camp != "tag":
        return None
    if camp in _DATES:
        return _clau_data(_DATES[camp])
    if camp == "tag":
        i = (n or 1) - 1

        def etiqueta(f: _Fila) -> tuple:
            es = f.tasca.etiquetes
            return (0, _natural(es[i])) if 0 <= i < len(es) else (1, [])
        return etiqueta
    return {
        "happens": _clau_happens,
        "status": lambda f: not f.tasca.oberta,
        "status.type": lambda f: _ORDRE_ESTATS.index(f.tasca.estat),
        "priority": lambda f: f.tasca.prioritat,
        "urgency": lambda f: -urgencia(f.tasca, avui),
        "description": lambda f: _natural(f.tasca.visible),
        "path": lambda f: _natural(f.cami),
        "filename": lambda f: _natural(f.nom),
        "recurring": lambda f: not f.tasca.repeticio,
    }.get(camp)


def _grup(camp: str, avui: date) -> Grup | None:
    if camp in _DATES or camp == "happens":
        clau = _clau_happens if camp == "happens" else _clau_data(_DATES[camp])

        def data(f: _Fila) -> list:
            k = clau(f)
            return [(k, k[1].isoformat() if k[0] == 1 else _("Amb una data que no existeix") if k[0] == 0
                     else _(_SENSE_DATA[camp]))]
        return data
    if camp == "tags":
        return lambda f: [((0, tq.plega(e)), f"#{e}") for e in dict.fromkeys(f.tasca.etiquetes)] \
            or [((1, ""), _("Sense etiquetes"))]
    textos = {"path": lambda f: f.cami.removesuffix(".md"), "folder": lambda f: f.carpeta, "root": lambda f: f.arrel,
              "filename": lambda f: f.nom.removesuffix(".md"), "backlink": lambda f: f.nom.removesuffix(".md")}
    if (valor := textos.get(camp)) is not None:
        return lambda f: [((_natural(valor(f)), valor(f)), valor(f))]
    return {
        "priority": lambda f: [(f.tasca.prioritat, _(tq.NOMS_PRIORITATS[f.tasca.prioritat]))],
        "status": lambda f: [(not f.tasca.oberta, _("Pendents") if f.tasca.oberta else _("Acabades"))],
        "status.type": lambda f: [(_ORDRE_ESTATS.index(f.tasca.estat), _(NOMS_ESTATS[f.tasca.estat]))],
        "recurring": lambda f: [(not f.tasca.repeticio, _("Es repeteixen") if f.tasca.repeticio
                                 else _("No es repeteixen"))],
        "urgency": lambda f: [(-round(u := urgencia(f.tasca, avui), 2), f"{u:.2f}")],
    }.get(camp)


# ------------------------------------------------------------ la consulta sencera

_RE_LIMIT = re.compile(r"limit (groups )?(?:to )?(\d+)(?: tasks?)?", re.I)
_RE_MOSTRA = re.compile(r"(hide|show) (.+)", re.I)
# El que es pot amagar o mostrar. El que a la taula de Noto no hi és (els botons), no hi fa res.
OPCIONS = frozenset((
    "backlink", "nested backlink", "cancelled date", "created date", "depends on", "done date", "due date",
    "edit button", "group count", "id", "on completion", "postpone button", "priority", "recurrence rule",
    "scheduled date", "start date", "tags", "task count", "toolbar", "tree", "urgency"))
_RE_SENSE_EFECTE = re.compile(r"(?:short|full)(?: mode)?|ignore global query|view list", re.I)
_RE_MARCADOR = re.compile(r"\{\{\s*query\.file\.(path|folder|root|filename|filenameWithoutExtension|"
                          r"pathWithoutExtension)\s*\}\}")


def _instruccions(text: str) -> list[str]:
    """Les línies, sense les buides ni els comentaris. Una que acaba amb `\\` continua a la
    següent; amb `\\\\`, acaba amb una `\\` de debò."""
    resultat, actual = [], None
    for crua in text.split("\n"):
        linia = crua if actual is None else f"{actual} {crua.lstrip()}"
        actual = None
        if linia.endswith("\\\\"):
            linia = linia[:-1]
        elif linia.endswith("\\"):
            actual = linia[:-1].rstrip()
            continue
        resultat.append(linia.strip())
    if actual is not None:
        resultat.append(actual.strip())
    return [l for l in resultat if l and not l.startswith("#")]


def _amb_el_document(linia: str, cami: str) -> str:
    """`{{query.file.path}}` i companyia: el document on és el bloc."""
    f = _Fila(None, cami)
    valors = {"path": cami, "folder": f.carpeta, "root": f.arrel, "filename": f.nom,
              "filenameWithoutExtension": f.nom.removesuffix(".md"), "pathWithoutExtension": cami.removesuffix(".md")}
    return _RE_MARCADOR.sub(lambda m: valors[m.group(1)], linia)


def analitza(text: str, avui: date, cami: str = "") -> Consulta:
    """La consulta d'un bloc (sense les tanques) que és al document `cami`. `ErrorTasques` si
    alguna línia no s'entén."""
    c = Consulta()
    for linia in _instruccions(text):
        linia = _amb_el_document(linia, cami)
        if _RE_SENSE_EFECTE.fullmatch(linia):
            continue
        if m := _RE_LIMIT.fullmatch(linia):
            if m.group(1):
                c.limit_grup = int(m.group(2))
            else:
                c.limit = int(m.group(2))
        elif m := _RE_MOSTRA.fullmatch(linia):
            opcio = " ".join(m.group(2).lower().split())
            if opcio not in OPCIONS:
                raise ErrorTasques(_("No s'entén «{}»").format(linia))
            amaga = m.group(1).lower() == "hide"
            (c.amagats if amaga else c.mostrats).add(opcio)
            (c.mostrats if amaga else c.amagats).discard(opcio)
        elif m := _RE_ORDENA.fullmatch(linia):
            clau = _ordre(m.group(1).lower(), int(m.group(2)) if m.group(2) else None, avui)
            if clau is None:
                raise ErrorTasques(_("No es pot ordenar així: «{}»").format(linia))
            c.ordres.append((clau, bool(m.group(3))))
        elif m := _RE_AGRUPA.fullmatch(linia):
            grup = _grup(m.group(1).lower(), avui)
            if grup is None:
                raise ErrorTasques(_("No es pot agrupar així: «{}»").format(linia))
            c.grups.append((grup, bool(m.group(2))))
        else:
            c.filtres.append(_filtre_o_boolea(linia, avui))
    return c


def executa(c: Consulta, entrades: Iterable[Entrada], cami_de: CamiDe, avui: date) -> Resultat:
    """Les tasques de la consulta. Després dels ordres demanats, els de Tasks: l'estat, la
    urgència, el venciment, la prioritat i el camí."""
    camins: dict[object, str] = {}
    files = []
    for e in entrades:
        if (cami := camins.get(e.font)) is None:
            cami = camins[e.font] = cami_de(e.font)
        f = _Fila(e, cami)
        if all(filtre(f) for filtre in c.filtres):
            files.append(f)
    total = len(files)
    ordres = c.ordres + [(_ordre(camp, None, avui), False)
                         for camp in ("status.type", "urgency", "due", "priority", "path")]
    for clau, al_reves in reversed(ordres):  # `sort` és estable: del menys important al més important
        files.sort(key=clau, reverse=al_reves)
    if c.limit is not None:
        files = files[: c.limit]
    if not c.grups:
        grups = [((), files)] if files else []
    else:
        per_clau: dict[tuple, list[_Fila]] = {}
        claus: dict[tuple, tuple] = {}  # els títols → la clau d'ordre de cada nivell
        for f in files:
            for combinacio in product(*(grup(f) for grup, _r in c.grups)):
                titols = tuple(t for _k, t in combinacio)
                claus.setdefault(titols, tuple(k for k, _t in combinacio))
                per_clau.setdefault(titols, []).append(f)
        titols_ordenats = list(per_clau)
        for i in reversed(range(len(c.grups))):
            titols_ordenats.sort(key=lambda t: claus[t][i], reverse=c.grups[i][1])
        grups = [(t, per_clau[t]) for t in titols_ordenats]
    if c.limit_grup is not None:
        grups = [(t, fs[: c.limit_grup]) for t, fs in grups]
    mostrades = {id(f) for _t, fs in grups for f in fs}  # amb `group by tags`, una pot ser a més d'un
    return Resultat([(t, [f.entrada for f in fs]) for t, fs in grups if fs], total, len(mostrades))
