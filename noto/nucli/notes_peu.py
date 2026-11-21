"""Notes al peu de pandoc: la marca `[^1]` al text i la definició `[^1]: …`.

Inserir-ne una i saltar de la marca a la nota i de la nota al text
(`01 - Format.md`, §15). Sense Qt: posicions de Python en el text sencer del fitxer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .marques import zones

# Una definició comença una línia (fins a tres espais, com a pandoc).
_RE_DEFINICIO = re.compile(r"^ {0,3}\[\^(?P<etiqueta>[^\]\s]+)\]:[ \t]?", re.M)
_RE_MARCA = re.compile(r"\[\^(?P<etiqueta>[^\]\s]+)\]")
_RE_SAGNAT = re.compile(r"(?: {4}|\t)")


@dataclass(frozen=True)
class Marca:
    """Una marca `[^etiqueta]` al text."""

    etiqueta: str
    inici: int
    fi: int


@dataclass(frozen=True)
class Definicio:
    """Una definició `[^etiqueta]: text`, amb els paràgrafs sagnats que la continuen."""

    etiqueta: str
    inici: int  # el començament de la línia
    text: int  # on comença el text de la nota, després de `]: `
    fi: int  # el final del darrer caràcter que no és un salt de línia


@dataclass(frozen=True)
class Insercio:
    """Els trossos que s'han d'inserir (posicions del text vell, de més avançat a menys,
    per aplicar-los per ordre) i on queda el cursor al text nou."""

    trossos: tuple[tuple[int, str], ...]
    cursor: int


def _fora_de_codi(text: str):
    z = zones(text)
    return lambda pos: z.a(pos) is None


def definicions(text: str) -> list[Definicio]:
    fora = _fora_de_codi(text)
    defs = [m for m in _RE_DEFINICIO.finditer(text) if fora(m.start())]
    resultat = []
    for i, m in enumerate(defs):
        limit = defs[i + 1].start() if i + 1 < len(defs) else len(text)
        resultat.append(Definicio(m.group("etiqueta"), m.start(), m.end(), _fi_definicio(text, m.end(), limit)))
    return resultat


def _fi_definicio(text: str, pos: int, limit: int) -> int:
    """La definició continua fins a una línia buida seguida d'una que no és sagnada."""
    fi = text.find("\n", pos)
    fi = limit if fi < 0 or fi > limit else fi
    darrer = fi
    buida = False
    while fi < limit:
        seguent = text.find("\n", fi + 1)
        seguent = limit if seguent < 0 or seguent > limit else seguent
        linia = text[fi + 1 : seguent]
        if not linia.strip():
            buida = True
        elif buida and not _RE_SAGNAT.match(linia):
            break
        else:
            darrer, buida = seguent, False
        fi = seguent
    return len(text[:darrer].rstrip("\r\n"))


def marques(text: str) -> list[Marca]:
    """Les marques del text, sense les que comencen una definició ni les del codi."""
    fora = _fora_de_codi(text)
    inicis_def = {m.start("etiqueta") - 2 for m in _RE_DEFINICIO.finditer(text)}
    return [
        Marca(m.group("etiqueta"), m.start(), m.end())
        for m in _RE_MARCA.finditer(text)
        if m.start() not in inicis_def and fora(m.start())
    ]


def etiqueta_nova(text: str) -> str:
    """El número següent al més alt de les etiquetes numèriques del fitxer."""
    nums = [int(e) for e in _etiquetes(text) if e.isdigit()]
    return str(max(nums, default=0) + 1)


def _etiquetes(text: str) -> set[str]:
    return {m.etiqueta for m in marques(text)} | {d.etiqueta for d in definicions(text)}


def insereix(text: str, pos: int) -> Insercio:
    """Una nota nova: la marca a `pos` i la definició buida al final del fitxer, on
    queda el cursor per escriure-la."""
    etiqueta = etiqueta_nova(text)
    marca = f"[^{etiqueta}]"
    final, definicio = _definicio_al_final(text, etiqueta)
    pos = min(pos, final)  # a les línies buides del final, la marca va just abans de la nota
    dins = marca_a(text, pos)
    if dins is not None and dins.inici < pos < dins.fi:
        pos = dins.fi  # no es parteix una marca que ja hi era
    return Insercio(((final, definicio), (pos, marca)), final + len(marca) + len(definicio.rstrip("\n")))


