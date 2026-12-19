"""Llibres EPUB per llegir al panell de consulta (`01 - Format.md`, §19).

Un EPUB és un zip: `META-INF/container.xml` diu on és el paquet (l'OPF), que llista els
fitxers (`manifest`) i l'ordre de lectura (`spine`). Cada document de l'ordre és XHTML.
L'índex és el `nav` de l'EPUB 3 o el `toc.ncx` de l'EPUB 2 (si no n'hi ha, els títols).
Aquí se'n fa un sol HTML senzill, el que entén `QTextDocument.setHtml`: només l'estructura
(títols, paràgrafs, cites, llistes, taules, cursives…) i les imatges, sense el CSS ni cap
atribut del llibre, perquè es llegeixi amb la lletra, la columna i els colors de Noto, com
la vista de lectura (§24). No es baixa res de fora ni s'executa res.

Els llocs on es pot saltar (un document, un `id`) són àncores `<a name>`: `d3` és el
principi del document 3 de l'ordre i `d3-nota1`, l'`id="nota1"` de dins. Els enllaços
interns hi porten (`#d3-nota1`); els de fora (`http:`, `https:`, `mailto:`) es conserven.

Una pàgina HTML (`.html`, `.htm`, `.xhtml`) es llegeix igual, com un llibre d'un sol
document (`obre_html`): l'índex són els títols, i les imatges, els fitxers del costat, les
que la pàgina porta a dins (`data:`) i les de la xarxa (`http:`, `https:`), que aquí només
s'apunten: les llegeix la interfície, si les imatges són visibles (P11).

Sense Qt. El fitxer es llegeix sencer a memòria i no es deixa obert (a Windows no es
podria moure ni retirar), com els PDF.
"""

from __future__ import annotations

import base64
import binascii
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
_NCX = "application/x-dtbncx+xml"
_DE_FORA = {"http", "https", "mailto"}  # els enllaços que surten del llibre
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
# Els blocs que porten text: una imatge que no és dins de cap va en un paràgraf propi.
_AMB_TEXT = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "dt", "dd", "td", "th", "pre", "caption", "a"}
# Els que es treuen amb tot el que tenen a dins.
_FORA = {"head", "script", "style", "title", "template", "object", "embed", "iframe", "audio", "video",
         "button", "input", "select", "textarea"}
# Els atributs que es conserven, per element.
_ATRIBUTS = {"td": ("colspan", "rowspan"), "th": ("colspan", "rowspan"), "ol": ("start",)}


class NoEsPotLlegir(Exception):
    """No és un EPUB, és malmès o és xifrat (amb DRM): s'obre amb el programa del sistema."""


@dataclass(frozen=True)
class Entrada:
    """Una entrada de l'índex: el títol, el nivell (0, el de dalt) i l'àncora on porta."""

    titol: str
    nivell: int
    ancora: str


@dataclass
class Llibre:
    cami: Path
    html: str  # tots els documents de l'ordre de lectura, un darrere l'altre
    # Camins dins del zip; d'una pàgina HTML, relatius a la seva carpeta, o adreces `data:`,
    # `http:` o `https:` (aquestes, `imatge` no les llegeix: vegeu `es_de_la_xarxa`).
    imatges: list[str] = field(default_factory=list)
    index: list[Entrada] = field(default_factory=list)
    _dades: bytes = field(default=b"", repr=False)
    es_pagina: bool = False  # una pàgina HTML, no un EPUB: les imatges són al disc

    def imatge(self, i: int) -> bytes | None:
        """Les dades de la imatge `i`, o None si no hi és."""
        if not 0 <= i < len(self.imatges):
            return None
        if self.es_pagina:
            src = self.imatges[i]
            return None if es_de_la_xarxa(src) else _imatge_de_pagina(self.cami.parent, src)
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


EXTENSIONS_HTML = (".html", ".htm", ".xhtml")


def obre_html(cami: Path) -> Llibre:
    """La pàgina HTML `cami`, com un llibre d'un sol document. `NoEsPotLlegir` si no es pot."""
    cami = Path(cami)
    try:
        if cami.stat().st_size > MAX_ENTRADA:
            raise NoEsPotLlegir(f"{cami.name}: massa gran")
        dades = cami.read_bytes()
    except OSError as e:
        raise NoEsPotLlegir(str(e)) from e
    llibre = Llibre(cami, "", es_pagina=True)
    # Un enllaç a la mateixa pàgina (`pagina.html#nota`) és intern.
    p = _Neteja("", llibre.imatges, "d0", {cami.name: 0}, en_linia=True)
    p.feed(_text(dades))
    p.close()
    llibre.html = f'<html><body><div><a name="d0"></a>{p.resultat()}</div></body></html>'
    llibre.index = p.titols
    return llibre


