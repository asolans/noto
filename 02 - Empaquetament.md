# 02 · Empaquetament (2026-11-20)

Com es construeix Noto per a cada sistema. Segueix P10: l'usuari no ha d'instal·lar Python. Tots els paquets s'han de poder comprovar amb `--prova-arrencada`, que obre la finestra, escriu `arrencada correcta` i surt amb el codi 0.

| Sistema | Paquet | Estat (2026-11-20) |
|---|---|---|
| Linux | Flatpak (`io.github.asolans.Noto`) | Construït i provat a Debian 13 amb GNOME i Wayland. |
| Linux | Carpeta de PyInstaller (`dist/noto/`) | Construït i provat a Debian 13 amb GNOME i Wayland. |
| Debian 13 i derivades | Paquet `.deb` amb el PySide6 de Debian | Construït i provat el 2026-12-01 a Debian 13 amb GNOME i Wayland: proves amb el PySide6 6.8 de Debian, i instal·lat amb `apt`, arrencada amb el visor de PDF. |
| Ubuntu 24.04, Linux Mint 22 i posteriors | Paquet `.deb` autònom, amb el seu PySide6 | Fet el 2026-12-05, perquè el `.deb` de Debian no s'instal·la a Mint 22 (Ubuntu 24.04 només té el PySide6 6.6). Instal·lat amb `apt` en una arrel d'Ubuntu 24.04 (arrencada amb el visor de PDF i les proves amb el Python 3.12) i a Linux Mint 22 (màquina virtual). |
| Windows 10/11 | PyInstaller i instal·lador d'Inno Setup | Executable i instal·lador construïts i provats a Windows 11 (2026-11-23): proves, arrencada, ús bàsic, instal·lació, corrector (català i castellà) i compilació amb pandoc. Mínim: **Windows 10 versió 1809** o posterior, de 64 bits, el que demana Qt 6 (Windows 7 i 8.1 no hi arrenquen); l'instal·lador ho comprova (`MinVersion=10.0.17763` a `noto.iss`, des de la 0.15). A Windows 10 no s'ha provat. |
| Qualsevol | Paquet de Python (`pip install .[gui]`) | Funciona: és el que fa servir `.venv/`. |

## Publicar una versió

