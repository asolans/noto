"""Compilació del manuscrit en un sol text (`01 - Format.md`, §13).

El resultat és Markdown de pandoc: els capítols en ordre, sense capçalera
YAML, sense metadades d'escena, sense comentaris ni notes `%% %%`, amb els
enllaços convertits en text i les marques de revisió acceptades. Els `TODO` i
els `[?]` es conserven i se n'avisa. A partir d'aquí, pandoc en fa qualsevol
altre format (`exporta`).

No es toca cap fitxer del projecte (P3).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Callable

from ..i18n import _
from . import etiquetes as et
from . import fitxer, recompte
from .document import Document
from .enllacos import Enllac, troba as troba_enllacos
from .marques import BLOC_CODI, CODI, COMENTARI, NOTA, zones as calcula_zones
from .projecte import Capitol, Element, Projecte

# Com es veuen les escenes al text compilat.
ESCENES_SEPARADOR = "separador"  # una ratlla (`* * *`) entre escenes
ESCENES_TITOLS = "titols"  # el títol de l'escena, com a `##`
ESCENES_RES = "res"  # res: el text continua

# Què és un paràgraf.
PARAGRAFS_LINIA = "linia"  # cada línia, com es veu a l'editor (§4 bis)
PARAGRAFS_MARKDOWN = "markdown"  # una línia buida, com a Markdown estricte
PARAGRAFS_AUTO = "auto"  # markdown si el capítol talla els paràgrafs en línies

SEPARADOR = "* * *"

# L'aspecte del PDF del manuscrit amb Typst (§13): un llibre de cada mida, o el manuscrit per
# enviar a una editorial o a un concurs. Exportar un sol document fa servir l'estil senzill.
PDF_LLIBRE_15X23 = "llibre-15x23"
PDF_LLIBRE_14X21 = "llibre-14x21"
PDF_LLIBRE_A5 = "llibre-a5"
PDF_ENVIAR = "enviar"
PDFS = (PDF_LLIBRE_15X23, PDF_LLIBRE_14X21, PDF_LLIBRE_A5, PDF_ENVIAR)
_PLANTILLES_TYPST = Path(__file__).resolve().parent.parent / "dades" / "typst"

# L'EPUB (§13): el full d'estil de llibre, sempre; la coberta, només el manuscrit: la imatge
# del projecte (`COBERTES`, a l'arrel) o, si no n'hi ha, la tipogràfica, feta amb Typst.
ESTIL_EPUB = Path(__file__).resolve().parent.parent / "dades" / "epub" / "llibre.css"
COBERTES = ("coberta.jpg", "coberta.jpeg", "coberta.png")
# Les imatges que pandoc posa de coberta tal com són; les altres, la interfície les fa PNG.
FORMATS_COBERTA = (".jpg", ".jpeg", ".png", ".gif")

# El salt de pàgina entre capítols: un bloc de text cru per a cada escriptor de pandoc (els
# altres el deixen córrer). L'ODT necessita l'estil `Pagebreak`, que `exporta` afegeix a la
# plantilla de referència.
SALT_DE_PAGINA = "\n\n".join([
    "```{=openxml}\n<w:p><w:r><w:br w:type=\"page\"/></w:r></w:p>\n```",
    "```{=opendocument}\n<text:p text:style-name=\"Pagebreak\"/>\n```",
    "```{=latex}\n\\newpage\n```",
    "```{=typst}\n#pagebreak()\n```",
    "```{=html}\n<div style=\"break-before: page; page-break-before: always;\"></div>\n```",
])
_ESTIL_SALT_ODT = (
    '<style:style style:name="Pagebreak" style:family="paragraph" style:parent-style-name="Standard">'
    '<style:paragraph-properties fo:break-after="page"/></style:style>'
)

# Formats de sortida, per l'extensió. `md` no necessita pandoc.
FORMATS = {
    "md": "Markdown",
    "docx": "Word",
    "odt": "OpenDocument",
    "epub": "EPUB",
    "html": "HTML",
    "pdf": "PDF",
}

# Una marca no passa d'un paràgraf a un altre (annex A): `.` sense línia buida.
_DINS = r"(?:(?!\n[ \t]*\r?\n).)*?"
_RE_CRITIC = re.compile(
    r"\{\+\+(?P<afegit>" + _DINS + r")\+\+\}"
    r"|\{--(?P<tret>" + _DINS + r")--\}"
    r"|\{~~(?P<vell>" + _DINS + r")~>(?P<nou>" + _DINS + r")~~\}"
    r"|\{>>(?P<comentari>" + _DINS + r")<<\}"
    r"|\{==(?P<ressalt>" + _DINS + r")==\}",
    re.S,
)
_RE_TODO = re.compile(r"\bTODO\b")
_RE_DUBTE = re.compile(r"\[\?\]")
_RE_LLISTA = re.compile(r"^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]+")
_RE_TAULA = re.compile(r"^[ \t]*\|")
_RE_CITA = re.compile(r"^[ \t]{0,3}>")
_RE_MARCA_NOTA = re.compile(r"\[\^([^\]\s]+)\]")
_RE_DEFINICIO_NOTA = re.compile(r"^\[\^[^\]\s]+\]:")
_RE_TITOL = re.compile(r"^[ \t]{0,3}#{1,6}(?:[ \t]|$)")
_RE_SAGNAT = re.compile(r"^(?: {4}|\t)")
# Un marcador per al codi, que no conté cap caràcter de marca.
_MARCADOR = "\x00{}\x00"
_RE_MARCADOR = re.compile("\x00(\\d+)\x00")
_FINAL_DE_FRASE = set(".!?…:;»”\"')]—-*_")
_ESCENA = "\x01"  # la línia d'una escena, fins que se sap si cal separador


@dataclass
class Opcions:
    escenes: str = ESCENES_SEPARADOR
    paragrafs: str = PARAGRAFS_AUTO
    titols_capitol: bool = True  # cada capítol comença amb `# títol`
    salt_de_pagina: bool = False  # cada capítol (menys el primer) comença en una pàgina nova
    conserva_marques: bool = False  # les marques de revisió, tal com són (per revisar)
    conserva_notes: bool = False  # les notes `%% %%`, tal com són (per revisar)
    etiquetes: str = et.SIGNE  # les `#etiquetes` del text: sense el `#`, tal com són o fora (§30)
    pdf: str = PDF_LLIBRE_15X23  # l'aspecte del PDF del manuscrit amb Typst (`PDFS`)


# ------------------------------------------------------------ perfils (§13)

def perfil_a_dict(format_: str, opcions: Opcions) -> dict:
    """Un perfil, com es desa (JSON a `noto.ini`)."""
    return {"format": format_, **{f.name: getattr(opcions, f.name) for f in fields(Opcions)}}


def perfil_de_dict(dades, te_pandoc: bool = True) -> tuple[str, Opcions]:
    """(format, opcions) d'un perfil desat. El que no hi és o no s'entén, el valor per defecte;
    un format desconegut, o que necessita pandoc sense pandoc, Markdown."""
    dades = dades if isinstance(dades, dict) else {}
    defecte = Opcions()
    valors = {}
    valids = {"escenes": (ESCENES_SEPARADOR, ESCENES_TITOLS, ESCENES_RES),
              "paragrafs": (PARAGRAFS_AUTO, PARAGRAFS_LINIA, PARAGRAFS_MARKDOWN),
              "etiquetes": et.MODES,
              "pdf": PDFS}
    for f in fields(Opcions):
        v = dades.get(f.name, getattr(defecte, f.name))
        if f.name in valids:
            v = v if v in valids[f.name] else getattr(defecte, f.name)
        else:
            v = v if isinstance(v, bool) else getattr(defecte, f.name)
        valors[f.name] = v
    format_ = dades.get("format", "md")
    if format_ not in FORMATS or (format_ != "md" and not te_pandoc):
        format_ = "md"
    return format_, Opcions(**valors)


def llegeix_perfils(text: str | None) -> dict[str, dict]:
    """Els perfils desats (`{nom: dades}`), en ordre alfabètic; si no s'entén, cap."""
    try:
        dades = json.loads(text) if text else {}
    except (TypeError, ValueError):
        return {}
    if not isinstance(dades, dict):
        return {}
    return {k: v for k, v in sorted(dades.items(), key=lambda kv: kv[0].casefold())
            if isinstance(k, str) and k.strip() and isinstance(v, dict)}


