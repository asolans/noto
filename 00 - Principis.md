# 00 · Principis (2026-11-20)

**Noto** és una aplicació d'escriptori, en Python, per escriure textos llargs, organitzar-los en projectes literaris i documentar-ne la recerca. Funciona a GNOME, a KDE i a Windows. És **una sola aplicació**, no un conjunt d'eines que es criden entre elles.

Aquest document fixa el que no es negocia (els principis) i el que encara cal decidir. És el punt de partida del projecte: qualsevol decisió posterior que hi vagi en contra s'ha de discutir, i si s'accepta, s'anota aquí.

## 1. Què és i què no és

**És**:
- Un editor de Markdown per escriure prosa, còmode durant hores, sense distraccions i amb el corrector de català i castellà sempre a punt.
- Un organitzador de llibres: capítols, escenes, personatges, llocs, notes, objectius, estats i revisió.
- Un espai de recerca: fitxes de fonts i de bibliografia, enllaços i cerca de text complet.
- Compatible de manera nativa amb els **projectes Fàbula** i amb els **vaults d'Obsidian**.

**No és**:
- Un processador de textos amb maquetació. La forma final la dona l'exportació (pandoc).
- Un clon d'Obsidian: no té connectors ni graf, i no vol ser una base de coneixement general.
- Un servei al núvol. No té comptes, ni servidor, ni sincronització pròpia.
- Un Scrivener complet. Si una funció no serveix per escriure, organitzar o documentar, no hi entra.

## 2. Principis

### P1. Els fitxers són la veritat

Tot el que és de l'usuari viu en fitxers `.md` amb capçalera YAML i en carpetes normals. L'aplicació no té cap base de dades pròpia que contingui informació que no es pugui reconstruir a partir dels fitxers.

- Els índexs (cerca, enllaços, recomptes) són **memòria cau**: van a una carpeta amb punt (`.noto/`), es poden esborrar sense perdre res i es refan sols.
- Si l'aplicació desapareix demà, el projecte continua sent llegible i editable amb qualsevol editor de text o amb Obsidian.
- La configuració de l'usuari és un fitxer de text llegible, no un registre ni un format binari.

### P2. Markdown net i YAML pla

El text que s'escriu és Markdown que es llegeix bé tal com és, sense l'aplicació.

- **Markdown**: CommonMark amb les extensions que ja fa servir Obsidian i que tenen sentit en la prosa: `[[enllaços]]`, `[[nota|text]]`, `[[nota#secció]]`, `[[nota#^bloc]]`, `![[adjunt]]`, `#etiquetes` (també niades), comentaris `%% %%`, notes al peu `[^1]` i marques de revisió CriticMarkup.
- **YAML**: només claus planes (`clau: valor`) i llistes, en línia (`[a, b]`) o en bloc (`- a`), que són les que escriu Obsidian. Cap estructura niada pròpia. Si un fitxer en porta, es respecta però no s'interpreta.
- **Res de propietari dins del text**: res de marques invisibles, identificadors dins dels paràgrafs ni HTML generat. L'única excepció acceptada és la que ja defineix el format Fàbula: el comentari de metadades d'una línia sota una escena (vegeu l'annex).
- Codificació UTF-8 sense BOM. Es conserva el salt de línia que ja tingui el fitxer (LF o CRLF), i en un fitxer nou es fa servir LF, també a Windows.

### P3. Tocar el mínim

Quan l'aplicació canvia un fitxer, ha de canviar **només el que cal**.

- Canviar una propietat reescriu **només la seva línia** de la capçalera (o l'afegeix al final si no hi és). L'ordre de les claus, els comentaris, les claus desconegudes i el format de les llistes queden igual.
- No es reformata mai el text en desar: ni l'ajust de línies, ni els espais, ni l'estil de les llistes, ni els títols. Si un fitxer s'obre i es desa sense canvis, ha de quedar idèntic, byte per byte.
- El desat és atòmic (fitxer temporal, `fsync` i `rename`) i conserva els permisos.
- Si un fitxer ha canviat al disc des que es va llegir (un altre programa, una sincronització), l'aplicació no el sobreescriu: avisa i deixa triar.

### P4. Mai no es perd res

- «Eliminar» vol dir moure a `.paperera/` amb la data al nom. L'aplicació no esborra mai un fitxer de l'usuari.
- Abans de qualsevol canvi que no sigui l'escriptura normal (substitució al projecte, acceptar marques de revisió, recuperar una versió, canviar metadades), es desa una instantània a `.versions/`.
- Desat automàtic freqüent i recuperació després d'una fallada.
- Les operacions amb molts fitxers (reordenar, substituir a tot el projecte, reanomenar) es poden desfer o, si fallen a mitges, deixen un registre per recuperar-se.

### P5. Compatibilitat amb Fàbula

L'aplicació obre un projecte Fàbula tal com és, hi treballa i el deixa de manera que Fàbula el pugui continuar obrint sense diferències. L'annex en descriu el format.

- **Llegir-ho tot**: `projecte.md`, grups, capítols, escenes `###`, metadades de capítol i d'escena, fitxes, àlies, enllaços, plantilles, estats, `tancat`, instantànies i diari d'escriptura.
- **Escriure-ho igual**: el mateix format, els mateixos noms de camp (en català i sense accents: `titol`, `estat`, `sinopsi`, `data-limit`…), les mateixes convencions de noms de fitxer (prefix numèric, *slug* ASCII), el mateix ús de `.versions/` i `.paperera/`.
- **Respectar la identitat**: el camp `id:` d'un capítol o d'una fitxa no es canvia ni s'esborra mai. Un fitxer nou en rep un de nou, amb el mateix format. Una còpia feta per l'aplicació no hereta l'`id:` de l'original.
- **Respectar el que no és seu**: les dades internes de Fàbula a `.fabula/` (estat de la sincronització, llistes de la màquina) no es toquen. L'única excepció és `.fabula/diari.csv`, on s'hi pot afegir el dia si el format és exactament el mateix.
- **Respectar el `tancat: si`**: un capítol tancat no el canvia cap operació massiva i l'editor demana confirmació abans d'escriure-hi.
- **Alineat amb una versió concreta**: la compatibilitat es declara respecte d'una versió del format de Fàbula (la que descriu l'annex) i es verifica amb un joc de projectes de prova. Si Fàbula evoluciona, l'annex s'actualitza abans que el codi.
- **Sense dependència**: l'aplicació no crida Fàbula ni en necessita el codi. Implementa el format pel seu compte.

### P6. Compatibilitat amb Obsidian

Un projecte o un vault es pot obrir alhora amb Obsidian i amb l'aplicació.

- Els enllaços es resolen com ho fa Obsidian: pel nom del fitxer, pel títol i per `aliases`/`alies`, sense distingir majúscules (i, com a Fàbula, tampoc els accents).
- Les propietats estàndard d'Obsidian (`tags`, `aliases`, `cssclasses`) s'entenen i es conserven.
- La carpeta `.obsidian/` no es toca mai.
- Qualsevol carpeta pot ser un espai de treball: un vault d'Obsidian, un projecte Fàbula o, simplement, una carpeta de textos.

### P7. Una sola aplicació, tres maneres de treballar

L'escriptura, el projecte i la recerca són **vistes del mateix espai de treball**, no programes.

- **Escriure**: l'editor, a pantalla completa si cal.
- **Projecte**: l'arbre del llibre (capítols, escenes, fitxes), l'outliner amb metadades, els objectius, la línia temporal, la revisió i la compilació.
- **Recerca**: fitxes, etiquetes, relacions, cerca de text complet i un calaix d'idees.

Tot es comparteix: un sol document obert, un sol porta-retalls, una sola cerca, una sola configuració, un sol corrector. Des d'una fitxa de recerca es pot citar al capítol sense canviar de programa, i des del capítol es pot consultar una fitxa en un panell lateral sense perdre el lloc.

### P8. Escriure és el primer

Totes les altres funcions són al servei de l'escriptura, i no al revés.

- L'editor s'obre ràpid i no es bloqueja mai: indexar, comptar o cercar ho fa en segon pla.
- Mode concentració (pantalla completa, sense panells), màquina d'escriure (la línia on s'escriu no arriba mai a baix: salt o línia fixa, com a Phileas) i enfocament (el paràgraf actual destacat).
- Tipografia en escriure, per al català i el castellà: guió llarg, cometes « », punts suspensius, apòstrof tipogràfic. Es pot desactivar.
- Corrector ortogràfic català i castellà (Hunspell), per document o per projecte (`idioma:`), amb un diccionari personal per projecte.
- Markdown viu: els signes es veuen atenuats, no s'amaguen, i el text queda tal com és al fitxer.
- Comptador de paraules, coherent arreu: la barra d'estat, l'arbre i el diari compten de la mateixa manera (la prosa, sense capçalera YAML ni metadades).

### P9. Teclat primer, ratolí també

- Totes les accions tenen tecla i una paleta d'ordres que les troba pel nom.
- Les tecles segueixen les convencions de cada sistema (Ctrl+S, Ctrl+F…) i es poden canviar.
- Amb el ratolí tot és igual d'accessible: menús, panells, arrossegar per reordenar capítols.

### P10. Multiplataforma de debò

