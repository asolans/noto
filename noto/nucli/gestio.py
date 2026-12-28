"""Gestió d'un projecte Fàbula (`01 - Format.md`, §11).

Crear el projecte; crear, canviar el títol, reordenar i retirar capítols i
fitxes. Cada operació toca només els fitxers que cal (P3), respecta l'`id:` i
el `tancat: si` (P5) i no perd res (P4): abans de canviar un fitxer se'n desa
una instantània i retirar vol dir moure a la paperera.
"""

from __future__ import annotations

import re
import shutil
from datetime import date
from pathlib import Path

from ..i18n import _
from . import cessio, fitxer, paperera, reanomena, versions
from .capcalera import Capcalera, formata
from .document import Document
from .escenes import analitza
from .etiquetes import CLAUS_CAPCALERA as CLAUS_ETIQUETES
from .noms import nom_lliure, ordre_natural, slug, treu_prefix
from .projecte import (
    ESTATS_DE_FABRICA,
    FITXER_PROJECTE,
    MANUSCRIT,
    ORDRE_GRUPS,
    PLANTILLES,
    Capitol,
    CapitolTancat,
    Element,
    Fitxa,
    Projecte,
    clau_de_grup,
)

PAS = 10  # en reordenar, 10-, 20-, 30-…
GRUPS_DE_FABRICA = ORDRE_GRUPS
# Les carpetes d'un projecte nou: les mateixes que crea Fàbula. `idees/` es crea amb la primera idea.
CARPETES_PROJECTE_NOU = ("personatges", "llocs", "notes", "recerca")
# Els estats d'un projecte nou, en l'idioma del projecte (P12): són dades, no interfície.
ESTATS_PER_IDIOMA = {"ca": ESTATS_DE_FABRICA, "es": ["borrador", "revisado", "final"]}
# El títol del primer capítol d'un projecte nou, també en l'idioma del projecte.
PRIMER_CAPITOL = {"ca": "Capítol 1", "es": "Capítulo 1"}


def codi_idioma(idioma: str | None) -> str:
    """`es-ES`, `es_ES` o `es` → `es`; `None` o un codi estrany → `""`."""
    codi = (idioma or "").replace("-", "_").split("_")[0].strip().lower()
    return codi if codi.isalpha() else ""


def estats_de_fabrica(idioma: str | None) -> list[str]:
    """Els estats d'un projecte nou en aquest idioma; si no els tenim, els de Fàbula."""
    return list(ESTATS_PER_IDIOMA.get(codi_idioma(idioma), ESTATS_DE_FABRICA))


def titol_primer_capitol(idioma: str | None) -> str:
    return PRIMER_CAPITOL.get(codi_idioma(idioma), PRIMER_CAPITOL["ca"])
# Plantilla de cada grup (annex A). Per a un grup que no és aquí, el nom sense la «s» final.
PLANTILLA_DE = {
    MANUSCRIT: "capitol",
    "personatges": "personatge",
    "llocs": "lloc",
    "recerca": "recerca",
    "notes": "nota",
    "idees": "idea",
}

_RE_PREFIX = re.compile(r"^(\d+)-")
_RE_TITOL_VALOR = re.compile(r"(:[ \t]*)\{\{titol\}\}[ \t]*$", re.M)
_RE_GRUP = re.compile(r"^[^\W_][\w -]*$")


class CalDesar(Exception):
    """L'element té canvis que no són al disc: primer s'han de desar."""


def prefix(nom: str) -> int | None:
    m = _RE_PREFIX.match(nom)
    return int(m.group(1)) if m else None


def singular(grup: str) -> str:
    """`personatges` → `personatge`: el nom de la plantilla i del `tipus:` d'una fitxa."""
    if grup in PLANTILLA_DE:
        return PLANTILLA_DE[grup]
    return grup[:-1] if len(grup) > 1 and grup.endswith("s") else grup


