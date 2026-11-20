"""Genera un llibre gran en format Fàbula per mesurar el rendiment (P13).

No es desa al repositori: es crea quan cal, en una carpeta qualsevol.
El contingut és determinista (la mateixa llavor dona els mateixos fitxers).

Ús:  python3 proves/eines/genera_llibre_gran.py <carpeta> [paraules]
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

LOREM = (
    "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua ut enim ad minim veniam "
    "quis nostrud exercitation ullamco laboris nisi aliquip ex ea commodo "
    "consequat duis aute irure in reprehenderit voluptate velit esse cillum "
    "fugiat nulla pariatur excepteur sint occaecat cupidatat non proident sunt "
    "culpa qui officia deserunt mollit anim id est laborum"
).split()


def paragraf(r: random.Random) -> str:
    frases = []
    for _ in range(r.randint(3, 7)):
        paraules = [r.choice(LOREM) for _ in range(r.randint(8, 20))]
        frases.append(" ".join(paraules).capitalize() + ".")
    return " ".join(frases)


def genera(arrel: Path, paraules: int = 160_000, llavor: int = 1) -> int:
    r = random.Random(llavor)
    (arrel / "manuscrit").mkdir(parents=True, exist_ok=True)
    (arrel / "projecte.md").write_text(
        "---\ntitol: Llibre gran\nobjectiu: %d\n---\n" % paraules, encoding="utf-8"
    )
    total, capitol = 0, 0
    while total < paraules:
        capitol += 1
        linies = [
            "---",
            f"id: {r.getrandbits(32):08x}",
            f"titol: Capítol {capitol}",
            "estat: esborrany",
            "---",
            "",
        ]
        for escena in range(1, r.randint(3, 6) + 1):
            linies += [f"### Escena {escena}", "<!-- pov: Anna -->", ""]
            for _ in range(r.randint(4, 10)):
                p = paragraf(r)
                total += len(p.split())
                linies += [p, ""]
        nom = arrel / "manuscrit" / f"{capitol * 10}-capitol-{capitol}.md"
        nom.write_text("\n".join(linies), encoding="utf-8")
    return total


if __name__ == "__main__":
    desti = Path(sys.argv[1])
    objectiu = int(sys.argv[2]) if len(sys.argv) > 2 else 160_000
    print(genera(desti, objectiu), "paraules a", desti)
