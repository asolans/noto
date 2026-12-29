"""Punts de llibre dels PDF (`01 - Format.md`, §38): un lloc d'un document on es vol tornar.

Sense interfície: què és un punt, com es desa a `noto.json` (clau `punts`, §35), com s'agrupen
per document i com segueixen un fitxer que es mou. El PDF no es toca mai.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import noto_json

MAX_NOM = 60  # caràcters del nom que surt del text de la pàgina
MATEIX_LLOC = 0.005  # part de l'alçada de la pàgina: més a prop, és el mateix punt


@dataclass(frozen=True)
class Punt:
    fitxer: str  # relatiu al vault o, si no n'és, al projecte (com `noto_json.cami_relatiu`), amb `/`
    vault: bool
    pagina: int  # 0, la primera
    dins: float  # l'alçada dins de la pàgina, de 0 (dalt) a 1
    nom: str = ""  # buit: només la pàgina
    etiqueta: str = ""  # la numeració impresa, per dir la pàgina sense obrir el PDF
    ancora: tuple[str, str] | None = None  # `cita.ancora`, per a l'enllaç

    @property
    def lloc(self) -> tuple[int, float]:
        return self.pagina, self.dins

    @property
    def num(self) -> str:
        return self.etiqueta or str(self.pagina + 1)

    def a_dict(self) -> dict:
        d = {"fitxer": self.fitxer, "vault": self.vault, "pagina": self.pagina, "dins": round(self.dins, 4)}
        if self.nom:
            d["nom"] = self.nom
        if self.etiqueta:
            d["etiqueta"] = self.etiqueta
        if self.ancora is not None:
            d["ancora"] = list(self.ancora)
        return d


def nou(fitxer: str, vault: bool, pagina: int, dins: float, nom: str = "", etiqueta: str = "",
        ancora: tuple[str, str] | None = None) -> Punt:
    """Un punt amb els valors dins dels límits, igual que es tornarà a llegir."""
    return Punt(fitxer, vault, max(0, pagina), round(max(0.0, min(1.0, float(dins))), 4), " ".join(nom.split()),
                etiqueta, ancora)


def de_dict(d) -> Punt | None:
    """El punt desat, o None si no s'entén (sense document o sense pàgina)."""
    if not isinstance(d, dict):
        return None
    fitxer, pagina, dins = d.get("fitxer"), d.get("pagina"), d.get("dins")
    if not isinstance(fitxer, str) or not fitxer or type(pagina) is not int or pagina < 0:
        return None
    text = lambda clau: d[clau] if isinstance(d.get(clau), str) else ""  # noqa: E731
    a = d.get("ancora")
    ancora = tuple(a) if isinstance(a, list) and len(a) == 2 and all(isinstance(x, str) for x in a) and a[0] else None
    return nou(fitxer, d.get("vault") is True, pagina, dins if type(dins) in (int, float) else 0.0, text("nom"),
               text("etiqueta"), ancora)


def llegeix(dades) -> list[Punt]:
    """Els punts d'una llista de `noto.json`, sense els que no s'entenen ni els repetits."""
    return list(dict.fromkeys(p for d in dades if (p := de_dict(d)) is not None)) if isinstance(dades, list) else []


def nom_de_text(text: str) -> str:
    """El nom que es proposa: el text de la línia o el seleccionat, retallat en un espai."""
    text = " ".join(text.split())
    if len(text) <= MAX_NOM:
        return text
    tros = text[:MAX_NOM]
    return (tros[:tros.rfind(" ")] if " " in tros[MAX_NOM // 2:] else tros).rstrip(" ,;:.") + "…"


def al_mateix_lloc(punts: list[Punt], punt: Punt) -> Punt | None:
    return next((p for p in punts if (p.fitxer, p.vault, p.pagina) == (punt.fitxer, punt.vault, punt.pagina)
                 and abs(p.dins - punt.dins) < MATEIX_LLOC), None)


def cami(punt: Punt, projecte: Path, vault: Path | None) -> Path | None:
    """On és el document. None si és d'un vault i el projecte no en té."""
    if punt.vault:
        return vault / punt.fitxer if vault is not None else None
    return noto_json.cami_absolut(punt.fitxer, projecte)


def referencia(fitxer: Path, projecte: Path, vault: Path | None) -> tuple[str, bool]:
    """Com es desa `fitxer`: (relatiu, si és del vault)."""
    if vault is not None and fitxer.is_relative_to(vault):
        return fitxer.relative_to(vault).as_posix(), True
    return noto_json.cami_relatiu(fitxer, projecte), False


def agrupa(punts: list[Punt]) -> list[tuple[str, bool, list[Punt]]]:
    """Per document (relatiu, si és del vault, punts): els documents pel nom del fitxer i els
    punts per l'ordre que tenen al document."""
    grups: dict[tuple[str, bool], list[Punt]] = {}
    for p in punts:
        grups.setdefault((p.fitxer, p.vault), []).append(p)
    ordenats = sorted(grups.items(), key=lambda g: (g[0][0].rsplit("/", 1)[-1].casefold(), g[0][0], g[0][1]))
    return [(fitxer, vault, sorted(ps, key=lambda p: p.lloc)) for (fitxer, vault), ps in ordenats]


def trasllada(dades, canvi: Callable[[str], str], vault: bool = True) -> bool:
    """Canvia el fitxer dels punts del vault (o dels altres) dins de les dades desades, sense
    tocar res més. Cert si n'ha canviat cap."""
    canviat = False
    for d in dades if isinstance(dades, list) else []:
        if isinstance(d, dict) and (d.get("vault") is True) == vault and isinstance(d.get("fitxer"), str):
            if (nou_ := canvi(d["fitxer"])) != d["fitxer"]:
                d["fitxer"], canviat = nou_, True
    return canviat
