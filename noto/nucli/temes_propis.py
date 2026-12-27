"""Els temes de colors de l'usuari (`01 - Format.md`, §33).

Cada tema és un fitxer JSON a la carpeta de dades (`temes/`), llegible i editable a mà (P1); el
que s'exporta és el mateix fitxer. Només porta uns quants colors (`CLAUS`): els altres rols de la
paleta (marcs, botons, text desactivat…) es calculen. Sense Qt: qui els porta a la pantalla és
`noto/ui/temes.py`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..i18n import _
from . import fitxer, noms

TIPUS_FITXER = "noto-tema"
VERSIO_FITXER = 1
EXTENSIO = ".json"
NOM_MAXIM = 60

# Els colors d'un tema, en l'ordre de l'editor de temes.
CLAUS = ("fons", "text", "fons_panells", "text_panells", "seleccio", "text_seleccio", "enllac")
# Els propis del ressaltat, facultatius: només els porta el fitxer; el diàleg no els edita, però els conserva.
# `titol1`…`titol6`, un per nivell; el que falta és `titol` (o, el 3, `escena`: `Ressaltador.format_titol`).
CLAUS_EDITOR = ("titol", "titol1", "titol2", "titol3", "titol4", "titol5", "titol6", "negreta", "cursiva",
                "escena", "signe", "yaml", "yaml_clau", "comentari", "codi",
                "adreca", "etiqueta", "afegit", "tret", "ressalt", "ressalt_text", "vermell", "enfocament")
# (text, fons, contrast mínim): els de la WCAG per a text normal i, a la selecció i els enllaços, per a text gran.
PARELLES = (("text", "fons", 4.5), ("text_panells", "fons_panells", 4.5), ("text_seleccio", "seleccio", 3.0),
            ("enllac", "fons", 3.0))

# El fons gràfic, facultatiu: el pas de la pauta, en píxels, i l'opacitat dels colors, en %.
# Amb més de la meitat, el dibuix es menjaria el text.
# «verjurat» és el paper fet a mà d'abans del segle XIX, amb la marca dels fils de la forma; «seyes»,
# el dels quaderns francesos.
QUADRICULA = "quadricula"
PAUTES = (QUADRICULA, "punts", "creus", "ratlles", "seyes", "isometrica", "verjurat")
PAS_MINIM, PAS_MAXIM, PAS = 8, 120, 24
INTENSITAT_MINIMA, INTENSITAT_MAXIMA, INTENSITAT = 1, 50, 15

_RE_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


class NoEsUnTema(ValueError):
    """El fitxer no és un tema que es pugui fer servir; el text diu per què."""


@dataclass(frozen=True)
class Pauta:
    color: str
    mida: int = PAS
    intensitat: int = INTENSITAT
    tipus: str = QUADRICULA  # un de `PAUTES`


@dataclass(frozen=True)
class Resplendor:
    color: str
    intensitat: int = INTENSITAT


@dataclass(frozen=True)
class FonsGrafic:
    """El que es dibuixa darrere del text de l'editor. Sense res, el fons és llis."""
    pauta: Pauta | None = None
    resplendor: Resplendor | None = None

    def __bool__(self) -> bool:
        return self.pauta is not None or self.resplendor is not None


@dataclass(frozen=True)
class Tema:
    nom: str
    colors: Mapping[str, str]
    editor: Mapping[str, str] = field(default_factory=dict)
    grafic: FonsGrafic = FonsGrafic()


# -- colors

def es_color(text: object) -> bool:
    return isinstance(text, str) and _RE_COLOR.fullmatch(text) is not None


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def barreja(a: str, b: str, t: float) -> str:
    """El color que hi ha entre `a` (t = 0) i `b` (t = 1)."""
    return "#" + "".join(f"{round(x * (1 - t) + y * t):02x}" for x, y in zip(_rgb(a), _rgb(b)))


def _lluminositat(color: str) -> float:
    canals = [c / 255 for c in _rgb(color)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canals)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    """El de la WCAG: d'1 (el mateix color) a 21 (negre i blanc)."""
    clar, fosc = sorted((_lluminositat(a), _lluminositat(b)), reverse=True)
    return (clar + 0.05) / (fosc + 0.05)


