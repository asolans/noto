"""Metadades d'un capítol i de les seves escenes (`01 - Format.md`, §12).

Les del capítol són claus de la capçalera: canviar-ne una toca només la seva
línia (P3) i buidar-la la treu. Les d'una escena són al comentari d'una línia
just sota el `###` (annex A): es reescriu aquella línia i prou; si s'hi buiden
tots els camps, la línia desapareix, i si no n'hi havia, s'afegeix.
"""

from __future__ import annotations

import re

from ..i18n import _
from . import cessio, fitxer, sinopsi, versions
from .document import Document
from .escenes import CAMPS as CAMPS_ESCENA
from . import dates
from .escenes import Escena, analitza
from .gestio import CalDesar
from .projecte import CapitolTancat
from .text import salt_de

CAMPS_CAPITOL = ("estat", "pov", "lloc", "data", "personatges", "sinopsi", "objectiu", "tancat")
LLISTES = {"personatges"}

_RE_SAGNAT = re.compile(r"[ \t]*")


class ValorNoValid(ValueError):
    """El valor no es pot escriure en aquest camp (una data mal formada, un `;` en una escena…)."""


def llista_de_text(text: str) -> list[str]:
    """`Anna, Neus` → `["Anna", "Neus"]`."""
    return [p.strip() for p in text.split(",") if p.strip()]


def normalitza(camp: str, valor, escena: bool = False):
    """Comprova i neteja un valor. Torna `""` (o `[]`) per a un camp buit."""
    if camp == "tancat":
        if escena:
            raise ValorNoValid(_("una escena no es pot bloquejar"))
        return bool(valor)
    if camp in LLISTES and not escena:
        valors = llista_de_text(valor) if isinstance(valor, str) else [str(v).strip() for v in valor if str(v).strip()]
        for v in valors:
            if "\n" in v:
                raise ValorNoValid(v)
        return valors
    if isinstance(valor, (list, tuple)):
        valor = ", ".join(str(v).strip() for v in valor if str(v).strip())
    # Una sola línia (P2: YAML pla; el comentari de l'escena també és d'una línia).
    valor = sinopsi.per_desar(str(valor), escena) if camp == "sinopsi" else " ".join(str(valor).split())
    if not valor:
        return ""
    if camp == "data":
        # S'escriu a la forma del fitxer, la que entén Fàbula (§5 bis), encara que s'escrigui d'una altra manera.
        if dates.iso(valor) is None:
            raise ValorNoValid(_("no és una data: {} (escriu-la com 1657-10-01, 01/10/1657 o 1 d'octubre de 1657; "
                                 "o només el mes o l'any)").format(valor))
        valor = dates.iso(valor)
    if camp == "objectiu":
        if not valor.isdigit() or int(valor) <= 0:
            raise ValorNoValid(_("l'objectiu ha de ser un nombre de paraules: {}").format(valor))
        valor = str(int(valor))
    if escena:
        if camp not in CAMPS_ESCENA:
            raise ValorNoValid(_("camp d'escena desconegut: {}").format(camp))
        if ";" in valor or "-->" in valor:
            raise ValorNoValid(_("una metadada d'escena no pot contenir «;» ni «-->»: {}").format(valor))
    return valor


# ------------------------------------------------------------ capítol


def valor_capitol(doc: Document, camp: str):
    if camp == "tancat":
        return (doc.capcalera.text_de("tancat") or "").strip() == "si"
    if camp in LLISTES:
        return doc.capcalera.llista(camp)
    return doc.capcalera.text_de(camp) or ""


def posa_capitol(doc: Document, camp: str, valor) -> bool:
    """Canvia un camp de la capçalera del capítol. Torna si ha canviat res."""
    if camp not in CAMPS_CAPITOL:
        raise ValorNoValid(_("camp de capítol desconegut: {}").format(camp))
    valor = normalitza(camp, valor)
    if valor == valor_capitol(doc, camp):
        return False
    cap = doc.capcalera
    if camp == "tancat":
        # **(provisional)**: per obrir-lo es treu la clau, en lloc d'escriure-hi «no».
        if valor:
            cap.posa("tancat", "si")
        else:
            cap.treu("tancat")
    elif valor in ("", []):
        cap.treu(camp)
    else:
        cap.posa(camp, valor)
    return True


