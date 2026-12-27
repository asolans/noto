"""El vault de recerca de cada projecte (`01 - Format.md`, §19 i §35).

És a `noto.json`, dins del projecte: `vault`, el camí relatiu al projecte, i `plantilles`, la
carpeta de plantilles de la recerca (§19 bis), relativa al vault (`""` vol dir cap; si no hi és,
es fa servir la d'Obsidian). A `.noto/estat.json`, `vault_cami` és el camí absolut on era: el
troba si s'ha mogut el projecte i no el vault.

`vaults.json`, a la carpeta de dades de Noto, només té el vault d'aquest ordinador quan el del
projecte no hi és (un projecte sincronitzat amb una altra màquina), i el dels projectes d'abans
de la 0.25.1 que encara no s'han tornat a obrir:

    {"projectes": {"/camí/del/projecte": "/camí/del/vault"},
     "plantilles": {"/camí/del/projecte": "Plantilles"}}
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..nucli import fitxer, noto_json
from .posicions import Posicions


class Vaults:
    def __init__(self, cami: Path, posicions: Posicions | None = None):
        self.cami = Path(cami)
        self._posicions = posicions or Posicions(self.cami.with_name("posicions.json"))
        self._dades: dict | None = None

    def _d_aqui(self) -> dict:
        if self._dades is None:
            try:
                dades = json.loads(self.cami.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                dades = {}
            self._dades = {k: dict(v) if isinstance(v := dades.get(k) if isinstance(dades, dict) else None, dict)
                           else {} for k in ("projectes", "plantilles")}
        return self._dades["projectes"]

    # -- el d'aquest ordinador (`vaults.json`)

    def velles(self, arrel) -> tuple[Path | None, str | None]:
        """El vault i la carpeta de plantilles que hi ha a `vaults.json` per al projecte."""
        vault = self._d_aqui().get(str(arrel))
        plantilles = self._dades["plantilles"].get(str(arrel))
        return (Path(vault) if isinstance(vault, str) and vault else None,
                plantilles if isinstance(plantilles, str) else None)

    def oblida_velles(self, arrel) -> None:
        self._d_aqui()
        trets = [self._dades[k].pop(str(arrel), None) for k in ("projectes", "plantilles")]
        if trets != [None, None]:
            self._desa()

    def el_fan_servir(self, vault) -> bool:
        """Si algun projecte que encara existeix el té a `vaults.json`."""
        return any(v == str(vault) and noto_json.es_projecte(p) for p, v in self._d_aqui().items())

    # -- el del projecte

    def _del_projecte(self, arrel) -> Path | None:
        """El que diu `noto.json`, si és aquí o, si no hi és, on hauria de ser."""
        m = self._posicions.dades(arrel)
        valor = m.get("vault") if m is not None else None
        if not isinstance(valor, str) or not valor:
            return None
        cami = noto_json.cami_absolut(valor, arrel)
        era = m.get("vault_cami")
        if not cami.is_dir() and isinstance(era, str) and Path(era).is_dir():
            return Path(era)
        return cami

    def de(self, arrel) -> Path | None:
        """El vault del projecte, si se n'ha triat un (encara que ara no hi sigui)."""
        cami = self._del_projecte(arrel)
        d_aqui = self.velles(arrel)[0]
        return d_aqui if cami is None or (d_aqui is not None and not cami.is_dir()) else cami

    def posa(self, arrel, vault: Path | None) -> None:
        """Si el del projecte no és en aquest ordinador, el triat es recorda només aquí: a
        l'altre, el del projecte continua valent."""
        m = self._posicions.dades(arrel)
        cami = self._del_projecte(arrel)
        if m is None or (vault is not None and cami is not None and not cami.is_dir()):
            if vault is None:
                self.oblida_velles(arrel)
            else:
                self._d_aqui()[str(arrel)] = str(vault)
                self._desa()
            return
        if vault is None:
            m.pop("vault", None)
            m.pop("vault_cami", None)
        else:
            m["vault"] = noto_json.cami_relatiu(vault, arrel)
            m["vault_cami"] = str(Path(vault).absolute())
        self._posicions.desa()
        self.oblida_velles(arrel)

    def _es_d_aqui(self, arrel) -> bool:
        """Si el vault que es fa servir és el de `vaults.json`."""
        d_aqui = self.velles(arrel)[0]
        return self._posicions.dades(arrel) is None or (d_aqui is not None and self.de(arrel) == d_aqui)

    def plantilles(self, arrel) -> str | None:
        """La carpeta de plantilles triada per al projecte (relativa al vault; `""`: cap), o None
        si no se n'ha triat cap (es fa servir la d'Obsidian)."""
        if self._es_d_aqui(arrel) and (valor := self.velles(arrel)[1]) is not None:
            return valor
        m = self._posicions.dades(arrel)
        valor = m.get("plantilles") if m is not None else None
        return valor if isinstance(valor, str) else None

    def posa_plantilles(self, arrel, carpeta: str | None) -> None:
        """`None`: la d'Obsidian; `""`: cap; si no, la carpeta, relativa al vault."""
        if self._es_d_aqui(arrel):
            taula, clau = self._dades["plantilles"], str(arrel)
        else:
            taula, clau = self._posicions.dades(arrel), "plantilles"
        if carpeta is None:
            taula.pop(clau, None)
        else:
            taula[clau] = carpeta
        self._posicions.desa()
        self._desa()

    def copia(self, origen, desti) -> None:
        """El projecte `desti` és una còpia d'`origen`: fa servir el mateix vault i les mateixes
        plantilles, encara que el camí relatiu ja no sigui el mateix."""
        m = self._posicions.dades(desti)
        cami = self._del_projecte(origen)
        if m is not None and cami is not None:
            m["vault"] = noto_json.cami_relatiu(cami, desti)
            if cami.is_dir():
                m["vault_cami"] = str(cami.absolute())
            self._posicions.desa()
        vault, plantilles = self.velles(origen)
        if vault is not None:
            self._dades["projectes"][str(desti)] = str(vault)
        if plantilles is not None:
            self._dades["plantilles"][str(desti)] = plantilles
        if vault is not None or plantilles is not None:
            self._desa()

    def _desa(self) -> None:
        dades = {k: v for k, v in self._dades.items() if v or k == "projectes"}
        try:
            self.cami.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.cami.with_name(self.cami.name + ".tmp")
            temporal.write_text(json.dumps(dades, ensure_ascii=False, indent=1) + "\n",
                                encoding="utf-8", newline="\n")
            fitxer.reintenta(os.replace, temporal, self.cami)
        except OSError:
            pass
