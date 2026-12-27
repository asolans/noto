"""Els blocs ```` ```tasks ```` a la vista de lectura: la consulta, tornada una taula
(`01 - Format.md`, §34).

`posa` canvia cada bloc pel Markdown del seu resultat: una taula per grup, amb cada tasca
enllaçada (`ESQUEMA_TASCA`) al lloc on és escrita. Una consulta que no s'entén es deixa com és,
amb l'error a dalt. El document no es toca mai: només el text que es pinta (P3). Sense Qt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Callable

from ..i18n import N_, _, ngettext
from . import consulta_tasques as ct
from . import tasques as tq
from .marques import BLOC_CODI, zones as calcula_zones

# L'enllaç a una tasca: `noto-tasca:<n>`, la n de `Lectura.tasques`.
ESQUEMA_TASCA = "noto-tasca"

_RE_OBRE = re.compile(r" {0,3}(?P<tanca>`{3,}|~{3,}) *tasks *$", re.I)
_RE_POT_SER = re.compile(r"^ {0,3}(?:`{3,}|~{3,}) *tasks *$", re.I | re.M)
_RE_SIGNES = re.compile(r"([!-,./:-@\[-`{-~])")  # la puntuació ASCII (menys el guió, que aquí no fa res)

SIGNES = {prioritat: signe for signe, prioritat in tq.SIGNES_PRIORITAT.items()}
_ESTATS = {tq.PER_FER: N_("Per fer"), tq.COMENCADA: N_("Començada"), tq.FETA: N_("Feta"),
           tq.CANCELADA: N_("Cancel·lada")}
# El que té una columna pròpia: (camp de la tasca, el nom, l'opció de `hide` que l'amaga, el signe).
_DATES = (("venciment", N_("Venciment"), "due date", "📅"), ("programada", N_("Programada"), "scheduled date", "⏳"),
          ("inici_previst", N_("Inici"), "start date", "🛫"), ("creada", N_("Creada"), "created date", "➕"),
          ("feta", N_("Feta el"), "done date", "✅"), ("cancelada", N_("Cancel·lada el"), "cancelled date", "❌"),
          ("repeticio", N_("Es repeteix"), "recurrence rule", "🔁"))
MAX_DATES = 2  # amb més menes de data, totes en una sola columna, amb el signe de cadascuna
BUIDA = "&nbsp;"  # Qt ajunta una cel·la buida amb la del costat


@dataclass(frozen=True)
class FontTasques:
    """D'on surten les tasques dels blocs d'un document. La dona la finestra."""
    entrades: Callable[[], "list[tq.Entrada] | None"]  # None: encara s'estan preparant
    cami_de: ct.CamiDe  # el camí d'un document, per als filtres (`path`, `folder`…)
    nom_de: Callable[[object], str]  # com es veu un document a la taula
    avui: Callable[[], date]
    cami: str = ""  # el del document que té els blocs


def te_blocs(text: str) -> bool:
    """Si el text té (o pot tenir) algun bloc de consulta: ràpid, per a cada pausa en escriure."""
    return _RE_POT_SER.search(text) is not None


def posa(text: str, font: FontTasques, tasques: list[tq.Entrada]) -> str:
    """El Markdown amb els blocs de consulta tornats taules. Les tasques que s'hi enllacen
    s'afegeixen a `tasques`."""
    if not te_blocs(text):
        return text
    trossos, pos = [], 0
    entrades: list[tq.Entrada] | None = None
    llegides = False
    for z in calcula_zones(text):
        if z.tipus != BLOC_CODI:
            continue
        linies = text[z.inici : z.fi].split("\n")
        m = _RE_OBRE.match(linies[0])
        if m is None:
            continue
        if not llegides:  # un sol cop per a tots els blocs
            entrades, llegides = font.entrades(), True
        dins = linies[1:]
        while dins and not dins[-1].strip():
            dins.pop()
        if dins and re.fullmatch(rf" {{0,3}}{re.escape(m.group('tanca')[0])}{{{len(m.group('tanca'))},}}\s*", dins[-1]):
            dins.pop()
        trossos += [text[pos : z.inici], "\n", _bloc("\n".join(dins), text[z.inici : z.fi].rstrip("\n"),
                                                     entrades, font, tasques), "\n\n"]
        pos = z.fi
    return "".join(trossos) + text[pos:]


