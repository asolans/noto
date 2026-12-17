"""Utilitats de text que conserven els bytes originals (P2, P3)."""

from __future__ import annotations

import re

RE_LINIA = _RE_LINIA = re.compile(r"[^\n]*\n|[^\n]+\Z")


def linies(text: str) -> list[str]:
    """Parteix el text en línies que conserven el salt (`\\n` o `\\r\\n`).

    `"".join(linies(t)) == t` per a qualsevol text. No fa servir
    `str.splitlines`, que també talla per caràcters com `\\x0c` o `\\u2028`.
    """
    return _RE_LINIA.findall(text)


def contingut(linia: str) -> str:
    """La línia sense el salt final."""
    return linia.rstrip("\r\n")


def salt_de(linia: str, per_defecte: str = "\n") -> str:
    """El salt amb què acaba una línia, o `per_defecte` si no en té."""
    if linia.endswith("\r\n"):
        return "\r\n"
    if linia.endswith("\n"):
        return "\n"
    return per_defecte


def detecta_salt(text: str, per_defecte: str = "\n") -> str:
    """El primer salt de línia del text (P2)."""
    i = text.find("\n")
    if i < 0:
        return per_defecte
    return "\r\n" if i > 0 and text[i - 1] == "\r" else "\n"
