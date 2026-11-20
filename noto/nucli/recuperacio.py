"""Recuperació després d'una fallada (P4).

Mentre un document té canvis que no han arribat al disc, se'n guarda una
còpia en una carpeta de l'usuari, fora del projecte: un JSON llegible per
document, amb el projecte, el fitxer, el text i com era el fitxer del disc.
En desar o en tancar bé, s'esborra. Si en obrir un projecte n'hi ha, és que
Noto no es va tancar bé.

No va a `.noto/`, que és memòria cau i s'ha de poder esborrar sense perdre
res (P1), ni dins del projecte, perquè la sincronització no se l'endugui.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import fitxer

VERSIO = 1


@dataclass(frozen=True)
class Pendent:
    """Uns canvis sense desar d'una sessió que no es va tancar bé."""

    cami: Path  # el fitxer de recuperació
    arrel: Path
    relatiu: str
    text: str
    resum_disc: str | None  # el sha256 del fitxer quan es va obrir
    moment: datetime


class Recuperacio:
    def __init__(self, carpeta: Path):
        self.carpeta = Path(carpeta)

    @staticmethod
    def _arrel(arrel: Path) -> str:
        return str(Path(arrel).resolve())

    def _cami(self, arrel: Path, relatiu: str) -> Path:
        clau = hashlib.sha256(f"{self._arrel(arrel)}\0{relatiu}".encode()).hexdigest()[:24]
        return self.carpeta / f"{clau}.json"

    def desa(self, arrel: Path, relatiu: str, text: str, resum_disc: str | None,
             moment: datetime | None = None) -> Path:
        self.carpeta.mkdir(parents=True, exist_ok=True)
        cami = self._cami(arrel, relatiu)
        dades = {
            "versio": VERSIO,
            "projecte": self._arrel(arrel),
            "fitxer": relatiu,
            "moment": (moment or datetime.now()).isoformat(timespec="seconds"),
            "resum_disc": resum_disc,
            "text": text,
        }
        contingut = json.dumps(dades, ensure_ascii=False, indent=1) + "\n"
        fitxer.desa(cami, contingut, empremta=fitxer.empremta_actual(cami))
        return cami

    def esborra(self, arrel: Path, relatiu: str) -> None:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(self._cami(arrel, relatiu))

    def descarta(self, pendent: Pendent) -> None:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(pendent.cami)

    def pendents(self, arrel: Path) -> list[Pendent]:
        """Els canvis sense desar d'aquest projecte, del més antic al més nou."""
        if not self.carpeta.is_dir():
            return []
        propi = self._arrel(arrel)
        trobats = []
        for cami in self.carpeta.glob("*.json"):
            try:
                dades = json.loads(cami.read_text(encoding="utf-8"))
                if dades.get("projecte") != propi or dades.get("versio") != VERSIO:
                    continue
                trobats.append(Pendent(
                    cami, Path(arrel), str(dades["fitxer"]), str(dades["text"]),
                    dades.get("resum_disc"), datetime.fromisoformat(dades["moment"]),
                ))
            except (OSError, ValueError, KeyError, TypeError):
                continue  # un fitxer a mitges no ha d'impedir obrir el projecte
        return sorted(trobats, key=lambda p: p.moment)
