"""Utilitats comunes de les proves."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

DADES = Path(__file__).parent / "dades"
FABULA_LOREM = DADES / "fabula-lorem"


class AmbCopia(unittest.TestCase):
    """Cada prova treballa sobre una còpia del projecte de prova."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.projecte = self.tmp / "fabula-lorem"
        shutil.copytree(FABULA_LOREM, self.projecte, symlinks=True)

    def tearDown(self):
        self._tmp.cleanup()


def escriu_epub(cami: Path, capitols: list[str], imatges: dict[str, bytes] | None = None,
                xifrats: tuple[str, ...] = (), opf: str = "OEBPS/content.opf", nav: str | None = None,
                ncx: str | None = None) -> Path:
    """Un EPUB petit: `capitols` és el cos XHTML de cada document de l'ordre de lectura
    (`OEBPS/cap1.xhtml`…); `imatges`, fitxers de `OEBPS/` (`img/foto.png`: dades); `xifrats`,
    els camins que `META-INF/encryption.xml` diu xifrats; `nav`, el cos de `nav.xhtml` (EPUB 3), i
    `ncx`, el `navMap` de `toc.ncx` (EPUB 2)."""
    import zipfile
    imatges = imatges or {}
    base = opf.rpartition("/")[0]
    prefix = base + "/" if base else ""
    items = "".join(f'<item id="c{i}" href="cap{i}.xhtml" media-type="application/xhtml+xml"/>'
                    for i in range(1, len(capitols) + 1))
    items += "".join(f'<item id="i{n}" href="{nom}" media-type="image/png"/>' for n, nom in enumerate(imatges))
    if nav is not None:
        items += '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
    if ncx is not None:
        items += '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
    spine = "".join(f'<itemref idref="c{i}"/>' for i in range(1, len(capitols) + 1))
    with zipfile.ZipFile(cami, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0"?><container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   f'<rootfile full-path="{opf}" media-type="application/oebps-package+xml"/>'
                   '</rootfiles></container>')
        z.writestr(opf, '<?xml version="1.0" encoding="utf-8"?>'
                        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
                        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Prova</dc:title>'
                        f'</metadata><manifest>{items}</manifest><spine{' toc="ncx"' if ncx is not None else ''}>'
                        f'{spine}</spine></package>')
        for i, cos in enumerate(capitols, 1):
            z.writestr(f"{prefix}cap{i}.xhtml",
                       '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml">'
                       f'<head><title>Cap {i}</title><style>p {{ color: red }}</style></head>'
                       f'<body>{cos}</body></html>')
        if nav is not None:
            z.writestr(f"{prefix}nav.xhtml",
                       '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
                       f'xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Índex</title></head><body>{nav}'
                       '</body></html>')
        if ncx is not None:
            z.writestr(f"{prefix}toc.ncx", '<?xml version="1.0" encoding="utf-8"?>'
                       f'<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><navMap>{ncx}'
                       '</navMap></ncx>')
        for nom, dades in imatges.items():
            z.writestr(prefix + nom, dades)
        if xifrats:
            refs = "".join(f'<EncryptedData xmlns="http://www.w3.org/2001/04/xmlenc#"><CipherData>'
                           f'<CipherReference URI="{c}"/></CipherData></EncryptedData>' for c in xifrats)
            z.writestr("META-INF/encryption.xml",
                       f'<encryption xmlns="urn:oasis:names:tc:opendocument:xmlns:container">{refs}</encryption>')
    return cami
