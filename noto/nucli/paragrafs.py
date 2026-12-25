"""Paràgrafs separats amb una línia buida, com els desa Phileas (`01 - Format.md`, §4 bis).

Cada línia és d'un tipus (el `md_kind` de Phileas, `src/md.c`). Dues línies seguides
d'un mateix bloc (elements d'una llista, línies d'una cita, files d'una taula, el
codi, la capçalera YAML, un salt dur) van **unides**: un sol salt de línia. Entre
dos blocs que no ho són, al fitxer hi ha una línia buida, la **separació**, que
l'editor no mostra com a línia. Les línies buides de més són línies buides de debò.

Phileas ajunta en un sol paràgraf dues línies de text seguides sense línia buida
entremig (`md_joinable`): és el Markdown estricte. Per això `separa` posa la línia
buida als capítols escrits amb una línia per paràgraf.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

BUIDA, TEXT, TITOL, LLISTA, CITA, TAULA, HTML, SAGNAT, SUBRATLLAT, OBRE_CODI, TANCA_CODI, CODI, META = range(13)
SALT_DUR = 0x100


def base(tipus: int) -> int:
    return tipus & 0xFF


_RE_LLISTA = re.compile(r"[ \t]*(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")
_RE_CITA = re.compile(r"[ \t]*>")
_RE_TANCA = re.compile(r"(`{3,}|~{3,})")
_RE_TITOL = re.compile(r"#{1,6}(?:[ \t]|$)")
_RE_SUBRATLLAT = re.compile(r"(?:=+|-{2,})[ \t]*")
# Un comentari d'una línia sota un `###`: les metadades de l'escena (§5).
_RE_COMENTARI = re.compile(r"[ \t]*<!--.*-->[ \t]*")


@dataclass
class Estat:
    """El que cal recordar d'una línia a la següent."""

    tanca: str = ""  # la tanca del bloc de codi obert («```»), o buit
    meta: bool = False
    comencat: bool = False


def tipus(linia: str, estat: Estat) -> int:
    """El tipus de la línia (sense el salt), i actualitza l'estat."""
    primera = not estat.comencat
    estat.comencat = True
    sense = linia.lstrip(" ")
    sagnat3 = linia[min(len(linia) - len(sense), 3):]
    if estat.tanca:
        m = _RE_TANCA.match(sagnat3)
        if m and m.group(1)[0] == estat.tanca[0] and len(m.group(1)) >= len(estat.tanca) \
                and not sagnat3[m.end():].strip():
            estat.tanca = ""
            return TANCA_CODI
        return CODI
    if estat.meta:
        if linia in ("---", "..."):
            estat.meta = False
        return META
    if primera and linia == "---":
        estat.meta = True
        return META
    if not linia.strip():
        return BUIDA
    dur = SALT_DUR if linia.endswith("  ") or linia.endswith("\\") else 0
    # Un marcador de llista o de cita mana sobre el sagnat (llistes niades).
    if _RE_CITA.match(linia):
        return CITA | dur
    if _RE_LLISTA.match(linia):
        return LLISTA | dur
    columna = len(linia.expandtabs(4)) - len(linia.expandtabs(4).lstrip())
    if columna >= 4:
        return SAGNAT
    m = _RE_TANCA.match(sagnat3)
    if m:
        estat.tanca = m.group(1)
        return OBRE_CODI
    if _RE_TITOL.match(sagnat3):
        return TITOL
    if sagnat3.startswith("|"):
        return TAULA
    if sagnat3.startswith("<"):
        return HTML
    if _RE_SUBRATLLAT.fullmatch(sagnat3):
        return SUBRATLLAT
    return TEXT | dur


def tipus_de(linies: list[str]) -> list[int]:
    estat = Estat()
    return [tipus(l, estat) for l in linies]


