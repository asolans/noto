"""Tasques `- [ ]` del projecte i del vault (`01 - Format.md`, §34).

El format és el del connector Tasks d'Obsidian (`TaskRegularExpressions.ts` i
`DefaultTaskSerializer.ts`), perquè les mateixes notes serveixin als dos llocs:

- **Què és una tasca**: un element de llista (`-`, `*`, `+`, `1.` o `1)`, sagnat o dins d'una
  cita) amb una casella d'un caràcter, `[ ]`. No ho són les de la capçalera, del codi, dels
  comentaris ni de les notes `%% %%`.
- **Estat**: `[ ]` per fer, `[x]` feta, `[/]` començada i `[-]` cancel·lada. Un altre caràcter
  és per fer, com a Tasks, llevat de `[?]`, que a Noto és un dubte (§14) i no una tasca.
- **Camps**, al final de la línia i en qualsevol ordre: `📅` venciment, `⏳` programada, `🛫`
  inici, `➕` creada, `✅` feta, `❌` cancel·lada, `🔺 ⏫ 🔼 🔽 ⏬` prioritat, `🔁` repetició, `🏁` en
  acabar, `🆔` identificador i `⛔` de què depèn. Les etiquetes hi poden anar barrejades. El que
  hi ha abans d'un text que no és cap camp és la descripció.

Només llegeix: res d'aquí no canvia cap fitxer (P3).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from ..i18n import N_
from .enllacos import troba as troba_enllacos
from .etiquetes import del_cos as etiquetes_del_cos
from .preparat import Preparat, Preparats

# Estats.
PER_FER, COMENCADA, FETA, CANCELADA = "per_fer", "comencada", "feta", "cancelada"
_ESTATS = {"x": FETA, "X": FETA, "/": COMENCADA, "-": CANCELADA}
OBERTES = (PER_FER, COMENCADA)
ORDRE_ESTATS = (COMENCADA, PER_FER, FETA, CANCELADA)  # com Tasks
NOMS_ESTATS = {COMENCADA: N_("Començades"), PER_FER: N_("Per fer"), FETA: N_("Fetes"),
               CANCELADA: N_("Cancel·lades")}

# Prioritats, de més a menys; sense signe, `NORMAL` (entre la mitjana i la baixa, com a Tasks).
MAXIMA, ALTA, MITJANA, NORMAL, BAIXA, MINIMA = range(6)
SIGNES_PRIORITAT = {"🔺": MAXIMA, "⏫": ALTA, "🔼": MITJANA, "🔽": BAIXA, "⏬": MINIMA}
NOMS_PRIORITATS = {
    MAXIMA: N_("Prioritat màxima"), ALTA: N_("Prioritat alta"), MITJANA: N_("Prioritat mitjana"),
    NORMAL: N_("Sense prioritat"), BAIXA: N_("Prioritat baixa"), MINIMA: N_("Prioritat mínima"),
}

# Els camps amb data i els signes que els marquen (el primer és el que escriu Tasks).
SIGNES_DATA = {
    "feta": "✅", "cancelada": "❌", "venciment": "📅📆🗓", "programada": "⏳⌛", "inici": "🛫", "creada": "➕",
}

# `- [?]` no hi és: `[?]` és la marca de dubte (§14).
_RE_TASCA = re.compile(r"^(?P<sagnat>[ \t>]*)(?:[-*+]|[0-9]+[.)]) +\[(?P<casella>[^\n?])\] *(?P<text>[^\n]*)$", re.M)
_RE_BLOC = re.compile(r" \^[a-zA-Z0-9-]+$")
_FE = "\ufe0f?"  # el selector de variant que alguns teclats posen darrere d'un emoji
_RE_PRIORITAT = re.compile(rf"([{''.join(SIGNES_PRIORITAT)}]){_FE}$")
_RE_DATES = {camp: re.compile(rf"[{signes}]{_FE} *([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})$")
             for camp, signes in SIGNES_DATA.items()}
_ID = r"[a-zA-Z0-9_-]+"
_RE_TEXTOS = {
    "repeticio": re.compile(rf"🔁{_FE} *([a-zA-Z0-9, !]+)$"),
    "en_acabar": re.compile(rf"🏁{_FE} *([a-zA-Z]+)$"),
    "id": re.compile(rf"🆔{_FE} *({_ID})$"),
    "depen_de": re.compile(rf"⛔{_FE} *({_ID}(?: *, *{_ID})*)$"),
}
_RE_ETIQUETA_FINAL = re.compile(r"(?:^|\s)#[^ !@#$%^&*(),.?\":{}|<>]+$")
_VOLTES = 20  # com Tasks: una línia no té mai tants camps


@dataclass(frozen=True, slots=True)
class Tasca:
    descripcio: str  # sense els camps; les etiquetes hi són
    casella: str  # el caràcter de `[ ]`
    inici: int  # la línia, al text sencer (sense el salt)
    fi: int
    linia: str  # tal com és escrita
    prioritat: int = NORMAL
    venciment: date | None = None
    programada: date | None = None
    inici_previst: date | None = None
    creada: date | None = None
    feta: date | None = None
    cancelada: date | None = None
    repeticio: str = ""
    en_acabar: str = ""
    id: str = ""
    depen_de: tuple[str, ...] = ()
    etiquetes: tuple[str, ...] = ()
    dates_dolentes: tuple[str, ...] = ()  # les que no existeixen (`2026-02-30`), tal com són

    @property
    def estat(self) -> str:
        return _ESTATS.get(self.casella, PER_FER)

    @property
    def oberta(self) -> bool:
        return self.estat in OBERTES

    @property
    def quan(self) -> date | None:
        """La data que l'ordena: el venciment o, si no en té, la programada."""
        return self.venciment or self.programada

    @property
    def visible(self) -> str:
        """La descripció com es llegeix: dels `[[enllaços]]`, el text."""
        text, pos, trossos = self.descripcio, 0, []
        for e in troba_enllacos(text):
            trossos += [text[pos:e.inici], e.visible]
            pos = e.fi
        return "".join(trossos) + text[pos:]


