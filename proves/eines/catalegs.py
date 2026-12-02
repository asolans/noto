"""Catàlegs de traducció de la interfície (P12), sense cap dependència (P13).

    python3 proves/eines/catalegs.py actualitza [idioma…]   # treu els textos, posa al dia els .po i compila
    python3 proves/eines/catalegs.py compila                # només compila els .po en .mo
    python3 proves/eines/catalegs.py estat                  # quants textos falten per traduir
    python3 proves/eines/catalegs.py falten <idioma>        # els textos per traduir, amb el número

Els textos són els literals de `_("…")`, `N_("…")` i `ngettext("…", "…", n)` del codi de
`noto/`. Cada idioma té `noto/locale/<idioma>/LC_MESSAGES/noto.po` (el que es tradueix, a
git) i `noto.mo` (el compilat, també a git, perquè els paquets no l'hagin de fer). Un text
nou entra al .po sense traduir (a la interfície surt en català); un que ja no hi és, en surt.
"""

from __future__ import annotations

import ast
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

ARREL = Path(__file__).resolve().parents[2]
CODI = ARREL / "noto"
LOCALE = CODI / "locale"
DOMINI = "noto"
FUNCIONS = ("_", "N_", "ngettext")
PLURALS = {"es": "nplurals=2; plural=(n != 1);", "en": "nplurals=2; plural=(n != 1);"}


@dataclass
class Entrada:
    msgid: str
    plural: str | None = None
    msgstr: list[str] = field(default_factory=lambda: [""])
    fitxers: list[str] = field(default_factory=list)
    comentaris: list[str] = field(default_factory=list)  # «# …» del traductor, es conserven
    fuzzy: bool = False

    @property
    def clau(self) -> tuple[str, str | None]:
        return (self.msgid, self.plural)

    @property
    def traduida(self) -> bool:
        return not self.fuzzy and all(self.msgstr)


# -- Treure els textos del codi