def escriu_perfils(perfils: dict[str, dict]) -> str:
    return json.dumps(perfils, ensure_ascii=False, sort_keys=True)


@dataclass
class Avis:
    relatiu: str
    linia: int  # 1 = primera línia del cos
    tipus: str  # "todo", "dubte", "adjunt"
    text: str


@dataclass
class Resultat:
    text: str
    capitols: int
    avisos: list[Avis] = field(default_factory=list)
    salts_de_pagina: bool = False  # el text porta `SALT_DE_PAGINA` (per a l'ODT, cal l'estil)
    marques: bool = False  # porta marques de revisió: pandoc no les ha de llegir com a ratllat
    pdf: str | None = None  # l'aspecte del PDF amb Typst (`PDFS`): només el manuscrit; None, el senzill
    paraules: int = 0  # les del manuscrit, per a la pàgina del títol del manuscrit per enviar
    projecte: Projecte | None = None  # el manuscrit: per a la coberta i l'identificador de l'EPUB
    coberta: Path | None = None  # la imatge triada per a la coberta de l'EPUB (té prioritat)

    def compte(self, tipus: str) -> int:
        return sum(1 for a in self.avisos if a.tipus == tipus)


def compila(projecte: Projecte, opcions: Opcions | None = None,
            capitols: list[Capitol] | None = None) -> Resultat:
    """El manuscrit compilat (o només els `capitols` donats, en el seu ordre)."""
    opcions = opcions or Opcions()
    capitols = projecte.capitols if capitols is None else capitols
    avisos: list[Avis] = []
    trossos = [_capcalera_pandoc(projecte)]
    notes = [0]  # les notes al peu, numerades per a tot el llibre
    salts = False
    paraules = 0
    for c in capitols:
        cos = compila_capitol(c, opcions, avisos, notes)
        if cos:
            if opcions.salt_de_pagina and len(trossos) > 1:
                trossos.append(SALT_DE_PAGINA)
                salts = True
            trossos.append(cos)
            paraules += recompte.compta(cos)
    return Resultat("\n\n".join(trossos) + "\n", len(capitols), avisos, salts, opcions.conserva_marques,
                    pdf=opcions.pdf, paraules=paraules, projecte=projecte)