def es_de_la_xarxa(src: str) -> bool:
    """Una imatge d'una pàgina HTML que s'ha de llegir de la xarxa."""
    return src.startswith(("http://", "https://"))


def _imatge_de_pagina(carpeta: Path, src: str) -> bytes | None:
    """Les dades d'una imatge d'una pàgina HTML: una adreça `data:` o un fitxer relatiu a la
    carpeta de la pàgina."""
    if src.startswith("data:"):
        capcalera, _coma, dades = src.partition(",")
        try:
            if capcalera.endswith(";base64"):
                return base64.b64decode(dades, validate=False)
            return unquote(dades).encode("latin-1", errors="replace")
        except (binascii.Error, ValueError):
            return None
    try:
        f = carpeta / src
        if not f.is_file() or f.stat().st_size > MAX_ENTRADA:
            return None
        return f.read_bytes()
    except OSError:
        return None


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
    numeros = {doc: k for k, doc in enumerate(documents)}
    parts, titols = [], []
    for k, doc in enumerate(documents):
        try:
            text = _text(_llegeix(z, doc))
        except KeyError:
            continue  # un document de l'ordre que no hi és: es llegeix la resta
        p = _Neteja(posixpath.dirname(doc), llibre.imatges, f"d{k}", numeros)
        p.feed(text)
        p.close()
        parts.append(f'<div><a name="d{k}"></a>{p.resultat()}</div>')
        titols += p.titols
    llibre.html = "<html><body>" + "\n".join(parts) + "</body></html>"
    llibre.index = _index(z, opf, manifest, numeros) or titols
    return llibre


def _index(z: zipfile.ZipFile, opf: ElementTree.Element, manifest: dict[str, tuple[str, str]],
           numeros: dict[str, int]) -> list[Entrada]:
    """L'índex del llibre: el `nav` (EPUB 3) o, si no n'hi ha, el `toc.ncx` (EPUB 2). Les
    entrades que no porten a cap document de l'ordre de lectura no hi són."""
    nav = next((manifest[i.get("id")][0] for i in _fills(opf, "manifest", "item")
                if "nav" in (i.get("properties") or "").split() and i.get("id") in manifest), None)
    entrades: list[Entrada] = []
    if nav is not None:
        try:
            p = _Nav()
            p.feed(_text(_llegeix(z, nav)))
            p.close()
            entrades = [Entrada(t, n, a) for t, n, href in p.toc()
                        if (a := _ancora(posixpath.dirname(nav), href, numeros, None))]
        except (KeyError, NoEsPotLlegir):
            entrades = []
    if entrades:
        return entrades
    spine = next((e for e in opf.iter() if _local(e.tag) == "spine"), None)
    ncx = manifest.get(spine.get("toc", "") if spine is not None else "") or next(
        (v for v in manifest.values() if v[1] == _NCX), None)
    if ncx is None:
        return []
    try:
        arrel = ElementTree.fromstring(_llegeix(z, ncx[0]))
    except (KeyError, NoEsPotLlegir, ElementTree.ParseError):
        return []
    mapa = next((e for e in arrel.iter() if _local(e.tag) == "navmap"), None)

    def punts(pare: ElementTree.Element, nivell: int) -> None:
        for punt in pare:
            if _local(punt.tag) != "navpoint":
                continue
            etiqueta = next((e for e in punt if _local(e.tag) == "navlabel"), None)
            titol = "".join(etiqueta.itertext()) if etiqueta is not None else ""
            src = next((c.get("src") for c in punt if _local(c.tag) == "content"), None)
            ancora = _ancora(posixpath.dirname(ncx[0]), src or "", numeros, None)
            if ancora and " ".join(titol.split()):
                entrades.append(Entrada(" ".join(titol.split()), nivell, ancora))
            punts(punt, nivell + 1)
    if mapa is not None:
        punts(mapa, 0)
    return entrades