- Linux (GNOME i KDE, Wayland i X11) i Windows 10/11 són plataformes de primera. macOS, si surt gairebé sense esforç.
- Res que depengui d'un sol escriptori (cap servei de GNOME o de KDE obligatori).
- Rutes, noms de fitxer i salts de línia es tracten de manera portable: noms vàlids a Windows, sense distinció de majúscules en comparar, i res de `:` ni de caràcters prohibits als noms que crea l'aplicació.
- Es lliura amb instal·ladors per a cada sistema; l'usuari no ha d'instal·lar Python.

### P11. Local, privat i sense lligams

- Sense comptes, sense telemetria, sense connexions a la xarxa si l'usuari no les demana.
- La sincronització entre ordinadors la fa una eina de l'usuari (Syncthing, Nextcloud, un núvol, git, un pendrive). L'aplicació no en té cap de pròpia, però ha de conviure bé amb totes: detectar els canvis externs (P3) i reconèixer els fitxers de conflicte habituals.
- L'exportació (docx, odt, epub, pdf, html) es fa amb pandoc, si hi és; el Markdown compilat no necessita res més.

### P12. Català primer

- La interfície, el manual i els missatges estan en català; el castellà, com a segona llengua. Preparada per a la traducció des del primer dia (gettext o el sistema del toolkit), sense textos al codi.
- Els noms dels camps del format són en català, sense accents, perquè són els de Fàbula. Els d'Obsidian es mantenen en anglès quan són els seus (`tags`, `aliases`).

### P13. Senzill d'entendre i de mantenir

