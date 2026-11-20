"""Temes de colors de la interfície.

Un tema és una taula de colors per a cada rol de la paleta de Qt. L'editor, el
ressaltat del Markdown, l'enfocament i els panells en treuen tots els colors, de
manera que canviar el tema és canviar la paleta de l'aplicació.

De moment n'hi ha tres: el del sistema (el que dona l'escriptori, sense tocar
res), un de clar i un de fosc, tots dos genèrics. Més endavant, un tema propi
serà una taula més (per exemple, llegida d'un fitxer de text, P1).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from ..i18n import _

SISTEMA, CLAR, FOSC = "sistema", "clar", "fosc"

R = QPalette.ColorRole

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
    FOSC: {
        R.Window: "#2b2b2b", R.WindowText: "#e3e3e3",
        R.Base: "#1f1f1f", R.AlternateBase: "#262626", R.Text: "#e3e3e3",
        R.Button: "#353535", R.ButtonText: "#e3e3e3", R.BrightText: "#ffffff",
        R.Light: "#4a4a4a", R.Midlight: "#3e3e3e", R.Mid: "#2f2f2f", R.Dark: "#181818", R.Shadow: "#0d0d0d",
        R.Highlight: "#3d7fd1", R.HighlightedText: "#ffffff",
        R.Link: "#7fb2f0", R.LinkVisited: "#b99cf0",
        R.ToolTipBase: "#3a3a3a", R.ToolTipText: "#e3e3e3", R.PlaceholderText: "#8c8c8c",
        R.Accent: "#3d7fd1",
    },
}
_DESACTIVATS = {
    CLAR: {R.WindowText: "#9a9a9a", R.Text: "#9a9a9a", R.ButtonText: "#9a9a9a", R.Base: "#f4f4f4"},
    FOSC: {R.WindowText: "#6e6e6e", R.Text: "#6e6e6e", R.ButtonText: "#6e6e6e", R.Base: "#262626"},
}


def noms() -> list[tuple[str, str]]:
    """(identificador, nom per mostrar), en l'ordre dels menús."""
    return [(SISTEMA, _("Del sistema")), (CLAR, _("Clar")), (FOSC, _("Fosc"))]


def nom_accio(tema: str) -> str:
    """El nom al menú i a les dreceres, que s'ha d'entendre sol (a la paleta d'ordres)."""
    return {SISTEMA: _("Tema del sistema"), CLAR: _("Tema clar"), FOSC: _("Tema fosc")}[tema]


def paleta(tema: str) -> QPalette:
    pal = QPalette()
    for rol, color in COLORS[tema].items():
        pal.setColor(QPalette.ColorGroup.Active, rol, QColor(color))
        pal.setColor(QPalette.ColorGroup.Inactive, rol, QColor(color))
        pal.setColor(QPalette.ColorGroup.Disabled, rol, QColor(color))
    for rol, color in _DESACTIVATS[tema].items():
        pal.setColor(QPalette.ColorGroup.Disabled, rol, QColor(color))
    return pal


class _Estat:
    """L'estil i la paleta de l'escriptori, recordats abans de canviar-los per primer cop."""

    tema = SISTEMA
    estil: str | None = None
    paleta: QPalette | None = None


def actual() -> str:
    return _Estat.tema


def aplica(tema: str) -> bool:
    """Posa el tema a tota l'aplicació i torna si ha canviat. Un identificador desconegut és el del sistema."""
    app = QApplication.instance()
    if app is None:
        return False
    tema = tema if tema in COLORS else SISTEMA
    if tema == actual():
        return False
    if _Estat.estil is None:
        _Estat.estil = app.style().name()
        _Estat.paleta = QPalette(app.palette())
    hints = QGuiApplication.styleHints()
    if tema == SISTEMA:
        app.setStyle(QStyleFactory.create(_Estat.estil) or _Estat.estil)
        app.setPalette(_Estat.paleta)
        hints.unsetColorScheme()
    else:
        # Fusion pinta amb la paleta tal com és, igual a Linux i a Windows (P10).
        app.setStyle("Fusion")
        app.setPalette(paleta(tema))
        # La barra de títol i els diàlegs del sistema, si la plataforma ho permet.
        hints.setColorScheme(Qt.ColorScheme.Dark if tema == FOSC else Qt.ColorScheme.Light)
    _Estat.tema = tema
    return True
