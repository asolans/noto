"""El que Noto recorda de cada projecte: composicions, consultes i taules desades, on s'havia
deixat d'escriure…

Viu dins del projecte (`noto.json` i `.noto/estat.json`; `noto/nucli/noto_json.py` i
`01 - Format.md`, §35), perquè el segueixi si es mou o es copia. El que hi ha de cada clau:

- `darrer`, el darrer document del projecte, i `cursors`, la posició en caràcters a cada fitxer.
- `darrer_vault`, si el darrer document que s'hi va escriure era una nota del vault.
- `vaults`, per nom de vault, els `cursors`, les `pagines` i el `darrer` dels seus fitxers. De
  cada PDF o imatge, la pàgina (0, la primera), on era dins de la pàgina (fracció de l'alçada)
  i el zoom (null: ajusta a l'amplada).
- `consulta`, el que hi havia al panell de consulta: un element del projecte o, amb `vault`, un
  fitxer del vault, i per a un text, `posicio`, el primer caràcter que es veia.
- `composicions`, les que l'usuari ha desat (Visualitza → Composició), una llista de diccionaris
  amb `nom`, i `composicio_actual`, el nom de la darrera que s'ha fet servir (desat o restaurat).
  De cadascuna: el document obert (`document`, amb `relatiu` i `vault`, i `cursor` i `dalt`, el
  primer caràcter que es veia), el panell de consulta (`consulta`, com l'altra, amb `pagina`,
  `dins` i `zoom` si és un PDF o una imatge), les mides dels divisors (`divisor`, `centre`) i on
  és el panell (`consulta_a_sota`, `consulta_primer`), els laterals (`esquerra` i `dret`, amb
  `panell` i `visible`) i què hi ha al centre (`vista`: `editor`, `outliner` o `taula`; amb la
  taula, `taula`, com una de desada). Noto només hi comprova els tipus que fa servir.
- `mode_recerca` (només si és cert): el projecte s'obre amb la part literària amagada.
- `tasques`, les opcions del panell de tasques que no són les de partida: `ambit` (`vault`, `tot`
  o `carpeta:Fonts`, relativa al vault) i `sense_data` (fals si no es veuen les que no en tenen).
- `consultes` (`cerca_projecte.ConsultaDesada`, §16 bis) i `taules` (`taula.TaulaDesada`, §16 quater).
- `punts`, els punts de llibre dels PDF (`punts.Punt`, §38).

A `posicions.json`, a la carpeta de dades de Noto, només hi queda el document cedit a la Pi (`pi`,
`pi_cancellades`), que n'hi ha un per a tot Noto. Fins a la 0.25.0 hi era tot, per camí del
projecte: en obrir un projecte, `importa` ho passa a dins (`projectes`, `consultes`, `taules`). El
d'una carpeta que ja no hi és s'hi queda.

Es guarden com a molt `MAX_FITXERS` fitxers (cursors i pàgines, cadascun) per projecte i per
vault; els que fa més temps que no s'han fet servir surten primer.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from ..i18n import _
from ..nucli import fitxer, noto_json, punts
from ..nucli.cerca_projecte import desa_consulta, nom_desada, suprimeix_consulta
from ..nucli.taula import PREFIX_CARPETA, carpeta_de

MAX_PROJECTES = 50
MAX_FITXERS = 500


@dataclass
class Composicio:
    """Una composició desada: el nom (amb seccions, com el de les consultes) i què s'hi recorda."""
    nom: str
    dades: dict


