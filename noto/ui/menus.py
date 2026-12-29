"""La barra de menús: on va cada acció, en quin ordre i amb quins separadors.

Les accions es creen a `FinestraPrincipal._accions`; aquí només es col·loquen. Dins d'un menú,
`"|"` és un separador, un identificador és una acció (`FinestraPrincipal.accions`), `"@nom"` és un
menú que s'omple en obrir-lo (els projectes recents, les plantilles) i `Submenu` agrupa les que
van juntes. Cap submenú no en té un altre a dins, llevat dels `@`.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QPalette
from PySide6.QtWidgets import QApplication, QMenu

from ..i18n import N_, _
from . import icones
from .barra import nom_icona
from .temes import EstilTema

SEPARADOR = "|"


@dataclass(frozen=True)
class Submenu:
    titol: str
    icona: str
    entrades: tuple[str, ...]


MENUS: dict[str, tuple[str | Submenu, ...]] = {
    "fitxer": (
        Submenu(N_("Projectes"), "projectes", (
            "nou_projecte", "projectes", "obre_projecte", "|",
            "@recents", "@preferits", "preferit", "|",
            "desa_projecte_com", "tanca_projecte")),
        "|",
        "desa", "tanca_document",
        Submenu(N_("Versions"), "historic", ("instantania", "versions", "|", "retira_conflicte")),
        "|",
        Submenu(N_("Exporta"), "exporta", ("exporta_document", "exporta_resum", "|", "compila")),
        Submenu(N_("Pi (mode esclau)"), "envia_pi", ("envia_pi", "recupera_pi", "cancella_pi", "|", "ves_al_cedit", "|", "aparella_pi")),
        "|",
        "surt",
    ),
    "edita": (
        Submenu(N_("Cerca"), "cerca", (
            "cerca", "cerca_seguent", "cerca_anterior", "substitueix", "|",
            "cerca_projecte", "substitueix_projecte")),
        Submenu(N_("Recerca"), "vault_recerca", (
            "nova_idea", "|", "cita_a_la_nota", "enllac_a_la_nota", "retalla_zona", "|", "punt_de_llibre")),
        "|",
        Submenu(N_("Escriptura"), "llapis", (
            "negreta", "cursiva", "|", "mou_paragraf_amunt", "mou_paragraf_avall", "|",
            "suggeriments", "tipografia", "|", "edita_tancat")),
        Submenu(N_("Corrector"), "corrector", ("corrector", "|", "idioma_corrector", "tria_idioma")),
        "|",
        "preferencies",
    ),
    "marques": (
        Submenu(N_("Revisió"), "marca_comentari", (
            "marca_afegit", "marca_tret", "marca_substitucio", "|", "marca_comentari", "marca_ressalt")),
        Submenu(N_("Per a mi"), "marca_todo", ("marca_nota", "marca_todo", "marca_dubte")),
        Submenu(N_("Revisa"), "lateral_marques", (
            "llista_marques", "|", "marca_seguent", "marca_anterior", "|", "accepta_marca", "rebutja_marca")),
        "punts_de_llibre",
        "|",
        Submenu(N_("Notes al peu"), "nota_peu", ("nota_peu", "salta_nota", "|", "renumera_notes")),
    ),
    "projecte": (
        "dades_projecte", "estadistiques",
        "|",
        Submenu(N_("Crea"), "nou_capitol", ("nou_capitol", "nova_fitxa", "|", "nova_idea")),
        Submenu(N_("Capítol o fitxa seleccionats"), "nova_fitxa", (
            "canvia_titol", "@aplica_plantilla", "|", "aparicions", "mencions", "|",
            "mou_amunt", "mou_avall", "|", "retira")),
        Submenu(N_("Escenes"), "escena_nova", (
            "escena_nova", "metadades_escena", "|", "divideix_escena", "mou_escena_capitol", "|",
            "divideix_capitol", "uneix_capitol")),
        "|",
        Submenu(N_("Recerca"), "vault_recerca", (
            "etiquetes", "tasques", "carpetes", "|", "vault_recerca", "nou_vault", "treu_vault")),
        "|",
        "@plantilles", "separa_paragrafs",
    ),
    "visualitza": (
        "outliner", "pla", "taula", "concentracio", "mode_recerca",
        "|",
        Submenu(N_("Panells"), "arbre", (
            "arbre", "metadades", "esquema", "|", "barra_eines", "personalitza_barra")),
        Submenu(N_("Panell de consulta"), "consulta", (
            "consulta", "llegeix_document", "obre_consulta_a_editor", "|",
            "consulta_lectura", "sincronitza_consulta", "|",
            "consulta_a_sota", "consulta_costat", "consulta_dalt_baix", "|",
            "consulta_enrere", "consulta_endavant")),
        Submenu(N_("Composició"), "desa_composicio", (
            "restaura_composicio", "@composicions", "|", "desa_composicio", "desa_composicio_com")),
        "|",
        Submenu(N_("Document"), "document", (
            "plega_capcalera", "amaga_titols", "amaga_format", "|", "mostra_imatges", "numeros_linia")),
        Submenu(N_("Escriptura"), "maquina_escriure", ("maquina_escriure", "maquina_mode", "|", "enfocament")),
        Submenu(N_("Arbre i outliner"), "outliner", ("plega_tot", "desplega_tot", "|", "tots_els_fitxers")),
        "|",
        Submenu(N_("Lletra"), "lletra", ("amplia_lletra", "redueix_lletra", "mida_original")),
        # Els de fàbrica i els de l'usuari s'hi posen a `FinestraPrincipal._accions` i `_omple_temes`.
        Submenu(N_("Temes"), "edita_temes", ("edita_temes", "fons_grafic")),
    ),
    "ves": (
        "paleta",
        "|",
        "ves_a", "consulta_document",
        "|",
        "segueix_enllac", "enrere", "endavant",
        "|",
        "ves_a_arbre", "ves_a_consulta", "ves_a_pagina",
    ),
    "ajuda": ("ajuda", "|", "quant_a", "quant_a_qt"),
}

# Les que només són un botó de la barra, facultatiu: ni als menús ni a la paleta (demanat per l'usuari).
NOMES_BARRA = frozenset({"envia_copia_correu"})


def lletra(text: str) -> str:
    """La tecla d'accés d'un text de menú («Co&mpila…» → «m»), o buit."""
    text = text.replace("&&", "")
    i = text.find("&")
    return text[i + 1].lower() if 0 <= i < len(text) - 1 else ""


def amb_tecla(titol: str, usades: set[str]) -> str:
    """El títol amb una tecla d'accés que no sigui de les `usades` (i l'hi apunta): la primera
    inicial de paraula lliure i, si no n'hi ha, qualsevol lletra."""
    inicials = [j for j in range(len(titol)) if j == 0 or titol[j - 1] == " "]
    for j in inicials + list(range(len(titol))):
        if titol[j].isalpha() and titol[j].lower() not in usades:
            usades.add(titol[j].lower())
            return titol[:j] + "&" + titol[j:]
    return titol


