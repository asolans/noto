"""Suggeriments d'enllaços en escriure `[[` (`01 - Format.md`, §6 ter).

Sense Qt: on és l'enllaç que s'escriu (`context`), què s'hi tria (un document, un títol o un
bloc: `NOTA`, `SECCIO`, `BLOC`), quins candidats hi casen i en quin ordre (`filtra`). La
finestra fa la llista d'on triar i el text que s'hi escriu."""

from __future__ import annotations

from dataclasses import dataclass, field

from .noms import normalitza, ordre_natural

# Dins del destí, aquests signes vol dir que no és un enllaç o que ja s'escriu el text visible.
_FINALS = "[]|\n"

# Què es tria: el document (`[[nom`), un títol (`[[nom#`, `[[#`) o un bloc (`[[nom#^`, `[[#^`).
NOTA, SECCIO, BLOC = "nota", "seccio", "bloc"
# El valor d'un camp de la capçalera (`valors.py`, §6 quater), a la mateixa llista de l'editor.
VALOR = "valor"
# Els camps d'una tasca (`suggeriments_tasca.py`, §34), també a la mateixa llista.
TASCA = "tasca"

# Grups de l'ordre en escriure (§6 ter).
COMENCA, PARAULA, CONTE, APROXIMAT = range(4)

MAX_SUGGERIMENTS = 100


@dataclass(frozen=True)
class Suggeriment:
    """Una entrada de la llista. `nom` és el que es veu i es compara (el títol, un àlies o el
    nom del fitxer); `detall`, on és (grup, carpeta); `clau`, el document (per als recents i
    per saber on porta); `alies_de`, el nom principal si `nom` és un àlies. D'un títol o d'un
    bloc, `valor` és el que s'escriu (el títol, l'id) i `nivell`, el del títol (per sagnar-lo)."""

    nom: str
    detall: str
    clau: tuple
    alies_de: str = ""
    _norm: str = field(default="", compare=False, repr=False)
    valor: str = ""
    nivell: int = 0

    @property
    def normalitzat(self) -> str:
        return self._norm or normalitza(self.nom)


def suggeriment(nom: str, detall: str, clau: tuple, alies_de: str = "", valor: str = "",
                nivell: int = 0, cerca: str | None = None) -> Suggeriment:
    """Amb `cerca`, el text que es compara en lloc de `nom` (d'un bloc, l'id i el paràgraf)."""
    return Suggeriment(nom, detall, clau, alies_de, normalitza(nom if cerca is None else cerca), valor, nivell)


@dataclass(frozen=True)
class Context:
    """Un `[[` que s'està escrivint a la línia: `inici` i `fi` (columnes) del destí que es
    reemplaça en triar, `text` el que ja s'hi ha escrit (fins al cursor), `tancat` si
    l'enllaç ja s'acaba amb `]]` i `amb_resta` si darrere hi ha `|` o, d'un nom, `#` (que es
    conserven: llavors només es canvia el que es tria). `mode` és què es tria (`NOTA`,
    `SECCIO`, `BLOC`) i `nota`, d'un títol o d'un bloc, el document escrit abans del `#`
    (buit: el mateix document)."""

    inici: int
    fi: int
    text: str
    tancat: bool
    amb_resta: bool = False
    mode: str = NOTA
    nota: str = ""


