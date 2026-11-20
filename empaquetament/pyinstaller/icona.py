"""Genera `noto.ico` (Windows) i `noto.png` a partir de `noto/dades/noto.svg` amb Qt.

Ús:  python empaquetament/pyinstaller/icona.py <carpeta-de-sortida>
"""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ARREL = Path(__file__).resolve().parents[2]


def genera(sortida: Path) -> None:
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    sortida.mkdir(parents=True, exist_ok=True)
    svg = QSvgRenderer(str(ARREL / "noto" / "dades" / "noto.svg"))
    imatge = QImage(256, 256, QImage.Format.Format_ARGB32)
    imatge.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imatge)
    svg.render(pintor)
    pintor.end()
    for nom in ("noto.png", "noto.ico"):
        if not imatge.save(str(sortida / nom)):
            raise SystemExit(f"no s'ha pogut escriure {nom}")


if __name__ == "__main__":
    genera(Path(sys.argv[1]))
