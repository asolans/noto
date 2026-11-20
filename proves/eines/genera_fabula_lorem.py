"""Genera el projecte Fàbula de prova `proves/dades/fabula-lorem/`.

El projecte és sintètic (lorem ipsum) i segueix l'annex A dels principis.
Cada fitxer hi és per provar un cas concret; el comentari de cada entrada
diu quin. Els fitxers s'escriuen en bytes, perquè alguns porten CRLF.

Ús:  python3 proves/eines/genera_fabula_lorem.py [carpeta-de-destí]
"""

from __future__ import annotations

import sys
from pathlib import Path

ARREL_PER_DEFECTE = Path(__file__).resolve().parents[1] / "dades" / "fabula-lorem"

# (camí relatiu, contingut, salt de línia)
FITXERS: list[tuple[str, str, str]] = [
    # Dades del projecte: comentari i clau desconeguda que s'han de conservar.
    ("projecte.md", """\
---
titol: Lorem ipsum
autor: Autoria de prova
idioma: ca
objectiu: 80000
data-limit: 2027-06-30
estats: [esborrany, revisat, final]
# comentari que s'ha de conservar
clau-desconeguda: es conserva tal com és
---

Projecte de prova per a Noto. Lorem ipsum dolor sit amet, consectetur
adipiscing elit, sed do eiusmod tempor incididunt ut labore.
""", "\n"),

    # Prefix d'un sol dígit: ha d'anar abans de 10- (ordre natural). Sense escenes.
    ("manuscrit/5-proleg.md", """\
---
id: 0a1b2c3d
titol: Pròleg
estat: final
---

Lorem ipsum dolor sit amet, [[Anna Puig]] consectetur adipiscing elit. Sed do
eiusmod tempor incididunt ut labore et dolore magna aliqua.
""", "\n"),

    # Capítol complet: metadades, escenes amb metadades, enllaços amb text i
    # per àlies, CriticMarkup, nota de treball i nota al peu.
    ("manuscrit/10-lorem-ipsum.md", """\
---
id: c3f09a1e
titol: Lorem ipsum
estat: revisat
pov: Anna
lloc: Mas Roig
data: 1936-07-18
personatges: [Anna, Neus]
sinopsi: L'Anna arriba al mas i troba el pou tapat.
objectiu: 4000
---

# Lorem ipsum

### Dolor sit amet
<!-- pov: Neus; lloc: El pou; data: 1936-07-19; estat: esborrany -->

Lorem ipsum dolor sit amet, consectetur adipiscing elit. [[Neus Roig|La Neus]]
sed do eiusmod tempor {++incididunt++} ut labore {--et dolore--} magna
{~~aliqua~>aliquam~~}. {>>Revisar aquesta frase.<<}

Ut enim ad minim veniam, %%nota de treball que no compta%% quis nostrud
[[el pou]] exercitation.[^1]

### Consectetur
<!-- personatges: Anna, Neus; sinopsi: Una escena sense pov propi -->

Duis aute irure dolor in reprehenderit [[La Puig]] in voluptate velit esse.
{==Cillum dolore==} eu fugiat nulla pariatur. [[aigua subterrania]]

[^1]: Excepteur sint occaecat cupidatat non proident.
""", "\n"),

    # CRLF, capítol tancat, títol entre cometes, llista en bloc, comentari al
    # final d'una línia, estructura niada (es respecta, no s'interpreta), bloc
    # de codi amb coses que no són escenes ni enllaços, codi en línia.
    ("manuscrit/20-dolor-sit.md", """\
---
id: 7e4d2b90
titol: "Dolor: sit amet"
estat: final
tancat: si
personatges:
  - Anna
  - Neus
etiquetes: [prova, crlf]   # comentari al final de la línia
extra:
  niat: no s'interpreta
  altre: tampoc
---

### Sed ut perspiciatis
<!-- estat: revisat -->

Sed ut perspiciatis unde omnis iste natus error sit voluptatem.
[[Mas Roig#Història]]

```
### això no és una escena
[[Això no és un enllaç]]
```

Nemo enim ipsam voluptatem `[[tampoc]]` quia voluptas sit aspernatur.
""", "\r\n"),

    # Sense `titol:` (el títol surt del `##`), estat fora de la llista, text
    # abans de la primera escena, comentari que no és de metadades, enllaç
    # trencat, etiqueta niada, data parcial, apòstrofs i guions.
    ("manuscrit/30-consectetur.md", """\
---
id: 5f6a7b8c
estat: corregint
---

## Consectetur adipiscing

Text abans de la primera escena. Lorem ipsum dolor.

### Ut enim
<!-- aquest comentari no és de metadades -->

Ut enim ad minima veniam, quis nostrum exercitationem [[Inexistent]] ullam
corporis. #etiqueta/niada

### Quis autem
<!-- pov: Anna; data: 1936-08 -->

Quis autem vel eum iure reprehenderit qui in ea voluptate velit esse quam
nihil molestiae. L'Anna i la Neus, per-què no?
""", "\n"),

    # Sense capçalera ni títol: el títol surt del nom del fitxer. Sense `id:`.
    ("manuscrit/40-sense-capcalera.md", """\
At vero eos et accusamus et iusto odio dignissimos ducimus qui blanditiis.
""", "\n"),

    # Fitxers que s'han d'ignorar dins d'un grup.
    ("manuscrit/.ocult.md", "Fitxer amb punt: s'ignora.\n", "\n"),
    ("manuscrit/notes.txt", "No és .md: s'ignora.\n", "\n"),

    # Fitxes.
    ("personatges/anna-puig.md", """\
---
id: a1a1a1a1
tipus: personatge
alies: [Anna, La Puig]
etiquetes: [protagonista]
---

# Anna Puig

Lorem ipsum dolor sit amet. Germana de [[Neus Roig]].
""", "\n"),
    ("personatges/neus-roig.md", """\
---
id: b2b2b2b2
titol: Neus Roig
tipus: personatge
alies:
  - Neus
---

Consectetur adipiscing elit. Viu al [[Mas Roig]].
""", "\n"),
    ("personatges/secundaris/ignorat.md", "Subcarpeta dins d'un grup: s'ignora.\n", "\n"),
    ("llocs/mas-roig.md", """\
---
id: c3c3c3c3
titol: Mas Roig
tipus: lloc
---

## Història

Sed ut perspiciatis unde omnis iste natus error.
""", "\n"),
    # `aliases` a la manera d'Obsidian.
    ("llocs/el-pou.md", """\
---
id: d4d4d4d4
titol: El pou
tipus: lloc
aliases:
  - Pou vell
---

Nemo enim ipsam voluptatem quia voluptas sit.
""", "\n"),
    ("recerca/aigua-subterrania.md", """\
---
id: e5e5e5e5
titol: Aigua subterrània
tipus: font
etiquetes: [hidrologia]
---

Neque porro quisquam est, qui dolorem ipsum quia dolor sit amet.
""", "\n"),
    # Fitxa sense capçalera.
    ("notes/idees.md", """\
# Idees

- Lorem ipsum per al capítol tres.
- Dolor sit amet per al final.
""", "\n"),

    # Plantilles: no són capítols ni fitxes.
    ("plantilles/capitol.md", """\
---
titol: {{titol}}
estat: esborrany
---

""", "\n"),

    # Carpetes amb punt: no es llegeixen com a contingut. Les instantànies
    # segueixen el nom que fa servir Fàbula: `nom.AAAAMMDD-HHMMSS.md`.
    # El diari és coherent amb el total del projecte (174 paraules).
    (".versions/manuscrit/10-lorem-ipsum.20261101-120000.md", """\
---
id: c3f09a1e
titol: Lorem ipsum
---

Versió antiga.
""", "\n"),
    (".paperera/20261101-120000-esborrany-vell.md", "Esborrany retirat.\n", "\n"),
    (".fabula/diari.csv", "2026-11-18,0,120\n2026-11-19,120,174\n", "\n"),
    (".fabula/sincronitzacio.json", '{"no": "es toca"}\n', "\n"),
]


def genera(arrel: Path = ARREL_PER_DEFECTE) -> Path:
    for relatiu, text, salt in FITXERS:
        desti = arrel / relatiu
        desti.parent.mkdir(parents=True, exist_ok=True)
        desti.write_bytes(text.replace("\n", salt).encode("utf-8"))
    return arrel


if __name__ == "__main__":
    print(genera(Path(sys.argv[1]) if len(sys.argv) > 1 else ARREL_PER_DEFECTE))
