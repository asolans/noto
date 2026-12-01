#!/bin/sh
# Paquet .deb de Noto per a Debian 13 i derivades amb PySide6 6.8 o posterior
# (`02 - Empaquetament.md`, *Linux: paquet .deb*).
#
#   empaquetament/deb/construeix.sh            la versió de noto/__init__.py (una release)
#   empaquetament/deb/construeix.sh --local    la versió local (0.12.1, 0.12.2…)
#
# Fa dist/noto_<versió>-1_amd64.deb. Qt i PySide6 són els de Debian (Depends); dins del
# paquet només hi ha el codi de Noto i pypdfium2, que Debian no té: la mateixa roda que el
# Flatpak (l'URL i el sha256 es llegeixen del seu manifest). Per això és amd64 i no all.
set -eu
umask 022

arrel=$(cd "$(dirname "$0")/../.." && pwd)
cd "$arrel"

if [ "${1:-}" = "--local" ]; then
    python3 empaquetament/linux/versio_local.py calcula > /dev/null
    trap 'rm -f noto/_versio_local.py' EXIT INT TERM
fi
versio=$(python3 -c 'import noto; print(noto.__version__)')
revisio=1
paquet="noto_${versio}-${revisio}_amd64.deb"

# Qui el fa: el de git, si no es diu una altra cosa (Debian demana «Nom <correu>»).
responsable=${NOTO_RESPONSABLE:-"$(git config user.name) <$(git config user.email)>"}

arrel_deb=build/deb/arrel
rm -rf build/deb
mkdir -p "$arrel_deb/DEBIAN" build/deb-baixades dist

# -- pypdfium2: la roda del manifest del Flatpak, comprovada amb el seu sha256.
roda=$(python3 -P - <<'EOF'
import re
text = open("empaquetament/flatpak/io.github.asolans.Noto.yml", encoding="utf-8").read()
m = re.search(r"url: (\S*/pypdfium2-[^/\s]*\.whl)\s+sha256: ([0-9a-f]{64})", text)
print(m.group(1), m.group(2))
EOF
)
url=${roda% *}
sha=${roda#* }
fitxer_roda="build/deb-baixades/$(basename "$url")"
if [ ! -f "$fitxer_roda" ] || ! echo "$sha  $fitxer_roda" | sha256sum -c --quiet - 2>/dev/null; then
    echo "Baixant $(basename "$url")…"
    curl -fsSL -o "$fitxer_roda" "$url"
    echo "$sha  $fitxer_roda" | sha256sum -c --quiet -
fi

lib="$arrel_deb/usr/lib/noto"
mkdir -p "$lib"
# Només els mòduls (no l'ordre pypdfium2 ni les metadades de pip); les llicències, a doc.
python3 -P - "$fitxer_roda" "$lib" <<'EOF'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    for nom in z.namelist():
        if nom.split("/")[0] in ("pypdfium2", "pypdfium2_raw", "pypdfium2_cfg"):
            z.extract(nom, sys.argv[2])
EOF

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
python3 -P - "$fitxer_roda" "$doc" <<'EOF'
import sys, zipfile
from pathlib import Path
with zipfile.ZipFile(sys.argv[1]) as z:
    for nom in z.namelist():
        if "/licenses/" in nom and not nom.endswith("/"):
            desti = Path(sys.argv[2]) / "pypdfium2" / nom.split("/licenses/", 1)[1]
            desti.parent.mkdir(parents=True, exist_ok=True)
            desti.write_bytes(z.read(nom))
EOF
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

Files: usr/lib/noto/pypdfium2*
License: Apache-2.0 or BSD-3-Clause (pypdfium2); BSD-3-Clause i altres (PDFium)
 Els textos són a /usr/share/doc/noto/pypdfium2/.
EOF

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
pyside="(>= 6.8)"
cat > "$arrel_deb/DEBIAN/control" <<EOF
Package: noto
Version: ${versio}-${revisio}
Architecture: amd64
Maintainer: $responsable
Installed-Size: $mida
Depends: python3 (>= 3.11), python3-pyside6.qtcore $pyside, python3-pyside6.qtgui $pyside, python3-pyside6.qtwidgets $pyside, python3-pyside6.qtsvg $pyside, python3-pyside6.qtdbus $pyside, libhunspell-1.7-0
Recommends: hunspell-ca, hunspell-es, pandoc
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
