"""Portar una nota del vault de recerca al projecte (`01 - Format.md`, §22).

Es copia, no s'enllaça: la nota (o un fragment seleccionat) es torna una fitxa o un capítol nou,
fet amb la plantilla del grup, o s'afegeix al final d'una fitxa que ja hi és. El text perd els
enllaços al vault (es tornen text pla) i les imatges (una referència de text). Només queda
`origen:` a la capçalera d'una fitxa nova, el camí de la nota dins del vault. És text, però
Noto el sap seguir: de la fitxa a la nota i de la nota a la fitxa (`origen_de`, `portades`), i
segueix la nota si es mou dins del vault (`trasllada_origen`).
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Iterable

from . import cessio, dates, enllacos, gestio, vault
from .document import Document
from .gestio import CalDesar
from .marques import zones as calcula_zones
from .noms import slug
from .projecte import MANUSCRIT, ORDRE_GRUPS, Capitol, Element, Fitxa, Projecte

CLAU_ORIGEN = "origen"
GRUP_PER_DEFECTE = "notes"
GRUP_PERSONATGES = "personatges"
# La primera carpeta de la nota (amb `slug`) → el grup on es proposa portar-la.
GRUPS_PER_CARPETA = {
    "persones": "personatges", "persona": "personatges", "personatges": "personatges", "personatge": "personatges",
    "llocs": "llocs", "lloc": "llocs",
}

# Les claus de la nota (amb `slug`) d'on es treuen el naixement i la mort d'un personatge (§18 bis).
CLAUS_VIDA = {
    "naixement": ("naixement", "data-de-naixement", "nascut", "nascuda", "nacimiento", "fecha-de-nacimiento",
                  "birth", "born", "birthdate", "birth-date", "date-of-birth", "dateofbirth"),
    "mort": ("mort", "data-de-mort", "defuncio", "data-de-defuncio", "muerte", "fecha-de-muerte", "fallecimiento",
             "death", "died", "deathdate", "death-date", "date-of-death", "dateofdeath"),
}
_RE_DATA = re.compile(r"\d{4}(?:-\d{2}(?:-\d{2})?)?")
_RE_MD = re.compile(r"(?P<imatge>!?)\[(?P<text>[^\]\n]*)\]\((?P<desti><[^>\n]*>|[^)\s]*)(?:\s+\"[^\"\n]*\")?\)")
_RE_ESQUEMA = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_RE_TITOL = re.compile(r"\A(?:[ \t]*\r?\n)*#[ \t]+(?P<titol>[^\r\n]*?)[ \t#]*(?:\r?\n|\Z)(?:[ \t]*\r?\n)*")


def grup_proposat(relatiu: str, grups: list[str] | tuple[str, ...] = ()) -> str:
    """El grup on es proposa portar la nota `relatiu` (camí dins del vault): pel nom de la seva
    primera carpeta, si n'hi ha."""
    parts = Path(relatiu).parts
    if len(parts) < 2:
        return GRUP_PER_DEFECTE
    carpeta = slug(parts[0])
    if carpeta in GRUPS_PER_CARPETA:
        return GRUPS_PER_CARPETA[carpeta]
    for grup in (*grups, *ORDRE_GRUPS):
        if grup != "recerca" and slug(grup) == carpeta:
            return grup
    return GRUP_PER_DEFECTE


def titol_proposat(nom: str) -> str:
    """El nom de la nota com a títol: `Cognom, Nom` (una sola coma) → `Nom Cognom`."""
    nom = " ".join(nom.split())
    parts = nom.split(",")
    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
        return f"{parts[1].strip()} {parts[0].strip()}"
    return nom


def _referencia_imatge(desti: str) -> str:
    return f"(imatge: {Path(desti.replace(chr(92), '/')).name or desti})"


def sense_enllacos(cos: str) -> str:
    """El text amb els enllaços al vault tornats text pla i les imatges, una referència de text.
    El que és dins de blocs o trossos de codi no es toca."""
    zones = calcula_zones(cos)
    canvis: list[tuple[int, int, str]] = []
    for e in enllacos.troba(cos, zones):
        if e.adjunt and vault.tipus_de(e.desti) == vault.IMATGE:
            canvis.append((e.inici, e.fi, _referencia_imatge(e.desti)))
        else:
            canvis.append((e.inici, e.fi, e.visible))
    ocupat = [(i, f) for i, f, _t in canvis]
    for m in _RE_MD.finditer(cos):
        if zones.a(m.start()) is not None or any(i < m.end() and m.start() < f for i, f in ocupat):
            continue
        desti = m.group("desti").strip("<>")
        if _RE_ESQUEMA.match(desti) and not re.match(r"^[a-zA-Z]:[\\/]", desti):
            continue  # una adreça (https:, mailto:…): no és del vault
        if m.group("imatge") and vault.tipus_de(desti) == vault.IMATGE:
            canvis.append((m.start(), m.end(), _referencia_imatge(desti)))
        elif not m.group("imatge"):
            canvis.append((m.start(), m.end(), m.group("text")))
    for inici, fi, text in sorted(canvis, reverse=True):
        cos = cos[:inici] + text + cos[fi:]
    return cos


