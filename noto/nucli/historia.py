"""Estadístiques de la història: personatges, llocs i temps (`01 - Format.md`, §18 bis).

Només llegeix. Les unitats són les de la línia temporal (§26): cada escena i, si un
capítol no en té, el capítol, amb les metadades (`pov`, `lloc`, `data`, `personatges`)
i l'herència del capítol (§5). Les mencions al text segueixen les regles de §25.
"""

from __future__ import annotations

import copy
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date

from . import cronologia, dates
from .aparicions import noms as noms_de_fitxa
from .cerca import Cercador, Opcions
from .document import Document
from .noms import normalitza
from .projecte import Capitol, Element, Projecte

PERSONATGES, LLOCS = "personatges", "llocs"
MAX_ELIPSIS = 5
MIN_MENCIONS = 2  # per avisar d'un personatge que surt al text i no a les metadades
SENSE_MENCIO, SENSE_METADADA = "sense_mencio", "sense_metadada"
# Coherència (§18 bis): el mateix dia en dos llocs, abans de néixer, després de morir, i una
# data de la fitxa que no s'entén.
DOS_LLOCS, ABANS_DE_NEIXER, DESPRES_DE_MORIR, DATA_FITXA = "dos_llocs", "abans_de_neixer", "despres_de_morir", "data_fitxa"
# Dates de les metadades: una que Fàbula no entén (però Noto sí, §5 bis) i una que no s'entén.
FORMAT_DATA, DATA_NO_VALIDA = "format_data", "data_no_valida"
NAIXEMENT, MORT = "naixement", "mort"  # claus de la capçalera de la fitxa d'un personatge
# L'edat en una data (§18 bis): encara no ha nascut, viu, o ja és mort (l'edat, la de morir).
NO_NASCUT, VIU, MORT_JA = "no_nascut", "viu", "mort"
_OPCIONS = Opcions(majuscules=False, accents=False, paraula=True)


@dataclass(frozen=True)
class Unitat:
    capitol: Capitol  # el del model (per obrir-lo)
    escena: int | None  # l'índex de l'escena; None, el capítol sense escenes
    ordre: int  # la posició en l'ordre del text (des de 0)
    paraules: int
    pov: str
    lloc: str
    personatges: tuple[str, ...]
    data: str
    titol_escena: str | None = None
    personatges_heretats: bool = False  # la llista ve del capítol
    data_heretada: bool = False  # la data ve del capítol

    @property
    def nom(self) -> str:
        if self.escena is None:
            return self.capitol.titol
        return f"{self.capitol.titol} › {self.titol_escena}"


@dataclass(frozen=True)
class Fila:
    """Un personatge o un lloc: una fitxa del grup o un nom de les metadades que no en té."""

    nom: str  # el títol de la fitxa o, sense fitxa, el nom com s'escriu la primera vegada
    fitxa: Element | None
    escenes: int  # unitats on surt
    capitols: int
    paraules: int  # de les unitats on surt
    pov: int = 0  # unitats on és el POV (personatges)
    paraules_pov: int = 0
    primer: Unitat | None = None
    darrer: Unitat | None = None
    absencia: int = 0  # unitats seguides sense sortir-hi, entre la primera i la darrera
    qui: tuple[str, ...] = ()  # personatges que hi surten, els que més primer (llocs)
    mencions: int = 0  # al text (amb els enllaços)
    escenes_mencio: int = 0  # unitats on s'esmenta
    clau: object = field(default=None, compare=False, repr=False)  # la de `_Noms`
    edat: tuple[int, int] | None = None  # la mínima i la màxima a les unitats datades (amb `naixement`)


@dataclass(frozen=True)
class EdatEnData:
    """L'edat d'un personatge (amb `naixement:`) en una data: la mínima i la màxima, perquè les
    dates són intervals. Si ja és mort, la que tenia en morir; si no ha nascut, cap."""

    nom: str
    fitxa: Element
    estat: str  # NO_NASCUT, VIU o MORT_JA
    edat: tuple[int, int] | None


@dataclass(frozen=True)
class Cobertura:
    unitats: int
    pov: int
    lloc: int
    personatges: int
    data: int


@dataclass(frozen=True)
class Elipsi:
    abans: Unitat  # la que porta més lluny, abans del salt
    despres: Unitat
    dies: int  # dies de la història que no s'expliquen


@dataclass(frozen=True)
class Periode:
    nom: str  # `AAAA` o `AAAA-MM`
    escenes: int
    paraules: int


