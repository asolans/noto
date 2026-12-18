"""Llegir una imatge de la xarxa (`01 - Format.md`, §6 bis; `00 - Principis.md`, P11).

Només amb les imatges visibles (el botó *imatges*), que fa de petició de l'usuari. Es llegeix
a la memòria i no es desa enlloc. Sense Qt: la interfície ho crida des d'un fil a part.
"""

from __future__ import annotations

import urllib.error
import urllib.request

from .. import __version__
from .imatges import es_de_la_xarxa

MIDA_MAXIMA = 10 * 1024 * 1024  # bytes: una imatge més gran no es llegeix
TEMPS_MAXIM = 15  # segons, per connectar i per cada lectura


class NoEsPotLlegir(Exception):
    pass


def llegeix(url: str, mida_maxima: int = MIDA_MAXIMA, temps: float = TEMPS_MAXIM) -> bytes:
    """Els bytes de la imatge de `url` (`http:` o `https:`), o NoEsPotLlegir. Sense galetes ni
    res de l'usuari: només el nom del programa (la Viquipèdia, per exemple, en demana un)."""
    if not es_de_la_xarxa(url):
        raise NoEsPotLlegir(f"no és una adreça http: {url}")
    peticio = urllib.request.Request(url.strip(), headers={"User-Agent": f"Noto/{__version__}"})
    try:
        with urllib.request.urlopen(peticio, timeout=temps) as resposta:
            llargada = resposta.headers.get("Content-Length")
            if llargada and llargada.isdigit() and int(llargada) > mida_maxima:
                raise NoEsPotLlegir(f"massa gran: {llargada} bytes")
            dades = resposta.read(mida_maxima + 1)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise NoEsPotLlegir(str(e)) from e
    if len(dades) > mida_maxima:
        raise NoEsPotLlegir("massa gran")
    return dades
