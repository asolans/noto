"""On s'havia deixat d'escriure: el darrer document de cada projecte i el cursor de cada fitxer.

No és del projecte sinó de l'usuari, com els projectes recents: va a
`posicions.json`, a la carpeta de dades de Noto, i no dins del projecte, perquè
no se sincronitzi entre màquines ni toqui res que llegeixi Fàbula (P3). Si el
fitxer no es pot llegir o escriure, no passa res: s'obre com abans, al principi.

    {"projectes": {"/camí/del/projecte": {"darrer": "manuscrit/10-x.md",
                                          "cursors": {"manuscrit/10-x.md": 1234},
                                          "darrer_vault": "Fonts/Llibre.md",
                                          "consulta": {"relatiu": "Fonts/Article.pdf", "vault": true,
                                                       "visible": true, "posicio": 0}},
                   "/camí/del/vault": {"darrer": "Fonts/Llibre.md",
                                       "cursors": {"Fonts/Llibre.md": 87},
                                       "pagines": {"Fonts/Article.pdf":
                                                   {"pagina": 12, "dins": 0.4, "zoom": null}}}}}

El cursor és la posició en caràcters del text de l'editor. Les notes del vault es
guarden amb la clau del vault (`element.arrel`); el projecte només apunta, amb
`darrer_vault`, que el darrer document que s'hi va escriure era una nota del vault.
`consulta` és el que hi havia al panell de consulta: un element del projecte o, amb
`vault`, un fitxer del vault, i per a un text, `posicio`, el primer caràcter que es
veia. De cada PDF o imatge es recorda la pàgina (0, la primera), on era dins de la
pàgina (fracció de l'alçada) i el zoom (null: ajusta a l'amplada).

`composicions` són les que l'usuari ha desat (Visualitza → Composició) per tornar-hi, una llista
de diccionaris amb `nom`, i `composicio_actual`, el nom de la darrera que s'ha fet servir (desat
o restaurat). Fins a la 0.24.0 n'hi havia una de sola, `composicio`, sense nom: es llegeix com la
primera de la llista, i s'hi passa en desar-ne cap canvi. De cadascuna:
el document obert (`document`, amb `relatiu` i `vault`, i `cursor` i `dalt`, el primer
caràcter que es veia), el panell de consulta (`consulta`, com l'altra, amb `pagina`, `dins` i
`zoom` si és un PDF o una imatge), les mides dels divisors (`divisor`, `centre`) i on és el
panell (`consulta_a_sota`, `consulta_primer`), els laterals (`esquerra` i `dret`, amb `panell` i
`visible`) i què hi ha al centre (`vista`: `editor`, `outliner` o `taula`; amb la taula, `taula`,
com una de desada). Noto només hi comprova els tipus que fa servir.

`mode_recerca` (només si és cert) diu que el projecte s'obre amb la part literària amagada.
`tasques` són les opcions del panell de tasques que no són les de partida: `ambit` (`vault`, `tot`
o `carpeta:Fonts`, relativa al vault) i `sense_data` (fals si no es veuen les que no en tenen).

`consultes` (a part de `projectes`, perquè no surtin amb els projectes vells) són les consultes
desades de la cerca a tot el projecte (`01 - Format.md`, §16 bis), per projecte:
`{"consultes": {"/camí/del/projecte": [{"nom", "consulta", "ambit", "majuscules", …}]}}`
(`cerca_projecte.ConsultaDesada`). `taules`, igual, les taules de resultats desades (§16
quater; `taula.TaulaDesada`).

Es guarden com a molt `MAX_PROJECTES` projectes i `MAX_FITXERS` fitxers (cursors i
pàgines, cadascun) per projecte; els que fa més temps que no s'han fet servir surten
primer.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from ..i18n import _
from ..nucli import fitxer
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

    def _per_escriure(self, arrel) -> dict:
        """L'entrada d'`arrel`, al final (és la més recent), i les més velles fora."""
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
        self._desa()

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
        self._desa()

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
        self._desa()

    def mode_recerca(self, projecte) -> bool:
        """Si el projecte es va deixar en mode recerca (Visualitza → Mode recerca)."""
        return self._projecte(projecte).get("mode_recerca") is True

    def recorda_mode_recerca(self, projecte, actiu: bool) -> None:
        p = self._per_escriure(projecte)
        if actiu:
            p["mode_recerca"] = True
        else:
            p.pop("mode_recerca", None)
        self._desa()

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
        self._desa()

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
        self._desa()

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
        self._desa()

    def coberta_epub(self, projecte) -> Path | None:
        """La imatge triada per a la coberta de l'EPUB del projecte (Compila el manuscrit)."""
        cami = self._projecte(projecte).get("coberta_epub")
        return Path(cami) if isinstance(cami, str) and cami else None

    def recorda_coberta_epub(self, projecte, cami: Path | None) -> None:
        if cami is None:
            self._per_escriure(projecte).pop("coberta_epub", None)
        else:
            self._per_escriure(projecte)["coberta_epub"] = str(cami)
        self._desa()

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

    def _desades(self, clau: str, projecte) -> list:
        self._projectes()
        totes = self._dades.get(clau)
        llista = totes.get(str(projecte)) if isinstance(totes, dict) else None
        return llista if isinstance(llista, list) else []

    def _recorda_desades(self, clau: str, projecte, llista: list[dict]) -> None:
        self._projectes()
        totes = self._dades.get(clau)
        if not isinstance(totes, dict):
            totes = self._dades[clau] = {}
        if llista:
            totes[str(projecte)] = llista
        else:
            totes.pop(str(projecte), None)
        self._desa()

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
        self._desa()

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
        self._desa()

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
        if canviat:
            self._desa()

    def copia(self, origen, desti) -> None:
        """El projecte `desti` és una còpia d'`origen`: comença amb les mateixes posicions."""
        p = self._projecte(origen)
        if p:
            self._projectes()[str(desti)] = json.loads(json.dumps(p))
            self._desa()
        for clau in ("consultes", "taules"):
            if desades := self._desades(clau, origen):
                self._recorda_desades(clau, desti, json.loads(json.dumps(desades)))

    def _desa(self) -> None:
        try:
            self.cami.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.cami.with_name(self.cami.name + ".tmp")
            temporal.write_text(json.dumps(self._dades, ensure_ascii=False, indent=1), encoding="utf-8")
            fitxer.reintenta(os.replace, temporal, self.cami)
        except OSError:
            pass
