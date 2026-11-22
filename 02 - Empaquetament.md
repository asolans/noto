# 02 · Empaquetament (2026-11-20)

Com es construeix Noto per a cada sistema. Segueix P10: l'usuari no ha d'instal·lar Python. Tots els paquets s'han de poder comprovar amb `--prova-arrencada`, que obre la finestra, escriu `arrencada correcta` i surt amb el codi 0.

| Sistema | Paquet | Estat (2026-11-20) |
|---|---|---|
| Linux | Flatpak (`cat.noto.Noto`) | Construït i provat a Debian 13 amb GNOME i Wayland. |
| Linux | Carpeta de PyInstaller (`dist/noto/`) | Construït i provat a Debian 13 amb GNOME i Wayland. |
| Windows 10/11 | PyInstaller i instal·lador d'Inno Setup | Recepta escrita, **sense provar**. |
| Qualsevol | Paquet de Python (`pip install .[gui]`) | Funciona: és el que fa servir `.venv/`. |

## Publicar una versió

Les versions es publiquen com a *releases* del repositori privat [asolans/noto](https://github.com/asolans/noto), amb l'etiqueta `vX.Y.Z`. La versió s'escriu a `pyproject.toml`, `noto/__init__.py`, `empaquetament/windows/noto.iss` i una línia nova a `empaquetament/linux/cat.noto.Noto.metainfo.xml`. Paquets que s'hi adjunten (Linux, x86_64):

```bash
tar -C dist -czf dist/noto-X.Y.Z-linux-x86_64.tar.gz noto
flatpak run org.flatpak.Builder --user --force-clean --repo=build/flatpak-repo \
    --state-dir=build/flatpak-estat build/flatpak empaquetament/flatpak/cat.noto.Noto.yml
flatpak build-bundle build/flatpak-repo dist/noto-X.Y.Z-x86_64.flatpak cat.noto.Noto \
    --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo
```

El paquet Flatpak s'instal·la amb `flatpak install --user noto-X.Y.Z-x86_64.flatpak` i baixa el runtime de Flathub si no hi és. La carpeta de PyInstaller necessita Hunspell i els diccionaris del sistema (vegeu *Corrector*).

| Versió | Data | Abast |
|---|---|---|
| 0.1.0 | 2026-11-21 | Prealfa, només Linux (Flatpak i PyInstaller), per provar-la. |
| 0.2.0 | 2026-11-21 | Alfa, només Linux. Escriure i organitzar complets i amb proves: marques, notes al peu, panell de consulta, temes, dades del projecte i estats (iguals que a Fàbula). |
| 0.3.0 | 2026-11-22 | Alfa, només Linux. Cerca a tot el projecte, llista de marques (acceptar, rebutjar, tancar), estadístiques (diari i manuscrit) i instantànies intercanviables amb Fàbula (provades amb el seu codi); paperera i `id:` com els de Fàbula. |
| 0.3.1 | 2026-11-22 | Alfa, només Linux. Tancar el projecte i desar-lo com (una còpia sencera amb un títol nou), plegar i desplegar tot l'arbre i l'outliner, capçalera YAML plegable, el cursor i el darrer document es recorden, i tema WordPerfect més llegible. |

**Per passar a beta** (decidit el 2026-11-21), la beta ha de fer tot el que diuen els principis i només li ha de faltar polir errors:

- la vista de Recerca lligada a Obsidian (P7, pregunta oberta 5);
- ~~la cerca a tot el projecte~~ (feta el 2026-11-22, a memòria; FTS5 queda per al vault, amb la vista de Recerca);
- el paquet de Windows provat en un Windows de debò, amb el corrector (P10);
- la llicència i l'identificador definitius (canviar l'identificador després faria que el Flatpak s'instal·lés com una aplicació nova);
- les regles **(provisional)** de `01 - Format.md` contrastades amb Fàbula, ara que se'n pot llegir el codi (Phileas, `fabula/`).

## Identitat

- **Identificador**: `cat.noto.Noto` **(provisional)**. L'han de fer servir el Flatpak, el fitxer `.desktop` i la finestra a Wayland (`setDesktopFileName`). Ha de ser un domini que controlem; s'ha de decidir abans de publicar res.
- **Icona**: `noto/dades/noto.svg`. `empaquetament/pyinstaller/icona.py` en fa el `.ico` de Windows amb Qt.
- **Llicència**: per decidir (principis, §3). El fitxer de metadades AppStream diu `LicenseRef-proprietary` mentre no es decideixi.

## Linux: Flatpak

```bash
flatpak run org.flatpak.Builder --user --force-clean --install \
    --state-dir=build/flatpak-estat build/flatpak empaquetament/flatpak/cat.noto.Noto.yml
flatpak run cat.noto.Noto --prova-arrencada
```

- Runtime `org.freedesktop.Platform` 26.08, no el de KDE: les rodes oficials de PySide6 ja porten Qt, i així no depenem del ritme del runtime de KDE.
- Permisos: Wayland amb X11 de reserva, GPU i **tota la carpeta personal**. Els projectes i els vaults poden ser a qualsevol lloc, i Noto els ha de llegir sencers; amb el portal de fitxers només veuria el que s'obre un per un. No té xarxa (P11).
- **pandoc** va dins del paquet (mòdul `pandoc`, el binari estàtic oficial, 3.13): el runtime no en porta i el del sistema no es veu des del Flatpak, i sense ell la compilació només pot fer `.md`. Per canviar-ne la versió cal canviar l'URL i el `sha256` (el publica GitHub a la pàgina de la versió). pandoc és GPL-2.0-or-later; va com un programa a part que Noto crida, però s'ha de tenir en compte quan es decideixi la llicència. *Verificat el 2026-11-22: compila a docx, odt, epub i html.*
- Ocupa uns 416 MB instal·lat: 247 MB sense pandoc, perquè PySide6-Essentials porta mòduls que no fem servir (QML, Quick), i la resta és pandoc. Es pot reduir més endavant amb més `cleanup`.
- Només x86_64. Per a aarch64 cal afegir les rodes d'aquesta arquitectura.

## Corrector

Cada paquet ha de portar, o trobar, la biblioteca de Hunspell i els diccionaris de català i castellà.

| Paquet | Biblioteca | Diccionaris |
|---|---|---|
| Debian i altres distribucions (`.venv`, PyInstaller) | `libhunspell-1.7` del sistema | `/usr/share/hunspell` (paquets `hunspell-ca`, `hunspell-es`) |
| Flatpak | La del runtime | Els de l'extensió d'idioma del runtime (`org.freedesktop.Platform.Locale`), **només dels idiomes configurats a la instal·lació on hi ha el runtime**. Si un idioma no hi és, els fitxers `/usr/share/hunspell/es_ES.*` existeixen però són enllaços trencats. El castellà s'activa amb `sudo flatpak config --system --set extra-languages es` i `sudo flatpak update`. *Verificat el 2026-11-20 amb ca i es.* |
| Windows | **Pendent**: cal posar una DLL de Hunspell al costat de `noto.exe` | **Pendent**: cal posar-los a `noto/dades/diccionaris/` |

Empaquetar els diccionaris dins de Noto resoldria el Flatpak i Windows alhora, però depèn de la llicència. El diccionari català de Softcatalà és GPL o LGPL i el castellà de RLA-ES és GPL, LGPL o MPL, i per tant cal decidir primer la llicència de Noto.

## Linux i Windows: PyInstaller

La mateixa recepta (`empaquetament/pyinstaller/noto.spec`) serveix per als dos sistemes:

```bash
.venv/bin/python empaquetament/pyinstaller/icona.py build/icona
.venv/bin/pyinstaller --noconfirm --distpath dist --workpath build/pyinstaller empaquetament/pyinstaller/noto.spec
dist/noto/noto --prova-arrencada
```

A Linux fa una carpeta de 148 MB: 83 MB són Qt, i 31 MB d'aquests són les dades d'ICU.

## Windows

Des de l'arrel del projecte, en una màquina Windows amb Python 3.11 o posterior:

```powershell
powershell -ExecutionPolicy Bypass -File empaquetament\windows\construeix.ps1
```

El guió:
1. crea `.venv-windows`;
2. passa les proves;
3. fa l'executable;
4. comprova que arrenca;
5. si hi ha Inno Setup 6, fa `dist\instal-lador\noto-<versió>-windows-x64.exe`.

L'instal·lador s'instal·la per a l'usuari, sense permisos d'administrador, i té els textos en català, castellà i anglès.

Els fitxers d'aquesta carpeta porten BOM i salts CRLF, perquè Windows PowerShell 5.1 i Inno Setup llegeixin bé els accents.

**Pendent de verificar a Windows**:
- que les proves passen;
- que l'executable arrenca;
- que la configuració va a `%LOCALAPPDATA%\noto\noto.ini` i no al registre;
- que el desat atòmic funciona amb un projecte sincronitzat (OneDrive, Syncthing).
