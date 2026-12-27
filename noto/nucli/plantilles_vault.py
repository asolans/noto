"""Les plantilles de la recerca: notes noves del vault a partir d'una plantilla (`01 - Format.md`, §19 bis).

Les plantilles són notes del vault, en una carpeta que tria l'usuari per al projecte o, si no
n'ha triat cap, la del connector *Plantilles* d'Obsidian (`.obsidian/templates.json`) o la de
Templater. Noto només llegeix la configuració d'Obsidian (P6). Les marques són les
d'Obsidian (`{{title}}`, `{{date}}`, `{{time}}`, `{{date:FORMAT}}`…) i les de les plantilles
del projecte (`{{titol}}`, `{{data}}`); les de Templater (`<% … %>`) no s'executen.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .capcalera import formata
from .document import Document
from .noms import ordre_natural

DATA_PER_DEFECTE = "YYYY-MM-DD"  # els d'Obsidian si `templates.json` no en diu res
HORA_PER_DEFECTE = "HH:mm"


def _json(cami: Path) -> dict:
    try:
        dades = json.loads(cami.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dades if isinstance(dades, dict) else {}


def _normalitza(carpeta) -> str | None:
    """`/Plantilles/`, `Plantilles\\Llibres` → `Plantilles`, `Plantilles/Llibres`; None si no n'hi ha."""
    if not isinstance(carpeta, str):
        return None
    c = carpeta.strip().replace("\\", "/").strip("/")
    parts = [p for p in c.split("/") if p not in ("", ".")]
    if not parts or ".." in parts:
        return None
    return "/".join(parts)


def config_plantilles(arrel: Path) -> dict:
    """`.obsidian/templates.json` (el connector *Plantilles* d'Obsidian), només per llegir."""
    return _json(Path(arrel) / ".obsidian" / "templates.json")


def carpeta_obsidian(arrel: Path) -> str | None:
    """La carpeta de plantilles que diu Obsidian, relativa al vault: la del connector
    *Plantilles* i, si no n'hi ha, la de Templater."""
    carpeta = _normalitza(config_plantilles(arrel).get("folder"))
    if carpeta is None:
        templater = _json(Path(arrel) / ".obsidian" / "plugins" / "templater-obsidian" / "data.json")
        carpeta = _normalitza(templater.get("templates_folder"))
    return carpeta


def relativa(triada: str | None, arrel: Path) -> str | None:
    """La carpeta de plantilles del vault, relativa i amb `/`: la `triada` per al projecte
    (`""`: cap) o, si no se n'ha triat cap (`None`), la d'Obsidian. No cal que hi sigui."""
    if triada is None:
        return carpeta_obsidian(arrel)
    return _normalitza(triada)


def carpeta(arrel: Path, triada: str | None) -> Path | None:
    """La carpeta de plantilles del vault, si n'hi ha i és una carpeta de dins del vault que no
    comença per punt."""
    r = relativa(triada, arrel)
    if r is None or any(p.startswith(".") for p in r.split("/")):
        return None
    cami = Path(arrel) / r
    try:
        if cami.is_dir() and cami.resolve().is_relative_to(Path(arrel).resolve()):
            return cami
    except OSError:
        pass
    return None


def es_dins(cami: Path, carpeta_: Path | None) -> bool:
    """Si `cami` és la carpeta de plantilles o hi és a dins."""
    if carpeta_ is None:
        return False
    base = os.fspath(carpeta_)
    c = os.fspath(cami)
    return c == base or c.startswith(base + os.sep) or c.startswith(base + "/")


@dataclass(frozen=True)
class Plantilla:
    cami: Path
    parts: tuple[str, ...]  # les subcarpetes dins de la carpeta de plantilles

    @property
    def nom(self) -> str:
        return self.cami.stem


