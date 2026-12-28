"""Instantànies a `.versions/` (P4), les mateixes que fa i llegeix Fàbula.

`.versions/<grup>/<nom sense .md>.<AAAAMMDD-HHMMSS>.md`, amb el contingut exacte
del fitxer (`01 - Format.md`, §9; Fàbula: `fabula/project.c`, `project_snapshot`).

- No se'n fa cap d'idèntica a la darrera.
- Si el nom d'aquell segon ja hi és amb un altre contingut, es fa servir el segon
  següent: Fàbula només reconeix els noms amb exactament aquesta forma.
- En un projecte, són d'un document les del seu grup que porten el seu `id:`, es diguin com es
  diguin: reordenar un capítol en canvia el nom del fitxer, i les d'abans es queden amb el
  vell (moure-les no serviria: la sincronització de Fàbula les hi tornaria a posar). Les que
  no porten cap `id:`, pel nom. Al vault, on les notes no en tenen, sempre pel nom, i Noto
  les mou amb la nota (`mou`).
- De cada document se'n guarden `MAXIM`; les que en passen (`sobreres`) van a la paperera com a
  `versio-<nom de la instantània>`, com fa Fàbula. Mai no s'esborra res.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path, PurePosixPath

from . import fitxer, paperera
from .capcalera import Capcalera
from .document import Document
from .noms import es_id_valid
from .recompte import compta

CARPETA = ".versions"
MAXIM = 50  # Fàbula, de moment, 20 (FK_VERSIONS_MAX): retalla les dels documents que hi obre
DIES_TOTES, DIES_UNA_AL_DIA = 2, 30  # en passar de `MAXIM`, quines es conserven (`sobreres`)
INTERVAL_S = 3600  # mentre s'escriu, una com a molt cada hora (com FK_SNAPSHOT_GAP)
# Els noms de Fàbula i, per llegir les que hagi fet una versió anterior de Noto, amb `-2`.
# Prou per a qualsevol capçalera: d'una instantània llarga no cal llegir-ne tot el text.
_MIDA_CAPCALERA = 65_536
_RE_MARCA = re.compile(r"\.(\d{8}-\d{6})(?:-(\d+))?\.md$")


@dataclass(frozen=True)
class Versio:
    cami: Path
    moment: datetime
    paraules: int


def carpeta_de(arrel: Path, relatiu: str) -> Path:
    """`manuscrit/10-x.md` → `<arrel>/.versions/manuscrit`."""
    pare = PurePosixPath(relatiu).parent
    return Path(arrel) / CARPETA / Path(*pare.parts)


def id_de(text: str) -> str | None:
    """L'`id:` de la capçalera, si és vàlid (com els de Fàbula)."""
    id_ = Document.de_text(text).capcalera.text_de("id")
    return id_ if es_id_valid(id_) else None


@lru_cache(maxsize=8192)
def _id_llegit(cami: Path, _data: int, _mida: int) -> str | None:
    with open(cami, "rb") as f:
        text = f.read(_MIDA_CAPCALERA).decode("utf-8", errors="replace")
    text = text.removeprefix(fitxer.BOM)
    return id_de(text) if "id" in text else None


def _id_del_fitxer(cami: Path) -> str | None:
    """El d'una instantània, que no canvia mai: només es llegeix un cop."""
    try:
        s = cami.stat()
        return _id_llegit(cami, s.st_mtime_ns, s.st_size)
    except OSError:
        return None


def _trobades(arrel: Path, relatiu: str, id_: str | None = None) -> list[tuple[str, int, Path]]:
    """Les del document `relatiu`; amb el seu `id_`, també les que tenen un altre nom."""
    if id_ is not None and not (Path(arrel) / "projecte.md").is_file():
        id_ = None  # al vault, un `id:` pot ser de qualsevol cosa, i repetit
    carpeta = carpeta_de(arrel, relatiu)
    if not carpeta.is_dir():
        return []
    stem = PurePosixPath(relatiu).stem
    trobades = []
    for p in carpeta.iterdir():
        m = _RE_MARCA.search(p.name)
        if not m or not p.is_file():
            continue
        seu = _id_del_fitxer(p) if id_ else None
        if seu == id_ if seu else p.name[: m.start()] == stem:
            trobades.append((m.group(1), int(m.group(2) or 1), p))
    return sorted(trobades)