Les versions es publiquen com a *releases* del repositori públic [asolans/noto](https://github.com/asolans/noto), amb l'etiqueta `vX.Y.Z`, i cada versió surt alhora per a Linux i per a Windows (decidit el 2026-11-23). La versió s'escriu a `pyproject.toml`, `noto/__init__.py`, `empaquetament/windows/noto.iss` i una línia nova a `empaquetament/linux/io.github.asolans.Noto.metainfo.xml`.

Passos:
1. Les proves passen a Linux i a Windows (a la màquina virtual, `proves.ps1`; vegeu *Provar a Windows*).
2. Paquets de Linux: la carpeta de PyInstaller, el Flatpak i els dos `.deb` (ordres de sota), comprovats amb `--prova-arrencada`; els `.deb`, instal·lats (vegeu *Linux: paquet .deb*).
3. Paquet de Windows: a la màquina virtual, `prepara.ps1 -AmbInstallador`, que fa l'executable, en comprova l'arrencada i fa l'instal·lador amb Inno Setup. Es prova d'instal·lar-lo, obrir-lo i desinstal·lar-lo.
4. Es commit i etiqueta la versió, i s'adjunten a la *release* tots els paquets: `noto-X.Y.Z-linux-x86_64.tar.gz`, `noto-X.Y.Z-x86_64.flatpak`, `noto_X.Y.Z-1_amd64.deb`, `noto_X.Y.Z-1_amd64_autonom.deb` i `noto-X.Y.Z-windows-x64.exe` (de `dist\instal-lador\` de la màquina virtual).

Paquets de Linux (x86_64):

```bash
tar -C dist -czf dist/noto-X.Y.Z-linux-x86_64.tar.gz noto
flatpak run org.flatpak.Builder --user --force-clean --repo=build/flatpak-repo \
    --state-dir=build/flatpak-estat build/flatpak empaquetament/flatpak/io.github.asolans.Noto.yml
flatpak build-bundle build/flatpak-repo dist/noto-X.Y.Z-x86_64.flatpak io.github.asolans.Noto \
    --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo
empaquetament/deb/construeix.sh
empaquetament/deb/construeix.sh --autonom
```

### Versions locals

Decidit el 2026-11-30: només es publiquen (etiqueta i *release*) les versions **X.Y.0** (0.11, 0.12…); entre una i altra, aquest ordinador té sempre els darrers canvis amb una versió pròpia, **X.Y.n**, que no s'etiqueta ni es publica:

```bash
empaquetament/linux/instal-la-local.sh
```

- La versió la calcula `empaquetament/linux/versio_local.py`: la de la darrera etiqueta més els commits que s'hi han fet al damunt (cinc commits després de `v0.11.0`, 0.11.5). Si el que va dins del paquet (`noto/`, `empaquetament/`, `pyproject.toml`) té canvis sense commit, porta `+canvis` (0.11.5+canvis). Es veu a *Quant a*, a `noto --version` i a `flatpak info`.
- L'escriu a `noto/_versio_local.py` (fora de git), que `noto/__init__.py` llegeix si hi és; el Flatpak l'afegeix també al metainfo. El guió esborra el fitxer en acabar, perquè un paquet de *release* fet després no el porti.
- Construeix el Flatpak, l'instal·la a l'usuari (`--user`) i en comprova l'arrencada (`build/flatpak-local.log`). Si hi ha també una instal·lació de sistema (un `.flatpak` obert amb doble clic), `flatpak run` i el menú fan servir la d'usuari; per no tenir-ne dues, `flatpak uninstall --system io.github.asolans.Noto`.
- En publicar la X.Y.0 (passos de dalt), l'etiqueta nova torna a començar el comptador: la instal·lació local següent és X.Y.1.
- **Excepció: versions de correcció** (decidit el 2026-12-13, amb la 0.18.2). Si una versió publicada té un error greu (que fa petar Noto o perdre feina), la correcció es pot publicar abans de la X.Y.0 següent, amb el número de la versió local on és corregida (X.Y.n) i el mateix flux de publicació. Porta també el que s'hagi fet des de la darrera publicada.

El paquet Flatpak s'instal·la amb `flatpak install --user noto-X.Y.Z-x86_64.flatpak` i baixa el runtime de Flathub si no hi és. La carpeta de PyInstaller necessita Hunspell i els diccionaris del sistema (vegeu *Corrector*).

| Versió | Data | Abast |
|---|---|---|
| 0.1.0 | 2026-11-21 | Prealfa, només Linux (Flatpak i PyInstaller), per provar-la. |
| 0.2.0 | 2026-11-21 | Alfa, només Linux. Escriure i organitzar complets i amb proves: marques, notes al peu, panell de consulta, temes, dades del projecte i estats (iguals que a Fàbula). |
| 0.3.0 | 2026-11-22 | Alfa, només Linux. Cerca a tot el projecte, llista de marques (acceptar, rebutjar, tancar), estadístiques (diari i manuscrit) i instantànies intercanviables amb Fàbula (provades amb el seu codi); paperera i `id:` com els de Fàbula. |
| 0.3.1 | 2026-11-22 | Alfa, només Linux. Tancar el projecte i desar-lo com (una còpia sencera amb un títol nou), plegar i desplegar tot l'arbre i l'outliner, capçalera YAML plegable, el cursor i el darrer document es recorden, i tema WordPerfect més llegible. |
| 0.4.0 | 2026-11-23 | Alfa, la primera per a **Linux i Windows** (instal·lador provat a Windows 11). Llicència GPL-3.0-or-later, identificador `io.github.asolans.Noto`, corrector de català i castellà dins de Noto (i Hunspell al paquet de Windows), pandoc al paquet de Windows, proves a GitHub (Ubuntu i Windows) i regles del format contrastades amb Fàbula. |
| 0.5.0 | 2026-11-25 | **Beta**, la primera. Vista de **Recerca** lligada a un vault d'Obsidian: el vault a l'arbre, les notes a l'editor i al panell de consulta, els altres fitxers amb el programa del sistema, seguir els `[[enllaços]]` (també a seccions i blocs), Enrere i Endavant (botons `<` `>`), crear notes i retirar-les a la paperera com Obsidian, i cerca al vault. El Flatpak arriba a tot el disc. Dades de versió a l'executable i a l'instal·lador de Windows. Queden per a després: navegar per les etiquetes, el calaix d'idees i citar des d'una fitxa al capítol. |
| 0.6.0 | 2026-11-26 | Beta. **Paràgrafs com Phileas**: Retorn escriu una línia buida entre paràgrafs, que l'editor no mostra (només l'espai), i Retrocés i Supr ajunten els paràgrafs; Projecte → *Separa els paràgrafs amb una línia buida…* converteix els capítols d'una línia per paràgraf, amb instantània. Metadades d'escena també després d'una línia buida, com les llegeix Fàbula. **Màquina d'escriure** amb els modes de Phileas (salt i línia fixa; F10 o un clic a la barra d'estat). Windows: crear una nota del vault quan el camí del vault no és el resolt. Proves en verd a GitHub (Ubuntu i Windows). |
| 0.7.0 | 2026-11-27 | Beta. **Panell de consulta**: un botó a la barra el mostra i l'amaga, i ⇄ i ⇅ a la seva capçalera el porten a qualsevol banda de l'editor. **Els PDF i les imatges del vault s'hi llegeixen** en lloc d'obrir-se fora (pypdfium2, dependència nova): zoom, només es pinten les pàgines que es veuen (un PDF de 800 pàgines s'obre en mig segon) i caixa per anar a la pàgina amb la numeració impresa del llibre (Ctrl+Alt+G). Obrir-los fora, amb un botó, el menú contextual o la preferència *Recerca*. Els documents d'office continuen anant fora. |
| 0.8.0 | 2026-11-27 | Beta. **Moure al vault**: arrossegar notes, fitxers i carpetes a una altra carpeta del vault; el document obert, l'historial i les posicions els segueixen, i els enllaços que canviarien de destí es reescriuen com Obsidian (`alwaysUpdateLinks`, `newLinkFormat`), amb instantània de cada nota. **Idees** (Ctrl+Alt+I): una fitxa a `idees/` des de qualsevol lloc, amb d'on ve, sense deixar el que es llegeix. **Menús** amb submenús per seccions. La columna de text fa l'amplada demanada amb qualsevol lletra (SF Pro Display la feia tres vegades més ampla). |
| 0.9.0 | 2026-11-28 | Beta. Deixar un fitxer del vault (arrossegat des de l'arbre) a una nota del vault hi escriu l'`[[enllaç]]`. En tornar a obrir el projecte, la nota del vault i el panell de consulta (amb la pàgina i el zoom de cada PDF o imatge) queden com eren. **Mida de la lletra de la interfície** a Preferències → Aparença (l'editor conserva la seva), i més espai entre les files de l'arbre. |
| 0.10.0 | 2026-11-29 | Beta. **Seleccionar i copiar el text dels PDF** del panell de consulta (arrossegant, doble i triple clic, Ctrl+A i Ctrl+C). **Composició**: desar i restaurar el document, el panell de consulta, on s'és a cadascun i les mides dels panells (Visualitza, Ctrl+Alt+K i Ctrl+Alt+J, i dos botons a la barra). A l'arbre, *Mostra al gestor de fitxers* (amb el document seleccionat) i *Obre un terminal aquí*; al vault, *Canvia el nom…* (F2, amb els enllaços actualitzats) i *Carpeta nova…*. |
| 0.11.0 | 2026-11-30 | Beta. **Portar la recerca al projecte**: una nota del vault (botó dret o arrossegant-la sobre un grup, que es marca) o un fragment seleccionat es copia com una fitxa o un capítol nou, o s'afegeix al final d'una fitxa; els enllaços es tornen text, les imatges una referència, i queda `origen:` a la capçalera. **Imatges `![[…]]` a l'editor**, sota la línia, centrades i dins dels marges (facultatiu). **Barra del document** sobre l'editor, amb el nom, Enrere i Endavant i el botó de les imatges. Corregit: amb imatges, l'editor no deixava baixar fins al final. |
| 0.12.0 | 2026-12-01 | Beta, la primera amb **paquet `.deb`** per a Debian 13 (amb el PySide6 de Debian). **Vista de lectura** al panell de consulta (Ctrl+Alt+L): un capítol com quedarà compilat, una fitxa o una nota formatada, amb enllaços que es poden seguir i **historial** (Enrere i Endavant). **Recerca**: citar el PDF a la nota (Ctrl+Alt+Q), cercar al panell de consulta (també dins dels PDF), cercar a Internet el text seleccionat, i l'arbre del vault es posa al dia sol. **Escriptura i compilació**: substituir a tot el projecte (Ctrl+Alt+H), triar quins capítols es compilen, salt de pàgina entre capítols, exportar només el document obert; l'estat de diverses files de l'outliner alhora. Tema Fosc més clar i tema nou Contrast alt; divisors més gruixuts; botó per tancar el document. |
| 0.13.0 | 2026-12-02 | Beta, la primera **en castellà**: idioma de la interfície triable a Preferències → Aparença (el del sistema per defecte), amb la interfície, el manual i les plantilles traduïts; un projecte nou en castellà porta els estats i el primer capítol en castellà. **Panell de consulta**: *Veure* (abans *Llegeix el document al panell*) i *Obre a l'editor*, per anar i tornar entre l'editor i la visualització. Si el document obert canvia al disc, s'incorpora sense preguntar (el que no s'havia desat va a les instantànies). *Suprimeix* en lloc de *Retira a la paperera*; tancar el document des del botó dret; a l'arbre, una carpeta plegada s'obre si s'hi atura el cursor en arrossegar, i la selecció segueix el que s'ha mogut. |
| 0.14.0 | 2026-12-03 | Beta. **Panell de consulta**: el mateix document a l'editor i al panell es desplacen junts, en mode text i en mode lectura (es pot desactivar amb el botó de la cadena); *Exporta el document…* al botó dret del panell; icones separades per al panell (el llibre), *Veure* (l'ull) i el mode del panell. **Editor**: el botó dret ja no tanca el document, sinó que tanca o obre el capítol (el candau); *Veure* a la barra del document; amb l'editor buit, un botó *Nota nova* per crear un capítol, una fitxa, una idea o una nota del vault. **Arbre**: un clic obre i tanca els grups i les carpetes del vault; *Veure* al menú del botó dret. Divisors més amples i fàcils d'agafar. |
| 0.15.0 | 2026-12-05 | Beta, la darrera abans d'una temporada d'ús (sense funcions noves, només retocs). **Cercar a la vista de lectura** (Ctrl+F i F3 amb el teclat al panell). **Editor**: els `#` dels títols s'amaguen fora de la línia del cursor, com a Obsidian (facultatiu, actiu per defecte). **Arbre**: fletxes de plegar més grans. L'instal·lador de Windows demana com a mínim Windows 10 1809, el que necessita Qt 6. |
| 0.16.0 | 2026-12-06 | Beta. **Escriure**: les llistes i les cites es continuen amb Retorn (i es renumeren), Tab sagna, Ctrl+B i Ctrl+I, els signes de format s'amaguen fora de la línia del cursor, i Alt+↑/↓ mou paràgrafs. **Escenes**: crear-ne, dividir-les i moure-les dins del capítol (Alt+Maj+↑/↓) i a un altre capítol, dividir i unir capítols, amb els enllaços `[[capítol#escena]]` reescrits. **Projecte**: objectiu i data límit amb previsió, on surt una fitxa al manuscrit (Ctrl+Alt+U), línia temporal a l'outliner i perfils de compilació (amb marques i notes per revisar). **Lectura**: anar a una escena i imatges. Ruta clicable sobre l'editor i al panell de consulta; doble clic als divisors. Paquet `.deb` autònom per a Ubuntu 24.04 i Mint 22. |
| 0.17.0 | 2026-12-11 | Beta. **Estadístiques de la història**: pestanyes *Personatges* (escenes, capítols, mencions al text, POV i paraules des del seu punt de vista, primera i darrera escena, absència més llarga, edat; la franja del POV al llarg del llibre i qui coincideix amb qui), *Llocs* (i qui hi surt), *Temps* (abast, salts enrere, el·lipsis, paraules per mes o any) i *Revisa* (on les metadades i el text no lliguen, un personatge a dos llocs el mateix dia, abans de néixer o després de morir, dates que Fàbula no entén); doble clic hi va. `naixement:` i `mort:` a la fitxa del personatge (a la plantilla, i presos de la nota en portar-la del vault). **Dates escrites a mà**: `01/10/1657`, `1-10-1657`, `1 d'octubre de 1657`…, que es desen com `1657-10-01`. **Panell de metadades** més fàcil: calendari amb precisió (dia, mes o any), personatges en etiquetes i avís dels noms sense fitxa, que es pot crear. *Exporta el document…* al botó dret de l'arbre. |
| 0.18.0 | 2026-12-13 | Beta. **Lateral dret amb barra de botons**, amb quatre panells: metadades, **mencions d'un document** (els enllaços que hi porten i on se'n parla sense enllaç, al projecte i al vault, com els *Backlinks* d'Obsidian; es converteixen en enllaç i el panell segueix el document obert), **etiquetes** (`#nom` al text i `tags:` a la capçalera, del projecte i del vault, en arbre per a les niades, per ordre alfabètic o de freqüència i amb filtre; `tag:nom` a la cerca a tot el projecte; en compilar, sense el `#`, tal com són o fora) i **esquema del document** (els títols niats amb les paraules de cada secció, segueix el cursor, filtre, plegar i desplegar, i Alt+↑/↓ mouen la secció). **Mode esclau**: Fitxer → *Envia a la Pi* escriu el document obert a la Raspberry Pi amb Phileas i en recull els desats; si no hi arriba, la busca a la xarxa local, i no es perd res si Noto o l'ordinador es tanquen. **Corrector**: la llengua del document, sempre visible a la barra d'estat (Maj+F7 la canvia). **Estadístiques**: finestra no modal, damunt de l'editor, i doble clic a un personatge o un lloc n'obre la fitxa. |
| 0.18.2 | 2026-12-13 | *Retirada el 2026-12-14 (release i etiqueta), substituïda per la 0.19.0.* Correcció. Moure seccions a l'esquema amb Alt+↑/↓ i canviar de document feia petar Noto (PySide6 6.12, `QTreeWidget.clear()` amb títols niats). **Aparella amb la Pi**: un ordinador nou entra a la Raspberry Pi amb el codi que hi mostra *aparella*, sense terminal. |
| 0.19.0 | 2026-12-14 | Beta. Recull la 0.18.2 (retirada) i hi afegeix una correcció del **mode esclau**: el darrer desat de Phileas a la Pi ja no es pot perdre en tancar-lo (Noto rebia el final abans del desat). **Esquema**: moure seccions amb Alt+↑/↓ i canviar de document ja no fa petar Noto (PySide6 6.12). **Aparella amb la Pi**: un ordinador nou entra a la Raspberry Pi amb el codi que hi mostra *aparella*, sense terminal. Proves de la Pi i de la interfície més estables (també a Windows). |
| 0.20.0 | 2026-12-17 | Beta. **Cerca com la d'askSam**: consultes amb `AND`, `OR`, `NOT`, parèntesis, comodins, camps de la capçalera (`estat=revisat`, `data>1657`), `tag:`, proximitat (`NEAR/n`, a la mateixa frase o paràgraf), escenes com a unitat, cerca aproximada (`paraula~`), ordre (també per rellevància), *Refina* dins dels resultats i consultes desades (★). **Carpetes dinàmiques** (Ctrl+Alt+C): els documents agrupats pel valor d'un camp. **Vaults grans**: els textos es preparen un sol cop i en segon pla en obrir el projecte, sense aturar l'escriptura; la cerca, les mencions i les etiquetes els esperen (fins a 30.000 notes; mides recomanables a l'ajuda). **Llibres EPUB** al panell de consulta: llegir, cercar, índex, enllaços, *Cita a la nota* i on s'era. Inici i Fi al panell de consulta; Ctrl+clic a un enllaç a una pàgina d'un PDF hi porta. **Vault**: triar diverses entrades i moure-les juntes (*Mou a…*, o una subcarpeta nova). |
| 0.21.0 | 2026-12-20 | Beta. **Lateral esquerre amb barra de botons**: l'arbre, la cerca a tot el projecte, les marques i on surt una fitxa. **Editor**: números de línia (Visualitza o el botó de la barra del document), imatges de Markdown `![](…)` locals i de la xarxa (també a la lectura; les de la xarxa només amb *Mostra les imatges*, i a la memòria, mai al disc) i enllaços `[text](adreça)` plegats fins al text amb Ctrl+Maj+Y. **Enllaços de fora** (`https:`, `mailto:`…): *Obre l'enllaç al navegador* i *Copia l'adreça* al botó dret de l'editor, la lectura, l'EPUB i el PDF, i Ctrl+clic a l'editor. **Recerca**: les pàgines HTML del vault es llegeixen al panell de consulta, i una zona d'un PDF o d'una imatge es retalla com a imatge de la nota (Alt+arrossegar o el botó *Zona*). Els valors d'un camp de text se separen per punt i coma (`Martínez, José; Mesalles, Olga`); panell de carpetes més llegible, i les etiquetes i les carpetes es posen al dia en suprimir un document. A la lectura, les llistes numerades tenen prou sagnat. |
| 0.22.0 | 2026-12-22 | Beta. **Enllaços mentre s'escriu**: `[[` suggereix les notes (les obertes darrerament i, amb text, les que hi comencen primer), i `[[nota#`, `[[#` i `#^` els títols i els blocs del document. **Recerca**: notes noves del vault des d'una plantilla (la carpeta d'Obsidian, Templater o una de triada, amb les marques de data i títol), i un manual per a un sistema de plantilles de recerca històrica; les marques per a mi (`%% %%`, `TODO`, `[?]`) també al vault; les consultes i les carpetes entenen els enllaços d'Obsidian de la capçalera (`lloc=Breda` troba `"[[Breda]]"`) i les claus sense accents. **PDF**: l'enllaç d'una cita porta al text citat (`#page=N&text=…`), i *Enllaça aquí a la nota* fa un enllaç a la línia sense cita. **Compilació**: el PDF es fa amb Typst, dins de tots els paquets (o amb Qt si no hi ha cap motor), amb aspecte de llibre o de manuscrit per enviar; l'EPUB, amb aspecte de llibre, coberta (qualsevol imatge, recordada per al projecte) i identificador estable. A la lectura, les línies llargues es parteixen, també als blocs de codi. |
| 0.23.0 | 2026-12-24 | Beta. **Taula de resultats** (Ctrl+Alt+Y, `noto taula`): una consulta amb els camps de la capçalera en columnes, també dins d'una carpeta del vault o per escenes; vista prèvia de la fila al panell de consulta, una tira per tornar-hi i passar al resultat següent, i taules desades que s'exporten i s'importen. Consultes i taules desades, en seccions. **Recerca**: *Nou vault de recerca…* (amb plantilles d'exemple i manuals), valors suggerits als camps de la capçalera, `[[` també a la capçalera i enllaços sense cometes, fitxers copiats des del gestor de fitxers, *Mostra tots els fitxers del vault*, i la fitxa portada i la nota d'on ve lligades. **Versions**: l'històric des del botó dret de l'arbre, amb els canvis per paraules; segueix el document si es mou o canvia de nom, i en guarda 50 per document (una cada hora mentre s'escriu). **Arbre**: el menú del botó dret reagrupat i amb icones, un clic obre PDF, llibres i imatges al panell, i *Mou a la paperera* també al projecte i amb diverses files. **Barra d'eines** personalitzable. *Aplica una plantilla* a la fitxa o la nota oberta. Dreceres com les d'Obsidian: Ctrl+P, la paleta d'ordres, i Ctrl+O, el salt a un document (obrir una carpeta passa a Ctrl+Alt+Maj+O). Mencions: compten els enllaços de la capçalera. |
| 0.24.0 | 2026-12-26 | Beta. **Aspecte nou** dels panells laterals, els diàlegs i l'outliner, i menús reagrupats per seccions, amb icones. **Temes propis**: crear-los, editar-los amb vista prèvia, importar-los i exportar-los, amb un fons gràfic facultatiu (pautes i resplendor); fora el tema WordPerfect. **Mode recerca**, que amaga la part literària en projectes que són sobretot recerca. **Outliner**: selector *Manuscrit / Línia temporal*, columnes que es trien, sinopsi sencera i filtres de personatge i lloc; el panell de metadades en segueix la fila. L'estat, tancat a la llista del projecte. **Pi**: el document enviat queda cedit fins que es recupera o se'n cancel·la la cessió, també en tancar Noto; es pot deixar pendent si la Pi és apagada; submenú al botó dret de l'arbre; la finestra no s'atura mentre espera. **Instantànies**, també en un panell del lateral dret. *Copia a…* al vault, i idees des de qualsevol vista, amb la font com a enllaç al lloc exacte. El candau es diu *Bloqueja*. Corregit: la memòria d'una finestra tancada no s'alliberava. |
| 0.25.0 | 2026-12-27 | Beta. **Tasques**: els `- [ ]` del projecte i del vault, amb el format del connector Tasks d'Obsidian, en un panell del lateral dret (per data, prioritat, estat o document; de tot arreu o d'una carpeta), que es canvien amb el botó dret; els camps s'escriuen amb `;`; els blocs ` ```tasks ` es veuen com una taula a la vista de lectura. Plantilla *Nota diària*. **Composicions amb nom**, diverses per projecte. **Barra d'estat**: selectors de projecte i de composició. `- [?]` és un dubte, no una tasca. |
| 0.26.0 | 2026-12-27 | Beta. **El que és d'un projecte viu dins del projecte**: composicions, consultes i taules desades, vault, plantilles i mode recerca, a `noto.json`; els cursors, les pàgines i el darrer document, a `.noto/estat.json`. Es conserven en moure el projecte, canviar-ne el nom o copiar-lo a un altre ordinador. Les dades d'abans hi passen en obrir cada projecte per primera vegada. Convé actualitzar alhora els ordinadors que comparteixen projectes: la 0.25.0 no llegeix `noto.json`. |
| 0.27.0 | 2026-12-28 | Beta. **Pla del llibre** (Ctrl+Alt+Maj+P): els capítols i les escenes en targetes, amb la sinopsi; s'hi editen, s'hi creen i s'hi mouen arrossegant, també a la **safata** (`safata/`, el que encara no se sap on va), i els moviments es desfan amb Ctrl+Z. Color per estat, llargada i filtre de buits. La **sinopsi pot tenir paràgrafs**. *Exporta el resum del llibre* i submenú *Exporta*. **Còpia de seguretat per correu**, facultativa, amb el compte de l'usuari i la contrasenya al clauer del sistema. Temes propis: un color per nivell de títol; més temes d'Obsidian per importar. Corregit: en una línia amb un emoji, el ressaltat quedava desplaçat i algunes accions escrivien al lloc equivocat. |
| 0.28.0 | 2026-12-29 | Beta. **Punts de llibre dels PDF** (Ctrl+D): marcar un lloc d'un PDF, tornar-hi des d'un panell del lateral esquerre i enllaçar-lo a la nota; es desen amb el projecte, a `noto.json`, i el PDF no es toca. **Composicions**: *Desa la composició…* pregunta si s'ha d'actualitzar la darrera utilitzada o fer-ne una de nova, i ja no en substitueix cap sense dir-ho. La interfície i l'ajuda parlen de la Raspberry Pi, i no de BYOK. |
| 0.29.0 | 2026-12-31 | Beta, de memòria i estabilitat, sense funcions noves. Noto ja no creix en sessions llargues: els diàlegs i els menús s'eliminen en tancar-los (uns 10 MB cada cop, el de Preferències), i també les files de l'arbre que se substitueixen mentre s'escriu, les fletxes repintades, les icones dels temes provats (25 MB per color) i els completadors del panell de metadades. |

