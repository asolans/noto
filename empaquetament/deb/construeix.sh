#!/bin/sh
# Paquet .deb de Noto (`02 - Empaquetament.md`, *Linux: paquet .deb*).
#
#   empaquetament/deb/construeix.sh            la versió de noto/__init__.py (una release)
#   empaquetament/deb/construeix.sh --local    la versió local (0.12.1, 0.12.2…)
#   empaquetament/deb/construeix.sh --autonom  amb el seu PySide6 (es pot combinar amb --local)
#
# Sense --autonom fa dist/noto_<versió>-1_amd64.deb, per a Debian 13 i derivades amb
# PySide6 6.8 o posterior: Qt i PySide6 són els de Debian (Depends) i dins del paquet només
# hi ha el codi de Noto i pypdfium2, que Debian no té. Amb --autonom fa
# dist/noto_<versió>-1_amd64_autonom.deb, que porta també PySide6 i Qt (podats amb
# poda_pyside.py) i només demana les biblioteques del sistema que Qt necessita: per a
# Ubuntu 24.04, Linux Mint 22 i posteriors. Les rodes són les del Flatpak (l'URL i el
# sha256 es llegeixen del seu manifest).
set -eu
umask 022

arrel=$(cd "$(dirname "$0")/../.." && pwd)
cd "$arrel"

autonom=
for opcio in "$@"; do
    case $opcio in
        --local)
            python3 empaquetament/linux/versio_local.py calcula > /dev/null
            trap 'rm -f noto/_versio_local.py' EXIT INT TERM ;;
        --autonom) autonom=1 ;;
        *) echo "Opció desconeguda: $opcio" >&2; exit 2 ;;
    esac
done
versio=$(python3 -c 'import noto; print(noto.__version__)')
revisio=1
paquet="noto_${versio}-${revisio}_amd64${autonom:+_autonom}.deb"

# Qui el fa: el de git, si no es diu una altra cosa (Debian demana «Nom <correu>»).
responsable=${NOTO_RESPONSABLE:-"$(git config user.name) <$(git config user.email)>"}

arrel_deb=build/deb/arrel
rm -rf build/deb
mkdir -p "$arrel_deb/DEBIAN" build/deb-baixades dist

