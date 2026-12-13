"""Corrector ortogràfic (P8): Hunspell cridat amb `ctypes`, sense dependències de Python.

- La biblioteca és la del sistema (Linux, Flatpak) o la que porta el paquet
  (Windows, al costat de l'executable).
- Els diccionaris es busquen a les carpetes habituals i, si no n'hi ha, a
  `noto/dades/diccionaris` (català i castellà, dins de Noto).
- El diccionari personal del projecte és `diccionari.txt` a l'arrel: una
  paraula per línia, les línies que comencen amb `#` són comentaris.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import functools
import os
import re
import sys
from pathlib import Path

from ..i18n import _
from . import fitxer

NOMS_BIBLIOTECA = [
    "libhunspell-1.7.so.0",
    "libhunspell-1.7.so",
    "libhunspell-1.7.0.dylib",
    "libhunspell-1.7-0.dll",
    "hunspell.dll",
]
DICCIONARI_PERSONAL = "diccionari.txt"
DICCIONARIS_PROPIS = Path(__file__).resolve().parents[1] / "dades" / "diccionaris"
# La variant de cada llengua quan el document només en diu el codi (`ca`, `es`, `en`): el
# català de Catalunya i el castellà d'Espanya, no la primera de la llista (§10).
_ALTERNATIVES = {"ca": ["ca", "ca_ES"], "es": ["es_ES", "es"], "en": ["en_US", "en_GB", "en"]}

# Una paraula: lletres, amb apòstrofs, guionets i punts volats al mig.
RE_PARAULA = re.compile(r"[^\W\d_]+(?:['’·\-][^\W\d_]+)*'?")

_biblioteca: ctypes.CDLL | None | bool = False  # False: encara no s'ha buscat


class CorrectorNoDisponible(Exception):
    pass


def biblioteca() -> ctypes.CDLL | None:
    """La biblioteca de Hunspell, o None si no n'hi ha cap."""
    global _biblioteca
    if _biblioteca is not False:
        return _biblioteca
    candidats: list[str] = []
    if os.environ.get("NOTO_HUNSPELL"):
        candidats.append(os.environ["NOTO_HUNSPELL"])
    carpeta = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    for nom in NOMS_BIBLIOTECA:
        candidats += [str(carpeta / nom), nom]
    for nom in ("hunspell-1.7", "hunspell"):
        trobat = ctypes.util.find_library(nom)
        if trobat:
            candidats.append(trobat)
    _biblioteca = None
    for candidat in candidats:
        try:
            lib = ctypes.CDLL(candidat)
        except OSError:
            continue
        _declara(lib)
        _biblioteca = lib
        break
    return _biblioteca


def _declara(lib: ctypes.CDLL) -> None:
    llista = ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p))
    lib.Hunspell_create.restype = ctypes.c_void_p
    lib.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    lib.Hunspell_destroy.argtypes = [ctypes.c_void_p]
    lib.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.Hunspell_suggest.argtypes = [ctypes.c_void_p, llista, ctypes.c_char_p]
    lib.Hunspell_free_list.argtypes = [ctypes.c_void_p, llista, ctypes.c_int]
    lib.Hunspell_add.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.Hunspell_get_dic_encoding.restype = ctypes.c_char_p
    lib.Hunspell_get_dic_encoding.argtypes = [ctypes.c_void_p]


def carpetes_diccionaris() -> list[Path]:
    carpetes = []
    if os.environ.get("NOTO_DICCIONARIS"):
        carpetes += [Path(p) for p in os.environ["NOTO_DICCIONARIS"].split(os.pathsep)]
    carpetes += [
        Path("/app/share/hunspell"),
        Path("/usr/share/hunspell"),
        Path("/usr/local/share/hunspell"),
        Path("/usr/share/myspell"),
        Path.home() / ".local" / "share" / "hunspell",
    ]
    # Els que porta Noto (català i castellà), si el sistema no en té: Windows, o el
    # Flatpak sense l'idioma instal·lat (els fitxers hi són, però són enllaços trencats).
    carpetes.append(DICCIONARIS_PROPIS)
    return [c for c in carpetes if c.is_dir()]


def troba_diccionari(idioma: str) -> tuple[Path, Path] | None:
    """Els fitxers `.aff` i `.dic` d'un idioma (`ca`, `es`, `ca_ES`…)."""
    idioma = idioma.strip()
    base = idioma.replace("-", "_").split("_")[0].lower()
    # Tal com és primer (`ca_ES-valencia`), després amb `_` (`en-GB` → `en_GB`).
    alternatives = _ALTERNATIVES.get(base, [base, f"{base}_{base.upper()}"])
    noms = list(dict.fromkeys([idioma, idioma.replace("-", "_"), *alternatives]))
    for carpeta in carpetes_diccionaris():
        for nom in noms:
            aff, dic = carpeta / f"{nom}.aff", carpeta / f"{nom}.dic"
            if aff.is_file() and dic.is_file():
                return aff, dic
    return None


def _real(cami: Path) -> Path:
    try:
        return cami.resolve()
    except OSError:
        return cami


@functools.cache
def disponibles() -> tuple[str, ...]:
    """`idiomes_disponibles`, mirat un sol cop per sessió (`disponibles.cache_clear()` el refà)."""
    return tuple(idiomes_disponibles())


def llengua(idioma: str) -> str:
    """El codi de la llengua, sense la variant: `ca_ES-valencia` → `ca`, `en-GB` → `en`."""
    return idioma.strip().replace("-", "_").split("_")[0].lower()