**Per passar a beta** (decidit el 2026-11-21), la beta ha de fer tot el que diuen els principis i només li ha de faltar polir errors:

- ~~la vista de Recerca lligada a Obsidian (P7, pregunta oberta 5)~~ (feta a la **0.5**, la primera beta, el 2026-11-25);
- ~~la cerca a tot el projecte~~ (feta el 2026-11-22, a memòria; el vault també es cerca a memòria des de la 0.5, sense FTS5);
- ~~el paquet de Windows provat en un Windows de debò, amb el corrector (P10)~~ (fet el 2026-11-23: Windows 11, amb el corrector i pandoc);
- ~~la llicència i l'identificador definitius~~ (decidits el 2026-11-23: GPL-3.0-or-later i `io.github.asolans.Noto`);
- ~~les regles **(provisional)** de `01 - Format.md` contrastades amb Fàbula~~ (fet el 2026-11-23, amb el codi de Fàbula: totes són compatibles).

## Antivirus a Windows

L'executable i l'instal·lador no estan signats (Authenticode). En alguns equips, SmartScreen avisa abans d'executar l'instal·lador (*Més informació → Executa igualment*) o, si l'administrador ho imposa, no el deixa executar; i Defender pot prendre per maliciós un executable de PyInstaller (un fals positiu conegut). El que es fa (des de la 0.5):

