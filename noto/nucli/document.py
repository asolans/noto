"""Un document Markdown: capçalera YAML i cos, sense perdre cap byte."""

from __future__ import annotations

from .capcalera import Capcalera, separa
from .text import detecta_salt, linies


class Document:
    def __init__(self, capcalera: Capcalera, cos: str, salt: str = "\n"):
        self.capcalera = capcalera
        self.cos = cos
        self.salt = salt

    @classmethod
    def de_text(cls, text: str) -> "Document":
        salt = detecta_salt(text)
        ls = linies(text)
        capcalera, primera = separa(ls, salt)
        return cls(capcalera, "".join(ls[primera:]), salt)

    def text(self) -> str:
        return self.capcalera.text() + self.cos

    @property
    def desplacament(self) -> int:
        """Posició del cos dins del text complet."""
        return len(self.capcalera.text())
