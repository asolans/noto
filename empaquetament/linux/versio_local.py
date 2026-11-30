"""Versió d'una instal·lació local, entre dues versions publicades.

    python3 versio_local.py calcula            escriu noto/_versio_local.py i la diu
    python3 versio_local.py metainfo <fitxer>  hi afegeix la versió local (dins del Flatpak)

La versió és la de la darrera etiqueta `vX.Y.Z` més el nombre de commits que s'hi han
fet al damunt: tres commits després de `v0.11.0`, 0.11.3. Si el paquet porta canvis
sense commit, s'hi afegeix `+canvis` (`02 - Empaquetament.md`, *Versions locals*).
"""

import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ARREL = Path(__file__).resolve().parents[2]
FITXER = ARREL / "noto" / "_versio_local.py"
# El que va dins del paquet: un canvi aquí sense commit fa la versió `+canvis`.
DINS_DEL_PAQUET = ["noto", "empaquetament", "pyproject.toml"]


def git(*args):
    return subprocess.run(["git", *args], cwd=ARREL, check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


def calcula():
    descripcio = git("describe", "--tags", "--long", "--match", "v[0-9]*")
    m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)-(\d+)-g[0-9a-f]+", descripcio)
    if not m:
        sys.exit(f"etiqueta inesperada: {descripcio}")
    major, menor, pedac, commits = map(int, m.groups())
    versio = f"{major}.{menor}.{pedac + commits}"
    if git("status", "--porcelain", "--", *DINS_DEL_PAQUET):
        versio += "+canvis"
    FITXER.write_text(
        '"""Generat per empaquetament/linux/versio_local.py: no es puja."""\n\n'
        f'VERSIO = "{versio}"\n', encoding="utf-8", newline="\n")
    return versio


def metainfo(cami):
    if not FITXER.exists():
        return
    versio = re.search(r'VERSIO = "([^"]+)"', FITXER.read_text(encoding="utf-8")).group(1)
    cami = Path(cami)
    text = cami.read_text(encoding="utf-8")
    linia = f'<release version="{versio}" date="{date.today().isoformat()}"/>'
    text = re.sub(r"(<releases>\n)(\s*)", lambda m: f"{m.group(1)}{m.group(2)}{linia}\n{m.group(2)}",
                  text, count=1)
    cami.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["calcula"]:
        print(calcula())
    elif len(sys.argv) == 3 and sys.argv[1] == "metainfo":
        metainfo(sys.argv[2])
    else:
        sys.exit(__doc__)