def llista(arrel: Path, relatiu: str, id_: str | None = None) -> list[Path]:
    """Les instantànies d'un document, de la més antiga a la més nova."""
    return [p for _, _, p in _trobades(arrel, relatiu, id_)]


def desa(arrel: Path, relatiu: str, dades: bytes, moment: datetime | None = None) -> Path:
    """Desa una instantània i en torna el camí (o el de la darrera, si és idèntica).
    No sobreescriu mai res."""
    moment = (moment or datetime.now()).replace(microsecond=0)
    # Les dades ja són bytes exactes: es desen sense tornar-les a codificar.
    text = dades.decode("utf-8")
    bom = text.startswith(fitxer.BOM)
    text = text.removeprefix(fitxer.BOM)
    id_ = id_de(text)
    anteriors = llista(arrel, relatiu, id_)
    if anteriors and anteriors[-1].read_bytes() == dades:
        return anteriors[-1]
    carpeta = carpeta_de(arrel, relatiu)
    carpeta.mkdir(parents=True, exist_ok=True)
    stem = PurePosixPath(relatiu).stem
    cami = carpeta / f"{stem}.{moment:%Y%m%d-%H%M%S}.md"
    while cami.exists():
        if cami.read_bytes() == dades:
            return cami  # la mateixa instantània, el mateix segon
        moment += timedelta(seconds=1)
        cami = carpeta / f"{stem}.{moment:%Y%m%d-%H%M%S}.md"
    fitxer.desa(cami, text, empremta=None, bom=bom)
    poda(arrel, relatiu, id_)
    return cami


