"""Un document Markdown: capçalera YAML i cos, sense perdre cap byte."""

from __future__ import annotations

from .capcalera import DELIMITADOR, TANCAMENTS, Capcalera, separa
from .text import RE_LINIA, contingut, detecta_salt, linies


def capcalera_de(text: str) -> Capcalera:
    """La capçalera del text, la mateixa que `Document.de_text(text).capcalera`, sense partir
    en línies tot el cos (per als que només la volen, o només el `desplacament`)."""
    salt = detecta_salt(text)
    if not text.startswith(DELIMITADOR):
        return Capcalera([], salt)
    ls: list[str] = []
    for m in RE_LINIA.finditer(text):
        ls.append(m.group())
        if len(ls) > 1 and contingut(ls[-1]) in TANCAMENTS:
            break
    return separa(ls, salt)[0]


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