def _literal(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def extreu(arrel: Path = CODI) -> tuple[list[Entrada], list[str]]:
    """Les entrades del codi, en l'ordre en què surten, i els avisos (crides amb un text que no
    és un literal, que no es poden traduir: `_(f"…")`)."""
    entrades: dict[tuple, Entrada] = {}
    avisos = []
    for f in sorted(arrel.rglob("*.py")):
        relatiu = f.relative_to(ARREL).as_posix()
        crides = [n for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCIONS]
        for node in sorted(crides, key=lambda n: (n.lineno, n.col_offset)):
            if not node.args:
                continue
            if node.func.id == "ngettext":
                if len(node.args) < 2:
                    continue
                singular, plural = _literal(node.args[0]), _literal(node.args[1])
                if singular is None or plural is None:
                    avisos.append(f"{relatiu}:{node.lineno}: ngettext sense literals")
                    continue
                e = Entrada(singular, plural, ["", ""])
            else:
                text = _literal(node.args[0])
                if text is None:
                    if isinstance(node.args[0], ast.JoinedStr) or node.func.id == "N_":
                        avisos.append(f"{relatiu}:{node.lineno}: {node.func.id}() sense un literal")
                    continue  # _(variable): el text ja s'ha marcat amb N_
                e = Entrada(text)
            existent = entrades.setdefault(e.clau, e)
            if relatiu not in existent.fitxers:
                existent.fitxers.append(relatiu)
    return list(entrades.values()), avisos


def textos_en_importar(arrel: Path = CODI) -> list[str]:
    """Les crides a `_()` i `ngettext()` que es fan en importar un mòdul (fora d'una funció,
    o a un valor per defecte d'un paràmetre): quedarien en l'idioma d'abans de triar-lo."""
    trobades = []

    def mira(node: ast.AST, relatiu: str, dins: bool) -> None:
        for fill in ast.iter_child_nodes(node):
            if isinstance(fill, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                args = fill.args
                for d in [*args.defaults, *[d for d in args.kw_defaults if d is not None],
                          *getattr(fill, "decorator_list", [])]:
                    mira_expr(d, relatiu)
                mira(fill, relatiu, True)
                continue
            if (not dins and isinstance(fill, ast.Call) and isinstance(fill.func, ast.Name)
                    and fill.func.id in ("_", "ngettext")):
                trobades.append(f"{relatiu}:{fill.lineno}")
            mira(fill, relatiu, dins)

    def mira_expr(expr: ast.AST, relatiu: str) -> None:
        for n in ast.walk(expr):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_", "ngettext"):
                trobades.append(f"{relatiu}:{n.lineno}")

    for f in sorted(arrel.rglob("*.py")):
        mira(ast.parse(f.read_text(encoding="utf-8")), f.relative_to(ARREL).as_posix(), False)
    return trobades


# -- Llegir i escriure .po

def _escapa(text: str) -> str:
    return (text.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t")
            .replace("\r", "\\r").replace("\n", "\\n"))


def _desescapa(text: str) -> str:
    sortida, i = [], 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            seguent = text[i + 1]
            sortida.append({"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}.get(seguent, seguent))
            i += 2
        else:
            sortida.append(c)
            i += 1
    return "".join(sortida)


def _linies_po(clau: str, text: str) -> list[str]:
    """`msgid "…"`, partit pels salts de línia si en té (com fa gettext)."""
    if "\n" not in text[:-1]:
        return [f'{clau} "{_escapa(text)}"']
    trossos = text.splitlines(keepends=True)
    return [f'{clau} ""', *(f'"{_escapa(t)}"' for t in trossos)]


def llegeix_po(cami: Path) -> tuple[str, list[Entrada]]:
    """(capçalera, entrades). La capçalera és el msgstr de l'entrada buida."""
    entrades: list[Entrada] = []
    capcalera = ""
    actual: Entrada | None = None
    camp: tuple[str, int] | None = None
    comentaris: list[str] = []
    fitxers: list[str] = []
    fuzzy = False

    def tanca():
        nonlocal actual, capcalera
        if actual is not None:
            if actual.msgid == "" and actual.plural is None:
                capcalera = actual.msgstr[0]
            else:
                entrades.append(actual)
        actual = None

    for linia in cami.read_text(encoding="utf-8").splitlines():
        linia = linia.strip()
        if not linia:
            tanca()
            camp = None
            continue
        if linia.startswith("#~"):
            continue
        if linia.startswith("#,"):
            fuzzy = "fuzzy" in linia
            continue
        if linia.startswith("#:"):
            fitxers += linia[2:].split()
            continue
        if linia.startswith("#."):
            continue
        if linia.startswith("#"):
            comentaris.append(linia[1:].strip())
            continue
        if linia.startswith("msgid_plural "):
            actual.plural = _desescapa(linia[len("msgid_plural "):].strip()[1:-1])
            actual.msgstr = ["", ""]
            camp = ("plural", 0)
        elif linia.startswith("msgid "):
            tanca()
            actual = Entrada(_desescapa(linia[6:].strip()[1:-1]), fitxers=fitxers, comentaris=comentaris, fuzzy=fuzzy)
            comentaris, fitxers, fuzzy = [], [], False
            camp = ("msgid", 0)
        elif linia.startswith("msgstr["):
            n = int(linia[7:linia.index("]")])
            while len(actual.msgstr) <= n:
                actual.msgstr.append("")
            actual.msgstr[n] = _desescapa(linia[linia.index("]") + 1:].strip()[1:-1])
            camp = ("msgstr", n)
        elif linia.startswith("msgstr "):
            actual.msgstr[0] = _desescapa(linia[7:].strip()[1:-1])
            camp = ("msgstr", 0)
        elif linia.startswith('"') and camp is not None:
            tros = _desescapa(linia[1:-1])
            nom, n = camp
            if nom == "msgid":
                actual.msgid += tros
            elif nom == "plural":
                actual.plural += tros
            else:
                actual.msgstr[n] += tros
    tanca()
    return capcalera, entrades


def escriu_po(cami: Path, capcalera: str, entrades: list[Entrada]) -> None:
    linies = ['msgid ""', *_linies_po("msgstr", capcalera)[0:1]]
    if "\n" in capcalera[:-1]:
        linies = ['msgid ""', 'msgstr ""', *(f'"{_escapa(t)}"' for t in capcalera.splitlines(keepends=True))]
    for e in entrades:
        linies.append("")
        linies += [f"# {c}" if c else "#" for c in e.comentaris]
        if e.fitxers:
            linies.append("#: " + " ".join(e.fitxers))
        flags = (["fuzzy"] if e.fuzzy else []) + (["python-brace-format"] if "{" in e.msgid else [])
        if flags:
            linies.append("#, " + ", ".join(flags))
        linies += _linies_po("msgid", e.msgid)
        if e.plural is not None:
            linies += _linies_po("msgid_plural", e.plural)
            for n, s in enumerate(e.msgstr):
                linies += _linies_po(f"msgstr[{n}]", s)
        else:
            linies += _linies_po("msgstr", e.msgstr[0])
    cami.parent.mkdir(parents=True, exist_ok=True)
    cami.write_text("\n".join(linies) + "\n", encoding="utf-8", newline="\n")


def capcalera_nova(idioma: str) -> str:
    return (
        "Project-Id-Version: Noto\n"
        f"Language: {idioma}\n"
        "MIME-Version: 1.0\n"
        "Content-Type: text/plain; charset=UTF-8\n"
        "Content-Transfer-Encoding: 8bit\n"
        f"Plural-Forms: {PLURALS.get(idioma, 'nplurals=2; plural=(n != 1);')}\n"
    )


def fusiona(codi: list[Entrada], existents: list[Entrada]) -> list[Entrada]:
    """Les entrades del codi, amb la traducció i els comentaris que ja tenien."""
    abans = {e.clau: e for e in existents}
    resultat = []
    for e in codi:
        vella = abans.get(e.clau)
        nova = Entrada(e.msgid, e.plural, list(vella.msgstr) if vella else list(e.msgstr), list(e.fitxers),
                       list(vella.comentaris) if vella else [], vella.fuzzy if vella else False)
        resultat.append(nova)
    return resultat


# -- Compilar .mo

def compila_mo(capcalera: str, entrades: list[Entrada]) -> bytes:
    """El .mo de GNU gettext (com `msgfmt`): només les entrades traduïdes i no dubtoses."""
    parelles = {b"": capcalera.encode("utf-8")}
    for e in entrades:
        if not e.traduida:
            continue
        clau = e.msgid.encode("utf-8") + (b"\0" + e.plural.encode("utf-8") if e.plural is not None else b"")
        parelles[clau] = "\0".join(e.msgstr).encode("utf-8")
    claus = sorted(parelles)
    ids = strs = b""
    offsets = []
    for k in claus:
        offsets.append((len(ids), len(k), len(strs), len(parelles[k])))
        ids += k + b"\0"
        strs += parelles[k] + b"\0"
    n = len(claus)
    inici_claus = 7 * 4
    inici_valors = inici_claus + n * 8
    inici_ids = inici_valors + n * 8
    inici_strs = inici_ids + len(ids)
    taula_k, taula_v = [], []
    for o1, l1, o2, l2 in offsets:
        taula_k += [l1, o1 + inici_ids]
        taula_v += [l2, o2 + inici_strs]
    sortida = struct.pack("Iiiiiii", 0x950412DE, 0, n, inici_claus, inici_valors, 0, 0)
    sortida += struct.pack(f"{len(taula_k)}i", *taula_k) + struct.pack(f"{len(taula_v)}i", *taula_v)
    return sortida + ids + strs


def cami_po(idioma: str) -> Path:
    return LOCALE / idioma / "LC_MESSAGES" / f"{DOMINI}.po"


def idiomes() -> list[str]:
    return sorted(p.parent.parent.name for p in LOCALE.glob(f"*/LC_MESSAGES/{DOMINI}.po"))


def compila(idioma: str) -> Path:
    capcalera, entrades = llegeix_po(cami_po(idioma))
    mo = cami_po(idioma).with_suffix(".mo")
    mo.write_bytes(compila_mo(capcalera, entrades))
    return mo


def actualitza(idioma: str) -> tuple[int, int]:
    """Posa al dia el .po de l'idioma (el crea si no hi és) i el compila. Torna (traduïts, total)."""
    codi, _avisos = extreu()
    po = cami_po(idioma)
    capcalera, existents = llegeix_po(po) if po.exists() else (capcalera_nova(idioma), [])
    entrades = fusiona(codi, existents)
    escriu_po(po, capcalera, entrades)
    compila(idioma)
    return sum(e.traduida for e in entrades), len(entrades)


def main(argv: list[str]) -> int:
    ordre = argv[0] if argv else "estat"
    if ordre == "actualitza":
        _codi, avisos = extreu()
        for a in avisos:
            print("avís:", a, file=sys.stderr)
        for idioma in argv[1:] or idiomes():
            fets, total = actualitza(idioma)
            print(f"{idioma}: {fets} de {total} traduïts")
    elif ordre == "compila":
        for idioma in idiomes():
            print(compila(idioma).relative_to(ARREL))
    elif ordre == "estat":
        for idioma in idiomes():
            _cap, entrades = llegeix_po(cami_po(idioma))
            print(f"{idioma}: {sum(e.traduida for e in entrades)} de {len(entrades)} traduïts")
    elif ordre == "falten" and len(argv) > 1:
        _cap, entrades = llegeix_po(cami_po(argv[1]))
        for n, e in enumerate(entrades):
            if not e.traduida:
                print(f"{n}\t{_escapa(e.msgid)}" + (f"\t{_escapa(e.plural)}" if e.plural is not None else ""))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