def tria_capitols(capitols: list[Capitol], especificacio: str) -> list[Capitol]:
    """Els capítols que diu `especificacio` (`noto compila --capitols`): posicions des d'1 i
    intervals separats per comes («1-3,5,8-»), en l'ordre del manuscrit i sense repetir-ne cap.
    `ValueError` si no s'entén o no en tria cap."""
    n = len(capitols)
    triats: set[int] = set()
    for tros in especificacio.split(","):
        tros = tros.strip()
        if not tros:
            continue
        inici, guio, fi = tros.partition("-")
        try:
            a = int(inici) if inici.strip() else 1
            b = (int(fi) if fi.strip() else n) if guio else a
        except ValueError:
            raise ValueError(_("no s'entén «{}»").format(tros)) from None
        if a < 1 or b > n or a > b:
            raise ValueError(_("«{}» no és entre 1 i {}").format(tros, n))
        triats.update(range(a - 1, b))
    if not triats:
        raise ValueError(_("no s'ha triat cap capítol"))
    return [capitols[i] for i in sorted(triats)]


def compila_capitol(capitol: Capitol, opcions: Opcions | None = None,
                    avisos: list[Avis] | None = None, notes: list[int] | None = None,
                    adjunt: Callable[[Enllac], str | None] | None = None) -> str:
    """Un capítol compilat. Amb `notes` (el nombre de notes al peu dels capítols
    anteriors), les notes es tornen a numerar a partir d'aquí: cada capítol té les
    seves `[^1]`, i pandoc només en faria servir una. Un adjunt `![[…]]` es treu i se
    n'avisa, si `adjunt` (la vista de lectura, §24) no en dona el text que hi va."""
    opcions = opcions or Opcions()
    avisos = avisos if avisos is not None else []
    cos = capitol.document.cos
    estructura = capitol.estructura
    zones = capitol._zones()

    # 1. Canvis sobre el cos original, per posicions: (inici, fi, nou text).
    canvis: list[tuple[int, int, str]] = []
    codi: list[str] = []
    if estructura.titol_lloc is not None:
        ini = cos.rfind("\n", 0, estructura.titol_lloc[0]) + 1
        canvis.append((ini, _fi_de_linia(cos, ini), ""))
    for e in estructura.escenes:
        fi = e.meta_fi if e.meta_fi is not None else _fi_de_linia(cos, e.inici)
        canvis.append((e.inici, fi, _ESCENA + _sense_enllacos(e.titol) + "\n"))
    for z in zones:
        if z.tipus == COMENTARI or (z.tipus == NOTA and not opcions.conserva_notes):
            canvis.append(_linia_sencera(cos, z.inici, z.fi, ""))
        elif z.tipus in (CODI, BLOC_CODI):
            tros = cos[z.inici : z.fi]
            codi.append(tros)
            salt = "\n" if tros.endswith("\n") else ""  # un bloc acaba amb el salt de línia
            canvis.append((z.inici, z.fi, _MARCADOR.format(len(codi) - 1) + salt))
    for l in capitol.enllacos:
        if l.adjunt and adjunt is not None and (propi := adjunt(l)) is not None:
            canvis.append((l.inici, l.fi, propi))
        elif l.adjunt:
            avisos.append(Avis(capitol.relatiu, _num_linia(cos, l.inici), "adjunt", cos[l.inici : l.fi]))
            canvis.append((l.inici, l.fi, ""))
        else:
            canvis.append((l.inici, l.fi, l.visible))
    canvis += et.canvis(cos, opcions.etiquetes, zones)
    text = _aplica(cos, canvis)

    # 2. Revisió acceptada (el codi ja no hi és), si no s'ha de conservar.
    if not opcions.conserva_marques:
        text = _RE_CRITIC.sub(_accepta, text)
    if notes is not None:
        text = _numera_notes(text, notes)

    # 3. Paràgrafs, escenes i línies buides.
    text = text.replace("\r\n", "\n")
    linies = text.split("\n")
    paragrafs = opcions.paragrafs
    if paragrafs == PARAGRAFS_AUTO:
        paragrafs = PARAGRAFS_MARKDOWN if linies_tallades(linies) else PARAGRAFS_LINIA
    if paragrafs == PARAGRAFS_LINIA:
        linies = _cada_linia_un_paragraf(linies)
    text = _escenes("\n".join(linies), opcions.escenes)
    text = re.sub(r"(?<=\S) {2,}(?=\S)", " ", text)  # el lloc d'una marca o d'un comentari tret
    text = re.sub(r"^[ \t]+$|(?<=\S) $", "", text, flags=re.M)  # dos espais al final són un salt
    text = re.sub(r"\n{3,}", "\n\n", text).strip("\n")
    text = _RE_MARCADOR.sub(lambda m: codi[int(m.group(1))].replace("\r\n", "\n").rstrip("\n"), text)

    if opcions.titols_capitol:
        text = f"# {capitol.titol}\n\n{text}" if text else f"# {capitol.titol}"

    # 4. El que s'ha de revisar abans de publicar (al text original, per la línia).
    for patro, tipus in ((_RE_TODO, "todo"), (_RE_DUBTE, "dubte")):
        for m in patro.finditer(cos):
            z = zones.a(m.start())
            if z is None or z.tipus not in (COMENTARI, NOTA):
                avisos.append(Avis(capitol.relatiu, _num_linia(cos, m.start()), tipus, _linia_de(cos, m.start())))
    return text


