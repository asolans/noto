"""Model d'un projecte Fàbula (annex A i `01 - Format.md`, §3–4, §9)."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..i18n import _
from . import cessio, fitxer, paperera, reanomena, sincronitzacio, versions
from .capcalera import Capcalera
from .document import Document
from .enllacos import Enllac, troba as troba_enllacos
from .escenes import Escena, Estructura, analitza
from .marques import zones
from .noms import normalitza, nou_id, ordre_natural, titol_de_nom, treu_prefix
from .recompte import compta

MANUSCRIT = "manuscrit"
PLANTILLES = "plantilles"
FITXER_PROJECTE = "projecte.md"
DIARI = Path(".fabula") / "diari.csv"
ESTATS_DE_FABRICA = ["esborrany", "revisat", "final"]  # els de Fàbula, sense `estats:`
VALORS_SI = {"si"}  # Fàbula no accepta cap altre valor

# Ordre dels grups a l'arbre i a les llistes: primer els de fàbrica i després la resta,
# en ordre natural. El nom de la carpeta no canvia (Fàbula els fa en minúscula).
ORDRE_GRUPS = ("personatges", "llocs", "notes", "idees", "recerca")


def clau_de_grup(nom: str) -> tuple:
    plec = nom.casefold()
    if plec in ORDRE_GRUPS:
        return (0, ORDRE_GRUPS.index(plec))
    return (1, ordre_natural(nom))


_RE_DIARI = re.compile(r"^(\d{4}-\d{2}-\d{2}),(\d+),(\d+)\s*$")


class NoEsProjecte(Exception):
    pass


class CapitolTancat(Exception):
    """S'ha intentat desar un capítol amb `tancat: si` sense confirmar-ho (P5)."""


