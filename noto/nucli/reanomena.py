"""Reanomenar molts fitxers d'una vegada sense perdre'n cap (P4).

Reordenar els capítols canvia el prefix de molts fitxers, i dos capítols es
poden intercanviar el nom. Per això es fa en dues fases: primer cada fitxer
passa a un nom temporal (`<nom>.noto-temporal`, que no és `.md` i, per tant,
ni Noto ni Fàbula el prenen per un capítol) i després al nom final.

Abans de començar s'escriu un registre a `.noto/reanomena.json`. Si l'operació
s'interromp (una fallada, un fitxer bloquejat), en tornar a obrir el projecte
`completa()` l'acaba. El registre s'esborra quan tot és al seu lloc.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..i18n import _
from . import cessio, fitxer

REGISTRE = Path(".noto") / "reanomena.json"
SUFIX_TEMPORAL = ".noto-temporal"


def _mateix(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


def _desa_registre(arrel: Path, fase: int, parells: list[tuple[str, str]]) -> None:
    cami = arrel / REGISTRE
    cami.parent.mkdir(exist_ok=True)
    text = json.dumps({"fase": fase, "parells": [list(p) for p in parells]}, ensure_ascii=False, indent=1)
    empremta = fitxer.empremta_actual(cami)
    fitxer.desa(cami, text + "\n", empremta=empremta)


def reanomena(arrel: Path, parells: list[tuple[str, str]]) -> None:
    """Reanomena cada `(origen, desti)`, camins relatius a `arrel` amb `/`.

    Abans de tocar res comprova que tots els orígens hi són i que cap destí és
    ocupat per un fitxer que no es mou: si no, llança una excepció i no canvia
    res. Mai no sobreescriu cap fitxer.
    """
    arrel = Path(arrel)
    parells = [(o, d) for o, d in parells if o != d]
    if not parells:
        return
    cessio.comprova(*(arrel / o for o, _d in parells))
    if (arrel / REGISTRE).exists():
        problemes = completa(arrel)
        if problemes:
            raise OSError("; ".join(problemes))
    origens = [o for o, _ in parells]
    for o, d in parells:
        if not (arrel / o).is_file():
            raise FileNotFoundError(arrel / o)
        if (arrel / (o + SUFIX_TEMPORAL)).exists():
            raise FileExistsError(arrel / (o + SUFIX_TEMPORAL))
        if (arrel / d).exists() and not any(_mateix(d, x) for x in origens):
            raise FileExistsError(arrel / d)
    destins = [d.casefold() for _, d in parells]
    if len(set(destins)) != len(destins):
        raise ValueError(_("dos fitxers tindrien el mateix nom"))

    _desa_registre(arrel, 1, parells)
    for o, _d in parells:
        fitxer.reintenta(os.rename, arrel / o, arrel / (o + SUFIX_TEMPORAL))
    _desa_registre(arrel, 2, parells)
    for o, d in parells:
        _al_desti(arrel, o, d)
    (arrel / REGISTRE).unlink()


def _al_desti(arrel: Path, o: str, d: str) -> None:
    desti = arrel / d
    if desti.exists():
        raise FileExistsError(desti)
    fitxer.reintenta(os.rename, arrel / (o + SUFIX_TEMPORAL), desti)


def completa(arrel: Path) -> list[str]:
    """Acaba un reanomenament que es va quedar a mitges. Torna els problemes que queden.

    Si no queda cap problema, el registre s'esborra. Si en queda algun (un destí
    que ara és ocupat), el fitxer es queda amb el nom temporal i el registre es
    conserva, perquè no es perdi de vista.
    """
    cami = Path(arrel) / REGISTRE
    if not cami.is_file():
        return []
    dades = json.loads(fitxer.llegeix(cami).text)
    fase = int(dades["fase"])
    parells = [(str(o), str(d)) for o, d in dades["parells"]]
    arrel = Path(arrel)
    if fase == 1:
        # Encara no s'havia mogut res al nom final: els orígens que queden són els de debò.
        for o, _ in parells:
            if (arrel / o).is_file() and not (arrel / (o + SUFIX_TEMPORAL)).exists():
                fitxer.reintenta(os.rename, arrel / o, arrel / (o + SUFIX_TEMPORAL))
        _desa_registre(arrel, 2, parells)
    problemes = []
    for o, d in parells:
        if not (arrel / (o + SUFIX_TEMPORAL)).exists():
            continue  # ja és al seu lloc
        try:
            _al_desti(arrel, o, d)
        except OSError as e:
            problemes.append(f"{o}{SUFIX_TEMPORAL} → {d}: {e}")
    if not problemes:
        cami.unlink()
    return problemes