@dataclass(frozen=True)
class Temps:
    datades: int
    no_valides: int
    primera: Unitat | None  # la que comença abans
    darrera: Unitat | None  # la que acaba més tard
    dies: int  # de l'inici de la primera al final de la darrera
    salts: tuple[Unitat, ...]  # salts enrere, en l'ordre del text
    elipsis: tuple[Elipsi, ...]  # les més llargues primer
    per_mes: bool  # els períodes són mesos (si no, anys)
    periodes: tuple[Periode, ...]


@dataclass(frozen=True)
class Parella:
    a: str
    b: str
    escenes: int  # unitats on surten tots dos


@dataclass(frozen=True)
class Tram:
    """Un tros de la franja del POV: una unitat, amb el nom del POV (o buit)."""

    unitat: Unitat
    pov: str


@dataclass(frozen=True)
class Discrepancia:
    unitat: Unitat | None  # None: és de la fitxa (DATA_FITXA)
    nom: str
    tipus: str  # SENSE_MENCIO: a `personatges` i no al text; SENSE_METADADA: al text i no a `pov` ni `personatges`;
    # i els de coherència (DOS_LLOCS…)
    mencions: int = 0
    heretat: bool = False  # SENSE_MENCIO: la llista ve del capítol
    data: str = ""  # DOS_LLOCS: el dia; ABANS_DE_NEIXER, DESPRES_DE_MORIR, DATA_FITXA: el de la fitxa
    lloc: str = ""  # DOS_LLOCS: el de la unitat; DATA_FITXA: la clau (`naixement` o `mort`)
    altra: Unitat | None = None  # DOS_LLOCS: la primera unitat d'aquell dia en un altre lloc
    altre_lloc: str = ""
    fitxa: Element | None = None
    forma: str = ""  # FORMAT_DATA: la data a la forma del fitxer