class Element:
    """Un fitxer `.md` del projecte: capítol, fitxa o `projecte.md`."""

    nomes_lectura = False

    def __init__(self, cami: Path, arrel: Path, grup: str, llegit: fitxer.TextLlegit):
        self.cami = cami
        self.arrel = arrel
        self.relatiu = cami.relative_to(arrel).as_posix()
        self.instantania = None
        self.grup = grup
        self.bom = llegit.bom
        self.original = llegit.text
        self.empremta = llegit.empremta
        self.document = Document.de_text(llegit.text)
        self._cau: tuple[str, dict] | None = None

    @classmethod
    def llegeix(cls, cami: Path, arrel: Path, grup: str):
        return cls(cami, arrel, grup, fitxer.llegeix(cami))

    @property
    def instantania(self) -> Path | None:
        """La darrera automàtica d'aquesta sessió, si se n'ha fet."""
        return self._instantania

    @instantania.setter
    def instantania(self, cami: Path | None) -> None:
        self._instantania = cami
        self._hora_instantania = time.time()

    def _cal_instantania(self) -> bool:
        """Abans del primer desat de la sessió i, després, si fa una hora de la darrera."""
        return self.instantania is None or abs(time.time() - self._hora_instantania) >= versions.INTERVAL_S

    def reubica(self, cami: Path) -> None:
        """El fitxer s'ha reanomenat (el contingut és el mateix)."""
        self.cami = cami
        self.relatiu = cami.relative_to(self.arrel).as_posix()

    def ha_canviat_al_disc(self) -> bool:
        actual = fitxer.empremta_actual(self.cami)
        return actual is None or actual.resum != self.empremta.resum

    def recarrega(self) -> Path | None:
        """Torna a llegir el fitxer del disc.

        Si hi havia canvis sense desar, abans es desen a `.versions/` (P4) i
        se'n torna el camí. La propera vegada que es desi es farà una
        instantània nova, perquè el fitxer del disc ja no és el que es va obrir.
        """
        llegit = fitxer.llegeix(self.cami)
        guardats = None
        if self.modificat:
            guardats = versions.desa(self.arrel, self.relatiu, fitxer.codifica(self.document.text(), self.bom))
        self.bom = llegit.bom
        self.original = llegit.text
        self.empremta = llegit.empremta
        self.document = Document.de_text(llegit.text)
        self.instantania = None
        self._cau = None
        return guardats

    # -- capçalera

    @property
    def capcalera(self) -> Capcalera:
        return self.document.capcalera

    @property
    def nom(self) -> str:
        return treu_prefix(self.cami.stem)

    @property
    def titol(self) -> str:
        return (
            self.capcalera.text_de("titol")
            or self.estructura.titol
            or titol_de_nom(self.cami.stem)
        )

    @property
    def id(self) -> str | None:
        return self.capcalera.text_de("id") or None

    @property
    def alies(self) -> list[str]:
        return self.capcalera.llista("alies") + self.capcalera.llista("aliases")

    @property
    def etiquetes(self) -> list[str]:
        return self.capcalera.llista("etiquetes") + self.capcalera.llista("tags")

    # -- cos

    def _analisi(self) -> dict:
        """Memòria cau de l'anàlisi del cos; es buida quan el cos canvia."""
        cos = self.document.cos
        if self._cau is None or self._cau[0] is not cos:
            self._cau = (cos, {})
        return self._cau[1]

    def _zones(self):
        cau = self._analisi()
        if "zones" not in cau:
            cau["zones"] = zones(self.document.cos)
        return cau["zones"]

    @property
    def estructura(self) -> Estructura:
        cau = self._analisi()
        if "estructura" not in cau:
            cau["estructura"] = analitza(self.document.cos, self._zones())
        return cau["estructura"]

    @property
    def enllacos(self) -> list[Enllac]:
        cau = self._analisi()
        if "enllacos" not in cau:
            cau["enllacos"] = troba_enllacos(self.document.cos, self._zones())
        return cau["enllacos"]

    @property
    def paraules(self) -> int:
        return compta(self.document.cos)

    # -- desat

    @property
    def modificat(self) -> bool:
        return self.document.text() != self.original

    def desa(self, sobreescriu: bool = False) -> None:
        """Desa el document si ha canviat (P3: si no, no s'hi escriu res).

        Si el fitxer ha canviat al disc des que es va llegir, llança
        `ConflicteExtern`. Amb `sobreescriu`, en canvi, s'hi escriu igualment
        (i, si havia desaparegut, es torna a crear), però el que hi havia al
        disc es desa abans a `.versions/` (P4).
        """
        if self.modificat or sobreescriu:
            cessio.comprova(self.cami)
        empremta = self.empremta
        if sobreescriu:
            disc = fitxer.llegeix_dades(self.cami)
            igual = disc is not None and disc[1].resum == self.empremta.resum
            if igual and not self.modificat:
                return
            if disc is not None and not igual:
                versions.desa(self.arrel, self.relatiu, disc[0])
            empremta = disc[1] if disc else None
        elif not self.modificat:
            return
        elif self.ha_canviat_al_disc():
            raise fitxer.ConflicteExtern(self.cami, "ha canviat al disc des que es va llegir")
        if self._cal_instantania():
            # P4: una còpia exacta a .versions/ del que hi ha al disc, abans de canviar-ho.
            original = fitxer.codifica(self.original, self.bom)
            self.instantania = versions.desa(self.arrel, self.relatiu, original)
        text = self.document.text()
        self.empremta = fitxer.desa(self.cami, text, empremta=empremta, bom=self.bom)
        self.original = text

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.relatiu}>"


class Capitol(Element):
    @property
    def estat(self) -> str | None:
        return self.capcalera.text_de("estat") or None

    @property
    def tancat(self) -> bool:
        return (self.capcalera.text_de("tancat") or "").strip() in VALORS_SI

    @property
    def escenes(self) -> list[Escena]:
        return self.estructura.escenes

    @property
    def preambul(self) -> str:
        return self.document.cos[: self.estructura.preambul_fi]

    def text_escena(self, escena: Escena) -> str:
        return escena.text(self.document.cos)

    def paraules_escena(self, escena: Escena) -> int:
        return compta(self.text_escena(escena))

    def recompte(self) -> tuple[int, list[int]]:
        """El total i el de cada escena, calculats una sola vegada per a cada text."""
        cau = self._analisi()
        if "recompte" not in cau:
            escenes = [self.paraules_escena(e) for e in self.escenes]
            cau["recompte"] = (compta(self.preambul) + sum(escenes), escenes)
        total, escenes = cau["recompte"]
        return total, list(escenes)

    @property
    def paraules(self) -> int:
        """Preàmbul més escenes (§7), perquè coincideixi amb la suma de l'arbre."""
        return self.recompte()[0]

    def valor_escena(self, escena: Escena, camp: str) -> str | list[str] | None:
        """El camp de l'escena o, si no el diu, el del capítol (herència)."""
        propi = (escena.metadades or {}).get(camp)
        if camp == "personatges":
            if propi is not None:
                return [p.strip() for p in propi.split(",") if p.strip()]
            return self.capcalera.llista(camp)
        if propi is not None:
            return propi
        return self.capcalera.text_de(camp)

    def desa(self, permet_tancat: bool = False, sobreescriu: bool = False) -> None:
        if self.modificat and self.tancat and not permet_tancat:
            raise CapitolTancat(self.relatiu)
        super().desa(sobreescriu=sobreescriu)