- Dades de versió a `noto.exe` (`dades_de_versio` a `noto.spec`) i a l'instal·lador (`VersionInfo…` a `noto.iss`): autor, producte, descripció i versió.
- Sense UPX (`upx=False`).
- Cada instal·lador nou es pot enviar a Microsoft com a fals positiu (microsoft.com/wdsi/filesubmission), perquè Defender el deixi passar a tots els equips.

Signar-lo és l'única solució completa. Azure Artifact Signing no accepta particulars de fora dels EUA i el Canadà (2026); SignPath Foundation signa gratis projectes de codi obert, però demana el repositori públic i la compilació automàtica; un certificat OV costa uns quants centenars d'euros l'any. Sense decidir.

## Identitat

- **Identificador**: `io.github.asolans.Noto` (decidit el 2026-11-23; abans, `cat.noto.Noto`, provisional). El fan servir el Flatpak, el fitxer `.desktop`, les metadades AppStream i la finestra a Wayland (`setDesktopFileName`, `noto.APP_ID`). És el de l'usuari de GitHub, que Flathub accepta sense un domini propi. Un Flatpak instal·lat amb l'identificador antic és una altra aplicació: s'ha de desinstal·lar (`flatpak uninstall --user cat.noto.Noto`).
- **Icona**: `noto/dades/noto.svg`. `empaquetament/pyinstaller/icona.py` en fa el `.ico` de Windows amb Qt.
- **Llicència**: GPL-3.0-or-later (decidida el 2026-11-23; principis, §3 i §7). El text és a `LICENSE`, a l'arrel; va dins de cada paquet (`/app/share/licenses/io.github.asolans.Noto/` al Flatpak, al costat de l'executable a PyInstaller) i el declaren `pyproject.toml` i el fitxer de metadades AppStream. pandoc, que va dins dels paquets com un programa a part, és GPL-2.0-or-later: compatible.