def compila_document(element: Element, opcions: Opcions | None = None,
                     projecte: Projecte | None = None) -> Resultat:
    """Un sol document (Exporta el document, §13): un capítol, com a la compilació; una fitxa
    o una nota del vault, amb `compila_nota`. El títol del document va a les metadades de
    pandoc (`title`), amb l'autor i l'idioma del projecte, i no com a `#` al text."""
    opcions = opcions or Opcions()
    avisos: list[Avis] = []
    if isinstance(element, Capitol):
        sense_titol = replace(opcions, titols_capitol=False, salt_de_pagina=False)
        cos = compila_capitol(element, sense_titol, avisos, notes=[0])
    else:
        cos = compila_nota(element, element.document.text(), titol=False,
                           marques=opcions.conserva_marques, notes=opcions.conserva_notes,
                           etiquetes=opcions.etiquetes)
    camps = [("title", element.titol)]
    if projecte is not None and projecte.autor:
        camps.append(("author", projecte.autor))
    if projecte is not None and projecte.idioma:
        camps.append(("lang", projecte.idioma))
    capcalera = "---\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in camps) + "\n---"
    return Resultat(capcalera + "\n\n" + cos + "\n", 1 if isinstance(element, Capitol) else 0, avisos,
                    marques=opcions.conserva_marques)


_RE_TITOL_1 = re.compile(r"^[ \t]{0,3}#[ \t]")


def _imatge(desti: str) -> str:
    """Un adjunt `![[…]]` d'una nota, com a text: `(imatge: nom)` (com en portar, §22)."""
    return f"(imatge: {Path(desti.replace(chr(92), '/')).name or desti})"


def compila_nota(element: Element, text: str, titol: bool = True,
                 enllac: Callable[[Enllac], str] | None = None, marques: bool = False,
                 notes: bool = False, adjunt: Callable[[Enllac], str | None] | None = None,
                 etiquetes: str = et.CONSERVA) -> str:
    """Una fitxa, una nota del vault o `projecte.md` (el contingut `text`) amb la neteja d'un
    capítol, sense escenes: sense capçalera YAML, comentaris ni notes `%% %%`, les marques de
    revisió acceptades, els adjunts com a `(imatge: nom)` i els paràgrafs de manera
    automàtica. Els enllaços, el text que es veu o el que torni `enllac`. Amb `titol`, el
    títol del document va a dalt com a `#` si el cos no comença amb una capçalera `#`. Amb
    `marques` i `notes`, les marques de revisió i les notes `%% %%` es conserven (§13).
    `etiquetes`: què es fa amb les `#etiquetes` (`etiquetes.CONSERVA`, `SIGNE` o `TREU`)."""
    cos = Document.de_text(text).cos.replace("\r\n", "\n")
    zones = calcula_zones(cos)
    canvis: list[tuple[int, int, str]] = []
    codi: list[str] = []
    for z in zones:
        if z.tipus == COMENTARI or (z.tipus == NOTA and not notes):
            canvis.append(_linia_sencera(cos, z.inici, z.fi, ""))
        elif z.tipus in (CODI, BLOC_CODI):
            tros = cos[z.inici : z.fi]
            codi.append(tros)
            salt = "\n" if tros.endswith("\n") else ""
            canvis.append((z.inici, z.fi, _MARCADOR.format(len(codi) - 1) + salt))
    for l in troba_enllacos(cos, zones):
        if l.adjunt:
            propi = adjunt(l) if adjunt is not None else None
            canvis.append((l.inici, l.fi, propi if propi is not None else _imatge(l.desti)))
        else:
            canvis.append((l.inici, l.fi, enllac(l) if enllac is not None else l.visible))
    canvis += et.canvis(cos, etiquetes, zones)
    nou = _aplica(cos, canvis)
    if not marques:
        nou = _RE_CRITIC.sub(_accepta, nou)
    linies = nou.split("\n")
    if not linies_tallades(linies):
        linies = _cada_linia_un_paragraf(linies)
    nou = "\n".join(linies)
    nou = re.sub(r"(?<=\S) {2,}(?=\S)", " ", nou)
    nou = re.sub(r"^[ \t]+$|(?<=\S) $", "", nou, flags=re.M)
    nou = re.sub(r"\n{3,}", "\n\n", nou).strip("\n")
    nou = _RE_MARCADOR.sub(lambda m: codi[int(m.group(1))].rstrip("\n"), nou)
    if titol:
        primera = next((l for l in nou.split("\n") if l.strip()), "")
        if not _RE_TITOL_1.match(primera):
            t = re.sub(r"([\\\[\]*_`<>])", r"\\\1", element.titol)
            nou = f"# {t}\n\n{nou}" if nou else f"# {t}"
    return nou


