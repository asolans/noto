"""El que Noto recorda d'un projecte, dins del projecte (`01 - Format.md`, §35).

Dos fitxers JSON, a la carpeta del projecte:

- `noto.json`, el que l'usuari ha configurat (`CONFIGURACIO`): composicions, consultes i
  taules desades, el vault de recerca i les seves plantilles, el mode recerca, les opcions
  de les tasques, els capítols exclosos en compilar, la coberta de l'EPUB i els punts de llibre.
- `.noto/estat.json`, on s'havia deixat la feina (la resta de claus): cursors, pàgines,
  darrer document. Com tot el que hi ha a `.noto/` (P1), es pot esborrar sense perdre res
  que s'hagi escrit o configurat.

Abans de cada consulta es mira si el fitxer ha canviat al disc (una sincronització, un altre
programa) i, si és així, es torna a llegir: un canvi s'aplica sempre sobre el que hi ha. Un
`noto.json` que no s'entén no se sobreescriu mai.
"""

from __future__ import annotations

import json
import os
from collections.abc import MutableMapping
from pathlib import Path

from . import fitxer, reanomena
from .projecte import FITXER_PROJECTE

FITXER_CONFIG = "noto.json"
FITXER_ESTAT = reanomena.REGISTRE.parent / "estat.json"
VERSIO = 1
CONFIGURACIO = ("vault", "plantilles", "mode_recerca", "composicions", "consultes", "taules", "tasques",
                "compilacio_exclosos", "coberta_epub", "punts")


def es_projecte(arrel) -> bool:
    return (Path(arrel) / FITXER_PROJECTE).is_file()


def cami_relatiu(cami, arrel) -> str:
    """`cami` tal com es desa a `noto.json`: relatiu al projecte, amb `/`, o absolut si no
    es pot (a Windows, un altre disc)."""
    try:
        return Path(os.path.relpath(cami, arrel)).as_posix()
    except ValueError:
        return Path(cami).absolute().as_posix()


def cami_absolut(valor: str, arrel) -> Path:
    return Path(os.path.normpath(Path(arrel).absolute() / valor))


class _Fitxer:
    """Un dels dos fitxers: les dades a memòria i com era al disc."""

    def __init__(self, cami: Path, protegit: bool):
        self.cami = cami
        self.protegit = protegit  # si no s'entén, no s'hi escriu
        self.dades: dict = {}
        self.malmes = False
        self._vist: object = ()  # encara no s'ha llegit
        self._empremta: fitxer.Empremta | None = None
        self._text = self._serialitza()

    def _serialitza(self) -> str:
        return json.dumps(self.dades, ensure_ascii=False, indent=1) + "\n"

    def _signatura(self):
        try:
            s = self.cami.stat()
        except OSError:
            return None
        return s.st_mtime_ns, s.st_size, s.st_ino

    def refresca(self) -> None:
        ara = self._signatura()
        if ara == self._vist:
            return
        primer, self._vist = self._vist == (), ara
        if ara is None:
            self._empremta, self.malmes = None, False
            if primer:
                return
            self.dades = {}  # l'han esborrat
            self._text = self._serialitza()
            return
        try:
            llegit = fitxer.llegeix(self.cami)
            dades = json.loads(llegit.text)
            if not isinstance(dades, dict):
                raise ValueError
        except (OSError, ValueError):
            self.malmes = True
            self.dades = {}
            actual = None
            if not self.protegit:
                try:
                    actual = fitxer.empremta_actual(self.cami)
                except OSError:
                    pass
            self._empremta = actual
        else:
            self.malmes = False
            self.dades, self._empremta = dades, llegit.empremta
        self._text = self._serialitza()

    def desa(self) -> bool:
        """Escriu les dades, si han canviat. Fals si no s'ha pogut."""
        text = self._serialitza()
        if text == self._text:
            return True
        if self.malmes and self.protegit:
            return False
        try:
            self.cami.parent.mkdir(exist_ok=True)
            self._empremta = fitxer.desa(self.cami, text, empremta=self._empremta)
        except (OSError, fitxer.ConflicteExtern):
            return False
        self._text, self.malmes = text, False
        self._vist = self._signatura()
        return True

    def es_al_disc(self) -> bool:
        """Si el que hi ha al disc és exactament el que hi ha a memòria."""
        try:
            return json.loads(self.cami.read_text(encoding="utf-8")) == self.dades
        except FileNotFoundError:
            return not self.dades
        except (OSError, ValueError):
            return False


class DadesDelProjecte(MutableMapping):
    """Les dades d'un projecte, com un sol diccionari: cada clau va al seu fitxer."""

    def __init__(self, arrel):
        self.arrel = Path(arrel)
        self.config = _Fitxer(self.arrel / FITXER_CONFIG, protegit=True)
        self.estat = _Fitxer(self.arrel / FITXER_ESTAT, protegit=False)
        self.refresca()

    def refresca(self) -> None:
        self.config.refresca()
        self.estat.refresca()

    def _de(self, clau: str) -> dict:
        return (self.config if clau in CONFIGURACIO else self.estat).dades

    def __getitem__(self, clau):
        return self._de(clau)[clau]

    def __setitem__(self, clau, valor) -> None:
        if clau in CONFIGURACIO and not self.config.dades:
            self.config.dades["versio"] = VERSIO
        self._de(clau)[clau] = valor

    def __delitem__(self, clau) -> None:
        del self._de(clau)[clau]

    def __iter__(self):
        yield from (k for k in self.config.dades if k in CONFIGURACIO)
        yield from (k for k in self.estat.dades if k not in CONFIGURACIO)

    def __len__(self) -> int:
        return sum(1 for _k in self)

    def del_vault(self, nom: str, crea: bool = False) -> dict:
        """Els cursors i les pàgines dels fitxers del vault que es diu `nom` (la carpeta)."""
        vaults = self.estat.dades.get("vaults")
        if not isinstance(vaults, dict):
            vaults = {}
            if crea:
                self.estat.dades["vaults"] = vaults
        p = vaults.get(nom)
        if not isinstance(p, dict):
            p = {}
            if crea:
                vaults[nom] = p
        return p

    def desa(self) -> bool:
        config, estat = self.config.desa(), self.estat.desa()
        return config and estat

    def es_al_disc(self) -> bool:
        return self.config.es_al_disc() and self.estat.es_al_disc()