## Linux: Flatpak

```bash
flatpak run org.flatpak.Builder --user --force-clean --install \
    --state-dir=build/flatpak-estat build/flatpak empaquetament/flatpak/io.github.asolans.Noto.yml
flatpak run io.github.asolans.Noto --prova-arrencada
```

- Runtime `org.freedesktop.Platform` 26.08, no el de KDE: les rodes oficials de PySide6 ja porten Qt, i així no depenem del ritme del runtime de KDE.
- Permisos: Wayland amb X11 de reserva, GPU, **tot el sistema de fitxers** (`--filesystem=host`, des de la 0.5; abans, la carpeta personal) i, per al terminal, `org.freedesktop.Flatpak` (vegeu més avall), i per mostrar un fitxer al gestor de fitxers, `org.freedesktop.FileManager1` (sense, només s'obre la carpeta). Els projectes i els vaults poden ser a qualsevol lloc, també en un disc extern, i Noto els ha de llegir sencers; amb el portal de fitxers només veuria el que s'obre un per un. No té xarxa (P11).
- **pandoc** va dins del paquet (mòdul `pandoc`, el binari estàtic oficial, 3.13): el runtime no en porta i el del sistema no es veu des del Flatpak, i sense ell la compilació només pot fer `.md`. Per canviar-ne la versió cal canviar l'URL i el `sha256` (el publica GitHub a la pàgina de la versió). pandoc és GPL-2.0-or-later; va com un programa a part que Noto crida, però s'ha de tenir en compte quan es decideixi la llicència. *Verificat el 2026-11-22: compila a docx, odt, epub i html.*
- **Typst** (mòdul `typst`, el binari estàtic oficial, 0.15.1, Apache-2.0; afegit el 2026-12-22) és el motor de PDF de pandoc (`01 - Format.md`, §13): sense, el PDF el fa Qt, sense partició de mots. Uns 56 MB instal·lat (17 MB comprimit). Per canviar-ne la versió cal canviar l'URL i el `sha256` (GitHub el dona a la pàgina de la versió); els `.deb` els llegeixen d'aquí. `--prova-arrencada` diu `typst` si el troba i `sense typst` si no.
- **pypdfium2** (mòdul `pypdfium2`, la roda oficial de x86_64) per veure els PDF al panell de consulta. Per canviar-ne la versió cal canviar l'URL i el `sha256` (els dona PyPI). A PyInstaller hi entra sol (`pyproject.toml`, `[gui]`, i els hooks de `pyinstaller-hooks-contrib`). `--prova-arrencada` diu `pdf` si el visor el pot fer servir i `sense pdf` si no.
- Ocupa uns 416 MB instal·lat, més uns 56 MB de Typst (des del 2026-12-22): 247 MB sense pandoc, perquè PySide6-Essentials porta mòduls que no fem servir (QML, Quick), i la resta és pandoc. Es pot reduir més endavant amb més `cleanup`.
- Només x86_64. Per a aarch64 cal afegir les rodes d'aquesta arquitectura.
- **Obre un terminal aquí** (botó dret de l'arbre, `noto/ui/terminal.py`) obre el terminal de l'ordinador amb `flatpak-spawn --host`, que necessita `--talk-name=org.freedesktop.Flatpak`. Aquest permís deixa executar qualsevol programa fora del paquet; el manifest el porta des del 2026-11-28 (decidit amb l'usuari), i Flathub l'hauria de justificar o demanar-ne la retirada. Un paquet anterior no el té: Noto diu com donar-lo (`flatpak override --user --talk-name=org.freedesktop.Flatpak io.github.asolans.Noto`).

## Linux: paquet .deb

Decidit el 2026-12-01 (`00 - Principis.md`, §7), a partir de la 0.12. Per a Debian 13 i les derivades que portin PySide6 6.8 o posterior (Ubuntu i Mint, per comprovar).

```bash
empaquetament/deb/construeix.sh            # dist/noto_X.Y.Z-1_amd64.deb, la versió de noto/__init__.py
empaquetament/deb/construeix.sh --local    # amb la versió local (vegeu *Versions locals*)
sudo apt install ./dist/noto_X.Y.Z-1_amd64.deb
noto-gui --prova-arrencada
```

- **Qt i PySide6 són els de Debian** (`Depends`: `python3-pyside6.qtcore`, `.qtgui`, `.qtwidgets`, `.qtsvg` i `.qtdbus`, 6.8 o posteriors, i `libhunspell-1.7-0`; `Recommends`: `hunspell-ca`, `hunspell-es` i `pandoc`). Un mòdul de Qt nou que faci servir Noto s'ha d'afegir als `Depends` del guió.
- **Dins del paquet**: el codi de Noto (el que és a git) i **pypdfium2**, que Debian no té, a `/usr/lib/noto/`, fora de `dist-packages` perquè no topi amb cap paquet de Python del sistema. També **Typst**, el motor de PDF, a `/usr/lib/noto/typst/typst` (Debian no en té paquet): el binari del manifest del Flatpak, amb la seva llicència a `/usr/share/doc/noto/typst/`; fa que el paquet passi d'uns 4 MB a uns 21. La roda de pypdfium2 és la del manifest del Flatpak: el guió en llegeix l'URL i el `sha256`, i per canviar-ne la versió només cal canviar el manifest. Per pypdfium2 el paquet és `amd64` i no `all`: fa uns 4 MB (14 MB instal·lat).
- `/usr/bin/noto` i `/usr/bin/noto-gui` són el Python del sistema (`python3 -P`) amb `/usr/lib/noto` davant. En instal·lar-lo es compilen els `.py` (`postinst`) i en treure'l s'esborra la memòria cau (`prerm`).
- També porta el `.desktop`, la icona, el metainfo (amb la versió local, si n'hi ha), la llicència i `copyright` amb les de pypdfium2 i PDFium.
- `Maintainer` és el nom i el correu de `git config`; es pot canviar amb `NOTO_RESPONSABLE="Nom <correu>"`.
- **Paquet autònom** (`construeix.sh --autonom`, `dist/noto_X.Y.Z-1_amd64_autonom.deb`), afegit el 2026-12-05: per a les distribucions sense PySide6 6.8, com Ubuntu 24.04 i Linux Mint 22 (que només tenen el 6.6). Porta, a `/usr/lib/noto/`, les rodes de PySide6-Essentials i shiboken6 del manifest del Flatpak (URL i `sha256`), podades amb `empaquetament/deb/poda_pyside.py`: només els mòduls que fa servir Noto (`MODULS`: QtCore, QtGui, QtWidgets, QtSvg i QtDBus), els connectors de la llista `CONNECTORS` (xcb, Wayland, offscreen, temes, mètodes d'entrada, formats d'imatge), les traduccions `qtbase_*` i les biblioteques de Qt que tot això necessita (`readelf`). De 246 MB queden en 107; el paquet fa 27 MB. Funciona amb el Python del sistema (les rodes són `abi3`, de Python 3.10 en amunt, i `manylinux_2_34`: glibc 2.34 o posterior). Els `Depends` són les biblioteques del sistema que fan servir les de Qt (trobades amb `ldd` en una arrel d'Ubuntu 24.04), amb noms que valen també a Debian 13; el connector del tema de GTK no hi és, perquè és opcional. Es diu `noto`, com l'altre: només se'n pot tenir un d'instal·lat. Un mòdul de Qt nou que faci servir Noto s'ha d'afegir a `MODULS`, i un connector nou, a `CONNECTORS`.
- **Provar-lo a Ubuntu 24.04 sense màquina virtual**: una arrel de `ubuntu-base-24.04.*-base-amd64.tar.gz` (cdimage.ubuntu.com), desempaquetada i oberta amb `unshare --map-auto --map-root-user` i `chroot`. Dins s'hi pot fer `apt-get install ./noto_…_autonom.deb` i `QT_QPA_PLATFORM=offscreen noto-gui --prova-arrencada`.
- **El codi ha de funcionar amb PySide6 6.8**, que és més antic que les rodes amb què es desenvolupa (6.12). Coses que van sortir en fer-lo: `QAction.menu()` lliga el menú a l'objecte Python de l'acció i, quan aquest desapareix, invalida el menú i els submenús (es fa servir `finestra.submenus`, també a les proves); `QSortFilterProxyModel.beginFilterChange` és de Qt 6.10 (a la 6.8, `invalidateFilter`). El CI ho comprova (vegeu *Proves a GitHub*). Per passar les proves aquí amb el PySide6 de Debian sense instal·lar-lo: `apt-get download` dels paquets `python3-pyside6.*` (també `.qttest`), `libpyside6-py3-6.8` i `libshiboken6-py3-6.8`, `dpkg-deb -x` a una carpeta i `PYTHONPATH=<carpeta>/usr/lib/python3/dist-packages LD_LIBRARY_PATH=<carpeta>/usr/lib/x86_64-linux-gnu python3 -m unittest …`.

## Corrector

Cada paquet ha de portar, o trobar, la biblioteca de Hunspell i els diccionaris de català i castellà. Des del 2026-11-23, Noto porta els diccionaris a `noto/dades/diccionaris/` (els de Debian 13, sense canvis; origen, versió i llicència a `LLEGEIX.md` de la mateixa carpeta): van dins de tots els paquets i se'n fan servir quan el sistema no en té. Els del sistema tenen prioritat.

| Paquet | Biblioteca | Diccionaris |
|---|---|---|
| Debian i altres distribucions (`.venv`, PyInstaller) | `libhunspell-1.7` del sistema | `/usr/share/hunspell` (paquets `hunspell-ca`, `hunspell-es`) i, si no hi són, els de Noto |
| Flatpak | La del runtime | Els de l'extensió d'idioma del runtime (`org.freedesktop.Platform.Locale`), que només porta els idiomes configurats a la instal·lació (els altres hi són com a enllaços trencats); per als que hi falten, els de Noto. |
| Windows | Les DLL de MSYS2 (UCRT64), a `dist\noto\_internal\`: `libhunspell-1.7-0.dll` i les tres que necessita (`libstdc++-6.dll`, `libgcc_s_seh-1.dll`, `libwinpthread-1.dll`), amb les llicències a `llicencies-hunspell\`. Les posa `empaquetament/windows/hunspell.py`, que baixa els paquets de MSYS2 i en comprova el SHA-256. | Els de Noto |

Llicències: el diccionari català (Softcatalà) és GPL-2.0-or-later i LGPL-2.1-or-later; el castellà (RLA-ES), GPL-3.0-or-later, LGPL-3.0-or-later o MPL-1.1-or-later; Hunspell, MPL, GPL o LGPL; libgcc i libstdc++, GPL-3.0 amb l'excepció de la biblioteca d'execució de GCC. Tot és compatible amb la GPL-3.0-or-later de Noto.

El CI de Windows també fa servir les DLL de `hunspell.py` (`NOTO_HUNSPELL`), i per tant les proves del corrector s'hi passen.

## Linux i Windows: PyInstaller

La mateixa recepta (`empaquetament/pyinstaller/noto.spec`) serveix per als dos sistemes:

```bash
.venv/bin/python empaquetament/pyinstaller/icona.py build/icona
.venv/bin/pyinstaller --noconfirm --distpath dist --workpath build/pyinstaller empaquetament/pyinstaller/noto.spec
dist/noto/noto --prova-arrencada
```

A Linux fa una carpeta de 162 MB (des de la 0.10, amb QtDBus per a *Mostra al gestor de fitxers*): 83 MB són Qt, i 31 MB d'aquests són les dades d'ICU.

## Windows

Des de l'arrel del projecte, en una màquina Windows amb Python 3.11 o posterior:

```powershell
powershell -ExecutionPolicy Bypass -File empaquetament\windows\construeix.ps1
```

El guió:
1. crea `.venv-windows`;
2. passa les proves;
3. fa l'executable;
4. hi posa Hunspell (vegeu *Corrector*), pandoc i Typst (vegeu sota);
5. comprova que arrenca;
6. si hi ha Inno Setup 6, fa `dist\instal-lador\noto-<versió>-windows-x64.exe`.

**Typst** (el motor de PDF) va igual, a `dist\noto\typst\`, amb `LICENSE` i `NOTICE`: el zip oficial, de la mateixa versió que el Flatpak (`$TypstVersio` i `$TypstSha256`).

**pandoc** va dins del paquet, a `dist\noto\pandoc\`, amb els fitxers de la seva llicència: el zip oficial de Windows, de la mateixa versió que el Flatpak (3.13). El guió el baixa de GitHub la primera vegada (`build\`), en comprova el SHA-256 i n'executa `--version`. Per canviar-ne la versió cal canviar `$PandocVersio` i `$PandocSha256` al guió. Noto (`compilacio.pandoc`) fa servir el del paquet abans que el del sistema, i el crida sense obrir cap finestra de consola.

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

Una tercera feina passa les proves en un contenidor Debian 13 amb el PySide6 del sistema (6.8), el que fa servir el `.deb` (pypdfium2, amb pip).

No substitueix la màquina virtual: no prova la interfície a mà, ni el paquet, ni l'instal·lador.

## Provar a Windows

Una màquina virtual de libvirt amb Windows 11 (`win11`, a la xarxa `default`: l'amfitrió és 192.168.122.1) i els scripts d'`empaquetament/windows/vm/`. No cal cap carpeta compartida: la màquina virtual es baixa el codi de l'amfitrió per HTTP.

A l'amfitrió, una sola vegada, s'obre el port a la xarxa de les màquines virtuals (ufw ho bloqueja):

```bash
sudo ufw allow in on virbr0 to any port 8765 proto tcp
```

Perquè es pugui copiar i enganxar entre l'amfitrió i la màquina virtual (i la pantalla s'ajusti a la finestra), a Windows hi ha d'haver l'agent SPICE, que és a les eines de convidat de virtio-win (*verificat el 2026-11-28*, virtio-win 0.1.302). Es baixa amb `curl.exe`, no amb `iwr`: fedorapeople.org té una protecció contra robots que a PowerShell li torna una pàgina d'avís de 4 KB en lloc del fitxer. El paquet vell `spice-guest-tools` no arrenca a Windows 11. A PowerShell:

```powershell
cd $env:USERPROFILE; curl.exe -L -o virtio-win-guest-tools.exe https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/archive-virtio/virtio-win-0.1.302-1/virtio-win-guest-tools.exe; (Get-Item .\virtio-win-guest-tools.exe).Length
```

Si la mida és 31642483, s'instal·la amb `Unblock-File .\virtio-win-guest-tools.exe; .\virtio-win-guest-tools.exe`. Per saber si l'agent funciona, a l'amfitrió, `virsh -c qemu:///system dumpxml win11 | grep com.redhat.spice.0` ha de dir `state='connected'`.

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