def sobreres(moments: list[datetime], maxim: int = MAXIM) -> list[int]:
    """Quines (els índexs) s'han de treure perquè en quedin `maxim`; `moments`, de la més antiga
    a la més nova. Com més antigues, menys: es conserven totes les dels darrers dos dies en què
    se n'ha fet, l'última de cada dia durant un mes i, d'abans, l'última de cada setmana. Només
    se'n treuen les que calen, i primer les més antigues de les que no s'han de conservar."""
    calen = len(moments) - maxim
    if calen <= 0:
        return []
    avui = moments[-1].date()  # no el rellotge: després d'una pausa, el que hi ha no envelleix
    recents = [n for n, m in enumerate(moments) if (avui - m.date()).days < DIES_TOTES]
    darreres: dict[object, int] = {}
    darreres_del_dia: dict[object, int] = {}
    for n, m in enumerate(moments):
        dia = m.date()
        darreres_del_dia[dia] = n
        darreres[dia if (avui - dia).days < DIES_UNA_AL_DIA else dia.isocalendar()[:2]] = n
    conserva = {*recents, *darreres.values()}
    treu = [n for n in range(len(moments)) if n not in conserva][:calen]
    # Una tongada de versions en dos dies no ha de fer fora les de fa mesos: ocupen mitja llista.
    del_dia = set(darreres_del_dia.values())
    massa = min(calen - len(treu), len(recents) - maxim // 2)
    if massa > 0:
        treu += [n for n in recents if n not in del_dia][:massa]
    fora = set(treu)
    treu += [n for n in range(len(moments)) if n not in fora][:calen - len(treu)]
    return sorted(treu)


def poda(arrel: Path, relatiu: str, id_: str | None = None, maxim: int = MAXIM) -> list[Path]:
    """Mou a la paperera les instantànies que passen de `maxim` (`sobreres`)."""
    trobades = _trobades(arrel, relatiu, id_)
    if len(trobades) <= maxim:
        return []
    moments = [datetime.strptime(marca, "%Y%m%d-%H%M%S") for marca, _n, _p in trobades]
    camins = [trobades[n][2] for n in sobreres(moments, maxim)]
    return [paperera.mou(arrel, p, f"versio-{p.name}") for p in camins]


def mou(arrel: Path, vell: str, nou: str, id_: str | None = None) -> None:
    """Una nota o una carpeta del vault ja s'ha mogut de `vell` a `nou` (relatius, amb `/`): les
    instantànies hi van. No se'n sobreescriu cap: si el nom ja hi és, el segon següent.
    Amb l'`id_` d'un document del projecte, també les que tenen un altre nom."""
    arrel = Path(arrel)
    if (arrel / nou).is_dir():
        origen = arrel / CARPETA / vell
        parelles = list(_de_la_carpeta(origen, arrel / CARPETA / nou))
    else:
        origen, desti = carpeta_de(arrel, vell), carpeta_de(arrel, nou)
        stem = PurePosixPath(nou).stem
        parelles = [(p, desti, stem) for p in llista(arrel, vell, id_)] if nou.lower().endswith(".md") else []
    if not parelles:
        return
    for p, desti, stem in parelles:
        marca = _RE_MARCA.search(p.name)
        desti.mkdir(parents=True, exist_ok=True)
        moment = datetime.strptime(marca.group(1), "%Y%m%d-%H%M%S")
        cami = desti / (stem + marca.group(0))
        while cami.exists() and not cami.samefile(p):  # només en canvien les majúscules, a Windows
            moment += timedelta(seconds=1)
            cami = desti / f"{stem}.{moment:%Y%m%d-%H%M%S}.md"
        fitxer.reintenta(os.rename, p, cami)
    _treu_buides(origen, arrel / CARPETA)


def _de_la_carpeta(origen: Path, desti: Path) -> Iterator[tuple[Path, Path, str]]:
    if origen.is_dir():
        for p in sorted(origen.rglob("*.md")):
            if (m := _RE_MARCA.search(p.name)) and p.is_file():
                yield p, desti / p.parent.relative_to(origen), p.name[: m.start()]


def _treu_buides(carpeta: Path, fins: Path) -> None:
    """Treu `carpeta` i les de dins i de sobre que s'han quedat buides (mai `fins`)."""
    if not carpeta.is_dir():
        return
    dins = sorted((d for d in carpeta.rglob("*") if d.is_dir()), reverse=True)
    for d in [*dins, carpeta, *carpeta.parents]:
        if d == fins or not d.is_relative_to(fins):
            break
        try:
            d.rmdir()  # si no és buida, falla i es queda
        except OSError:
            pass


@lru_cache(maxsize=8192)
def _paraules_llegides(cami: Path, _data: int, _mida: int) -> int:
    return compta(Document.de_text(fitxer.llegeix(cami).text).cos)


def versions(arrel: Path, relatiu: str, id_: str | None = None) -> list[Versio]:
    """Les instantànies amb l'hora i les paraules, de la més nova a la més antiga. Les
    paraules de cada una només es compten un cop: el panell les demana sovint."""
    resultat = []
    for marca, _n, p in reversed(_trobades(arrel, relatiu, id_)):
        try:
            s = p.stat()
            paraules = _paraules_llegides(p, s.st_mtime_ns, s.st_size)
        except (OSError, UnicodeDecodeError):
            continue
        resultat.append(Versio(p, datetime.strptime(marca, "%Y%m%d-%H%M%S"), paraules))
    return resultat


def per_recuperar(actual: str, versio: str) -> str:
    """El text de la versió, però amb l'`id:` del fitxer d'ara: és el mateix document
    (com fa Fàbula, `project_restore`)."""
    id_actual = Document.de_text(actual).capcalera.text_de("id")
    if not es_id_valid(id_actual):
        return versio
    doc = Document.de_text(versio)
    if doc.capcalera.text_de("id") == id_actual:
        return versio
    doc.capcalera.posa("id", id_actual)
    return doc.text()
