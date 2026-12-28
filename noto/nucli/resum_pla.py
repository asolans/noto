"""El resum del llibre: els títols i les sinopsis, en l'ordre del manuscrit (`01 - Format.md`, §37).

Només en fa el text; de desar-lo en un format se n'encarrega `compilacio.exporta`.
"""

from __future__ import annotations

import json
import re

from . import compilacio as comp
from . import gestio
from . import sinopsi as sn
from .projecte import Projecte

# El subtítol del document, en l'idioma del projecte (P12).
RESUM = {"ca": "Resum", "es": "Resumen"}

_RE_ESPECIALS = re.compile(r"([\\`*_\[\]<>$^~|])")
_RE_INICI = re.compile(r"^(\s*)(?:(\d+)([.)])(?=\s|$)|([#+\-=:%]))")


def _literal(text: str) -> str:
    """Una sinopsi és text pla: que cap signe no es llegeixi com a Markdown. Dels enllaços, el
    text que es veu."""
    text = _RE_ESPECIALS.sub(r"\\\1", comp._sense_enllacos(text))
    return _RE_INICI.sub(lambda m: f"{m[1]}{m[2]}\\{m[3]}" if m[2] else f"{m[1]}\\{m[4]}", text)


def fes(projecte: Projecte, escenes: bool = True) -> comp.Resultat:
    """Cada capítol, numerat com al Pla, amb la sinopsi; amb `escenes`, també les seves. Una peça
    sense sinopsi hi surt amb el títol sol. La safata no hi és."""
    codi = gestio.codi_idioma(projecte.idioma)
    camps = [("title", projecte.titol), ("subtitle", RESUM.get(codi, RESUM["ca"]))]
    camps += [(k, v) for k, v in (("author", projecte.autor), ("lang", projecte.idioma)) if v]
    trossos = ["---\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in camps) + "\n---"]

    def peca(marca: str, titol: str, paragrafs: list[str]) -> None:
        trossos.append(f"{marca} {titol}")
        trossos.extend(_literal(p) for p in paragrafs)

    for i, c in enumerate(projecte.capitols, 1):
        peca("#", f"{i}. {_literal(c.titol)}", sn.paragrafs(c.capcalera.text_de("sinopsi")))
        if escenes:
            for e in c.escenes:
                peca("##", _literal(e.titol), sn.paragrafs((e.metadades or {}).get("sinopsi"), True))
    return comp.Resultat("\n\n".join(trossos) + "\n", len(projecte.capitols))
