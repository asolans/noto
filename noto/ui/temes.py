"""Temes de colors de la interfície.

Un tema és una taula de colors per a cada rol de la paleta de Qt. L'editor, el
ressaltat del Markdown, l'enfocament i els panells en treuen tots els colors, de
manera que canviar el tema és canviar la paleta de l'aplicació.

Hi ha el del sistema (el que dona l'escriptori, sense tocar res), un de clar i
un de fosc, genèrics, un de contrast alt (blanc pur sobre negre pur) i els de
Phileas: el seu fosc (colors suaus sobre gris molt fosc), Fosc pur (els
mateixos colors sobre negre pur), Sèpia (tinta
marró sobre paper crema), Fòsfor (la pantalla verda d'un ordinador antic) i
WordPerfect (el 5.1 per a DOS: text gris sobre blau, menús grisos). Els de
l'usuari (`posa_propis`) són una taula més, calculada a partir dels pocs colors
del seu fitxer (`noto/nucli/temes_propis.py`).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle, QStyleFactory, QStyleOptionMenuItem

from ..i18n import _
from ..nucli import temes_propis as tp

SISTEMA, CLAR, FOSC, CONTRAST_ALT = "sistema", "clar", "fosc", "contrast_alt"
FOSC_PHILEAS, FOSC_PUR, SEPIA, FOSFOR, WORDPERFECT = "fosc_phileas", "fosc_pur", "sepia", "fosfor", "wordperfect"
PREFIX_PROPI = "propi_"  # i el nom del fitxer, sense extensió
PREVIA = "previa"  # el que s'està editant, sense desar

R = QPalette.ColorRole

# Quin rol és cada color d'un tema de l'usuari.
ROLS_PROPIS = {"fons": R.Base, "text": R.Text, "fons_panells": R.Window, "text_panells": R.WindowText,
               "seleccio": R.Highlight, "text_seleccio": R.HighlightedText, "enllac": R.Link}

# Gruix dels divisors (QSplitter.setHandleWidth): els de l'estil (4 a Fusion, 1 a Breeze) costen d'agafar,
# i 8 encara es fallava. Tota la franja respon al ratolí; sense el cursor a sobre, només s'hi veu una ratlla.
GRUIX_DIVISOR = 12

# Rol → color (actiu i inactiu); els de `_DESACTIVATS` van al grup dels ginys desactivats.
COLORS: dict[str, dict[QPalette.ColorRole, str]] = {
    CLAR: {
        R.Window: "#efefef", R.WindowText: "#1e1e1e",
        R.Base: "#ffffff", R.AlternateBase: "#f5f5f5", R.Text: "#1e1e1e",
        R.Button: "#e8e8e8", R.ButtonText: "#1e1e1e", R.BrightText: "#ffffff",
        R.Light: "#ffffff", R.Midlight: "#f2f2f2", R.Mid: "#b8b8b8", R.Dark: "#9f9f9f", R.Shadow: "#767676",
        R.Highlight: "#3074c9", R.HighlightedText: "#ffffff",
        R.Link: "#1d5fb4", R.LinkVisited: "#7a3fb4",
        R.ToolTipBase: "#ffffdc", R.ToolTipText: "#1e1e1e", R.PlaceholderText: "#8a8a8a",
        R.Accent: "#3074c9",
    },
    # Text #eeeeee sobre #191919 (contrast ≈ 15:1): clar, sense arribar al blanc pur.
    FOSC: {
        R.Window: "#2b2b2b", R.WindowText: "#eeeeee",
        R.Base: "#191919", R.AlternateBase: "#212121", R.Text: "#eeeeee",
        R.Button: "#353535", R.ButtonText: "#eeeeee", R.BrightText: "#ffffff",
        R.Light: "#4a4a4a", R.Midlight: "#3e3e3e", R.Mid: "#2f2f2f", R.Dark: "#121212", R.Shadow: "#0d0d0d",
        R.Highlight: "#3d7fd1", R.HighlightedText: "#ffffff",
        R.Link: "#7fb2f0", R.LinkVisited: "#b99cf0",
        R.ToolTipBase: "#3a3a3a", R.ToolTipText: "#eeeeee", R.PlaceholderText: "#8c8c8c",
        R.Accent: "#3d7fd1",
    },
    # El màxim contrast: blanc pur sobre negre pur (21:1), també als panells i als
    # menús. La finestra és gairebé negra perquè els panells es distingeixin de
    # l'editor; el text atenuat i els marcs, més clars que als altres foscos.
    CONTRAST_ALT: {
        R.Window: "#0a0a0a", R.WindowText: "#ffffff",
        R.Base: "#000000", R.AlternateBase: "#0f0f0f", R.Text: "#ffffff",
        R.Button: "#1a1a1a", R.ButtonText: "#ffffff", R.BrightText: "#ffffff",
        R.Light: "#5a5a5a", R.Midlight: "#3a3a3a", R.Mid: "#2a2a2a", R.Dark: "#000000", R.Shadow: "#000000",
        R.Highlight: "#1f5fbf", R.HighlightedText: "#ffffff",
        R.Link: "#8cc4ff", R.LinkVisited: "#d0b0ff",
        R.ToolTipBase: "#1a1a1a", R.ToolTipText: "#ffffff", R.PlaceholderText: "#a0a0a0",
        R.Accent: "#4d9fff",
    },
    # El fosc de Phileas: colors suaus sobre un negre blavós (el fons del terminal on
    # s'hi fa servir, no el #1d1f21 de la seva paleta de consola), la selecció en blau
    # pissarra i els accents en cian i lila.
    FOSC_PHILEAS: {
        R.Window: "#1e1b2a", R.WindowText: "#c5c8c6",
        R.Base: "#171421", R.AlternateBase: "#1b1826", R.Text: "#c5c8c6",
        R.Button: "#262336", R.ButtonText: "#c5c8c6", R.BrightText: "#eaeaea",
        R.Light: "#383450", R.Midlight: "#2e2b42", R.Mid: "#2c2940", R.Dark: "#0f0d16", R.Shadow: "#08070c",
        R.Highlight: "#34506a", R.HighlightedText: "#eaeaea",
        R.Link: "#81a2be", R.LinkVisited: "#b294bb",
        R.ToolTipBase: "#262336", R.ToolTipText: "#c5c8c6", R.PlaceholderText: "#7a7c7a",
        R.Accent: "#8abeb7",
    },
    # El fosc de Phileas sobre negre pur (per a pantalles OLED o per escriure a les
    # fosques): el text, la selecció i els accents són els seus; els grisos dels marcs,
    # neutres, sense el to blavós. La finestra és gairebé negra, perquè els panells i
    # les barres es distingeixin una mica de l'editor.
    FOSC_PUR: {
        R.Window: "#0a0a0a", R.WindowText: "#c5c8c6",
        R.Base: "#000000", R.AlternateBase: "#0c0c0c", R.Text: "#c5c8c6",
        R.Button: "#161616", R.ButtonText: "#c5c8c6", R.BrightText: "#eaeaea",
        R.Light: "#2e2e2e", R.Midlight: "#222222", R.Mid: "#1e1e1e", R.Dark: "#000000", R.Shadow: "#000000",
        R.Highlight: "#34506a", R.HighlightedText: "#eaeaea",
        R.Link: "#81a2be", R.LinkVisited: "#b294bb",
        R.ToolTipBase: "#161616", R.ToolTipText: "#c5c8c6", R.PlaceholderText: "#7a7c7a",
        R.Accent: "#8abeb7",
    },
    # Tinta marró sobre paper crema; la selecció, d'un to més torrat del mateix paper.
    SEPIA: {
        R.Window: "#eadfc4", R.WindowText: "#433422",
        R.Base: "#f4ecd8", R.AlternateBase: "#efe5cd", R.Text: "#433422",
        R.Button: "#e4d6b6", R.ButtonText: "#433422", R.BrightText: "#fffaf0",
        R.Light: "#fffaf0", R.Midlight: "#f0e6cf", R.Mid: "#b8a684", R.Dark: "#a89878", R.Shadow: "#6b5b3f",
        R.Highlight: "#d8c598", R.HighlightedText: "#1f160c",
        R.Link: "#2f4f6f", R.LinkVisited: "#8b3a1a",
        R.ToolTipBase: "#fffaf0", R.ToolTipText: "#433422", R.PlaceholderText: "#8a7a5a",
        R.Accent: "#7b5b33",
    },
    # Un sol verd sobre negre verdós; la selecció, en vídeo invers.
    FOSFOR: {
        R.Window: "#0d170d", R.WindowText: "#33dd55",
        R.Base: "#0a120a", R.AlternateBase: "#0f1c0f", R.Text: "#33dd55",
        R.Button: "#132213", R.ButtonText: "#33dd55", R.BrightText: "#88ffaa",
        R.Light: "#1f3a1f", R.Midlight: "#1a2e1a", R.Mid: "#163016", R.Dark: "#050a05", R.Shadow: "#000000",
        R.Highlight: "#33dd55", R.HighlightedText: "#0a120a",
        R.Link: "#88ffaa", R.LinkVisited: "#ffb000",
        R.ToolTipBase: "#132213", R.ToolTipText: "#88ffaa", R.PlaceholderText: "#2f9a43",
        R.Accent: "#33dd55",
    },
    # La paleta CGA: el text, gris sobre blau; els menús i els panells, grisos amb
    # text negre, com els programes de DOS; la selecció, blanc sobre negre. El
    # text atenuat és un gris blavós: el gris fosc de la CGA no es llegeix sobre el blau.
    # El gris del text és una mica més clar que el de la CGA (#aaaaaa), per llegir-lo
    # estona; el ressaltat de l'editor té colors propis (`EDITOR`).
    WORDPERFECT: {
        R.Window: "#aaaaaa", R.WindowText: "#000000",
        R.Base: "#0000aa", R.AlternateBase: "#00009a", R.Text: "#c8c8c8",
        R.Button: "#aaaaaa", R.ButtonText: "#000000", R.BrightText: "#ffffff",
        R.Light: "#ffffff", R.Midlight: "#d4d4d4", R.Mid: "#808080", R.Dark: "#555555", R.Shadow: "#000000",
        R.Highlight: "#000000", R.HighlightedText: "#ffffff",
        R.Link: "#55ffff", R.LinkVisited: "#ff55ff",
        R.ToolTipBase: "#00aaaa", R.ToolTipText: "#000000", R.PlaceholderText: "#8a8aff",
        R.Accent: "#00aaaa",
    },
}
_DESACTIVATS = {
    CLAR: {R.WindowText: "#9a9a9a", R.Text: "#9a9a9a", R.ButtonText: "#9a9a9a", R.Base: "#f4f4f4"},
    FOSC: {R.WindowText: "#6e6e6e", R.Text: "#6e6e6e", R.ButtonText: "#6e6e6e", R.Base: "#212121"},
    CONTRAST_ALT: {R.WindowText: "#8a8a8a", R.Text: "#8a8a8a", R.ButtonText: "#8a8a8a", R.Base: "#0a0a0a"},
    FOSC_PHILEAS: {R.WindowText: "#5c5a66", R.Text: "#5c5a66", R.ButtonText: "#5c5a66", R.Base: "#1b1826"},
    FOSC_PUR: {R.WindowText: "#5a5a5a", R.Text: "#5a5a5a", R.ButtonText: "#5a5a5a", R.Base: "#0a0a0a"},
    SEPIA: {R.WindowText: "#a89878", R.Text: "#a89878", R.ButtonText: "#a89878", R.Base: "#efe6d0"},
    FOSFOR: {R.WindowText: "#1f5f2f", R.Text: "#1f5f2f", R.ButtonText: "#1f5f2f", R.Base: "#0d160d"},
    WORDPERFECT: {R.WindowText: "#555555", R.Text: "#7a7acc", R.ButtonText: "#555555", R.Base: "#00008f"},
}

# Colors propis del ressaltat de l'editor (`editor.Ressaltador`), per als temes on els
# que es treuen de la paleta (barreges del text i del fons) no es llegeixen prou. Les
# claus que no hi són es calculen com sempre. A WordPerfect, com al 5.1: la negreta i
# els títols en blanc brillant, i els colors vius de la CGA per a la resta.
EDITOR: dict[str, dict[str, str]] = {
    WORDPERFECT: {
        "titol": "#ffffff", "negreta": "#ffffff", "cursiva": "#ffff55", "escena": "#55ffff",
        "signe": "#8a8aff", "yaml": "#9a9aff", "yaml_clau": "#55ffff", "comentari": "#8a8aff",
        "codi": "#55ff55", "adreca": "#8a8aff", "etiqueta": "#55ffff",
        "afegit": "#55ff55", "tret": "#ff5555", "ressalt": "#aa5500", "ressalt_text": "#ffffff",
        "vermell": "#ff5555", "enfocament": "#5a5ac8",
    },
}


# Els temes de l'usuari (i la vista prèvia de l'editor de temes), per identificador.
_propis: dict[str, tp.Tema] = {}


def posa_propis(temes: dict[str, tp.Tema]) -> None:
    """Els temes de l'usuari que hi ha, pel nom del fitxer sense extensió."""
    _propis.clear()
    _propis.update({PREFIX_PROPI + nom: tema for nom, tema in temes.items()})