class Historia:
    """Tot el que cal per a les estadístiques, calculat una vegada: les unitats amb el text
    de `textos` ((capítol, text sencer); si no, el del model) i els noms de cada grup."""

    def __init__(self, projecte: Projecte, textos: list[tuple[Element, str]] | None = None):
        self.projecte = projecte
        per_capitol = {id(c): t for c, t in textos} if textos is not None else {}
        self._capitols: list[tuple[Capitol, Capitol]] = []  # (el del model, el que s'analitza)
        for c in projecte.capitols:
            text = per_capitol.get(id(c))
            self._capitols.append((c, _amb_text(c, text) if text is not None else c))
        self.unitats = self._unitats()
        self.paraules = sum(a.paraules for _c, a in self._capitols)
        self.noms_personatges = _Noms(projecte.grups.get(PERSONATGES, []))
        self.noms_llocs = _Noms(projecte.grups.get(LLOCS, []))
        self._presencia = [self._qui(u) for u in self.unitats]
        self._mencions: dict[str, dict] = {}

    def _unitats(self) -> list[Unitat]:
        resultat: list[Unitat] = []
        for c, a in self._capitols:
            cap = a.capcalera
            if not a.escenes:
                resultat.append(Unitat(c, None, len(resultat), a.paraules, (cap.text_de("pov") or "").strip(),
                                       (cap.text_de("lloc") or "").strip(), tuple(_neta(cap.llista("personatges"))),
                                       (cap.text_de("data") or "").strip()))
                continue
            _total, paraules = a.recompte()
            for i, e in enumerate(a.escenes):
                resultat.append(Unitat(
                    c, i, len(resultat), paraules[i], (a.valor_escena(e, "pov") or "").strip(),
                    (a.valor_escena(e, "lloc") or "").strip(), tuple(_neta(a.valor_escena(e, "personatges") or [])),
                    (a.valor_escena(e, "data") or "").strip(), e.titol,
                    "personatges" not in (e.metadades or {}), "data" not in (e.metadades or {})))
        return resultat

    def _qui(self, u: Unitat) -> tuple:
        """Les claus dels personatges de la unitat (POV o llista), sense repetir."""
        noms = ([u.pov] if u.pov else []) + list(u.personatges)
        return tuple(dict.fromkeys(self.noms_personatges.clau(n) for n in noms))

    # -- metadades

    def cobertura(self) -> Cobertura:
        us = self.unitats
        return Cobertura(len(us), sum(1 for u in us if u.pov), sum(1 for u in us if u.lloc),
                         sum(1 for u in us if u.personatges), sum(1 for u in us if u.data))

    def personatges(self) -> list[Fila]:
        """Cada fitxa de `personatges/` (també les que no surten enlloc) i cada nom de `pov` o
        `personatges` que no en té. Surt en una unitat si n'és el POV o és a `personatges`."""
        noms = self.noms_personatges
        on: dict = {id(f): [] for f in noms.fitxes}
        pov: dict = {}
        for u, claus in zip(self.unitats, self._presencia):
            if u.pov:
                pov.setdefault(noms.clau(u.pov), []).append(u)
            for k in claus:
                on.setdefault(k, []).append(u)
        mencions = self.mencions(PERSONATGES)
        files = []
        for k, llista in on.items():
            nom, fitxa = noms.fila(k)
            del_pov = pov.get(k, [])
            files.append(_fila(nom, fitxa, llista, mencions.get(k, {}), clau=k, pov=len(del_pov),
                               paraules_pov=sum(u.paraules for u in del_pov), edat=self._edat(fitxa, llista)))
        return _ordena(files)

    def _edat(self, fitxa: Element | None, on: list[Unitat]) -> tuple[int, int] | None:
        """La mínima i la màxima que pot tenir a les unitats datades on surt, segons `naixement`."""
        naix = _interval_fitxa(fitxa, NAIXEMENT)
        if naix is None:
            return None
        edats = []
        for u in on:
            iv = cronologia.interval(u.data) if u.data else None
            if iv is not None:
                edats += [anys(naix[1], iv[0]), anys(naix[0], iv[1])]
        return (max(min(edats), 0), max(edats)) if edats else None

    def edats_en(self, data: str) -> list[EdatEnData] | None:
        """L'edat de cada personatge amb `naixement:` a la fitxa en una data (qualsevol forma de
        §5 bis), pel títol. None si la data no s'entén. Ja és mort si la data comença després que
        s'acabi `mort:`; no ha nascut si s'acaba abans que comenci el naixement."""
        iv = cronologia.interval(data) if data and data.strip() else None
        if iv is None:
            return None
        files = []
        for fitxa in self.noms_personatges.fitxes:
            naix = _interval_fitxa(fitxa, NAIXEMENT)
            if naix is None:
                continue
            mort = _interval_fitxa(fitxa, MORT)
            if iv[1] < naix[0]:
                estat, fins = NO_NASCUT, None
            elif mort is not None and iv[0] > mort[1]:
                estat, fins = MORT_JA, mort
            else:
                estat, fins = VIU, iv
            edat = None if fins is None else (max(anys(naix[1], fins[0]), 0), max(anys(naix[0], fins[1]), 0))
            files.append(EdatEnData(fitxa.titol, fitxa, estat, edat))
        return sorted(files, key=lambda f: normalitza(f.nom))

    def data_inicial(self) -> str:
        """La data per començar a preguntar edats: la de la primera unitat datada en ordre
        cronològic, o buida."""
        datades = [(iv, u.data) for u in self.unitats if u.data
                   for iv in [cronologia.interval(u.data)] if iv is not None]
        return dates.iso(min(datades)[1]) or "" if datades else ""

    def llocs(self) -> list[Fila]:
        """Cada fitxa de `llocs/` i cada `lloc` que no en té, amb els personatges que hi surten."""
        noms, persones = self.noms_llocs, self.noms_personatges
        on: dict = {id(f): [] for f in noms.fitxes}
        for u, claus in zip(self.unitats, self._presencia):
            if u.lloc:
                on.setdefault(noms.clau(u.lloc), []).append((u, claus))
        mencions = self.mencions(LLOCS)
        files = []
        for k, llista in on.items():
            nom, fitxa = noms.fila(k)
            compte: dict = {}
            for _u, claus in llista:
                for p in claus:
                    compte[p] = compte.get(p, 0) + 1
            qui = [persones.fila(p)[0] for p, _n in
                   sorted(compte.items(), key=lambda t: (-t[1], normalitza(persones.fila(t[0])[0])))]
            files.append(_fila(nom, fitxa, [u for u, _c in llista], mencions.get(k, {}), clau=k, qui=tuple(qui)))
        return _ordena(files)

    def coincidencies(self) -> list[Parella]:
        """Cada parella de personatges que surten al manuscrit, amb les unitats on surten
        tots dos; també les que no coincideixen mai. Les que més primer."""
        presents = [f for f in self.personatges() if f.escenes]
        juntes: dict = {}
        for claus in self._presencia:
            for i, a in enumerate(claus):
                for b in claus[i + 1:]:
                    par = frozenset((a, b))
                    juntes[par] = juntes.get(par, 0) + 1
        resultat = []
        for i, fa in enumerate(presents):
            for fb in presents[i + 1:]:
                resultat.append(Parella(fa.nom, fb.nom, juntes.get(frozenset((fa.clau, fb.clau)), 0)))
        return sorted(resultat, key=lambda p: (-p.escenes, normalitza(p.a), normalitza(p.b)))

    def franja_pov(self) -> list[Tram]:
        """Les unitats en l'ordre del text, amb el POV com es veu a la taula (el títol de la fitxa)."""
        noms = self.noms_personatges
        return [Tram(u, noms.fila(noms.clau(u.pov))[0] if u.pov else "") for u in self.unitats]

    # -- text

    def mencions(self, grup: str) -> dict:
        """{clau: {ordre de la unitat: mencions}}: el títol i els àlies de cada fitxa del grup
        (o el nom, sense fitxa) al text, i els enllaços que hi porten (§25)."""
        if grup in self._mencions:
            return self._mencions[grup]
        noms = self.noms_personatges if grup == PERSONATGES else self.noms_llocs
        cerques: dict = {id(f): noms_de_fitxa(f) for f in noms.fitxes}
        for u in self.unitats:  # els noms sense fitxa, també
            if grup == PERSONATGES:
                de_la_unitat = ([u.pov] if u.pov else []) + list(u.personatges)
            else:
                de_la_unitat = [u.lloc] if u.lloc else []
            for n in de_la_unitat:
                k = noms.clau(n)
                if k not in cerques:
                    cerques[k] = [noms.escrits[k]]
        per_fitxa = {id(f): f for f in noms.fitxes}
        resultat: dict = {}
        ordre = 0
        for c, a in self._capitols:
            cos = a.document.cos
            trams = [(0, len(cos))] if not a.escenes else [(e.inici, e.fi) for e in a.escenes]
            inicis = [t[0] for t in trams]
            zs = a._zones()
            enllacos = a.enllacos
            cercador = Cercador(cos, _OPCIONS)
            for k, llista in cerques.items():
                trobats: list[tuple[int, int]] = []
                fitxa = per_fitxa.get(k)
                if fitxa is not None:
                    trobats += [(e.inici, e.fi) for e in enllacos
                                if e.desti and self.projecte.resol(e.desti) is fitxa]
                mencions: list[tuple[int, int]] = []
                for nom in llista:
                    for x, y in cercador.troba(nom):
                        if zs.a(x) is not None or any(e.inici <= x < e.fi for e in enllacos):
                            continue
                        if any(x < q and p < y for p, q in mencions):
                            continue
                        mencions.append((x, y))
                for x, _y in trobats + mencions:
                    i = bisect_right(inicis, x) - 1
                    if i >= 0 and x < trams[i][1]:
                        per_unitat = resultat.setdefault(k, {})
                        per_unitat[ordre + i] = per_unitat.get(ordre + i, 0) + 1
            ordre += len(trams)
        self._mencions[grup] = resultat
        return resultat

    def discrepancies(self) -> list[Discrepancia]:
        """On les metadades i el text no lliguen (només els personatges): un nom de `personatges`
        que no s'esmenta a la unitat (si no n'és el POV, que pot no dir-se pel nom), i un personatge esmentat almenys `MIN_MENCIONS` vegades
        que no n'és el POV ni és a `personatges`. En l'ordre del text."""
        noms = self.noms_personatges
        mencions = self.mencions(PERSONATGES)
        resultat = []
        for u, presents in zip(self.unitats, self._presencia):
            llista = dict.fromkeys(noms.clau(n) for n in u.personatges)
            pov = noms.clau(u.pov) if u.pov else None
            for k in llista:
                if k != pov and not mencions.get(k, {}).get(u.ordre):
                    resultat.append(Discrepancia(u, noms.fila(k)[0], SENSE_MENCIO, 0, u.personatges_heretats))
            for k, per_unitat in mencions.items():
                n = per_unitat.get(u.ordre, 0)
                if n >= MIN_MENCIONS and k not in presents:
                    resultat.append(Discrepancia(u, noms.fila(k)[0], SENSE_METADADA, n))
        return resultat

    def incoherencies(self) -> list[Discrepancia]:
        """Comprovacions de coherència (només personatges, per les metadades):

        - **Dos llocs el mateix dia**: un personatge en unitats datades amb un dia exacte
          (`AAAA-MM-DD`) i amb lloc, el mateix dia en llocs diferents. Un avís a la primera
          unitat de cada lloc nou, que diu el primer lloc d'aquell dia.
        - **Abans de néixer** i **després de morir**: amb `naixement:` o `mort:` a la fitxa, una
          unitat on surt que s'acaba abans que comenci el naixement, o comença després que
          s'acabi la mort (amb els intervals de §26, perquè `1936` no doni avisos de més).
        - **Data de la fitxa** que no s'entén.

        - **Dates de les metadades** (`data`, de l'escena o del capítol, una vegada a la primera
          unitat del capítol): una que Noto entén però no és a la forma del fitxer, que Fàbula no
          entendria (`FORMAT_DATA`, amb la forma bona), i una que no s'entén (`DATA_NO_VALIDA`).

        Les de les unitats, en l'ordre del text; les de les fitxes, al final."""
        noms, llocs = self.noms_personatges, self.noms_llocs
        resultat: list[Discrepancia] = []
        vida = {}
        fitxa_dolenta = []
        for f in noms.fitxes:
            for clau in (NAIXEMENT, MORT):
                text = (f.capcalera.text_de(clau) or "").strip()
                if text and cronologia.interval(text) is None:
                    fitxa_dolenta.append(Discrepancia(None, f.titol, DATA_FITXA, data=text, lloc=clau, fitxa=f))
            vida[id(f)] = (_interval_fitxa(f, NAIXEMENT), _interval_fitxa(f, MORT))
        primer_lloc: dict = {}  # (personatge, dia) → {lloc: primera unitat}
        analitzats = {id(c): a for c, a in self._capitols}
        capitols_vists: set = set()
        for u, presents in zip(self.unitats, self._presencia):
            if id(u.capitol) not in capitols_vists:  # la del capítol, una vegada
                capitols_vists.add(id(u.capitol))
                del_capitol = (analitzats[id(u.capitol)].capcalera.text_de("data") or "").strip()
                resultat += _avis_data(u, del_capitol, u.escena is not None)
            if u.escena is not None and not u.data_heretada:
                resultat += _avis_data(u, u.data, False)
            iv = cronologia.interval(u.data) if u.data else None
            if iv is None:
                continue
            for k in presents:
                nom, fitxa = noms.fila(k)
                naix, mort = vida.get(k, (None, None))
                if naix is not None and iv[1] < naix[0]:
                    resultat.append(Discrepancia(u, nom, ABANS_DE_NEIXER, data=fitxa.capcalera.text_de(NAIXEMENT).strip(),
                                                 fitxa=fitxa))
                if mort is not None and iv[0] > mort[1]:
                    resultat.append(Discrepancia(u, nom, DESPRES_DE_MORIR, data=fitxa.capcalera.text_de(MORT).strip(),
                                                 fitxa=fitxa))
                if iv[0] != iv[1] or not u.lloc:
                    continue
                vists = primer_lloc.setdefault((k, iv[0]), {})
                lloc = llocs.clau(u.lloc)
                if lloc in vists:
                    continue
                if vists:
                    altra = next(iter(vists.values()))
                    resultat.append(Discrepancia(u, nom, DOS_LLOCS, data=u.data, lloc=llocs.fila(lloc)[0], altra=altra,
                                                 altre_lloc=llocs.fila(llocs.clau(altra.lloc))[0], fitxa=fitxa))
                vists[lloc] = u
        return resultat + fitxa_dolenta

    # -- temps

    def temps(self) -> Temps:
        us = self.unitats
        intervals = {u.ordre: cronologia.interval(u.data) for u in us if u.data}
        datades = [u for u in us if intervals.get(u.ordre)]
        no_valides = sum(1 for u in us if u.data and intervals.get(u.ordre) is None)
        if not datades:
            return Temps(0, no_valides, None, None, 0, (), (), False, ())
        primera = min(datades, key=lambda u: (intervals[u.ordre], u.ordre))
        darrera = max(datades, key=lambda u: (intervals[u.ordre][1], -u.ordre))
        inici, fi = intervals[primera.ordre][0], intervals[darrera.ordre][1]

        # Salts enrere (§26) i el·lipsis: seguint el text, des d'on la història havia arribat.
        salts, elipsis = [], []
        maxim_inici: int | None = None
        lluny: Unitat | None = None
        for u in datades:
            a, b = intervals[u.ordre]
            if maxim_inici is not None and b < maxim_inici:
                salts.append(u)
            maxim_inici = a if maxim_inici is None else max(maxim_inici, a)
            if lluny is not None:
                dies = a - intervals[lluny.ordre][1] - 1
                if dies > 0:
                    elipsis.append(Elipsi(lluny, u, dies))
            if lluny is None or b > intervals[lluny.ordre][1]:
                lluny = u
        elipsis.sort(key=lambda e: (-e.dies, e.despres.ordre))

        # Paraules per període, pel començament de l'interval: mesos si la història dura dos anys o menys.
        per_mes = fi - inici + 1 <= 731
        periodes: dict[str, list[Unitat]] = {}
        for u in datades:
            d = date.fromordinal(intervals[u.ordre][0])
            periodes.setdefault(f"{d.year:04d}-{d.month:02d}" if per_mes else f"{d.year:04d}", []).append(u)
        return Temps(len(datades), no_valides, primera, darrera, fi - inici + 1, tuple(salts),
                     tuple(elipsis[:MAX_ELIPSIS]), per_mes,
                     tuple(Periode(k, len(v), sum(u.paraules for u in v)) for k, v in sorted(periodes.items())))


