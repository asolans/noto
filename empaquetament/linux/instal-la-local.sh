#!/bin/sh
# Construeix i instal·la el Flatpak de Noto en aquest ordinador (instal·lació d'usuari)
# amb la versió local que toca: 0.11.1, 0.11.2… entre dues versions publicades.
# No toca cap etiqueta ni cap release (`02 - Empaquetament.md`, *Versions locals*).
set -eu

arrel=$(cd "$(dirname "$0")/../.." && pwd)
cd "$arrel"

versio=$(python3 empaquetament/linux/versio_local.py calcula)
# El fitxer de versió només existeix mentre es construeix: un paquet de release
# fet després no l'ha de portar.
trap 'rm -f noto/_versio_local.py' EXIT INT TERM

echo "Noto $versio: construint el Flatpak…"
mkdir -p build
flatpak run org.flatpak.Builder --user --force-clean --install \
    --state-dir=build/flatpak-estat build/flatpak \
    empaquetament/flatpak/io.github.asolans.Noto.yml > build/flatpak-local.log 2>&1 || {
    tail -20 build/flatpak-local.log
    echo "Error en construir (registre sencer: build/flatpak-local.log)" >&2
    exit 1
}

flatpak run --user io.github.asolans.Noto --prova-arrencada
echo "Instal·lat: Noto $versio"
