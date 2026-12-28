"""La sinopsi amb paràgrafs, en una sola línia del fitxer (`01 - Format.md`, §12 bis).

Al fitxer, els paràgrafs se separen amb `¶`, tant a la capçalera com al comentari d'una
escena, i el text continua sent d'una línia (P2), que Fàbula llegeix. Al comentari, on `;`
separa els camps, el punt i coma del text s'escriu `；` (U+FF1B). A la interfície, un
paràgraf per línia i `;`.
"""

from __future__ import annotations

import re

SEPARADOR = "¶"
PUNT_I_COMA = "；"  # el d'amplada completa: Fàbula el mostra i no hi talla el camp


def paragrafs(valor: str | None, escena: bool = False) -> list[str]:
    """Els paràgrafs d'una sinopsi, del fitxer o escrita a la interfície, sense els buits."""
    if escena:
        valor = (valor or "").replace(PUNT_I_COMA, ";")
    trossos = (" ".join(t.split()) for t in re.split(rf"[\r\n{SEPARADOR}\u2029]", valor or ""))
    return [t for t in trossos if t]


def per_mostrar(valor: str | None, escena: bool = False) -> str:
    """Del fitxer a un quadre de text: un paràgraf per línia."""
    return "\n".join(paragrafs(valor, escena))


def en_una_linia(valor: str | None, escena: bool = False) -> str:
    """Per a un camp d'una sola línia: amb `¶`, però amb el `;` normal."""
    return f" {SEPARADOR} ".join(paragrafs(valor, escena))


def per_desar(valor: str | None, escena: bool = False) -> str:
    """La forma del fitxer. La d'un valor que ja la té és la mateixa. `-->` tancaria el comentari
    d'una escena: hi va `→`."""
    text = en_una_linia(valor, escena)
    return text.replace(";", PUNT_I_COMA).replace("-->", "→") if escena else text
