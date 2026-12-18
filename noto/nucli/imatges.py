"""Mida de les imatges `![[…]]` i `![](…)` que l'editor mostra sota la línia (`01 - Format.md`, §6 bis).

Sense Qt: l'editor hi passa la mida natural de la imatge, l'amplada de la columna de text i
l'alçada màxima, i en rep la mida en píxels de pantalla (lògics).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote

_RE_MIDA = re.compile(r"^\s*(\d{1,5})(?:\s*x\s*(\d{1,5}))?\s*$")


def mida_demanada(text: str | None) -> tuple[int | None, int | None]:
    """La mida escrita després de `|`, com a Obsidian: `200` (amplada) o `200x100` (amplada i
    alçada). Qualsevol altra cosa (un text alternatiu) no en demana cap: `(None, None)`."""
    if text is None or not (m := _RE_MIDA.match(text)):
        return None, None
    amplada = int(m.group(1)) or None
    alcada = int(m.group(2)) if m.group(2) else None
    return amplada, alcada or None


def encaixa(
    natural: tuple[float, float],
    demanada: tuple[int | None, int | None],
    amplada_maxima: float,
    alcada_maxima: float,
) -> tuple[int, int] | None:
    """La mida amb què es pinta la imatge, sempre amb les proporcions de l'original.

    1. De partida, la mida natural (un píxel de la imatge, un de la pantalla), o la demanada:
       només l'amplada, i l'alçada en proporció; amplada i alçada, la imatge més gran que hi
       cap. Una mida demanada pot fer-la més gran que l'original.
    2. Si és més ampla que la columna de text (`amplada_maxima`), s'hi redueix: no surt mai
       dels marges.
    3. Si és més alta que `alcada_maxima` (una part de la finestra), també s'hi redueix, perquè
       sempre es pugui veure sencera.

    None si no es pot pintar (sense mida, o sense lloc).
    """
    w0, h0 = natural
    if w0 <= 0 or h0 <= 0 or amplada_maxima < 1 or alcada_maxima < 1:
        return None
    w_dem, h_dem = demanada
    if w_dem and h_dem:
        escala = min(w_dem / w0, h_dem / h0)
    elif w_dem:
        escala = w_dem / w0
    elif h_dem:
        escala = h_dem / h0
    else:
        escala = 1.0
    escala = min(escala, amplada_maxima / w0, alcada_maxima / h0)
    return max(1, int(w0 * escala)), max(1, int(h0 * escala))


def esquerra(amplada_columna: float, amplada: int) -> float:
    """On comença la imatge, des del marge esquerre del text: centrada a la columna. Una que
    l'omple (`encaixa` l'hi ha reduït) va, doncs, d'un marge a l'altre."""
    return max(0.0, (amplada_columna - amplada) / 2)


# -- imatges de Markdown, `![text](destí)` (§6 bis): locals o de la xarxa

# `![text](destí)`, `![text](<destí amb espais>)` i amb títol (`![text](destí "títol")`).
_RE_MARKDOWN = re.compile(
    r"!\[(?P<text>[^\[\]\n]*)\]\(\s*(?:<(?P<angles>[^<>\n]+)>|(?P<desti>(?:[^\s()<>]|\([^\s()<>]*\))+))"
    r"(?:\s+[\"'(][^\n]*?[\"')])?\s*\)")
_RE_XARXA = re.compile(r"https?://\S+", re.I)


@dataclass(frozen=True, slots=True)
class ImatgeMarkdown:
    inici: int
    fi: int
    desti: str  # tal com és escrit (una adreça, o un camí amb `%20`…)
    text: str  # el text alternatiu; la mida, després de l'últim `|` (com a Obsidian)

    @property
    def mida(self) -> str | None:
        """El que hi ha després de l'últim `|` del text (`![foto|200](…)`), per a `mida_demanada`."""
        return self.text.rpartition("|")[2] if "|" in self.text else None

    @property
    def de_la_xarxa(self) -> bool:
        return es_de_la_xarxa(self.desti)


def es_de_la_xarxa(desti: str) -> bool:
    """Si la imatge es llegeix de la xarxa: una adreça `http:` o `https:`."""
    return bool(_RE_XARXA.fullmatch(desti.strip()))


def markdown(linia: str) -> list[ImatgeMarkdown]:
    """Les imatges `![text](destí)` d'una línia, en ordre. Sense mirar les zones (codi,
    capçalera): és per al que l'editor ja ha decidit que és text."""
    return [ImatgeMarkdown(m.start(), m.end(), m.group("angles") or m.group("desti"), m.group("text"))
            for m in _RE_MARKDOWN.finditer(linia)]


def cami_local(desti: str) -> str:
    """El camí d'una imatge local tal com és al disc: sense els `%20` de Markdown."""
    return unquote(desti.strip())