def _definicio_al_final(text: str, etiqueta: str) -> tuple[int, str]:
    """On va la definició (al final del text, abans dels salts de línia finals) i el text
    que s'hi insereix. Les definicions seguides no porten línia buida entre elles."""
    final = len(text.rstrip())
    defs = definicions(text)
    if defs and defs[-1].fi >= final and not _RE_SAGNAT.match(_linia_de(text, final - 1)):
        abans = "\n"
    else:
        abans = "\n\n"
    despres = "" if "\n" in text[final:] else "\n"
    return final, f"{abans}[^{etiqueta}]: {despres}"


def _linia_de(text: str, pos: int) -> str:
    inici = text.rfind("\n", 0, pos) + 1
    fi = text.find("\n", pos)
    return text[inici : fi if fi >= 0 else len(text)]


def marca_a(text: str, pos: int) -> Marca | None:
    """La marca on és el cursor (també just abans o just després)."""
    for m in marques(text):
        if m.inici <= pos <= m.fi:
            return m
        if m.inici > pos:
            break
    return None


def definicio_a(text: str, pos: int) -> Definicio | None:
    for d in definicions(text):
        if d.inici <= pos <= max(d.fi, d.text):
            return d
    return None


@dataclass(frozen=True)
class Salt:
    """On s'ha d'anar (`posicio`), o la definició que cal crear (`insercio`)."""

    posicio: int | None = None
    insercio: Insercio | None = None
    etiqueta: str = ""
    a_la_nota: bool = True  # cap a la nota (o de tornada al text)


def salta(text: str, pos: int) -> Salt | None:
    """Des d'una marca, al text de la seva nota (si no en té, se'n crea la definició);
    des d'una nota, de tornada al text, just després de la primera marca que la cita.
    `None` si el cursor no és ni en una marca ni en una nota (o la nota no es cita enlloc)."""
    d = definicio_a(text, pos)
    if d is not None:
        m = next((m for m in marques(text) if m.etiqueta == d.etiqueta), None)
        return Salt(posicio=m.fi, etiqueta=d.etiqueta, a_la_nota=False) if m else None
    m = marca_a(text, pos)
    if m is None:
        return None
    d = next((d for d in definicions(text) if d.etiqueta == m.etiqueta), None)
    if d is not None:
        return Salt(posicio=d.text, etiqueta=m.etiqueta)
    final, definicio = _definicio_al_final(text, m.etiqueta)
    ins = Insercio(((final, definicio),), final + len(definicio.rstrip("\n")))
    return Salt(insercio=ins, etiqueta=m.etiqueta)


def renumera(text: str) -> str:
    """Les notes numèriques, 1, 2, 3… per l'ordre en què se citen al text (les que no
    se citen enlloc, després). Les etiquetes amb nom (`[^font]`) no es toquen. Si les
    definicions són totes seguides al final, també s'hi posen en aquest ordre."""
    refs, defs = marques(text), definicions(text)
    ordre: list[str] = []
    for e in [m.etiqueta for m in refs] + [d.etiqueta for d in defs]:
        if e.isdigit() and e not in ordre:
            ordre.append(e)
    nova = {e: str(i) for i, e in enumerate(ordre, 1)}
    canvis = [(m.inici, m.fi, f"[^{nova[m.etiqueta]}]") for m in refs if m.etiqueta in nova]
    for d in defs:
        if d.etiqueta in nova:
            obre = text.index("[^", d.inici)
            canvis.append((obre, obre + len(d.etiqueta) + 3, f"[^{nova[d.etiqueta]}]"))
    nou = _aplica(text, canvis)
    return _ordena_definicions(nou)


def _aplica(text: str, canvis: list[tuple[int, int, str]]) -> str:
    for inici, fi, tros in sorted(canvis, reverse=True):
        text = text[:inici] + tros + text[fi:]
    return text


def _ordena_definicions(text: str) -> str:
    """Ordena les definicions numèriques si fan un sol bloc al final del text."""
    defs = definicions(text)
    if len(defs) < 2 or not all(d.etiqueta.isdigit() for d in defs):
        return text
    final = len(text.rstrip())
    if defs[-1].fi < final:
        return text
    for a, b in zip(defs, defs[1:]):
        if text[a.fi : b.inici].strip():
            return text  # hi ha text entremig: no és un bloc
    separadors = [text[a.fi : b.inici] for a, b in zip(defs, defs[1:])]
    trossos = sorted(((int(d.etiqueta), text[d.inici : d.fi]) for d in defs), key=lambda t: t[0])
    bloc = trossos[0][1] + "".join(s + t for s, (_n, t) in zip(separadors, trossos[1:]))
    return text[: defs[0].inici] + bloc + text[defs[-1].fi :]
