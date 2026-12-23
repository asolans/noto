"""Crear un vault de recerca nou (`01 - Format.md`, §19 ter).

Una carpeta nova que Obsidian obre com a vault: `.obsidian/` amb el mínim (la carpeta de
plantilles ja configurada), una `Inbox/` buida, la carpeta de plantilles amb uns exemples
curts i la dels manuals (`manuals.py`). És l'únic cas en què Noto escriu a `.obsidian/` (P6): la carpeta és nova i no hi ha
res de l'usuari ni d'Obsidian per trepitjar.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..i18n import _
from . import fitxer, manuals
from .gestio import codi_idioma
from .noms import nom_lliure
from .vault import NO_VALEN_AL_NOM, nom_valid

INBOX = "Inbox"
PLANTILLES = {"ca": "Plantilles", "es": "Plantillas"}  # segons l'idioma del projecte (P12)
CARPETA_DE_FABRICA = Path(__file__).resolve().parents[1] / "dades" / "plantilles_vault"


def nom_proposat(titol: str) -> str:
    """`<títol> - recerca`, sense els caràcters que no poden anar al nom d'una carpeta."""
    net = "".join(" " if c in NO_VALEN_AL_NOM else c for c in titol)
    net = " ".join(net.split()).lstrip(". ")
    return _("{} - recerca").format(net) if net else _("Recerca")


def desti(pare: Path, nom: str) -> Path:
    """La carpeta que es crearia: si ja n'hi ha una amb aquest nom, `-2`, `-3`…"""
    return nom_lliure(Path(pare), nom.strip(), extensio="")


def crea(pare: Path, nom: str, idioma: str | None = "ca", taula_dreceres: str = "") -> Path:
    """Crea el vault `pare/nom` i en torna la carpeta. Mai no s'escriu dins d'una carpeta que ja
    hi era. Si falla a mitges, s'esborra el que s'havia creat. `taula_dreceres`, per al manual
    general, la dona la interfície."""
    nom = nom.strip()
    if not nom_valid(nom):
        raise ValueError(_("«{}» no pot ser el nom d'una carpeta").format(nom))
    codi = codi_idioma(idioma)
    codi = codi if codi in PLANTILLES else "ca"
    pare = Path(pare)
    pare.mkdir(parents=True, exist_ok=True)
    arrel = desti(pare, nom)
    arrel.mkdir()
    try:
        plantilles = arrel / PLANTILLES[codi]
        for carpeta in (arrel / ".obsidian", arrel / INBOX, plantilles, arrel / manuals.CARPETA[codi]):
            carpeta.mkdir()
        for relatiu, dades in (("app.json", {}), ("templates.json", {"folder": PLANTILLES[codi]})):
            fitxer.desa(arrel / ".obsidian" / relatiu, json.dumps(dades, ensure_ascii=False, indent=2) + "\n",
                        empremta=None)
        for origen in sorted((CARPETA_DE_FABRICA / codi).glob("*.md")):
            fitxer.desa(plantilles / origen.name, origen.read_text(encoding="utf-8"), empremta=None)
        for nom_manual, text in manuals.tots(codi, taula_dreceres).items():
            fitxer.desa(arrel / manuals.CARPETA[codi] / f"{nom_manual}.md", text, empremta=None)
    except OSError:
        shutil.rmtree(arrel, ignore_errors=True)
        raise
    return arrel
