"""On s'havia deixat d'escriure: el darrer document de cada projecte i el cursor de cada fitxer.

No és del projecte sinó de l'usuari, com els projectes recents: va a
`posicions.json`, a la carpeta de dades de Noto, i no dins del projecte, perquè
no se sincronitzi entre màquines ni toqui res que llegeixi Fàbula (P3). Si el
fitxer no es pot llegir o escriure, no passa res: s'obre com abans, al principi.

    {"projectes": {"/camí/del/projecte": {"darrer": "manuscrit/10-x.md",
                                          "cursors": {"manuscrit/10-x.md": 1234}}}}

El cursor és la posició en caràcters del text de l'editor. Es guarden com a molt
`MAX_PROJECTES` projectes i `MAX_FITXERS` fitxers per projecte; els que fa més
temps que no s'han fet servir surten primer.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..nucli import fitxer

MAX_PROJECTES = 50
MAX_FITXERS = 500


class Posicions:
    def __init__(self, cami: Path):
        self.cami = Path(cami)
        self._dades: dict | None = None

    def _projectes(self) -> dict:
        if self._dades is None:
            try:
                dades = json.loads(self.cami.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                dades = {}
            if not isinstance(dades, dict) or not isinstance(dades.get("projectes"), dict):
                dades = {"projectes": {}}
            self._dades = dades
        return self._dades["projectes"]

    def _projecte(self, arrel) -> dict:
        p = self._projectes().get(str(arrel))
        return p if isinstance(p, dict) else {}

    def darrer(self, arrel) -> str | None:
        """El document que hi havia obert quan es va deixar el projecte."""
        darrer = self._projecte(arrel).get("darrer")
        return darrer if isinstance(darrer, str) else None

    def cursor(self, arrel, relatiu: str) -> int | None:
        cursors = self._projecte(arrel).get("cursors")
        valor = cursors.get(relatiu) if isinstance(cursors, dict) else None
        return valor if isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0 else None

    def recorda(self, arrel, relatiu: str, cursor: int) -> None:
        """Apunta que `relatiu` és el darrer document del projecte, amb el cursor a `cursor`."""
        projectes = self._projectes()
        p = projectes.pop(str(arrel), None)
        if not isinstance(p, dict):
            p = {}
        cursors = p.get("cursors") if isinstance(p.get("cursors"), dict) else {}
        cursors.pop(relatiu, None)  # al final: és el més recent
        cursors[relatiu] = max(0, int(cursor))
        while len(cursors) > MAX_FITXERS:
            del cursors[next(iter(cursors))]
        p["darrer"], p["cursors"] = relatiu, cursors
        projectes[str(arrel)] = p
        while len(projectes) > MAX_PROJECTES:
            del projectes[next(iter(projectes))]
        self._desa()

    def mou(self, arrel, vell: str, nou: str) -> None:
        """`vell` (un fitxer o una carpeta, relatiu a `arrel`) ara és `nou`: les posicions dels
        fitxers que s'hi han mogut els segueixen, en el mateix ordre."""
        p = self._projecte(arrel)
        if not p:
            return
        trasllada = lambda r: nou + r[len(vell):] if r == vell or r.startswith(vell + "/") else r  # noqa: E731
        cursors = p.get("cursors")
        canviat = False
        if isinstance(cursors, dict):
            nous = {trasllada(r): c for r, c in cursors.items()}
            canviat = list(nous) != list(cursors)
            p["cursors"] = nous
        if isinstance(p.get("darrer"), str) and trasllada(p["darrer"]) != p["darrer"]:
            p["darrer"], canviat = trasllada(p["darrer"]), True
        if canviat:
            self._desa()

    def copia(self, origen, desti) -> None:
        """El projecte `desti` és una còpia d'`origen`: comença amb les mateixes posicions."""
        p = self._projecte(origen)
        if p:
            self._projectes()[str(desti)] = json.loads(json.dumps(p))
            self._desa()

    def _desa(self) -> None:
        try:
            self.cami.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.cami.with_name(self.cami.name + ".tmp")
            temporal.write_text(json.dumps(self._dades, ensure_ascii=False, indent=1), encoding="utf-8")
            fitxer.reintenta(os.replace, temporal, self.cami)
        except OSError:
            pass