def _sense_titol(cos: str, noms: tuple[str, ...]) -> str:
    """Sense la línia `# títol` del principi, si és un dels `noms`."""
    m = _RE_TITOL.match(cos)
    if m and " ".join(m.group("titol").split()).casefold() in {" ".join(n.split()).casefold() for n in noms}:
        return cos[m.end():]
    return cos


def text_portat(text: str, nom: str, titol: str, sencera: bool = True) -> tuple[str, list[str], list[str]]:
    """El cos que es porta d'una nota (sense la capçalera ni el títol, sense enllaços), i els
    seus àlies i etiquetes. Un fragment (`sencera` fals) no té capçalera ni títol: només perd
    els enllaços."""
    if not sencera:
        return sense_enllacos(text.replace("\r\n", "\n")).strip("\n"), [], []
    doc = Document.de_text(text)
    cap = doc.capcalera
    alies = [a for c in ("aliases", "alias") for a in cap.llista(c)] if cap.existeix else []
    etiquetes = [t.lstrip("#") for c in ("tags", "tag") for t in cap.llista(c)] if cap.existeix else []
    cos = _sense_titol(doc.cos.replace("\r\n", "\n"), (nom, titol))
    cos = sense_enllacos(cos).strip("\n")
    return cos, [a for a in alies if a.strip()], [t for t in etiquetes if t.strip()]


def dates_de_vida(text: str) -> dict[str, str]:
    """`naixement` i `mort` de la capçalera d'una nota (§22): la primera clau de `CLAUS_VIDA` que
    hi és (sense majúscules ni accents) i és una data que entén Noto (`dates.iso`: `1657-10-01`,
    `01/10/1657`, `1 d'octubre de 1657`…) o comença amb `AAAA-MM-DD` (l'hora d'una data
    d'Obsidian se'n va). També dins de `[[…]]`. S'escriu a la forma del fitxer."""
    cap = Document.de_text(text).capcalera
    if not cap.existeix:
        return {}
    per_slug: dict[str, str] = {}
    for clau in cap.claus():
        per_slug.setdefault(slug(clau), clau)
    resultat = {}
    for desti, claus in CLAUS_VIDA.items():
        for c in claus:
            if c not in per_slug:
                continue
            valor = (cap.text_de(per_slug[c]) or "").strip().removeprefix("[[").removesuffix("]]").strip()
            data = dates.iso(valor)
            if data is None and (m := _RE_DATA.match(valor)):
                data = dates.iso(m.group())  # una data amb hora: 1915-07-20T10:00
            if data is not None:
                resultat[desti] = data
                break
    return resultat


def elements(p: Projecte) -> list[Element]:
    return [*p.capitols, *(f for fitxes in p.grups.values() for f in fitxes)]


def ja_portada(p: Projecte, origen: str) -> Element | None:
    """La fitxa o el capítol que ja porta aquesta nota (`origen:` igual), si n'hi ha."""
    return next(iter(portades(p, origen)), None)


def portades(p: Projecte, origen: str) -> list[Element]:
    """Les fitxes i els capítols que porten la nota `origen` (camí relatiu dins del vault)."""
    return [e for e in elements(p) if e.capcalera.text_de(CLAU_ORIGEN) == origen]


def origen_de(e: Element) -> str | None:
    """L'`origen:` d'una fitxa o d'un capítol, si és el camí d'una nota (`.md`) dins del vault.
    Un altre valor (`origen: Breda`, d'un personatge) és de l'usuari i no vol dir res per a Noto."""
    valor = (e.capcalera.text_de(CLAU_ORIGEN) or "").strip()
    cami = PurePosixPath(valor)
    if vault.tipus_de(valor) != vault.NOTA or cami.is_absolute() or ".." in cami.parts or "\\" in valor:
        return None
    return valor


