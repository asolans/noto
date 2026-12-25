"""El vault de recerca: què se'n mostra i com s'obre cada fitxer (`01 - Format.md`, §19)."""

from __future__ import annotations

import bisect
import json
import os
import posixpath
import re
import shutil
import time
from urllib.parse import quote, unquote
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ..i18n import _
from . import cessio, enllacos, fitxer
from .marques import zones as calcula_zones
from .noms import nom_lliure, ordre_natural
from .projecte import Element

NOTA = "nota"
PDF = "pdf"
OFFICE = "office"
IMATGE = "imatge"
EPUB = "epub"
HTML = "html"
ALTRE = "altre"  # un format que Noto no coneix: a l'arbre, només si es mostren tots els fitxers

# Fitxers que posa el sistema a les carpetes: no es mostren mai, com els que comencen per punt.
DEL_SISTEMA = frozenset(("desktop.ini", "thumbs.db"))
# Obrir-los els executaria: amb un doble clic només es mostren al gestor de fitxers.
EXECUTABLES = frozenset((
    ".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".pif", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
    ".hta", ".lnk", ".url", ".reg", ".jar", ".sh", ".run", ".appimage", ".desktop", ".py", ".pyw", ".app", ".command",
))

EXTENSIONS: dict[str, str] = {
    ".md": NOTA,
    ".pdf": PDF,
    ".epub": EPUB,
    **dict.fromkeys((".html", ".htm", ".xhtml"), HTML),
    **dict.fromkeys(
        (".odt", ".ods", ".odp", ".odg", ".doc", ".docx", ".rtf", ".xls", ".xlsx", ".ppt", ".pptx"), OFFICE
    ),
    **dict.fromkeys(
        (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tif", ".tiff", ".avif", ".heic"), IMATGE
    ),
}


def tipus_de(nom: str | Path) -> str | None:
    """El tipus d'un fitxer per l'extensió, o `None` si no és d'un format conegut."""
    # Amb text i no amb `Path(nom).suffix`: es crida per cada fitxer del vault, a cada cerca.
    return EXTENSIONS.get(os.path.splitext(os.fspath(nom))[1].casefold())


def es_executable(cami: str | Path) -> bool:
    return os.path.splitext(os.fspath(cami))[1].casefold() in EXECUTABLES


def _amagat(nom: str) -> bool:
    """El que no es mostra mai: el que comença per punt, el del sistema i els `~$…` de l'Office."""
    return nom.startswith((".", "~$")) or nom.casefold() in DEL_SISTEMA


@dataclass(frozen=True)
class Entrada:
    cami: Path
    tipus: str | None  # None: una carpeta

    @property
    def carpeta(self) -> bool:
        return self.tipus is None

    @property
    def nom(self) -> str:
        """El que es mostra: les notes, sense `.md`, com a Obsidian."""
        return self.cami.stem if self.tipus == NOTA else self.cami.name


def relatiu_o_cami(arrel: Path | None, cami: Path) -> str:
    """El camí relatiu al vault (amb `/`) o, si no n'és, sencer. Tallant el text: `Path.relative_to`
    costa unes deu vegades més, i això es demana per a cada fila de les llistes llargues."""
    text = os.fspath(cami)
    if arrel is None:
        return text
    prefix = os.path.join(os.fspath(arrel), "")
    return text[len(prefix):].replace(os.sep, "/") if text.startswith(prefix) else text


def llista(carpeta: Path, tots: bool = False) -> list[Entrada]:
    """El que es mostra d'una carpeta del vault: primer les carpetes, després els fitxers.

    No hi surt res que comenci per punt ni, si no es demanen `tots`, cap fitxer d'un format
    desconegut (hi van amb el tipus `ALTRE`). Si la
    carpeta no es pot llegir, es torna una llista buida.
    """
    carpetes, fitxers = [], []
    try:
        with os.scandir(carpeta) as it:
            for e in it:
                if e.name.startswith("."):
                    continue
                try:
                    if e.is_dir():
                        carpetes.append(Entrada(Path(e.path), None))
                    elif e.is_file() and (t := tipus_de(e.name)) is not None:
                        fitxers.append(Entrada(Path(e.path), t))
                    elif tots and not _amagat(e.name) and e.is_file():
                        fitxers.append(Entrada(Path(e.path), ALTRE))
                except OSError:
                    continue
    except OSError:
        return []
    clau = lambda e: ordre_natural(e.cami.name)  # noqa: E731
    return sorted(carpetes, key=clau) + sorted(fitxers, key=clau)


def fitxers(arrel: Path) -> list[str]:
    """Els camins relatius (amb `/`) de tots els fitxers de formats coneguts del vault, sense
    entrar a les carpetes que comencen per punt."""
    resultat = []
    for carpeta, subcarpetes, noms in os.walk(arrel):
        subcarpetes[:] = [s for s in subcarpetes if not s.startswith(".")]
        relativa = Path(carpeta).relative_to(arrel).as_posix()
        for nom in noms:
            if not nom.startswith(".") and tipus_de(nom) is not None:
                resultat.append(nom if relativa == "." else f"{relativa}/{nom}")
    return resultat


class Index:
    """On porta un `[[enllaç]]` dins del vault, com a Obsidian (§19): pel camí, relatiu a la
    nota o a l'arrel del vault, i si no, pel nom del fitxer, sense distingir majúscules.

    La llista de fitxers es fa la primera vegada i es refà si un enllaç no es troba (pot ser
    un fitxer nou)."""

    def __init__(self, arrel: Path):
        self.arrel = Path(arrel)
        self._camins: dict[str, str] | None = None  # en minúscules → el camí relatiu
        # el nom del fitxer, en minúscules → els camins (en minúscules) que hi acaben
        self._per_nom: dict[str, list[str]] = {}

    def invalida(self) -> None:
        self._camins = None

    def _index(self) -> dict[str, str]:
        if self._camins is None:
            self.posa_camins(fitxers(self.arrel))
        return self._camins

    def posa_camins(self, camins: Iterable[str]) -> None:
        """Els fitxers que hi ha (camins relatius), sense mirar el disc."""
        self._camins = {r.casefold(): r for r in camins}
        self._per_nom = {}
        for c in self._camins:
            self._per_nom.setdefault(c.rsplit("/", 1)[-1], []).append(c)

    def camins(self) -> list[str]:
        """Els camins relatius de tots els fitxers que es coneixen, en ordre natural."""
        return sorted(self._index().values(), key=ordre_natural)

    def resol(self, desti: str, origen: Path | None = None) -> Path | None:
        """El fitxer on porta `desti` (sense `#secció` ni `|text`), o None. `origen` és la
        nota on hi ha l'enllaç, si és del vault."""
        trobat = self._resol(desti, origen)
        if trobat is None and self._camins is not None:
            self.invalida()
            trobat = self._resol(desti, origen)
        return None if trobat is None else self.arrel / trobat

    def al_cami(self, desti: str) -> str | None:
        """El fitxer que és exactament a `desti`, un camí amb carpeta des de l'arrel (una nota,
        també sense `.md`), o None."""
        d = desti.strip().replace("\\", "/").lstrip("/")
        if "/" not in d:
            return None
        if tipus_de(d) is None:
            d += ".md"
        return self._index().get(posixpath.normpath(d).casefold())

    def _resol(self, desti: str, origen: Path | None) -> str | None:
        d = desti.strip().replace("\\", "/").lstrip("/")
        if not d:
            return None
        if tipus_de(d) is None:
            d += ".md"  # [[nota]] és nota.md; [[article.pdf]], el PDF
        index = self._index()
        carpeta = None
        if origen is not None:
            try:
                carpeta = origen.parent.relative_to(self.arrel).as_posix()
            except ValueError:
                carpeta = None
        # 1. Relatiu a la nota; 2. des de l'arrel del vault.
        if carpeta is not None:
            relatiu = posixpath.normpath(posixpath.join(carpeta, d)).casefold()
            if not relatiu.startswith("../") and relatiu in index:
                return index[relatiu]
        clau = posixpath.normpath(d).casefold()
        if clau in index:
            return index[clau]
        # 3. Pel nom (o pel final del camí): si n'hi ha més d'un, el més proper a la nota,
        # després el més curt i després l'ordre natural.
        candidats = [index[c] for c in self._per_nom.get(clau.rsplit("/", 1)[-1], ())
                     if c.endswith("/" + clau)]
        if not candidats:
            return None
        parts_origen = carpeta.split("/") if carpeta not in (None, ".") else []

        def comu(r: str) -> int:
            n = 0
            for a, b in zip(r.split("/")[:-1], parts_origen):
                if a.casefold() != b.casefold():
                    break
                n += 1
            return n

        return min(candidats, key=lambda r: (-comu(r), r.count("/"), ordre_natural(r)))


class Textos:
    """El text de les notes del vault per cercar-hi (§19), a memòria com el del projecte.

    Cada nota es llegeix la primera vegada i es torna a llegir només si li canvia la mida o
    la data; una nota que no és UTF-8 no es cerca. Els salts de línia són sempre `\n`."""

    def __init__(self, arrel: Path):
        self.arrel = Path(arrel)
        # relatiu → (mida, data, text o None, el camí si ja s'ha fet)
        self._cau: dict[str, tuple[int, int, str | None, Path | None]] = {}
        self._base = os.fspath(self.arrel)
        self._darrer: list[tuple[Path, str]] | None = None  # el darrer resultat
        self._quan = 0.0  # quan s'ha mirat el vault (`time.monotonic`)
        # Tots els fitxers (de qualsevol tipus) de la darrera vegada que s'ha mirat el vault:
        # serveixen per a l'`Index` dels enllaços sense recórrer-lo un altre cop.
        self.camins: list[str] = []

    def invalida(self) -> None:
        """La propera crida torna a mirar el vault, encara que es doni `vigencia`."""
        self._darrer = None

    def textos(self, vigencia: float = 0.0) -> list[tuple[Path, str]]:
        """(camí, text) de cada nota, en ordre natural pel camí.

        Cada crida recorre el vault i mira la mida i la data de cada nota. Amb `vigencia`
        (segons), si s'ha mirat fa menys d'això, torna el mateix d'aleshores sense mirar res:
        cercar mentre s'escriu no ha de recórrer un vault gran a cada tecla (§19)."""
        if self._darrer is not None and time.monotonic() - self._quan < vigencia:
            return list(self._darrer)
        resultat, vius = [], set()
        self.camins = fitxers(self.arrel)
        for relatiu in sorted(self.camins, key=ordre_natural):
            if tipus_de(relatiu) != NOTA:
                continue
            desat = self._llegeix(relatiu)
            if desat is not None:
                vius.add(relatiu)
                if desat[2] is not None:
                    resultat.append((desat[3], desat[2]))
        self._cau = {k: v for k, v in self._cau.items() if k in vius}
        self._darrer, self._quan = resultat, time.monotonic()
        return list(resultat)

    def _llegeix(self, relatiu: str) -> tuple[int, int, str | None, Path] | None:
        """La nota a la memòria cau (mida, data, text, camí), o None si ja no hi és; es torna a
        llegir només si n'ha canviat la mida o la data. El text és None si no és UTF-8. El camí
        es fa un sol cop: així no es construeix un `Path` per nota a cada cerca."""
        try:
            st = os.stat(os.path.join(self._base, relatiu))
        except OSError:
            return None
        desat = self._cau.get(relatiu)
        if desat is None or desat[0] != st.st_size or desat[1] != st.st_mtime_ns:
            cami = desat[3] if desat is not None and desat[3] is not None else self.arrel / relatiu
            try:
                text = cami.read_bytes().decode("utf-8").removeprefix("\ufeff").replace("\r\n", "\n")
            except (OSError, UnicodeDecodeError):
                text = None
            desat = self._cau[relatiu] = (st.st_size, st.st_mtime_ns, text, cami)
        elif desat[3] is None:
            desat = self._cau[relatiu] = (*desat[:3], self.arrel / relatiu)
        return desat

    def a_poc_a_poc(self) -> Iterator[tuple[Path, str | None]]:
        """Com `textos`, d'una nota en una i sense ordre: per llegir-les i preparar-les en segon
        pla (§32) sense aturar la interfície. El que es llegeix queda a la memòria cau. El text
        és None si no es pot llegir."""
        for carpeta, subcarpetes, noms in os.walk(self.arrel):
            subcarpetes[:] = [s for s in subcarpetes if not s.startswith(".")]
            relativa = Path(carpeta).relative_to(self.arrel).as_posix()
            for nom in noms:
                if nom.startswith(".") or tipus_de(nom) != NOTA:
                    continue
                relatiu = nom if relativa == "." else f"{relativa}/{nom}"
                desat = self._llegeix(relatiu)
                if desat is not None:
                    yield desat[3], desat[2]

    def mou(self, vell: str, nou: str) -> None:
        """`vell` (un fitxer o una carpeta, relatiu i amb `/`) ara és `nou`: el que ja s'havia
        llegit es conserva (moure no canvia la mida ni la data)."""
        cau = {}
        for k, v in self._cau.items():
            if k == vell or k.startswith(vell + "/"):
                k = nou + k[len(vell):]
                v = (*v[:3], None)  # el camí ha canviat: es tornarà a fer
            cau[k] = v
        self._cau = cau
        self._darrer = None


PAPERERA_SISTEMA = "system"
PAPERERA_LOCAL = "local"
TRASH = ".trash"


def config_obsidian(arrel: Path) -> dict:
    """`.obsidian/app.json` del vault, només per llegir (P6); buit si no n'hi ha."""
    try:
        dades = json.loads((Path(arrel) / ".obsidian" / "app.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dades if isinstance(dades, dict) else {}


def paperera(arrel: Path) -> str:
    """On van els fitxers retirats, com a Obsidian (*Deleted files*): a la paperera del sistema
    (el normal) o a `.trash/` del vault. Si Obsidian els esborra del tot (`none`), Noto no:
    van a `.trash/` (P4)."""
    return PAPERERA_SISTEMA if config_obsidian(arrel).get("trashOption", "system") == "system" else PAPERERA_LOCAL


def a_trash(arrel: Path, cami: Path) -> Path:
    """Mou el fitxer o la carpeta a `.trash/` del vault, com Obsidian (pel nom, i amb un número
    si ja n'hi ha un d'igual). Torna on ha anat a parar."""
    cessio.comprova(cami)
    carpeta = Path(arrel) / TRASH
    carpeta.mkdir(exist_ok=True)
    desti = nom_lliure(carpeta, cami.stem if cami.is_file() else cami.name, cami.suffix if cami.is_file() else "")
    fitxer.reintenta(os.replace, cami, desti)
    return desti


class NoEsPotMoure(ValueError):
    """Moure al vault (§19): el destí no val (la mateixa carpeta, dins d'ella mateixa…)."""


class JaHiEs(NoEsPotMoure):
    """Al destí ja hi ha un fitxer o una carpeta amb el mateix nom (sense distingir majúscules)."""

    def __init__(self, cami: Path):
        super().__init__(str(cami))
        self.cami = cami


NO_VALEN_AL_NOM = frozenset('/\\*"<>:|?#^[]')


def nom_valid(nom: str) -> bool:
    """Si `nom` pot ser el nom d'un fitxer o d'una carpeta en canviar-lo (§19): no buit, sense
    punt al davant ni al darrere, sense els caràcters que Windows no admet ni els que trenquen
    un enllaç (`# ^ [ ] |`)."""
    return bool(nom) and nom == nom.strip() and not nom.startswith(".") and not nom.endswith(".") \
        and not (NO_VALEN_AL_NOM & set(nom))


def nom_amb_extensio(cami: Path, nom: str) -> str:
    """El nom sencer quan es canvia el de `cami` per `nom`: un fitxer conserva l'extensió (si
    `nom` ja la porta, no es repeteix); una carpeta, tal com és."""
    nom = nom.strip()
    if cami.is_dir() or not cami.suffix or nom.casefold().endswith(cami.suffix.casefold()):
        return nom
    return nom + cami.suffix


def desti_de(arrel: Path, cami: Path, carpeta: Path, nom: str | None = None) -> Path:
    """On aniria a parar `cami` si es mou a `carpeta` (amb el nom `nom`, si se li canvia), o
    `NoEsPotMoure` si no es pot."""
    arrel, cami, carpeta = Path(arrel), Path(cami), Path(carpeta)
    canvi_de_nom = nom is not None
    nom = nom if canvi_de_nom else cami.name
    if cami == arrel or not cami.is_relative_to(arrel) or not carpeta.is_relative_to(arrel):
        raise NoEsPotMoure(_("fora del vault"))
    if any(p.startswith(".") for p in carpeta.relative_to(arrel).parts):
        raise NoEsPotMoure(_("una carpeta amagada"))
    if canvi_de_nom and not nom_valid(nom):  # els que ja hi són es poden moure tal com són
        raise NoEsPotMoure(_("no pot ser el nom d'un fitxer"))
    if carpeta == cami.parent and nom == cami.name:
        raise NoEsPotMoure(_("ja té aquest nom") if canvi_de_nom else _("ja és en aquesta carpeta"))
    if carpeta == cami or carpeta.is_relative_to(cami):
        raise NoEsPotMoure(_("una carpeta no pot anar dins d'ella mateixa"))
    if not carpeta.is_dir():
        raise NoEsPotMoure(_("la carpeta no hi és"))
    if not cami.exists():
        raise NoEsPotMoure(_("ja no hi és"))
    plegat = nom.casefold()
    try:
        with os.scandir(carpeta) as it:
            # Canviar només les majúscules no topa amb ell mateix.
            igual = next((Path(e.path) for e in it if e.name.casefold() == plegat and Path(e.path) != cami), None)
    except OSError as e:
        raise NoEsPotMoure(str(e)) from e
    if igual is not None:
        raise JaHiEs(igual)
    return carpeta / nom


def mou(arrel: Path, cami: Path, carpeta: Path, nom: str | None = None) -> Path:
    """Mou un fitxer o una carpeta del vault a `carpeta` (o a l'arrel), amb el mateix nom o amb
    `nom`, i torna on ha anat a parar. No es reescriu cap enllaç (§19)."""
    cessio.comprova(cami)
    desti = desti_de(arrel, cami, carpeta, nom)
    fitxer.reintenta(os.rename, cami, desti)
    return desti


class MouEnPart(NoEsPotMoure):
    """`mou_diversos` s'ha aturat a `cami` per `error`: els `moguts` sí que s'han mogut."""

    def __init__(self, moguts: list[tuple[Path, Path]], cami: Path, error: Exception):
        super().__init__(str(error))
        self.moguts, self.cami, self.error = moguts, cami, error


def sense_inclosos(camins: list[Path]) -> list[Path]:
    """`camins` sense els que són dins d'un altre de la llista (ja es mouen amb la carpeta) ni
    els repetits, en l'ordre en què hi són."""
    camins = list(dict.fromkeys(Path(c) for c in camins))
    return [c for c in camins if not any(c != a and c.is_relative_to(a) for a in camins)]


def trasllats(arrel: Path, camins: list[Path], carpeta: Path) -> list[tuple[Path, Path]]:
    """On aniria a parar cada un de `camins` si es moguessin tots alhora a `carpeta` (§19):
    els que són dins d'un altre de la llista hi van amb ell, i els que ja són a `carpeta` no
    es mouen. `NoEsPotMoure` (o `JaHiEs`) si algun no es pot moure o si dos es dirien igual."""
    carpeta = Path(carpeta)
    resultat, noms = [], {}
    for cami in sense_inclosos(camins):
        if cami.parent == carpeta:
            continue
        desti = desti_de(arrel, cami, carpeta)
        if (altre := noms.get(desti.name.casefold())) is not None:
            raise NoEsPotMoure(_("«{}» i «{}» es dirien igual").format(
                altre.relative_to(arrel).as_posix(), cami.relative_to(arrel).as_posix()))
        noms[desti.name.casefold()] = cami
        resultat.append((cami, desti))
    return resultat


def mou_diversos(trasllats_: list[tuple[Path, Path]]) -> None:
    """Mou cada camí al seu destí (de `trasllats`). Si un no es pot moure, s'atura i dona
    `MouEnPart` amb els que ja s'han mogut. No es reescriu cap enllaç (§19)."""
    moguts = []
    for cami, desti in trasllats_:
        try:
            cessio.comprova(cami)
            if desti.exists():
                raise JaHiEs(desti)
            fitxer.reintenta(os.rename, cami, desti)
        except (OSError, NoEsPotMoure) as e:
            raise MouEnPart(moguts, cami, e) from e
        moguts.append((cami, desti))


def carpeta_comuna(arrel: Path, camins: list[Path]) -> Path:
    """La carpeta més endins que conté tots `camins` (on es crea la subcarpeta que els aplega)."""
    pares = [Path(c).parent for c in camins]
    return Path(os.path.commonpath(pares)) if pares else Path(arrel)


def canvia_nom(arrel: Path, cami: Path, nom: str) -> Path:
    """Canvia el nom d'un fitxer o d'una carpeta del vault, a la mateixa carpeta (§19)."""
    return mou(arrel, cami, Path(cami).parent, nom)


@dataclass
class CopiaDeFora:
    """Què ha passat en copiar fitxers de fora al vault (`copia_de_fora`)."""

    fets: list[tuple[Path, Path]] = field(default_factory=list)  # (l'original, la còpia)
    ja_hi_son: list[Path] = field(default_factory=list)  # ja eren dins del vault: no es dupliquen
    errors: list[tuple[Path, str]] = field(default_factory=list)

    @property
    def canviats_de_nom(self) -> list[tuple[Path, Path]]:
        return [(o, d) for o, d in self.fets if o.name != d.name]

    @property
    def amagats(self) -> list[Path]:
        """Les còpies que l'arbre no mostra mai (el nom comença per punt…)."""
        return [d for _o, d in self.fets if _amagat(d.name)]

    @property
    def formats_desconeguts(self) -> bool:
        """Si s'ha copiat, sol o dins d'una carpeta, algun fitxer que l'arbre només mostra si es
        demanen tots."""
        def desconegut(nom: str) -> bool:
            return not _amagat(nom) and tipus_de(nom) is None

        for _o, d in self.fets:
            if _amagat(d.name):
                continue
            if not d.is_dir():
                if desconegut(d.name):
                    return True
                continue
            for _c, subcarpetes, noms in os.walk(d):
                subcarpetes[:] = [s for s in subcarpetes if not s.startswith(".")]
                if any(map(desconegut, noms)):
                    return True
        return False


def _nom_per_copiar(carpeta: Path, origen: Path) -> Path:
    """`nom.pdf` o, si a `carpeta` ja n'hi ha un (sense distingir majúscules), `nom 2.pdf`…"""
    ocupats = {n.casefold() for n in os.listdir(carpeta)}
    base, extensio = (origen.name, "") if origen.is_dir() else (origen.stem, origen.suffix)
    nom, n = origen.name, 2
    while nom.casefold() in ocupats:
        nom, n = f"{base} {n}{extensio}", n + 1
    return carpeta / nom


def copia_dins(arrel: Path, camins: Iterable[Path], carpeta: Path) -> CopiaDeFora:
    """Copia fitxers i carpetes del vault a `carpeta`, també del vault (*Copia a…*, §19), amb les
    regles de `copia_de_fora`: a la mateixa carpeta, la còpia es diu `nom 2`. El que és dins
    d'una carpeta de la llista ja hi va amb ella. Les còpies són idèntiques: no es reescriu cap enllaç."""
    return copia_de_fora(arrel, sense_inclosos(list(camins)), carpeta, dins=True)


def copia_de_fora(arrel: Path, origens: Iterable[Path], carpeta: Path, dins: bool = False) -> CopiaDeFora:
    """Copia fitxers i carpetes de fora del vault (o, amb `dins`, del vault mateix) a `carpeta` (o a l'arrel), sense tocar els
    originals ni sobreescriure res (§19). Cada còpia es fa amb un nom provisional amagat i es
    canvia al final: si falla a mig camí, no en queda cap tros. Una que no es pot copiar no
    atura les altres. `NoEsPotMoure` si `carpeta` no val."""
    arrel, carpeta = Path(arrel), Path(carpeta)
    if not carpeta.is_relative_to(arrel):
        raise NoEsPotMoure(_("fora del vault"))
    if any(p.startswith(".") for p in carpeta.relative_to(arrel).parts):
        raise NoEsPotMoure(_("una carpeta amagada"))
    if not carpeta.is_dir():
        raise NoEsPotMoure(_("la carpeta no hi és"))
    real = arrel.resolve()
    resultat = CopiaDeFora()
    for origen in dict.fromkeys(Path(o) for o in origens):
        provisional = None
        try:
            if not origen.exists():
                raise NoEsPotMoure(_("no hi és, o Noto no hi té accés"))
            if origen.is_relative_to(arrel) or origen.resolve().is_relative_to(real):
                if origen.resolve() == real:
                    raise NoEsPotMoure(_("és el mateix vault"))
                if not dins:
                    resultat.ja_hi_son.append(origen)
                    continue
                if origen.is_dir() and carpeta.resolve().is_relative_to(origen.resolve()):
                    raise NoEsPotMoure(_("una carpeta no pot anar dins d'ella mateixa"))
            if real.is_relative_to(origen.resolve()):
                raise NoEsPotMoure(_("conté el vault"))
            if not origen.is_dir() and not origen.is_file():
                raise NoEsPotMoure(_("no és un fitxer ni una carpeta"))
            provisional = carpeta / f".noto-copia-{os.getpid()}-{time.monotonic_ns()}"
            if origen.is_dir():
                # Els enllaços simbòlics de dins es copien com a enllaços: seguir-los podria no acabar mai.
                shutil.copytree(origen, provisional, symlinks=True)
            else:
                shutil.copy2(origen, provisional)
            desti = _nom_per_copiar(carpeta, origen)
            fitxer.reintenta(os.rename, provisional, desti)
        except (OSError, NoEsPotMoure) as e:  # `shutil.Error` és un OSError
            if provisional is not None:
                _treu_provisional(provisional)
            resultat.errors.append((origen, _missatge_de_copia(e)))
            continue
        resultat.fets.append((origen, desti))
    return resultat


def _treu_provisional(cami: Path) -> None:
    if cami.is_dir():
        shutil.rmtree(cami, ignore_errors=True)
        return
    try:
        cami.unlink(missing_ok=True)
    except OSError:
        pass


def _missatge_de_copia(e: Exception) -> str:
    """`copytree` aplega els errors en una llista de (origen, destí, motiu): n'hi ha prou amb el primer."""
    if isinstance(e, shutil.Error) and e.args and isinstance(e.args[0], list) and e.args[0]:
        return str(e.args[0][0][-1])
    return (e.strerror if isinstance(e, OSError) else None) or str(e)


def crea_carpeta(arrel: Path, carpeta: Path, nom: str) -> Path:
    """Crea la carpeta `nom` dins de `carpeta` (o a l'arrel) i la torna (§19). `nom` pot portar
    subcarpetes (`a/b`): les que ja hi són es fan servir (amb les majúscules que tinguin) i
    les altres es creen. `JaHiEs` si l'última ja hi és (sense distingir majúscules), i
    `NoEsPotMoure` si un tram no pot ser un nom o el camí no és dins del vault."""
    arrel, carpeta = Path(arrel), Path(carpeta)
    parts = [t.strip() for t in nom.replace("\\", "/").strip().strip("/").split("/")]
    if not carpeta.is_relative_to(arrel) or not carpeta.is_dir():
        raise NoEsPotMoure(_("la carpeta no hi és"))
    if any(t.startswith(".") for t in carpeta.relative_to(arrel).parts):
        raise NoEsPotMoure(_("una carpeta amagada"))
    if not all(nom_valid(t) for t in parts):
        raise NoEsPotMoure(_("no pot ser el nom d'una carpeta"))
    actual = carpeta
    for i, tram in enumerate(parts):
        igual = None
        if actual.is_dir():
            try:
                with os.scandir(actual) as it:
                    igual = next((Path(e.path) for e in it if e.name.casefold() == tram.casefold()), None)
            except OSError as e:
                raise NoEsPotMoure(str(e)) from e
        if igual is not None and (i == len(parts) - 1 or not igual.is_dir()):
            raise JaHiEs(igual)
        actual = igual or actual / tram
    actual.mkdir(parents=True)
    return actual


_RE_MARKDOWN = re.compile(r"!?\[[^\]\n]*\]\((?P<desti><[^>\n]+>|[^)\s]+)(?:\s+\"[^\"\n]*\")?\)")
_RE_ESQUEMA = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


@dataclass(frozen=True)
class EnllacAfectat:
    """Un enllaç que portaria a un altre lloc (o enlloc) si es mou un fitxer (§19)."""

    nota: Path  # on és l'enllaç, abans de moure
    text: str  # tal com és escrit, `[[…]]` o `[…](…)`
    desti: Path  # on porta ara (abans de moure)
    inici: int = 0  # on és dins del text de la nota (amb salts `\n`)
    fi: int = 0
    nou: str | None = None  # com s'ha d'escriure perquè continuï portant-hi, o None si no es pot


FORMATS = ("shortest", "relative", "absolute")


def format_enllacos(arrel: Path) -> str:
    """Com escriu els camins dels enllaços el vault (`.obsidian/app.json`, `newLinkFormat`): el
    més curt (el normal), relatiu a la nota o des de l'arrel."""
    f = config_obsidian(arrel).get("newLinkFormat", "shortest")
    return f if f in FORMATS else "shortest"


def actualitza_sempre(arrel: Path) -> bool:
    """Si Obsidian reescriu els enllaços sense preguntar (`alwaysUpdateLinks`)."""
    return config_obsidian(arrel).get("alwaysUpdateLinks") is True


def _relatiu_md(desti: str) -> str | None:
    """El camí d'un enllaç Markdown, si és a un fitxer (no una adreça ni `#secció`)."""
    d = desti.strip()
    if d.startswith("<") and d.endswith(">"):
        d = d[1:-1]
    d = unquote(d.split("#", 1)[0]).replace("\\", "/")
    if not d or _RE_ESQUEMA.match(d) or d.startswith("//"):
        return None
    return d


def _index_de(arrel: Path, camins: list[str]) -> Index:
    """Un índex amb aquests camins, sense mirar el disc (per veure com quedaria)."""
    index = Index(arrel)
    index.posa_camins(camins)
    return index


def _candidats(objectiu: str, carpeta_nota: str, format_: str) -> list[str]:
    """Les maneres d'escriure el camí a `objectiu` (relatiu al vault), la del format primer;
    sempre s'acaba amb el camí des de l'arrel."""
    curt = posixpath.basename(objectiu)
    relatiu = posixpath.relpath(objectiu, carpeta_nota or ".")
    primer = {"shortest": curt, "relative": relatiu, "absolute": objectiu}[format_]
    return list(dict.fromkeys([primer, objectiu]))


def enllac_a(index: Index, nota: Path, objectiu: Path) -> str | None:
    """L'enllaç `[[…]]` que, escrit a `nota`, porta a `objectiu` (tots dos del vault
    d'`index`): amb el camí que demana `newLinkFormat` si porta on ha de portar, i si no, el
    camí des de l'arrel; una nota sense `.md`, com Obsidian (§19). None si no és del vault."""
    try:
        relatiu = Path(objectiu).relative_to(index.arrel).as_posix()
        carpeta = posixpath.dirname(Path(nota).relative_to(index.arrel).as_posix())
    except ValueError:
        return None
    if relatiu.casefold() not in index._index():
        index.invalida()  # un fitxer nou
        if relatiu.casefold() not in index._index():
            return None
    objectiu_cf = relatiu.casefold()
    for c in _candidats(relatiu, carpeta, format_enllacos(index.arrel)):
        if tipus_de(c) == NOTA:
            c = c[:-3]
        trobat = index._resol(c, Path(nota))
        if trobat is not None and trobat.casefold() == objectiu_cf:
            return f"[[{c}]]"
    return None


def _nou_wiki(text: str, objectiu: str, nota_despres: Path, despres: Index, format_: str) -> str | None:
    """`text` (`[[…]]` o `![[…]]`) amb el destí canviat perquè, des de `nota_despres`, porti a
    `objectiu`; la secció, el bloc i el text visible es conserven."""
    obertura = text.index("[[") + 2
    interior = text[obertura:-2]
    tros = interior.split("|", 1)[0].split("#", 1)[0]
    if tros.endswith("\\"):  # `[[nota\|text]]` dins d'una taula
        tros = tros[:-1]
    davant = len(tros) - len(tros.lstrip())
    escrit = tros.strip()
    amb_md = escrit.casefold().endswith(".md")
    carpeta = posixpath.dirname(nota_despres.relative_to(despres.arrel).as_posix())
    for c in _candidats(objectiu, carpeta, format_):
        if c.casefold().endswith(".md") and not amb_md:
            c = c[:-3]  # [[nota]], com Obsidian, si no s'hi havia escrit `.md`
        if despres._resol(c, nota_despres) == objectiu:
            return text[:obertura] + tros[:davant] + c + interior[davant + len(escrit):] + "]]"
    return None


def _nou_md(text: str, m: re.Match, inici: int, objectiu: str, carpeta_nota: str,
            existents: dict[str, str], format_: str) -> str | None:
    """L'enllaç Markdown amb el camí canviat; la `#secció` i el títol es conserven."""
    escrit = m.group("desti")
    angles = escrit.startswith("<") and escrit.endswith(">")
    nu = escrit[1:-1] if angles else escrit
    _cami, coixinet, seccio = nu.partition("#")
    # Un enllaç Markdown no es busca pel nom: el «més curt» és el relatiu a la nota.
    for c in _candidats(objectiu, carpeta_nota, "relative" if format_ == "shortest" else format_):
        if _resol_md(carpeta_nota, c, existents) != objectiu:
            continue
        if angles:
            c = f"<{c}>"
        elif "%" in nu:
            c = quote(c, safe="/")
        else:
            c = c.replace(" ", "%20")
        a, b = m.start("desti") - inici, m.end("desti") - inici
        return text[:a] + c + (coixinet + seccio) + text[b:]
    return None


def enllacos_afectats(arrel: Path, textos: list[tuple[Path, str]], cami: Path, carpeta: Path,
                      format_: str = "shortest", nom: str | None = None) -> list[EnllacAfectat]:
    """Els enllaços que portarien a un altre lloc (o enlloc) si `cami` (un fitxer o una
    carpeta) es mogués a `carpeta` (amb el nom `nom`, si se li canvia): es resol cada enllaç com ara i com quedaria, amb les
    regles d'`Index`, i es comparen.

    Hi surten els `[[carpeta/nom]]` i els enllaços Markdown `[…](camí)` que hi porten (o que
    surten d'una nota moguda), i els `[[nom]]` d'un nom repetit, on guanya el més proper. Un
    `[[nom]]` d'un nom únic es continua resolent igual si només es mou; si se li canvia el nom,
    també hi surt. `textos` són les notes del vault, com
    les dona `Textos.textos`.

    Cada un porta, a `nou`, com s'hauria d'escriure perquè continuï portant on porta ara, en
    el format del vault (`format_enllacos`), o el camí des de l'arrel si en aquell format no hi
    portaria; `None` si no hi ha manera."""
    cami = Path(cami)
    return enllacos_afectats_diversos(arrel, textos, [(cami, Path(carpeta) / (cami.name if nom is None else nom))],
                                      format_)


def enllacos_afectats_diversos(arrel: Path, textos: list[tuple[Path, str]], trasllats: list[tuple[Path, Path]],
                               format_: str = "shortest") -> list[EnllacAfectat]:
    """Com `enllacos_afectats`, si es moguessin alhora tots els `trasllats` (camí → on va a
    parar; cap dins d'un altre): un enllaç entre dos fitxers que es mouen junts es resol on
    queden tots dos."""
    arrel = Path(arrel)
    parelles = [(Path(c).relative_to(arrel).as_posix(), Path(d).relative_to(arrel).as_posix()) for c, d in trasllats]

    def trasllada(r: str) -> str:
        for vell, nou in parelles:
            if r == vell or r.startswith(vell + "/"):
                return nou + r[len(vell):]
        return r

    abans = Index(arrel)
    camins = abans.camins()
    despres = _index_de(arrel, [trasllada(r) for r in camins])
    existents_abans = {r.casefold(): r for r in camins}
    existents_despres = {trasllada(r).casefold(): trasllada(r) for r in camins}
    resultat = []
    for nota, text in textos:
        relatiu = nota.relative_to(arrel).as_posix()
        nota_despres = arrel / trasllada(relatiu)
        zones = calcula_zones(text)
        for e in enllacos.troba(text, zones):
            desti = e.desti.removesuffix("\\")  # `[[nota\|text]]` dins d'una taula
            if not desti:
                continue
            ara = abans._resol(desti, nota)
            if ara is None:
                continue
            objectiu = trasllada(ara)
            if despres._resol(desti, nota_despres) != objectiu:
                escrit = text[e.inici:e.fi]
                resultat.append(EnllacAfectat(
                    nota, escrit, arrel / ara, e.inici, e.fi,
                    _nou_wiki(escrit, objectiu, nota_despres, despres, format_)))
        for m in _RE_MARKDOWN.finditer(text):
            if zones.a(m.start()) is not None or (desti := _relatiu_md(m.group("desti"))) is None:
                continue
            ara = _resol_md(posixpath.dirname(relatiu), desti, existents_abans)
            if ara is None:
                continue
            objectiu = trasllada(ara)
            carpeta_despres = posixpath.dirname(trasllada(relatiu))
            if _resol_md(carpeta_despres, desti, existents_despres) != objectiu:
                resultat.append(EnllacAfectat(
                    nota, m.group(0), arrel / ara, m.start(), m.end(),
                    _nou_md(m.group(0), m, m.start(), objectiu, carpeta_despres, existents_despres, format_)))
    return resultat


def reescriu(text: str, afectats: list[EnllacAfectat]) -> str:
    """El text d'una nota amb els enllaços `afectats` (seus, amb les posicions d'aquest mateix
    text) escrits de nou. Els que no es poden reescriure (`nou` és None) es deixen com són."""
    for e in sorted(afectats, key=lambda e: e.inici, reverse=True):
        if e.nou is not None and text[e.inici:e.fi] == e.text:
            text = text[:e.inici] + e.nou + text[e.fi:]
    return text


def reescriu_cru(cru: str, afectats: list[EnllacAfectat]) -> str:
    """Com `reescriu`, però sobre el text tal com és al fitxer: les posicions dels enllaços són
    del text amb salts `\n` (`Textos`), i els `\r\n` del fitxer es conserven tal com són."""
    if "\r\n" not in cru:
        return reescriu(cru, afectats)
    trets, n = [], 0  # on queda, al text amb `\n`, cada `\r` que s'hi ha tret
    for m in re.finditer("\r\n", cru):
        trets.append(m.start() - n)
        n += 1
    for e in sorted(afectats, key=lambda e: e.inici, reverse=True):
        a, b = e.inici + bisect.bisect_right(trets, e.inici), e.fi + bisect.bisect_left(trets, e.fi)
        if e.nou is not None and cru[a:b] == e.text:
            cru = cru[:a] + e.nou + cru[b:]
    return cru


def _resol_md(carpeta: str, desti: str, existents: dict[str, str]) -> str | None:
    """On porta un enllaç Markdown: relatiu a la carpeta de la nota i, si no, des de l'arrel
    del vault, sense distingir majúscules. `existents`: en minúscules → el camí relatiu."""
    for base in (carpeta, ""):
        r = posixpath.normpath(posixpath.join(base, desti.lstrip("/")))
        if r != ".." and not r.startswith("../") and r.casefold() in existents:
            return existents[r.casefold()]
    return None


class NotaVault(Element):
    """Una nota del vault oberta a l'editor (§19). No és del projecte: no compta, no surt
    a la cerca del projecte i les seves instantànies van al `.versions/` del vault."""

    @property
    def nom(self) -> str:
        return self.cami.stem

    @property
    def titol(self) -> str:
        """Com a Obsidian: el nom del fitxer."""
        return self.cami.stem