def posa_previa(tema: tp.Tema | None) -> None:
    """El tema que s'aplica amb l'identificador `PREVIA`."""
    if tema is None:
        _propis.pop(PREVIA, None)
    else:
        _propis[PREVIA] = tema


def propis() -> dict[str, tp.Tema]:
    """Els temes de l'usuari, per identificador i en l'ordre dels menús."""
    return {codi: tema for codi, tema in _propis.items() if codi != PREVIA}


def existeix(tema: str) -> bool:
    return tema == SISTEMA or tema in COLORS or tema in _propis


def _taules(tema: str) -> tuple[dict, dict, dict, tp.FonsGrafic]:
    """Els colors, els dels ginys desactivats, els propis de l'editor i el fons gràfic."""
    if tema in _propis:
        colors, desactivats = tp.paleta(_propis[tema].colors)
        return ({R[nom]: c for nom, c in colors.items()}, {R[nom]: c for nom, c in desactivats.items()},
                dict(_propis[tema].editor), _propis[tema].grafic)
    return COLORS.get(tema, {}), _DESACTIVATS.get(tema, {}), EDITOR.get(tema, {}), tp.FonsGrafic()


def com_a_propi(tema: str, nom: str) -> tp.Tema:
    """Una còpia del tema (també el del sistema, tal com es veu ara) per editar-la."""
    if tema in _propis:
        return tp.Tema(nom, dict(_propis[tema].colors), dict(_propis[tema].editor), _propis[tema].grafic)
    if tema in COLORS:
        colors = {clau: COLORS[tema][rol] for clau, rol in ROLS_PROPIS.items()}
    else:
        pal = _Estat.paleta if _Estat.paleta is not None and actual() != SISTEMA else QApplication.palette()
        colors = {clau: pal.color(QPalette.ColorGroup.Active, rol).name() for clau, rol in ROLS_PROPIS.items()}
    return tp.Tema(nom, colors, dict(EDITOR.get(tema, {})))


