"""Recompte de paraules, el mateix a tot arreu (`01 - Format.md`, §7)."""

from __future__ import annotations

import re

from .enllacos import parteix
from .marques import BLOC_CODI, CODI, zones

_RE_PARAULA = re.compile(r"[^\W_]+(?:['’\-·][^\W_]+)*")

_SUBSTITUCIONS: list[tuple[re.Pattern, object]] = [
    # CriticMarkup: el text acceptat.
    (re.compile(r"\{\+\+(.*?)\+\+\}", re.S), r"\1"),
    (re.compile(r"\{--(.*?)--\}", re.S), ""),
    (re.compile(r"\{~~(.*?)~>(.*?)~~\}", re.S), r"\2"),
    (re.compile(r"\{==(.*?)==\}", re.S), r"\1"),
    (re.compile(r"\{>>(.*?)<<\}", re.S), ""),
    # Adjunts i imatges: no compten.
    (re.compile(r"!\[\[[^\[\]\n]*\]\]"), " "),
    (re.compile(r"!\[[^\]\n]*\]\([^)\n]*\)"), " "),
    # Enllaços: el text que es veu.
    (re.compile(r"\[\[([^\[\]\n]+?)\]\]"), lambda m: _visible(m.group(1))),
    (re.compile(r"\[([^\]\n]*)\]\([^)\n]*\)"), r"\1"),
    # Una adreça és una paraula.
    (re.compile(r"\b[a-z][a-z0-9+.\-]*://\S+", re.I), " x "),
    # Notes al peu: la marca no compta.
    (re.compile(r"\[\^[^\]\s]+\]:?"), " "),
    # Títols i separadors: la línia sencera.
    (re.compile(r"^[ \t]{0,3}#{1,6}(?:[ \t].*)?$", re.M), ""),
    (re.compile(r"^[ \t]{0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$", re.M), ""),
    # Una #etiqueta (també niada) és una paraula.
    (re.compile(r"(?<![\w#&])#[\w/\-]*[^\W\d_][\w/\-]*"), " x "),
]


def _visible(interior: str) -> str:
    desti, seccio, text = parteix(interior)
    if text is not None:
        return text
    return desti or (seccio or "")


def neteja(text: str) -> str:
    """El text que compta, amb els salts de línia al lloc."""
    parts: list[str] = []
    pos = 0
    for z in zones(text):
        parts.append(text[pos : z.inici])
        tros = text[z.inici : z.fi]
        if z.tipus == CODI:
            parts.append(" " + tros.strip("`") + " ")
        elif z.tipus == BLOC_CODI:
            parts.append("\n" * tros.count("\n"))
        else:
            parts.append(" " + "\n" * tros.count("\n"))
        pos = z.fi
    parts.append(text[pos:])
    net = "".join(parts)
    for patro, subst in _SUBSTITUCIONS:
        net = patro.sub(subst, net)
    return net


def compta(text: str) -> int:
    return len(_RE_PARAULA.findall(neteja(text)))