class Posicions:
    def __init__(self, cami: Path):
        self.cami = Path(cami)
        self._dades: dict | None = None
        self._desat = ""  # el `posicions.json` tal com es va llegir o desar
        self._magatzems: dict[str, noto_json.DadesDelProjecte] = {}
        self._obert: str | None = None  # el projecte obert: els fitxers del vault s'hi apunten
        self.avisa = lambda: None  # quan no s'ha pogut escriure al projecte

    def dades(self, arrel) -> noto_json.DadesDelProjecte | None:
        """Les dades de dins del projecte, posades al dia, o None si `arrel` no n'és cap."""
        clau = str(arrel)
        m = self._magatzems.get(clau)
        if m is None:
            if not noto_json.es_projecte(arrel):
                return None
            m = self._magatzems[clau] = noto_json.DadesDelProjecte(arrel)
        m.refresca()
        return m

    def _del_vault(self, arrel, crea: bool) -> dict | None:
        """Si `arrel` no és el projecte obert, és el d'un vault: el que se'n recorda al projecte."""
        if self._obert is None or str(arrel) == self._obert or (m := self.dades(self._obert)) is None:
            return None
        return m.del_vault(Path(arrel).name, crea)

    def obre(self, arrel, vaults=None) -> bool:
        """`arrel` és el projecte obert. Hi passa el que se'n recordava a la carpeta de dades de
        Noto. Fals si no s'hi ha pogut escriure o el seu `noto.json` no s'entén."""
        self._magatzems.clear()
        self._obert = str(arrel)
        m = self.dades(arrel)
        if m is None:
            return True
        be = self.importa(arrel, vaults)
        return be and not m.config.malmes

    def importa(self, arrel, vaults=None) -> bool:
        """Passa a dins del projecte el que hi havia a `posicions.json` i a `vaults.json`, i ho
        treu d'allà només si s'ha comprovat que és al disc. El que ja hi ha al projecte mana; de
        les llistes amb nom (composicions, consultes, taules), s'hi afegeixen les que falten
        (`_afegeix_desades`)."""
        clau, m = str(arrel), self.dades(arrel)
        vell = self._projectes().get(clau)
        vell = dict(vell) if isinstance(vell, dict) else {}
        for llista in ("consultes", "taules"):
            if desades := self._desades_velles(llista, arrel):
                vell[llista] = desades
        vault, plantilles = vaults.velles(arrel) if vaults is not None else (None, None)
        if not vell and vault is None and plantilles is None:
            return True
        unica = vell.pop("composicio", None)  # la d'abans, que era única i sense nom
        if isinstance(unica, dict):
            totes = vell.get("composicions")
            vell["composicions"] = [{**unica, "nom": _("Composició")}, *(totes if isinstance(totes, list) else [])]
        if isinstance(coberta := vell.get("coberta_epub"), str) and coberta:
            vell["coberta_epub"] = noto_json.cami_relatiu(coberta, arrel)
        for k, valor in json.loads(json.dumps(vell)).items():
            hi_es = m.get(k)
            if hi_es is None:
                m[k] = valor
            elif k in ("composicions", "consultes", "taules") and isinstance(hi_es, list) and isinstance(valor, list):
                _afegeix_desades(hi_es, valor)
        if vault is None:
            if plantilles is not None and m.get("plantilles") is None:
                m["plantilles"] = plantilles
        else:
            if m.get("vault") is None:
                m["vault"] = noto_json.cami_relatiu(vault, arrel)
                m["vault_cami"] = str(vault)
                if plantilles is not None:
                    m["plantilles"] = plantilles
            del_vault = self._projectes().get(str(vault))
            if isinstance(del_vault, dict) and not noto_json.es_projecte(vault):
                desti = m.del_vault(Path(vault).name, crea=True)
                for k, valor in json.loads(json.dumps(del_vault)).items():
                    desti.setdefault(k, valor)
        if not m.desa() or not m.es_al_disc():
            return False
        self._projectes().pop(clau, None)
        for llista in ("consultes", "taules"):
            if isinstance(self._dades.get(llista), dict):
                self._dades[llista].pop(clau, None)
                if not self._dades[llista]:
                    del self._dades[llista]
        if vaults is not None:
            # Si el del projecte mana i no és aquí, el d'aquest ordinador es conserva.
            if vault is None or noto_json.cami_absolut(str(m["vault"]), arrel) == Path(os.path.normpath(vault)):
                vaults.oblida_velles(arrel)
            if vault is not None and not vaults.el_fan_servir(vault):
                self._projectes().pop(str(vault), None)
        self.desa()
        return True

    def _projectes(self) -> dict:
        if self._dades is None:
            try:
                self._desat = self.cami.read_text(encoding="utf-8")
                dades = json.loads(self._desat)
            except (OSError, ValueError):
                dades = {}
            if not isinstance(dades, dict) or not isinstance(dades.get("projectes"), dict):
                dades = {"projectes": {}}
            self._dades = dades
        return self._dades["projectes"]

    def _projecte(self, arrel):
        if (m := self._del_vault(arrel, crea=False)) is not None or (m := self.dades(arrel)) is not None:
            return m
        p = self._projectes().get(str(arrel))
        return p if isinstance(p, dict) else {}

    def darrer(self, arrel) -> str | None:
        """El document que hi havia obert quan es va deixar el projecte."""
        darrer = self._projecte(arrel).get("darrer")
        return darrer if isinstance(darrer, str) else None

    def recents(self, arrel) -> list[str]:
        """Els documents d'`arrel` que s'han obert (relatius), del més recent al més antic."""
        cursors = self._projecte(arrel).get("cursors")
        return [r for r in reversed(cursors) if isinstance(r, str)] if isinstance(cursors, dict) else []

    def cursor(self, arrel, relatiu: str) -> int | None:
        cursors = self._projecte(arrel).get("cursors")
        valor = cursors.get(relatiu) if isinstance(cursors, dict) else None
        return valor if isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0 else None

    def darrer_vault(self, projecte) -> str | None:
        """La nota del vault (relativa al vault) si va ser el darrer document del projecte."""
        darrer = self._projecte(projecte).get("darrer_vault")
        return darrer if isinstance(darrer, str) else None

    def _per_escriure(self, arrel):
        """El que es recorda d'`arrel`, per canviar-ho. Si no és cap projecte ni n'hi ha cap
        d'obert, a `posicions.json`, al final (és la més recent), i les més velles fora."""
        if (m := self._del_vault(arrel, crea=True)) is not None or (m := self.dades(arrel)) is not None:
            return m
        projectes = self._projectes()
        p = projectes.pop(str(arrel), None)
        if not isinstance(p, dict):
            p = {}
        projectes[str(arrel)] = p
        while len(projectes) > MAX_PROJECTES:
            del projectes[next(iter(projectes))]
        return p

    @staticmethod
    def _apunta(p: dict, clau: str, relatiu: str, valor) -> None:
        taula = p.get(clau) if isinstance(p.get(clau), dict) else {}
        taula.pop(relatiu, None)  # al final: és el més recent
        taula[relatiu] = valor
        while len(taula) > MAX_FITXERS:
            del taula[next(iter(taula))]
        p[clau] = taula

    def recorda(self, arrel, relatiu: str, cursor: int, projecte=None) -> None:
        """Apunta que `relatiu` és el darrer document d'`arrel`, amb el cursor a `cursor`.
        Amb `projecte` (el projecte obert), també s'hi apunta si era una nota del vault
        (`arrel` és el vault) o no."""
        p = self._per_escriure(arrel)
        self._apunta(p, "cursors", relatiu, max(0, int(cursor)))
        p["darrer"] = relatiu
        if projecte is not None:
            q = p if str(projecte) == str(arrel) else self._per_escriure(projecte)
            if q is p:
                q.pop("darrer_vault", None)
            else:
                q["darrer_vault"] = relatiu
        self.desa()

    def pagina(self, arrel, relatiu: str) -> tuple[int, float, float | None] | None:
        """On era el PDF o la imatge: (pàgina, fracció dins de la pàgina, zoom o None)."""
        pagines = self._projecte(arrel).get("pagines")
        d = pagines.get(relatiu) if isinstance(pagines, dict) else None
        if not isinstance(d, dict):
            return None
        pagina, dins, zoom = d.get("pagina"), d.get("dins"), d.get("zoom")
        if not isinstance(pagina, int) or isinstance(pagina, bool) or pagina < 0:
            return None
        dins = float(dins) if isinstance(dins, (int, float)) and not isinstance(dins, bool) else 0.0
        zoom = float(zoom) if isinstance(zoom, (int, float)) and not isinstance(zoom, bool) and zoom > 0 else None
        return pagina, max(-1.0, min(1.0, dins)), zoom

    def recorda_pagina(self, arrel, relatiu: str, pagina: int, dins: float, zoom: float | None) -> None:
        p = self._per_escriure(arrel)
        self._apunta(p, "pagines", relatiu, {"pagina": max(0, int(pagina)), "dins": round(float(dins), 4),
                                             "zoom": None if zoom is None else round(float(zoom), 4)})
        self.desa()

    def consulta(self, projecte) -> dict | None:
        """El que hi havia al panell de consulta: {"relatiu", "vault", "visible", "posicio"}."""
        d = self._projecte(projecte).get("consulta")
        if not isinstance(d, dict) or not isinstance(d.get("relatiu"), str):
            return None
        posicio = d.get("posicio")
        return {"relatiu": d["relatiu"], "vault": d.get("vault") is True, "visible": d.get("visible") is True,
                "posicio": posicio if isinstance(posicio, int) and not isinstance(posicio, bool)
                and posicio >= 0 else None}

    def recorda_consulta(self, projecte, dades: dict | None) -> None:
        """`dades` com les torna `consulta`; None, el panell era buit."""
        if dades is None and "consulta" not in self._projecte(projecte):
            return
        p = self._per_escriure(projecte)
        if dades is None:
            p.pop("consulta", None)
        else:
            p["consulta"] = {k: v for k, v in dades.items() if v is not None}
        self.desa()

    def mode_recerca(self, projecte) -> bool:
        """Si el projecte es va deixar en mode recerca (Visualitza → Mode recerca)."""
        return self._projecte(projecte).get("mode_recerca") is True

    def recorda_mode_recerca(self, projecte, actiu: bool) -> None:
        p = self._per_escriure(projecte)
        if actiu:
            p["mode_recerca"] = True
        else:
            p.pop("mode_recerca", None)
        self.desa()

    def tasques(self, projecte) -> dict:
        """Les opcions del panell de tasques (`PanellTasques.opcions`)."""
        d = self._projecte(projecte).get("tasques")
        return d if isinstance(d, dict) else {}

    def recorda_tasques(self, projecte, dades: dict) -> None:
        if dades == self.tasques(projecte):
            return
        p = self._per_escriure(projecte)
        if dades:
            p["tasques"] = dades
        else:
            p.pop("tasques", None)
        self.desa()

    def composicions(self, projecte) -> list[Composicio]:
        """Les composicions desades, en l'ordre en què es van crear, sense noms repetits."""
        p = self._projecte(projecte)
        resultat: dict[str, Composicio] = {}
        totes = p.get("composicions")
        if isinstance(p.get("composicio"), dict):  # la d'abans, que era única i sense nom
            totes = [{**p["composicio"], "nom": _("Composició")}, *(totes if isinstance(totes, list) else [])]
        for d in totes if isinstance(totes, list) else []:
            nom = nom_desada(d["nom"]) if isinstance(d, dict) and isinstance(d.get("nom"), str) else ""
            if nom:
                resultat.setdefault(nom.casefold(), Composicio(nom, {k: v for k, v in d.items() if k != "nom"}))
        return list(resultat.values())

    def composicio(self, projecte, nom: str | None = None) -> Composicio | None:
        """La que es diu `nom` o, sense, la darrera que s'ha fet servir."""
        totes = self.composicions(projecte)
        actual = self._projecte(projecte).get("composicio_actual") if nom is None else nom
        trobada = next((c for c in totes if isinstance(actual, str) and c.nom.casefold() == actual.casefold()), None)
        return trobada or (totes[-1] if totes and nom is None else None)

    def _recorda_composicions(self, projecte, totes: list[Composicio], actual: str | None) -> None:
        p = self._per_escriure(projecte)
        for clau in ("composicio", "composicions", "composicio_actual"):
            p.pop(clau, None)
        if totes:
            p["composicions"] = [{"nom": c.nom, **c.dades} for c in totes]
            if actual is not None:
                p["composicio_actual"] = actual
        self.desa()

    def recorda_composicio(self, projecte, nom: str, dades: dict) -> None:
        """Desa la composició `nom` (si ja hi és, la substitueix al seu lloc), que és la darrera."""
        self._recorda_composicions(projecte, desa_consulta(self.composicions(projecte), Composicio(nom, dades)), nom)

    def tria_composicio(self, projecte, nom: str) -> None:
        """`nom` és la darrera que s'ha fet servir."""
        if self._projecte(projecte).get("composicio_actual") != nom:
            self._recorda_composicions(projecte, self.composicions(projecte), nom)

    def canvia_nom_composicio(self, projecte, vell: str, nou: str) -> None:
        """Si n'hi ha una altra que es diu `nou`, la substitueix."""
        era = self.composicio(projecte)
        totes = [c for c in self.composicions(projecte)
                 if c.nom.casefold() == vell.casefold() or c.nom.casefold() != nou.casefold()]
        for c in totes:
            if c.nom.casefold() == vell.casefold():
                c.nom = nou
        actual = era.nom if era is not None else None
        if actual is not None and actual.casefold() == vell.casefold():
            actual = nou
        self._recorda_composicions(projecte, totes, actual)

    def suprimeix_composicio(self, projecte, nom: str) -> None:
        era = self.composicio(projecte)
        self._recorda_composicions(projecte, suprimeix_consulta(self.composicions(projecte), nom),
                                   era.nom if era is not None and era.nom.casefold() != nom.casefold() else None)

    def exclosos_compilacio(self, projecte) -> set[str]:
        """Els `id:` dels capítols que no es van triar en compilar (els nous hi van)."""
        d = self._projecte(projecte).get("compilacio_exclosos")
        return {x for x in d if isinstance(x, str)} if isinstance(d, list) else set()

    def recorda_exclosos_compilacio(self, projecte, ids: set[str]) -> None:
        self._per_escriure(projecte)["compilacio_exclosos"] = sorted(ids)
        self.desa()

    def coberta_epub(self, projecte) -> Path | None:
        """La imatge triada per a la coberta de l'EPUB del projecte (Compila el manuscrit)."""
        cami = self._projecte(projecte).get("coberta_epub")
        return noto_json.cami_absolut(cami, projecte) if isinstance(cami, str) and cami else None

    def recorda_coberta_epub(self, projecte, cami: Path | None) -> None:
        if cami is None:
            self._per_escriure(projecte).pop("coberta_epub", None)
        else:
            self._per_escriure(projecte)["coberta_epub"] = noto_json.cami_relatiu(cami, projecte)
        self.desa()

    def consultes(self, projecte) -> list:
        """Les consultes desades del projecte, tal com són al fitxer (una llista de diccionaris)."""
        return self._desades("consultes", projecte)

    def recorda_consultes(self, projecte, consultes: list[dict]) -> None:
        self._recorda_desades("consultes", projecte, consultes)

    def taules(self, projecte) -> list:
        """Les taules de resultats desades del projecte, com les consultes."""
        return self._desades("taules", projecte)

    def recorda_taules(self, projecte, taules: list[dict]) -> None:
        self._recorda_desades("taules", projecte, taules)

    def punts(self, projecte) -> list[punts.Punt]:
        """Els punts de llibre del projecte (§38)."""
        return punts.llegeix(self._desades("punts", projecte))

    def recorda_punts(self, projecte, tots: list[punts.Punt]) -> None:
        self._recorda_desades("punts", projecte, [p.a_dict() for p in tots])

    def _desades(self, clau: str, projecte) -> list:
        if (m := self.dades(projecte)) is None:
            return self._desades_velles(clau, projecte)
        llista = m.get(clau)
        return llista if isinstance(llista, list) else []

    def _desades_velles(self, clau: str, projecte) -> list:
        self._projectes()
        totes = self._dades.get(clau)
        llista = totes.get(str(projecte)) if isinstance(totes, dict) else None
        return llista if isinstance(llista, list) else []

    def _recorda_desades(self, clau: str, projecte, llista: list[dict]) -> None:
        totes, nom = self.dades(projecte), clau
        if totes is None:
            self._projectes()
            totes, nom = self._dades.get(clau), str(projecte)
            if not isinstance(totes, dict):
                totes = self._dades[clau] = {}
        if llista:
            totes[nom] = llista
        else:
            totes.pop(nom, None)
        self.desa()

    def a_la_pi(self) -> dict | None:
        """El document cedit a la Pi (mode esclau, `01 - Format.md`, §29), també després de
        tancar Noto: {"projecte", "cami", "titol"}, amb camins absoluts. Si encara no hi ha
        arribat, també "pendent", l'identificador de l'enviament (`pi.ordre_envia`)."""
        d = self._dades_pi()
        if not isinstance(d, dict) or not all(isinstance(d.get(k), str) for k in ("projecte", "cami", "titol")):
            return None
        return {k: d[k] for k in ("projecte", "cami", "titol", "pendent") if isinstance(d.get(k), str)}

    def _dades_pi(self):
        self._projectes()
        return self._dades.get("pi")

    def recorda_a_la_pi(self, dades: dict | None) -> None:
        """`dades` com les torna `a_la_pi`; None, ja no n'hi ha cap."""
        if dades is None and self._dades_pi() is None:
            return
        if dades is None:
            self._dades.pop("pi", None)
        else:
            self._dades["pi"] = {k: str(dades[k]) for k in ("projecte", "cami", "titol", "pendent") if dades.get(k)}
        self.desa()

    def cessio_cancellada(self, nom: str) -> str | None:
        """Si la darrera cessió del document que a la Pi es diu `nom` es va cancel·lar, el resum
        (SHA-256) del darrer text que n'havia arribat ("" si no se sap)."""
        self._projectes()
        totes = self._dades.get("pi_cancellades")
        resum = totes.get(nom) if isinstance(totes, dict) else None
        return resum if isinstance(resum, str) else None

    def recorda_cancellada(self, nom: str, resum: str | None) -> None:
        """None: el document hi ha tornat a anar, o el que hi havia ja ha arribat."""
        if resum is None and self.cessio_cancellada(nom) is None:
            return
        self._projectes()
        totes = self._dades.get("pi_cancellades")
        if not isinstance(totes, dict):
            totes = self._dades["pi_cancellades"] = {}
        if resum is None:
            del totes[nom]
        else:
            totes[nom] = resum
        self.desa()

    def mou(self, arrel, vell: str, nou: str, projecte=None) -> None:
        """`vell` (un fitxer o una carpeta, relatiu a `arrel`) ara és `nou`: les posicions dels
        fitxers que s'hi han mogut els segueixen, en el mateix ordre. Amb `projecte` (`arrel`
        és el seu vault), també el que el projecte n'apunta (darrer document, consulta i taules)."""
        trasllada = lambda r: nou + r[len(vell):] if r == vell or r.startswith(vell + "/") else r  # noqa: E731
        canviat = False
        p = self._projecte(arrel)
        for clau in ("cursors", "pagines"):
            taula = p.get(clau)
            if isinstance(taula, dict):
                nous = {trasllada(r): c for r, c in taula.items()}
                canviat |= list(nous) != list(taula)
                p[clau] = nous
        if isinstance(p.get("darrer"), str) and trasllada(p["darrer"]) != p["darrer"]:
            p["darrer"], canviat = trasllada(p["darrer"]), True
        q = self._projecte(projecte) if projecte is not None and str(projecte) != str(arrel) else {}
        if isinstance(q.get("darrer_vault"), str) and trasllada(q["darrer_vault"]) != q["darrer_vault"]:
            q["darrer_vault"], canviat = trasllada(q["darrer_vault"]), True
        composicions = [c for c in (q.get("composicio"), *(q["composicions"] if isinstance(q.get("composicions"), list)
                                                           else [])) if isinstance(c, dict)]
        for c in (q.get("consulta"), *(c.get(clau) for c in composicions for clau in ("document", "consulta"))):
            if isinstance(c, dict) and c.get("vault") is True and isinstance(c.get("relatiu"), str) \
                    and trasllada(c["relatiu"]) != c["relatiu"]:
                c["relatiu"], canviat = trasllada(c["relatiu"]), True
        # Les taules que cerquen en una carpeta, també les de les composicions.
        for t in [*self.taules(projecte), *(c.get("taula") for c in composicions)] if projecte is not None else []:
            carpeta = carpeta_de(t["ambit"]) if isinstance(t, dict) and isinstance(t.get("ambit"), str) else None
            if carpeta is not None and trasllada(carpeta) != carpeta:
                t["ambit"], canviat = PREFIX_CARPETA + trasllada(carpeta), True
        if projecte is not None and punts.trasllada(self._projecte(projecte).get("punts"), trasllada):
            canviat = True
        if canviat:
            self.desa()

    def copia(self, origen, desti) -> None:
        """El projecte `desti` és una còpia d'`origen` (la carpeta sencera, també `noto.json` i
        `.noto/`): els camins relatius a l'original s'hi refan."""
        m, n = self.dades(origen), self.dades(desti)
        if m is None or n is None:
            return
        # El que no s'ha pogut escriure a l'original només és a memòria.
        for k, valor in json.loads(json.dumps(dict(m))).items():
            n[k] = valor
        if (coberta := self.coberta_epub(origen)) is not None and not coberta.is_relative_to(Path(origen).absolute()):
            n["coberta_epub"] = noto_json.cami_relatiu(coberta, desti)
        punts.trasllada(n.get("punts"), lambda r: noto_json.cami_relatiu(noto_json.cami_absolut(r, origen), desti)
                        if not noto_json.cami_absolut(r, origen).is_relative_to(Path(origen).absolute()) else r, vault=False)
        self.desa()

    def desa(self) -> None:
        if not all([m.desa() for m in self._magatzems.values()]):
            self.avisa()
        if self._dades is None:
            return
        text = json.dumps(self._dades, ensure_ascii=False, indent=1)
        if text == self._desat:
            return
        try:
            self.cami.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.cami.with_name(self.cami.name + ".tmp")
            temporal.write_text(text, encoding="utf-8", newline="\n")
            fitxer.reintenta(os.replace, temporal, self.cami)
            self._desat = text
        except OSError:
            pass


def _afegeix_desades(llista: list, altres: list) -> None:
    """Afegeix a `llista` les desades d'`altres` que no hi són. Una de diferent amb el mateix nom
    (la d'un altre ordinador) hi va amb un número al darrere: no se'n perd cap."""
    for d in altres:
        nom = _nom(d)
        if not nom or d in llista:
            continue
        noms, n, nou = {_nom(x) for x in llista}, 2, d
        while _nom(nou) in noms:
            nou, n = {**d, "nom": f"{nom_desada(d['nom'])} {n}"}, n + 1
            if {**nou, "nom": None} in [{**x, "nom": None} for x in llista
                                        if isinstance(x, dict) and _nom(x) == _nom(nou)]:
                break  # ja s'hi havia afegit
        else:
            llista.append(nou)


def _nom(desada) -> str | None:
    nom = desada.get("nom") if isinstance(desada, dict) else None
    return nom_desada(nom).casefold() if isinstance(nom, str) else None
