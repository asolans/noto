"""Llibres EPUB per llegir al panell de consulta (`01 - Format.md`, §19).

Un EPUB és un zip: `META-INF/container.xml` diu on és el paquet (l'OPF), que llista els
fitxers (`manifest`) i l'ordre de lectura (`spine`). Cada document de l'ordre és XHTML.
Aquí se'n fa un sol HTML senzill, el que entén `QTextDocument.setHtml`: només l'estructura
(títols, paràgrafs, cites, llistes, taules, cursives…) i les imatges, sense el CSS ni cap
atribut del llibre, perquè es llegeixi amb la lletra, la columna i els colors de Noto, com
la vista de lectura (§24). No es baixa res de fora ni s'executa res.

Sense Qt. El fitxer es llegeix sencer a memòria i no es deixa obert (a Windows no es
podria moure ni retirar), com els PDF.
"""

from __future__ import annotations

import html
import io
import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

# Les imatges, a l'HTML: `noto-epub:<n>`, la n de `Llibre.imatges` (la vista les llegeix del zip).
ESQUEMA_IMATGE = "noto-epub"
# Una entrada del zip més gran que això (descomprimida) no es llegeix: el llibre és malmès.
MAX_ENTRADA = 64 * 1024 * 1024

_DOCUMENTS = {"application/xhtml+xml", "text/html"}
_NS_CONTAINER = "{urn:oasis:names:tc:opendocument:xmlns:container}"

# Els elements que es conserven, amb el nom que tindran (els altres es treuen, però no el
# que hi ha a dins).
_BLOCS = {t: t for t in ("p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "ul", "ol", "li",
                         "dl", "dt", "dd", "table", "thead", "tbody", "tfoot", "tr", "td", "th", "pre",
                         "caption")}
_BLOCS.update(dict.fromkeys(("section", "article", "aside", "header", "footer", "nav", "figure", "main",
                             "hgroup", "address", "center"), "div"))
_BLOCS["figcaption"] = "p"
_EN_LINIA = {t: t for t in ("em", "i", "strong", "b", "u", "s", "sup", "sub", "small", "big", "code", "tt",
                            "cite", "kbd", "var", "samp")}
_EN_LINIA.update({"del": "s", "strike": "s", "ins": "u", "dfn": "i"})
_BUITS = {"br", "hr"}
# Els que es treuen amb tot el que tenen a dins.
_FORA = {"head", "script", "style", "title", "template", "object", "embed", "iframe", "audio", "video",
         "button", "input", "select", "textarea"}
# Els atributs que es conserven, per element.
_ATRIBUTS = {"td": ("colspan", "rowspan"), "th": ("colspan", "rowspan"), "ol": ("start",)}


class NoEsPotLlegir(Exception):
    """No és un EPUB, és malmès o és xifrat (amb DRM): s'obre amb el programa del sistema."""


@dataclass
class Llibre:
    cami: Path
    html: str  # tots els documents de l'ordre de lectura, un darrere l'altre
    imatges: list[str] = field(default_factory=list)  # camins dins del zip
    _dades: bytes = field(default=b"", repr=False)

    def imatge(self, i: int) -> bytes | None:
        """Les dades de la imatge `i`, o None si no hi és."""
        if not 0 <= i < len(self.imatges):
            return None
        try:
            with zipfile.ZipFile(io.BytesIO(self._dades)) as z:
                return _llegeix(z, self.imatges[i])
        except (zipfile.BadZipFile, NoEsPotLlegir, OSError):
            return None


def obre(cami: Path) -> Llibre:
    """El llibre `cami`, a punt per llegir. `NoEsPotLlegir` si no es pot."""
    try:
        dades = Path(cami).read_bytes()
    except OSError as e:
        raise NoEsPotLlegir(str(e)) from e
    try:
        with zipfile.ZipFile(io.BytesIO(dades)) as z:
            return _llibre(Path(cami), z, dades)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, EOFError) as e:
        raise NoEsPotLlegir(str(e)) from e


def _llibre(cami: Path, z: zipfile.ZipFile, dades: bytes) -> Llibre:
    container = ElementTree.fromstring(_llegeix(z, "META-INF/container.xml"))
    rootfile = container.find(f".//{_NS_CONTAINER}rootfile")
    if rootfile is None or not rootfile.get("full-path"):
        raise NoEsPotLlegir("container.xml sense paquet")
    opf_cami = rootfile.get("full-path")
    opf = ElementTree.fromstring(_llegeix(z, opf_cami))
    base = posixpath.dirname(opf_cami)
    manifest: dict[str, tuple[str, str]] = {}
    for item in _fills(opf, "manifest", "item"):
        if item.get("id") and item.get("href"):
            manifest[item.get("id")] = (_resol(base, item.get("href")), item.get("media-type", ""))
    ordre = [manifest[r.get("idref")] for r in _fills(opf, "spine", "itemref") if r.get("idref") in manifest]
    documents = [c for c, tipus in ordre if tipus in _DOCUMENTS]
    if not documents:
        raise NoEsPotLlegir("sense cap document per llegir")
    if _xifrats(z) & set(documents):
        raise NoEsPotLlegir("xifrat (DRM)")
    llibre = Llibre(cami, "", _dades=dades)
    parts = []
    for doc in documents:
        try:
            text = _text(_llegeix(z, doc))
        except KeyError:
            continue  # un document de l'ordre que no hi és: es llegeix la resta
        parts.append(f"<div>{neteja(text, posixpath.dirname(doc), llibre.imatges)}</div>")
    llibre.html = "<html><body>" + "\n".join(parts) + "</body></html>"
    return llibre