def noms() -> list[tuple[str, str]]:
    """(identificador, nom per mostrar), en l'ordre dels menús: els de fàbrica i els de l'usuari."""
    return noms_de_fabrica() + [(codi, tema.nom) for codi, tema in propis().items()]


def noms_de_fabrica() -> list[tuple[str, str]]:
    return [(SISTEMA, _("Del sistema")), (CLAR, _("Clar")), (FOSC, _("Fosc")),
            (FOSC_PHILEAS, _("Fosc Phileas")), (FOSC_PUR, _("Fosc pur")), (CONTRAST_ALT, _("Contrast alt")), (SEPIA, _("Sèpia")), (FOSFOR, _("Fòsfor")), (WORDPERFECT, _("WordPerfect"))]


def nom_accio(tema: str) -> str:
    """El nom al menú i a les dreceres, que s'ha d'entendre sol (a la paleta d'ordres)."""
    if tema in _propis:
        return _("Tema «{}»").format(_propis[tema].nom.replace("&", "&&"))
    return {SISTEMA: _("Tema del sistema"), CLAR: _("Tema clar"), FOSC: _("Tema fosc"),
            FOSC_PHILEAS: _("Tema fosc Phileas"), FOSC_PUR: _("Tema fosc pur"), CONTRAST_ALT: _("Tema de contrast alt"), SEPIA: _("Tema sèpia"), FOSFOR: _("Tema fòsfor"), WORDPERFECT: _("Tema WordPerfect")}[tema]