def unides(k1: int, k2: int) -> bool:
    """Si dues línies seguides van al mateix bloc (`md_tight` de Phileas)."""
    b1, b2 = base(k1), base(k2)
    if b2 == BUIDA:
        return False
    if b1 in (OBRE_CODI, CODI):
        return True
    if b1 == META and b2 == META:
        return True
    if k1 & SALT_DUR and b2 in (TEXT, SAGNAT):
        return True
    if b1 == b2 and b1 in (LLISTA, CITA, TAULA, HTML, SAGNAT):
        return True
    if (b1, b2) in ((LLISTA, SAGNAT), (SAGNAT, LLISTA)):
        return True
    return b1 == TEXT and b2 == SUBRATLLAT


def metadades_escena(anterior: str, linia: str) -> bool:
    """Un `###` amb el comentari de metadades just a sota: es deixa com és (§5)."""
    return anterior.startswith("### ") and bool(_RE_COMENTARI.fullmatch(linia))


def separa(text: str) -> str:
    """Posa una línia buida entre dues línies seguides que no van unides.

    No toca la capçalera YAML ni el codi, ni el comentari de metadades sota el
    títol d'una escena. Un text que ja separa els paràgrafs no canvia.
    """
    salt = "\r\n" if "\r\n" in text else "\n"
    linies = text.split(salt)
    tipus_ = tipus_de(linies)
    sortida: list[str] = []
    for i, l in enumerate(linies):
        if i and base(tipus_[i - 1]) != BUIDA and base(tipus_[i]) != BUIDA \
                and not unides(tipus_[i - 1], tipus_[i]) and not metadades_escena(linies[i - 1], l):
            # Un sol salt de línia entre dues línies de text que no van unides: Phileas les ajuntaria.
            sortida.append("")
        sortida.append(l)
    return salt.join(sortida)


def cal_separar(text: str) -> bool:
    return separa(text) != text


_FINAL = ".!?…:;"
_TANCAMENTS = ")]}»”\"'*_<>~=+-`%"


def acaba_frase(linia: str) -> bool:
    """Si la línia acaba amb un signe de final de frase (darrere de cometes, parèntesis o marques)."""
    l = linia.rstrip().rstrip(_TANCAMENTS)
    return bool(l) and l[-1] in _FINAL


def tallat_a_ma(text: str) -> bool:
    """Si el text és Markdown estricte, amb els paràgrafs tallats en diverses línies.

    Aquests no es converteixen: les línies seguides són un sol paràgraf (Phileas les
    ajunta) i una línia buida entremig el partiria. És més prudent que la regla de la
    compilació (§13): n'hi ha prou que un terç de les línies de text seguides d'una
    altra no acabin una frase, o que ho digui aquella regla.
    """
    from .compilacio import linies_tallades
    from .document import Document

    linies = Document.de_text(text).cos.replace("\r\n", "\n").split("\n")
    if linies_tallades(linies):
        return True
    tipus_ = tipus_de(linies)
    parelles = tallades = 0
    for i in range(1, len(linies)):
        if base(tipus_[i - 1]) == TEXT and base(tipus_[i]) == TEXT and not unides(tipus_[i - 1], tipus_[i]):
            parelles += 1
            tallades += not acaba_frase(linies[i - 1])
    return parelles > 0 and 3 * tallades >= parelles


# -- tot el projecte


@dataclass
class Pla:
    """Què es farà en convertir un projecte: els fitxers que canvien i els que no es toquen."""

    canvien: list  # capítols i fitxes amb paràgrafs d'una sola línia
    tallats: list  # tallats a mà (Markdown estricte): no es toquen
    tancats: list  # dels que canvien, els tancats (`tancat: si`)


def planifica(projecte) -> Pla:
    from .projecte import Capitol

    canvien, tallats = [], []
    for e in projecte.elements():
        text = e.document.text()
        if not cal_separar(text):
            continue
        (tallats if tallat_a_ma(text) else canvien).append(e)
    tancats = [e for e in canvien if isinstance(e, Capitol) and e.tancat]
    return Pla(canvien, tallats, tancats)


