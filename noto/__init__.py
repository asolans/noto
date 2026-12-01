"""Noto: escriure, organitzar llibres i fer recerca, en una sola aplicació."""

__version__ = "0.12.0"

# Una instal·lació d'aquest ordinador entre dues versions publicades porta la seva
# pròpia versió (0.11.1, 0.11.2…), que escriu `empaquetament/linux/instal-la-local.sh`
# només mentre construeix el paquet (`02 - Empaquetament.md`, *Versions locals*).
try:
    from ._versio_local import VERSIO as __version__  # noqa: F401
except ImportError:
    pass

# Identificador de l'aplicació (Flatpak, .desktop, Wayland). Provisional: ha de ser
# un domini propi (vegeu «00 - Principis.md», §7).
APP_ID = "io.github.asolans.Noto"