def llista(carpeta_: Path | None) -> list[Plantilla]:
    """Les notes (`.md`) de la carpeta de plantilles i de les seves subcarpetes, sense les
    amagades; primer les de cada carpeta i després les subcarpetes, en ordre natural."""
    if carpeta_ is None:
        return []
    resultat: list[Plantilla] = []

    def recorre(c: Path, parts: tuple[str, ...]) -> None:
        try:
            with os.scandir(c) as it:
                entrades = [e for e in it if not e.name.startswith(".")]
        except OSError:
            return
        notes, carpetes = [], []
        for e in entrades:
            try:
                if e.is_dir(follow_symlinks=False):
                    carpetes.append(e.name)
                elif e.is_file() and e.name.casefold().endswith(".md"):
                    notes.append(e.name)
            except OSError:
                continue
        for n in sorted(notes, key=ordre_natural):
            resultat.append(Plantilla(c / n, parts))
        for s in sorted(carpetes, key=ordre_natural):
            recorre(c / s, (*parts, s))

    recorre(Path(carpeta_), ())
    return resultat


# ------------------------------------------------------------ formats de data (moment.js)

_MESOS = {
    "ca": ("gener", "febrer", "març", "abril", "maig", "juny", "juliol", "agost", "setembre", "octubre",
           "novembre", "desembre"),
    "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"),
}
_MESOS_CURTS = {
    "ca": ("gen.", "febr.", "març", "abr.", "maig", "juny", "jul.", "ag.", "set.", "oct.", "nov.", "des."),
    "es": ("ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sept.", "oct.", "nov.", "dic."),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
}
# Des del diumenge, com `d` de moment.js.
_DIES = {
    "ca": ("diumenge", "dilluns", "dimarts", "dimecres", "dijous", "divendres", "dissabte"),
    "es": ("domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"),
    "en": ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"),
}
_DIES_CURTS = {
    "ca": ("dg.", "dl.", "dt.", "dc.", "dj.", "dv.", "ds."),
    "es": ("dom.", "lun.", "mar.", "mié.", "jue.", "vie.", "sáb."),
    "en": ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"),
}
_DIES_MINIMS = {
    "ca": ("dg", "dl", "dt", "dc", "dj", "dv", "ds"),
    "es": ("do", "lu", "ma", "mi", "ju", "vi", "sá"),
    "en": ("Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"),
}

_RE_TOKEN = re.compile(r"\[[^\]]*\]|YYYY|YY|MMMM|MMM|MM|M|Do|DD|D|dddd|ddd|dd|d|HH|H|hh|h|mm|m|ss|s|A|a")


def _ordinal(n: int, llengua: str) -> str:
    if llengua == "en":
        sufix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{sufix}"
    if llengua == "es":
        return f"{n}º"
    return f"{n}" + {1: "r", 2: "n", 3: "r", 4: "t"}.get(n, "è")


def formata_data(format_: str, ara: datetime, llengua: str = "ca") -> str:
    """`ara` amb un format de moment.js (el d'Obsidian): `YYYY-MM-DD`, `dddd D MMMM`, `HH:mm`,
    el text entre `[ ]` tal com és… Els noms dels mesos i dels dies, en la `llengua` del
    projecte (català, castellà o anglès)."""
    ll = llengua if llengua in _MESOS else "ca"
    dia = (ara.weekday() + 1) % 7
    hora12 = ara.hour % 12 or 12

    def token(m: re.Match) -> str:
        t = m.group(0)
        if t.startswith("["):
            return t[1:-1]
        return {
            "YYYY": f"{ara.year:04d}", "YY": f"{ara.year % 100:02d}",
            "MMMM": _MESOS[ll][ara.month - 1], "MMM": _MESOS_CURTS[ll][ara.month - 1],
            "MM": f"{ara.month:02d}", "M": str(ara.month),
            "Do": _ordinal(ara.day, ll), "DD": f"{ara.day:02d}", "D": str(ara.day),
            "dddd": _DIES[ll][dia], "ddd": _DIES_CURTS[ll][dia], "dd": _DIES_MINIMS[ll][dia], "d": str(dia),
            "HH": f"{ara.hour:02d}", "H": str(ara.hour), "hh": f"{hora12:02d}", "h": str(hora12),
            "mm": f"{ara.minute:02d}", "m": str(ara.minute), "ss": f"{ara.second:02d}", "s": str(ara.second),
            "A": "AM" if ara.hour < 12 else "PM", "a": "am" if ara.hour < 12 else "pm",
        }[t]

    return _RE_TOKEN.sub(token, format_)


