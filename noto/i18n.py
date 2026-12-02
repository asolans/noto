"""Traducció dels textos de la interfície (P12).

Els textos del codi són en català; les traduccions són a
`noto/locale/<idioma>/LC_MESSAGES/noto.po`, amb el `.mo` compilat al costat
(`proves/eines/catalegs.py`).

L'idioma es tria una vegada, en arrencar i abans de crear cap finestra
(`posa_idioma`). `_` i `ngettext` el consulten a cada crida, però un text
traduït en importar un mòdul quedaria en l'idioma d'aquell moment: a nivell de
mòdul o de classe, els textos es marquen amb `N_` i es tradueixen on es fan
servir (`_(TEXT)`). Una prova ho comprova.
"""

from __future__ import annotations

import gettext
import os
from pathlib import Path

DOMINI = "noto"
CARPETA = Path(__file__).parent / "locale"
ORIGINAL = "ca"  # l'idioma dels textos del codi
SISTEMA = "sistema"

# Els idiomes de la interfície, amb el nom en el mateix idioma (per triar-lo sense entendre els altres).
IDIOMES = {"ca": "Català", "es": "Castellano"}

_traduccio: gettext.NullTranslations = gettext.NullTranslations()
_idioma = ORIGINAL


def _(text: str) -> str:
    return _traduccio.gettext(text)


def ngettext(singular: str, plural: str, n: int) -> str:
    return _traduccio.ngettext(singular, plural, n)


def N_(text: str) -> str:
    """Marca un text per traduir sense traduir-lo encara (es tradueix on es fa servir)."""
    return text


def idioma() -> str:
    """L'idioma de la interfície d'ara (`ca`, `es`…)."""
    return _idioma


def codi_curt(codi: str) -> str:
    """`es_ES.UTF-8`, `es-ES` o `es` → `es`."""
    return codi.replace("-", "_").split(".")[0].split("@")[0].split("_")[0].lower()


def tria(preferencia: str, del_sistema: list[str]) -> str:
    """L'idioma de la interfície: el de la preferència si n'hi ha traducció; amb
    `SISTEMA` (o una preferència desconeguda), el primer dels de l'escriptori que en tingui
    (`del_sistema`, en ordre de preferència) i, si cap, el català."""
    if preferencia in IDIOMES:
        return preferencia
    for codi in del_sistema:
        if codi_curt(codi) in IDIOMES:
            return codi_curt(codi)
    return ORIGINAL


def idiomes_de_l_entorn() -> list[str]:
    """Els idiomes de les variables d'entorn, com els mira gettext (per a la línia d'ordres)."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        if valor := os.environ.get(var):
            return [v for v in valor.split(":") if v and v not in ("C", "POSIX")]
    return []


def posa_idioma(codi: str) -> str:
    """Fa servir la traducció de `codi` (un dels `IDIOMES`; un altre, el català). Torna l'idioma posat."""
    global _traduccio, _idioma
    codi = codi if codi in IDIOMES else ORIGINAL
    if codi == ORIGINAL:
        _traduccio = gettext.NullTranslations()
    else:
        _traduccio = gettext.translation(DOMINI, localedir=CARPETA, languages=[codi], fallback=True)
    _idioma = codi
    return codi
