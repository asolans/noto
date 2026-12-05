"""Deixa a una carpeta amb PySide6 i shiboken6 (les rodes de PyPI desempaquetades) només
el que fa servir Noto (`02 - Empaquetament.md`, *Linux: paquet .deb autònom*).

    python3 empaquetament/deb/poda_pyside.py <carpeta>

Es conserven els mòduls de MODULS, els connectors de CONNECTORS, les traduccions de
qtbase i les biblioteques de Qt que tot això necessita (DT_NEEDED, amb `readelf`); la
resta (QML, Quick, Designer, les eines…) s'esborra. Un mòdul de Qt nou que faci servir
Noto s'ha d'afegir a MODULS.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MODULS = ("QtCore", "QtGui", "QtWidgets", "QtSvg", "QtDBus")

# Carpetes de Qt/plugins/ senceres, o només alguns fitxers.
CONNECTORS: dict[str, tuple[str, ...] | None] = {
    "platforms": ("libqxcb.so", "libqwayland.so", "libqoffscreen.so", "libqminimal.so"),
    "platformthemes": None,
    "platforminputcontexts": ("libcomposeplatforminputcontextplugin.so",
                              "libibusplatforminputcontextplugin.so"),
    "imageformats": ("libqgif.so", "libqico.so", "libqjpeg.so", "libqsvg.so",
                     "libqtiff.so", "libqwebp.so"),
    "iconengines": None,
    "xcbglintegrations": None,
    "wayland-decoration-client": None,
    "wayland-graphics-integration-client": None,
    "wayland-shell-integration": None,
}

# Fitxers de PySide6/ que no són mòduls ni biblioteques i que es conserven.
PYSIDE_PYTHON = ("__init__.py", "_config.py", "_git_pyside_version.py", "py.typed",
                 "PySide6_Essentials.json", "support")
SHIBOKEN_FORA = ("include", "lib")


def necessaries(fitxer: Path) -> list[str]:
    # LC_ALL=C: readelf tradueix «Shared library».
    sortida = subprocess.run(["readelf", "-d", str(fitxer)], check=True,
                             env={**os.environ, "LC_ALL": "C"},
                             capture_output=True, text=True).stdout
    return re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", sortida)


def esborra(cami: Path) -> None:
    if cami.is_dir() and not cami.is_symlink():
        shutil.rmtree(cami)
    else:
        cami.unlink()


def poda(carpeta: Path) -> None:
    pyside = carpeta / "PySide6"
    qt = pyside / "Qt"

    # -- Connectors.
    for sub in (qt / "plugins").iterdir():
        triats = CONNECTORS.get(sub.name, ())
        if triats is None:
            continue
        for fitxer in sub.iterdir():
            if fitxer.name not in triats:
                esborra(fitxer)
        if not any(sub.iterdir()):
            sub.rmdir()

    # -- PySide6: els mòduls triats i el que és Python.
    for fitxer in pyside.iterdir():
        nom = fitxer.name
        if nom == "Qt" or nom in PYSIDE_PYTHON:
            continue
        if nom.startswith("libpyside6"):
            continue  # es decideix amb les dependències
        if nom.endswith(".abi3.so") and nom.removesuffix(".abi3.so") in MODULS:
            continue
        esborra(fitxer)
    for nom in SHIBOKEN_FORA:
        if (carpeta / "shiboken6" / nom).exists():
            esborra(carpeta / "shiboken6" / nom)

    # -- Qt: fora el que no és lib, plugins ni les traduccions de qtbase.
    for sub in qt.iterdir():
        if sub.name not in ("lib", "plugins", "translations"):
            esborra(sub)
    for fitxer in (qt / "translations").iterdir():
        if not fitxer.name.startswith("qtbase_"):
            esborra(fitxer)

    # -- Biblioteques: les que necessiten, directament o no, els mòduls i els connectors.
    disponibles = {f.name: f for f in (qt / "lib").iterdir() if ".so" in f.name}
    disponibles |= {f.name: f for f in pyside.glob("libpyside6*")}
    disponibles |= {f.name: f for f in (carpeta / "shiboken6").glob("libshiboken6*")}
    pendents = [f for f in pyside.glob("*.abi3.so")]
    pendents += [f for f in (qt / "plugins").rglob("*.so")]
    calen: set[str] = set()
    while pendents:
        for nom in necessaries(pendents.pop()):
            if nom in disponibles and nom not in calen:
                calen.add(nom)
                pendents.append(disponibles[nom])
    for nom, fitxer in disponibles.items():
        if nom not in calen and fitxer.parent != carpeta / "shiboken6":
            esborra(fitxer)
    for sub in list((qt / "lib").iterdir()):
        if sub.is_dir():
            esborra(sub)


if __name__ == "__main__":
    poda(Path(sys.argv[1]))