def _avis_data(u: Unitat, text: str, del_capitol: bool) -> list[Discrepancia]:
    if not text:
        return []
    forma = dates.iso(text)
    if forma is None:
        return [Discrepancia(u, "", DATA_NO_VALIDA, data=text, heretat=del_capitol)]
    if not dates.es_del_fitxer(text):
        return [Discrepancia(u, "", FORMAT_DATA, data=text, heretat=del_capitol, forma=forma)]
    return []


def anys(naixement: int, dia: int) -> int:
    """Els anys complerts el dia `dia` (ordinals). Negatiu si encara no ha nascut."""
    a, b = date.fromordinal(naixement), date.fromordinal(dia)
    return b.year - a.year - ((b.month, b.day) < (a.month, a.day))


def _interval_fitxa(fitxa: Element | None, clau: str) -> tuple[int, int] | None:
    text = (fitxa.capcalera.text_de(clau) or "").strip() if fitxa is not None else ""
    return cronologia.interval(text) if text else None


def _amb_text(c: Capitol, text: str) -> Capitol:
    """Una còpia del capítol amb un altre text (el de l'editor), per analitzar-lo sense tocar el model."""
    if text == c.document.text():
        return c
    copia = copy.copy(c)
    copia.document = Document.de_text(text)
    copia._cau = None
    return copia


