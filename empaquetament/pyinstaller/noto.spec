# Recepta de PyInstaller per a Linux i Windows (la mateixa als dos sistemes).
#
#   python empaquetament/pyinstaller/icona.py build/icona
#   pyinstaller --noconfirm --distpath dist --workpath build/pyinstaller empaquetament/pyinstaller/noto.spec
#
# Resultat: dist/noto/ amb l'executable `noto` (o `noto.exe`) i les biblioteques.

import re
import sys
from pathlib import Path

ARREL = Path(SPECPATH).resolve().parents[1]
ICONA = ARREL / "build" / "icona" / "noto.ico"

# Mòduls de Qt que Noto no fa servir: fora, perquè el paquet sigui més petit.
EXCLOSOS = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtConcurrent", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtUiTools", "PySide6.QtXml", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "tkinter", "unittest", "pydoc",
]
# QtDBus: a Linux, *Mostra al gestor de fitxers* (noto/ui/gestor_fitxers.py, que l'importa dins
# d'una funció i PyInstaller no el veuria); a Windows no cal.
ADDICIONALS = ["PySide6.QtSvg"]
if sys.platform == "win32":
    EXCLOSOS.append("PySide6.QtDBus")
else:
    ADDICIONALS.append("PySide6.QtDBus")

a = Analysis(
    [str(ARREL / "empaquetament" / "pyinstaller" / "noto_gui.py")],
    pathex=[str(ARREL)],
    # LICENSE: la GPL demana que el text de la llicència vagi amb el programa.
    # noto/locale: les traduccions de la interfície (els .mo; P12).
    datas=[(str(ARREL / "noto" / "dades"), "noto/dades"), (str(ARREL / "noto" / "locale"), "noto/locale"),
           (str(ARREL / "LICENSE"), ".")],
    hiddenimports=ADDICIONALS,
    excludes=EXCLOSOS,
    noarchive=False,
)
pyz = PYZ(a.pure)


def dades_de_versio():
    """A Windows, les dades de versió de noto.exe (Propietats → Detalls): un executable sense
    autor ni producte sembla més sospitós als antivirus. La versió és la de noto/__init__.py."""
    if sys.platform != "win32":
        return None
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
    )
    text = (ARREL / "noto" / "__init__.py").read_text(encoding="utf-8")
    versio = re.search(r'__version__ = "([^"]+)"', text).group(1)
    xifres = tuple(int(x) for x in re.findall(r"\d+", versio)[:3]) + (0,)
    camps = {
        "CompanyName": "asolans",
        "FileDescription": "Noto: escriure, organitzar llibres i fer recerca",
        "FileVersion": versio,
        "InternalName": "noto",
        "LegalCopyright": "GPL-3.0-or-later",
        "OriginalFilename": "noto.exe",
        "ProductName": "Noto",
        "ProductVersion": versio,
    }
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=xifres, prodvers=xifres),
        kids=[
            StringFileInfo([StringTable("040304B0", [StringStruct(k, v) for k, v in camps.items()])]),
            VarFileInfo([VarStruct("Translation", [0x0403, 1200])]),
        ],
    )


exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="noto",
    console=False,
    upx=False,  # comprimit amb UPX, els antivirus el marquen més sovint
    version=dades_de_versio(),
    icon=str(ICONA) if sys.platform == "win32" and ICONA.exists() else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="noto")