def _numera_notes(text: str, notes: list[int]) -> str:
    propies: dict[str, str] = {}

    def nova(m: re.Match) -> str:
        if m.group(1) not in propies:
            notes[0] += 1
            propies[m.group(1)] = str(notes[0])
        return f"[^{propies[m.group(1)]}]"

    return _RE_MARCA_NOTA.sub(nova, text)


def _capcalera_pandoc(projecte: Projecte) -> str:
    """El bloc de metadades de pandoc; `json.dumps` dona cadenes YAML vàlides."""
    camps = [("title", projecte.titol)]
    if projecte.subtitol:
        camps.append(("subtitle", projecte.subtitol))
    if projecte.autor:
        camps.append(("author", projecte.autor))
    if projecte.idioma:
        camps.append(("lang", projecte.idioma))
    linies = [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in camps]
    return "---\n" + "\n".join(linies) + "\n---"


def _sense_enllacos(text: str) -> str:
    return _aplica(text, [(l.inici, l.fi, "" if l.adjunt else l.visible) for l in troba_enllacos(text)])


def _accepta(m: re.Match) -> str:
    if m.group("afegit") is not None:
        return m.group("afegit")
    if m.group("nou") is not None:
        return m.group("nou")
    if m.group("ressalt") is not None:
        return m.group("ressalt")
    return ""  # el que es treu i els comentaris


def _aplica(text: str, canvis: list[tuple[int, int, str]]) -> str:
    """Aplica els canvis per ordre; si un se'n solapa amb un d'anterior, es descarta."""
    sortida, pos = [], 0
    for inici, fi, nou in sorted(canvis, key=lambda c: (c[0], -c[1])):
        if inici < pos:
            continue
        sortida.append(text[pos:inici])
        sortida.append(nou)
        pos = fi
    sortida.append(text[pos:])
    return "".join(sortida)


def _fi_de_linia(text: str, pos: int) -> int:
    i = text.find("\n", pos)
    return len(text) if i < 0 else i + 1


def _linia_sencera(text: str, inici: int, fi: int, nou: str) -> tuple[int, int, str]:
    """Si el tros ocupa tota la línia (només amb espais al voltant), la treu sencera."""
    ini_linia = text.rfind("\n", 0, inici) + 1
    fi_linia = _fi_de_linia(text, fi) if not text[fi - 1 : fi] == "\n" else fi
    abans = text[ini_linia:inici]
    despres = text[fi:fi_linia]
    if not abans.strip() and not despres.strip():
        return ini_linia, fi_linia, nou
    return inici, fi, nou


