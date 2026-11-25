"""El vault de recerca de cada projecte (`01 - Format.md`, §19).

És de l'usuari, no del projecte, com les posicions: `vaults.json` a la carpeta de
dades de Noto. El camí d'un vault és diferent a cada màquina i a cada sistema, i
així no es toca res que llegeixi Fàbula (P3). Si el fitxer no es pot llegir o
escriure, no passa res: el projecte s'obre sense vault.

    {"projectes": {"/camí/del/projecte": "/camí/del/vault"}}
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..nucli import fitxer


class Vaults:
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

    def de(self, arrel) -> Path | None:
        """El vault del projecte, si se n'ha triat un (encara que ara no hi sigui)."""
        valor = self._projectes().get(str(arrel))
        return Path(valor) if isinstance(valor, str) and valor else None

    def posa(self, arrel, vault: Path | None) -> None:
        projectes = self._projectes()
        if vault is None:
            projectes.pop(str(arrel), None)
        else:
            projectes[str(arrel)] = str(vault)
        self._desa()

    def copia(self, origen, desti) -> None:
        """El projecte `desti` és una còpia d'`origen`: fa servir el mateix vault."""
        if (vault := self.de(origen)) is not None:
            self.posa(desti, vault)

    def _desa(self) -> None:
        try:
            self.cami.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.cami.with_name(self.cami.name + ".tmp")
            temporal.write_text(json.dumps(self._dades, ensure_ascii=False, indent=1) + "\n",
                                encoding="utf-8", newline="\n")
            fitxer.reintenta(os.replace, temporal, self.cami)
        except OSError:
            pass