def grup_valid(nom: str) -> bool:
    """Un nom de carpeta per a un grup de fitxes nou: sense punt, ni `/`, ni noms reservats."""
    return bool(_RE_GRUP.match(nom)) and nom not in (MANUSCRIT, PLANTILLES) and nom == nom.strip()


def titol_de_projecte(arrel: Path) -> str | None:
    """El títol de `projecte.md`, sense llegir la resta del projecte (per a les llistes)."""
    try:
        return Document.de_text(fitxer.llegeix(Path(arrel) / FITXER_PROJECTE).text).capcalera.text_de("titol")
    except (OSError, UnicodeDecodeError):
        return None


# ------------------------------------------------------------ projecte nou


def crea_projecte(
    pare: Path,
    titol: str,
    autor: str | None = None,
    idioma: str | None = "ca",
    primer_capitol: str | None = None,
) -> Path:
    """Crea un projecte Fàbula a `pare/<slug del títol>` i en torna la carpeta.

    Si la carpeta ja existeix, se'n fa servir una altra (`-2`, `-3`…): mai no
    s'escriu dins d'una carpeta que ja hi era.
    """
    titol = titol.strip()
    if not titol:
        raise ValueError(_("cal un títol"))
    pare = Path(pare)
    pare.mkdir(parents=True, exist_ok=True)
    arrel = nom_lliure(pare, slug(titol), extensio="")
    arrel.mkdir()
    cap = Capcalera([])
    cap.posa("titol", titol)
    if autor and autor.strip():
        cap.posa("autor", autor.strip())
    if idioma and idioma.strip():
        cap.posa("idioma", idioma.strip())
    cap.posa("estats", estats_de_fabrica(idioma))
    fitxer.desa(arrel / FITXER_PROJECTE, cap.text(), empremta=None)
    for grup in (MANUSCRIT, *CARPETES_PROJECTE_NOU):
        (arrel / grup).mkdir()
    if primer_capitol:
        nou_capitol(Projecte.obre(arrel), primer_capitol)
    return arrel


def copia_projecte(origen: Path, pare: Path, titol: str) -> Path:
    """Copia el projecte `origen` sencer a `pare/<slug del títol>` amb el títol nou, i en
    torna la carpeta (Fitxer → *Desa el projecte com…*, `01 - Format.md`, §11).

    Es copia tot tal com és al disc, també el que comença amb punt (`.versions/`,
    `.paperera/`, `.fabula/`): la còpia és un projecte complet amb la seva història.
    Només es canvia el `titol:` de `projecte.md` de la còpia. L'original no es toca. Com
    en un projecte nou, si la carpeta ja existeix se'n fa servir una altra (`-2`, `-3`…),
    i no pot anar dins del mateix projecte. Si la còpia falla a mitges, s'esborra.
    """
    from .dades_projecte import aplica  # dades_projecte importa aquest mòdul

    titol = " ".join(titol.split())
    if not titol:
        raise ValueError(_("cal un títol"))
    origen = Path(origen).resolve()
    if not (origen / FITXER_PROJECTE).is_file():
        raise ValueError(_("{} no és un projecte").format(origen))
    pare = Path(pare)
    if pare.resolve().is_relative_to(origen):
        raise ValueError(_("la còpia no pot anar dins del mateix projecte"))
    pare.mkdir(parents=True, exist_ok=True)
    desti = nom_lliure(pare, slug(titol), extensio="")
    try:
        shutil.copytree(origen, desti, symlinks=True)
        aplica(Projecte.obre(desti), {"titol": titol})
    except BaseException:
        shutil.rmtree(desti, ignore_errors=True)
        raise
    return desti


# ------------------------------------------------------------ text d'un fitxer nou


# Les plantilles que porta Noto, per als grups que no en tenen al projecte (`01 - Format.md`, §11).
CARPETA_PLANTILLES_DE_FABRICA = Path(__file__).resolve().parents[1] / "dades" / "plantilles"


