"""Els manuals que es posen a un vault de recerca nou (`01 - Format.md`, §19 ter).

El general és l'ajuda de Noto (F1, `noto/dades/ajuda.md`), i el de consultes, l'apartat de la
cerca de la mateixa ajuda: surten del mateix text i no s'han de mantenir a part. El de les
plantilles és a `noto/dades/manuals/`.
"""

from __future__ import annotations

from pathlib import Path

from .. import __version__
from . import esquema

DADES = Path(__file__).resolve().parents[1] / "dades"
MARCA_DRECERES = "{{dreceres}}"
CARPETA = {"ca": "Manuals", "es": "Manuales"}
# Per idioma: el nom del general, el de consultes, el de plantilles, i el títol de l'apartat
# de l'ajuda que és el de consultes (amb els subapartats: consultes, carpetes i taula).
_NOMS = {
    "ca": ("Manual de Noto", "Cerques i consultes", "Recerca amb plantilles", "Cerca a tot el projecte"),
    "es": ("Manual de Noto", "Búsquedas y consultas", "Investigación con plantillas",
           "Buscar en todo el proyecto"),
}


def fitxer_traduit(cami: Path, idioma: str) -> Path:
    """`ajuda.md` → `ajuda.es.md`, si hi és; si no, el català."""
    traduit = cami.with_name(f"{cami.stem}.{idioma}{cami.suffix}")
    return traduit if traduit.is_file() else cami


def apartat(text: str, titol: str) -> str:
    """L'apartat `titol` del Markdown, amb els subapartats i sense la línia del títol. Els `#` dels
    blocs de codi no són títols."""
    titols = esquema.troba(text).titols
    k = next((i for i, t in enumerate(titols) if t.text == titol), None)
    if k is None:
        raise ValueError(titol)
    fi = next((t.inici for t in titols[k + 1:] if t.nivell <= titols[k].nivell), len(text))
    return text[titols[k].inici:fi].partition("\n")[2].strip("\n") + "\n"


def tots(idioma: str, taula_dreceres: str = "") -> dict[str, str]:
    """Els manuals en `idioma` (`ca` o `es`): el nom de la nota (sense `.md`) i el text. A la
    capçalera, `tipus: manual`, per treure'ls d'una cerca, i la versió de Noto que expliquen."""
    general, consultes, plantilles, titol = _NOMS[idioma]
    ajuda = fitxer_traduit(DADES / "ajuda.md", idioma).read_text(encoding="utf-8")
    cos = {
        general: ajuda.replace(MARCA_DRECERES, taula_dreceres),
        consultes: f"# {consultes}\n\n{apartat(ajuda, titol)}",
        plantilles: fitxer_traduit(DADES / "manuals" / "plantilles.md", idioma).read_text(encoding="utf-8"),
    }
    return {nom: f'---\ntipus: manual\nversio: "{__version__}"\n---\n\n{text}' for nom, text in cos.items()}
