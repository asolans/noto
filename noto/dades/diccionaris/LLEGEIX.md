# Diccionaris del corrector

Noto els fa servir quan el sistema no en té (Windows, o el Flatpak sense l'idioma
instal·lat): els de les carpetes del sistema tenen prioritat (`noto/nucli/corrector.py`).
Són els fitxers de Hunspell tal com els distribueix Debian 13, sense canvis.

| Fitxers | Diccionari | Versió | Llicència |
|---|---|---|---|
| `ca.aff`, `ca.dic` | Català (general), de Softcatalà: <https://github.com/Softcatala/catalan-dict-tools>. © 2002-2008 Joan Moratinos, 2013-2025 Jaume Ortolà. | 3.0.9 (paquet `hunspell-ca` 3.0.9+repack1-2) | GPL-2.0-or-later i LGPL-2.1-or-later |
| `es_ES.aff`, `es_ES.dic` | Castellà, del projecte RLA-ES (diccionaris de LibreOffice): <https://github.com/sbosio/rla-es>. © Santiago Bosio. | Paquet `hunspell-es` 1:25.2.3-1 | GPL-3.0-or-later, LGPL-3.0-or-later o MPL-1.1-or-later |

Noto els distribueix sota la GPL-3.0-or-later (el text és a `LICENSE`, a l'arrel), que
totes dues llicències permeten. Per actualitzar-los, es copien d'una Debian al dia
(`/usr/share/hunspell/`) i es canvia aquesta taula.