def _num_linia(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _linia_de(text: str, pos: int) -> str:
    return text[text.rfind("\n", 0, pos) + 1 : _fi_de_linia(text, pos)].strip()


def _junts(anterior: str, actual: str) -> bool:
    """Dues línies seguides que han d'anar juntes encara que cada línia sigui un paràgraf."""
    if _RE_TAULA.match(anterior) and _RE_TAULA.match(actual):
        return True
    if _RE_LLISTA.match(actual) and (_RE_LLISTA.match(anterior) or anterior.startswith((" ", "\t"))):
        return True
    if actual.startswith((" ", "\t")) and (_RE_LLISTA.match(anterior) or anterior.startswith((" ", "\t"))):
        return True  # continuació d'un element de llista o text sagnat
    return False


def _es_prosa(linia: str) -> bool:
    return bool(linia.strip()) and not linia.startswith(_ESCENA) and not _RE_TITOL.match(linia) \
        and not _RE_MARCADOR.fullmatch(linia.strip())


def linies_tallades(linies: list[str]) -> bool:
    """Si el text talla els paràgrafs en diverses línies (Markdown estricte).

    Una línia que no acaba amb un signe de final de frase i és seguida d'una
    que comença amb minúscula és un paràgraf tallat. Si ho són almenys la
    meitat de les parelles de línies de prosa seguides, el text és d'aquest
    estil; si no, és l'estil de Noto, una línia per paràgraf (§4 bis).
    """
    parelles = tallades = 0
    for anterior, l in zip(linies, linies[1:]):
        if not (_es_prosa(anterior) and _es_prosa(l)) or _junts(anterior, l) \
                or _RE_CITA.match(anterior) or _RE_DEFINICIO_NOTA.match(l):
            continue
        parelles += 1
        final = anterior.rstrip()[-1]
        if final not in _FINAL_DE_FRASE and l.lstrip()[0].islower():
            tallades += 1
    return parelles > 0 and 2 * tallades >= parelles


def _cada_linia_un_paragraf(linies: list[str]) -> list[str]:
    """Una línia buida entre dues línies de text seguides (§4 bis)."""
    sortida: list[str] = []
    for l in linies:
        if sortida and sortida[-1].strip() and l.strip() and not _junts(sortida[-1], l):
            if _RE_CITA.match(sortida[-1]) and _RE_CITA.match(l):
                sortida.append(">")  # un paràgraf nou dins de la mateixa cita
            else:
                sortida.append("")
        sortida.append(l)
    return sortida


def _escenes(text: str, mode: str) -> str:
    """Converteix les línies d'escena segons el mode.

    La primera escena no porta separador si abans no hi ha text (el preàmbul
    és buit), i tampoc no se'n posen dos de seguits.
    """
    linies = text.split("\n")
    sortida: list[str] = []
    hi_ha_text = False
    for l in linies:
        if l.startswith(_ESCENA):
            titol = l[len(_ESCENA):]
            if mode == ESCENES_TITOLS:
                nou = f"## {titol}" if titol.strip() else ""
            elif mode == ESCENES_SEPARADOR and hi_ha_text:
                nou = SEPARADOR
            else:
                nou = ""
            sortida += ["", nou, ""] if nou else [""]
            hi_ha_text = False
            continue
        if l.strip():
            hi_ha_text = True
        sortida.append(l)
    return "\n".join(sortida)


# -- exportació


class ErrorExportacio(Exception):
    pass


def pandoc() -> str | None:
    """El camí de pandoc, si n'hi ha.

    El paquet de Windows (PyInstaller) el porta a la carpeta `pandoc/` del
    costat de l'executable, i té prioritat sobre el del sistema: és la versió
    amb què s'ha provat. Si no, el del PATH (Linux, Flatpak, `.venv`).
    """
    if getattr(sys, "frozen", False):
        propi = Path(sys.executable).parent / "pandoc" / ("pandoc.exe" if os.name == "nt" else "pandoc")
        if propi.is_file():
            return str(propi)
    return shutil.which("pandoc")


# Els motors de PDF de pandoc, en l'ordre en què es proven. Typst va dins dels paquets
# (Flatpak, Windows i `.deb`: `typst()`); els altres, si l'usuari en té algun. Sense cap,
# el PDF el fa Qt (`exporta(..., pdf_de_html=…)`, `noto/ui/pdf.py`) a partir de l'HTML.
MOTORS_PDF = ("typst", "lualatex", "xelatex", "pdflatex", "tectonic", "weasyprint", "wkhtmltopdf")

# L'estil de les taules al PDF amb Typst (2026-12-22), fix: totes les vores amb una ratlla
# fina grisa, la capçalera amb fons gris i en negreta, el text a l'esquerra i sense
# justificar, una mica més petit; el títol de la taula, a sota. Va amb `--include-in-header`.
ESTIL_TAULES_TYPST = """#show table: set align(left)
#show table: set par(justify: false)
#show table: set text(size: 0.92em)
#set table(
  stroke: 0.5pt + luma(140),
  inset: (x: 5pt, y: 4pt),
  fill: (x, y) => if y == 0 { luma(232) },
)
#show table.cell.where(y: 0): set text(weight: "bold")
#show table.hline: none
#show figure.where(kind: table): set figure.caption(position: bottom)
"""

# L'HTML que pandoc dona quan el PDF el fa Qt: el títol i l'autor (de la capçalera de
# `_capcalera_pandoc`) i el text, sense els estils de pandoc, que Qt no entén.
_PLANTILLA_HTML_PDF = """<html lang="$lang$"><head><meta charset="utf-8"/><title>$pagetitle$</title></head><body>
$if(title)$<h1 class="title">$title$</h1>
$endif$$for(author)$<p class="author">$author$</p>
$endfor$$body$
</body></html>
"""


def _propi(nom: str) -> Path | None:
    """Un programa que va dins del paquet, a la carpeta `<nom>/` del costat de
    l'executable (Windows, PyInstaller) o del codi de Noto (`.deb`, `/usr/lib/noto/`)."""
    exe = nom + (".exe" if os.name == "nt" else "")
    carpetes = [Path(__file__).resolve().parents[2]]
    if getattr(sys, "frozen", False):
        carpetes.insert(0, Path(sys.executable).parent)
    for carpeta in carpetes:
        if (cami := carpeta / nom / exe).is_file():
            return cami
    return None


def typst() -> str | None:
    """El camí de Typst: el del paquet, si n'hi ha, i si no el del PATH (Flatpak)."""
    propi = _propi("typst")
    return str(propi) if propi else shutil.which("typst")


def motor_pdf(troba: Callable[[str], str | None] = shutil.which) -> str | None:
    """El primer motor de PDF de pandoc que hi ha (el camí, per a Typst), o None."""
    for motor in MOTORS_PDF:
        if motor == "typst" and troba is shutil.which:
            if cami := typst():
                return cami
        elif troba(motor):
            return motor
    return None


# A Windows, sense això s'obriria una finestra de consola mentre pandoc treballa.
_SENSE_FINESTRA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _referencia_odt(cami_pandoc: str, carpeta: Path) -> Path:
    """La plantilla ODT de pandoc amb l'estil `Pagebreak` (un paràgraf buit que salta de
    pàgina), que la de fàbrica no té: el que fa servir `SALT_DE_PAGINA`."""
    try:
        r = subprocess.run([cami_pandoc, "--print-default-data-file", "reference.odt"],
                           capture_output=True, timeout=60, creationflags=_SENSE_FINESTRA)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErrorExportacio(str(e)) from e
    if r.returncode != 0:
        raise ErrorExportacio(r.stderr.decode("utf-8", "replace").strip() or _("pandoc no dona la plantilla ODT"))
    original, desti = carpeta / "original.odt", carpeta / "referencia.odt"
    original.write_bytes(r.stdout)
    with zipfile.ZipFile(original) as zin, zipfile.ZipFile(desti, "w") as zout:
        for info in zin.infolist():  # `mimetype`, el primer i sense comprimir, com era
            dades = zin.read(info)
            if info.filename == "styles.xml":
                text = dades.decode("utf-8")
                if 'style:name="Pagebreak"' not in text:
                    text = text.replace("</office:styles>", _ESTIL_SALT_ODT + "</office:styles>", 1)
                dades = text.encode("utf-8")
            zout.writestr(info, dades)
    return desti


def exporta(resultat: Resultat, desti: str | Path, sobreescriu: bool = True,
            pdf_de_html: Callable[[str, Path], None] | None = None,
            motor: str | None | bool = True) -> Path:
    """Desa el text compilat a `desti`; el format és el de l'extensió.

    Si no és `.md`, el converteix pandoc. Les marques tipogràfiques ja són al
    text, i per això no es demana a pandoc que en faci (`-smart`).

    Un PDF el fa pandoc amb el `motor` de PDF (`True`, el que trobi `motor_pdf`). Si no
    n'hi ha cap, pandoc en fa HTML i `pdf_de_html(html, desti)` el desa com a PDF; sense
    aquesta funció, no es pot.
    """
    desti = Path(desti)
    format_ = desti.suffix.lower().lstrip(".")
    if format_ not in FORMATS:
        raise ErrorExportacio(_("format desconegut: .{}").format(format_))
    if format_ == "md":
        empremta = fitxer.empremta_actual(desti)
        if empremta is not None and not sobreescriu:
            raise ErrorExportacio(_("ja existeix: {}").format(desti))
        fitxer.desa(desti, resultat.text, empremta=empremta)
        return desti
    cami_pandoc = pandoc()
    if cami_pandoc is None:
        raise ErrorExportacio(_("cal pandoc per exportar en aquest format"))
    if desti.exists() and not sobreescriu:
        raise ErrorExportacio(_("ja existeix: {}").format(desti))
    entrada = "markdown-smart" + ("-strikeout-subscript" if resultat.marques else "")
    ordre = [cami_pandoc, "--from", entrada, "--standalone", "--output", str(desti)]
    if format_ == "pdf":
        motor = motor_pdf() if motor is True else motor
        if motor:
            ordre += ["--pdf-engine", motor]
        elif pdf_de_html is None:
            raise ErrorExportacio(_(
                "per fer un PDF cal un motor de PDF (LaTeX, typst, WeasyPrint…) i no n'hi ha cap; "
                "exporta en un altre format o instal·la'n un"))
        else:
            return _pdf_amb_html(cami_pandoc, entrada, resultat, desti, pdf_de_html)
    with tempfile.TemporaryDirectory(prefix="noto-") as temporal:
        if format_ == "odt" and resultat.salts_de_pagina:
            ordre += ["--reference-doc", str(_referencia_odt(cami_pandoc, Path(temporal)))]
        if format_ == "pdf" and Path(motor).stem == "typst":
            ordre += _opcions_typst(resultat, Path(temporal))
        if format_ == "epub":
            ordre += _opcions_epub(resultat, Path(temporal))
        try:
            r = subprocess.run(
                ordre, input=resultat.text.encode("utf-8"), capture_output=True, timeout=300,
                creationflags=_SENSE_FINESTRA,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise ErrorExportacio(str(e)) from e
    if r.returncode != 0:
        raise ErrorExportacio(r.stderr.decode("utf-8", "replace").strip() or _("pandoc ha acabat amb {}").format(r.returncode))
    return desti


def _opcions_typst(resultat: Resultat, temporal: Path) -> list[str]:
    """El que es passa a pandoc per a un PDF amb Typst: la plantilla del llibre o del manuscrit
    per enviar (`noto/dades/typst/`) si és el manuscrit; si no (un sol document), l'estil
    fix de les taules sobre la plantilla de pandoc."""
    if resultat.pdf == PDF_ENVIAR:
        return ["--template", str(_PLANTILLES_TYPST / "enviar.typst"),
                "--variable", f"paraules={_paraules_rodones(resultat.paraules)}"]
    if resultat.pdf in PDFS:
        return ["--template", str(_PLANTILLES_TYPST / "llibre.typst"),
                "--variable", "format-pagina=" + resultat.pdf.removeprefix("llibre-")]
    estil = temporal / "taules.typ"
    estil.write_text(ESTIL_TAULES_TYPST, encoding="utf-8", newline="\n")
    return ["--include-in-header", str(estil)]


def _opcions_epub(resultat: Resultat, temporal: Path) -> list[str]:
    """El que es passa a pandoc per a un EPUB: el full d'estil i l'índex només amb els capítols;
    el manuscrit, també la coberta i un identificador que no canvia d'una exportació a l'altra
    (els lectors hi reconeixen el mateix llibre i no perden on s'era)."""
    ordre = ["--css", str(ESTIL_EPUB), "--toc-depth", "1"]
    projecte = resultat.projecte
    if projecte is None:
        return ordre
    ordre += ["--metadata", "identifier=" + identificador_epub(projecte)]
    if coberta := coberta_epub(projecte, temporal, resultat.coberta):
        ordre += ["--epub-cover-image", str(coberta)]
    return ordre


def identificador_epub(projecte: Projecte) -> str:
    """L'identificador de l'EPUB: el mateix per al mateix títol i autor."""
    return "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL,
                                        "noto:" + projecte.titol + "\n" + (projecte.autor or "")))


