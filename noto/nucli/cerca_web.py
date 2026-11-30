"""Cerca a Internet el text seleccionat (`01 - Format.md`, §23).

Els cercadors són una llista de línies «Nom = adreça», on `%s` és el lloc del text
cercat. Les línies que no s'entenen es deixen estar: una preferència mal escrita no
ha d'impedir cercar amb les altres.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlsplit

MARCA = "%s"
# Prou per a una frase o una cita curta; una selecció més llarga es talla per una paraula.
LLARGADA_MAXIMA = 300

CERCADORS_PER_DEFECTE = "\n".join((
    "DuckDuckGo = https://duckduckgo.com/?q=%s",
    "Google = https://www.google.com/search?q=%s",
    "Google Llibres = https://www.google.com/search?tbm=bks&q=%s",
    "Viquipèdia = https://ca.wikipedia.org/w/index.php?search=%s",
    "Wikipedia (anglès) = https://en.wikipedia.org/w/index.php?search=%s",
    "Viccionari = https://ca.wiktionary.org/w/index.php?search=%s",
))


@dataclass(frozen=True)
class Cercador:
    nom: str
    plantilla: str  # l'adreça, amb `%s` on va el text

    def url(self, text: str) -> str:
        return self.plantilla.replace(MARCA, quote(consulta(text), safe=""))


def es_plantilla_valida(plantilla: str) -> bool:
    """Una adreça http o https amb lloc i amb `%s`."""
    parts = urlsplit(plantilla)
    return parts.scheme in ("http", "https") and bool(parts.netloc) and MARCA in plantilla


def llegeix(text: str) -> list[Cercador]:
    """Els cercadors d'un text «Nom = adreça» per línia, en l'ordre en què hi són.

    Es deixen estar les línies buides, les que comencen amb `#`, les que no tenen nom
    i les que no tenen una adreça vàlida (`es_plantilla_valida`). Un nom repetit es
    queda amb la primera adreça."""
    cercadors: list[Cercador] = []
    vistos: set[str] = set()
    for linia in text.splitlines():
        linia = linia.strip()
        if not linia or linia.startswith("#") or "=" not in linia:
            continue
        # L'adreça pot dur «=» (q=%s): es parteix pel primer.
        nom, plantilla = (p.strip() for p in linia.split("=", 1))
        if not nom or not es_plantilla_valida(plantilla) or nom.casefold() in vistos:
            continue
        vistos.add(nom.casefold())
        cercadors.append(Cercador(nom, plantilla))
    return cercadors


def consulta(text: str) -> str:
    """El text que es cerca: els espais i els salts de línia (també els de paràgraf de
    Qt, U+2029) es tornen un sol espai, i un text massa llarg es talla per una paraula."""
    net = " ".join(text.split())
    if len(net) <= LLARGADA_MAXIMA:
        return net
    tall = net.rfind(" ", 0, LLARGADA_MAXIMA + 1)
    return net[:tall if tall > 0 else LLARGADA_MAXIMA]