class CopiaEnConflicte(Element):
    """Una còpia que ha deixat una eina de sincronització (P11).

    No és ni capítol ni fitxa: no compta, no s'enllaça i no s'escriu. Es pot
    llegir per comparar-la amb l'original i, quan ja s'ha fusionat, retirar.
    """

    nomes_lectura = True

    @property
    def nom_original(self) -> str:
        return sincronitzacio.original_de(self.cami.name) or self.cami.name

    @property
    def relatiu_original(self) -> str:
        return PurePosixPath(self.relatiu).with_name(self.nom_original).as_posix()

    def desa(self, sobreescriu: bool = False) -> None:
        if self.modificat:
            raise PermissionError(_("{}: és una còpia en conflicte i no s'hi escriu").format(self.relatiu))


class Fitxa(Element):
    @property
    def tipus(self) -> str | None:
        return self.capcalera.text_de("tipus") or None


@dataclass(frozen=True)
class DiaDiari:
    data: str
    inici: int
    final: int

    @property
    def paraules(self) -> int:
        return self.final - self.inici


@dataclass(frozen=True)
class ErrorLectura:
    relatiu: str
    missatge: str


def _es_adjunt_no_md(enllac: Enllac) -> bool:
    sufix = Path(enllac.desti).suffix.casefold()
    return enllac.adjunt and sufix not in ("", ".md")


def _fitxers_md(carpeta: Path) -> list[Path]:
    """Els `.md` del primer nivell, sense punt ni enllaços simbòlics, en ordre natural."""
    if not carpeta.is_dir():
        return []
    trobats = [
        p
        for p in carpeta.iterdir()
        if not p.name.startswith(".")
        and not p.is_symlink()
        and p.is_file()
        and p.suffix.casefold() == ".md"
    ]
    return sorted(trobats, key=lambda p: ordre_natural(p.name))


