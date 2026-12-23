"""Aplicar una plantilla a una fitxa o una nota que ja té text (`01 - Format.md`, §19 quater).

La capçalera YAML passa a ser la de la plantilla. El cos es fusiona per seccions: el text que hi
havia no es perd ni canvia d'ordre, i s'hi afegeixen les seccions de la plantilla que falten.
La plantilla arriba amb les marques ja canviades (`gestio.text_plantilla`, `plantilles_vault.aplica`)
i tots els textos, amb `\\n`. Aplicar-la dues vegades dona el mateix que una.
"""

from __future__ import annotations

from dataclasses import dataclass

from .capcalera import Capcalera
from .document import Document
from .esquema import troba
from .seccions import normalitza

# Els lligams de Noto i de Fàbula, no dades de la plantilla: qui és la fitxa (P5) i d'on ve (§22).
CONSERVA = ("id", "origen")


@dataclass
class Resultat:
    text: str
    perduts: list[tuple[str, str]]  # (clau, valor) de la capçalera d'abans que ja no hi són
    seccions: int  # quantes se n'han afegit


@dataclass(eq=False)
class _Seccio:
    nivell: int
    clau: str  # el títol, normalitzat
    cami: tuple[str, ...]  # els títols de les seccions pare i el seu
    titol: str  # la línia (o les dues, subratllat), amb el salt
    text: str  # fins al títol següent


def aplica(text: str, plantilla: str, titol: str, posa_titol: bool = False) -> Resultat:
    """`text` (sencer) amb la `plantilla` aplicada. `titol` és el de la fitxa. Amb `posa_titol`
    (les fitxes del projecte), si el títol només era a la capçalera i ningú més el diu, hi torna."""
    vell, nova = Document.de_text(text), Document.de_text(plantilla)
    cap, perduts = _capcalera(vell.capcalera, nova.capcalera)
    cos, seccions = _fusiona(vell.cos, nova.cos, titol)
    if posa_titol and cap.existeix and not cap.text_de("titol") and (abans := vell.capcalera.text_de("titol")):
        if not any(t.nivell == 1 for t in troba(cos).titols):
            cap.posa("titol", abans)
            perduts = [p for p in perduts if p[0] != "titol"]
    if cap.existeix and not vell.capcalera.existeix and cos and not cos.startswith("\n"):
        cos = "\n" + cos
    return Resultat(cap.text() + cos, perduts, seccions)


# ------------------------------------------------------------ la capçalera


def _capcalera(vella: Capcalera, nova: Capcalera) -> tuple[Capcalera, list[tuple[str, str]]]:
    if not nova.existeix:  # la plantilla no en porta: no hi ha res per posar al lloc
        return vella, []
    for clau in CONSERVA:
        cru = vella.cru(clau)
        if cru is None or vella.get(clau) == "":
            continue
        linies = cru.splitlines(keepends=True)
        nova.treu(clau)
        lloc = 1 if clau == "id" else len(nova.linies) - 1  # com Fàbula, l'id és la primera clau
        nova = Capcalera([*nova.linies[:lloc], *linies, *nova.linies[lloc:]], nova.salt)
    if not nova.linies[-1].endswith("\n"):
        nova.linies[-1] += "\n"
    perduts = []
    for clau in vella.claus():
        valor, ara = vella.get(clau), nova.get(clau)
        if vella.entrada(clau).interpretada:
            if valor and valor != ara:
                perduts.append((clau, vella.text_de(clau)))
        elif vella.cru(clau) != nova.cru(clau):
            perduts.append((clau, " ".join(vella.cru(clau).split(":", 1)[1].split())))
    return nova, perduts


# ------------------------------------------------------------ el cos


def _parteix(cos: str) -> tuple[str, list[_Seccio]]:
    """El text d'abans del primer títol i les seccions, cadascuna fins al títol següent."""
    # Un cos que comença per `---` no és una capçalera, però `troba` l'hi llegiria.
    desp = 1 if cos.startswith("---") else 0
    titols = troba("\n" * desp + cos).titols
    if not titols:
        return cos, []
    seccions, pila = [], []
    for i, t in enumerate(titols):
        inici = t.inici - desp
        fi = titols[i + 1].inici - desp if i + 1 < len(titols) else len(cos)
        linies = cos[inici:fi].splitlines(keepends=True)
        n = 1 if linies[0].lstrip(" ").startswith("#") else 2
        while pila and pila[-1][0] >= t.nivell:
            pila.pop()
        clau = normalitza(t.text)
        pila.append((t.nivell, clau))
        seccions.append(_Seccio(t.nivell, clau, tuple(c for _n, c in pila), "".join(linies[:n]),
                                "".join(linies[n:])))
    return cos[:titols[0].inici - desp], seccions