def colors_editor(tema: str | None = None) -> dict[str, QColor]:
    """Els colors propis del ressaltat per al tema (l'actual, si no se'n diu cap)."""
    return {clau: QColor(c) for clau, c in _taules(tema or actual())[2].items()}


def fons_grafic() -> tp.FonsGrafic:
    """El del tema aplicat; és fals si el fons de l'editor és llis."""
    return _Estat.taules[3]


def color_separador(pal: QPalette, grup: QPalette.ColorGroup = QPalette.ColorGroup.Active) -> QColor:
    """El de les ratlles que separen els grups d'un menú: entre el fons i el text."""
    fons, text = pal.color(grup, R.Window), pal.color(grup, R.WindowText)
    t = 0.35
    return QColor(round(fons.red() * (1 - t) + text.red() * t), round(fons.green() * (1 - t) + text.green() * t),
                  round(fons.blue() * (1 - t) + text.blue() * t))


class EstilTema(QProxyStyle):
    """Fusion, amb les fletxes de plegar dels arbres del color del text de la vista i els
    separadors dels menús visibles.

    Fusion pinta les fletxes amb el color del text de la finestra, que és el mateix que el
    de la vista en gairebé tots els temes; a WordPerfect, no (text negre sobre gris a
    la finestra, gris sobre blau a la vista) i les fletxes no es veien. Els separadors,
    amb un color tret del fons enfosquit: amb un fons fosc (el tema fosc del sistema, al
    Flatpak) no es veien.
    """

    def __init__(self):
        super().__init__("Fusion")

    def drawControl(self, element, opcio, pintor, giny=None) -> None:
        if element == QStyle.ControlElement.CE_MenuItem and isinstance(opcio, QStyleOptionMenuItem) \
                and opcio.menuItemType == QStyleOptionMenuItem.MenuItemType.Separator and not opcio.text:
            pintor.save()
            pintor.setPen(color_separador(opcio.palette))
            r = opcio.rect
            y = r.center().y()
            pintor.drawLine(r.left() + 4, y, r.right() - 4, y)
            pintor.restore()
            return
        super().drawControl(element, opcio, pintor, giny)

    def drawPrimitive(self, element, opcio, pintor, giny=None) -> None:
        if element == QStyle.PrimitiveElement.PE_IndicatorBranch:
            original = QPalette(opcio.palette)
            pal = QPalette(original)
            for grup in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):
                pal.setColor(grup, R.WindowText, original.color(grup, R.Text))
            opcio.palette = pal
            try:
                super().drawPrimitive(element, opcio, pintor, giny)
            finally:
                opcio.palette = original
            return
        super().drawPrimitive(element, opcio, pintor, giny)


