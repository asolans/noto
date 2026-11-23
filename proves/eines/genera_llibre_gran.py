"""Genera un llibre gran en format Fàbula per mesurar el rendiment (P13).

No es desa al repositori: es crea quan cal, en una carpeta qualsevol.
El contingut és determinista (la mateixa llavor dona els mateixos fitxers).

Hi ha dues variants:

- **lorem** (per defecte): lorem ipsum sense marques. El recompte és exacte,
  i és la que fan servir les proves del nucli.
- **realista** (`--realista`): prosa en català amb el que trobaria l'editor en
  un llibre de debò: diàlegs, cursives, negretes, enllaços, notes de treball,
  marques de revisió i alguna paraula mal escrita per al corrector. A més,
  hi ha un capítol molt llarg (un 10 % del llibre) i unes quantes fitxes.

Amb `--un-fitxer`, tot el llibre va en un sol capítol, com fa qui escriu
un llibre sencer en una sola nota d'Obsidian: és el pitjor cas per a l'editor.

Ús:  python3 proves/eines/genera_llibre_gran.py <carpeta> [paraules] [--realista] [--un-fitxer]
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

CATALA = (
    "la casa del pou era al capdamunt del turó i des de la finestra es veia tot "
    "el poble amb les teulades vermelles que brillaven sota el sol de la tarda "
    "l'Anna va obrir la porta sense fer soroll perquè no volia despertar ningú "
    "a la cuina hi havia encara el pa de la vigília i una ampolla de vi mig buida "
    "va pensar en la seva mare que cada matí s'asseia en aquella mateixa cadira "
    "i mirava el camí com si esperés que algú tornés de molt lluny "
    "el vent bufava fort entre els pins i les fulles seques corrien per l'era "
    "no sabia quant de temps feia que no plovia però la terra estava esquerdada "
    "la Neus li havia dit que el pou s'havia assecat l'estiu de la guerra "
    "i que des de llavors ningú no hi havia tornat a baixar "
    "tenia les mans fredes i el cor li bategava amb una força estranya "
    "es va asseure al costat de la llar de foc i va obrir la llibreta vella "
    "les pàgines feien olor d'humitat i de temps passat "
    "hi havia noms que no coneixia dates escrites amb una lletra petita i nerviosa"
).split()

# Paraules que el corrector ha de marcar (una de cada 200, més o menys).
ERRADES = ["caza", "aixó", "tanbé", "perque", "dessota", "aquesca", "cuant"]

PERSONATGES = ["Anna Puig", "Neus Roig", "Pere Vidal", "Marta Soler"]
LLOCS = ["Mas Roig", "El pou", "La Sagrera"]


def paragraf(r: random.Random) -> str:
    frases = []
    for _ in range(r.randint(3, 7)):
        paraules = [r.choice(LOREM) for _ in range(r.randint(8, 20))]
        frases.append(" ".join(paraules).capitalize() + ".")
    return " ".join(frases)


def _paraula(r: random.Random) -> str:
    return r.choice(ERRADES) if r.random() < 0.005 else r.choice(CATALA)


def _frase(r: random.Random) -> str:
    paraules = [_paraula(r) for _ in range(r.randint(6, 22))]
    # Algunes marques dins de la frase, on no trenquin el recompte aproximat.
    if len(paraules) > 4 and r.random() < 0.15:
        i = r.randrange(len(paraules) - 1)
        paraules[i] = f"*{paraules[i]}*"
    if len(paraules) > 4 and r.random() < 0.05:
        i = r.randrange(len(paraules) - 1)
        paraules[i] = f"**{paraules[i]}**"
    if r.random() < 0.06:
        paraules.insert(r.randrange(len(paraules)), f"[[{r.choice(PERSONATGES + LLOCS)}]]")
    if r.random() < 0.02:
        i = r.randrange(len(paraules))
        paraules[i] = f"{{++{paraules[i]}++}}"
    if r.random() < 0.02:
        paraules.append("%%revisar aquest tros%%")
    text = " ".join(paraules)
    text = text[0].upper() + text[1:]
    return text + r.choice([".", ".", ".", "…", "?"])


def paragraf_realista(r: random.Random) -> str:
    if r.random() < 0.2:
        return "—" + _frase(r) + " —va dir " + r.choice(PERSONATGES).split()[0] + "."
    return " ".join(_frase(r) for _ in range(r.randint(2, 6)))


def _capitol(r: random.Random, numero: int, paraules: int, realista: bool) -> tuple[list[str], int]:
    """Les línies d'un capítol d'unes `paraules` paraules, i les que té."""
    linies = [
        "---",
        f"id: {r.getrandbits(32):08x}",
        f"titol: Capítol {numero}",
        "estat: esborrany",
        "---",
        "",
    ]
    fet, escena = 0, 0
    escenes = r.randint(3, 6)
    per_escena = max(1, paraules // escenes)
    while fet < paraules:
        escena += 1
        linies += [f"### Escena {escena}", "<!-- pov: Anna -->", ""]
        objectiu = fet + per_escena
        while fet < min(objectiu, paraules) or fet == 0:
            p = paragraf_realista(r) if realista else paragraf(r)
            fet += len(p.split())
            linies += [p, ""]
    return linies, fet


def genera(
    arrel: Path,
    paraules: int = 160_000,
    llavor: int = 1,
    realista: bool = False,
    un_fitxer: bool = False,
) -> int:
    """Crea el llibre i torna les paraules generades (exactes en la variant lorem)."""
    r = random.Random(llavor)
    (arrel / "manuscrit").mkdir(parents=True, exist_ok=True)
    (arrel / "projecte.md").write_text(
        "---\ntitol: Llibre gran\nidioma: ca\nobjectiu: %d\n---\n" % paraules, encoding="utf-8"
    , newline="\n")
    if un_fitxer:
        linies, total = _capitol(r, 1, paraules, realista)
        (arrel / "manuscrit" / "10-llibre.md").write_text("\n".join(linies), encoding="utf-8", newline="\n")
        return total
    total, capitol = 0, 0
    llarg = realista  # un capítol molt llarg, el segon
    while total < paraules:
        capitol += 1
        if llarg and capitol == 2:
            mida = paraules // 10
        else:
            mida = r.randint(1500, 3600)
        linies, fet = _capitol(r, capitol, mida, realista)
        total += fet
        nom = arrel / "manuscrit" / f"{capitol * 10}-capitol-{capitol}.md"
        nom.write_text("\n".join(linies), encoding="utf-8", newline="\n")
    if realista:
        for grup, noms in (("personatges", PERSONATGES), ("llocs", LLOCS)):
            (arrel / grup).mkdir(exist_ok=True)
            for nom in noms:
                fitxa = f"---\nid: {r.getrandbits(32):08x}\ntipus: {grup[:-1]}\n---\n\n{paragraf_realista(r)}\n"
                (arrel / grup / (nom.lower().replace(" ", "-") + ".md")).write_text(fitxa, encoding="utf-8", newline="\n")
    return total


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opcions = {a for a in sys.argv[1:] if a.startswith("--")}
    if not args:
        sys.exit(__doc__)
    desti = Path(args[0])
    objectiu = int(args[1]) if len(args) > 1 else 160_000
    n = genera(desti, objectiu, realista="--realista" in opcions, un_fitxer="--un-fitxer" in opcions)
    print(n, "paraules a", desti)