def context(linia: str, columna: int) -> Context | None:
    """El `[[…` on és el cursor (`columna` dins de `linia`), si s'hi està escrivint el nom
    del destí (després de `[[`), un títol (després de `#`) o l'id d'un bloc (després de `#^`),
    abans de `|` o `]]`. None si no (també a `[[nota#A#…`, `[[##` i `[[^^`)."""
    abans = linia[:columna]
    i = abans.rfind("[[")
    if i < 0 or abans.rfind("]]") > i:
        return None
    escrit = abans[i + 2:]
    if any(c in escrit for c in _FINALS):
        return None
    mode, nota, inici, text = NOTA, "", i + 2, escrit
    if "#" in escrit:
        nota, text = escrit.split("#", 1)
        mode, inici = SECCIO, i + 3 + len(nota)
        if text.startswith("^"):
            mode, inici, text = BLOC, inici + 1, text[1:]
        if "#" in text or "^" in text or (mode == SECCIO and not nota and False):
            return None
    elif "^" in escrit:
        return None
    despres = linia[columna:]
    j = despres.find("]]")
    resta = despres[:j] if j >= 0 else ""
    if j >= 0 and not any(c in resta for c in "[]\n"):
        # `[[nom|text]]` o `[[nom#secció]]`: es canvia el que es tria, la resta es conserva.
        finals = "|#" if mode == NOTA else "|"
        k = min((p for p in (resta.find(c) for c in finals) if p >= 0), default=-1)
        if k >= 0:
            return Context(inici, columna + k, text, True, True, mode, nota)
        return Context(inici, columna + j, text, True, False, mode, nota)
    return Context(inici, columna, text, False, False, mode, nota)


def _grup(nom: str, text: str) -> int | None:
    """El grup de l'ordre (`COMENCA`…`APROXIMAT`), o None si `nom` no hi casa. Tots dos
    normalitzats (`noms.normalitza`)."""
    if nom.startswith(text):
        return COMENCA
    p = nom.find(text)
    if p >= 0:
        # Una paraula que hi comença («maria» a «Josep Maria») passa davant del que només
        # el conté («mar» a «Amargura»).
        while p >= 0:
            if not nom[p - 1].isalnum():
                return PARAULA
            p = nom.find(text, p + 1)
        return CONTE
    # Les lletres en ordre, no seguides («jmr» a «Josep Maria»); els espais no compten.
    lletres = text.replace(" ", "")
    if not lletres:
        return None
    k = 0
    for c in nom:
        if c == lletres[k]:
            k += 1
            if k == len(lletres):
                return APROXIMAT
    return None


def filtra(candidats: list[Suggeriment], text: str, recents: list[tuple] = (),
           maxim: int = MAX_SUGGERIMENTS, alfabetic: bool = True) -> list[Suggeriment]:
    """Els candidats que casen amb `text`, ordenats (§6 ter).

    Sense text: primer els documents de `recents` (claus, del més recent al més antic) i
    després la resta, alfabètics; els àlies no hi surten. Amb text: per grups (el nom hi
    comença, una paraula hi comença, el conté, té les lletres en ordre), i dins de cada grup
    alfabètics. Amb `/`, també es compara amb `detall/nom` (la carpeta o el grup). Sense
    `alfabetic` (els títols i els blocs d'un document), l'ordre de `candidats` en lloc de
    l'alfabètic, i sense text, tots en aquest ordre."""
    if alfabetic:
        def ordre(s: Suggeriment):
            return (ordre_natural(s.nom), ordre_natural(s.detall))
    else:
        posicions = {id(s): k for k, s in enumerate(candidats)}

        def ordre(s: Suggeriment):
            return posicions[id(s)]

    t = normalitza(text)
    if not t and not alfabetic:
        return list(candidats[:maxim])
    if not t:
        posicio = {c: i for i, c in enumerate(dict.fromkeys(recents))}
        primers = sorted((s for s in candidats if s.clau in posicio and not s.alies_de),
                         key=lambda s: posicio[s.clau])
        resta = sorted((s for s in candidats if s.clau not in posicio and not s.alies_de), key=ordre)
        return (primers + resta)[:maxim]
    trobats = []
    for s in candidats:
        g = _grup(s.normalitzat, t)
        if "/" in t and s.detall:
            amb_cami = _grup(normalitza(f"{s.detall}/{s.nom}"), t)
            if amb_cami is not None and (g is None or amb_cami < g):
                g = amb_cami
        if g is not None:
            trobats.append((g, ordre(s), s))
    trobats.sort(key=lambda x: (x[0], x[1]))
    return [s for _, _, s in trobats[:maxim]]