def poc_contrast(colors: Mapping[str, str], grafic: FonsGrafic = FonsGrafic()) -> list[tuple[str, str, float]]:
    """Les parelles (text, fons, contrast) que costen de llegir. Amb resplendor, el fons de
    l'editor es mira també on és més forta; les línies de la quadrícula, d'un píxel, no compten."""
    fons = {clau: [colors[clau]] for _text, clau, _minim in PARELLES}
    if (r := grafic.resplendor) is not None:
        fons["fons"].append(barreja(colors["fons"], r.color, r.intensitat / 100))
    return [(a, b, c) for a, b, minim in PARELLES if (c := min(contrast(colors[a], f) for f in fons[b])) < minim]


def es_fosc(color: str) -> bool:
    return contrast(color, "#ffffff") > contrast(color, "#000000")


def paleta(colors: Mapping[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """Tots els rols de `QPalette`, pel nom, i els dels ginys desactivats, a partir dels de `CLAUS`."""
    fons, text = colors["fons"], colors["text"]
    finestra, text_finestra = colors["fons_panells"], colors["text_panells"]
    fosca = es_fosc(finestra)
    boto = barreja(finestra, text_finestra, 0.06)
    llum = barreja(finestra, "#ffffff", 0.15 if fosca else 0.85)
    rols = {
        "Window": finestra, "WindowText": text_finestra,
        "Base": fons, "AlternateBase": barreja(fons, text, 0.04), "Text": text,
        "Button": boto, "ButtonText": text_finestra, "BrightText": "#ffffff",
        "Light": llum, "Midlight": barreja(finestra, llum, 0.5),
        "Mid": barreja(finestra, "#ffffff", 0.05) if fosca else barreja(finestra, "#000000", 0.25),
        "Dark": barreja(finestra, "#000000", 0.55 if fosca else 0.35),
        "Shadow": barreja(finestra, "#000000", 0.7 if fosca else 0.5),
        "Highlight": colors["seleccio"], "HighlightedText": colors["text_seleccio"],
        "Link": colors["enllac"],
        "LinkVisited": barreja(colors["enllac"], "#e0a0ff" if es_fosc(fons) else "#8a2090", 0.5),
        "ToolTipBase": boto, "ToolTipText": text_finestra, "PlaceholderText": barreja(text, fons, 0.45),
        "Accent": colors["seleccio"],
    }
    atenuat = barreja(text_finestra, finestra, 0.55)
    desactivats = {"WindowText": atenuat, "ButtonText": atenuat, "Text": barreja(text, fons, 0.55),
                   "Base": barreja(fons, finestra, 0.3)}
    return rols, desactivats


# -- fitxers

def nom_net(nom: str) -> str:
    return " ".join(nom.split())[:NOM_MAXIM].strip()


def exporta(tema: Tema) -> str:
    """El text (JSON) del fitxer del tema."""
    dades = {"tipus": TIPUS_FITXER, "versio": VERSIO_FITXER, "nom": tema.nom,
             "colors": {c: tema.colors[c] for c in CLAUS}}
    if tema.editor:
        dades["editor"] = {c: tema.editor[c] for c in CLAUS_EDITOR if c in tema.editor}
    if tema.grafic:
        dades["fons_grafic"] = {nom: asdict(part) for nom in ("pauta", "resplendor")
                                if (part := getattr(tema.grafic, nom)) is not None}
    return json.dumps(dades, ensure_ascii=False, indent=2) + "\n"


def _nombre(valor: object, minim: int, maxim: int, defecte: int) -> int:
    if not isinstance(valor, (int, float)) or isinstance(valor, bool) or valor != valor:  # (NaN)
        return defecte
    return round(min(max(valor, minim), maxim))  # primer el límit: `Infinity` no es pot arrodonir


def _llegeix_grafic(dades: object) -> FonsGrafic:
    """El fons gràfic d'un fitxer. Una part sense un color vàlid no hi és, i un nombre fora dels
    límits s'hi ajusta, i una pauta que no es coneix és la quadrícula: un dibuix mal escrit no ha de fer perdre el tema."""
    dades = dades if isinstance(dades, dict) else {}
    # `quadricula`: el nom de la pauta a la 0.23.4, quan no n'hi havia cap altra.
    q, r = dades.get("pauta", dades.get("quadricula")), dades.get("resplendor")

    def intensitat(part: dict) -> int:
        return _nombre(part.get("intensitat"), INTENSITAT_MINIMA, INTENSITAT_MAXIMA, INTENSITAT)

    return FonsGrafic(
        Pauta(q["color"].lower(), _nombre(q.get("mida"), PAS_MINIM, PAS_MAXIM, PAS), intensitat(q),
              q["tipus"] if q.get("tipus") in PAUTES else QUADRICULA)
        if isinstance(q, dict) and es_color(q.get("color")) else None,
        Resplendor(r["color"].lower(), intensitat(r))
        if isinstance(r, dict) and es_color(r.get("color")) else None)


def importa(text: str) -> Tema:
    """El tema d'un fitxer. Només en llegeix el nom, els colors i el fons gràfic. Llança `NoEsUnTema`."""
    try:
        dades = json.loads(text)
    except (ValueError, RecursionError):
        raise NoEsUnTema(_("no és un fitxer JSON vàlid")) from None
    if not isinstance(dades, dict) or dades.get("tipus") != TIPUS_FITXER or not isinstance(dades.get("colors"), dict):
        raise NoEsUnTema(_("no és un tema de Noto"))
    versio = dades.get("versio")
    if not isinstance(versio, int) or versio > VERSIO_FITXER:
        raise NoEsUnTema(_("és d'una versió més nova de Noto"))
    nom = dades.get("nom")
    if not isinstance(nom, str) or not nom_net(nom):
        raise NoEsUnTema(_("no té nom"))
    colors = dades["colors"]
    if dolents := [c for c in CLAUS if not es_color(colors.get(c))]:
        raise NoEsUnTema(_("hi falten colors o no són com #1a2b3c: {}").format(", ".join(dolents)))
    propis = dades.get("editor")
    propis = propis if isinstance(propis, dict) else {}
    return Tema(nom_net(nom), {c: colors[c].lower() for c in CLAUS},
                {c: propis[c].lower() for c in CLAUS_EDITOR if es_color(propis.get(c))},
                _llegeix_grafic(dades.get("fons_grafic")))


def llegeix_fitxer(cami: Path) -> Tema:
    """Llança `NoEsUnTema` també si no es pot llegir."""
    try:
        return importa(fitxer.llegeix(cami).text)
    except UnicodeDecodeError:
        raise NoEsUnTema(_("no és un fitxer de text UTF-8")) from None
    except OSError as e:
        raise NoEsUnTema(e.strerror or str(e)) from None


def llegeix_carpeta(carpeta: Path) -> tuple[dict[str, Tema], list[str]]:
    """Els temes, pel nom del fitxer sense extensió i en l'ordre del nom del tema, i els fitxers
    que no s'han pogut llegir."""
    temes, dolents = {}, []
    try:
        camins = sorted(p for p in carpeta.iterdir() if p.suffix.lower() == EXTENSIO and p.is_file())
    except OSError:
        return {}, []
    for cami in camins:
        try:
            temes[cami.stem] = llegeix_fitxer(cami)
        except NoEsUnTema:
            dolents.append(cami.name)
    return dict(sorted(temes.items(), key=lambda t: noms.ordre_natural(t[1].nom))), dolents


def escriu(cami: Path, tema: Tema) -> None:
    """Desa el tema. Si el fitxer ja hi és, el substitueix."""
    cami.parent.mkdir(parents=True, exist_ok=True)
    fitxer.desa(cami, exporta(tema), empremta=fitxer.empremta_actual(cami))


def cami_nou(carpeta: Path, nom: str) -> Path:
    """Un fitxer que no hi és. El prefix evita els noms reservats de Windows (`con`, `nul`)."""
    return noms.nom_lliure(carpeta, "tema-" + noms.slug(nom), EXTENSIO)


def nom_lliure(nom: str, ocupats: Iterable[str]) -> str:
    """`nom`, o «nom (2)», «nom (3)»… si ja n'hi ha un amb aquest nom."""
    vistos = {o.casefold() for o in ocupats}
    nom, n = nom_net(nom), 2
    candidat = nom
    while candidat.casefold() in vistos:
        final = f" ({n})"
        candidat = nom[:NOM_MAXIM - len(final)].rstrip() + final
        n += 1
    return candidat
