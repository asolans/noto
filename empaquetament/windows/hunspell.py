"""Hunspell per a Windows: la DLL i les que necessita, dels paquets oficials de MSYS2 (UCRT64).

    python empaquetament/windows/hunspell.py <carpeta>

Baixa els paquets (només la primera vegada: es guarden a build/msys2/), en
comprova el SHA-256 i deixa a <carpeta> les quatre DLL i, a
<carpeta>/llicencies-hunspell/, els fitxers de llicència. El criden
construeix.ps1 (al paquet, al costat de les biblioteques de Python, on el busca
noto/nucli/corrector.py) i el CI de Windows.

Necessita el mòdul `zstandard` (els paquets són .tar.zst).

`libhunspell-1.7-0.dll` necessita `libstdc++-6.dll` i `libgcc_s_seh-1.dll`, i
aquestes, `libwinpthread-1.dll`; la resta (UCRT) ja és a Windows 10 i 11. Per
actualitzar-les, cal canviar els noms i els SHA-256 de PAQUETS (vegeu
https://repo.msys2.org/mingw/ucrt64/) i tornar a comprovar les dependències.
Llicències: Hunspell, MPL-1.1, GPL-2.0-or-later o LGPL-2.1-or-later; libgcc i
libstdc++, GPL-3.0 amb l'excepció de la biblioteca d'execució de GCC;
libwinpthread, MIT i ZPL.
"""

from __future__ import annotations

import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

REPOSITORI = "https://repo.msys2.org/mingw/ucrt64/"
PAQUETS = {
    "mingw-w64-ucrt-x86_64-hunspell-1.7.5-3-any.pkg.tar.zst":
        "4ea3ef8d2d29fc90653b167bd31b400596ceb9d10aa3580866d4e07222d4da2d",
    "mingw-w64-ucrt-x86_64-libstdc++-16.2.0-7-any.pkg.tar.zst":
        "4dd4b216b0e92ffa160127dd50620372609e98cb219ff1c5dcb9b3fbfe153253",
    "mingw-w64-ucrt-x86_64-libgcc-16.2.0-7-any.pkg.tar.zst":
        "bc0ae31c582e0847964b4c8c4b55bb2404a9b7ddce7ebf0b176b6693b76e0c62",
    "mingw-w64-ucrt-x86_64-libwinpthread-14.0.0.r598.ge3d18511f-1-any.pkg.tar.zst":
        "c35d6be83d141c8cfbb61f1637dd4b53aac8f5562d766aa26d0741c40bad4e4d",
}
DLL = ["libhunspell-1.7-0.dll", "libstdc++-6.dll", "libgcc_s_seh-1.dll", "libwinpthread-1.dll"]
MEMORIA = Path(__file__).resolve().parents[2] / "build" / "msys2"


def paquet(nom: str, sha256: str) -> bytes:
    cami = MEMORIA / nom
    if not cami.is_file():
        MEMORIA.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(REPOSITORI + nom, timeout=120) as r:
            cami.write_bytes(r.read())
    dades = cami.read_bytes()
    if hashlib.sha256(dades).hexdigest() != sha256:
        cami.unlink()
        raise SystemExit(f"{nom}: el SHA-256 no és el que s'esperava")
    return dades


def extreu(dades: bytes, desti: Path, llicencies: Path) -> list[str]:
    import zstandard

    trobades = []
    tar = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(dades))
    with tarfile.open(fileobj=tar, mode="r|") as t:
        for membre in t:
            if not membre.isfile():
                continue
            nom = membre.name.rsplit("/", 1)[-1]
            if membre.name.startswith("ucrt64/bin/") and nom in DLL:
                (desti / nom).write_bytes(t.extractfile(membre).read())
                trobades.append(nom)
            elif membre.name.startswith("ucrt64/share/licenses/"):
                relatiu = Path(*membre.name.split("/")[3:])  # <paquet>/<fitxer>
                (llicencies / relatiu).parent.mkdir(parents=True, exist_ok=True)
                (llicencies / relatiu).write_bytes(t.extractfile(membre).read())
    return trobades


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__.splitlines()[2].strip())
    desti = Path(sys.argv[1])
    llicencies = desti / "llicencies-hunspell"
    desti.mkdir(parents=True, exist_ok=True)
    llicencies.mkdir(exist_ok=True)
    trobades = []
    for nom, sha256 in PAQUETS.items():
        trobades += extreu(paquet(nom, sha256), desti, llicencies)
    falten = set(DLL) - set(trobades)
    if falten:
        raise SystemExit(f"Falten DLL: {', '.join(sorted(falten))}")
    print(f"Hunspell a {desti}: {', '.join(DLL)}")


if __name__ == "__main__":
    main()