def idiomes_disponibles() -> list[str]:
    """Les llengües que tenen diccionari, una per llengua i pel codi curt (`ca`, `en`, `es`):
    el diccionari és el que en dona `troba_diccionari` (el català de Catalunya, el castellà
    d'Espanya…). Les variants (`es_MX`, `ca_ES-valencia`) no hi surten: n'hi pot haver
    vint, i qui les vol les escriu a `idioma:`."""
    llengues: set[str] = set()
    for carpeta in carpetes_diccionaris():
        for aff in carpeta.glob("*.aff"):
            if aff.is_file() and aff.with_suffix(".dic").is_file():
                llengues.add(llengua(aff.stem))
    return sorted((l for l in llengues if l and troba_diccionari(l) is not None), key=str.lower)


def mateix_diccionari(a: str, b: str) -> bool:
    """Si els dos idiomes fan servir el mateix diccionari (`ca` i `ca_ES`), o si són el mateix
    codi i no n'hi ha cap."""
    da, db = troba_diccionari(a), troba_diccionari(b)
    if da is None or db is None:
        return a.strip() == b.strip()
    return _real(da[0]) == _real(db[0])


def idioma_seguent(actual: str, disponibles: list[str]) -> str | None:
    """La llengua que ve després de la d'`actual` a `disponibles` (en cercle; `es_MX` és
    `es`), o la primera si no hi és. None si no n'hi ha cap."""
    if not disponibles:
        return None
    for i, nom in enumerate(disponibles):
        if llengua(nom) == llengua(actual):
            return disponibles[(i + 1) % len(disponibles)]
    return disponibles[0]


class Diccionari:
    """Un diccionari de Hunspell carregat, amb les paraules afegides en aquesta sessió."""

    def __init__(self, aff: Path, dic: Path):
        lib = biblioteca()
        if lib is None:
            raise CorrectorNoDisponible(_("no s'ha trobat la biblioteca de Hunspell"))
        self._lib = lib
        self._h = lib.Hunspell_create(os.fsencode(aff), os.fsencode(dic))
        if not self._h:
            raise CorrectorNoDisponible(_("no s'ha pogut carregar {}").format(dic))
        codificacio = (lib.Hunspell_get_dic_encoding(self._h) or b"UTF-8").decode("ascii")
        self._codificacio = codificacio.replace("ISO8859", "ISO-8859")
        self._cau: dict[str, bool] = {}

    @classmethod
    def per_idioma(cls, idioma: str) -> "Diccionari":
        trobat = troba_diccionari(idioma)
        if trobat is None:
            raise CorrectorNoDisponible(_("no hi ha cap diccionari per a «{}»").format(idioma))
        return cls(*trobat)

    def _codifica(self, paraula: str) -> bytes | None:
        try:
            return paraula.encode(self._codificacio)
        except (UnicodeEncodeError, LookupError):
            return None

    def _hunspell(self, paraula: str) -> bool:
        b = self._codifica(paraula)
        return b is not None and bool(self._lib.Hunspell_spell(self._h, b))

    def es_correcta(self, paraula: str) -> bool:
        resultat = self._cau.get(paraula)
        if resultat is None:
            resultat = self._hunspell(paraula)
            if not resultat and paraula.endswith("'"):
                resultat = self._hunspell(paraula[:-1])
            if not resultat and "-" in paraula:
                resultat = all(self._hunspell(p) for p in paraula.split("-") if p)
            self._cau[paraula] = resultat
        return resultat

    def suggeriments(self, paraula: str, maxim: int = 8) -> list[str]:
        b = self._codifica(paraula)
        if b is None:
            return []
        llista = ctypes.POINTER(ctypes.c_char_p)()
        n = self._lib.Hunspell_suggest(self._h, ctypes.byref(llista), b)
        try:
            return [llista[i].decode(self._codificacio, "replace") for i in range(min(n, maxim))]
        finally:
            self._lib.Hunspell_free_list(self._h, ctypes.byref(llista), n)

    def afegeix(self, paraula: str) -> None:
        """Accepta la paraula en aquesta sessió (no l'escriu enlloc)."""
        b = self._codifica(paraula)
        if b is not None:
            self._lib.Hunspell_add(self._h, b)
        self._cau[paraula] = True

    def __del__(self):
        if getattr(self, "_h", None):
            self._lib.Hunspell_destroy(self._h)
            self._h = None


def paraules(text: str) -> list[tuple[int, int, str]]:
    """Les paraules del text que el corrector ha de mirar: (inici, fi, paraula)."""
    return [(m.start(), m.end(), m.group()) for m in RE_PARAULA.finditer(text)]


def paraules_de_noms(noms: list[str]) -> set[str]:
    """Les paraules dels títols i àlies (noms de personatges, llocs…)."""
    return {m.group() for nom in noms for m in RE_PARAULA.finditer(nom)}


class DiccionariPersonal:
    """`diccionari.txt` d'un projecte. Afegir-hi una paraula no toca res més del fitxer."""

    def __init__(self, arrel: Path):
        self.cami = Path(arrel) / DICCIONARI_PERSONAL

    def paraules(self) -> list[str]:
        if not self.cami.is_file():
            return []
        text = fitxer.llegeix(self.cami).text
        return [l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]

    def afegeix(self, paraula: str) -> None:
        paraula = paraula.strip()
        if not paraula or paraula in self.paraules():
            return
        if self.cami.is_file():
            llegit = fitxer.llegeix(self.cami)
            text, salt, empremta, bom = llegit.text, llegit.salt, llegit.empremta, llegit.bom
            if text and not text.endswith("\n"):
                text += salt
        else:
            text, salt, empremta, bom = "", "\n", None, False
        fitxer.desa(self.cami, text + paraula + salt, empremta=empremta, bom=bom)