def coberta_epub(projecte: Projecte, temporal: Path, triada: Path | None = None) -> Path | None:
    """La coberta de l'EPUB: la imatge `triada` (al diàleg o amb `--coberta`), si hi és i
    pandoc la pot posar (`FORMATS_COBERTA`); si no, `coberta.jpg` (o `.jpeg`, `.png`) a l'arrel
    del projecte; si no n'hi ha, la tipogràfica (`noto/dades/typst/coberta.typ`), si hi ha
    Typst; si no, cap."""
    if triada is not None and triada.is_file() and triada.suffix.lower() in FORMATS_COBERTA:
        return triada
    for nom in COBERTES:
        if (cami := projecte.arrel / nom).is_file():
            return cami
    if (cami_typst := typst()) is None:
        return None
    desti = temporal / "coberta.png"
    entrades = {"titol": projecte.titol, "subtitol": projecte.subtitol or "",
                "autor": projecte.autor or "", "idioma": projecte.idioma or ""}
    ordre = [cami_typst, "compile", "--format", "png", "--ppi", "406.4"]
    for clau, valor in entrades.items():
        ordre += ["--input", f"{clau}={valor}"]
    ordre += [str(_PLANTILLES_TYPST / "coberta.typ"), str(desti)]
    try:
        r = subprocess.run(ordre, capture_output=True, timeout=120, creationflags=_SENSE_FINESTRA)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return desti if r.returncode == 0 and desti.is_file() else None