def plantilla_de_fabrica(grup: str, idioma: str | None = None) -> str | None:
    """La plantilla de Noto per al grup (personatges, llocs, notes), o `None`. Amb l'`idioma`
    del projecte, la d'aquest idioma si n'hi ha (`plantilles/es/…`; P12): només en canvia el
    text, no les claus de la capçalera ni els valors de `tipus`."""
    nom = f"{singular(grup)}.md"
    cami = CARPETA_PLANTILLES_DE_FABRICA / nom
    codi = codi_idioma(idioma)
    if codi and (CARPETA_PLANTILLES_DE_FABRICA / codi / nom).is_file():
        cami = CARPETA_PLANTILLES_DE_FABRICA / codi / nom
    try:
        return cami.read_text(encoding="utf-8") if cami.is_file() else None
    except OSError:
        return None


def cami_plantilla(p: Projecte, grup: str) -> Path:
    return p.arrel / PLANTILLES / f"{singular(grup)}.md"


def _plantilla(p: Projecte, grup: str) -> str | None:
    """La del projecte, si n'hi ha; si no, la de fàbrica."""
    cami = cami_plantilla(p, grup)
    try:
        if cami.is_file():
            return fitxer.llegeix(cami).text
    except (OSError, UnicodeDecodeError):
        pass
    return plantilla_de_fabrica(grup, p.idioma)


def te_plantilla(p: Projecte, grup: str) -> bool:
    """Si el grup té plantilla, del projecte o de fàbrica."""
    return cami_plantilla(p, grup).is_file() or plantilla_de_fabrica(grup, p.idioma) is not None


def text_plantilla(p: Projecte, grup: str, titol: str, avui: str | None = None) -> str | None:
    """La plantilla del grup amb les marques canviades, per aplicar-la a una fitxa que ja hi és
    (`aplica_plantilla`), o None si el grup no en té. Sempre amb `\\n`."""
    plantilla = _plantilla(p, grup)
    if plantilla is None:
        return None
    return _omple(plantilla.replace("\r\n", "\n"), titol, avui or date.today().isoformat())


def prepara_plantilla(p: Projecte, grup: str) -> Path:
    """La plantilla del grup al projecte, per editar-la. Si no hi és, es crea a partir de la de
    fàbrica (o de la que fa servir Noto quan no n'hi ha cap). Mai no se sobreescriu."""
    cami = cami_plantilla(p, grup)
    if cami.exists():
        return cami
    text = plantilla_de_fabrica(grup, p.idioma)
    if text is None:
        if grup == MANUSCRIT:
            estat = f"estat: {p.estats[0]}\n" if p.estats else ""
            text = f"---\ntitol: {{{{titol}}}}\n{estat}---\n\n"
        else:
            text = f"---\ntipus: {singular(grup)}\n---\n\n# {{{{titol}}}}\n\n"
    cami.parent.mkdir(exist_ok=True)
    fitxer.desa(cami, text, empremta=None)
    return cami


# Els espais del cos que s'omplen en crear una fitxa (una idea: la cita i el text).
CAMPS_DEL_COS = ("text", "cita")  # l'ordre, al final del cos, si la plantilla no els té


def _posa_al_cos(cos: str, nom: str, valor: str, salt: str) -> str:
    """`{{nom}}` sol en una línia es canvia pel valor; si no n'hi ha, la línia (i la buida que
    la segueix) se'n va. Si la plantilla no el té i hi ha valor, va al final."""
    marca = "{{" + nom + "}}"
    valor = valor.strip("\r\n")
    if marca not in cos:
        if not valor:
            return cos
        cos = cos.rstrip("\r\n")
        return cos + (salt * 2 if cos else salt) + valor.replace("\n", salt) + salt
    if not valor:
        cos = re.sub(r"(?m)^[ \t]*" + re.escape(marca) + r"[ \t]*(?:\r?\n(?:[ \t]*\r?\n)?|\Z)", "", cos)
        return cos.replace(marca, "")
    return cos.replace(marca, valor.replace("\n", salt))