def submenus(arrel: QObject) -> dict[QAction, QMenu]:
    """Els submenús de dins d'`arrel`, per l'acció que els obre. No es fa servir
    `QAction.menu()`: al PySide6 6.8 (el de Debian 13) lliga el menú a l'objecte Python de
    l'acció i, quan aquest desapareix, invalida el menú i els seus submenús («Internal C++
    object already deleted»)."""
    return {m.menuAction(): m for m in arrel.findChildren(QMenu)}


def omple(menus: dict[str, QMenu], accions: dict[str, QAction], dinamics: dict[str, QMenu]) -> None:
    """Posa les accions als menús, com diu `MENUS`."""
    def posa(menu: QMenu, entrada: str) -> None:
        if entrada == SEPARADOR:
            menu.addSeparator()
        elif entrada.startswith("@"):
            menu.addMenu(dinamics[entrada[1:]])
        else:
            menu.addAction(accions[entrada])

    for nom, entrades in MENUS.items():
        menu = menus[nom]
        soltes = [dinamics[e[1:]].title() if e.startswith("@") else accions[e].text()
                  for e in entrades if isinstance(e, str) and e != SEPARADOR]
        usades = {lletra(t) for t in soltes}
        for entrada in entrades:
            if isinstance(entrada, str):
                posa(menu, entrada)
                continue
            sub = menu.addMenu(amb_tecla(_(entrada.titol), usades))
            sub.menuAction().setObjectName(PREFIX_SUBMENU + entrada.icona)
            for e in entrada.entrades:
                posa(sub, e)


def amaga_buits(arrel: QObject) -> None:
    """Amaga els submenús de `MENUS` que no ensenyen cap opció (el mode recerca), i mostra els altres."""
    for a, menu in submenus(arrel).items():
        if a.objectName().startswith(PREFIX_SUBMENU):
            a.setVisible(any(x.isVisible() and not x.isSeparator() for x in menu.actions()))


def canvia_titol(arrel: QObject, icona: str, titol: str) -> None:
    """Un altre títol (sense traduir) per al submenú de `MENUS` amb aquesta icona, amb una tecla
    d'accés que no sigui la de cap veí."""
    tots = submenus(arrel)
    a = next(a for a in tots if a.objectName() == PREFIX_SUBMENU + icona)
    veins = next(m.actions() for m in tots.values() if a in m.actions())
    a.setText(amb_tecla(_(titol), {lletra(x.text()) for x in veins if x is not a}))


# Es marca mentre s'espera el retall i es desmarca sola: no és cap estat que s'hagi de veure.
D_UN_SOL_US = ("retalla_zona",)
PREFIX_SUBMENU = "submenu:"  # el nom de l'acció d'un submenú: el prefix i la seva icona


def pinta(arrel: QObject, accions: dict[str, QAction]) -> None:
    """Les icones dels menús, del color del text de la finestra. Una opció que es marca i es
    desmarca no en porta: la casella, que diu com està, no s'hi veuria."""
    pal = QApplication.palette()
    color = pal.color(QPalette.ColorRole.WindowText)
    # Fusion pinta la fila triada amb el color de la selecció; altres estils, amb un fons suau.
    fusion = QApplication.style().name().lower() == "fusion" or isinstance(QApplication.style(), EstilTema)
    triada = pal.color(QPalette.ColorRole.HighlightedText) if fusion else None
    for id_, a in accions.items():
        if icones.existeix(nom_icona(id_)):
            a.setIconVisibleInMenu(not a.isCheckable() or id_ in D_UN_SOL_US)
            a.setIcon(icones.icona(nom_icona(id_), color, triada=triada))
    for a in submenus(arrel):
        if a.objectName().startswith(PREFIX_SUBMENU):
            a.setIcon(icones.icona(a.objectName().removeprefix(PREFIX_SUBMENU), color, triada=triada))
