"""Els camps d'una tasca mentre s'escriu (`01 - Format.md`, §34): amb `;`, el venciment, el dia
programat, l'inici, la prioritat i la repetició; després del signe d'una data, els dies.

Sense Qt. Tot surt de la línia i de la columna del cursor (`context`), sense guardar res: un
`;` al darrere d'un espai obre els camps (`CAMP`), i el signe, els valors (`VALOR`). `tria`
dona la línia nova. Les columnes són de caràcters de Python, no d'UTF-16.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from ..i18n import N_, _, ngettext
from . import canvia_tasca as ct
from . import dates
from . import tasques as tq
from .consulta_tasques import es_del_camp, suma_mesos
from .noms import normalitza
from .suggeriments import Suggeriment

CAMP, VALOR = "camp", "valor"
REPETICIO = "repeticio"

# Els camps que tenen valors per triar: (el de `SIGNES_DATA`, el de `Tasca`, el nom).
_DATES = (("venciment", "venciment", N_("Venciment")), ("programada", "programada", N_("Dia programat")),
          ("inici", "inici_previst", N_("Dia d'inici")))
_SIGNE = {camp: tq.SIGNES_DATA[camp][0] for camp, _a, _n in _DATES} | {REPETICIO: "🔁"}
_CAMP_DE = {s: camp for camp, _a, _n in _DATES for s in tq.SIGNES_DATA[camp]} | {"🔁": REPETICIO}
_TOTS_ELS_SIGNES = "".join(tq.SIGNES_DATA.values()) + "".join(tq.SIGNES_PRIORITAT) + "🔁🏁🆔⛔"

DIES = (N_("dilluns"), N_("dimarts"), N_("dimecres"), N_("dijous"), N_("divendres"), N_("dissabte"), N_("diumenge"))
# El que entén Tasks, que només ho llegeix en anglès.
_REPETICIONS = (("every day", N_("cada dia")), ("every weekday", N_("cada dia feiner")),
                ("every week", N_("cada setmana")), ("every month", N_("cada mes")), ("every year", N_("cada any")))

_RE_CAMP = re.compile(r"(?<=[ \t]);((?:[^\W\d_]+(?: [^\W\d_]*)?)?)$")  # `;`, `;v`, `;prioritat al`
_RE_VALOR = re.compile(rf"([{''.join(_CAMP_DE)}])\ufe0f?( *)([^{_TOTS_ELS_SIGNES}]*)$")
_RE_AMB_DATA = re.compile(rf"([{''.join(s for s, c in _CAMP_DE.items() if c != REPETICIO)}])\ufe0f? *"
                          r"([0-9]{4}-[0-9]{2}-[0-9]{2})")
_RE_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_RE_NOMBRE = re.compile(r"([0-9]{1,3})(?: +(\w*))?$")
_RE_DIA_I_MES = re.compile(r"([0-9]{1,2})[/-]([0-9]{1,2})$")


@dataclass(frozen=True)
class Context:
    """Què es tria (`CAMP`, o el `VALOR` d'un `camp`), el tros de la línia que es reemplaça
    (`inici`, `fi`) i el que ja s'hi ha escrit."""
    fase: str
    inici: int
    fi: int
    text: str = ""
    camp: str = ""


def context(linia: str, columna: int, demanat: bool = False) -> Context | None:
    """On és el cursor d'una tasca, si s'hi ha de proposar res. Amb `demanat` (la drecera), els
    camps també sense `;`, i els dies sobre una data que ja hi és, per canviar-la."""
    m = tq.linia_de_tasca(linia)
    if m is None or columna < m.start("text"):
        return None
    abans = linia[:columna]
    if t := _RE_CAMP.search(abans):
        return Context(CAMP, t.start(), columna, t.group(1))
    if demanat:
        for d in _RE_AMB_DATA.finditer(linia):
            if d.start(1) < columna <= d.end(2):
                return Context(VALOR, d.start(2), d.end(2), "", _CAMP_DE[d.group(1)])
    if v := _RE_VALOR.search(abans):
        if not _RE_ISO.match(v.group(3)):  # amb la data sencera, ja està
            return Context(VALOR, v.start(3), columna, v.group(3), _CAMP_DE[v.group(1)])
    return Context(CAMP, columna, columna) if demanat else None


def _sense_el_que_s_escriu(linia: str, ctx: Context) -> str:
    """La línia sense el `;…`, i sense l'espai de més si era entre dos."""
    abans, despres = linia[: ctx.inici], linia[ctx.fi:]
    if ctx.fi > ctx.inici and abans.endswith(" ") and despres.startswith(" "):
        despres = despres[1:]
    return abans + despres


def _camps(linia: str, ctx: Context) -> list[Suggeriment]:
    """Els que la tasca encara no té."""
    t = ct.llegeix(_sense_el_que_s_escriu(linia, ctx))
    if t is None:
        return []
    res = [Suggeriment(f"{_SIGNE[camp]} {_(nom)}", "", (camp,), valor=camp) for camp, atribut, nom in _DATES
           if getattr(t, atribut) is None and not any(es_del_camp(d, atribut) for d in t.dates_dolentes)]
    if t.prioritat == tq.NORMAL:
        res += [Suggeriment(f"{s} {_(tq.NOMS_PRIORITATS[p])}", "", (s,), valor=s) for s, p in tq.SIGNES_PRIORITAT.items()]
    if not t.repeticio:
        res.append(Suggeriment(f"{_SIGNE[REPETICIO]} {_('Repetició')}", "", (REPETICIO,), valor=REPETICIO))
    return res


def _dia(nom: str, d: date) -> Suggeriment:
    dia = _(DIES[d.weekday()])
    return Suggeriment(nom, d.isoformat() if nom == dia else f"{dia}, {d.isoformat()}", (nom,), valor=d.isoformat())


def _d_aqui_a(n: int, avui: date) -> list[tuple[str, date]]:
    return [(ngettext("d'aquí a {} dia", "d'aquí a {} dies", n).format(n), avui + timedelta(days=n)),
            (ngettext("d'aquí a {} setmana", "d'aquí a {} setmanes", n).format(n), avui + timedelta(days=7 * n)),
            (ngettext("d'aquí a {} mes", "d'aquí a {} mesos", n).format(n), suma_mesos(avui, n))]


def _dates_escrites(text: str, avui: date) -> list[Suggeriment] | None:
    """Del que comença amb un nombre: `3` (dies, setmanes, mesos), `3 s`, `15/1`, `15/1/2027`,
    `15 de gener de 2027`. None si no hi comença."""
    if not text[:1].isdigit():
        return None
    res: list[Suggeriment] = []
    try:
        if m := _RE_NOMBRE.match(text):
            unitat = normalitza(m.group(2) or "")
            res = [_dia(nom, d) for nom, d in _d_aqui_a(int(m.group(1)), avui)
                   if normalitza(nom.split()[-1]).startswith(unitat)]
        elif m := _RE_DIA_I_MES.match(text):
            d = date(avui.year, int(m.group(2)), int(m.group(1)))
            res = [_dia(text, d if d >= avui else d.replace(year=avui.year + 1))]
        elif not re.match(r"[0-9]{4}", text) and _RE_ISO.fullmatch(iso := dates.iso(text) or ""):
            res = [_dia(text, date.fromisoformat(iso))]
    except (ValueError, OverflowError):  # una data que no existeix
        return []
    return res


def _dies(avui: date) -> list[Suggeriment]:
    res = [_dia(_(nom), avui + timedelta(days=n))
           for n, nom in enumerate((N_("avui"), N_("demà"), N_("demà passat")))]
    for n in range(1, 8):
        d = avui + timedelta(days=n)
        res.append(_dia(_(DIES[d.weekday()]), d))
    _un_dia, setmana, mes = _d_aqui_a(1, avui)
    return res + [_dia(*setmana), _dia(*_d_aqui_a(2, avui)[1]), _dia(*mes)]


def _casen(candidats: list[Suggeriment], text: str) -> list[Suggeriment]:
    """Els que comencen com `text` i, després, els que hi tenen una paraula que hi comença."""
    t = normalitza(text).strip()
    if not t:
        return candidats
    primers, altres = [], []
    for s in candidats:
        nom = re.sub(r"^\W+", "", normalitza(s.nom))
        if nom.startswith(t) or s.valor.startswith(t):
            primers.append(s)
        elif f" {t}" in nom:
            altres.append(s)
    return primers + altres


def proposa(linia: str, ctx: Context, avui: date) -> list[Suggeriment]:
    if ctx.fase == CAMP:
        return _casen(_camps(linia, ctx), ctx.text)
    if ctx.camp == REPETICIO:
        tots = [Suggeriment(_(nom), valor, (valor,), valor=valor) for valor, nom in _REPETICIONS]
        return [] if ctx.text.strip() in [s.valor for s in tots] else _casen(tots, ctx.text)
    escrites = _dates_escrites(ctx.text.strip(), avui)
    return _casen(_dies(avui), ctx.text) if escrites is None else escrites


def tria(linia: str, ctx: Context, s: Suggeriment) -> tuple[str, int]:
    """La línia amb `s` triat i on va el cursor. Un camp va sempre al final (abans del `^bloc`),
    on Tasks el llegeix, encara que el cursor sigui enmig de la descripció."""
    if ctx.fase == VALOR:
        espai = "" if linia[: ctx.inici].endswith(" ") else " "
        nova = linia[: ctx.inici] + espai + s.valor
        return nova + linia[ctx.fi:], len(nova)
    linia = _sense_el_que_s_escriu(linia, ctx).rstrip()
    if s.valor in tq.SIGNES_PRIORITAT:
        enmig = bool(linia[ctx.inici: ct.on_afegir(linia)].strip())
        nova = ct.posa_prioritat(linia, tq.SIGNES_PRIORITAT[s.valor])
        return nova, ctx.inici if enmig else ct.on_afegir(nova)
    on = ct.on_afegir(linia)
    abans = f"{linia[:on].rstrip()} {_SIGNE[s.valor]} "
    return abans + linia[on:], len(abans)
