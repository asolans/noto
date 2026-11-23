# 02 · Empaquetament (2026-11-20)

Com es construeix Noto per a cada sistema. Segueix P10: l'usuari no ha d'instal·lar Python. Tots els paquets s'han de poder comprovar amb `--prova-arrencada`, que obre la finestra, escriu `arrencada correcta` i surt amb el codi 0.

| Sistema | Paquet | Estat (2026-11-20) |
|---|---|---|
| Linux | Flatpak (`cat.noto.Noto`) | Construït i provat a Debian 13 amb GNOME i Wayland. |
| Linux | Carpeta de PyInstaller (`dist/noto/`) | Construït i provat a Debian 13 amb GNOME i Wayland. |
| Windows 10/11 | PyInstaller i instal·lador d'Inno Setup | Executable i instal·lador construïts i provats a Windows 11 (2026-11-23): proves, arrencada, ús bàsic i instal·lació. |
| Qualsevol | Paquet de Python (`pip install .[gui]`) | Funciona: és el que fa servir `.venv/`. |

## Publicar una versió

Les versions es publiquen com a *releases* del repositori privat [asolans/noto](https://github.com/asolans/noto), amb l'etiqueta `vX.Y.Z`, i cada versió surt alhora per a Linux i per a Windows (decidit el 2026-11-23). La versió s'escriu a `pyproject.toml`, `noto/__init__.py`, `empaquetament/windows/noto.iss` i una línia nova a `empaquetament/linux/cat.noto.Noto.metainfo.xml`.

Passos:
1. Les proves passen a Linux i a Windows (a la màquina virtual, `proves.ps1`; vegeu *Provar a Windows*).
2. Paquets de Linux: la carpeta de PyInstaller i el Flatpak (ordres de sota), comprovats amb `--prova-arrencada`.
3. Paquet de Windows: a la màquina virtual, `prepara.ps1 -AmbInstallador`, que fa l'executable, en comprova l'arrencada i fa l'instal·lador amb Inno Setup. Es prova d'instal·lar-lo, obrir-lo i desinstal·lar-lo.
4. Es commit i etiqueta la versió, i s'adjunten a la *release* tots els paquets: `noto-X.Y.Z-linux-x86_64.tar.gz`, `noto-X.Y.Z-x86_64.flatpak` i `noto-X.Y.Z-windows-x64.exe` (de `dist\instal-lador\` de la màquina virtual).

Paquets de Linux (x86_64):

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

L'instal·lador s'instal·la per a l'usuari, sense permisos d'administrador, i té els textos en català, castellà i anglès (*provat el 2026-11-23*).

Els fitxers d'aquesta carpeta porten BOM i salts CRLF, perquè Windows PowerShell 5.1 i Inno Setup llegeixin bé els accents.

Les proves passen a Windows 11 amb Python 3.13 (*verificat el 2026-11-23*, en una màquina virtual; se'n salten les del corrector, pandoc, els enllaços simbòlics i els permisos POSIX). Coses de Windows que van sortir i que cal recordar:
- Qt no fa cas de `XDG_CONFIG_HOME` ni `XDG_DATA_HOME`: per apartar la configuració i les dades de l'usuari hi ha `NOTO_CARPETA_CONFIG` i `NOTO_CARPETA_DADES` (`noto/ui/config.py`).
- `read_text` i `write_text` sense `encoding` fan servir cp1252, i `write_text` sense `newline` escriu `\r\n`: a les proves s'han de posar sempre.
- Reemplaçar o moure un fitxer que un altre programa té obert un moment (antivirus, indexador) dona `PermissionError`: es fa amb `fitxer.reintenta`.

L'executable arrenca i s'hi pot obrir un projecte, escriure i desar (*verificat el 2026-11-23*).

**Pendent de verificar a Windows**:
- que la configuració va a `%LOCALAPPDATA%\noto\noto.ini` i no al registre;
- que el desat atòmic funciona amb un projecte sincronitzat (OneDrive, Syncthing).

## Proves a GitHub

`.github/workflows/proves.yml` passa les proves a Ubuntu i a Windows (Python 3.13) cada vegada que es puja un commit a GitHub. A Ubuntu també hi ha Hunspell, els diccionaris i pandoc, i per tant no se'n salten les proves del corrector ni de la compilació. El resultat es veu a la pestanya **Actions** del repositori i al costat de cada commit (✓ o ✗); si falla, GitHub envia un correu. També es pot llançar a mà: Actions → Proves → *Run workflow*.

No substitueix la màquina virtual: no prova la interfície a mà, ni el paquet, ni l'instal·lador. En un repositori privat, els minuts de Windows compten el doble dels 2.000 gratuïts al mes.

## Provar a Windows

Una màquina virtual de libvirt amb Windows 11 (`win11`, a la xarxa `default`: l'amfitrió és 192.168.122.1) i els scripts d'`empaquetament/windows/vm/`. No cal cap carpeta compartida: la màquina virtual es baixa el codi de l'amfitrió per HTTP.

A l'amfitrió, una sola vegada, s'obre el port a la xarxa de les màquines virtuals (ufw ho bloqueja):

```bash
sudo ufw allow in on virbr0 to any port 8765 proto tcp
```

Cada sessió de proves, a l'amfitrió:

```bash
python3 empaquetament/windows/vm/serveix.py
```

Serveix el codi tal com és a la carpeta (també el que no té commit) i els dos scripts de la màquina virtual, i desa el que s'hi envia a `build/vm-windows/`. A la màquina virtual, des de PowerShell, la primera vegada es baixen els scripts:

```powershell
cd $env:USERPROFILE; iwr http://192.168.122.1:8765/prepara.ps1 -OutFile prepara.ps1; iwr http://192.168.122.1:8765/proves.ps1 -OutFile proves.ps1
```

I després:

| Ordre (a `%USERPROFILE%`) | Què fa |
|---|---|
| `powershell -ExecutionPolicy Bypass -File proves.ps1` | Codi nou i proves; la sortida va a l'amfitrió, `build/vm-windows/proves.txt`. Amb noms de proves al final (`proves.test_ui`), només aquestes. |
| `powershell -ExecutionPolicy Bypass -File prepara.ps1` | Codi nou, proves, executable (`noto\dist\noto\noto.exe`) i prova d'arrencada. La primera vegada instal·la Python 3.13 amb winget. |
| `… prepara.ps1 -AmbInstallador` | El mateix, i l'instal·lador (instal·la Inno Setup amb winget si no hi és). |

El codi va a `%USERPROFILE%\noto` i es reemplaça cada vegada, fora de l'entorn virtual (`.venv-windows`), que es conserva perquè no calgui tornar a baixar PySide6. Des de l'amfitrió es pot veure la pantalla de la màquina virtual amb `virsh -c qemu:///system screenshot win11 captura.png`.