class Projecte:
    def __init__(self, arrel: Path):
        self.arrel = arrel
        self.errors: list[ErrorLectura] = []
        self.conflictes: list[CopiaEnConflicte] = []
        # P4: si un reordenament es va quedar a mitges, primer s'acaba.
        try:
            for problema in reanomena.completa(arrel):
                self.errors.append(ErrorLectura(reanomena.REGISTRE.as_posix(), problema))
        except (OSError, ValueError) as e:
            self.errors.append(ErrorLectura(reanomena.REGISTRE.as_posix(), str(e)))
        self.dades = Element.llegeix(arrel / FITXER_PROJECTE, arrel, "")
        self._llegeix_conflictes(arrel, "")
        self.capitols: list[Capitol] = self._llegeix_grup(MANUSCRIT, Capitol)
        self.grups: dict[str, list[Fitxa]] = {}
        for carpeta in sorted(arrel.iterdir(), key=lambda p: clau_de_grup(p.name)):
            if (
                carpeta.name.startswith(".")
                or carpeta.is_symlink()
                or not carpeta.is_dir()
                or carpeta.name in (MANUSCRIT, PLANTILLES)
            ):
                continue
            self.grups[carpeta.name] = self._llegeix_grup(carpeta.name, Fitxa)
        self._index: dict[str, list[tuple[int, int, Element]]] | None = None

    @classmethod
    def obre(cls, arrel: str | Path) -> "Projecte":
        arrel = Path(arrel)
        if not (arrel / FITXER_PROJECTE).is_file():
            raise NoEsProjecte(str(arrel))
        return cls(arrel)

    def _llegeix_grup(self, nom: str, classe):
        elements = []
        for cami in _fitxers_md(self.arrel / nom):
            if sincronitzacio.es_copia_en_conflicte(cami.name):
                self._llegeix(cami, nom, CopiaEnConflicte, self.conflictes)
            else:
                self._llegeix(cami, nom, classe, elements)
        return elements

    def _llegeix_conflictes(self, carpeta: Path, grup: str) -> None:
        """A l'arrel només interessen les còpies de `projecte.md`."""
        for cami in _fitxers_md(carpeta):
            if sincronitzacio.original_de(cami.name) == FITXER_PROJECTE:
                self._llegeix(cami, grup, CopiaEnConflicte, self.conflictes)

    def _llegeix(self, cami: Path, grup: str, classe, llista: list) -> None:
        try:
            llista.append(classe.llegeix(cami, self.arrel, grup))
        except (OSError, UnicodeDecodeError) as e:
            self.errors.append(ErrorLectura(cami.relative_to(self.arrel).as_posix(), str(e)))

    def amb_marques_de_git(self) -> list[Element]:
        """Els elements amb un conflicte de git a mig resoldre dins del text."""
        return [e for e in [self.dades, *self.elements()] if sincronitzacio.te_marques_de_git(e.document.text())]

    def retira_conflicte(self, copia: CopiaEnConflicte) -> Path:
        """Mou la còpia a la paperera (P4) i la treu del projecte."""
        desti = paperera.retira(self.arrel, copia.relatiu)
        self.conflictes.remove(copia)
        return desti

    # -- dades del projecte

    @property
    def capcalera(self) -> Capcalera:
        return self.dades.capcalera

    @property
    def titol(self) -> str:
        return self.capcalera.text_de("titol") or self.arrel.name

    @property
    def subtitol(self) -> str | None:
        return self.capcalera.text_de("subtitol") or None

    @property
    def sinopsi(self) -> str | None:
        return self.capcalera.text_de("sinopsi") or None

    @property
    def autor(self) -> str | None:
        return self.capcalera.text_de("autor")

    @property
    def idioma(self) -> str | None:
        return self.capcalera.text_de("idioma")

    @property
    def objectiu(self) -> int | None:
        try:
            return int(self.capcalera.text_de("objectiu") or "")
        except ValueError:
            return None

    @property
    def data_limit(self) -> str | None:
        return self.capcalera.text_de("data-limit")

    @property
    def estats(self) -> list[str]:
        return self.capcalera.llista("estats")

    @property
    def estats_per_triar(self) -> list[str]:
        """Els estats que pot tenir un document: els de la llista o, sense `estats:`, els de Fàbula."""
        return self.estats or list(ESTATS_DE_FABRICA)

    def estat_conegut(self, estat: str | None) -> bool:
        return estat is None or estat in self.estats_per_triar

    @property
    def paraules(self) -> int:
        return sum(c.paraules for c in self.capitols)

    @property
    def fitxes(self) -> list[Fitxa]:
        return [f for grup in self.grups.values() for f in grup]

    def elements(self) -> list[Element]:
        return [*self.capitols, *self.fitxes]

    def ids(self) -> set[str]:
        return {e.id for e in self.elements() if e.id}

    def nou_id(self) -> str:
        return nou_id(self.ids())

    # -- diari

    @property
    def diari(self) -> list[DiaDiari]:
        cami = self.arrel / DIARI
        if not cami.is_file():
            return []
        dies = []
        for linia in fitxer.llegeix(cami).text.splitlines():
            m = _RE_DIARI.match(linia)
            if m:
                dies.append(DiaDiari(m.group(1), int(m.group(2)), int(m.group(3))))
        return dies

    def inici_del_dia(self, data: str, si_no_n_hi_ha: int) -> int:
        """El total amb què comença `data`: el de la seva línia, el final del darrer dia
        anterior o, si el diari és buit, `si_no_n_hi_ha` (el total en obrir el projecte)."""
        anteriors = [d for d in self.diari if d.data <= data]
        if not anteriors:
            return si_no_n_hi_ha
        darrer = anteriors[-1]
        return darrer.inici if darrer.data == data else darrer.final

    def apunta_diari(self, data: str, si_no_n_hi_ha: int) -> bool:
        """Apunta el total d'avui a `.fabula/diari.csv`, com Fàbula (§9). Torna si s'hi ha escrit.

        Si la darrera línia és d'avui, només se'n canvia el final; si no, s'afegeix
        una línia amb l'inici del dia. Un dia sense feina no s'hi apunta. La resta del
        fitxer no es toca (P3). Si el fitxer canvia mentre tant, es torna a llegir i es
        prova un altre cop; si una línia és d'un dia posterior, no s'hi escriu res.
        """
        total = self.paraules
        cami = self.arrel / DIARI
        for _intent in range(3):
            llegit = fitxer.llegeix(cami) if cami.is_file() else None
            text = llegit.text if llegit else ""
            salt = llegit.salt if llegit else "\n"
            linies = text.splitlines(keepends=True)
            darrera = next(
                ((i, m) for i in reversed(range(len(linies))) if (m := _RE_DIARI.match(linies[i]))), None
            )
            if darrera and darrera[1].group(1) > data:
                return False  # el rellotge d'una altra màquina va endavant: no s'endevina res
            if darrera and darrera[1].group(1) == data:
                i, m = darrera
                if int(m.group(3)) == total:
                    return False
                final_linia = linies[i][len(linies[i].rstrip("\r\n")):]
                linies[i] = f"{m.group(1)},{m.group(2)},{total}{final_linia}"
            else:
                inici = int(darrera[1].group(3)) if darrera else si_no_n_hi_ha
                if inici == total:
                    return False
                if linies and not linies[-1].endswith(("\n", "\r")):
                    linies[-1] += salt
                linies.append(f"{data},{inici},{total}{salt}")
            if not cami.parent.is_dir():
                cami.parent.mkdir()
            try:
                fitxer.desa(cami, "".join(linies), empremta=llegit.empremta if llegit else None,
                            bom=llegit.bom if llegit else False)
                return True
            except fitxer.ConflicteExtern:
                continue  # Fàbula o la sincronització hi ha escrit: es torna a llegir
        return False

    # -- enllaços

    def _construeix_index(self) -> dict[str, list[tuple[int, int, Element]]]:
        index: dict[str, list[tuple[int, int, Element]]] = {}
        for ordre, e in enumerate(self.elements()):
            claus = [(0, e.cami.stem), (1, e.titol)] + [(2, a) for a in e.alies]
            for prioritat, clau in claus:
                index.setdefault(normalitza(clau), []).append((prioritat, ordre, e))
        for llista in index.values():
            llista.sort(key=lambda t: (t[0], t[1]))
        return index

    def _candidats(self, desti: str) -> list[Element]:
        if self._index is None:
            self._index = self._construeix_index()
        nom = desti.strip().rsplit("/", 1)[-1]
        if nom.casefold().endswith(".md"):
            nom = nom[:-3]
        vistos, sortida = set(), []
        for _, _, e in self._index.get(normalitza(nom), []):
            if id(e) not in vistos:
                vistos.add(id(e))
                sortida.append(e)
        return sortida

    def resol(self, desti: str) -> Element | None:
        candidats = self._candidats(desti)
        return candidats[0] if candidats else None

    def ambigu(self, desti: str) -> list[Element]:
        """Tots els elements que responen a un destí, si n'hi ha més d'un."""
        candidats = self._candidats(desti)
        return candidats if len(candidats) > 1 else []

    def enllacos_trencats(self) -> list[tuple[Element, Enllac]]:
        trencats = []
        for e in self.elements():
            for enllac in e.enllacos:
                if not enllac.desti or _es_adjunt_no_md(enllac):
                    continue  # els adjunts (imatges, PDF…) encara no es modelen
                if self.resol(enllac.desti) is None:
                    trencats.append((e, enllac))
        return trencats

    def invalida_index(self) -> None:
        """Cal cridar-ho després de canviar títols, àlies o fitxers."""
        self._index = None