# ------------------------------------------------------------ escena


def formata_escena(camps: dict[str, str]) -> str:
    return "<!-- " + "; ".join(f"{k}: {v}" for k, v in camps.items()) + " -->"


def posa_escena(cos: str, escena: Escena, camp: str, valor, salt: str = "\n") -> str:
    """El cos amb un camp de l'escena canviat. Si no canvia res, el mateix cos.

    Es conserva l'ordre dels camps que ja hi eren; un camp nou va al final.
    """
    valor = normalitza(camp, valor, escena=True)
    camps = dict(escena.metadades or {})
    if camps.get(camp, "") == valor:
        return cos
    if valor:
        camps[camp] = valor
    else:
        camps.pop(camp, None)
    if escena.meta_inici is not None:
        linia = cos[escena.meta_inici : escena.meta_fi]
        sagnat = _RE_SAGNAT.match(linia).group(0)
        nova = sagnat + formata_escena(camps) + salt_de(linia, "") if camps else ""
        return cos[: escena.meta_inici] + nova + cos[escena.meta_fi :]
    fi_titol = cos.find("\n", escena.inici)
    if fi_titol < 0:  # el títol és l'última línia i no té salt
        return cos + salt + formata_escena(camps)
    salt_titol = "\r\n" if fi_titol > 0 and cos[fi_titol - 1] == "\r" else "\n"
    return cos[: fi_titol + 1] + formata_escena(camps) + salt_titol + cos[fi_titol + 1 :]


# ------------------------------------------------------------ al disc


def instantania(arrel, capitol) -> None:
    """P4: abans del primer canvi de metadades de la sessió, l'estat del disc a `.versions/`.

    Si encara no s'ha desat res, ja la fa el primer desat (`Element.desa`). Una per
    capítol i sessió, perquè cada camp que es canvia no en deixi una de nova.
    """
    if getattr(capitol, "instantania_metadades", False):
        return
    capitol.instantania_metadades = True
    if capitol.instantania is None:
        return  # la farà el desat que ve, amb el fitxer tal com era
    dades = fitxer.llegeix_dades(capitol.cami)
    if dades is not None:
        versions.desa(arrel, capitol.relatiu, dades[0])


def aplica(arrel, capitol, ambit, camp: str, valor, permet_tancat: bool = False) -> bool:
    """Canvia un camp del capítol (`ambit` és `None`) o d'una escena (el seu índex) i el desa.

    És per als capítols que no són oberts a l'editor (l'outliner): si el capítol té
    canvis sense desar, llança `CalDesar`. Si ha canviat al disc, primer es torna a
    llegir. Un capítol tancat no es toca sense `permet_tancat`, llevat de tancar-lo.
    Torna si ha canviat res.
    """
    cessio.comprova(capitol.cami)
    if capitol.modificat:
        raise CalDesar(capitol.relatiu)
    if capitol.ha_canviat_al_disc():
        capitol.recarrega()
    obrir_o_canviar = not (ambit is None and camp == "tancat" and valor)
    if capitol.tancat and obrir_o_canviar and not permet_tancat:
        raise CapitolTancat(capitol.relatiu)
    doc = Document.de_text(capitol.document.text())
    if ambit is None:
        canviat = posa_capitol(doc, camp, valor)
    else:
        escenes = analitza(doc.cos).escenes
        if not 0 <= ambit < len(escenes):
            raise ValorNoValid(_("no hi ha cap escena {}").format(ambit))
        cos = posa_escena(doc.cos, escenes[ambit], camp, valor, doc.salt)
        canviat, doc.cos = cos != doc.cos, cos
    if not canviat:
        return False
    instantania(arrel, capitol)
    capitol.document = doc
    capitol.desa(permet_tancat=True)
    return True