def es_fosc(tema: str) -> bool:
    """Si el fons del text és fosc (per a la barra de títol i els diàlegs del sistema)."""
    return QColor(_taules(tema)[0][R.Base]).lightness() < 128


def paleta(tema: str) -> QPalette:
    pal = QPalette()
    colors, desactivats = _taules(tema)[:2]
    for rol, color in colors.items():
        pal.setColor(QPalette.ColorGroup.Active, rol, QColor(color))
        pal.setColor(QPalette.ColorGroup.Inactive, rol, QColor(color))
        pal.setColor(QPalette.ColorGroup.Disabled, rol, QColor(color))
    for rol, color in desactivats.items():
        pal.setColor(QPalette.ColorGroup.Disabled, rol, QColor(color))
    return pal


class _Estat:
    """L'estil i la paleta de l'escriptori, recordats abans de canviar-los per primer cop."""

    tema = SISTEMA
    taules: tuple[dict, dict, dict, tp.FonsGrafic] = ({}, {}, {}, tp.FonsGrafic())  # les del tema aplicat: un de l'usuari pot canviar
    estil: str | None = None
    paleta: QPalette | None = None
    estil_tema: QProxyStyle | None = None


def actual() -> str:
    return _Estat.tema


def aplica(tema: str) -> bool:
    """Posa el tema a tota l'aplicació i torna si ha canviat. Un identificador desconegut és el del sistema."""
    app = QApplication.instance()
    if app is None:
        return False
    tema = tema if existeix(tema) else SISTEMA
    taules = _taules(tema)
    primer = _Estat.estil is None
    if primer:
        _Estat.estil = app.style().name()
        _Estat.paleta = QPalette(app.palette())
    if tema == actual() and taules == _Estat.taules:
        if primer and tema == SISTEMA and _Estat.estil.casefold() == "fusion":
            # Fusion del sistema (al Flatpak, sempre): el mateix, amb els separadors visibles.
            # La paleta no es posa: continua seguint la de l'escriptori (fosca o clara).
            _Estat.estil_tema = EstilTema()
            app.setStyle(_Estat.estil_tema)
        return False
    if tema == actual() and taules[:3] == _Estat.taules[:3]:
        _Estat.taules = taules  # només el fons gràfic: ni l'estil ni la paleta no canvien
        return True
    hints = QGuiApplication.styleHints()
    if tema == SISTEMA:
        if _Estat.estil.casefold() == "fusion":
            _Estat.estil_tema = EstilTema()
            app.setStyle(_Estat.estil_tema)
        else:
            app.setStyle(QStyleFactory.create(_Estat.estil) or _Estat.estil)
        app.setPalette(_Estat.paleta)
        hints.unsetColorScheme()
    else:
        # Fusion pinta amb la paleta tal com és, igual a Linux i a Windows (P10).
        _Estat.estil_tema = EstilTema()  # l'aplicació se'l queda; aquí, perquè Python no l'esborri
        app.setStyle(_Estat.estil_tema)
        app.setPalette(paleta(tema))
        # La barra de títol i els diàlegs del sistema, si la plataforma ho permet.
        hints.setColorScheme(Qt.ColorScheme.Dark if es_fosc(tema) else Qt.ColorScheme.Light)
    _Estat.tema, _Estat.taules = tema, taules
    return True