def _aparella(fitxa: list[_Seccio], plantilla: list[_Seccio], titol: str) -> dict[_Seccio, _Seccio]:
    """Quina secció de la fitxa és cada una de la plantilla: la que es diu igual i és dins de la
    mateixa i, si no, la que es diu igual, si a la plantilla el nom no es repeteix. El títol del
    document (`# …`) és el que tingui la fitxa, encara que no es digui com el fitxer."""
    parelles: dict[_Seccio, _Seccio] = {}
    lliures = list(fitxa)

    def posa(p: _Seccio, f: _Seccio | None) -> None:
        if f is not None:
            parelles[p] = f
            lliures.remove(f)

    te_titol = bool(plantilla) and plantilla[0].nivell == 1 and plantilla[0].clau == normalitza(titol)
    if te_titol and fitxa and fitxa[0].nivell == 1 and all(fitxa[0].clau != p.clau for p in plantilla[1:]):
        posa(plantilla[0], fitxa[0])

    def cami(s: _Seccio, primera: _Seccio | None) -> tuple[str, ...]:
        """El camí sense el títol del document, que pot ser diferent o no ser-hi."""
        return s.cami[1:] if primera is not None and s is not primera and s.cami[0] == primera.clau else s.cami

    primera_p = plantilla[0] if te_titol else None
    primera_f = parelles.get(primera_p) if primera_p is not None else None
    for p in plantilla:
        if p not in parelles:
            posa(p, next((f for f in lliures if cami(f, primera_f) == cami(p, primera_p)), None))
    noms = [p.clau for p in plantilla]
    for p in plantilla:
        if p not in parelles and noms.count(p.clau) == 1:
            posa(p, next((f for f in lliures if f.clau == p.clau), None))
    return parelles


def _fusiona(cos: str, plantilla: str, titol: str) -> tuple[str, int]:
    intro_p, seccions_p = _parteix(plantilla)
    if not cos.strip():
        return (plantilla, len(seccions_p)) if plantilla.strip() else (cos, 0)
    intro, seccions = _parteix(cos)
    if not seccions_p:  # una plantilla sense seccions: el text va al final, si no hi és
        nou = intro_p.strip("\n")
        if not nou.strip() or nou in cos:
            return cos, 0
        return cos.rstrip("\n") + "\n\n" + nou + "\n", 0
    parelles = _aparella(seccions, seccions_p, titol)
    resultat = list(seccions)
    noves: set[_Seccio] = set()

    primera = seccions_p[0]
    if primera not in parelles and primera.nivell == 1 and primera.clau == normalitza(titol):
        # La fitxa no té títol: va a dalt, i el text solt del començament n'és el text.
        nova = _Seccio(1, primera.clau, primera.cami, primera.titol,
                       "\n" + intro.strip("\n") + "\n\n" if intro.strip() else primera.text)
        intro = intro_p
        resultat.insert(0, nova)
        parelles[primera] = nova
        noves.add(nova)
    elif not intro.strip() and intro_p.strip():
        intro = intro_p

    pare: list[_Seccio] = []
    germana: dict[_Seccio | None, _Seccio] = {}  # la darrera secció ja vista de cada pare
    for p in seccions_p:
        while pare and pare[-1].nivell >= p.nivell:
            pare.pop()
        mare = pare[-1] if pare else None
        f = parelles.get(p)
        if f is None:
            f = _Seccio(p.nivell, p.clau, p.cami, p.titol, p.text)
            if mare in germana:  # després de l'anterior, amb les seves subseccions
                anterior = germana[mare]
                lloc = resultat.index(anterior) + 1
                while lloc < len(resultat) and resultat[lloc].nivell > anterior.nivell:
                    lloc += 1
            else:
                lloc = resultat.index(parelles[mare]) + 1 if mare is not None else 0
            resultat.insert(lloc, f)
            parelles[p] = f
            noves.add(f)
        elif f not in noves and not f.text.strip() and p.text.strip():
            f.text = p.text  # la secció hi era, però buida: el text de la plantilla
        germana[mare] = f
        pare.append(p)
    nou = _escriu(intro, resultat, noves)
    return (cos if nou.rstrip("\n") == cos.rstrip("\n") else nou), len(noves)


def _escriu(intro: str, seccions: list[_Seccio], noves: set[_Seccio]) -> str:
    """Les seccions seguides. Només es posen línies buides on toca una secció nova."""
    text = intro
    anterior_nova = False
    for s in seccions:
        if text and (s in noves or anterior_nova) and not text.endswith("\n\n") and text.strip("\n"):
            text += "\n" if text.endswith("\n") else "\n\n"
        elif text and not text.endswith("\n"):
            text += "\n"
        text += s.titol if s.titol.endswith("\n") or not s.text else s.titol + "\n"
        text += s.text
        anterior_nova = s in noves
    if not text.endswith("\n"):
        text += "\n"
    return text