def _ancora(carpeta: str, href: str, numeros: dict[str, int], actual: str | None) -> str | None:
    """L'àncora on porta l'enllaç intern `href` d'un document de `carpeta` (`actual`, el
    prefix d'aquest document, per a `#id`), o None si no porta a cap document de l'ordre."""
    parts = urlsplit(href)
    if parts.scheme:
        return None
    if not parts.path:
        prefix = actual
    else:
        k = numeros.get(_resol(carpeta, href))
        prefix = f"d{k}" if k is not None else None
    if prefix is None:
        return None
    return f"{prefix}-{nom_d_ancora(unquote(parts.fragment))}" if parts.fragment else prefix


def nom_d_ancora(id_: str) -> str:
    """L'`id` d'un element com a part del nom d'una àncora (sense res que l'HTML hagi d'escapar)."""
    return re.sub(r"[^\w.:-]", "_", id_)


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


def neteja(text: str, carpeta: str, imatges: list[str], prefix: str = "d0",
           numeros: dict[str, int] | None = None) -> str:
    """L'XHTML `text` (un document del llibre, a `carpeta` dins del zip) com a HTML senzill.
    Les imatges que s'hi troben s'afegeixen a `imatges` i hi queden com a `noto-epub:<n>`. Els
    `id` són àncores `<prefix>-<id>`, i els enllaços als documents de `numeros` (camí dins del
    zip: número a l'ordre de lectura), enllaços a les àncores."""
    p = _Neteja(carpeta, imatges, prefix, numeros or {})
    p.feed(text)
    p.close()
    return p.resultat()


class _Neteja(HTMLParser):
    def __init__(self, carpeta: str, imatges: list[str], prefix: str, numeros: dict[str, int],
                 en_linia: bool = False):
        super().__init__(convert_charrefs=True)
        self.carpeta = carpeta
        self.en_linia = en_linia  # les imatges `data:` i de la xarxa (d'una pàgina HTML) també
        self.imatges = imatges
        self.prefix = prefix
        self.numeros = numeros
        self.sortida: list[str] = []
        self.oberts: list[str] = []  # els elements que s'han escrit i no s'han tancat
        self.fora = 0  # dins de quants elements que es treuen
        # Els títols h1 i h2, per a un llibre sense índex: [nivell, àncora, text que es va llegint]
        self.titols: list[Entrada] = []
        self._titol: list | None = None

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
        # Les àncores van dins de l'element que s'obre: entre dos blocs, Qt les perd.
        ancores = []
        # `<a name>`, la forma antiga d'una àncora, també.
        for id_ in dict.fromkeys(v for v in (attrs.get("id"), attrs.get("name") if tag == "a" else None) if v):
            ancores.append(f'<a name="{self.prefix}-{nom_d_ancora(id_)}"></a>')
        if tag in ("h1", "h2") and not sol and self._titol is None:
            ancora = f"{self.prefix}-t{len(self.titols)}"
            ancores.append(f'<a name="{ancora}"></a>')
            self._titol = [int(tag[1]) - 1, ancora, [], tag]
        nom = _BLOCS.get(tag) or _EN_LINIA.get(tag)
        if nom is None or sol:
            self.sortida += ancores
        self._element(tag, nom, attrs, sol)
        if nom is not None and not sol:
            self.sortida += ancores

    def _element(self, tag: str, nom: str | None, attrs: dict, sol: bool) -> None:
        if tag == "a":
            if not sol:
                self._enllac(attrs.get("href"))
            return
        if tag in ("img", "image"):
            href = attrs.get("src") if tag == "img" else next(
                (v for k, v in attrs.items() if _local(k) == "href"), None)
            if tag == "img" and self.en_linia and attrs.get("data-src") and (
                    not href or href.startswith("data:")):
                href = attrs["data-src"]  # càrrega diferida: `src` és buit o un farcit
            self._imatge(href, attrs.get("alt") or "")
            return
        if tag in _BUITS:
            self.sortida.append(f"<{tag}/>")
            return
        if nom is None:
            return
        extra = "".join(f' {a}="{html.escape(attrs[a])}"' for a in _ATRIBUTS.get(nom, ())
                        if attrs.get(a) and attrs[a].isdigit())
        if sol:
            self.sortida.append(f"<{nom}{extra}></{nom}>")
            return
        self.sortida.append(f"<{nom}{extra}>")
        self.oberts.append(nom)

    def _enllac(self, href: str | None) -> None:
        """Un `<a href>`: als de fora i als interns que porten a un document del llibre, un
        enllaç; als altres (i dins d'un altre enllaç), res, però el text sí."""
        desti = None
        if href and "a" not in self.oberts:
            if urlsplit(href).scheme.lower() in _DE_FORA:
                desti = href
            elif (ancora := _ancora(self.carpeta, href, self.numeros, self.prefix)) is not None:
                desti = "#" + ancora
        if desti is None:
            self.oberts.append("")  # perquè el </a> no tanqui res
            return
        self.sortida.append(f'<a href="{html.escape(desti)}">')
        self.oberts.append("a")

    def _imatge(self, href: str | None, alt: str) -> None:
        href = (href or "").strip()
        if self.en_linia and href.startswith("//"):
            href = "https:" + href
        esquema = urlsplit(href).scheme.lower()
        if self.en_linia and href.lower().startswith("data:image/"):
            cami = href
        elif self.en_linia and esquema in ("http", "https"):
            cami = esquema + href[len(esquema):]  # la forma de `es_de_la_xarxa`
        elif not href or urlsplit(href).scheme:  # de fora (http:, data:…): no
            return
        else:
            cami = _resol(self.carpeta, href)
        if not cami:
            return
        if cami not in self.imatges:
            self.imatges.append(cami)
        n = self.imatges.index(cami)
        img = f'<img src="{ESQUEMA_IMATGE}:{n}" alt="{html.escape(alt)}"/>'
        # Sola dins d'un bloc (no en un paràgraf, un títol, una cel·la…), Qt l'enganxaria a la
        # línia d'abans: va en un paràgraf propi.
        if not any(t in _AMB_TEXT for t in self.oberts):
            img = f"<p>{img}</p>"
        self.sortida.append(img)

    def handle_endtag(self, tag: str) -> None:
        tag = _local(tag)
        if tag in _FORA:
            self.fora = max(0, self.fora - 1)
            return
        if self.fora:
            return
        if self._titol is not None and tag == self._titol[3]:
            text = " ".join("".join(self._titol[2]).split())
            if text:
                self.titols.append(Entrada(text, self._titol[0], self._titol[1]))
            self._titol = None
        if tag == "a":
            if "a" in self.oberts or "" in self.oberts:
                self._tanca(next(t for t in reversed(self.oberts) if t in ("a", "")))
            return
        nom = _BLOCS.get(tag) or _EN_LINIA.get(tag)
        if nom is None or nom not in self.oberts:
            return
        self._tanca(nom)

    def _tanca(self, nom: str) -> None:
        while self.oberts:  # tanca també els que s'havien quedat oberts a dins
            t = self.oberts.pop()
            if t:
                self.sortida.append(f"</{t}>")
            if t == nom:
                break

    def handle_data(self, data: str) -> None:
        if not self.fora:
            self.sortida.append(html.escape(data, quote=False))
            if self._titol is not None:
                self._titol[2].append(data)


