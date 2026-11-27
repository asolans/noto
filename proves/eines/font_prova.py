"""Genera una font TrueType mínima per a les proves, sense dependències.

Totes les lletres fan `AVANC` unitats d'amplada (de `UNITATS` per em) i no
tenen contorn: només serveix per mesurar. El camp `xAvgCharWidth` de la taula
OS/2 es pot posar a un valor que no tingui res a veure amb les lletres, com fan
algunes fonts reals (SF Pro Display el té tres vegades més ample que el text):
`QFontMetrics.averageCharWidth()` el llegeix tal qual.
"""

from __future__ import annotations

import struct

UNITATS = 1000
AVANC = 500
CARACTERS = list(range(0x20, 0x7F)) + list(range(0xA0, 0x180))


def _suma(dades: bytes) -> int:
    dades += b"\0" * (-len(dades) % 4)
    return sum(struct.unpack(f">{len(dades) // 4}I", dades)) & 0xFFFFFFFF


def _nom(familia: str) -> bytes:
    noms = {1: familia, 2: "Regular", 3: familia, 4: familia, 6: familia.replace(" ", "")}
    registres, cadenes = b"", b""
    for ident, text in noms.items():
        t = text.encode("utf-16-be")
        registres += struct.pack(">6H", 3, 1, 0x409, ident, len(t), len(cadenes))
        cadenes += t
    return struct.pack(">3H", 0, len(noms), 6 + 12 * len(noms)) + registres + cadenes


def _cmap() -> bytes:
    # Format 4: un segment per cada tram de caràcters seguits, i el final 0xFFFF.
    trams, inici = [], CARACTERS[0]
    for anterior, c in zip(CARACTERS, CARACTERS[1:] + [None]):
        if c != anterior + 1:
            trams.append((inici, anterior))
            inici = c
    trams.append((0xFFFF, 0xFFFF))
    finals, inicis, deltes, glif = [], [], [], 1
    for a, b in trams:
        inicis.append(a)
        finals.append(b)
        deltes.append(1 if a == 0xFFFF else (glif - a) & 0xFFFF)
        glif += b - a + 1
    n = len(trams)
    cos = struct.pack(f">{n}H", *finals) + b"\0\0" + struct.pack(f">{n}H", *inicis)
    cos += struct.pack(f">{n}H", *deltes) + struct.pack(f">{n}H", *([0] * n))
    taula = struct.pack(">7H", 4, 14 + len(cos), 0, 2 * n, 0, 0, 0) + cos
    return struct.pack(">2H", 0, 1) + struct.pack(">2HI", 3, 1, 12) + taula


def font(familia: str = "Noto Prova", mitjana: int = AVANC) -> bytes:
    """Els bytes d'un fitxer .ttf. `mitjana` és el `xAvgCharWidth` que declara."""
    glifs = len(CARACTERS) + 1  # el 0 és .notdef
    taules = {
        "OS/2": struct.pack(
            ">HhHHH10h h10sIIII4sHHHhhhHHII hhHHH",
            4, mitjana, 400, 5, 0, *([0] * 10), 0, b"\0" * 10, 1, 0, 0, 0, b"NOTO",
            0x40, CARACTERS[0], CARACTERS[-1], 800, -200, 0, 800, 200, 1, 0,
            500, 700, 0, 0x20, 0,
        ),
        "cmap": _cmap(),
        "glyf": b"\0" * 4,
        "head": struct.pack(
            ">IIIIHHqqhhhhHHhhh", 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0x000B,
            UNITATS, 0, 0, 0, -200, AVANC, 800, 0, 8, 2, 0, 0,
        ),
        "hhea": struct.pack(
            ">Ihhh H hhh hhh hhhh hH", 0x00010000, 800, -200, 0, AVANC, 0, 0, AVANC,
            1, 0, 0, 0, 0, 0, 0, 0, glifs,
        ),
        "hmtx": struct.pack(">hh", AVANC, 0) * glifs,
        "loca": struct.pack(f">{glifs + 1}H", *([0] * (glifs + 1))),
        "maxp": struct.pack(">IH13H", 0x00010000, glifs, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
        "name": _nom(familia),
        "post": struct.pack(">IIhhIIIII", 0x00030000, 0, -100, 50, 0, 0, 0, 0, 0),
    }
    n = len(taules)
    potencia = 1 << (n.bit_length() - 1)
    capcalera = struct.pack(">IHHHH", 0x00010000, n, 16 * potencia, potencia.bit_length() - 1, 16 * (n - potencia))
    directori, cos, desplacament = b"", b"", 12 + 16 * n
    for etiqueta in sorted(taules):
        dades = taules[etiqueta]
        directori += struct.pack(">4sIII", etiqueta.encode("ascii"), _suma(dades), desplacament + len(cos), len(dades))
        cos += dades + b"\0" * (-len(dades) % 4)
    fitxer = bytearray(capcalera + directori + cos)
    # checkSumAdjustment de la taula head, perquè el fitxer sencer sumi 0xB1B0AFBA.
    for i in range(n):
        etiqueta, _, posicio, _ = struct.unpack_from(">4sIII", fitxer, 12 + 16 * i)
        if etiqueta == b"head":
            inici_head = posicio
    struct.pack_into(">I", fitxer, inici_head + 8, (0xB1B0AFBA - _suma(bytes(fitxer))) & 0xFFFFFFFF)
    return bytes(fitxer)