def _omple(plantilla: str, titol: str, avui: str, cos: dict[str, str] | None = None) -> str:
    """`{{titol}}` i `{{data}}`, i al cos, `{{cita}}` i `{{text}}`. A la capçalera, el títol va
    entre cometes si cal (P2)."""
    doc = Document.de_text(plantilla)
    capcalera = doc.capcalera.text()
    capcalera = _RE_TITOL_VALOR.sub(lambda m: m.group(1) + formata(titol), capcalera)
    capcalera = capcalera.replace("{{titol}}", titol).replace("{{data}}", avui)
    text = doc.cos.replace("{{titol}}", titol).replace("{{data}}", avui)
    for nom in CAMPS_DEL_COS:
        text = _posa_al_cos(text, nom, (cos or {}).get(nom, ""), doc.salt)
    return capcalera + text


def _omple_capcalera(cap: Capcalera, camps: dict) -> None:
    """Els camps que la plantilla té a la capçalera, amb valor. Una llista s'afegeix a la que
    hi ha. Un camp que la plantilla no té no s'hi posa: mana la plantilla. Les etiquetes (`tags`)
    van a la clau que la plantilla faci servir (`tags`, `tag` o `etiquetes`)."""
    for clau, valor in camps.items():
        if clau == "tags":
            clau = next((c for c in CLAUS_ETIQUETES if c in cap), clau)
        if clau not in cap or not valor:
            continue
        if isinstance(valor, list):
            valor = list(dict.fromkeys([*cap.llista(clau), *valor]))
        cap.posa(clau, valor)


def _posa_afegits(cap: Capcalera, afegits: dict[str, str] | None) -> None:
    for clau, valor in (afegits or {}).items():
        if valor:
            cap.posa(clau, valor)


def text_nou(p: Projecte, grup: str, titol: str, id_: str, avui: str | None = None,
             camps: dict | None = None, cos: dict[str, str] | None = None,
             afegits: dict[str, str] | None = None) -> str:
    """El text d'un capítol o d'una fitxa nova: la plantilla del grup, si n'hi ha, amb un `id:` nou.
    `camps` omple claus de la capçalera de la plantilla, i `cos`, els espais del cos (`{{cita}}`).
    `afegits` són claus que hi van encara que la plantilla no les tingui (`origen`, §22)."""
    avui = avui or date.today().isoformat()
    plantilla = _plantilla(p, grup)
    capitol = grup == MANUSCRIT
    if plantilla is None:
        cap = Capcalera([])
        cap.posa("id", id_)
        if capitol:
            cap.posa("titol", titol)
            if p.estats:
                cap.posa("estat", p.estats[0])
            _posa_afegits(cap, afegits)
            return _omple(cap.text() + "\n", titol, avui, cos)
        cap.posa("tipus", singular(grup))
        _posa_afegits(cap, afegits)
        return _omple(cap.text() + f"\n# {titol}\n\n", titol, avui, cos)

    doc = Document.de_text(_omple(plantilla, titol, avui, cos))
    cap, salt = doc.capcalera, doc.salt
    if not cap.existeix:
        nova = Capcalera([], salt)
        nova.posa("id", id_)
        cos = doc.cos
        if not cos.startswith(("\n", "\r\n")):
            cos = salt + cos
        doc = Document(nova, cos, salt)
    elif not cap.text_de("id"):
        if "id" in cap:
            cap.posa("id", id_)
        else:
            # Com Fàbula, l'id és la primera clau.
            doc.capcalera = Capcalera([cap.linies[0], f"id: {id_}{salt}", *cap.linies[1:]], salt)
    _omple_capcalera(doc.capcalera, camps or {})
    _posa_afegits(doc.capcalera, afegits)
    titol_trobat = doc.capcalera.text_de("titol") or analitza(doc.cos).titol
    if not titol_trobat:
        doc.capcalera.posa("titol", titol)
    return doc.text()