def _neta(noms) -> list[str]:
    return [n.strip() for n in noms if n and n.strip()]


class _Noms:
    """Fa correspondre un nom a la fitxa del grup com un `[[enllaç]]` (§6: nom del fitxer,
    títol, àlies, sense majúscules ni accents), però només entre les fitxes del grup."""

    def __init__(self, fitxes: list[Element]):
        self.fitxes = fitxes
        self.per_id = {id(f): f for f in fitxes}
        self.index: dict[str, tuple[int, int, Element]] = {}
        for ordre, f in enumerate(fitxes):
            for prioritat, clau in [(0, f.cami.stem), (1, f.titol)] + [(2, a) for a in f.alies]:
                k = normalitza(clau)
                if k and (k not in self.index or (prioritat, ordre) < self.index[k][:2]):
                    self.index[k] = (prioritat, ordre, f)
        self.escrits: dict[str, str] = {}

    def clau(self, nom: str):
        k = normalitza(nom)
        if k in self.index:
            return id(self.index[k][2])
        self.escrits.setdefault(k, nom)
        return k

    def fila(self, clau) -> tuple[str, Element | None]:
        f = self.per_id.get(clau) if isinstance(clau, int) else None
        if f is not None:
            return f.titol, f
        return self.escrits[clau], None


def _fila(nom: str, fitxa: Element | None, on: list[Unitat], mencions: dict, **extra) -> Fila:
    text = dict(mencions=sum(mencions.values()), escenes_mencio=sum(1 for n in mencions.values() if n))
    if not on:
        return Fila(nom, fitxa, 0, 0, 0, **text, **extra)
    ordres = [u.ordre for u in on]
    absencia = max((b - a - 1 for a, b in zip(ordres, ordres[1:])), default=0)
    return Fila(nom, fitxa, len(on), len({id(u.capitol) for u in on}), sum(u.paraules for u in on),
                primer=on[0], darrer=on[-1], absencia=absencia, **text, **extra)


def _ordena(files: list[Fila]) -> list[Fila]:
    """Els que surten en més unitats primer; a igualtat, pel nom."""
    return sorted(files, key=lambda f: (-f.escenes, normalitza(f.nom)))