def _de_linia(m: re.Match) -> Tasca:
    """Els camps, trets del final un per un, en qualsevol ordre (`DefaultTaskSerializer.deserialize`).
    D'un camp repetit, compta el de més a l'esquerra, com a Tasks."""
    text = _RE_BLOC.sub("", m.group("text").rstrip()).strip()
    camps: dict = {}
    dolentes: list[str] = []
    finals: list[str] = []  # les etiquetes d'entre els camps, que tornen a la descripció

    def treu(patro: re.Pattern) -> re.Match | None:
        nonlocal text
        trobat = patro.search(text)
        if trobat is not None:
            text = text[:trobat.start()].strip()
        return trobat

    for _volta in range(_VOLTES):
        abans = text
        if t := treu(_RE_PRIORITAT):
            camps["prioritat"] = SIGNES_PRIORITAT[t.group(1)]
        for camp, patro in _RE_DATES.items():
            if t := treu(patro):
                clau = "inici_previst" if camp == "inici" else camp
                try:
                    camps[clau] = date.fromisoformat(t.group(1))
                except ValueError:
                    dolentes.insert(0, t.group(0))
        for camp, patro in _RE_TEXTOS.items():
            if t := treu(patro):
                valor = t.group(1).strip()
                camps[camp] = tuple(re.split(r" *, *", valor)) if camp == "depen_de" else valor
        if t := treu(_RE_ETIQUETA_FINAL):
            finals.insert(0, t.group(0).strip())
        if text == abans:
            break
    descripcio = " ".join([text] * bool(text) + finals)
    return Tasca(descripcio, m.group("casella"), m.start(), m.end(), m.group(0),
                 etiquetes=tuple(e.nom for e in etiquetes_del_cos(descripcio)),
                 dates_dolentes=tuple(dolentes), **camps)


def linia_de_tasca(linia: str) -> re.Match | None:
    """Si `linia` és una tasca, on té cada part (`casella`, `text`)."""
    return _RE_TASCA.match(linia)


def troba(text: str) -> list[Tasca]:
    """Les tasques d'un document sencer, amb les posicions del text."""
    return de_preparat(Preparat(text))


def de_preparat(p: Preparat) -> list[Tasca]:
    """Com `troba`, amb el text ja preparat (les zones, compartides)."""
    if "] " not in p.text and "]\n" not in p.text and not p.text.endswith("]"):
        return []
    desp = p.desplacament
    resultat = []
    for m in _RE_TASCA.finditer(p.text, desp):
        if p.zones.a(m.end("sagnat") - desp) is None:
            resultat.append(_de_linia(m))
    return resultat


class Index:
    """Les tasques de cada document, recordades mentre el seu text no canvia."""

    def __init__(self, preparats: Preparats | None = None):
        self.preparats = preparats if preparats is not None else Preparats()
        self._cau: dict[object, tuple[Preparat, list[Tasca]]] = {}

    def de(self, font: object, text: str) -> list[Tasca]:
        p = self.preparats.de(font, text)
        desat = self._cau.get(font)
        if desat is None or desat[0] is not p:
            desat = self._cau[font] = (p, de_preparat(p))
        return desat[1]

    def oblida(self) -> None:
        self._cau.clear()

    def totes(self, textos: Iterable[tuple[object, str]]) -> list["Entrada"]:
        """Les tasques de tots els documents, en l'ordre en què hi són."""
        return [Entrada(font, t) for font, text in textos for t in self.de(font, text)]