# ------------------------------------------------------------ capítols


def _nom_amb_prefix(cami: Path, n: int) -> str:
    return f"{n}-{treu_prefix(cami.stem)}{cami.suffix}"


def _renumera(p: Projecte, ordre: list[Capitol | None]) -> None:
    """Posa a cada capítol el prefix de la seva posició (10-, 20-…). `None` és un lloc buit."""
    parells, moguts = [], []
    for i, c in enumerate(ordre):
        if c is None:
            continue
        nom = _nom_amb_prefix(c.cami, (i + 1) * PAS)
        if nom != c.cami.name:
            parells.append((c.relatiu, f"{MANUSCRIT}/{nom}"))
            moguts.append((c, c.cami.with_name(nom)))
    reanomena.reanomena(p.arrel, parells)
    for c, cami in moguts:
        c.reubica(cami)


def _prefix_entre(anterior: int, seguent: int | None) -> int | None:
    """Un prefix lliure entre dos capítols, si n'hi ha; rodó si pot ser."""
    if seguent is None:
        return (anterior // PAS + 1) * PAS
    if seguent - anterior < 2:
        return None
    rodo = (anterior // PAS + 1) * PAS
    return rodo if rodo < seguent else (anterior + seguent) // 2


def nou_capitol(p: Projecte, titol: str, posicio: int | None = None, cos: dict[str, str] | None = None,
                afegits: dict[str, str] | None = None, text_de=None) -> Capitol:
    """Crea un capítol a `posicio` (per defecte, al final) i el torna.

    Amb `text_de` (una funció de l'id nou), el text del fitxer és el que torna, no la plantilla.

    El prefix és un número lliure entre els capítols veïns. Si no n'hi ha cap,
    primer es renumera el manuscrit de 10 en 10.
    """
    titol = titol.strip()
    if not titol:
        raise ValueError(_("cal un títol"))
    caps = p.capitols
    posicio = len(caps) if posicio is None else max(0, min(posicio, len(caps)))
    n = prefix_per(p, posicio)
    carpeta = p.arrel / MANUSCRIT
    carpeta.mkdir(exist_ok=True)
    cami = nom_lliure(carpeta, f"{n}-{slug(titol)}")
    id_ = p.nou_id()
    text = text_de(id_) if text_de is not None else text_nou(p, MANUSCRIT, titol, id_, cos=cos, afegits=afegits)
    fitxer.desa(cami, text, empremta=None)
    capitol = Capitol.llegeix(cami, p.arrel, MANUSCRIT)
    p.capitols.insert(posicio, capitol)
    p.invalida_index()
    return capitol


def prefix_per(p: Projecte, posicio: int | None = None) -> int:
    """El número per a un capítol que ha d'anar a `posicio` (per defecte, al final). Si entre els
    veïns no n'hi ha cap de lliure, renumera el manuscrit i li deixa el lloc."""
    caps = p.capitols
    posicio = len(caps) if posicio is None else max(0, min(posicio, len(caps)))
    prefixos = [prefix(c.cami.name) for c in caps]
    n = None
    if None not in prefixos:
        anterior = prefixos[posicio - 1] if posicio > 0 else 0
        seguent = prefixos[posicio] if posicio < len(caps) else None
        n = _prefix_entre(anterior, seguent)
    if n is None:
        ordre: list[Capitol | None] = list(caps)
        ordre.insert(posicio, None)
        _renumera(p, ordre)
        n = (posicio + 1) * PAS
    return n


def mou_capitol(p: Projecte, capitol: Capitol, posicio: int) -> bool:
    """Mou el capítol a `posicio` (comptada sense ell) i renumera. Torna si ha canviat res."""
    ordre = [c for c in p.capitols if c is not capitol]
    posicio = max(0, min(posicio, len(ordre)))
    ordre.insert(posicio, capitol)
    if ordre == p.capitols:
        return False
    _renumera(p, ordre)
    p.capitols[:] = ordre
    p.invalida_index()
    return True


# ------------------------------------------------------------ fitxes


def nova_fitxa(p: Projecte, grup: str, titol: str, camps: dict | None = None,
               cos: dict[str, str] | None = None, avui: str | None = None,
               afegits: dict[str, str] | None = None) -> Fitxa:
    """Crea una fitxa al grup; si el grup no existeix, en crea la carpeta. `camps` i `cos`
    omplen la plantilla (`text_nou`)."""
    titol = titol.strip()
    if not titol:
        raise ValueError(_("cal un títol"))
    if grup not in p.grups:
        if not grup_valid(grup):
            raise ValueError(_("nom de grup no vàlid: {!r}").format(grup))
        (p.arrel / grup).mkdir(exist_ok=True)
        p.grups[grup] = []
        p.grups = dict(sorted(p.grups.items(), key=lambda kv: clau_de_grup(kv[0])))
    cami = nom_lliure(p.arrel / grup, slug(titol))
    fitxer.desa(cami, text_nou(p, grup, titol, p.nou_id(), avui, camps=camps, cos=cos, afegits=afegits), empremta=None)
    fitxa = Fitxa.llegeix(cami, p.arrel, grup)
    llista = p.grups[grup]
    llista.append(fitxa)
    llista.sort(key=lambda f: ordre_natural(f.cami.name))
    p.invalida_index()
    return fitxa


# ------------------------------------------------------------ comú


def _comprova_tancat(element: Element, permet_tancat: bool) -> None:
    if isinstance(element, Capitol) and element.tancat and not permet_tancat:
        raise CapitolTancat(element.relatiu)


def canvia_titol(p: Projecte, element: Element, titol: str, permet_tancat: bool = False) -> bool:
    """Canvia el títol d'un capítol o d'una fitxa. Torna si ha canviat res.

    Es canvia allà on és: el `titol:` de la capçalera o, si el títol surt del
    primer `#` del cos, aquella línia. Si no hi ha cap de les dues coses,
    s'afegeix `titol:`. El nom del fitxer no canvia **(provisional)**, perquè
    els enllaços i la sincronització continuïn reconeixent-lo.
    """
    titol = titol.strip()
    if not titol:
        raise ValueError(_("cal un títol"))
    if element.nomes_lectura:
        raise PermissionError(element.relatiu)
    cessio.comprova(element.cami)
    _comprova_tancat(element, permet_tancat)
    if element.modificat:
        raise CalDesar(element.relatiu)
    if element.ha_canviat_al_disc():
        element.recarrega()
    if titol == element.titol:
        return False
    cap = element.capcalera
    lloc = element.estructura.titol_lloc
    if cap.text_de("titol") or lloc is None:
        cap.posa("titol", titol)
    else:
        cos = element.document.cos
        element.document.cos = cos[: lloc[0]] + titol + cos[lloc[1] :]
    # P4: abans de canviar metadades, sempre una instantània.
    element.instantania = versions.desa(p.arrel, element.relatiu, fitxer.codifica(element.original, element.bom))
    if isinstance(element, Capitol):
        element.desa(permet_tancat=True)
    else:
        element.desa()
    p.invalida_index()
    return True


def retira(p: Projecte, element: Element, permet_tancat: bool = False) -> Path:
    """Mou el capítol o la fitxa a `.paperera/` (P4) i el treu del projecte."""
    _comprova_tancat(element, permet_tancat)
    if element.modificat:
        raise CalDesar(element.relatiu)
    desti = paperera.retira(p.arrel, element.relatiu)
    if isinstance(element, Capitol):
        p.capitols.remove(element)
    else:
        p.grups[element.grup].remove(element)
    p.invalida_index()
    return desti