def aplica(projecte, permet_tancat: bool = False) -> list:
    """Posa la línia buida entre paràgrafs a tots els capítols i fitxes que cal.

    Abans de canviar cada fitxer se'n desa una instantània (P4). Un fitxer amb canvis
    sense desar (`gestio.CalDesar`) o un de tancat sense `permet_tancat` aturen
    l'operació abans d'escriure res. Torna els elements que s'han reescrit.
    """
    from . import cessio, fitxer, versions
    from .document import Document
    from .gestio import CalDesar
    from .projecte import Capitol, CapitolTancat

    for e in projecte.elements():
        if e.modificat:
            raise CalDesar(e.relatiu)
        if e.ha_canviat_al_disc():
            e.recarrega()
    pla = planifica(projecte)
    if pla.tancats and not permet_tancat:
        raise CapitolTancat(pla.tancats[0].relatiu)
    cessio.comprova(*(e.cami for e in pla.canvien))
    for e in pla.canvien:
        e.instantania = versions.desa(projecte.arrel, e.relatiu, fitxer.codifica(e.original, e.bom))
        e.document = Document.de_text(separa(e.document.text()))
        if isinstance(e, Capitol):
            e.desa(permet_tancat=True)
        else:
            e.desa()
    return pla.canvien


# ------------------------------------------------------------ moure paràgrafs (§4 bis)

def _mateix_bloc(linies: list[str], tipus_: list[int], j: int) -> bool:
    """Si la línia `j` va al bloc de la `j - 1` (en moure paràgrafs)."""
    anterior, actual = base(tipus_[j - 1]), base(tipus_[j])
    if actual == BUIDA:
        return False
    if metadades_escena(linies[j - 1], linies[j]):
        return True
    if actual == LLISTA and anterior in (LLISTA, SAGNAT):
        return False  # cada element de la llista és un bloc
    return unides(tipus_[j - 1], tipus_[j])


def blocs(text: str) -> list[tuple[int, int]]:
    """Els blocs que es mouen (inici i fi de línia, sense el salt final), en ordre. Sense la
    capçalera YAML ni les línies buides."""
    linies = text.split("\n")
    tipus_ = tipus_de(linies)
    inicis, p = [], 0
    for l in linies:
        inicis.append(p)
        p += len(l) + 1
    resultat = []
    i, n = 0, len(linies)
    while i < n:
        b = base(tipus_[i])
        if b in (BUIDA, META):
            i += 1
            continue
        j = i + 1
        if b == OBRE_CODI:  # sencer, fins a la tanca (amb les línies buides de dins)
            while j < n and base(tipus_[j - 1]) != TANCA_CODI:
                j += 1
        else:
            while j < n and _mateix_bloc(linies, tipus_, j):
                j += 1
        resultat.append((inicis[i], inicis[j - 1] + len(linies[j - 1])))
        i = j
    return resultat


def mou(text: str, inici: int, fi: int, pas: int) -> tuple[str, int, int] | None:
    """Mou el bloc on és el cursor (o els que toca la selecció [inici, fi]) per sobre (pas -1)
    o per sota (1) del bloc del costat; les separacions es queden al seu lloc. Torna el text
    nou i la selecció nova (amb selecció, els blocs moguts; sense, el cursor al mateix lloc del
    bloc), o None si no es pot."""
    bs = blocs(text)
    if fi > inici and fi > 0 and text[fi - 1] == "\n":
        fi -= 1  # una selecció de línies senceres acaba a l'inici de la següent
    tocats = [k for k, (a, b) in enumerate(bs) if a <= fi and b >= inici]
    if not tocats:
        return None
    k0, k1 = tocats[0], tocats[-1]
    altre = k0 - 1 if pas < 0 else k1 + 1
    if not 0 <= altre < len(bs):
        return None
    sa, ea = bs[k0][0], bs[k1][1]
    sb, eb = bs[altre]
    bloc, altre_text = text[sa:ea], text[sb:eb]
    if pas < 0:
        nou = text[:sb] + bloc + text[eb:sa] + altre_text + text[ea:]
        nou_inici = sb
    else:
        nou = text[:sa] + altre_text + text[ea:sb] + bloc + text[eb:]
        nou_inici = sa + (eb - sb) + (sb - ea)
    if fi > inici:
        return nou, nou_inici, nou_inici + len(bloc)
    return nou, inici + nou_inici - sa, inici + nou_inici - sa