def _fills(arrel: ElementTree.Element, pare: str, fill: str) -> list[ElementTree.Element]:
    """Els elements `fill` de dins de `pare`, sense mirar els espais de noms (n'hi ha de
    diverses versions)."""
    for e in arrel.iter():
        if _local(e.tag) == pare:
            return [f for f in e if _local(f.tag) == fill]
    return []


def _local(nom: str) -> str:
    return nom.rsplit("}", 1)[-1].rsplit(":", 1)[-1].lower()


def _xifrats(z: zipfile.ZipFile) -> set[str]:
    """Els fitxers que diu `META-INF/encryption.xml`. Els tipus de lletra ofuscats també hi
    surten, però no són documents: només compta si ho és algun de l'ordre de lectura."""
    try:
        xml = ElementTree.fromstring(_llegeix(z, "META-INF/encryption.xml"))
    except KeyError:
        return set()
    return {_resol("", e.get("URI", "")) for e in xml.iter() if _local(e.tag) == "cipherreference"}


def _llegeix(z: zipfile.ZipFile, nom: str) -> bytes:
    info = z.getinfo(nom)  # KeyError si no hi és
    if info.file_size > MAX_ENTRADA:
        raise NoEsPotLlegir(f"{nom}: massa gran")
    return z.read(info)


def _resol(base: str, href: str) -> str:
    """El camí dins del zip d'un `href` relatiu a la carpeta `base` (sense el fragment)."""
    cami = unquote(urlsplit(href).path)
    return posixpath.normpath(posixpath.join(base, cami)).lstrip("/") if cami else ""


def _text(dades: bytes) -> str:
    """El text d'un document: UTF-8 (el normal) o la codificació que declara."""
    if dades.startswith(b"\xef\xbb\xbf"):
        dades = dades[3:]
    try:
        return dades.decode("utf-8")
    except UnicodeDecodeError:
        pass
    m = re.search(rb"""encoding\s*=\s*["']([A-Za-z0-9._-]+)["']""", dades[:200]) or \
        re.search(rb"""charset\s*=\s*["']?([A-Za-z0-9._-]+)""", dades[:2048])
    try:
        return dades.decode(m.group(1).decode("ascii") if m else "cp1252", errors="replace")
    except LookupError:
        return dades.decode("cp1252", errors="replace")


def neteja(text: str, carpeta: str, imatges: list[str]) -> str:
    """L'XHTML `text` (un document del llibre, a `carpeta` dins del zip) com a HTML senzill.
    Les imatges que s'hi troben s'afegeixen a `imatges` i hi queden com a `noto-epub:<n>`."""
    p = _Neteja(carpeta, imatges)
    p.feed(text)
    p.close()
    return p.resultat()


class _Neteja(HTMLParser):
    def __init__(self, carpeta: str, imatges: list[str]):
        super().__init__(convert_charrefs=True)
        self.carpeta = carpeta
        self.imatges = imatges
        self.sortida: list[str] = []
        self.oberts: list[str] = []  # els elements que s'han escrit i no s'han tancat
        self.fora = 0  # dins de quants elements que es treuen

    def resultat(self) -> str:
        for t in reversed(self.oberts):
            self.sortida.append(f"</{t}>")
        self.oberts.clear()
        return "".join(self.sortida)

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = _local(tag)
        if tag in _FORA:
            self.fora += 1
            return
        if self.fora:
            return
        self._obre(tag, dict(attrs), sol=False)

    def handle_startendtag(self, tag: str, attrs) -> None:
        tag = _local(tag)
        if self.fora or tag in _FORA:
            return
        self._obre(tag, dict(attrs), sol=True)

    def _obre(self, tag: str, attrs: dict, sol: bool) -> None:
        if tag in ("img", "image"):
            href = attrs.get("src") if tag == "img" else next(
                (v for k, v in attrs.items() if _local(k) == "href"), None)
            self._imatge(href, attrs.get("alt") or "")
            return
        if tag in _BUITS:
            self.sortida.append(f"<{tag}/>")
            return
        nom = _BLOCS.get(tag) or _EN_LINIA.get(tag)
        if nom is None:
            return
        extra = "".join(f' {a}="{html.escape(attrs[a])}"' for a in _ATRIBUTS.get(nom, ())
                        if attrs.get(a) and attrs[a].isdigit())
        if sol:
            self.sortida.append(f"<{nom}{extra}></{nom}>")
            return
        self.sortida.append(f"<{nom}{extra}>")
        self.oberts.append(nom)

    def _imatge(self, href: str | None, alt: str) -> None:
        if not href or urlsplit(href).scheme:  # de fora (http:, data:…): no
            return
        cami = _resol(self.carpeta, href)
        if not cami:
            return
        if cami not in self.imatges:
            self.imatges.append(cami)
        n = self.imatges.index(cami)
        self.sortida.append(f'<img src="{ESQUEMA_IMATGE}:{n}" alt="{html.escape(alt)}"/>')

    def handle_endtag(self, tag: str) -> None:
        tag = _local(tag)
        if tag in _FORA:
            self.fora = max(0, self.fora - 1)
            return
        if self.fora:
            return
        nom = _BLOCS.get(tag) or _EN_LINIA.get(tag)
        if nom is None or nom not in self.oberts:
            return
        while self.oberts:  # tanca també els que s'havien quedat oberts a dins
            t = self.oberts.pop()
            self.sortida.append(f"</{t}>")
            if t == nom:
                break

    def handle_data(self, data: str) -> None:
        if not self.fora:
            self.sortida.append(html.escape(data, quote=False))
