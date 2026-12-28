"""El mode recerca (Visualitza → Mode recerca): què s'amaga de la part literària.

Només canvia el que es veu: l'arbre, els menús, la barra d'eines i els laterals. Cap funció no
treballa diferent per sota, i un enllaç a un capítol s'obre igualment. Una acció amagada tampoc
no surt a la paleta ni respon a la seva drecera (ho fa Qt amb `QAction.setVisible`).

Una acció nova que només tingui sentit amb un manuscrit va a `LITERARIES`; si no, a la llista
de les comunes de `proves/test_ui.py` (`ModeRecerca`), que falla si no és a cap de les dues.
"""

from __future__ import annotations

from ..nucli.idees import GRUP as IDEES

RECERCA = "recerca"
LITERARIES = frozenset({
    "compila", "exporta_resum", "outliner", "pla", "estadistiques", "separa_paragrafs", "aparicions", "edita_tancat",
    # capítols i escenes
    "nou_capitol", "mou_amunt", "mou_avall", "escena_nova", "divideix_escena", "mou_escena_capitol",
    "divideix_capitol", "uneix_capitol", "metadades_escena",
    # la revisió del manuscrit: al vault només hi ha les marques per a mi (`revisio.PER_A_MI`)
    "marca_afegit", "marca_tret", "marca_substitucio", "marca_comentari", "marca_ressalt",
    "accepta_marca", "rebutja_marca",
})
# Els grups de l'arbre que es continuen veient: el vault (o la carpeta `recerca/`) i les idees.
GRUPS = frozenset({RECERCA, IDEES})