# -- Les rodes del manifest del Flatpak, comprovades amb el seu sha256.
# baixa <inici del nom de la roda>: escriu el camí del fitxer (baixat si no hi era).
baixa() {
    roda=$(python3 -P - "$1" <<'EOF'
import re, sys
text = open("empaquetament/flatpak/io.github.asolans.Noto.yml", encoding="utf-8").read()
m = re.search(r"url: (\S*/" + re.escape(sys.argv[1]) + r"-[^/\s]*\.whl)\s+sha256: ([0-9a-f]{64})", text)
print(m.group(1), m.group(2))
EOF
)
    url=${roda% *}
    sha=${roda#* }
    fitxer="build/deb-baixades/$(basename "$url")"
    if [ ! -f "$fitxer" ] || ! echo "$sha  $fitxer" | sha256sum -c --quiet - 2>/dev/null; then
        echo "Baixant $(basename "$url")…" >&2
        curl -fsSL -o "$fitxer" "$url"
        echo "$sha  $fitxer" | sha256sum -c --quiet - >&2
    fi
    echo "$fitxer"
}

# desempaqueta <roda> <carpeta> <paquet>…: només els mòduls (no les ordres ni les
# metadades de pip); les llicències van a doc.
desempaqueta() {
    python3 -P - "$@" <<'EOF'
import sys, zipfile
roda, desti, *paquets = sys.argv[1:]
with zipfile.ZipFile(roda) as z:
    for nom in z.namelist():
        if nom.split("/")[0] in paquets:
            z.extract(nom, desti)
EOF
}

fitxer_roda=$(baixa pypdfium2)
lib="$arrel_deb/usr/lib/noto"
mkdir -p "$lib"
desempaqueta "$fitxer_roda" "$lib" pypdfium2 pypdfium2_raw pypdfium2_cfg
if [ -n "$autonom" ]; then
    roda_shiboken=$(baixa shiboken6)
    roda_pyside=$(baixa pyside6_essentials)
    desempaqueta "$roda_shiboken" "$lib" shiboken6
    desempaqueta "$roda_pyside" "$lib" PySide6
    python3 -P empaquetament/deb/poda_pyside.py "$lib"
fi

# -- Typst, el motor de PDF de pandoc (el binari estàtic oficial, el del manifest del
# Flatpak): Debian no en té paquet. `compilacio.typst` el busca a /usr/lib/noto/typst/.
typst_url_sha=$(python3 -P - <<'EOF'
import re
text = open("empaquetament/flatpak/io.github.asolans.Noto.yml", encoding="utf-8").read()
m = re.search(r"url: (\S*/typst-x86_64-unknown-linux-musl\.tar\.xz)\s+sha256: ([0-9a-f]{64})", text)
print(m.group(1), m.group(2))
EOF
)
typst_url=${typst_url_sha% *}
typst_sha=${typst_url_sha#* }
fitxer_typst="build/deb-baixades/typst-$(basename "$(dirname "$typst_url")")-x86_64-unknown-linux-musl.tar.xz"
if [ ! -f "$fitxer_typst" ] || ! echo "$typst_sha  $fitxer_typst" | sha256sum -c --quiet - 2>/dev/null; then
    echo "Baixant $(basename "$fitxer_typst")…" >&2
    curl -fsSL -o "$fitxer_typst" "$typst_url"
    echo "$typst_sha  $fitxer_typst" | sha256sum -c --quiet - >&2
fi
mkdir -p build/deb/typst
tar -xJf "$fitxer_typst" -C build/deb/typst --strip-components=1
install -Dm755 build/deb/typst/typst "$lib/typst/typst"
"$lib/typst/typst" --version >&2

# -- El codi de Noto: el que és a git, més la versió local si n'hi ha.
git ls-files -z noto | xargs -0 -I{} install -Dm644 {} "$lib/{}"
[ -f noto/_versio_local.py ] && install -Dm644 noto/_versio_local.py "$lib/noto/_versio_local.py"

# -- Les ordres: el Python del sistema amb /usr/lib/noto davant (-P: sense /usr/bin).
for ordre in noto:noto.cli noto-gui:noto.ui.aplicacio; do
    nom=${ordre%%:*}
    modul=${ordre#*:}
    install -d "$arrel_deb/usr/bin"
    cat > "$arrel_deb/usr/bin/$nom" <<EOF
#!/usr/bin/python3 -P
import sys
sys.path.insert(0, "/usr/lib/noto")
from $modul import main
sys.exit(main())
EOF
    chmod 755 "$arrel_deb/usr/bin/$nom"
done

# -- Escriptori, icona, metadades i llicències (com al Flatpak).
install -Dm644 empaquetament/linux/io.github.asolans.Noto.desktop \
    "$arrel_deb/usr/share/applications/io.github.asolans.Noto.desktop"
install -Dm644 noto/dades/noto.svg \
    "$arrel_deb/usr/share/icons/hicolor/scalable/apps/io.github.asolans.Noto.svg"
install -Dm644 empaquetament/linux/io.github.asolans.Noto.metainfo.xml \
    "$arrel_deb/usr/share/metainfo/io.github.asolans.Noto.metainfo.xml"
python3 empaquetament/linux/versio_local.py metainfo \
    "$arrel_deb/usr/share/metainfo/io.github.asolans.Noto.metainfo.xml"
doc="$arrel_deb/usr/share/doc/noto"
install -Dm644 LICENSE "$doc/LICENSE"
# llicencies <roda> <carpeta>: els textos de llicència de la roda (els de .dist-info).
llicencies() {
    python3 -P - "$@" <<'EOF'
import sys, zipfile
from pathlib import Path
with zipfile.ZipFile(sys.argv[1]) as z:
    for nom in z.namelist():
        parts = nom.split("/")
        if not parts[0].endswith(".dist-info") or nom.endswith("/"):
            continue
        if "/licenses/" in nom:
            relatiu = nom.split("/licenses/", 1)[1]
        elif parts[-1].upper().startswith(("LICENSE", "COPYING")):
            relatiu = parts[-1]
        else:
            continue
        desti = Path(sys.argv[2]) / relatiu
        desti.parent.mkdir(parents=True, exist_ok=True)
        desti.write_bytes(z.read(nom))
EOF
}
llicencies "$fitxer_roda" "$doc/pypdfium2"
install -Dm644 build/deb/typst/LICENSE "$doc/typst/LICENSE"
install -Dm644 build/deb/typst/NOTICE "$doc/typst/NOTICE"
if [ -n "$autonom" ]; then
    llicencies "$roda_pyside" "$doc/PySide6"
    llicencies "$roda_shiboken" "$doc/shiboken6"
fi
cat > "$doc/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Noto
Source: https://github.com/asolans/noto

Files: *
License: GPL-3.0-or-later
 El text sencer és a /usr/share/doc/noto/LICENSE.

Files: usr/lib/noto/noto/dades/diccionaris/*
License: GPL-2.0-or-later or LGPL-2.1-or-later (català);
 GPL-3.0-or-later or LGPL-3.0-or-later or MPL-1.1-or-later (castellà)
 Origen i llicències: usr/lib/noto/noto/dades/diccionaris/LLEGEIX.md.

Files: usr/lib/noto/typst/*
License: Apache-2.0 (Typst)
 El binari oficial, sense canvis. Els textos són a /usr/share/doc/noto/typst/.

Files: usr/lib/noto/pypdfium2*
License: Apache-2.0 or BSD-3-Clause (pypdfium2); BSD-3-Clause i altres (PDFium)
 Els textos són a /usr/share/doc/noto/pypdfium2/.
EOF
if [ -n "$autonom" ]; then
    cat >> "$doc/copyright" <<EOF

Files: usr/lib/noto/PySide6/* usr/lib/noto/shiboken6/*
License: LGPL-3.0-only or GPL-2.0-only or GPL-3.0-only (PySide6, shiboken6 i Qt)
 Les rodes oficials de PyPI (PySide6-Essentials i shiboken6), sense canvis, de les quals
 s'han tret els mòduls que Noto no fa servir. Els textos són a
 /usr/share/doc/noto/PySide6/ i /usr/share/doc/noto/shiboken6/.
EOF
fi

# -- Python compila els .py en instal·lar-lo i n'esborra la memòria cau en treure'l.
cat > "$arrel_deb/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = configure ]; then
    python3 -m compileall -q /usr/lib/noto >/dev/null 2>&1 || true
fi
EOF
cat > "$arrel_deb/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
find /usr/lib/noto -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
EOF
chmod 755 "$arrel_deb/DEBIAN/postinst" "$arrel_deb/DEBIAN/prerm"

mida=$(du -sk --exclude=DEBIAN "$arrel_deb" | cut -f1)
if [ -n "$autonom" ]; then
    # El que necessiten les biblioteques i els connectors de Qt que porta (ldd a Ubuntu
    # 24.04; el tema de GTK, opcional, no). Els noms valen també a Debian 13.
    depen="python3 (>= 3.11), libhunspell-1.7-0, libdbus-1-3, libegl1, libgl1, libfontconfig1, libfreetype6, libglib2.0-0, libx11-6, libx11-xcb1, libxcb1, libxcb-cursor0, libxcb-glx0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render0, libxcb-render-util0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-util1, libxcb-xfixes0, libxcb-xkb1, libxkbcommon0, libxkbcommon-x11-0, libwayland-client0, libwayland-cursor0, libwayland-egl1"
else
    pyside="(>= 6.8)"
    depen="python3 (>= 3.11), python3-pyside6.qtcore $pyside, python3-pyside6.qtgui $pyside, python3-pyside6.qtwidgets $pyside, python3-pyside6.qtsvg $pyside, python3-pyside6.qtdbus $pyside, libhunspell-1.7-0"
fi
cat > "$arrel_deb/DEBIAN/control" <<EOF
Package: noto
Version: ${versio}-${revisio}
Architecture: amd64
Maintainer: $responsable
Installed-Size: $mida
Depends: $depen
Recommends: hunspell-ca, hunspell-es, pandoc, libsecret-1-0
Section: editors
Priority: optional
Homepage: https://github.com/asolans/noto
Description: Escriure, organitzar llibres i fer recerca, en una sola aplicació
 Noto és un editor de Markdown per a textos llargs que llegeix i escriu
 projectes Fàbula i vaults d'Obsidian. Els fitxers continuen sent Markdown
 pla amb capçalera YAML.
EOF

dpkg-deb --root-owner-group --build "$arrel_deb" "dist/$paquet" > /dev/null
echo "dist/$paquet ($(du -h "dist/$paquet" | cut -f1))"
