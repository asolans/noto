"""Cada text, preparat un sol cop per a tot el que el llegeix sense índex (`01 - Format.md`, §32).

La cerca a tot el projecte (§16), les mencions (§28) i les etiquetes (§30) recorren el text
de tots els documents i de totes les notes del vault, que és a memòria. Cadascuna necessita
el text preparat: on comença el cos, les zones (codi, comentaris), els enllaços i el text
plegat per cercar. `Preparat` ho calcula la primera vegada que cal i ho guarda; `Preparats`
recorda el de cada document mentre el seu text no canvia, i el comparteixen tots.

No es copia el text: les posicions són sempre del text sencer o, les del cos (zones i
enllaços), a partir de `desplacament`.
"""

from __future__ import annotations

from typing import Iterable

from .camps import CampValor, de_capcalera
from .capcalera import Capcalera
from .cerca import Cercador, Opcions, plega
from .document import capcalera_de
from .enllacos import Enllac, a_la_capcalera, troba as troba_enllacos
from .marques import Zones, zones as calcula_zones


class Preparat:
    """Un text i el que se n'ha calculat (tot a mesura que cal)."""

    __slots__ = ("text", "_desplacament", "_camps", "_zones", "_enllacos", "_enllacos_capcalera",
                 "_plegats", "_cercadors")

    def __init__(self, text: str):
        self.text = text
        self._desplacament: int | None = None
        self._camps: list[CampValor] | None = None
        self._zones: Zones | None = None
        self._enllacos: list[Enllac] | None = None
        self._enllacos_capcalera: list[Enllac] | None = None
        self._plegats: dict[tuple[bool, bool], tuple[str, list[int] | None]] = {}
        self._cercadors: dict[Opcions, Cercador] = {}

    @property
    def capcalera(self) -> Capcalera:
        """La capçalera (no es guarda: només la fan servir les etiquetes, un cop). Llegir-la és
        el que costa: de passada, se'n guarda on acaba i els camps."""
        cap = capcalera_de(self.text)
        self._desplacament = len(cap.text())
        if self._camps is None:
            self._camps = de_capcalera(cap)
        return cap

    @property
    def camps(self) -> list[CampValor]:
        """Els camps de la capçalera, per a les consultes, les carpetes dinàmiques i la taula."""
        if self._camps is None:
            self.capcalera
        return self._camps

    @property
    def desplacament(self) -> int:
        """On comença el cos."""
        if self._desplacament is None:
            self.capcalera
        return self._desplacament

    def _prepara_cos(self) -> None:
        cos = self.text[self.desplacament:]  # una còpia que no es guarda
        self._zones = calcula_zones(cos)
        self._enllacos = troba_enllacos(cos, self._zones)

    @property
    def zones(self) -> Zones:
        """Les zones del cos, amb les posicions del cos."""
        if self._zones is None:
            self._prepara_cos()
        return self._zones

    @property
    def enllacos(self) -> list[Enllac]:
        """Els `[[…]]` del cos, amb les posicions del cos."""
        if self._enllacos is None:
            self._prepara_cos()
        return self._enllacos

    @property
    def enllacos_capcalera(self) -> list[Enllac]:
        """Els `[[…]]` de la capçalera (`font: "[[Parker 1972]]"`), amb les posicions del text
        sencer. A part dels del cos: només compten a les mencions (§28)."""
        if self._enllacos_capcalera is None:
            self._enllacos_capcalera = a_la_capcalera(self.text[:self.desplacament])
        return self._enllacos_capcalera

    def cercador(self, opcions: Opcions = Opcions()) -> Cercador:
        """Un cercador del text sencer. El text plegat depèn només de les majúscules i els
        accents: els cercadors que només canvien en la resta d'opcions el comparteixen."""
        c = self._cercadors.get(opcions)
        if c is None:
            k = (opcions.majuscules, opcions.accents)
            plegat = self._plegats.get(k)
            if plegat is None:
                plegat = self._plegats[k] = plega(self.text, opcions)
            c = self._cercadors[opcions] = Cercador(self.text, opcions, plegat)
        return c

    def prepara(self) -> None:
        """Tot el que se'n farà servir segur (per preparar-ho abans que calgui)."""
        self.zones
        self.enllacos_capcalera
        self.cercador()


class Preparats:
    """El `Preparat` de cada document (un `Element` o el `Path` d'una nota), mentre el text no
    canvia."""

    def __init__(self):
        self._cau: dict[object, Preparat] = {}

    def de(self, font: object, text: str) -> Preparat:
        p = self._cau.get(font)
        if p is None or not (p.text is text or p.text == text):
            p = self._cau[font] = Preparat(text)
        return p

    def te(self, font: object, text: str) -> bool:
        """Si el de `font` ja és preparat amb aquest text."""
        p = self._cau.get(font)
        return p is not None and (p.text is text or p.text == text)

    def oblida(self, vives: Iterable[object] | None = None) -> None:
        """Buida la memòria cau, o hi deixa només aquestes fonts."""
        if vives is None:
            self._cau.clear()
            return
        vives = set(vives)
        self._cau = {k: v for k, v in self._cau.items() if k in vives}

    def __len__(self) -> int:
        return len(self._cau)