# ------------------------------------------------------------ aplicar-la

_RE_MARCA = re.compile(r"\{\{\s*(title|titol|date|data|time)\s*(?::([^}]*))?\}\}")
# Una clau de la capçalera (o un element de llista) que només té el títol: va entre cometes si cal.
_RE_TITOL_SOL = re.compile(r"(?m)^([ \t]*(?:-[ \t]+|[^\s#:-][^:\n]*:[ \t]*))\{\{\s*(?:title|titol)\s*\}\}[ \t]*(?=\r?$)")
_RE_CAPCALERA = re.compile(r"\A(?:\ufeff)?---[ \t]*\r?\n(?:.*?\r?\n)?---[ \t]*(?:\r?\n|\Z)", re.S)


def aplica(text: str, titol: str, ara: datetime | None = None, format_data: str | None = None,
           format_hora: str | None = None, llengua: str = "ca") -> str:
    """El text de la plantilla per a una nota nova que es diu `titol` (el nom del fitxer sense
    `.md`, com a Obsidian). `{{title}}` i `{{titol}}`, el títol; `{{date}}` i `{{time}}`, amb
    els formats d'Obsidian; `{{date:FORMAT}}` i `{{time:FORMAT}}`, amb el seu; `{{data}}`,
    `AAAA-MM-DD` (com a les plantilles del projecte). A la capçalera, un títol sol en una
    clau va entre cometes si cal (P2). La resta, tal com és."""
    ara = ara or datetime.now()
    format_data = format_data or DATA_PER_DEFECTE
    format_hora = format_hora or HORA_PER_DEFECTE
    m = _RE_CAPCALERA.match(text)
    if m:
        capcalera = _RE_TITOL_SOL.sub(lambda r: r.group(1) + formata(titol, r.group(1).lstrip().startswith("-")),
                                      m.group(0))
        text = capcalera + text[m.end():]

    def marca(r: re.Match) -> str:
        nom, format_ = r.group(1), r.group(2)
        if nom in ("title", "titol"):
            return titol
        if nom == "data" and format_ is None:
            return ara.date().isoformat()
        if nom in ("date", "data"):
            return formata_data(format_.strip() if format_ and format_.strip() else format_data, ara, llengua)
        return formata_data(format_.strip() if format_ and format_.strip() else format_hora, ara, llengua)

    return _RE_MARCA.sub(marca, text)


def formats(arrel: Path) -> tuple[str, str]:
    """El format de `{{date}}` i el de `{{time}}` del vault (`templates.json`)."""
    config = config_plantilles(arrel)
    data, hora = config.get("dateFormat"), config.get("timeFormat")
    return (data.strip() if isinstance(data, str) and data.strip() else DATA_PER_DEFECTE,
            hora.strip() if isinstance(hora, str) and hora.strip() else HORA_PER_DEFECTE)


# ------------------------------------------------------------ la nota diària

TIPUS_DIARI = "diari"


def nom_proposat(arrel: Path, plantilla: Path, text: str, ara: datetime | None = None, llengua: str = "ca") -> str:
    """El nom que es proposa per a una nota feta amb `plantilla` (de contingut `text`): la data
    d'avui si és la de la nota diària, i res si no ho és. Ho és la que té `tipus: diari` i la
    que diu el connector *Notes diàries* d'Obsidian (`.obsidian/daily-notes.json`, només per
    llegir), que també dona el format de la data."""
    config = _json(Path(arrel) / ".obsidian" / "daily-notes.json")
    d_obsidian = _normalitza(config.get("template"))
    if d_obsidian is not None:
        d_obsidian = d_obsidian.removesuffix(".md").casefold()
        try:
            relativa_ = Path(plantilla).relative_to(arrel).as_posix().removesuffix(".md").casefold()
        except ValueError:
            relativa_ = None
        d_obsidian = d_obsidian == relativa_
    if not d_obsidian and (Document.de_text(text).capcalera.text_de("tipus") or "").strip().casefold() != TIPUS_DIARI:
        return ""
    format_ = config.get("format")
    format_ = format_.strip() if isinstance(format_, str) and format_.strip() else DATA_PER_DEFECTE
    return formata_data(format_, ara or datetime.now(), llengua)
