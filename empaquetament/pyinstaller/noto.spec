# Recepta de PyInstaller per a Linux i Windows (la mateixa als dos sistemes).
#
#   python empaquetament/pyinstaller/icona.py build/icona
#   pyinstaller --noconfirm --distpath dist --workpath build/pyinstaller empaquetament/pyinstaller/noto.spec
#
# Resultat: dist/noto/ amb l'executable `noto` (o `noto.exe`) i les biblioteques.

import sys
from pathlib import Path

ARREL = Path(SPECPATH).resolve().parents[1]
ICONA = ARREL / "build" / "icona" / "noto.ico"

# Mòduls de Qt que Noto no fa servir: fora, perquè el paquet sigui més petit.
EXCLOSOS = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtConcurrent", "PySide6.QtDBus", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtUiTools", "PySide6.QtXml", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "tkinter", "unittest", "pydoc",
]

a = Analysis(
    [str(ARREL / "empaquetament" / "pyinstaller" / "noto_gui.py")],
    pathex=[str(ARREL)],
    # LICENSE: la GPL demana que el text de la llicència vagi amb el programa.
    datas=[(str(ARREL / "noto" / "dades"), "noto/dades"), (str(ARREL / "LICENSE"), ".")],
    hiddenimports=["PySide6.QtSvg"],
    excludes=EXCLOSOS,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="noto",
    console=False,
    icon=str(ICONA) if sys.platform == "win32" and ICONA.exists() else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="noto")