def trasllada_origen(origen: str, trasllats: Iterable[tuple[str, str]]) -> str | None:
    """L'`origen:` nou després de moure o canviar el nom de fitxers o carpetes del vault
    (parells de camins relatius, d'abans i d'ara), o None si la nota no s'ha mogut."""
    nou = origen
    for vell, ara in trasllats:
        if nou == vell or nou.startswith(vell + "/"):
            nou = ara + nou[len(vell):]
    return None if nou == origen else nou


def proposa_origen(origen: str, camins: Iterable[str]) -> str | None:
    """On pot ser ara una nota que ja no és on diu `origen:` (s'ha mogut fora de Noto): l'única
    del vault amb el mateix nom de fitxer. Si n'hi ha més d'una, no se sap quina és."""
    nom = origen.rsplit("/", 1)[-1].casefold()
    trobades = [c for c in camins if c.rsplit("/", 1)[-1].casefold() == nom]
    return trobades[0] if len(trobades) == 1 else None


def amb_origen(text: str, origen: str) -> str:
    """El text d'una fitxa amb un altre `origen:`; només en canvia aquesta línia (P3)."""
    doc = Document.de_text(text)
    doc.capcalera.posa(CLAU_ORIGEN, origen)
    return doc.text()


def posa_origen(e: Element, origen: str) -> None:
    """Canvia l'`origen:` d'un element que no és obert a l'editor i el desa (amb instantània,
    P4). Amb canvis sense desar, llança `CalDesar`; un capítol tancat, `CapitolTancat`."""
    cessio.comprova(e.cami)
    if e.modificat:
        raise CalDesar(e.relatiu)
    if e.ha_canviat_al_disc():
        e.recarrega()
    abans = e.document
    e.document = Document.de_text(amb_origen(abans.text(), origen))
    try:
        e.desa()
    except Exception:
        e.document = abans
        raise


def mateix_titol(p: Projecte, grup: str, titol: str) -> Element | None:
    """La fitxa (o el capítol) del grup amb aquest títol, si n'hi ha."""
    clau = " ".join(titol.split()).casefold()
    llista = p.capitols if grup == MANUSCRIT else p.grups.get(grup, [])
    return next((e for e in llista if " ".join(e.titol.split()).casefold() == clau), None)


def porta(p: Projecte, grup: str, titol: str, text: str, nom: str, origen: str,
          avui: str | None = None, sencera: bool = True) -> Capitol | Fitxa:
    """Crea la fitxa (o el capítol, si `grup` és el manuscrit) amb el text de la nota."""
    titol = " ".join(titol.split())
    cos, alies, etiquetes = text_portat(text, nom, titol, sencera)
    afegits = {CLAU_ORIGEN: origen}
    if grup == MANUSCRIT:
        return gestio.nou_capitol(p, titol, cos={"text": cos}, afegits=afegits)
    camps = {"alies": alies, "tags": etiquetes}
    if grup == GRUP_PERSONATGES and sencera:
        afegits.update(dates_de_vida(text))  # al seu lloc si la plantilla les té; si no, al final
    return gestio.nova_fitxa(p, grup, titol, camps=camps, cos={"text": cos}, avui=avui, afegits=afegits)


def amb_el_text_afegit(actual: str, text: str, nom: str, titol: str, sencera: bool = True) -> str:
    """El text d'una fitxa amb el de la nota afegit al final, després d'una línia buida."""
    cos, _a, _e = text_portat(text, nom, titol, sencera)
    salt = "\r\n" if "\r\n" in actual else "\n"
    if not cos:
        return actual
    return actual.rstrip("\r\n") + salt * 2 + cos.replace("\n", salt) + salt


def afegeix(fitxa: Element, text: str, nom: str, titol: str, sencera: bool = True) -> bool:
    """Afegeix el text de la nota al final d'una fitxa que no és oberta a l'editor, i la desa
    (el primer desat de la sessió en fa la instantània, P4). Si té canvis sense desar, llança
    `CalDesar`; si ha canviat al disc, primer es torna a llegir. Torna si ha canviat res."""
    cessio.comprova(fitxa.cami)
    if fitxa.modificat:
        raise CalDesar(fitxa.relatiu)
    if fitxa.ha_canviat_al_disc():
        fitxa.recarrega()
    actual = fitxa.document.text()
    nou = amb_el_text_afegit(actual, text, nom, titol, sencera)
    if nou == actual:
        return False
    fitxa.document = Document.de_text(nou)
    fitxa.desa()
    return True