def _bloc(consulta: str, original: str, entrades, font: FontTasques, tasques: list) -> str:
    avui = font.avui()
    try:
        c = ct.analitza(consulta, avui, font.cami)
    except ct.ErrorTasques as e:
        return f"> **{_escapa(_('La consulta de tasques no es pot fer.'))}** {_escapa(str(e))}\n\n{original}"
    if entrades is None:
        text = _("S'estan preparant les tasques…")
        return f"*{_escapa(text)}*"
    r = ct.executa(c, entrades, font.cami_de, avui)
    if not r.grups:
        return f"*{_escapa(_('Cap tasca compleix aquesta consulta.'))}*"
    columnes = _columnes(c, r)
    trossos = []
    for titols, llista in r.grups:
        if titols:
            compte = "" if "group count" in c.amagats else f" ({len(llista)})"
            trossos.append(f"**{_escapa(' › '.join(titols))}**{_escapa(compte)}")
        trossos.append(_taula(llista, columnes, c, font, avui, tasques))
    if "task count" not in c.amagats:
        text = ngettext("{} tasca", "{} tasques", r.total).format(r.total)
        if r.mostrades < r.total:
            text = _("{} de {}").format(r.mostrades, text)
        trossos.append(f"*{_escapa(text)}*")
    return "\n\n".join(trossos)


def _columnes(c: ct.Consulta, r: ct.Resultat) -> list[str]:
    """Les columnes que tenen alguna cosa a dir, les mateixes a tots els grups. Una data sempre
    buida, o l'estat si totes són per fer, només faria la taula més ampla."""
    totes = [e.tasca for _t, llista in r.grups for e in llista]
    columnes = ["tasca"]
    if any(t.estat != tq.PER_FER for t in totes):
        columnes.append("estat")
    dates = [camp for camp, _nom, opcio, _signe in _DATES
             if opcio not in c.amagats and any(_data(t, camp) for t in totes)]
    columnes += dates if len(dates) <= MAX_DATES else ["dates"]
    if "id" in c.mostrats and any(t.id for t in totes):
        columnes.append("id")
    if "urgency" in c.mostrats:
        columnes.append("urgencia")
    if "backlink" not in c.amagats:
        columnes.append("document")
    return columnes


def _data(t: tq.Tasca, camp: str) -> str:
    """El que hi ha al camp, o buit. Una data que no existeix també hi surt, dient-ho."""
    valor = getattr(t, camp)
    if valor:
        return valor if camp == "repeticio" else valor.isoformat()
    for dolenta in t.dates_dolentes if camp != "repeticio" else ():
        if ct.es_del_camp(dolenta, camp):
            return _("{} (no existeix)").format(dolenta.split()[-1])
    return ""


def _nom_columna(columna: str) -> str:
    noms = {camp: nom for camp, nom, _opcio, _signe in _DATES}
    noms |= {"tasca": N_("Tasca"), "estat": N_("Estat"), "dates": N_("Dates"), "id": N_("Identificador"),
             "urgencia": N_("Urgència"), "document": N_("Document")}
    return _(noms[columna])


def _taula(llista: list[tq.Entrada], columnes: list[str], c: ct.Consulta, font: FontTasques, avui: date,
           tasques: list) -> str:
    files = ["| " + " | ".join(_escapa(_nom_columna(col)) for col in columnes) + " |",
             "|" + " --- |" * len(columnes)]
    for e in llista:
        tasques.append(e)
        files.append("| " + " | ".join(_cella(e, col, c, font, avui, len(tasques) - 1) or BUIDA for col in columnes) + " |")
    return "\n".join(files)


def _cella(e: tq.Entrada, columna: str, c: ct.Consulta, font: FontTasques, avui: date, n: int) -> str:
    t = e.tasca
    if columna == "tasca":
        text = t.visible
        if "tags" in c.amagats:
            for etiqueta in t.etiquetes:
                text = re.sub(rf"(?<!\S)#{re.escape(etiqueta)}(?!\S)", "", text)
        text = _escapa(" ".join(text.split()) or _("(sense text)"))
        if t.prioritat != tq.NORMAL and "priority" not in c.amagats:
            text = f"{SIGNES[t.prioritat]} {text}"
        enllac = f"[{text}]({ESQUEMA_TASCA}:{n})"
        return enllac if t.oberta else f"~~{enllac}~~"
    if columna == "estat":
        return _escapa(_(_ESTATS[t.estat]))
    if columna == "dates":
        return "<br>".join(f"{signe} {_escapa(text)}" for camp, _nom, opcio, signe in _DATES
                           if opcio not in c.amagats and (text := _data(t, camp)))
    if columna == "id":
        return _escapa(t.id)
    if columna == "urgencia":
        return f"{ct.urgencia(t, avui):.2f}"
    if columna == "document":
        return _escapa(font.nom_de(e.font))
    return _escapa(_data(t, columna))


def _escapa(text: str) -> str:
    return _RE_SIGNES.sub(r"\\\1", text)