- Abans d'afegir una funció, cal veure que l'usa algú que escriu. Les noves funcions entren per etapes petites, cadascuna usable per si sola.
- Dependències poques, conegudes i amb vida llarga. El que és crític per a les dades (llegir i escriure l'YAML, el format Fàbula, el desat) és codi propi, petit i amb proves; no s'hi delega en una biblioteca que pugui reformatar els fitxers.
- Proves automàtiques per al model (format, YAML, enllaços, comptatge, operacions amb fitxers) i un joc de projectes de prova reals: un de Fàbula, un vault d'Obsidian i un llibre gran (més de 150.000 paraules) per mesurar el rendiment.
- Separació estricta entre el **nucli** (model, format, fitxers, sense interfície) i la **interfície**. El nucli es pot provar i fer servir des de la línia d'ordres.

## 3. Decisions tècniques que cal prendre

Aquestes són obertes. Al costat de cadascuna hi ha la proposta inicial, que s'ha de validar.

| Tema | Proposta inicial | Per què / alternativa |
|---|---|---|
| Toolkit gràfic | **Qt 6 amb PySide6** | El mateix codi a KDE, GNOME i Windows amb un aspecte digne, un bon component de text i instal·ladors coneguts. L'alternativa, GTK 4 amb libadwaita, s'integra millor a GNOME però és feble a Windows. |
| Component de l'editor | **Decidit (2026-11-20)**: `QPlainTextEdit` amb ressaltat propi | Mesurat amb el llibre gran (vegeu la secció 7): escriure costa uns 2 ms per tecla fins i tot amb 160.000 paraules en un sol fitxer. `QTextEdit` (text enriquit) es descarta perquè tendeix a reescriure el text. |
| YAML | Lector i escriptor propis per línies (P3) | Les biblioteques (PyYAML, ruamel) reformaten o no conserven bé els comentaris. Es pot fer servir una biblioteca només per llegir, si es verifica que dona el mateix. |
| Markdown | Analitzador propi per a l'estructura (títols, escenes, enllaços, marques). La vista de lectura, amb el Markdown de Qt (`QTextDocument.setMarkdown`) i no ~~`markdown-it-py`~~ (§7, 2026-12-01) | El ressaltat i el recompte necessiten saber on és cada cosa al text original. |
| Cerca de text complet | A memòria, amb les regles de la cerca al document: el projecte (§7, 2026-11-22) i també el vault d'Obsidian (§7, 2026-11-25). ~~`sqlite3` amb FTS5, a `.noto/`, per al vault~~ | Exacta, sense índex per mantenir ni res escrit al vault; prou ràpida amb vaults grans (mesurat). |
| Corrector | **Decidit (2026-11-20)**: Hunspell cridat amb `ctypes` (`noto/nucli/corrector.py`), sense cap dependència de Python | 0,7 µs per paraula en català i 80 ms per carregar el diccionari. `pyenchant` afegia una capa i `spylls` era lent. |
| Distribució | Flatpak i paquet `.deb` (Linux; el `.deb`, §7, 2026-12-01), instal·lador amb PyInstaller o Briefcase (Windows) i un paquet de PyPI | S'ha de provar aviat, en un esquelet, no al final. |
| Versió de Python | 3.11 o posterior | La que porta Debian 13 i les versions actuals de Windows. |
| Llicència | **Decidit (2026-11-23)**: GPL-3.0-or-later | Vegeu la secció 7. |

## 4. Fora de l'abast, de moment

- Edició col·laborativa en temps real.
- Connectors o extensions de tercers.
- Una sincronització pròpia (vegeu P11).
- Maquetació i previsualització de pàgina.
- Mòbil.

## 5. Preguntes obertes

1. ~~**Nom** definitiu de l'aplicació~~ — decidit el 2026-11-20: **Noto** (vegeu la secció 7).
2. ~~**Abast de la compatibilitat amb Fàbula**~~ — decidit el 2026-11-20: per etapes. Primer llegir i editar el text (fet), després les operacions sobre el projecte (vegeu la secció 7) i, més endavant, les metadades, l'outliner, els objectius, la compilació i la revisió.
3. ~~**Espai de treball**~~ — decidit el 2026-11-20: una carpeta oberta cada cop, amb una llista de projectes recents i preferits (com Fàbula). Vegeu la secció 7.
4. ~~**Calaix d'idees**: un fitxer únic (`calaix.md`) o una nota per idea, directament al vault~~ — decidit el 2026-11-27: una fitxa per idea al grup `idees/` del projecte, no al vault (vegeu *Idees* a la secció 7 i `01 - Format.md`, §20).
5. **Recerca**: quins tipus de fitxa (fons, bibliografia, persona, lloc, nota de camp) es porten de fàbrica i com es defineixen els propis. **Recerca ha de tenir una mirada diferent** de la resta de grups, perquè s'encaixarà en un vault d'Obsidian (P6): no es tracta com una llista de fitxes amb plantilla, sinó com una porta a aquell vault. Per això, de moment no té plantilla de fàbrica. *Decidit en part el 2026-11-25*: el grup Recerca mostra un vault d'Obsidian que tria l'usuari (vegeu la secció 7). Queda obert quins tipus de fitxa es porten de fàbrica.
6. ~~**Vista de l'editor**: només text amb Markdown viu, o també una vista prèvia de lectura~~ — decidit el 2026-12-01: l'editor continua sent només text amb Markdown viu; la lectura formatada és un mode del panell de consulta (vegeu la secció 7).

## 6. Primers passos proposats

1. Escriure l'**annex del format** amb exemples i convertir-lo en proves: un projecte Fàbula de prova que s'obre, es desa sense canvis i ha de quedar idèntic.
2. **Nucli** sense interfície: model del projecte, lector i escriptor de l'YAML, escenes, enllaços, recompte. Amb una ordre de línia que en faci el resum.
3. **Esquelet gràfic** amb el toolkit escollit i l'empaquetament a Linux i a Windows, per validar la tria abans d'invertir-hi més.
4. **Editor** usable amb el llibre gran: desat atòmic, autodesat, corrector.
5. Vista de **projecte**, després la de **recerca**.

**Què falta a la vista de Manuscrit** (anotat el 2026-11-22):

- ~~**Marques de revisió**: llistar-les, anar a cadascuna i resoldre-les~~ — fet el 2026-11-22 (§7).
- ~~**Diari i estadístiques**: mostrar el que es recull a `.fabula/diari.csv`~~ — fet el 2026-11-22 (§7).
- ~~**Instantànies**: el sistema de Fàbula, intercanviable entre les dues aplicacions~~ — fet el 2026-11-22 (§7).
- ~~Més endavant: definir com es comporten els **salts d'enllaç** dins de l'aplicació (què obre `[[…]]`, on, i com es torna)~~ — fet el 2026-11-25 (§7).

## 7. Decisions preses

| Data | Decisió |
|---|---|
| 2026-11-20 | L'aplicació es diu **Noto**. El paquet de Python és `noto` i la memòria cau va a `.noto/`. |
| 2026-11-20 | Les proves fan servir `unittest` de la biblioteca estàndard (cap dependència nova, P13). |
| 2026-11-20 | El projecte Fàbula de prova és sintètic (lorem ipsum), generat a partir de l'annex A, a `proves/dades/fabula-lorem/`. S'haurà de contrastar amb un projecte real de Fàbula quan n'hi hagi un. |
| 2026-11-20 | Verificat: Fàbula obre i llegeix bé `fabula-lorem`. Encara cal contrastar-hi les regles provisionals de `01 - Format.md` (recomptes, títols, metadades). |
| 2026-11-20 | Esquelet gràfic amb **Qt 6 i PySide6-Essentials 6.12** (`noto/ui/`): arbre del projecte, editor `QPlainTextEdit` amb Markdown viu, desat automàtic, recompte i capítols tancats. El text es llegeix amb `toRawText()` perquè `toPlainText()` canvia els espais no separables. La tria del toolkit queda pendent de confirmar fins que l'empaquetament funcioni a Linux i a Windows. |
| 2026-11-20 | La configuració de la interfície és un fitxer INI a la carpeta de configuració del sistema (`~/.config/noto/noto.ini`), també a Windows, on `QSettings` faria servir el registre (P1). |
| 2026-11-20 | Empaquetament (vegeu `02 - Empaquetament.md`): Flatpak amb el runtime de Freedesktop 26.08 i les rodes de PySide6, i PyInstaller per a Windows, amb instal·lador d'Inno Setup. Els dos paquets de Linux funcionen; el de Windows està per provar. Qt 6 i PySide6 queden confirmats per a Linux. L'identificador `cat.noto.Noto` és provisional. |
| 2026-11-20 | Diccionari personal de cada projecte: `diccionari.txt` a l'arrel, amb una paraula per línia (vegeu `01 - Format.md`, §10). Els títols i els àlies de les fitxes i dels capítols es reconeixen sols, sense escriure'ls enlloc. |
| 2026-11-20 | Tipografia mentre s'escriu (`noto/nucli/tipografia.py`): `"` → « », `'` → ’ (‘ si obre), `--` → — quan arriba el caràcter següent, `...` → …; Ctrl+Z desfà només la substitució. Instantània a `.versions/` abans del primer desat de cada document en una sessió. |
| 2026-11-20 | Finestra de **Preferències** (Edita → Preferències…, Ctrl+,), amb pestanyes Editor, Escriptura, Corrector i Desat. Totes les preferències són en un sol model (`noto/ui/preferencies.py`) i les dreceres dels menús el canvien. La mida de la lletra es canvia amb Ctrl++, Ctrl+- i Ctrl+0, o amb Ctrl+roda. Els textos del Qt (botons dels diàlegs) es carreguen en català (P12). |
| 2026-11-20 | Separació visual de paràgrafs: entre dues línies seguides es veu un espai, sense canviar el fitxer. És un paràmetre (Preferències → Editor, % de l'alçada d'una línia, per defecte 50 %), amb vista prèvia a l'editor mentre es tria. Implica que en compilar cada línia s'ha de tractar com un paràgraf (vegeu `01 - Format.md`, §4 bis). |
| 2026-11-20 | **Rendiment amb el llibre gran** (`proves/eines/mesura_rendiment.py`, llibre realista de 160.000 paraules en català, amb marques i corrector). Escriure: uns 2 ms per tecla en qualsevol capítol, també amb enfocament i màquina d'escriure. Capítols de 2.000 i 16.000 paraules: s'obren en 10 i 35 ms. Tot el llibre en un sol fitxer (0,8 MB): s'obre en 0,3 s, el recompte en aturar-se d'escriure triga 75 ms i el desat 10 ms. Per arribar-hi: el corrector consulta el diccionari abans que el format, la cerca de comentaris i codi descarta de seguida les posicions que no poden començar-ne cap, el recompte treu els títols d'una sola passada i cada capítol recorda el seu recompte mentre el text no canvia. Temps en un ordinador de sobretaula; a Windows i en portàtils modestos cal tornar-ho a mesurar. |
| 2026-11-20 | **Cerca i substitució** al document obert (Edita → Cerca…, Ctrl+F; Substitueix…, Ctrl+H; F3 i Maj+F3), en una barra sota l'editor (`noto/ui/cerca.py`) amb el nucli a `noto/nucli/cerca.py`. Per defecte no distingeix majúscules ni accents, i sempre unifica la tipografia (’ i ', « » i ", l'espai no separable), perquè la tipografia automàtica no amagui res: `l'Anna` troba `l’Anna`. Opcions: majúscules, accents i paraula sencera (`col·legi` és una paraula). Substituir-les totes és un sol pas de desfer. Només es ressalten les coincidències que es veuen (amb milers, Qt es tornava lent). Amb el llibre en un sol fitxer: 9 ms per tecla a la barra, 25 ms per tornar a cercar després d'editar, 0,3 s per substituir-ne 792. La cerca a tot el projecte vindrà amb l'índex (FTS5). |
| 2026-11-20 | **Canvis externs** (P3, P4, P11): el fitxer obert es vigila (`QFileSystemWatcher`, el fitxer i la seva carpeta, perquè els desats atòmics hi posen un fitxer nou) i també es comprova en tornar a la finestra. Si a l'editor no hi ha canvis, es torna a carregar sol, sense moure el cursor. Si n'hi ha, es pregunta: *Conserva els meus canvis* (la versió del disc va a `.versions/`), *Carrega la del disc* (els canvis de l'editor van a `.versions/`) o *Decideix-ho més tard* (el desat automàtic s'atura fins a Ctrl+S). Si el fitxer ha desaparegut, es pot tornar a desar. |
| 2026-11-20 | **Còpies en conflicte** (P11, `01 - Format.md`, §9 bis): Noto reconeix pel nom les còpies de Syncthing, ownCloud, Nextcloud i Dropbox (també traduïdes, i entre parèntesis només si porten data). No són capítols ni fitxes: no compten, no s'enllacen i no s'hi escriu. En obrir el projecte se n'avisa, i surten al final de l'arbre, només de lectura, per comparar-les; un cop fusionades, Fitxer → Retira la còpia en conflicte les mou a `.paperera/` (primer ús de la paperera, P4). Si n'apareix una mentre s'escriu, es veu a la barra d'estat. També s'avisa dels fitxers amb marques de conflicte de git. La fusió es fa a mà: de moment no hi ha cap vista per comparar. |
| 2026-11-20 | **Diari d'escriptura** (P5, `01 - Format.md`, §9): Noto apunta a `.fabula/diari.csv` amb la regla de Fàbula, 30 s després d'haver desat un capítol i en tancar (només si s'ha pogut desar). La barra d'estat mostrava les paraules d'avui («avui: +N»); es va treure el 2026-11-22. |
| 2026-11-20 | **Recuperació després d'una fallada** (P4, `noto/nucli/recuperacio.py`): mentre un document té canvis que no són al disc, se'n guarda una còpia com a molt cada 5 s, encara que no es pari d'escriure, a la carpeta de dades de l'usuari (`~/.local/share/noto/recuperacio/`, un JSON per document). No va dins del projecte, perquè no se la endugui la sincronització, ni a `.noto/`, que és memòria cau (P1). S'esborra en desar. Si en obrir el projecte n'hi ha, es pot recuperar (un sol pas de desfer torna a la versió del disc) o guardar a `.versions/`. Sortir sense desar també guarda el text a `.versions/`. Amb el llibre en un sol fitxer, la còpia triga uns 9 ms. |
| 2026-11-20 | **Paleta d'ordres** (P9, `noto/ui/paleta.py`): Ctrl+Maj+P troba qualsevol acció activa i qualsevol document; Ctrl+P només els capítols, les escenes i les fitxes (també pels àlies). Sense majúscules ni accents, i amb totes les paraules («maq esc»). |
| 2026-11-20 | **Gestió del projecte, etapa 1** (P5, P7, `noto/nucli/gestio.py`, `01 - Format.md`, §11). Menú Projecte i menú contextual de l'arbre: *Capítol nou* (Ctrl+N, després del seleccionat), *Fitxa nova* (Ctrl+Maj+N, al grup seleccionat o en un de nou), *Canvia el títol* (F2), *Mou el capítol amunt / avall* (Alt+Maj+↑/↓, o arrossegant-lo a l'arbre) i *Retira a la paperera* (Supr a l'arbre). Els fitxers nous fan servir les plantilles i reben un `id:` nou. Reordenar renumera de 10 en 10 amb un registre a `.noto/` per acabar-ho si s'interromp (P4). Canviar el títol no reanomena el fitxer. Els capítols tancats es poden reordenar (només canvia el nom del fitxer), però canviar-ne el títol o retirar-los demana confirmació. |
| 2026-11-20 | **Panell de metadades** (etapa 2, P7, `noto/ui/metadades.py`, `01 - Format.md`, §12): a la dreta de l'editor (Visualitza → Panell de metadades, F9; s'amaga en mode concentració). Mostra el capítol obert (estat amb la llista del projecte, POV i lloc amb compleció a partir de les fitxes, data, personatges, sinopsi, objectiu amb el progrés, tancat) i l'escena on és el cursor, amb el que hereta del capítol en gris. Un camp s'aplica en sortir-ne o amb Retorn, com una edició del text que es pot desfer, i es desa tot seguit. Amb el capítol tancat, els camps no es poden canviar fins que es dona permís. Mesurat amb el llibre en un sol fitxer: seguir el cursor costa 0,3 ms, i escriure no canvia (1,6–2,5 ms per tecla). |
| 2026-11-20 | **Laterals plegables** (P8): Visualitza → *Arbre del projecte* (F8) i *Panell de metadades* (F9) amaguen o mostren cada lateral per separat. Arrossegar el divisor fins a plegar-ne un és el mateix que amagar-lo. Es recorda què es veu i l'amplada de cada part (`[finestra]` de `noto.ini`). El mode concentració els amaga tots dos i, en sortir-ne, torna als que es veien. |
| 2026-11-20 | **Navegar per l'arbre amb el teclat** (P9): amb ↑ ↓ (i Re Pàg, Av Pàg, Inici, Fi, ← →) s'obre el capítol, l'escena o la fitxa seleccionats quan la tecla s'atura (120 ms), i el focus es queda a l'arbre. Retorn hi entra a escriure; Esc, des de l'arbre o del panell de metadades, torna a l'editor; Ctrl+1 porta el focus a l'arbre (i el mostra si era amagat). |
| 2026-11-20 | **Temes** (`noto/ui/temes.py`): Visualitza → Tema, o Preferències → Aparença, amb vista prèvia. *Del sistema* (els colors de l'escriptori), *Clar* i *Fosc*, genèrics i iguals a Linux i a Windows (estil Fusion amb una paleta pròpia). L'editor i el ressaltat treuen tots els colors de la paleta, així que un tema és només una taula de colors per rol: és la base per als temes propis, que vindran més endavant. |
| 2026-11-20 | **Outliner** (etapa 3, P7, `noto/ui/outliner.py`): Visualitza → Outliner (Ctrl+Maj+L) ocupa el lloc de l'editor. Un capítol per fila i, a sota, les seves escenes; columnes de títol, estat, POV, lloc, data, personatges, sinopsi, paraules, objectiu (amb el percentatge) i tancat. Les escenes mostren en gris i cursiva el que hereten del capítol. Filtres per text, estat i POV (amb l'herència; un capítol es veu si en passa alguna escena), ordenació per qualsevol columna (tercer clic o el botó, l'ordre del manuscrit) i un resum dels capítols, escenes i paraules que es veuen. Cada cel·la s'edita al lloc (doble clic, F2 o començant a escriure): al capítol obert, el canvi passa per l'editor i es pot desfer; als altres, s'escriu al fitxer amb les mateixes regles (`metadades.aplica`). Retorn obre la fila a l'editor; Esc hi torna. Les accions del menú Projecte actuen sobre la fila seleccionada, i un clic a l'arbre hi selecciona la fila. Amb el llibre gran (57 capítols, 310 files), mostrar-lo costa 32 ms. |
| 2026-11-20 | **Menús per seccions** (P9): cada menú es divideix en seccions amb títol (`QMenu.addSection`; alguns estils només hi pinten una línia). *Fitxer*: Projectes, Document, Sincronització i Surt. *Edita*: Cerca, Escriptura (tipografia, corrector, permís per al capítol tancat) i Preferències. *Projecte*: Crea i Capítol o fitxa seleccionats. *Visualitza*: Vista (outliner, concentració), Panells, Escriptura (màquina d'escriure, enfocament) i Lletra i colors (mida, tema). Un menú nou, *Ves*: la paleta d'ordres, Ves a un document i Ves a l'arbre. Els identificadors de les accions no canvien, i per tant les dreceres desades se'n mantenen. Cap menú no repeteix la tecla subratllada. |
| 2026-11-20 | **Projectes** (pregunta oberta 3): Fitxer → *Nou projecte…* (també `noto nou <carpeta> <títol>`), *Projectes…* (Ctrl+Maj+O: preferits i recents, amb filtre; es mostra en arrencar si no hi ha cap projecte per obrir), *Projectes recents*, *Projectes preferits* i *Projecte preferit* per marcar l'obert. Els preferits i els recents també surten a la paleta d'ordres. Les llistes són a `noto.ini`, no dins dels projectes (P1). |
| 2026-11-20 | **Dreceres configurables** (P9): cada acció té un identificador estable i Preferències té una pestanya Dreceres. Al fitxer INI només hi van les que canvia l'usuari (`[dreceres]`, format portable de Qt, separades per «; »; buit vol dir cap). El diàleg no accepta dues accions amb la mateixa drecera. |
| 2026-11-21 | **Arbre del projecte**: els grups surten sempre en aquest ordre, *Manuscrit, Personatges, Llocs, Notes, Recerca*, i després els altres en ordre natural. A la interfície el nom porta la primera lletra en majúscula; la carpeta no canvia (P5). Recerca es veu de moment com els altres, però tindrà una vista pròpia lligada a Obsidian (pregunta oberta 5). |
| 2026-11-21 | **Plantilles de fàbrica** (`noto/dades/plantilles/`): Personatges, Llocs i Notes es creen a partir d'una plantilla (`personatge.md`, `lloc.md`, `nota.md`, amb seccions i `alies`/`etiquetes`). Si el projecte en té una a `plantilles/`, mana la del projecte. Projecte → *Edita la plantilla* (o el menú contextual del grup a l'arbre) l'obre a l'editor; si el projecte no en tenia, primer s'hi copia la de Noto, i a partir d'aquí és la que fan servir Noto i Fàbula. Crear una fitxa no escriu cap plantilla al projecte (P3). |
| 2026-11-21 | **Barra d'eines** sota el menú (Visualitza → Panells → Barra d'eines; s'amaga en mode concentració). Botons d'icona, amb un consell emergent que diu què és, la drecera actual i què fa. Són les mateixes accions del menú. Els dos laterals tenen el botó a cada extrem, al costat del panell que obren, i es veuen premuts quan el panell és visible. Entremig, els botons s'agrupen per temes, com les seccions dels menús, i cada grup va en un marc propi (fons i vora del tema): *Crea* (Capítol nou, Fitxa nova), *Troba* (Cerca, Paleta), *Vista* (Outliner, Concentració) i *Escriptura* (Màquina d'escriure, Enfocament). Les icones i els marcs es pinten amb la paleta de l'aplicació, també en arrencar i quan el sistema canvia de clar a fosc. Criteri: crear, trobar i canviar la vista, que és el que es fa sovint i no sempre es recorda la drecera; el que ja és automàtic (desar) no hi va. Les icones són pròpies (`noto/dades/icones/`, SVG amb `currentColor`) i es pinten amb el color del tema, perquè siguin iguals a GNOME, KDE i Windows. Es pot canviar a `noto.ini` (`[barra] accions`: identificadors, `\|` per separar i `>` per empènyer cap a la dreta; `[barra] estil`: `icones`, `icones_i_text` o `text`); encara no hi ha cap diàleg per personalitzar-la. |
| 2026-11-21 | **Panell de metadades més usable**: l'etiqueta va a sobre de cada camp, perquè el camp tingui tota l'amplada del panell; si encara no hi cap, el panell es desplaça en lloc de tallar-lo. POV i Lloc són desplegables amb els títols de les fitxes de Personatges i de Llocs (també s'hi pot escriure, i es completa pels àlies). Personatges té un botó per marcar-los de la llista; a una escena, es parteix dels que hereta del capítol. |
| 2026-11-21 | **Compilació** (etapa 4, `noto/nucli/compilacio.py`, `01 - Format.md`, §13): Fitxer → *Compila el manuscrit…* (Ctrl+Maj+X) i `noto compila`. Segueix l'annex A: capítols en ordre, sense YAML, metadades, comentaris ni notes, amb els enllaços en text i la revisió acceptada; avisa dels `TODO`, dels `[?]` i dels adjunts trets. Fa Markdown, i amb pandoc (si hi és) Word, OpenDocument, EPUB, HTML i PDF. Les escenes es poden separar amb una ratlla (per defecte), amb el seu títol o amb res. Resol la conseqüència de §4 bis: cada capítol es llegeix com a «una línia, un paràgraf» o com a Markdown estricte, automàticament o com es triï. Les opcions es recorden a `[compilacio]` de `noto.ini`. Amb el llibre gran (160.000 paraules): compilar, 0,12 s; el `.docx`, 1,2 s. Encara no es pot triar quins capítols hi entren. |
| 2026-11-21 | **Menú Marques** (`noto/nucli/anotacions.py`, `01 - Format.md`, §14): entre Edita i Projecte, i també al menú contextual de l'editor. Secció *Revisió* (CriticMarkup): afegeix text, treu text, substitueix, comentari i ressalta. Secció *Per a mi*: nota per a mi (`%% %%`), `TODO` i dubte (`[?]`). Emboliquen la selecció o, sense selecció, deixen el cursor a dins; un sol pas de desfer. No es posen si la selecció passa d'un paràgraf a un altre, ni a la capçalera o al codi. Els `TODO` i els `[?]` es ressalten a l'editor. Dreceres Ctrl+Maj+A, B, R, C, H, K, T i D, configurables. |
| 2026-11-21 | **Menú Ajuda i desat automàtic activable** (P4, P9). Menú *Ajuda*, l'últim de la barra: *Ajuda d'ús…* (F1; `noto/dades/ajuda.md`, amb la taula de dreceres principals feta amb les dreceres actuals, també les canviades, i el format: escenes `###`, enllaços `[[ ]]`, `%% %%`, `TODO`, `[?]` i les marques CriticMarkup), *Quant a Noto…* (versió del paquet, descripció, llicència —encara per decidir, §3— i el repositori) i *Quant a Qt…*. A *Preferències → Desat*, el desat automàtic es pot apagar (`[desat] autodesat`; l'interval queda desactivat). Apagat, només es desa amb Ctrl+S; en canviar de document, obrir un altre projecte, obrir l'outliner, abans d'una operació de gestió i en sortir, es pregunta *Desa / No desis / Cancel·la*, i *No desis* torna a la versió del disc i guarda el text a `.versions/` (P4). La còpia de recuperació continua igual. Un canvi fet des del panell de metadades o de l'outliner és una ordre explícita i es continua desant tot seguit. |
| 2026-11-21 | **Temes de Phileas** (`noto/ui/temes.py`): quatre temes més, presos de Phileas: *Fosc Phileas* (colors suaus sobre el negre blavós `#171421` del terminal on es fa servir Phileas, no el `#1d1f21` de la seva paleta de consola; selecció blau pissarra, enllaços blau cel; diferent del *Fosc* genèric, que es manté), *Sèpia* (tinta marró sobre paper crema), *Fòsfor* (verd sobre negre, amb la selecció en vídeo invers) i *WordPerfect* (la paleta CGA del 5.1 per a DOS: text gris sobre blau, menús i panells grisos amb text negre, selecció blanca sobre negre). Els colors surten de les paletes de Phileas. El tema *Terminal* de Phileas és el *Del sistema*; el *Clar* i el *Fosc* de Noto es queden com eren. Un tema amb el fons del text fosc demana la barra de títol fosca. Les icones de la barra d'eines es pinten amb el color del text, que és el del fons del marc, i amb el dels botons quan el botó està premut. |
| 2026-11-21 | **Panell de consulta** (P7, `noto/ui/consulta.py`), en lloc de dues finestres d'edició, que trencarien «un sol document obert». Un segon editor, només de lectura, al costat de l'editor o a sota (Visualitza → *Panell de consulta* i *Panell de consulta a sota*); el mode concentració l'amaga. S'hi pot posar qualsevol capítol, escena o fitxa, també el que s'edita: *Ves → Consulta un document…* (Ctrl+Maj+J, la paleta de documents) i *Consulta al panell* al menú contextual de l'arbre. Mostra el fitxer tal com és al disc i el vigila: es refresca quan canvia (també en desar el que s'edita) i conserva la posició. Ctrl+2 hi porta el focus i Esc torna a l'editor. Fa servir la lletra, la columna i el tema de l'editor, sense corrector ni tipografia. No es recorda d'una sessió a l'altra. Queden per més endavant: citar-ne la selecció a l'editor en un sol pas de desfer i cercar-hi. |
| 2026-11-22 | **Outliner: menú del botó dret, suggeriments i focus** (`noto/ui/outliner.py`). El botó dret sobre una fila (capítol o escena) obre un menú: *Estat* (la llista del projecte, amb l'actual marcat; una escena pot tornar a fer servir el del capítol), *Edita el POV / el lloc / la data / els personatges / la sinopsi / l'objectiu…* (obre l'editor de la cel·la), *Tanca el capítol* o *Obre el capítol* (amb confirmació), *Obre a l'editor*, *Consulta al panell* i les accions del menú Projecte (canviar el títol, moure, retirar). Tot passa pel mateix camí que l'edició al lloc: al capítol obert, per l'editor (es desfà); als altres, al fitxer. Amb el capítol tancat, els camps no es poden editar fins que s'obre. En escriure el POV i el lloc se suggereixen les fitxes de personatges i de llocs (títols i àlies), com al panell de metadades; als personatges, el nom que s'escriu després de l'última coma. **Error corregit**: després d'editar una cel·la, el focus se n'anava al panell de metadades i F2 o escriure ja no editaven res; ara torna a la mateixa cel·la. La selecció de diverses files per canviar-ne l'estat alhora queda per més endavant. |
| 2026-11-22 | **Salt a una escena** (arbre, outliner, panell de consulta): la vista es desplaçava pel número de paràgraf, però la barra compta línies de pantalla; amb paràgrafs llargs (el llibre gran) l'escena quedava fora de la vista. Ara la línia de l'escena queda a dalt (`Editor.mostra_cursor_a_dalt`). |
| 2026-11-22 | **Instantànies com les de Fàbula** (P4, P6, `noto/nucli/versions.py`, `01 - Format.md`, §8 i §9), contrastat amb el codi de Fàbula (`fabula/project.c`). Noto ja feia servir el nom de Fàbula; ara també en segueix les regles: cap d'idèntica a la darrera, el segon següent en lloc de `-2` (que Fàbula no llegeix), com a molt 20 per fitxer (les més antigues, a la paperera com a `versio-…`) i, en recuperar-ne una, abans una instantània de l'estat d'ara i l'`id:` d'ara. Fitxer → *Desa una instantània* (Ctrl+Alt+S) i *Versions anteriors…* (Ctrl+Alt+V): la llista amb la data, les paraules i la diferència amb el document d'ara, el text de cada una i *Recupera aquesta versió*, que passa per l'editor (es desfà amb Ctrl+Z) i al capítol tancat demana permís. Dues correccions de compatibilitat que han sortit en llegir-ne el codi: la **paperera** és plana (`.paperera/<data>-<nom>`, i `-1-`, `-2-`… si es repeteix), no per grups; i l'**`id:` nou** comença per una lletra `a`–`f`, perquè Fàbula canvia els que no ho fan (Noto en feia que podien començar per una xifra, més o menys cinc de cada vuit). |
| 2026-11-22 | **Estadístiques** (P5, `noto/nucli/estadistiques.py`, `01 - Format.md`, §18): *Projecte → Estadístiques…*, un diàleg amb dues pestanyes. *Diari*: avui, els darrers 7 i 30 dies, la ratxa, la mitjana per dia escrit i el millor dia; un gràfic de barres de les paraules de cada dia (30 o 90 dies, un any o des del primer dia; els dies sense línia valen 0, i els negatius es veuen per sota de l'eix) i la taula dels dies del diari. *Manuscrit*: capítols i paraules per estat, en l'ordre de la llista del projecte, i cada capítol amb les paraules i el progrés cap al seu objectiu. Abans d'obrir-lo s'apunta el dia d'avui. Només llegeix. El gràfic es pinta amb la paleta (sense QtCharts, que PySide6-Essentials no porta). Triat amb l'usuari: les paraules per dia i les paraules per capítol i per estat; el calendari de l'any i el ritme cap a la data límit, no de moment. |
| 2026-11-22 | **Llista de marques** (P7, `noto/nucli/revisio.py`, `01 - Format.md`, §17): *Marques → Llista de marques…* (Ctrl+Alt+M) ocupa el lloc de l'arbre, com la cerca, amb les marques de tot el manuscrit (o del capítol obert) agrupades per capítol i un filtre per tipus (revisió, comentaris i ressalts, per a mi). Moure-s'hi obre cada marca a l'editor sense treure el focus de la llista. *Accepta* (o *Tanca*, si no és una revisió) i *Rebutja* resolen la seleccionada i passen a la següent; *Totes…* accepta o rebutja totes les revisions del capítol, amb confirmació. A l'editor: *Marca següent / anterior* (Ctrl+Alt+N / P), *Accepta o tanca la marca* (Ctrl+Alt+A) i *Rebutja el canvi* (Ctrl+Alt+R), sobre la marca on és el cursor. Tot passa per l'editor i es desfà amb Ctrl+Z; el capítol tancat demana permís. Amb el llibre gran (440 marques), obrir la llista costa 66 ms i refer-la, 5 ms (cada capítol es recorda mentre no canvia); si es veu, es refà quan s'atura d'escriure. |
| 2026-11-22 | **Cerca a tot el projecte, a memòria i no amb FTS5** (P7, `noto/nucli/cerca_projecte.py`, `01 - Format.md`, §16). El model del projecte ja té tot el text a memòria: cercar-hi tot el llibre gran (160.000 paraules, 64 fitxers) triga 18 ms, i 2 ms quan el text no ha canviat. Així els resultats són exactes (les mateixes regles que la cerca al document), inclouen el que no s'ha desat i no hi ha cap índex per mantenir al dia. L'índex FTS5 a `.noto/` (§3) es reserva per al vault d'Obsidian de la vista de Recerca, que no és a memòria. A la interfície, Edita → *Cerca a tot el projecte…* (Ctrl+Maj+I; Ctrl+Maj+F ja era *Ves a la nota*) ocupa el lloc de l'arbre al lateral esquerre, amb els resultats agrupats per document; moure-s'hi amb les fletxes obre cada lloc sense treure el focus de la llista, i la barra de cerca de l'editor es queda amb la mateixa consulta perquè F3 hi continuï. També `noto cerca`. Amb el llibre gran, mostrar 852 resultats costa 28 ms. Encara no es pot substituir a tot el projecte. |
| 2026-11-22 | **Tancar el projecte i desar-lo com** (`noto/nucli/gestio.py`, `01 - Format.md`, §11). *Fitxer → Tanca el projecte* (Ctrl+Maj+W) desa (o pregunta, sense el desat automàtic) i deixa la finestra buida, sense res que s'hi pugui escriure; en tornar a obrir Noto surt la llista de projectes. *Fitxer → Desa el projecte com…* (Ctrl+Maj+S) copia tot el projecte, també `.versions/`, `.paperera/` i `.fabula/`, a una carpeta nova amb el títol que es dona, i continua a la còpia, al mateix document i lloc. De la còpia només canvia el `titol:` de `projecte.md` (amb instantània, P4); l'original no es toca. Els `id:` es conserven: són dos projectes diferents. |
| 2026-11-22 | **Plegar** (P7, P8). *Visualitza → Plega-ho tot / Desplega-ho tot* (i el menú del botó dret) actuen sobre l'outliner, si es veu, o sobre l'arbre. *Visualitza → Plega la capçalera YAML* (Ctrl+Maj+Y, també a Preferències → Editor) deixa veure només el primer `---` i, al costat, les claus. És una excepció acceptada a «el text de la pantalla és exactament el del fitxer»: el text no canvia, només s'amaga, i es desplega sol mentre el cursor hi és (una cerca, un clic a les claus, un canvi des del panell), per no escriure mai a cegues. |
| 2026-11-22 | **Tornar on s'havia deixat** (P8, `noto/ui/posicions.py`). Noto recorda el darrer document de cada projecte i la posició del cursor a cada fitxer, i hi torna en obrir-los. És de l'usuari i no del projecte (com els recents): va a `posicions.json` de la carpeta de dades, no es sincronitza i Fàbula no el veu (P3). Com a molt 50 projectes i 500 fitxers per projecte. |
| 2026-11-22 | **Tema WordPerfect més llegible**. El text passa de `#aaaaaa` a `#c8c8c8`, i l'editor té colors propis per al tema (`temes.EDITOR`): títols i negreta en blanc brillant, cursiva groga, escenes, claus YAML i etiquetes en cian, i revisió amb els colors vius de la CGA. Les fletxes de plegar dels arbres es pinten amb el color del text de la vista (`temes.EstilTema`), no amb el de la finestra, que a WordPerfect és negre sobre blau. |
| 2026-11-23 | **Llicència GPL-3.0-or-later** (§3). Noto és programari lliure: es pot fer servir, estudiar, canviar i redistribuir, i qui en distribueixi una versió canviada l'ha de distribuir amb la mateixa llicència i el codi. El text és a `LICENSE` i va dins de cada paquet; ho diuen `pyproject.toml`, les metadades AppStream i *Quant a Noto*. És compatible amb el que porten els paquets o hi pot anar: PySide6 i Qt (LGPL-3.0), pandoc (GPL-2.0-or-later) i Hunspell i els diccionaris de català i castellà (GPL, LGPL o MPL), que així ja es poden empaquetar. |
| 2026-11-23 | **Identificador `io.github.asolans.Noto`, regles contrastades amb Fàbula i la Recerca a la 0.5**. L'identificador (abans `cat.noto.Noto`, provisional) és el del compte de GitHub, que Flathub accepta sense un domini propi; el fan servir el Flatpak, el `.desktop`, AppStream i Wayland. Les regles provisionals de `01 - Format.md` s'han contrastat amb el codi de Fàbula: totes són compatibles, i les diferències (Fàbula reanomena el fitxer en canviar el títol, escriu `tancat: no`, només afegeix capítols al final, té altres plantilles de fàbrica) s'expliquen a cada regla. La vista de Recerca (pregunta oberta 5) va a la 0.5, que serà la primera beta; la 0.4 continua sent alfa, la primera per a Linux i Windows. |
| 2026-11-23 | **Tema Fosc pur** (`noto/ui/temes.py`): el fons del text en negre pur (`#000000`) i la finestra gairebé negra (`#0a0a0a`), perquè els panells es distingeixin de l'editor. El text, la selecció, els enllaços i l'accent són els del *Fosc Phileas*; els grisos dels marcs i dels botons, neutres, sense el to blavós. |
| 2026-11-23 | **Text centrat a la finestra** (Visualitza → Escriptura, Ctrl+Alt+C; preferència `editor/centra_finestra`, apagada per defecte). Amb els laterals oberts, la columna de text es centrava a l'editor i quedava desplaçada respecte del mig de la pantalla. Amb l'opció, els marges deixen de ser iguals i la columna es queda al mig de la finestra; si la finestra és maximitzada o a pantalla completa, és el mig del monitor. Es pren la finestra i no el monitor perquè a Wayland una aplicació no sap on és la seva finestra. Si el mig de la finestra queda massa a prop d'una vora de l'editor (menys de 30 caràcters de columna), es torna a centrar a l'editor. L'amplada de la columna continua sent la de *Amplada de la columna de text*: si no hi cap, s'estreny. |
| 2026-11-25 | **Recerca: un vault d'Obsidian, no la carpeta `recerca/`** (pregunta oberta 5, P6, P7, `01 - Format.md`, §19). Cada projecte pot tenir un vault de recerca, una carpeta de qualsevol lloc de l'ordinador que tria l'usuari. L'associació és de l'usuari i no del projecte (`vaults.json`, a la carpeta de dades de Noto, com `posicions.json`), perquè el camí és diferent a cada màquina i a cada sistema, i no toca res que llegeixi Fàbula (P3). Amb un vault, el grup Recerca de l'arbre mostra les carpetes del vault i els fitxers de formats coneguts: els `.md` s'obren a Noto i els PDF, els documents d'office i les imatges, amb el programa del sistema; la resta no es mostren. Sense vault, el grup continua mostrant la carpeta `recerca/` del projecte, i amb vault les fitxes de `recerca/` es continuen resolent com fins ara. Un `[[X]]` d'un capítol o d'una fitxa es busca primer al projecte i, si no hi és, al vault. Dins del vault, els enllaços es resolen com ho fa Obsidian (pel camí i pel nom del fitxer). Per arribar a un vault de fora de la carpeta personal, el Flatpak passa de `--filesystem=home` a `--filesystem=host`. Per fases: 1) triar el vault, l'arbre i obrir els fitxers que no són `.md` (els `.md`, de moment, al panell de consulta); 2) les notes del vault a l'editor; 3) seguir els enllaços, amb enrere i endavant; 4) seccions, blocs i crear la nota que falta; 5) més endavant, l'índex FTS5, autocompletar i retroenllaços. |
| 2026-11-25 | **Recerca, fase 2: les notes del vault a l'editor** (`01 - Format.md`, §19). Una nota del vault s'obre a l'editor com un capítol, amb el desat, els conflictes, la recuperació i la posició del cursor de sempre. El títol és el nom del fitxer, com a Obsidian. No compta al manuscrit ni surt a la cerca del projecte. Les instantànies (P4) van al `.versions/` del vault i no al del projecte: són d'aquell fitxer, i el vault ha de continuar sent autosuficient si s'obre sense el projecte (P1). Obsidian no mostra les carpetes que comencen per punt. |
| 2026-11-25 | **Recerca, fase 3: seguir els enllaços, i el vault al panell de consulta** (`01 - Format.md`, §19; pregunta de la secció 6 sobre els salts d'enllaç). Ctrl+clic o Alt+Retorn obren on porta un `[[…]]`; Ctrl+Maj+clic, al panell de consulta. Des del projecte es busca primer al projecte i després al vault; des del vault, al revés, i dins del vault com a Obsidian (camí relatiu, camí des de l'arrel, nom del fitxer). *Ves → Enrere / Endavant* (Alt+← / Alt+→) recorden tots els canvis de document, no només els enllaços, com un navegador. Com que la recerca s'ha de poder llegir al costat del capítol (P7), les notes del vault també s'obren al panell de consulta des del menú contextual de l'arbre i des de *Consulta un document…*. |
| 2026-11-25 | **L'arbre segueix el document obert i un clic hi deixa el focus** (P9, amplia la decisió del 2026-11-20 sobre navegar per l'arbre amb el teclat). Quan s'obre un document per un enllaç, per l'historial o per la paleta, l'arbre el selecciona; si és una nota del vault, se'n despleguen les carpetes. Un clic a l'arbre obre el document però el focus es queda a l'arbre, perquè ↑ ↓ continuïn des d'allà, com després de navegar amb les fletxes; el doble clic o Retorn hi entren a escriure. La barra espaiadora obre o tanca el node seleccionat, sense obrir cap document. |
| 2026-11-25 | **Recerca, fase 4: seccions, blocs i la nota que falta** (`01 - Format.md`, §19). `[[nota#secció]]`, `[[nota#^bloc]]` i `[[#secció]]` porten al lloc, també al panell de consulta. Un enllaç que no porta enlloc ofereix crear la nota: al vault, on la crearia Obsidian segons el seu `.obsidian/app.json` (que només es llegeix, P6), perquè la nota quedi on l'espera qui fa servir el vault; sense vault, una fitxa del projecte. |
| 2026-11-25 | **Crear i retirar al vault des de l'arbre** (`01 - Format.md`, §19). *Nota nova…* (i Ctrl+Maj+N dins del vault) crea una nota a la carpeta seleccionada; *Retira a la paperera…* (i Supr) mou un fitxer o una carpeta on ho faria Obsidian (`trashOption`): la paperera del sistema o `.trash/`. Mai s'esborra del tot, encara que Obsidian ho tingui així (P4). |
| 2026-11-25 | **Cerca al vault, a memòria i no amb FTS5** (canvia la tria de la secció 3; `01 - Format.md`, §19). El panell de *Cerca a tot el projecte* té l'àmbit *Al vault de recerca*, amb les mateixes regles que la del projecte (sense accents ni majúscules, també dins de paraula, tipografia unificada) i amb el text de l'editor per a la nota oberta. Cada nota es llegeix la primera vegada i després només si li canvia la mida o la data. Mesurat amb vaults sintètics: 1.000 notes (4,7 MB), 0,13 s la primera cerca i 0,03–0,05 s les següents; 5.000 notes (23 MB), 0,6 s i 0,1–0,45 s. Amb FTS5 les regles serien unes altres (paraules senceres o el principi), caldria un índex fora del vault (dins, una eina de sincronització se l'enduria) i mantenir-lo al dia. Decidit amb l'usuari. |
| 2026-11-25 | **Botons Enrere i Endavant a la barra** (`<` i `>`, com a Obsidian), després del lateral esquerre i en un grup propi (*Navega*). Són les accions `enrere` i `endavant` de l'historial; mantenir-los premuts o el botó dret mostren els passos anteriors (o següents) per saltar-hi d'un cop. Qui tingui la barra canviada a `noto.ini` (`[barra]`) els ha d'afegir a mà. |
| 2026-11-26 | **Màquina d'escriure amb els modes de Phileas** (P8; Phileas, `SEGUIMENT.md`, F6c). Amb la màquina d'escriure activa (Ctrl+Maj+M), dos desplaçaments: *salt* (per defecte) i *línia fixa*. Salt: s'escriu baixant i, quan el cursor passa el 80 % de l'alçada (o surt per dalt), el text puja d'un cop i el cursor queda al mig; un document nou comença a dalt. Línia fixa: el cursor sempre al mig, com fins ara. Apagada és el *clàssic*. F10 (o un clic a la barra d'estat) passa per clàssic → salt → fixa → clàssic, com l'ordre `maquina-escriure` de Phileas, i la barra d'estat diu el mode (`salt`, `fixa` o `clàssic`). Preferència `editor/maquina_mode` (`salt` o `fixa`). Qui ja la tenia activa passa al salt, que és el que fa Phileas per defecte. Els percentatges no es poden canviar (a Phileas, sí: `maquina-escriure-limit` i `-ancoratge`). |
| 2026-11-26 | **Paràgrafs separats amb una línia buida, com Phileas** (canvia la decisió del 2026-11-20 sobre la separació visual; `01 - Format.md`, §4 bis i §5). Retorn escriu dos salts de línia i l'editor no mostra la línia buida (la separació), sinó l'espai entre paràgrafs; Retrocés i Supr hi passen per sobre i ajunten els paràgrafs. Els blocs units (llistes, cites, taules, codi, salt dur) van amb un sol salt, com a Phileas. Motiu: Phileas ajunta dues línies de text seguides en un sol paràgraf, de manera que un capítol escrit amb Noto i obert a Phileas hi perdia els paràgrafs en desar; Obsidian també els llegeix així. Els fitxers d'una línia per paràgraf es continuen veient igual i no es toquen sols (P3); Projecte → *Separa els paràgrafs amb una línia buida…* els converteix, amb instantània (P4), i deixa estar els que tallen els paràgrafs a mà. Les metadades d'escena s'accepten també després d'una línia buida, com les llegeix Fàbula. Cost: obrir el llibre gran en un sol fitxer (0,8 MB) passa de 0,21 a 0,25 s; escriure no canvia. |
| 2026-11-27 | **Panell de consulta: botons per posar-lo on es vulgui, i PDF i imatges a dins** (P7, P13; `01 - Format.md`, §19). Un botó a la barra (*Vista*) mostra i amaga el panell, i dos a la seva capçalera el porten on es vulgui: ⇄ a l'altre costat de l'editor (`consulta_costat`) i ⇅ a dalt o a baix (`consulta_dalt_baix`). Si el panell no és en aquella direcció, primer hi gira i es queda a la mateixa banda (l'esquerra és dalt i la dreta és baix); un segon clic el passa a l'altra banda. Es recorda amb `[finestra] consulta_a_sota`, que ja hi era, i `consulta_primer`. Els PDF i les imatges del vault s'obren al panell en lloc de fer-ho amb el programa del sistema, que es pot triar amb el botó de la capçalera, el menú contextual o la preferència *Recerca* (`recerca/visor_intern`). **Dependència nova: pypdfium2** (BSD-3/Apache-2.0, uns 9 MB), compatible amb la GPL, triada abans que QtPdf (és a PySide6-Addons, una roda molt més gran) i que PyMuPDF (AGPL). Sense pypdfium2 Noto funciona igual i els PDF s'obren fora. Els documents d'office (docx, odt…) continuen anant fora: no hi ha cap visor fidel i lleuger, i convertir-los amb pandoc perdria la maquetació. |
| 2026-11-27 | **Es treu el text centrat a la finestra** (desfà la decisió del 2026-11-23; Ctrl+Alt+C i `editor/centra_finestra` desapareixen). Es va fer perquè el text sortia a l'esquerra de tot, però el que es veia devia ser un Flatpak antic: el binari actual ja centra la columna a l'editor, i la diferència amb el mig de la finestra és petita (uns 37 px amb lletra de 27 pt i 80 caràcters). Una preferència menys i menys codi als marges de l'editor (P13). Si algú la tenia a `noto.ini`, s'ignora. |
| 2026-11-27 | **Idees** (P7, `01 - Format.md`, §20; el «calaix d'idees» que quedava fora de la beta). Mentre es llegeix o s'escriu, *Idea nova…* (Ctrl+Alt+I; menús Edita i Projecte, botó a la barra) o el menú del botó dret (amb text seleccionat o sense) obren una finestra emergent on s'escriu la idea; es desa com una fitxa a `idees/` i no s'obre, per no perdre el fil. La finestra ja porta d'on ve: el document (`font`, com a enllaç `[[…]]`), la secció, la pàgina del PDF, el text seleccionat (va al cos com a cita: P2, l'YAML és d'una línia) i el capítol, si es llegeix un capítol. Camps acordats amb l'usuari: `data`, `font`, `seccio` (on s'ha llegit, no on anirà), `pagina`, `capitol` (on es pot fer servir), `utilitzada` (`no`; només `si` vol dir que sí, com `tancat`) i `etiquetes`. La plantilla (`idea.md`) s'edita com les altres i hi mana: un camp que no hi és no s'hi afegeix. **Divergeix de Fàbula**, que no té aquesta eina; el fitxer, però, és una fitxa normal, i Fàbula el mostra com un grup més (per a un grup desconegut fa servir `nota.md` com a plantilla, cosa que només afecta les fitxes que s'hi creïn). Queda anotat a Fàbula (`BYOK/byok/12`, P3.8). Un projecte nou no porta `idees/` (com els de Fàbula): es crea amb la primera idea. |
| 2026-11-27 | **Moure al vault arrossegant a l'arbre, sense reescriure els enllaços** (fase bàsica; P9, P6, `01 - Format.md`, §19). Al grup Recerca, una nota, un altre fitxer o una carpeta es poden arrossegar a una altra carpeta del vault (o a l'arrel), i es mouen al disc amb el mateix nom; no es pot deixar a la mateixa carpeta, dins d'ella mateixa ni sobre un nom que ja hi és. Si la nota oberta (o una de dins de la carpeta) es mou, es desa abans i la segueixen la recuperació, la posició del cursor, l'historial, el que es vigila i el panell de consulta; les instantànies antigues es queden on eren. Els enllaços **no es reescriuen**: `[[nom]]` es continua resolent pel nom, però un `[[carpeta/nom]]`, un enllaç Markdown relatiu o un nom repetit poden canviar de destí. Abans de moure, Noto resol tots els enllaços del vault com ara i com quedarien i, si n'hi ha cap que canviaria, els mostra i pregunta. **Fase següent, proposada**: reescriure'ls com Obsidian quan el vault té `alwaysUpdateLinks` a `.obsidian/app.json` (que només es llegeix, P6), amb una instantània de cada nota tocada (P4) i en un sol pas que es pugui desfer. |
| 2026-11-27 | **Moure al vault reescriu els enllaços, com Obsidian** (segona fase de la decisió anterior; P4, P6, `01 - Format.md`, §19). Quan moure un fitxer o una carpeta faria que un enllaç d'una nota del vault portés a un altre lloc o enlloc, Noto el reescriu perquè continuï portant on portava: sense preguntar si el vault té `alwaysUpdateLinks` (com Obsidian) i, si no, preguntant-ho amb la llista d'enllaços i com quedarien (*Mou i actualitza*, *Mou sense actualitzar-los* o cancel·lar). El text nou segueix `newLinkFormat` (el més curt, relatiu o des de l'arrel) i es comprova que hi porta. Només es toquen els enllaços que canviarien: un `[[nom]]` que es continua trobant no es reescriu (P3). Abans de tocar cada nota, una instantània a `.versions/` del vault (P4); la nota oberta es canvia a l'editor en un sol pas de desfer. No hi ha un desfer de tota l'operació (moure i reescriure diverses notes): les instantànies hi fan de xarxa. Divergència petita: als enllaços Markdown, el «més curt» és el camí relatiu a la nota, perquè Noto no els busca pel nom. Els capítols i les fitxes del projecte que enllacen al vault amb camí no es miren. |
| 2026-11-28 | **Tornar on s'havia deixat, també a la recerca** (amplia la decisió del 2026-11-22; P7, P8, `noto/ui/posicions.py`). Si el darrer document on s'escrivia era una nota del vault, en tornar a obrir el projecte s'hi torna, amb el cursor on era (el projecte ho apunta a `darrer_vault`). El panell de consulta també es recorda: què hi havia (un capítol, una fitxa, una nota o un fitxer del vault), si es veia i on s'era (el primer paràgraf que es veia o, en un PDF o una imatge, la pàgina, el punt de la pàgina i el zoom). Cada PDF i cada imatge recorden la seva pàgina i el seu zoom, com els cursors de cada fitxer. El que ja no hi és, o no es pot mostrar al panell, no s'obre (tampoc amb el programa del sistema). Tot continua a `posicions.json`, de l'usuari i no del projecte (P3). |
| 2026-11-30 | **Portar una nota de la recerca al projecte: es copia, no s'enllaça** (P6, P7; `01 - Format.md`, §22). Botó dret sobre una nota del vault → *Porta al projecte…*, o arrossegar-la sobre un grup del projecte: es fa una fitxa (personatge, lloc, nota…) o un capítol nou amb la plantilla del grup i el text de la nota. La fitxa és del projecte i no depèn del vault: els enllaços `[[…]]` es tornen text pla i les imatges, una referència de text (`(imatge: foto.jpg)`), sense copiar el fitxer. Queda un rastre a la capçalera, `origen:` (el camí de la nota dins del vault, en text i no com a enllaç), que permet avisar si una nota ja s'ha portat i, en aquest cas, afegir-ne el text a la fitxa que ja hi és. També un fragment seleccionat (a l'editor o al panell de consulta), que fa una fitxa nova o s'afegeix al final d'una que ja hi és, sense obrir-la. **Fàbula**: no té aquesta funció i el resultat és una fitxa com les altres, però s'ha de valorar si Fàbula conserva i com tracta la clau `origen:` (P5) i si li cal la mateixa operació. |
| 2026-11-30 | **Tema Fosc més clar i tema Contrast alt** (`noto/ui/temes.py`). El Fosc passa a text `#eeeeee` sobre `#191919` (abans `#e3e3e3` sobre `#1f1f1f`; contrast de ≈ 12,8:1 a ≈ 15:1). El nou *Contrast alt* és blanc pur sobre negre pur (21:1), també als panells i als menús, amb el text atenuat i els marcs més clars que als altres foscos. Els temes de Phileas no canvien: copien els seus colors. |
| 2026-12-01 | **Vista de lectura al panell de consulta** (pregunta oberta 6, P7, P8; `01 - Format.md`, §24). L'editor no canvia: continua mostrant el text tal com és, amb els signes atenuats (P8). La lectura formatada és un mode del panell de consulta (botó a la capçalera del panell o Visualitza → *Panell de consulta en mode lectura*; Ctrl+Alt+L, *Llegeix el document al panell*, hi posa el que s'edita), perquè es pugui llegir al costat del que s'escriu sense obrir un segon document (P7). Un capítol es veu **com quedarà compilat** (§13): el mateix procés, amb les marques acceptades i sense notes per a mi. Una fitxa o una nota del vault passa per la mateixa neteja, però els enllaços es poden seguir. El Markdown el converteix **Qt** (`QTextDocument.setMarkdown`), que ja ve amb PySide6: cap dependència nova (P13), en lloc de `markdown-it-py`, que proposava la secció 3; el que Qt no fa (notes al peu) ho prepara el nucli (`noto/nucli/lectura.py`). Decidit amb l'usuari. |
| 2026-12-01 | **Paquet `.deb` per a Debian 13 i derivades** (P10; `02 - Empaquetament.md`, *Linux: paquet .deb*), a partir de la 0.12. Fa servir el **PySide6 i el Qt de Debian** (`Depends`, 6.8 o posterior), que reben les actualitzacions de seguretat del sistema, i porta dins només el codi de Noto i **pypdfium2**, que Debian no té (la mateixa roda que el Flatpak): per això és `amd64` i no `all`, i ocupa uns 4 MB (14 MB instal·lat). Es descarta embolicar la carpeta de PyInstaller (150 MB, amb el seu propi Qt). Conseqüència: **el codi ha de funcionar amb PySide6 6.8**, no només amb les rodes de PyPI: no es fa servir `QAction.menu()` (a la 6.8 invalida el submenú; `finestra.submenus`) ni API de Qt posterior sense alternativa (`beginFilterChange`, de la 6.10), i el CI passa les proves també en un contenidor Debian 13 amb el PySide6 del sistema. Només serveix on la distribució porti PySide6 ≥ 6.8; per a la resta hi ha el Flatpak i el `.tar.gz`. |
| 2026-12-02 | **Canvis externs: s'incorporen sense preguntar** (canvia la decisió del 2026-11-20; P3, P4). Quan el document obert canvia al disc (un altre programa, la sincronització), Noto el torna a carregar sol, conservant la posició del cursor, encara que l'editor tingui canvis sense desar: aquests canvis van a `.versions/` i la barra d'estat diu on són. També si el conflicte es troba en desar. Ja no hi ha el diàleg *Conserva els meus canvis* / *Carrega la del disc* / *Decideix-ho més tard*; només es pregunta si el fitxer ha desaparegut (*Torna'l a desar* o *Decideix-ho més tard*). |

---

## Annex A. Format de projecte Fàbula (el que s'ha de llegir i respectar)

Resum de referència. La compatibilitat es verifica contra projectes reals.

**Estructura**

```
nom-del-projecte/
  projecte.md          dades del projecte (YAML) i un cos lliure
  manuscrit/           un fitxer per capítol, ordenat pel prefix: 10-comencament.md, 20-el-pou.md
  personatges/         una fitxa per fitxer
  llocs/  recerca/  notes/   (altres grups de fitxes)
  plantilles/          opcional: capitol.md, personatge.md, lloc.md, recerca.md, nota.md ({{titol}}, {{data}})
  .versions/           instantànies, per grup
  .paperera/           el que es retira, amb data al nom (AAAAMMDD-HHMMSS-…)
  .fabula/             dades internes; només diari.csv és compartible
```

- Es llegeixen només els `.md`. S'ignoren els fitxers i les carpetes amb punt, els enllaços simbòlics, `plantilles/` i les subcarpetes dins dels grups.
- Ordre natural dels prefixos numèrics (`2-` abans de `10-`). En reordenar, es renumera en passos de 10.
- Noms de fitxer: *slug* ASCII del títol (`Anna Puig` → `anna-puig.md`). Mai no se sobreescriu un nom ocupat: s'afegeix `-2`, `-3`…

**`projecte.md`**

```yaml
---
titol: La casa del pou
autor: …
idioma: ca
objectiu: 80000
data-limit: 2027-06-30
estats: [esborrany, revisat, final]
---
```

**Capítol** (`manuscrit/NN-nom.md`)

```yaml
---
id: c3f09a1e
titol: El pou
estat: revisat
pov: Anna
lloc: Mas Roig
data: 1936-07-18
personatges: [Anna, Neus]
sinopsi: L'Anna arriba al mas i troba el pou tapat.
objectiu: 4000
tancat: si
---
```

- El títol és `titol`; si no n'hi ha, el primer `#`/`##`; si no, el nom del fitxer.
- Un estat que no és a la llista de `projecte.md` es mostra tal com és.
- **Escenes**: cada secció `###` és una escena. Les metadades d'una escena van en un comentari d'**una sola línia just sota el títol**, amb camps separats per `;`:

  ```markdown
  ### L'arribada
  <!-- pov: Neus; lloc: El pou; data: 1936-07-19; estat: esborrany -->
  ```

  Camps: `pov`, `lloc`, `data` (`AAAA`, `AAAA-MM` o `AAAA-MM-DD`), `personatges`, `sinopsi`, `estat`. Una escena hereta del capítol el que no diu. Un comentari que no és `clau: valor` es respecta i no es pren per metadades.

**Fitxa** (`personatges/`, `llocs/`, `recerca/`, `notes/`): YAML amb `id`, `tipus`, `alies` (llista) i `etiquetes`, i un cos lliure.

**Text**

- Enllaços `[[Nom]]`, `[[Nom|text]]`, `[[Nom#Secció]]`, resolts pel títol, pel nom del fitxer o per un àlies, sense distingir majúscules ni accents. No compten dins del codi, de l'YAML ni del comentari de metadades.
- Notes de treball `%%així%%`.
- Marques de revisió CriticMarkup, que comencen i acaben dins del mateix paràgraf: `{++afegit++}`, `{--tret--}`, `{~~vell~>nou~~}`, `{>>comentari<<}`, `{==ressaltat==}`.
- El recompte de paraules d'un capítol és només la prosa: sense la capçalera YAML, sense els títols i sense els comentaris de metadades. El del capítol és la suma de les seves escenes.

**Diari** (`.fabula/diari.csv`): `AAAA-MM-DD,inici,final`, una línia per dia amb feina.

**Compilació** (referència del que s'espera en exportar): capítols en ordre, sense YAML, sense metadades, sense `%%notes%%`, enllaços convertits en text i marques de revisió acceptades (els comentaris i els ressalts desapareixen). Els `TODO` i els `[?]` es conserven i s'avisa de quants n'hi ha.

**Sincronització**: Fàbula sincronitza els seus projectes comparant cada fitxer amb una base desada a `.fabula/` i reconeix els capítols per l'`id:`. Els canvis que faci aquesta aplicació en un projecte són, per a Fàbula, canvis fets en un dels costats, i es tracten bé **si l'`id:` es conserva i `.fabula/` no es toca** (P5).