class _Nav(HTMLParser):
    """El `<nav epub:type="toc">` del document de navegació (EPUB 3): les entrades `<a href>`
    de les llistes niades, amb el nivell per les `<ol>`. Si cap `nav` no és `toc`, el primer."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.navs: list[tuple[bool, list]] = []  # (és toc, [(títol, nivell, href)])
        self._nav: list | None = None
        self._es_toc = False
        self._ol = 0
        self._a: list | None = None  # [href, text]

    def handle_starttag(self, tag: str, attrs) -> None:
        tag, attrs = _local(tag), dict(attrs)
        if tag == "nav" and self._nav is None:
            self._nav = []
            self._es_toc = "toc" in (attrs.get("epub:type") or attrs.get("type") or "").split()
            self._ol = 0
        elif self._nav is None:
            return
        elif tag == "ol":
            self._ol += 1
        elif tag == "a" and attrs.get("href"):
            self._a = [attrs["href"], []]

    def handle_endtag(self, tag: str) -> None:
        tag = _local(tag)
        if self._nav is None:
            return
        if tag == "ol":
            self._ol -= 1
        elif tag == "a" and self._a is not None:
            text = " ".join("".join(self._a[1]).split())
            if text:
                self._nav.append((text, max(0, self._ol - 1), self._a[0]))
            self._a = None
        elif tag == "nav":
            self.navs.append((self._es_toc, self._nav))
            self._nav = None

    def handle_data(self, data: str) -> None:
        if self._a is not None:
            self._a[1].append(data)

    def toc(self) -> list[tuple[str, int, str]]:
        return next((n for toc, n in self.navs if toc), self.navs[0][1] if self.navs else [])
