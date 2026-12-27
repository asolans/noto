# Noto

**Escriure, organitzar llibres i fer recerca, en una sola aplicació.**

Noto és una aplicació d'escriptori per escriure textos llargs (novel·les, assaigs, tesis), organitzar-los en projectes i documentar-ne la recerca. Funciona a Linux (GNOME i KDE, Wayland i X11) i a Windows 10/11. Està feta en Python amb Qt 6 (PySide6) i és programari lliure (GPL-3.0 o posterior).

Estat: **beta** (versió 0.25.0). Fa tot el que diuen els principis del projecte; el que queda és polir.

## Per què Noto

- **Els fitxers són la veritat.** Tot és Markdown amb capçalera YAML en carpetes normals. No hi ha cap base de dades: si Noto desapareix, el projecte continua sent llegible amb qualsevol editor de text o amb Obsidian.
- **Toca el mínim.** Obrir i desar un fitxer sense canvis el deixa idèntic, byte per byte. Canviar una propietat reescriu només la seva línia. El desat és atòmic.
- **Mai no es perd res.** Eliminar vol dir moure a `.paperera/`; abans de qualsevol canvi massiu es desa una instantània a `.versions/`; hi ha desat automàtic i recuperació després d'una fallada.
- **Compatible amb Fàbula i amb Obsidian.** Obre els projectes Fàbula tal com són i els deixa perquè Fàbula els continuï obrint. Un vault d'Obsidian es pot fer servir alhora amb les dues aplicacions.
- **Local i privat.** Sense comptes, sense telemetria, sense xarxa. La sincronització la fa l'eina que ja feu servir (Syncthing, Nextcloud, git…), i Noto detecta els canvis externs i les còpies en conflicte.
- **Català primer.** Interfície en català, corrector de català i castellà, i tipografia correcta mentre s'escriu.

## Què fa

### Escriure

- Editor de Markdown viu: els signes es veuen atenuats, no s'amaguen, i el text queda tal com és al fitxer.
- Mode concentració, màquina d'escriure (salt o línia fixa) i enfocament del paràgraf actual.
- Corrector ortogràfic de català i castellà (Hunspell), amb diccionari personal per projecte.
- Tipografia automàtica: « », ’, —, …, que es desfà amb Ctrl+Z.
- Paràgrafs separats per una línia buida que l'editor no mostra.
- Cerca i substitució que no distingeix majúscules, accents ni tipografia (`l'Anna` troba `l’Anna`).
- Marques de revisió (CriticMarkup), notes per a un mateix, `TODO`, notes al peu i imatges `![[…]]` sota la línia.
- Rendiment provat amb un llibre de 160.000 paraules: uns 2 ms per tecla, fins i tot en un sol fitxer.

### Organitzar

- Arbre del projecte amb capítols, escenes, personatges, llocs i altres fitxes; reordenar arrossegant.
- Outliner i panell de metadades (estat, POV, lloc, data, sinopsi, objectius, capítols tancats).
- Llista de marques de revisió per acceptar-les, rebutjar-les o tancar-les.
- Cerca a tot el projecte.
- Instantànies i paperera intercanviables amb Fàbula.
- Estadístiques i diari d'escriptura.
- Compilació del manuscrit a Markdown i, amb [pandoc](https://pandoc.org/), a docx, odt, epub, pdf o html.
- Calaix d'idees (Ctrl+Alt+I): una fitxa nova des de qualsevol lloc, amb d'on ve.

### Fer recerca

- El grup Recerca mostra un vault d'Obsidian: les notes s'obren a l'editor i els `[[enllaços]]` se segueixen (també a seccions i blocs), amb Enrere i Endavant.
- Moure i reanomenar notes al vault, amb els enllaços actualitzats com ho fa Obsidian.
- Panell de consulta a qualsevol banda de l'editor, de només lectura, on també es llegeixen PDF i imatges (amb zoom i text seleccionable).
- Tasques (`- [ ]`) del projecte i del vault, amb el format del connector Tasks d'Obsidian: dates, prioritats i llistes ` ```tasks `.
- Portar una nota o un fragment del vault al projecte com una fitxa o un capítol, amb l'`origen:` anotat.

### Treballar còmode

- Paleta d'ordres (Ctrl+P) i salt ràpid a qualsevol document (Ctrl+O).
- Totes les accions tenen drecera i es poden canviar; barra d'eines configurable.
- Temes de colors propis, amb fons gràfic si es vol ([temes d'Obsidian per importar](temes/obsidian/)), mida de lletra de la interfície i de l'editor.
- Composicions amb nom: desar i restaurar el document, el panell de consulta, els laterals i les mides.

## Instal·lació

Els paquets de cada versió s'adjunten a les [*releases*](https://github.com/asolans/noto/releases):

| Sistema | Paquet |
|---|---|
| Linux | `noto-X.Y.Z-x86_64.flatpak` (`flatpak install --user noto-X.Y.Z-x86_64.flatpak`) |
| Linux | `noto-X.Y.Z-linux-x86_64.tar.gz` (carpeta de PyInstaller; necessita Hunspell i els diccionaris del sistema) |
| Windows 10/11 | `noto-X.Y.Z-windows-x64.exe` (instal·lador, amb el corrector i pandoc) |

L'instal·lador de Windows no està signat: SmartScreen pot avisar abans d'executar-lo (*Més informació → Executa igualment*).

### Des del codi

Cal Python 3.11 o posterior.

```bash
git clone https://github.com/asolans/noto.git
cd noto
python3 -m venv .venv
.venv/bin/pip install -e .[gui]
.venv/bin/python -m noto.ui [carpeta-del-projecte]
```

El nucli no necessita cap dependència i es pot fer servir des de la línia d'ordres:

```bash
python3 -m noto resum -e <carpeta>        # resum del projecte
python3 -m noto comprova <carpeta>        # comprova el format
python3 -m noto nou <carpeta> <títol>     # projecte nou
python3 -m noto compila <carpeta> -o llibre.docx
python3 -m noto cerca <carpeta> <text>
```

## Format d'un projecte

Un projecte és una carpeta amb un `projecte.md` i un fitxer Markdown per capítol i per fitxa, agrupats en carpetes. És el mateix format que fa servir Fàbula, i qualsevol carpeta de textos o vault d'Obsidian també es pot obrir. Les regles detallades són a [`01 - Format.md`](01%20-%20Format.md).

Hi ha un projecte de prova a [`proves/dades/fabula-lorem/`](proves/dades/fabula-lorem/).

## Desenvolupament

- [`00 - Principis.md`](00%20-%20Principis.md): què és Noto, què no és, i les decisions preses (amb data).
- [`01 - Format.md`](01%20-%20Format.md): les regles del format dels fitxers.
- [`02 - Empaquetament.md`](02%20-%20Empaquetament.md): com es construeixen els paquets i es publica una versió.

Estructura del codi:

- `noto/nucli/`: model, format i fitxers, sense interfície.
- `noto/ui/`: interfície Qt, que només depèn del nucli.
- `noto/cli.py`: línia d'ordres.
- `proves/`: proves (`unittest`) i eines (generar projectes de prova, mesurar el rendiment).
- `empaquetament/`: Flatpak, PyInstaller i instal·lador de Windows.

Proves (sense PySide6, les de la interfície se salten):

```bash
.venv/bin/python -m unittest discover -s proves -t .
```

Les proves passen a GitHub Actions a Ubuntu i a Windows.

## Llicència

[GPL-3.0-or-later](LICENSE).