# ------------------------------------------------------------ la llista

@dataclass(frozen=True, slots=True)
class Entrada:
    """Una tasca i el document on és (un `Element` o el `Path` d'una nota del vault)."""
    font: object
    tasca: Tasca


# Quines es mostren: un d'aquests o un sol estat (`PER_FER`, `COMENCADA`…).
PENDENTS, FETES, TOTES = "pendents", "fetes", "totes"

# Com s'agrupen.
PER_DATA, PER_PRIORITAT, PER_ESTAT, PER_DOCUMENT = "data", "prioritat", "estat", "document"

# Els grups per data, en ordre.
DATA_DOLENTA, ENDARRERIDES, AVUI, SETMANA, MES_ENDAVANT, SENSE_DATA = (
    "data_dolenta", "endarrerides", "avui", "setmana", "mes_endavant", "sense_data")
GRUPS_DATA = (DATA_DOLENTA, ENDARRERIDES, AVUI, SETMANA, MES_ENDAVANT, SENSE_DATA)
DIES_SETMANA = 7


def grup_de_data(t: Tasca, avui: date) -> str:
    """El grup per data d'una tasca. Una sense cap data bona i amb una que no existeix va a
    part: sense dir-ho, un venciment mal escrit es perdria entre les que no en tenen."""
    if t.quan is None:
        return DATA_DOLENTA if t.dates_dolentes else SENSE_DATA
    if t.quan < avui:
        return ENDARRERIDES
    if t.quan == avui:
        return AVUI
    return SETMANA if t.quan <= avui + timedelta(days=DIES_SETMANA) else MES_ENDAVANT


def plega(text: str) -> str:
    """Sense majúscules ni accents, per filtrar i ordenar."""
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def filtra(entrades: Iterable[Entrada], quines: str = PENDENTS, text: str = "",
           sense_data: bool = True) -> list[Entrada]:
    """Les tasques de l'estat triat (`PENDENTS`, les obertes; `FETES`, `TOTES` o un estat) que contenen totes les paraules de `text` a la descripció
    (sense majúscules ni accents). Una de cancel·lada no és ni pendent ni feta.
    Amb `sense_data` fals, no hi són les del grup `SENSE_DATA`; una amb una data que no existeix, sí."""
    paraules = plega(text).split()
    estats = {PENDENTS: OBERTES, FETES: (FETA,), TOTES: ORDRE_ESTATS}.get(quines, (quines,))
    resultat = []
    for e in entrades:
        if e.tasca.estat not in estats:
            continue
        if not sense_data and e.tasca.quan is None and not e.tasca.dates_dolentes:
            continue
        if paraules:
            on = plega(e.tasca.descripcio)
            if not all(p in on for p in paraules):
                continue
        resultat.append(e)
    return resultat


def agrupa(entrades: Iterable[Entrada], per: str, avui: date) -> list[tuple[object, list[Entrada]]]:
    """(clau del grup, tasques), sense grups buits. Per data, per prioritat i per estat, dins de cada grup
    van per data (les que no en tenen, al final) i per prioritat; per document, en l'ordre del
    text. La clau és un de `GRUPS_DATA`, una prioritat, un estat o el document."""
    grups: dict[object, list[Entrada]] = {}
    for e in entrades:
        if per == PER_DATA:
            clau = grup_de_data(e.tasca, avui)
        elif per == PER_PRIORITAT:
            clau = e.tasca.prioritat
        elif per == PER_ESTAT:
            clau = e.tasca.estat
        else:
            clau = e.font
        grups.setdefault(clau, []).append(e)
    if per == PER_DOCUMENT:
        return list(grups.items())
    for llista in grups.values():
        llista.sort(key=lambda e: (e.tasca.quan or date.max, e.tasca.prioritat))
    ordre = {PER_DATA: GRUPS_DATA, PER_ESTAT: ORDRE_ESTATS}.get(per, range(MINIMA + 1))
    return [(clau, grups[clau]) for clau in ordre if clau in grups]


def localitza(text: str, tasca: Tasca) -> tuple[int, int] | None:
    """On és ara la línia de la tasca: al mateix lloc o, si el text ha canviat, la línia igual
    més propera. None si ja no hi és."""
    if text[tasca.inici:tasca.fi] == tasca.linia:
        return tasca.inici, tasca.fi
    iguals = [t for t in troba(text) if t.linia == tasca.linia]
    if not iguals:
        return None
    t = min(iguals, key=lambda t: abs(t.inici - tasca.inici))
    return t.inici, t.fi