def _paraules_rodones(n: int) -> str:
    """Les paraules de la pàgina del títol, arrodonides com es fa en un manuscrit: a la
    centena (fins a 10.000) o al miler, amb el punt dels milers."""
    rodo = round(n, -2) if n < 10_000 else round(n, -3)
    return f"{max(rodo, 100 if n else 0):,}".replace(",", ".")


def _pdf_amb_html(cami_pandoc: str, entrada: str, resultat: Resultat, desti: Path,
                  pdf_de_html: Callable[[str, Path], None]) -> Path:
    """El PDF sense motor: pandoc en fa HTML (amb `_PLANTILLA_HTML_PDF`) i `pdf_de_html`
    el desa a `desti`."""
    with tempfile.TemporaryDirectory(prefix="noto-") as temporal:
        plantilla = Path(temporal) / "pdf.html"
        plantilla.write_text(_PLANTILLA_HTML_PDF, encoding="utf-8", newline="\n")
        try:
            r = subprocess.run(
                [cami_pandoc, "--from", entrada, "--to", "html5", "--standalone", "--template", str(plantilla)],
                input=resultat.text.encode("utf-8"), capture_output=True, timeout=300,
                creationflags=_SENSE_FINESTRA,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise ErrorExportacio(str(e)) from e
    if r.returncode != 0:
        raise ErrorExportacio(r.stderr.decode("utf-8", "replace").strip() or _("pandoc ha acabat amb {}").format(r.returncode))
    pdf_de_html(r.stdout.decode("utf-8", "replace"), desti)
    return desti
