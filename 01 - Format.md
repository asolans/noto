# 01 · Format (2026-11-20)

Aquest document concreta l'annex A dels principis fins al nivell que cal per programar-lo i provar-lo. Cada regla té una prova a `proves/` i un exemple al projecte de prova `proves/dades/fabula-lorem/`.

Les regles marcades amb **(provisional)** no surten de l'annex: són decisions de Noto que s'han de contrastar amb Fàbula. Si Fàbula fa una altra cosa, es canvia aquest document primer i el codi després (P5). El 2026-11-23 es van contrastar totes amb el codi de Fàbula (Phileas, `fabula/`): ara no n'hi ha cap, i on Fàbula fa una altra cosa compatible s'explica a la mateixa regla.

## 1. Fitxer

- Es llegeix en bytes i es descodifica en UTF-8. Si hi ha BOM, es recorda i es torna a escriure (no es treu ni s'afegeix).
- El salt de línia és el primer que apareix al fitxer (`\r\n` o `\n`). Les línies noves que escriu Noto en fan servir el mateix. En un fitxer nou, `\n`.
- **Ida i tornada**: llegir un fitxer i tornar-lo a escriure sense canvis dona els mateixos bytes. Ho comprova `noto comprova <carpeta>`.
- Desat atòmic: fitxer temporal a la mateixa carpeta, `fsync`, `os.replace`, permisos de l'original.
- Abans de desar, es compara la mida, la data i el contingut del disc amb el que es va llegir. Si no coincideixen, el desat s'atura amb un error de conflicte i no s'escriu res.

## 2. Capçalera YAML

**Delimitació**. Hi ha capçalera si la primera línia (després de l'eventual BOM) és exactament `---`. S'acaba a la línia següent que sigui exactament `---` o `...`. Si no es tanca, no hi ha capçalera i tot és cos.

**Què s'interpreta**. Només les línies que comencen a la columna 0:

| Forma | Valor |
|---|---|
| `clau: valor` | text |
| `clau: "valor"` o `clau: 'valor'` | text, sense les cometes |
| `clau: [a, b]` | llista de textos |
| `clau:` seguit de línies `- a` (sagnades o no) | llista de textos |
| `clau:` sense res després | text buit |
| `# …` | comentari: es conserva, no és cap clau |
| `valor   # comentari` | el comentari no forma part del valor |

**Què no s'interpreta**. Una clau seguida de línies sagnades que no són `- …` (estructura niada) o amb `|`, `>`: es marca com a *no interpretada*, es pot llegir el text en brut, i Noto no la canvia mai.

Els valors són sempre text o llistes de text. La conversió (nombres, dates, `si`/`no`) la fa el model, no el lector. Quan el model espera una llista i troba un text (`personatges: Anna, Neus`), el separa per comes. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula escriu `personatges` com a text separat per comes i llegeix tant les llistes com el text.

Dins d'una llista en línia, una cometa només obre un text entre cometes si és al principi de l'element: `[l'Anna, Neus]` són dos elements.

**Escriure una clau** (P3):

- Si la clau ja hi és, es reescriuen només les seves línies. Una llista en línia continua en línia; una llista en bloc continua en bloc, amb el mateix sagnat. El comentari al final de la línia es conserva.
- Si no hi és, s'afegeix al final de la capçalera.
- Si el fitxer no té capçalera, se'n crea una al principi.
- El text va entre cometes dobles només si cal (comença o acaba amb espais, conté `: ` o ` #`, comença amb un caràcter especial de YAML o està buit).
- Treure una clau esborra les seves línies i res més.

## 3. Projecte

- Un projecte Fàbula és una carpeta amb `projecte.md`.
- `manuscrit/` conté els capítols. Qualsevol altra carpeta de primer nivell que no tingui punt i no sigui `plantilles/` és un **grup de fitxes** (`personatges/`, `llocs/`, `recerca/`, `notes/` o d'altres).
- Dins de cada grup es llegeixen només els fitxers `.md` del primer nivell. S'ignoren els fitxers i carpetes amb punt, els enllaços simbòlics i les subcarpetes.
- Ordre: natural pel nom de fitxer, sense distingir majúscules (`5-` abans de `10-`).
- `estats:` de `projecte.md` és la llista d'estats. Un estat que no hi és es mostra tal com és i es marca com a desconegut.

## 3 bis. Dades del projecte

`noto/nucli/dades_projecte.py` i *Projecte → Dades del projecte…*. Els camps són claus de la capçalera de `projecte.md`: `titol`, `subtitol`, `autor`, `idioma`, `objectiu`, `data-limit`, `sinopsi` i `estats`. `subtitol` i `sinopsi` no són a l'annex A, però Fàbula també els té (`project_set_field`). *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*.

Fàbula (Phileas, `fabula/project.c`, tecla `D`) fa la mateixa operació amb les mateixes regles, perquè els dos programes deixin els fitxers iguals. *Contrastat amb el codi de Fàbula el 2026-11-21.*

- Canviar un camp reescriu només la seva línia (§2); un de nou va al final de la capçalera. Buidar-lo **treu la clau**, llevat del títol, que no pot quedar buit. Les claus que Noto no coneix es conserven.
- Tots els valors són d'una sola línia (P2): els salts de la sinopsi es converteixen en espais.
- `idioma`: un codi (`ca`, `es`, `en-GB`, `ca_ES`). Sense `idioma:`, Fàbula fa servir `ca` i Noto, el de les preferències. `objectiu`: un nombre de paraules més gran que zero. `data-limit`: `AAAA`, `AAAA-MM` o `AAAA-MM-DD` (les altres formes de §5 bis s'escriuen així). Un valor que no ho compleix no s'escriu, i no s'escriu res més.
- `estats`: com a mínim un, sense repetits ni buits, i sense `,`, `;`, `-->`, `[` o `]`, que trencarien la llista o el comentari d'una escena. La llista **no es pot buidar**: sense `estats:`, Fàbula fa servir `[esborrany, revisat, final]`. Noto conserva l'estil en bloc si hi era; Fàbula encara no llegeix les llistes en bloc (hi veu els estats de fàbrica), però en escriure-hi la reescriu sencera en línia.
- **Canvi de nom d'un estat**: es reescriu l'`estat:` dels capítols, de les **fitxes** (Fàbula també els en posa) i de les escenes que l'escriuen (no on s'hereta), amb una instantània de cada fitxer abans (P4). Els canvis de nom s'apliquen tots alhora: `a → b` i `b → a` els intercanvien. Un fitxer tancat (`tancat: si`, també en una fitxa) només es toca amb permís, i un fitxer amb canvis sense desar atura l'operació. Tot això es comprova abans d'escriure res; després s'escriuen els fitxers i, al final, `projecte.md`, de manera que repetir una operació interrompuda l'acaba.
- **Treure un estat** de la llista no toca cap fitxer: el que el fa servir el conserva, i es mostra com a desconegut (§3). La interfície avisa de quants el fan servir.
- La compilació passa `subtitol` a pandoc com a `subtitle` (§13). Fàbula també.

## 4. Capítol

- **Títol**: `titol:`; si no n'hi ha, el primer títol `#` (d'un sol coixinet) del cos que no sigui dins d'un bloc de codi; si no n'hi ha, el nom del fitxer sense el prefix numèric ni l'extensió, amb els `-` i els `_` convertits en espais (`40-sense-capcalera.md` → `sense capcalera`, `30-consectetur.md` → `consectetur`). Un `##` **no** fa de títol, encara que l'annex A digui que sí. *Verificat amb Fàbula el 2026-11-20, tant per a `#` com per a `##`.* La mateixa regla s'aplica a les fitxes. *Verificat amb Fàbula el 2026-11-20.*
- **`tancat`**: és tancat només si el valor és exactament `si`. Qualsevol altre valor (`sí`, `Si`, `true`, `yes`) vol dir que no ho és. *Verificat amb Fàbula el 2026-11-20.*
- **`id`**: si no n'hi ha, el model ho indica però no n'escriu cap fins que l'usuari canviï el fitxer per una altra raó.
  *Observat el 2026-11-20*: Fàbula canviava l'`id` d'un capítol quan es desbloquejava i es tornava a bloquejar (`7e4d2b90` → `f0dac1e7`, i en una segona prova → `bbae8083`). *Explicat el 2026-11-22*: no era el bloqueig, sinó que `7e4d2b90` no és un `id` vàlid per a Fàbula (comença per una xifra, §8), i Fàbula canvia els que no ho són. El projecte de prova ja en té de vàlids. Un `id` vàlid, Fàbula no el toca, i Noto no el toca mai (P5).

## 4 bis. Paràgrafs

Els paràgrafs se separen amb una **línia buida**, com els desa Phileas (`SEGUIMENT.md`, *Model de paràgrafs*; `src/md.c`) i com els llegeix qualsevol Markdown, Obsidian inclòs. `noto/nucli/paragrafs.py` en té les regles i l'editor, `noto/ui/editor.py`. *Canviat el 2026-11-26*: abans Noto escrivia una sola línia per paràgraf, i Phileas (`md_joinable`) ajunta dues línies de text seguides en un sol paràgraf; si s'obria a Phileas un capítol escrit amb Noto, s'hi perdien els paràgrafs en desar.

- **Tipus de línia** (el `md_kind` de Phileas): buida, text, títol, llista, cita, taula, HTML, sagnada (4 espais), subratllat (`===`, `---`), tanca de codi, codi i capçalera YAML. Una línia acabada amb dos espais o `\` té un salt dur.
- **Línies unides** (`md_tight`): elements seguits d'una llista (també amb una línia sagnada), línies d'una cita, files d'una taula, línies HTML seguides, el codi, la capçalera YAML, un salt dur amb el text que el continua, i un text amb el seu subratllat. Van amb un sol salt de línia.
- **Separació**: la primera línia buida entre dos blocs que no van units. L'editor no la mostra com a línia: hi posa l'espai entre paràgrafs (Preferències → Editor, del 0 al 200 % d'una línia, per defecte el 50 %) i el cursor hi passa per sobre. Les altres línies buides d'una tirada, i les que hi ha entre blocs units, són línies buides de debò i es veuen. Les línies buides del final del document no són separació.
- **Retorn** al final o al mig d'un paràgraf escriu la separació (dos salts de línia). A l'inici d'una línia, en una línia buida, en una llista (on, a més, continua la llista: §4 ter), una cita, una taula, una línia sagnada, el codi, la capçalera YAML o darrere d'un salt dur, n'escriu un de sol. Maj+Retorn, com sempre.
- **Retrocés** a l'inici d'un paràgraf (o **Supr** al final) l'ajunta amb l'altre, separació inclosa, com a Phileas.
- **Retorn sense escriure res**: si se surt de la línia nova sense escriure-hi, en queda una línia buida (com a Phileas), i al final del document el text torna a ser com abans del Retorn. Va en el mateix pas de desfer que el Retorn.
- **Fitxers d'una línia per paràgraf** (els que escrivia Noto abans): es veuen igual que sempre (entre dues línies de text seguides hi ha l'espai) i no es canvien sols (P3). Projecte → *Separa els paràgrafs amb una línia buida…* hi posa la separació a tots els capítols i fitxes que cal, amb una instantània de cada fitxer abans (P4). No toca els que tallen els paràgrafs en diverses línies (Markdown estricte), on una línia buida partiria el paràgraf: un fitxer ho és si ho diu la regla de la compilació (§13) o si almenys un terç de les línies de text seguides d'una altra no acaben amb un signe de final de frase. Tampoc no separa el comentari de metadades del títol de l'escena (§5).

- **Moure un paràgraf** (2026-12-06; Edita → *Mou el paràgraf amunt / avall*, Alt+↑ i Alt+↓, identificadors `mou_paragraf_amunt` i `mou_paragraf_avall`; `paragrafs.mou`): com l'`ed_move_par` de Phileas, que intercanvia la línia (el paràgraf) del cursor amb la del costat. Aquí, el bloc del cursor passa per sobre o per sota del bloc del costat; amb una selecció, tots els blocs que toca, que queden seleccionats per tornar-los a moure. Un **bloc** és el que l'editor mostra com un paràgraf: una línia i les que hi van unides (§4 bis, *Línies unides*), amb dues excepcions: cada element d'una llista és un bloc (amb les seves línies sagnades), per poder-los reordenar, i un bloc de codi va sencer encara que tingui línies buides; un `###` va amb el comentari de metadades de sota (§5). Les separacions (les línies buides o el salt de línia d'entre els dos blocs) es queden al seu lloc, com en moure escenes (§27). No passa per sobre de la capçalera YAML; en una línia buida, o al primer o l'últim bloc, no fa res. Un sol pas de desfer, i el cursor es queda al mateix lloc del bloc. Pot passar per sobre d'un títol `###`: el paràgraf canvia d'escena, com a Phileas.

**Conseqüència per a l'exportació**: en Markdown estricte, un sol salt de línia **no** separa paràgrafs, i pandoc ajunta les línies seguides en un de sol. Per això la compilació (§13) posa una línia buida entre dues línies de text seguides quan el capítol és d'una línia per paràgraf, i no ho fa quan el capítol ja talla els paràgrafs en diverses línies. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula no hi afegeix cap línia buida (deixa les línies tal com són i pandoc les ajunta).

## 4 ter. Llistes, cites i format mentre s'escriu

`noto/nucli/llistes.py` i `noto/nucli/format.py`, aplicats per l'editor (`Editor._retorn_llista`, `_treu_marca`, `_sagna`, `_normalitza_llista` i `commuta_format`), cadascun en un pas de desfer; fora de la capçalera YAML i del codi. Phileas no ho fa: és només de l'editor, i el fitxer és Markdown de sempre.

- **Element de llista**: sagnat, una vinyeta (`-`, `*`, `+`) o un número d'1 a 9 xifres amb `.` o `)`, un o més espais i, si n'hi ha, la casella `[ ]`/`[x]`.
- **Retorn** després de la marca escriu un salt (sense separació: els elements van units, §4 bis) i la marca següent: el mateix sagnat, la mateixa vinyeta o el número següent amb el mateix signe, els mateixos espais, i la casella per fer (`[ ]`). Al mig del text, la resta passa a l'element nou. Dins de la marca (o abans), Retorn fa el de sempre.
- **Renumerar**: després d'un element numerat nou, els de sota amb el mateix sagnat i el mateix signe prenen el número que els toca. Les línies més sagnades (elements de dins, continuacions) no tallen la llista; s'atura en una línia buida, en un element que ja té el número bo o en una línia que no és de la llista. Va en el mateix pas de desfer que el Retorn.
- **Element buit** (només la marca): Retorn treu la marca i, si a sobre hi ha la llista, deixa una línia buida (la separació) i el cursor a sota, fora de la llista.
- **Cites**: Retorn en una línia de cita (`> `, `>> `…) continua la cita amb el mateix prefix; una llista dins d'una cita es continua amb el prefix i la marca. En una línia de cita buida, Retorn acaba la cita (com un element buit); en un element buit d'una llista dins d'una cita, acaba la llista i deixa el prefix de la cita.
- **Retrocés** just després de la marca d'un element (o del prefix d'una cita sense llista) la treu sencera, sagnat inclòs; en una cita amb llista, només la marca de la llista.
- **Tab** en un element de llista (sense selecció de diverses línies) el fica dins de l'element anterior del mateix nivell, alineat amb el text d'aquell (com demana CommonMark: dos espais sota `- `, tres sota `1. `), amb els seus elements de dins. Si és numerat, pren el número que segueix els que ja hi ha dins (o l'1), i els de sota del nivell que deixa es renumeren. **Maj+Tab** el treu al nivell del seu pare: pren el número que segueix el del pare, els germans que el seguien queden dins seu (tornant a començar per 1) i els del nivell on va a parar es renumeren. Si no es pot (el primer element, o ja és a dins o a fora del tot), no fa res; fora d'una llista, Tab escriu la tabulació.
- **Negreta i cursiva** (Edita → *Negreta*, Ctrl+B; *Cursiva*, Ctrl+I): posen `**` o `*` al voltant de la selecció, o de la paraula del cursor (sense paraula, el parell buit amb el cursor al mig), i els treuen si ja hi són, a fora o dins de la selecció. `***` porta tots dos formats. Els espais dels extrems de la selecció queden fora. Només dins d'una línia.
- **Parelles**: amb text seleccionat (d'una línia), escriure `*`, `_`, `=`, `~`, `` ` ``, `[`, `(`, `«` o `"` l'embolcalla en lloc de substituir-lo (`"` fa « » amb la tipografia automàtica), i la selecció es queda al text: tornar-hi a escriure `*` en fa negreta, i `=` dues vegades, ressaltat. Sense selecció, el segon `[` d'un `[[` escriu també `]]`, `]` davant del `]` d'un enllaç obert hi passa per sobre, i Retrocés entre `[[` i `]]` esborra un `[` i un `]` alhora.
- **URL enganxat sobre una selecció** (d'una línia, que no és ja un URL): en fa l'enllaç `[text](url)`. Sense selecció, l'URL s'enganxa tal com és.
- **Signes de format amagats** (preferència `editor/amaga_format`, encesa per defecte; *Visualitza → Amaga els signes de format*): fora de la línia del cursor, els `**` i `__` de la negreta, els `*` i `_` de la cursiva (i els `***`) i els `==` del ressaltat d'Obsidian (que l'editor pinta com el ressaltat, i no són el `{== ==}` de CriticMarkup) no es veuen; el text no canvia. Es pinten transparents i d'un punt de mida (§ P8 de `00 - Principis.md`, decisió del 2026-12-06).
- **`1.-` i `1-`** a l'inici de la línia (amb sagnat o sense), en escriure l'espai, es tornen `1. `: no són llistes de Markdown (ni per a pandoc, ni per a Obsidian, ni per a Phileas). Un pas de desfer propi: Ctrl+Z torna el que s'havia escrit.

## 5. Escenes

- Cada títol `###` (exactament tres `#` i un espai) fora d'un bloc de codi obre una escena, que dura fins al `###` següent o fins al final.
- El text abans de la primera escena és el **preàmbul** del capítol. El títol del capítol (`#`/`##`) no en forma part com a prosa.
- **Metadades d'escena**: la línia immediatament sota el títol (o la següent, si entremig hi ha una sola línia buida), si és un comentari complet `<!-- … -->` d'una línia i **tots** els trossos separats per `;` són `clau: valor`. Si un tros no ho és, el comentari no són metadades i es respecta com a text. *Verificat amb Fàbula el 2026-11-20: el comentari de l'escena «Ut enim» es mostra com a text de l'escena.* *La línia buida, contrastada amb el codi el 2026-11-26*: Fàbula llegeix el capítol amb el buffer de Phileas, que treu la separació, i Phileas, en desar, posa una línia buida entre el títol i el comentari (no van units). Amb dues línies buides, la segona és una línia buida de debò i el comentari ja no són metadades.
- Camps: `pov`, `lloc`, `data`, `personatges`, `sinopsi`, `estat`. `personatges` és una llista separada per comes (vegeu §2; contrastat amb Fàbula el 2026-11-23). Les claus desconegudes es conserven.
- `data`: `AAAA`, `AAAA-MM` o `AAAA-MM-DD`. Una altra forma es conserva com a text. Noto entén també les de §5 bis; la resta es marca com a no vàlida.
- **Herència**: una escena pren del capítol els camps que no diu.

## 5 bis. Dates escrites a mà

`noto/nucli/dates.py` (`iso`, `es_del_fitxer`). El format del fitxer és el de Fàbula: `AAAA`, `AAAA-MM` o `AAAA-MM-DD` (**la forma del fitxer**). Noto entén també les formes habituals a Catalunya i a Espanya (demanat per l'usuari el 2026-12-11):

- El dia primer, amb `-`, `/` o `.` i amb zeros o sense: `01-10-1657`, `1/10/1657`, `1.10.1657`; el mes i l'any: `10/1657`, `10-1657`.
- L'any primer amb `/` o `.`, o amb `-` sense zeros: `1657/10/01`, `1657-1-1`.
- Amb paraules, en català o castellà, amb majúscules o sense i amb accents o sense: `1 d'octubre de 1657`, `1r d'octubre del 1657`, `1.º de octubre de 1657`, `octubre de 1657`, `oct. 1657` (els noms dels mesos i les abreviatures habituals: `gen.`, `febr.`, `set.`, `des.`, `ene.`, `sept.`, `dic.`…).
- L'any ha de tenir quatre xifres (`01-10-57` no s'entén: no se sap el segle), i el dia ha d'existir.

**On**: en llegir, tot Noto les entén (la línia temporal, les estadístiques, la data límit, `naixement` i `mort`, les notes del vault que es porten). **En escriure** (el panell de metadades, l'outliner, *Dades del projecte*, portar una nota), es desen a la forma del fitxer: el que s'escriu `01/10/1657` queda `1657-10-01`, perquè Fàbula l'entengui. Les que ja són al fitxer d'una altra manera no es canvien soles: *Revisa* (§18 bis) i `noto resum` en diuen la forma bona. **Divergeix de Fàbula**, que les marca com a no vàlides (`timeline.c`).

## 6. Enllaços

- Formes: `[[destí]]`, `[[destí|text]]`, `[[destí#secció]]`, `[[destí#^bloc]]`, i els adjunts `![[destí]]`.
- No compten dins de la capçalera, de les metadades d'escena, dels blocs de codi, del codi en línia, dels comentaris HTML ni de les notes `%% %%` **(provisional per a les dues darreres)**.
- **Resolució** (al projecte; per al vault, vegeu §19): es compara el destí, sense distingir majúscules ni accents, amb el nom del fitxer, el títol, `alies` i `aliases` de cada capítol i fitxa. Si en coincideix més d'un, guanya el primer per aquest ordre: nom de fitxer, títol, àlies; i dins de cada tipus, l'ordre del projecte. Les ambigüitats es poden consultar.

## 6 bis. Imatges a l'editor

`noto/nucli/imatges.py` (la mida) i `noto/ui/editor.py` (on es pinten). Visualitza → *Mostra les imatges*, el botó de la barra del document o la preferència `editor/mostra_imatges` (per defecte, sí).

- **Què**: només els adjunts `![[destí]]` d'un fitxer d'imatge (§19, *Formats coneguts*), resolts com un Ctrl+clic (§6 i §19). Ni PDF ni notes. Un adjunt amb secció, dins de la capçalera o d'un bloc de codi, o que no es troba, no es mostra.
- **On**: sota la línia de l'editor que el conté (el paràgraf sencer, si n'ocupa diverses), centrada a la columna de text (una de més ampla que la columna s'hi redueix i va d'un marge a l'altre), amb un espai d'una quarta part de línia damunt. Si n'hi ha diversos, un sota l'altre, en l'ordre del text. **El text no canvia ni s'amaga** (P8): és només la vista. També al panell de consulta.
- **Mida**, sempre amb les proporcions de l'original:
  1. La natural (un píxel de la imatge, un de la pantalla) o la demanada com a Obsidian: `![[foto.png|200]]` (amplada) o `|200x100` (la imatge més gran que hi cap). Una mida demanada pot ampliar-la. Un text que no és una mida no en demana cap.
  2. Mai més ampla que la columna de text (l'amplada de la línia, sense els marges): s'hi redueix.
  3. Mai més alta que el 60 % de l'alçada de l'editor, perquè es vegi sencera: s'hi redueix. Canvia amb la finestra.
- **Desplaçament**: `QPlainTextEdit` es desplaça per línies de text, i l'espai d'una imatge no ho és: la imatge passa d'un cop, amb la línia que la conté. *Acceptat el 2026-11-29*: el límit d'alçada fita el salt; ni línies de debò ni U+FFFC (canviarien el text, P8), ni `QTextEdit`. Si calgués, es podria animar el desplaçament.

## 7. Recompte de paraules

S'aplica igual a tot arreu (barra d'estat, arbre, diari). És la regla de Fàbula, *verificada el 2026-11-20* amb els nou recomptes del projecte de prova. Ha de ser idèntica perquè el diari (`.fabula/diari.csv`) és compartit.

1. Es treuen la capçalera YAML i els comentaris HTML `<!-- … -->` (les metadades d'escena incloses).
2. Es treuen les línies de títol (`#` a `######`) que no són dins d'un bloc de codi.
3. La resta se separa pels espais en blanc. **Cada tros que conté almenys una lletra o una xifra és una paraula.** Els trossos fets només de signes (`—`, `---`, `` ``` ``, `###`) no compten.

No es treu res més. Per tant:

- Compten el codi, les notes `%% %%` i tot el text de les marques de revisió, també el que s'esborra o es comenta.
- Un enllaç compta pels trossos que té tal com és escrit: `[[Neus Roig|La Neus]]` en són 3 (`[[Neus`, `Roig|La`, `Neus]]`).
- `l'Anna`, `per-què`, `#etiqueta/niada` i `1936-07-19` són una paraula cadascun. Una marca de nota al peu enganxada a una paraula (`exercitation.[^1]`) no en suma cap, però la que comença una definició (`[^1]: …`) en suma una.
- El recompte del capítol és el del preàmbul més el de les escenes.

Es treuen tots els comentaris HTML, siguin metadades d'escena o no i siguin on siguin. *Verificat amb Fàbula el 2026-11-20.*

## 8. Noms i identificadors

- **Slug**: es treuen els accents, es passa a minúscules, tot el que no és `a-z` o `0-9` es converteix en `-` i es treuen els `-` repetits i dels extrems. `Anna Puig` → `anna-puig`; `Col·lecció d'Àngels` → `colleccio-d-angels`. Un slug buit esdevé `sense-titol`.
- **Nom lliure**: si `nom.md` ja existeix (sense distingir majúscules), es prova `nom-2.md`, `nom-3.md`…
- **Prefix de capítol**: en reordenar, `10-`, `20-`, `30-`…
- **`id` nou**: 8 xifres hexadecimals en minúscula, a l'atzar, la primera de les quals és una lletra (`a`–`f`), que no coincideixin amb cap `id` del projecte. És la regla de Fàbula (`fk_valid_id`, `fk_new_id`): així l'YAML no el llegeix mai com un número. *Contrastat amb Fàbula el 2026-11-22*: Fàbula canvia per un de nou qualsevol `id:` que no la compleixi; fins aquell dia Noto en feia que podien començar per una xifra.

## 9. Diari i instantànies

**Diari** (`.fabula/diari.csv`): una línia `AAAA-MM-DD,inici,final` per dia. `inici` és el total de paraules del projecte quan comença el dia (el `final` del dia anterior) i `final`, el total actual; les paraules del dia són la diferència. *Observat a Fàbula el 2026-11-20.* Noto hi escriu així: si la darrera línia és d'avui, en canvia només el `final`; si no, afegeix `avui,<final del darrer dia>,<total>` (o, si el diari és buit, el total en obrir el projecte com a inici). Un dia sense canvis al total no s'hi apunta. Es conserva el salt de línia del fitxer, i també la manca de salt al final; les línies que no entén es deixen tal com són. Si hi ha una línia d'un dia posterior (un rellotge desajustat), no s'hi escriu res. Si el fitxer canvia mentre s'hi escriu, es torna a llegir. Si el projecte no té `.fabula/`, Noto la crea només amb `diari.csv`. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula fa el mateix (`diary.c`).

**Instantànies** (`.versions/<grup>/`): `<nom del fitxer sense .md>.<AAAAMMDD-HHMMSS>.md` (hora local), amb el contingut exacte del fitxer (`.versions/manuscrit/10-lorem-ipsum.20261120-135948.md`). *Contrastat amb el codi de Fàbula el 2026-11-22* (`fabula/project.c`, `project_snapshot`, `project_versions`, `project_restore`); les dues aplicacions fan i llegeixen les mateixes:

- Fàbula només reconeix els noms amb exactament aquesta forma. Si el nom d'aquell segon ja hi és amb un altre contingut, Noto fa servir el segon següent (abans hi afegia `-2`, que Fàbula no veu; Noto encara les llegeix).
- No se'n fa cap d'idèntica a la darrera.
- De cada fitxer se'n guarden 20 (`FK_VERSIONS_MAX`). Les més antigues van a la paperera com a `versio-<nom de la instantània>` (`.paperera/20261122-101500-versio-10-lorem-ipsum.20261101-080000.md`); no s'esborra mai res.
- **Recuperar-ne una**: abans es desa una instantània de l'estat d'ara, i la versió recuperada conserva l'`id:` del fitxer d'ara (és el mateix document). A Noto es fa a l'editor i es desfà amb Ctrl+Z.
- Fàbula en fa de capítols i de fitxes: una de manual (`s`) i una d'automàtica abans d'obrir el fitxer a l'editor, com a molt una per hora. Noto en fa a mà (Fitxer → *Desa una instantània*, Ctrl+Alt+S) i, automàticament, les que diu el paràgraf següent. Les de `projecte.md` (que Fàbula no fa) van a `.versions/` directament. Quan el document obert ha canviat al disc, Noto hi incorpora sense preguntar la versió del disc; si l'editor tenia canvis sense desar, el seu text (que mai no va arribar al fitxer) s'hi desa amb el mateix nom. Si el fitxer ha desaparegut, es pregunta si s'ha de tornar a desar.

Noto en fa una abans del primer desat de cada document en una sessió (com Fàbula) i abans de qualsevol operació que no sigui escriure (P4). Si el fitxer ha canviat al disc, el desat normal s'atura per conflicte i, en lloc d'escriure, es carrega la versió del disc (amb el text de l'editor a `.versions/`).

**Paperera** (`.paperera/`, sense subcarpetes): `<AAAAMMDD-HHMMSS>-<nom del fitxer>`, amb el fitxer mogut tal com era (`.paperera/20261120-135948-10-lorem-ipsum.md`). Si el nom ja existeix, `<AAAAMMDD-HHMMSS>-1-<nom>`, `-2-`… *Contrastat amb Fàbula el 2026-11-22* (`trash_path`): fins aquell dia Noto feia una subcarpeta per grup. Les que ja hi hagi en subcarpetes no es mouen.

## 9 bis. Còpies en conflicte de la sincronització

Les eines de sincronització deixen una còpia al costat del fitxer quan dues màquines l'han canviat alhora (P11). Noto les reconeix pel nom (`noto/nucli/sincronitzacio.py`):

| Eina | Nom de la còpia |
|---|---|
| Syncthing | `10-x.sync-conflict-20261120-135948-ABCDEF7.md` |
| ownCloud | `10-x_conflict-20261120-135948.md` |
| Nextcloud | `10-x (conflicted copy 2026-11-20 135948).md` |
| Dropbox | `10-x (Anna's conflicted copy 2026-11-20).md`, també traduït (`còpia en conflicte`, `copia en conflicto`…) |

Els noms entre parèntesis només compten si porten una data `AAAA-MM-DD`, perquè un capítol es pot dir «La guerra (el conflicte)». Una còpia en conflicte d'un grup o de `projecte.md` no és ni capítol ni fitxa: no compta, no s'enllaça, no se n'aprofiten els `id:` i no s'hi escriu mai. Es mostra a part, només de lectura, i es pot retirar a la paperera. També s'avisa dels fitxers amb marques de conflicte de git (una línia `<<<<<<<`, una `=======` i una `>>>>>>>`, en aquest ordre).

## 10. Diccionari personal

`diccionari.txt` a l'arrel del projecte o del vault: UTF-8, una paraula per línia; les línies buides i les que comencen amb `#` no compten. Noto hi afegeix paraules al final, amb el salt de línia que ja tingui el fitxer, i no en toca la resta (P3). Fàbula i Obsidian l'ignoren, perquè no és `.md`.

**Llengua del corrector** (2026-12-11, demanat per l'usuari): la del document és `idioma:` a la seva capçalera; si no en té, la del projecte (`projecte.md`) i, si tampoc, la de les preferències. El botó de la barra d'estat (o Maj+F7, identificador `idioma_corrector`) passa a la llengua següent de les que tenen diccionari i l'escriu a la capçalera a l'editor, en un sol pas de desfer. Les llengües (`corrector.idiomes_disponibles`) són una per llengua, pel codi curt (`ca`, `en`, `es`), i el diccionari de cada una és el que en dona `troba_diccionari`: el català de Catalunya, el castellà d'Espanya, l'anglès dels EUA (`_ALTERNATIVES`; per a una altra llengua, `xx` o `xx_XX`). Les variants (`es_MX`, `ca_ES-valencia`) no hi surten (al Flatpak cada variant del castellà és un fitxer i en sortien vint; 2026-12-13, demanat per l'usuari): s'escriuen a mà a `idioma:`, i el botó, des d'una variant, passa a la llengua següent. Si la següent és la llengua del projecte, en treu la clau (abans es comparaven diccionaris, i amb dos fitxers del mateix diccionari el botó es quedava sense fer res). El botó de la barra d'eines *Tria la llengua* (`tria_idioma`, `FinestraPrincipal.tria_idioma`, pregunta amb `demana_idioma`) la tria d'una llista (o se n'hi escriu una variant) per al document obert o per al projecte (`idioma:` de `projecte.md`, `dades_projecte.aplica`); els documents que en tenen una de pròpia la conserven. No ho fa amb un document només de lectura (un capítol tancat). El botó hi és sempre que hi ha un document obert; amb el corrector apagat, en gris, i també canvia la llengua (que és, a més, la de la compilació). Un nom amb guionet es busca primer tal com és (`ca_ES-valencia`) i després amb `_` (`en-GB` → `en_GB`).

El corrector no revisa la capçalera, els blocs de codi, el codi en línia, els enllaços `[[…]]`, els comentaris HTML, les notes `%% %%`, les etiquetes ni les adreces.


## 11. Gestió del projecte

Operacions de `noto/nucli/gestio.py`. Totes respecten l'`id:` (no se'n canvia ni se n'esborra cap) i, abans de tocar el text d'un fitxer, en desen una instantània (§9).

**Projecte nou**. Es crea `<carpeta>/<slug del títol>/` (si ja existeix, `-2`, `-3`…: mai no s'escriu dins d'una carpeta que ja hi era), amb `projecte.md` (`titol`, `autor` si n'hi ha, `idioma`, `estats: [esborrany, revisat, final]`), les carpetes `manuscrit/`, `personatges/`, `llocs/`, `recerca/` i `notes/`, i un primer capítol, `10-capitol-1.md`. Els estats i el títol del primer capítol van en l'idioma del projecte (P12; `gestio.estats_de_fabrica`): amb `idioma: es`, `estats: [borrador, revisado, final]` i `10-capitulo-1.md` (*Capítulo 1*); per a un idioma que no en té, els catalans, que són els que Fàbula fa servir sense `estats:`. Les carpetes no canvien mai. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula crea les mateixes cinc carpetes i un `projecte.md` amb `titol`, `autor` (buit), `idioma: ca`, `objectiu: 0` i `data-limit` (buit) amb un comentari cadascun, `estats` i el text «Tauler del projecte…»; no hi crea cap capítol, i si la carpeta ja existeix i és buida la fa servir (si no és buida, s'atura). Les diferències no afecten la compatibilitat.

**Capítol nou**. Es pot posar a qualsevol lloc del manuscrit. El prefix és un número lliure entre els dos veïns, rodó si pot ser (entre `10-` i `20-`, `15-`; al final, la desena següent; abans de `5-`, `2-`). Si no n'hi ha cap de lliure, o si algun capítol no té prefix, primer es renumera tot el manuscrit de 10 en 10. El nom és `<prefix>-<slug del títol>.md`, sense sobreescriure mai (§8). *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula només afegeix capítols al final, amb la desena següent a la més alta (`%02ld`, com Noto); no n'insereix al mig.

**Text d'un fitxer nou**. Si hi ha plantilla, es fa servir: `plantilles/capitol.md` per al manuscrit i, per als grups, `personatge.md`, `lloc.md`, `recerca.md`, `nota.md` i `idea.md` (`idees/`, §20; per a un grup que no és cap d'aquests, el nom sense la «s» final: `objectes/` → `objecte.md`). Si el projecte no en té, per a `personatges/`, `llocs/`, `notes/` i `idees/` es fa servir la de fàbrica de Noto (`noto/dades/plantilles/`), sense copiar-la al projecte. *Edita la plantilla* sí que la copia a `plantilles/` (si no hi era; mai no se sobreescriu) i, des d'aleshores, mana la del projecte. Per al manuscrit i per a un grup sense plantilla de fàbrica, s'hi escriu la que Noto faria servir sense plantilla (`titol: {{titol}}` i el primer estat; `tipus:` i `# {{titol}}`). `{{titol}}` i `{{data}}` (`AAAA-MM-DD`) se substitueixen; a la capçalera, el títol va entre cometes si cal (§2). Si la plantilla no té `id:`, s'hi afegeix com a primera clau; si no té capçalera, se'n crea una; si no dona cap títol (ni `titol:` ni `#`), s'hi afegeix `titol:`. Sense cap plantilla, un capítol és `id`, `titol` i el primer estat de la llista; una fitxa, `id`, `tipus` (el nom del grup en singular) i un títol `#` al cos, com les de Fàbula. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula fa servir les mateixes plantilles del projecte, però per a un grup que no és cap dels quatre fa servir `nota.md` (Noto, el nom del grup en singular); sempre hi posa un `id:` nou; i les seves plantilles de fàbrica són unes altres (el capítol porta `## {titol}` i `### Escena 1`, i les fitxes, `sinopsi:` i altres apartats). Un projecte fet amb qualsevol de les dues s'obre bé amb l'altra.

**Fitxa nova en un grup nou**. Es crea la carpeta. El nom no pot començar amb punt ni contenir `/`, i no pot ser `manuscrit` ni `plantilles`.

**Canviar el títol**. Es canvia on és: a `titol:` si n'hi ha; si el títol surt del primer `#` del cos, en aquella línia; si no, s'afegeix `titol:`. El nom del fitxer no canvia, perquè els enllaços pel nom continuïn funcionant. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula sí que el canvia (el nou títol com a nom, amb el mateix prefix) i sempre escriu `titol:`; la sincronització reconeix el fitxer per l'`id:`, i per tant tots dos camins són compatibles. En un capítol tancat cal confirmar-ho.

**Reordenar**. Els capítols es renumeren de 10 en 10 segons l'ordre nou i només es reanomenen els que canvien de prefix. El contingut no es toca, ni tan sols el dels capítols tancats: canviar el nom no és escriure-hi, i Fàbula els reconeix per l'`id:`. Un enllaç que fes servir el nom del fitxer amb el prefix (`[[10-lorem-ipsum]]`) deixaria d'anar; els que van pel títol o per l'àlies, no.

Es fa en dues fases, perquè dos capítols es poden intercanviar el nom: primer cada fitxer passa a `<nom>.noto-temporal` (no és `.md`: ningú no el pren per un capítol) i després al nom final. Abans de començar, es comprova que no hi ha cap destí ocupat per un fitxer que no es mou i s'escriu el registre `.noto/reanomena.json` (`fase` i parells `origen → destí`). Si l'operació s'interromp, en obrir el projecte s'acaba: a la fase 1, els orígens que queden passen al nom temporal; a la fase 2, els temporals passen al nom final. El registre s'esborra quan tot és al seu lloc; si un destí és ocupat, el fitxer es queda amb el nom temporal, el registre es conserva i s'avisa.

**Retirar**. El capítol o la fitxa van a la paperera (§9). Els altres no es renumeren.

**Desar el projecte com** (`gestio.copia_projecte`). Es copia tota la carpeta del projecte tal com és al disc, també el que comença amb punt (`.versions/`, `.paperera/`, `.fabula/`, `.noto/`), a `<carpeta>/<slug del títol nou>/` (com un projecte nou: si ja existeix, `-2`, `-3`…; mai no dins del mateix projecte). A la còpia només es canvia el `titol:` de `projecte.md`, amb les regles de §3 bis (i, per tant, amb una instantània abans). Els `id:` no canvien. Si la còpia falla a mitges, la carpeta nova s'esborra. L'original no es toca.

**Projectes recents i preferits**. No són del projecte, sinó de l'usuari: `[projectes]` de `noto.ini` (`recents`, com a molt 15, el darrer obert primer; `preferits`, en l'ordre en què s'hi han afegit; `carpeta_nous`, on es va crear l'últim projecte). Només hi ha camins: el títol es llegeix de `projecte.md` cada vegada.

## 12. Metadades del capítol i de l'escena

Operacions de `noto/nucli/metadades.py`, que fa servir el panell de metadades.

**Capítol**: `estat`, `pov`, `lloc`, `data`, `personatges`, `sinopsi`, `objectiu` i `tancat`, a la capçalera.

- Canviar un camp reescriu només la seva línia (§2); un camp que no hi era va al final de la capçalera. Buidar-lo **treu la clau**, en lloc de deixar-la buida.
- `personatges` és una llista: s'escriu en línia o en bloc segons com ja hi fos (en línia si és nova). Al panell, separats per comes.
- Tots els valors són d'una sola línia (P2): els espais i els salts de línia de la sinopsi es redueixen a un espai.
- `data`: `AAAA`, `AAAA-MM` o `AAAA-MM-DD`; una altra forma que Noto entén (§5 bis) s'escriu així (`01/10/1657` → `1657-10-01`). `objectiu`: un nombre de paraules més gran que zero. Un valor que no ho compleix no s'escriu.
- `tancat`: tancar-lo escriu `tancat: si`; obrir-lo **treu la clau**. *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula hi escriu `tancat: no`; tots dos ho llegeixen igual (només `si`, `sí`, `yes`, `true` i `1` tanquen). Obrir-lo des del panell demana confirmació, com escriure-hi.
- Una clau que Noto no interpreta (amb una estructura niada, §2) no es canvia: s'avisa i no s'escriu res.

**Escena**: `pov`, `lloc`, `data`, `personatges`, `sinopsi` i `estat`, al comentari d'una línia just sota el `###` (annex A).

- Es reescriu aquella línia, `<!-- clau: valor; clau: valor -->`, amb el salt i el sagnat que ja tenia. Els camps que ja hi eren conserven l'ordre; un de nou va al final. Si es buiden tots, la línia desapareix.
- Si l'escena no en tenia, s'afegeix just sota el títol, encara que a sota hi hagi un altre comentari (que no és de metadades i es conserva).
- Un valor no pot tenir `;` ni `-->`, perquè trencarien el comentari.
- El que l'escena no diu, ho hereta del capítol. El panell ho mostra en gris i no ho escriu a l'escena.

**El panell, per a qui no coneix el format** (2026-12-11; `00 - Principis.md`, P1, *el document mana*). Els ginys són a `noto/ui/camps.py`; el panell no guarda res, i cada canvi passa per les mateixes operacions d'aquesta secció.

- `data`: el calendari (`camps.TriaData`) escriu la data amb la precisió triada: el dia (`AAAA-MM-DD`), només el mes (`AAAA-MM`) o només l'any (`AAAA`). En obrir-lo, es posa a la data del camp (o a la que s'hereta) i a la seva precisió. Mentre s'escriu una data que no és vàlida, es diu a sota, sense escriure res.
- `personatges`: etiquetes (`camps.CampLlista`) amb la creu per treure'n un i un camp al final per afegir-ne (Retorn, una coma o triar-lo del completador). Retrocés amb el camp buit treu l'últim. El valor és el mateix text que abans, i s'escriu igual (en línia o en bloc segons com hi fos). A una escena que no en diu cap, les etiquetes són les heretades, en gris, i un canvi en parteix (com el menú de triar).
- Un nom que no és el títol ni un àlies de cap fitxa (POV i personatges, a `personatges/`; lloc, a `llocs/`) es marca: sota el POV i el lloc, *«Joan» no té fitxa. Crea-la*; a les etiquetes, la vora puntejada i un menú. Crear-la és `gestio.nova_fitxa` amb aquest títol (`FinestraPrincipal.crea_fitxa_del_panell`): no s'obre, i el capítol no canvia.
- Un valor que no s'escriu (`ValorNoValid`, una clau no interpretada) es diu sota el seu camp (`PanellMetadades.mostra_error`), a més de la barra d'estat, fins que es torna a canviar aquell camp o es canvia d'escena.
- Sense cap escena al cursor, el panell diu on són les metadades d'escena. *Projecte → Metadades de l'escena…* (`metadades_escena`, també al botó dret de l'editor) mostra el panell amb l'escena del cursor i hi porta el teclat.

**En un capítol que no és obert** (l'outliner). Es fa el mateix canvi directament al fitxer: si ha canviat al disc, primer es torna a llegir; si té canvis sense desar, no es toca. Un capítol tancat només es pot tancar; per a qualsevol altre canvi cal permís.

**Diverses files de l'outliner alhora** (`Outliner.seleccionades`, `FinestraPrincipal.estat_a_files`). Amb Ctrl+clic o Maj+clic se'n seleccionen diverses (capítols i escenes); el botó dret sobre una d'elles ofereix *Estat de les N files*, amb els estats de la llista i *Sense estat* (una escena torna a fer servir el del capítol). Cada fila es canvia com si s'editès sola: el capítol obert, a l'editor; els altres, al fitxer. Les dels capítols tancats es deixen, i la barra d'estat diu quantes han canviat i quantes no. La selecció es conserva.

**Al document obert**. El canvi s'aplica al text de l'editor substituint només el tros que canvia: es pot desfer amb Ctrl+Z i el cursor no es mou. Després es desa de seguida. Abans del primer canvi de metadades d'un document en una sessió, si ja s'havia desat, l'estat del disc es desa a `.versions/` (P4); si encara no, ja ho fa el primer desat. Només una vegada per document i sessió, perquè cada camp del panell no en deixi una de nova.

## 13. Compilació

`noto/nucli/compilacio.py`, Fitxer → *Compila el manuscrit…* (Ctrl+Maj+X) i `noto compila <carpeta> [-o fitxer]`. Fa un sol text Markdown amb tots els capítols en l'ordre del manuscrit, i pandoc el converteix en el format de l'extensió (`.docx`, `.odt`, `.epub`, `.html`, `.pdf`); per a `.md` no cal pandoc. No toca cap fitxer del projecte, i a la interfície compila el que es veu a l'editor encara que no s'hagi desat. Un `.md` no es pot desar dins del projecte, perquè es llegiria com un capítol o una fitxa.

- **Quins capítols**: per defecte, tots. Al diàleg, la llista dels capítols (amb l'estat) es pot marcar un per un, *Tots*, *Cap* o *Per estat…* (només els d'un estat); sense cap de marcat no es pot compilar. Els que es deixen sense marcar es recorden per a cada projecte (`compilacio_exclosos` a `posicions.json`, per `id:` o, sense, pel camí): la vegada següent surten desmarcats, i un capítol nou surt marcat. A la línia d'ordres, `--capitols 1-3,5` (posicions des d'1 en l'ordre del manuscrit; `8-`, del 8 al final). Sempre van en l'ordre del manuscrit.
- **Capçalera**: un bloc YAML per a pandoc amb `title`, `subtitle`, `author` i `lang`, de `projecte.md`. La capçalera de cada capítol no hi va.
- **Capítols**: cada un comença amb `# <títol>`, el títol del model (§4); el `#` del cos, si n'hi havia, es treu perquè no surti dues vegades. Es pot demanar sense títols.
- **Salt de pàgina entre capítols** (opcional, `Opcions.salt_de_pagina`; al diàleg, *Cada capítol comença en una pàgina nova*, recordat a `[compilacio]` de `noto.ini`; `--salt-de-pagina` a la línia d'ordres): abans de cada capítol menys el primer, `SALT_DE_PAGINA`, un bloc de text cru de pandoc per a cada escriptor (`openxml` per al Word, `opendocument`, `latex` per al PDF i `html` per a l'HTML i l'EPUB), que els altres formats ignoren. En Markdown, els blocs hi queden tal com són. L'ODT fa servir un paràgraf amb l'estil `Pagebreak`, que la plantilla de pandoc no té: `exporta` en fa una còpia temporal amb aquest estil i la passa amb `--reference-doc`. Un capítol que surt buit no compta. *Fàbula no ho té.*
- **Escenes**: la línia `###` i la de metadades se substitueixen, segons l'opció, per una ratlla (`* * *`, que pandoc converteix en un separador), pel títol de l'escena com a `##` o per res. La ratlla no es posa si abans no hi ha text (la primera escena sense preàmbul, o una escena buida). *Contrastat amb Fàbula (`fabula/project.c`, `compile.c`, `diary.c`) el 2026-11-23*: Fàbula té dues opcions, la ratlla `* * *` (també a la primera escena) o deixar el títol pujant-lo un nivell; no té la de no posar res.
- **Es treuen**: els comentaris HTML (les metadades d'escena incloses) i, si no es diu que es conservin (vegeu *Per revisar*), les notes `%% %%`; si ocupaven tota la línia, la línia sencera. Els adjunts `![[…]]` es treuen i se n'avisa.
- **Enllaços**: el text que es veu (`[[Anna Puig|l'Anna]]` → `l'Anna`, `[[el pou#Fons]]` → `el pou`).
- **Marques de revisió** acceptades (si no es diu que es conservin): `{++a++}` → `a`, `{--a--}` → res, `{~~a~>b~~}` → `b`, `{==a==}` → `a`, `{>>a<<}` → res. Una marca que passa d'un paràgraf a un altre no és una marca i es deixa tal com és.
- **Codi**: el codi en línia i els blocs de codi no es toquen.
- **Espais**: on hi havia una marca o un comentari, els espais seguits queden en un; dos espais al final d'una línia (un salt dur de Markdown) es conserven.
- **Paràgrafs** (§4 bis): *cada línia* posa una línia buida entre dues línies de text seguides, menys entre els elements d'una llista, les files d'una taula i les línies d'una cita (que reben una `>` buida, per seguir dins de la cita). *Markdown* deixa les línies com són. *Automàtic* (per defecte) ho decideix per a cada capítol: una línia que no acaba amb un signe de final de frase i és seguida d'una que comença amb minúscula és un paràgraf tallat; si ho són almenys la meitat de les parelles de línies seguides, el capítol és Markdown.
- **Avisos**: els `TODO` i els `[?]` es conserven al text i se n'avisa amb el fitxer i la línia (els que són dins d'un comentari o d'una nota, no). Els salts de línia de la sortida són `\n`.
- **Notes al peu**: es tornen a numerar 1, 2, 3… per a tot el llibre, perquè les etiquetes de capítols diferents no es trepitgin (§15). Les del codi no es toquen.
- pandoc rep el text amb `markdown-smart`: la tipografia automàtica ja és al text i no se n'ha de fer més.
- **Per revisar** (2026-12-06, com les opcions `keep_marks` i `keep_notes` de Fàbula, `compile.h`; decidit amb l'usuari): dues opcions, *Conserva les marques de revisió* (`Opcions.conserva_marques`, `--conserva-marques`) i *Conserva les notes per a mi* (`Opcions.conserva_notes`, `--conserva-notes`), apagades per defecte. Les marques (§14) i les notes `%% %%` hi queden tal com són al text, perquè qui llegeixi el document les vegi. Els comentaris HTML es treuen igualment. Amb les marques conservades, pandoc rep el text sense les extensions `strikeout` i `subscript`, perquè `{~~a~>b~~}` no es torni text ratllat. Els `TODO` i els `[?]` de dins d'una nota conservada tampoc no s'avisen.
- **Perfils** (2026-12-06; decidit amb l'usuari): un perfil és un nom per a un joc d'opcions: el format, les escenes, els paràgrafs, el títol de cada capítol, el salt de pàgina i les dues de *Per revisar*. No hi van els capítols triats (es recorden per a cada projecte, com fins ara) ni on es desa. Són de l'usuari, no del projecte: van a `noto.ini` (`[compilacio]`, clau `perfils`, un objecte JSON `{nom: opcions}`), i serveixen per a qualsevol llibre; Fàbula no en té i el projecte no canvia. Al diàleg, *Perfil* tria'n un (posa'n les opcions), *Desa com a perfil…* demana el nom (de partida, el del perfil triat: desar-hi a sobre és posar-lo al dia; si el nom ja és d'un altre perfil, es pregunta) i *Suprimeix* l'esborra després de preguntar-ho. El darrer perfil triat (`perfil`) es torna a triar la vegada següent; les opcions, com fins ara, són les darreres que s'han fet servir. Si se'n canvia alguna, el perfil es queda triat però el diàleg diu que s'ha modificat. Una opció que el perfil no té (un perfil desat abans que n'hi hagués una de nova) pren el valor per defecte; un format desconegut o que necessita pandoc quan no n'hi ha, el de Markdown. La línia d'ordres no llegeix els perfils: té les opcions com a arguments.
- **Exporta el document** (Fitxer → *Exporta el document…*, i el menú del botó dret de l'editor; identificador `exporta_document`; `compilacio.compila_document`): el document de l'editor, sol, tal com es veu (encara que no s'hagi desat), amb el mateix diàleg en mode document: el format, les escenes (només d'un capítol), els paràgrafs i on es desa, amb el nom del document. Des del botó dret del panell de consulta (en mode lectura i en mode text), el mateix amb el document del panell (`FinestraPrincipal.a_exporta_consulta`, `exporta_document(element)`): el del disc, o el de l'editor, amb el que no s'ha desat, si és el mateix; un PDF o una imatge no s'exporten. També des del botó dret de l'arbre (2026-12-11), amb el document seleccionat (capítol, fitxa o nota del vault; sobre un grup no hi és, i sobre el Manuscrit hi ha *Compila el manuscrit…*). Un capítol es compila com aquí, amb les notes numerades des d'1. Una fitxa, una nota del vault o `projecte.md` passen per `compila_nota`: la mateixa neteja, sense escenes (un `###` és un títol), els enllaços com a text i els adjunts `![[…]]` com a `(imatge: nom)` (com en portar, §22). El títol del document no va al text com a `#`: va a les metadades de pandoc (`title`), amb l'autor i l'idioma del projecte. Com en compilar, un `.md` no es pot desar dins del projecte, ni tampoc dins del vault.

## 14. Marques

`noto/nucli/anotacions.py` i el menú *Marques* (també al menú contextual de l'editor). Cada marca substitueix la selecció en un sol pas de desfer; sense selecció, s'escriu al cursor i el cursor queda on s'ha d'escriure.

| Marca | Drecera | Amb selecció `a` | Sense selecció (`‸` és el cursor) |
|---|---|---|---|
| Afegeix text | Ctrl+Maj+A | `{++a++}` | `{++‸++}` |
| Treu text | Ctrl+Maj+B | `{--a--}` | `{--‸--}` |
| Substitueix | Ctrl+Maj+R | `{~~a~>‸~~}` | `{~~‸~>~~}` |
| Comentari | Ctrl+Maj+C | `{==a==}{>>‸<<}` (el comentari és sobre el text ressaltat) | `{>>‸<<}` |
| Ressalta | Ctrl+Maj+H | `{==a==}` | `{==‸==}` |
| Nota per a mi | Ctrl+Maj+K | `%%a%%` | `%%‸%%` |
| TODO | Ctrl+Maj+T | `TODO a` | `TODO ‸` |
| Dubte | Ctrl+Maj+D | `a [?]` (després del que es dubta) | `[?]` |

- El `TODO` i el `[?]` se separen amb un espai del que tenen al costat, si cal (no davant d'un signe de puntuació). A l'editor es ressalten, perquè la compilació en avisa (§13).
- Una marca no pot passar d'un paràgraf a un altre (§13): si la selecció té una línia buida, no es posa. Tampoc a la capçalera YAML ni dins d'un bloc de codi. Al capítol tancat, primer es demana permís, com en escriure-hi.
- Les dreceres es poden canviar (identificadors `marca_afegit`, `marca_tret`, `marca_substitucio`, `marca_comentari`, `marca_ressalt`, `marca_nota`, `marca_todo`, `marca_dubte`).

## 15. Notes al peu

`noto/nucli/notes_peu.py` i la secció *Notes al peu* del menú *Marques*. Són les de pandoc, com les de Fàbula: la marca `[^1]` al text i la definició `[^1]: …` al començament d'una línia. Una definició continua fins a una línia buida seguida d'una línia que no és sagnada (quatre espais o un tabulador), com a pandoc. Les marques i les definicions que són dins de codi, d'un comentari o d'una nota `%% %%` no compten.

- **Insereix una nota al peu** (Ctrl+Alt+F): la marca va al cursor (després de la selecció; si el cursor és dins d'una marca, després d'aquesta) i la definició buida, al final del fitxer, on queda el cursor per escriure-la. L'etiqueta és el número següent al més alt del fitxer. Si el fitxer ja acaba amb definicions, la nova hi va a sota, sense línia buida; si no, amb una línia buida abans. Tot és un sol pas de desfer.
- **Ves a la nota o torna al text** (Ctrl+Maj+F): des d'una marca (el cursor dins de la marca o just abans o just després), al començament del text de la seva nota; si no en té, se li crea la definició buida al final. Des de qualsevol lloc d'una nota, de tornada al text, just després de la primera marca que la cita. Moure's no demana permís al capítol tancat; crear una definició, sí.
- **Renumera les notes**: les etiquetes numèriques passen a ser 1, 2, 3… per l'ordre en què se citen al text (una nota citada dues vegades conserva un sol número; les que no se citen enlloc van després). Les etiquetes amb nom (`[^font]`) no es toquen. Si les definicions fan un sol bloc al final del fitxer, s'hi ordenen; si n'hi ha d'escampades, cadascuna es queda on és. Un sol pas de desfer.
- A la compilació (§13), les notes es tornen a numerar per a tot el llibre: cada capítol té les seves `[^1]`, i pandoc només faria servir la primera definició d'una etiqueta repetida.
- Les dreceres es poden canviar (identificadors `nota_peu`, `salta_nota`, `renumera_notes`).

## 16. Cerca a tot el projecte

`noto/nucli/cerca_projecte.py`, el panell `noto/ui/cerca_projecte.py` (Edita → *Cerca a tot el projecte…*, Ctrl+Maj+I) i `noto cerca <carpeta> <text>`.

- **On**: el text sencer (capçalera YAML inclosa) de cada capítol i de cada fitxa, en l'ordre de l'arbre. No s'hi cerca `projecte.md`, ni les plantilles, ni les còpies en conflicte. Es pot limitar al manuscrit o a les fitxes.
- **Què**: les regles de la cerca al document (`cerca.py`): sense majúscules ni accents si no es demana, la tipografia sempre unificada (’ és ', « » són ") i, si es demana, només paraules senceres.
- **Amb quin text**: el que és a memòria, no un índex. El document obert es cerca amb el text de l'editor, també el que no s'ha desat. Un altre fitxer que ha canviat al disc (mida o data diferents) i no té canvis per desar es torna a llegir abans. Els salts de línia es cerquen com a `\n`, com a l'editor.
- **Resultats**: agrupats per document, amb el context de la mateixa línia (40 caràcters a cada costat, retallats amb «…») i el número de línia. Es compten totes, però se'n mostren 1.000 com a molt.
- **Anar-hi**: s'obre el document i se selecciona la coincidència pel seu ordinal dins del document (si el text ha canviat des de la cerca, la del mateix ordinal o l'última). La barra de cerca de l'editor queda oberta amb la mateixa consulta i opcions.
- **Substituir** (`cerca_projecte.substitueix_element`, `FinestraPrincipal.substitueix_al_projecte`): Edita → *Substitueix a tot el projecte…* (Ctrl+Alt+H) obre el mateix panell amb la fila *Substitueix per* i el botó *Substitueix-les totes…* (o Retorn a la casella). Es fa a tot el que es trobaria amb la mateixa consulta, opcions i àmbit (capçalera inclosa), després de preguntar-ho dient quantes coincidències i documents. El document obert es canvia a l'editor, en un sol pas de desfer; els altres, al fitxer, desats amb les regles de sempre (si ha canviat al disc, es torna a llegir; el primer desat de la sessió en fa la instantània, P4; els salts de línia del fitxer es conserven). Els capítols tancats i els documents amb canvis per desar es deixen (la pregunta i la barra d'estat ho diuen). Al vault de recerca no se substitueix.
- La CLI torna 0 si n'ha trobat alguna i 1 si no, com `grep`. Escriu `camí:línia: context` a la sortida estàndard i el recompte a la d'error.

## 17. Llista de marques i revisió

`noto/nucli/revisio.py`, el panell `noto/ui/revisio.py` (Marques → *Llista de marques…*, Ctrl+Alt+M) i les accions de la secció *Revisa* del menú *Marques*.

- **Què es llista**: les marques de §14 al cos de cada capítol (no a la capçalera, al codi ni als comentaris HTML): afegit `{++ ++}`, tret `{-- --}`, substitució `{~~ ~> ~~}`, comentari `{>> <<}` (amb el text ressaltat que comenta, si va just després d'un `{== ==}`), ressalt `{== ==}`, nota `%% %%`, `TODO` i `[?]`. El que hi ha dins d'una nota `%% %%` o d'una marca de revisió no es llista a part. Una marca no passa d'un paràgraf a un altre.
- **Acceptar o rebutjar** (només afegit, tret i substitució): acceptar deixa el text nou (l'afegit es queda, el tret desapareix, la substitució deixa el text de després de `~>`); rebutjar, el d'abans.
- **Tancar** (la resta): el comentari i la nota desapareixen; el ressalt i el text comentat es queden sense marca; el `TODO` i el `[?]` es treuen.
- **Espais**: si una marca desapareix del tot, també s'hi treu un espai perquè no en quedin dos ni un davant de la puntuació (`Dorm {--molt--}.` → `Dorm.`; `TODO revisar` → `revisar`).
- **Totes les del capítol**: només les revisions (afegit, tret, substitució); els comentaris i les marques per a mi no es toquen. Un sol pas de desfer.
- Resoldre és una edició de l'editor (es desfà amb Ctrl+Z) i al capítol tancat demana permís. Des del panell, si el capítol no és l'obert, primer s'obre.
- Dreceres configurables: `llista_marques` (Ctrl+Alt+M), `marca_seguent` (Ctrl+Alt+N), `marca_anterior` (Ctrl+Alt+P), `accepta_marca` (Ctrl+Alt+A) i `rebutja_marca` (Ctrl+Alt+R).

## 18. Estadístiques

`noto/nucli/estadistiques.py` i el diàleg `noto/ui/estadistiques.py` (Projecte → *Estadístiques…*). Només llegeix el diari (§9) i el manuscrit. La finestra no és modal (queda damunt de la principal): només n'hi ha una, tornar-la a demanar la refà amb les dades d'ara, i es tanca en deixar el projecte.

- **Paraules d'un dia**: `final − inici` de la seva línia del diari; poden ser negatives. Un dia sense línia val 0. Si una data surt dues vegades, se sumen. Les línies que no s'entenen (data no vàlida) no compten.
- **Ratxa**: dies seguits amb paraules de més, comptant enrere des d'avui; si avui encara no se n'ha escrit cap, des d'ahir.
- **Mitjana**: de les paraules dels dies amb paraules de més. **Darrers 7 i 30 dies**: inclouen avui.
- Abans d'obrir el diàleg, s'apunta el dia d'avui (si el manuscrit desat ha canviat), perquè hi surti.
- **Per estat**: primer els estats de la llista del projecte, en el seu ordre (també els que no fa servir cap capítol); després els estats que no hi són i, al final, els capítols sense estat. El percentatge és sobre les paraules del manuscrit.
- **Per capítol**: les paraules (§7) i, si en té, l'objectiu del capítol (`objectiu:`, §12) amb el percentatge.

**Objectiu i data límit** (`estadistiques.previsio`; pestanya *Diari*, i `noto resum`). Només si `projecte.md` té `objectiu:` (§3 bis); sense, el diàleg diu on es posa. Fa els càlculs de Fàbula (`fabula/diary.c`, `diary_stats` i `diary_report`; `project.c`, `project_daily_needed`), contrastats el 2026-12-06:

- **Falten**: `objectiu − paraules del manuscrit`, o 0 (assolit).
- **Ritme**: la suma de les paraules dels dies amb paraules de més dels darrers 30 dies (avui inclòs), dividida pels dies de calendari d'aquest tros: 30 o, si el diari comença més tard, des del primer dia del diari fins avui. No és la *mitjana per dia escrit*: compten també els dies que no s'escriu.
- **Previsió**: amb ritme, `falten / ritme` dies arrodonits amunt, comptats des d'avui; sense ritme (cap paraula en 30 dies), no es pot preveure.
- **Data límit** (`data-limit:`): `AAAA-MM-DD`, i també `AAAA-MM` (el darrer dia del mes) i `AAAA` (el 31 de desembre), que Fàbula accepta en desar però no fa servir per calcular. Els **dies que queden** compten avui i el dia límit, com la capçalera de Fàbula. Les **paraules al dia** que calen són `falten / dies que queden`, arrodonides amunt. Una data límit passada es diu, sense ritme. Si hi ha previsió, es diu si s'hi arriba a temps o quants dies tard.
- **Avui** (Noto; Fàbula no ho té): les paraules que tocaven avui es calculen amb el total del començament del dia (el d'ara menys les paraules d'avui, §18), perquè no baixin mentre s'escriu. Al començament del dia és la xifra de la capçalera de Fàbula.

## 18 bis. Personatges, llocs i temps

`noto/nucli/historia.py` (`Historia`) i les pestanyes *Personatges*, *Llocs*, *Temps* i *Revisa* del mateix diàleg (§18); a `noto resum`, un bloc breu. Només llegeix: les metadades (`pov`, `lloc`, `data`, `personatges`) i, per a les mencions, el text. Fàbula no en té (contrastat el 2026-12-11: només la taula i la línia temporal).

- **Text**: el de l'editor per al document obert, també el que no s'ha desat, i el del model per als altres (com la cerca, §16). Un capítol amb canvis sense desar s'analitza amb aquest text, sense tocar el model.
- **Unitats**: les de la línia temporal (§26): cada escena i, si un capítol no en té, el capítol, en l'ordre del text. Cada camp de l'escena o, si no el diu, el del capítol (§5). Les paraules són les de l'escena (§7) o del capítol; el preàmbul d'un capítol amb escenes no és de cap unitat. Els percentatges són sobre les paraules del manuscrit.
- **De quina fitxa és un nom**: com un `[[enllaç]]` (§6: nom del fitxer, títol o àlies, sense majúscules ni accents, i la mateixa prioritat), però només entre les fitxes del grup: `personatges/` per a `pov` i `personatges`, `llocs/` per a `lloc`. Un nom que no és de cap fitxa compta pel seu compte (els que només es diferencien en majúscules o accents són el mateix) i es mostra amb el text de la primera vegada, marcat *sense fitxa*.
- **Cobertura**: a quantes unitats hi ha `pov`, `personatges`, `lloc` i `data` (propis o heretats).
- **Personatges**: totes les fitxes del grup (també les que no surten enlloc) i els noms sense fitxa. Un personatge surt en una unitat si n'és el `pov` o és a `personatges` (una sola vegada encara que sigui a tots dos). Escenes, capítols, escenes com a POV i paraules d'aquestes; la primera i la darrera unitat on surt; l'**absència més llarga**, les unitats seguides on no surt entre la primera i la darrera. Primer els que surten en més unitats; a igualtat, pel nom. A la interfície, un nom amb fitxa (a totes les taules de personatges i llocs) obre la fitxa amb doble clic.
- **Llocs**: el mateix amb `lloc`, i **qui hi surt**: els personatges de les unitats del lloc (pel mateix criteri), els que hi surten més vegades primer.
- **Mencions** (personatges i llocs): les de §25 dins de cada unitat (el títol i els àlies com a paraula sencera, sense majúscules ni accents, fora de les zones que §25 exclou; els enllaços que porten a la fitxa). Un nom sense fitxa es busca tal com s'escriu. Es diuen les mencions i en quantes unitats.
- **Franja del POV**: les unitats en l'ordre del text, cadascuna tan ampla com les seves paraules (com a mínim un píxel), del color del seu POV, amb una ratlla entre capítols. Els colors giren la tonalitat del ressaltat del tema; la llegenda va del POV amb més paraules al que menys.
- **Qui coincideix amb qui**: cada parella de personatges que surten en alguna unitat, amb les unitats on surten tots dos (també zero). Les que més primer.
- **Revisa** (només personatges), en l'ordre del text:
  - un nom de `personatges` (propi o heretat, i es diu quin) que el text de la unitat no esmenta, si no n'és el POV (un narrador en primera persona no es diu pel nom);
  - un personatge que el text de la unitat esmenta almenys dues vegades (`MIN_MENCIONS`) i no n'és el POV ni és a `personatges`;
  - les incoherències de sota (`Historia.incoherencies`), barrejades en l'ordre del text; les de les fitxes, al final. També surten a *Avisos* de `noto resum`;
  - les dates de les metadades (`data` de cada escena que en diu i la de cada capítol, aquesta a la seva primera unitat): una que Noto entén però no és a la forma del fitxer, amb la forma bona (`FORMAT_DATA`: Fàbula no l'entendria), i una que no s'entén (`DATA_NO_VALIDA`).
- **Coherència** (només personatges, per les metadades: on surten, el POV o `personatges`):
  - **Dos llocs el mateix dia**: un personatge en unitats amb una data d'un dia exacte (`AAAA-MM-DD`) i amb `lloc`, el mateix dia en llocs diferents (els llocs es comparen com a la taula: la fitxa o el nom). Un avís a la primera unitat de cada lloc nou d'aquell dia, que diu el primer lloc i la seva unitat. Un mes o un any no és prou precís per avisar.
  - **Naixement i mort**: claus opcionals de la capçalera de la fitxa del personatge, `naixement:` i `mort:`, amb el format de `data` (`AAAA`, `AAAA-MM` o `AAAA-MM-DD`). Noto només les llegeix; la plantilla de fàbrica del personatge (`personatge.md`, també la castellana) les porta buides, i buides no compten (2026-12-11, demanat per l'usuari). Totes les dates són intervals (§26): una unitat és **abans de néixer** si s'acaba abans que comenci el naixement, i **després de morir** si comença després que s'acabi la mort. Així, una escena de `1936-08` amb `mort: 1936-08-15` no avisa.
  - **Data de la fitxa que no s'entén**: `naixement` o `mort` que no és cap d'aquestes formes.
  - **Edat** (columna de la taula de personatges, amagada si cap fitxa no té `naixement`): els anys complerts (`anys`), la mínima i la màxima a les unitats datades on surt, amb els intervals: la mínima, del naixement més tardà a l'inici de la unitat (mai per sota de zero); la màxima, del naixement més primerenc al final de la unitat.
  - **Edat en una data** (*Quina edat tenen*, sota la taula, si alguna fitxa té `naixement`; `Historia.edats_en`, 2026-12-11, demanat per l'usuari): una data en qualsevol forma de §5 bis, d'entrada la primera de la història en ordre cronològic (`data_inicial`), i cada personatge amb `naixement:`, pel títol, amb l'edat calculada com la columna Edat. **No ha nascut** si la data s'acaba abans que comenci el naixement; **ja és mort** si comença després que s'acabi la mort, i llavors l'edat és la que tenia en morir. Una data que no s'entén no dona cap fila.
- **Anar-hi**: amb doble clic a una escena de les taules (o a una fila de *Revisa*) i amb un clic a la franja, l'editor obre el capítol i hi posa el cursor al títol de l'escena (`FinestraPrincipal.ves_a_unitat`). El diàleg es queda obert.
- **Temps**: només les unitats amb una data vàlida (§26, *Data*); les no vàlides es compten a part.
  - **Abast**: de l'inici de l'interval més primerenc al final del més tardà, en dies (tots dos inclosos). Com a l'ordre de §26: si dues comencen el mateix dia, la que acaba abans i, si també, la primera del text. Si dues acaben el mateix dia, la darrera és la primera del text.
  - **Salts enrere**: els de §26, amb el mateix text que les altres xifres.
  - **El·lipsis**: seguint el text, els dies de la història entre el final més tardà a què s'havia arribat i l'inici de la unitat següent, sense comptar-ne cap dels dos extrems. Un salt enrere no és cap el·lipsi, i en tornar d'un record es compta des d'on la història havia arribat. Les cinc més llargues.
  - **Paraules per període**: per mesos si l'abast és de 731 dies o menys (dos anys); si no, per anys. Cada unitat compta al període on comença el seu interval (`1936` compta al gener de 1936).

## 19. Recerca: el vault

`noto/nucli/vault.py` i, a la interfície, el grup Recerca de l'arbre (Projecte → *Vault de recerca…*).

- **Quin**: una carpeta qualsevol de l'ordinador, triada per a cada projecte. No cal que tingui `.obsidian/`. L'associació és de l'usuari, no del projecte: `vaults.json` a la carpeta de dades de Noto (`{"projectes": {"/camí/del/projecte": "/camí/del/vault"}}`). *Desa el projecte com…* la copia al projecte nou.
- **Sense vault**, el grup Recerca és la carpeta `recerca/` del projecte, com els altres grups. **Amb vault**, el grup mostra el vault, i les fitxes de `recerca/` del projecte no surten a l'arbre però es continuen resolent (§6) i trobant (Ctrl+P, §16).
- **Què es mostra**: les carpetes i els fitxers de formats coneguts, primer les carpetes i després els fitxers, cadascun en ordre natural sense distingir majúscules. Res que comenci per punt (`.obsidian/`, `.trash/`, `.noto/`…). Les carpetes es llegeixen en desplegar-les.
- **El que canvia fora** (Obsidian, el gestor de fitxers…): les carpetes que l'arbre ja ha llegit (desplegades o plegades després) es tornen a llegir quan hi entra, en surt o hi canvia de nom alguna cosa, poc després de l'últim canvi (400 ms) i també en tornar a la finestra. Només s'hi afegeix i se'n treu el que ha canviat: el que és desplegat i la selecció es conserven. Les carpetes que no s'han llegit no es vigilen (no costen res). A Linux es vigilen amb el sistema (`QFileSystemWatcher`); a **Windows** no, perquè una carpeta vigilada no deixa moure les que la contenen, ni des d'Obsidian: es mira la data de cada carpeta llegida cada 2 s, només amb la finestra activa.
- **Formats coneguts**, per l'extensió sense distingir majúscules:
  - Notes: `.md`. S'obren a l'editor de Noto (vegeu *Notes del vault*, a sota).
  - PDF: `.pdf`.
  - Documents d'office: `.odt`, `.ods`, `.odp`, `.odg`, `.doc`, `.docx`, `.rtf`, `.xls`, `.xlsx`, `.ppt`, `.pptx`.
  - Imatges: `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.svg`, `.bmp`, `.tif`, `.tiff`, `.avif`, `.heic`.
  - Els PDF i les imatges s'obren al **panell de consulta** (vegeu *PDF i imatges al panell*, a sota), i els documents d'office, amb el programa del sistema; tots, només quan s'activen (doble clic o Retorn), no en passar-hi amb les fletxes.
- **PDF i imatges al panell** (`noto/ui/visor.py`, preferència `recerca/visor_intern`, encesa per defecte; Preferències → Recerca):
  - El panell mostra les pàgines una sota l'altra, ajustades a l'amplada del panell; −, + i Ctrl+roda (o Ctrl+−, Ctrl++) fan zoom, i *Amplada* (Ctrl+0) torna a ajustar-les. Una imatge no es fa més gran que la seva mida real en ajustar-la. La capçalera té el botó *Obre amb el programa del sistema*.
  - **La pàgina** (`visor.troba_pagina`): un PDF de més d'una pàgina té la caixa «pàg. [ ]». Diu on s'és: la primera pàgina que es veu almenys en un terç (de la pàgina o del panell, si és més alta). Si el PDF porta numeració impresa (`/PageLabels`: «Cover», «xii», «47»…), la caixa diu aquesta, amb la posició al costat, «(160 de 318)»; si no, el número de la pàgina, «de 318». Escriure-hi i prémer Retorn hi va i deixa la pàgina a dalt: primer es busca la numeració impresa (sense distingir majúscules; si es repeteix, la primera), i si no hi és, un número és la posició dins del fitxer; `#63` és sempre la posició. Si no es troba, el text queda seleccionat per tornar-lo a escriure. Esc ho deixa com era i torna al document. *Ves → Ves a la pàgina del PDF…* (`ves_a_pagina`, Ctrl+Alt+G) hi porta el teclat.
  - Els PDF es pinten amb **pypdfium2** (PDFium), només les pàgines que es veuen o hi són a prop; les que queden a més de tres pantalles es deixen anar. El fitxer es llegeix sencer a memòria i no es deixa obert (a Windows no es podria moure ni retirar). Les imatges, amb el que porta Qt: `.png`, `.jpg`, `.jpeg`, `.gif` (el primer fotograma), `.webp`, `.svg`, `.bmp`, `.tif` i `.tiff`, amb l'orientació de l'EXIF.
  - **Seleccionar i copiar el text d'un PDF** (`FontPdf`, `VisorPagines.selecciona`): arrossegant amb el ratolí (també d'una pàgina a una altra; si el ratolí surt del panell per dalt o per baix, el document s'hi mou), amb doble clic una paraula (lletres, xifres i `' ’ - · _`), amb triple clic la línia i amb Maj+clic s'allarga la selecció. Ctrl+A (o el botó dret → *Selecciona la pàgina*) selecciona la pàgina que es veu, i Ctrl+C (o *Copia*) la copia, quan el teclat és al visor. Les posicions són entre caràcters: un clic sense arrossegar no selecciona res, i fora del text compta el caràcter més proper (el de la mateixa línia, si n'hi ha). El text és el que dona PDFium: les línies, separades per `\n`; les pàgines, per un salt de línia; i la paraula partida a final de línia, sencera i sense el guionet. Un PDF escanejat sense capa de text, o una imatge, no en té.
  - **Cercar al panell** (`FontPdf.cerca`, `VisorPagines.mostra_cerca`; per al text, `PanellConsulta.mostra_cerca`): amb el teclat al panell, Ctrl+F obre la barra de cerca del panell (no la de l'editor), F3 i Maj+F3 van a la següent i l'anterior (tornant a començar), i Esc la tanca. Un capítol, una fitxa o una nota es cerquen com a l'editor (la mateixa barra, sense substituir: és de lectura). Un PDF es cerca a tot el document, amb les mateixes regles (majúscules, accents, paraula sencera, tipografia unificada): el text de cada pàgina és el de PDFium amb els salts de línia com un espai i la paraula partida a final de línia sencera (`visor.text_per_cercar`), i una coincidència no passa d'una pàgina a una altra. La coincidència es mostra com una selecció (es pot copiar o citar) i la barra diu «3 de 12 (pàg. 47)». La primera cerca llegeix el text de totes les pàgines; després es recorda mentre el PDF és al panell. Una imatge o un PDF sense text no tenen cerca.
  - **Cita a la nota** (`noto/nucli/cita.py`, `FinestraPrincipal.cita_a_la_nota`): amb text seleccionat en un PDF del panell i una nota del vault oberta a l'editor, Edita → *Cita el PDF a la nota* (Ctrl+Alt+Q, també al botó dret del visor) hi escriu la selecció com a cita, en un sol pas de desfer. Les línies del PDF s'ajunten amb un espai (una línia buida separa paràgrafs, amb `>` sol entre ells) i, després d'un `>` buit, la referència: `> — [[Fonts/Llibre.pdf#page=63|Llibre, p. 47]]`. `#page=` és la posició de la primera pàgina dins del fitxer (la que obre Obsidian); el text visible és el nom del PDF sense extensió i la numeració impresa (o la posició, si no n'hi ha), `p. 47-48` si la selecció passa d'una pàgina a una altra. El camí de l'enllaç és el que demana `newLinkFormat` (com en deixar un fitxer arrossegat). La cita va a la fi del paràgraf on és el cursor (no el parteix), amb una línia buida abans i després. Només a una nota del vault on és el PDF; si no, la barra d'estat diu per què.
  - Si no es pot mostrar (`.avif`, `.heic`, un PDF malmès o amb contrasenya, o sense pypdfium2), s'obre amb el programa del sistema i la barra d'estat ho diu. Amb la preferència apagada, s'obren sempre fora, com abans.
  - Com un document, es refresca quan el fitxer canvia (per la mida i la data, sense llegir-lo sencer), conservant on s'era, i es buida si el fitxer es retira a la paperera.
  - El menú contextual de l'arbre ofereix les dues coses: *Veure* (al panell de consulta, amb la icona de l'ull) i *Obre amb el programa del sistema*.
- Si el vault no hi és (un disc desconnectat), el grup ho diu i no s'hi pot obrir res; l'associació es conserva.
- **Notes del vault** (`vault.NotaVault`): un clic (o passar-hi amb les fletxes) l'obre a l'editor, com un capítol; el menú contextual també la pot posar al panell de consulta.
  - El **títol** és el nom del fitxer sense `.md`, com a Obsidian; no es mira `titol:` ni el primer `#`.
  - No és del projecte: **no compta** al manuscrit ni al diari, no surt a la cerca a tot el projecte ni a la llista de marques, i no té metadades de capítol.
  - Es desa com un capítol (desat automàtic o Ctrl+S, conflictes amb canvis externs, P3). Les **instantànies** (P4: la de la primera edició de la sessió, Ctrl+Alt+S, Ctrl+Alt+V, el que es descarta) van al `.versions/` **del vault**, amb el camí relatiu al vault i les regles de §9. Obsidian no mostra les carpetes que comencen per punt.
  - La **còpia de recuperació** i la **posició del cursor** es guarden com les del projecte, amb el vault com a arrel; en obrir el projecte, també s'ofereix recuperar les notes del vault.
  - Al **panell de consulta**: amb el menú contextual de l'arbre (*Veure*, en mode lectura), amb *Consulta un document…* (Ctrl+Maj+J, que també troba les notes del vault, igual que Ctrl+P) i amb Ctrl+Maj+clic sobre un enllaç.
- **Enllaços** (`vault.Index`):
  - **On es busquen**: des d'un capítol o una fitxa, primer al projecte (§6) i després al vault; des d'una nota del vault, primer al vault i després al projecte.
  - **Dins del vault**, com a Obsidian, sense distingir majúscules (però sí els accents): `[[nota]]` és `nota.md`, i un destí amb una extensió coneguda (`[[article.pdf]]`) és aquell fitxer. Primer el camí relatiu a la carpeta de la nota, després el camí des de l'arrel del vault i, si no, el nom del fitxer (o el final del camí, `[[sub/nota]]`) a qualsevol carpeta. Si n'hi ha més d'un, guanya el que comparteix més carpetes amb la nota, després el que té el camí més curt i després l'ordre natural. No es mira res que comenci per punt.
  - La llista de fitxers del vault es fa la primera vegada que cal i es refà quan un enllaç no es troba.
  - **Seguir-los**: Ctrl+clic (la mà apareix amb Ctrl sobre l'enllaç) o *Ves → Segueix l'enllaç* (`segueix_enllac`, Alt+Retorn) amb el cursor a l'enllaç o just després. Una nota, un capítol o una fitxa s'obren a l'editor (amb Maj, al panell de consulta); un PDF o una imatge, al panell de consulta (amb o sense Maj, i amb les regles de *PDF i imatges al panell*); els documents d'office, amb el programa del sistema. Al panell de consulta, Ctrl+clic també funciona.
  - **Secció i bloc** (`noto/nucli/seccions.py`): `[[nota#Títol]]` porta a la capçalera (ATX, `#` a `######`, fora de l'YAML i del codi) i `[[nota#^id]]`, al principi del paràgraf que acaba en ` ^id` (o del bloc d'abans, si `^id` va sol en una línia), amb la línia a dalt de la pantalla. Els títols es comparen sense majúscules, amb els espais plegats i sense els caràcters que Obsidian treu dels enllaços (`# | ^ : % [ ]`); `[[nota#A#B]]` és la B que ve després de la A (si no lliga, la primera B). Si la secció no hi és, la nota s'obre igualment i la barra d'estat ho diu.
  - **`[[#secció]]`** porta a la secció del mateix document, on es veu l'enllaç: a l'editor (i Alt+← hi torna) o al panell de consulta.
  - **La nota que falta**: si l'enllaç no porta enlloc, es pregunta si es vol crear. Amb vault, és una nota buida al vault, on la crearia Obsidian (`.obsidian/app.json`, `newFileLocation`): a l'arrel (el normal), a la carpeta de la nota d'on es ve (`current`) o a `newFileFolderPath` (`folder`); un destí amb camí (`[[carpeta/nota]]`) va des de l'arrel, i les carpetes es creen. Sense vault, és una fitxa del projecte (§11, es tria el grup). No es crea res si el destí té una extensió que no és `.md`, si algun tram comença per punt o si porta un caràcter que Windows no admet (`* " \ < > : | ?`).
- **Cerca** (`vault.Textos`; el panell de §16, àmbit *Al vault de recerca*, que només hi és si el projecte té vault): totes les notes (`.md`) del vault, sense les carpetes que comencen per punt, amb les regles de §16. La nota oberta es cerca amb el text de l'editor; les altres, amb el del disc, que es torna a llegir si n'ha canviat la mida o la data. Una nota que no és UTF-8 no es cerca. Els resultats van en ordre natural pel camí; obrir-ne un obre la nota a l'editor.
- **El menú del botó dret** de l'arbre (al vault i al projecte) va per conceptes, amb un separador entre cada un: obrir (a l'editor, al panell de consulta, amb el programa del sistema, *Mostra al gestor de fitxers*, *Obre un terminal aquí*), crear i canviar (*Nota nova…*, *Carpeta nova…*, *Canvia el nom…*; al projecte, *Capítol nou*, *Fitxa nova*, la plantilla, i després el títol i l'ordre), retirar, el vault del projecte i, al final, plegar i desplegar.
  - *Mostra al gestor de fitxers* (`noto/ui/gestor_fitxers.py`, `FinestraPrincipal.mostra_al_gestor`): el gestor de fitxers de l'escriptori a la carpeta on és el document, amb el document seleccionat (una carpeta del vault, seleccionada a la carpeta on és; des d'un grup, la carpeta del grup; des del grup Recerca, la del vault). A Linux, `org.freedesktop.FileManager1.ShowItems` (Nautilus, Dolphin…; al Flatpak, amb el permís `--talk-name=org.freedesktop.FileManager1`); a Windows, `explorer /select,`; a macOS, `open -R`. Si no es pot, s'obre la carpeta sense seleccionar-hi res, i si tampoc, es diu.
  - *Obre un terminal aquí* (`noto/ui/terminal.py`, `FinestraPrincipal.obre_terminal`): el terminal de l'escriptori a la carpeta del document (la mateixa carpeta, si és una carpeta; l'arrel del vault, des del grup Recerca; la del grup o la del projecte, des d'un grup). Es prova primer el de l'escriptori (`XDG_CURRENT_DESKTOP`: Konsole a KDE; Ptyxis, Consola o GNOME Terminal a GNOME…) i després els altres; a Windows, Windows Terminal, PowerShell o `cmd`, sempre amb una consola nova (`CREATE_NEW_CONSOLE`: Noto empaquetat no en té, i sense demanar-la PowerShell arrencaria sense finestra). Al Flatpak, el de l'ordinador, només si el paquet té permís per sortir-ne (`02 - Empaquetament.md`). Si no n'arrenca cap, es diu.
- **Crear i retirar** des de l'arbre (botó dret):
  - *Nota nova…* (també Ctrl+Maj+N amb la selecció dins del vault): una nota buida a la carpeta seleccionada (la del fitxer, si és un fitxer; l'arrel, si és el grup). El nom no porta `.md`, s'hi afegeix; pot portar subcarpetes (`a/b`), que es creen. No es crea si ja hi ha un fitxer amb el mateix nom (sense distingir majúscules), ni amb els noms que no valen (vegeu *La nota que falta*). S'obre a l'editor.
  - *Carpeta nova…*: una carpeta buida dins de la carpeta seleccionada (la del fitxer, si és un fitxer; l'arrel, si és el grup), que queda seleccionada (`vault.crea_carpeta`). El nom pot portar subcarpetes (`a/b`): les que ja hi són es fan servir i les altres es creen. Cada tram ha de complir les regles de *Canvia el nom…* (`nom_valid`), i no es crea si l'última ja hi és (sense distingir majúscules). Per esborrar-ne una, *Suprimeix…*.
  - *Suprimeix…* (també Supr): un fitxer o una carpeta, després de confirmar-ho, on ho fa Obsidian (`.obsidian/app.json`, `trashOption`): a la paperera del sistema (el normal, `system`) o a `.trash/` del vault (`local`), pel nom i amb `-2`, `-3`… si ja n'hi ha un. Si Obsidian els esborra del tot (`none`), Noto no: van a `.trash/` (P4); i si la paperera del sistema no es pot fer servir, també. Si el document obert hi era, es desa abans i es torna al document d'abans.
- **Moure** arrossegant a l'arbre (`vault.mou`, `FinestraPrincipal.mou_al_vault`): una nota, un altre fitxer o una carpeta es deixen sobre una carpeta del vault (o sobre el grup Recerca, que és l'arrel) i s'hi mouen al disc, amb el mateix nom. Deixar-los entre dues files o sobre un fitxer és deixar-los a la carpeta d'aquelles files. Mentre s'arrossega, una carpeta plegada on el cursor s'atura 0,7 s (`arbre.ESPERA_OBRE_MS`) s'obre (i es llegeix, si encara no s'havia llegit), perquè es pugui deixar en una subcarpeta.
  - **No es pot**: deixar-ho a la carpeta on ja és, una carpeta dins d'ella mateixa o d'una descendent, fora del vault (el Manuscrit, entre els grups) ni a una carpeta que comenci per punt; l'arbre no ho accepta. Si al destí ja hi ha un fitxer o una carpeta amb el mateix nom (sense distingir majúscules), no es mou i es diu. L'arrel del vault no es mou.
  - **Els enllaços** (`vault.enllacos_afectats`). Abans de moure, es resol cada enllaç de les notes del vault com ara i com quedaria (amb les regles d'`Index` i, per als Markdown, relatiu a la nota i després des de l'arrel). Els que portarien a un altre lloc o enlloc són els `[[carpeta/nom]]` i els enllaços Markdown relatius `[…](camí)` que hi porten o que surten d'una nota moguda, i els `[[nom]]` d'un nom repetit, on guanya el més proper. Un `[[nom]]` d'un nom únic es continua resolent pel nom, i moure tota una carpeta conserva el final dels camins (`[[Fonts/nota]]` continua trobant `Arxiu/Fonts/nota.md`): aquests no es toquen. No es miren les adreces (`https:`…), el codi ni els capítols i les fitxes del projecte.
  - **Reescriure'ls, com Obsidian**: si el vault té `alwaysUpdateLinks: true` a `.obsidian/app.json` (que només es llegeix, P6), es reescriuen sense preguntar; si no, es mostren amb com quedarien i es tria: *Mou i actualitza els enllaços* (el botó per defecte), *Mou sense actualitzar-los* o cancel·lar. Si n'hi ha cap que no es pot reescriure, es pregunta sempre.
  - **Com s'escriuen** (`newLinkFormat`): el més curt (`shortest`, el normal: el nom sol si porta al fitxer, i si no, el camí des de l'arrel), relatiu a la nota (`relative`, amb `../`) o des de l'arrel (`absolute`). Es comprova que el text nou hi porta; si no, es prova amb el camí des de l'arrel, i si tampoc, es deixa com és i es diu. Es conserven la `#secció`, el `^bloc`, el text visible (`|text`, també `\|` dins d'una taula), el `!` dels adjunts i el `.md`, si s'hi havia escrit; un enllaç Markdown conserva els `<…>` o la codificació (`%20`), i com que no es busca pel nom, el més curt és el relatiu a la nota.
  - **Abans de tocar** cada nota, se'n desa una còpia a `.versions/` del vault (P4), amb el camí nou. Només canvia el destí dels enllaços; la resta dels bytes (BOM, salts `\r\n`, també barrejats) es conserva. La nota oberta es canvia a l'editor, en un sol pas de desfer (Ctrl+Z), i es desa. Si una nota no es pot escriure (ha canviat al disc, no és UTF-8…), es diu i es continua amb les altres; el fitxer ja s'ha mogut.
  - **El document obert** (o una nota de dins d'una carpeta moguda) es desa abans (o es pregunta, sense desat automàtic) i continua obert al lloc nou: el camí de la nota, la còpia de recuperació, la posició del cursor (`posicions.json`), l'historial enrere i endavant, el que es vigila i el panell de consulta (també un PDF o una imatge) segueixen el fitxer. Les **instantànies** antigues es queden al `.versions/` on eren, amb el camí d'abans; les noves van amb el camí nou.
  - L'arbre torna a llegir la carpeta d'origen i la de destí, conserva el que era desplegat (també dins d'una carpeta moguda), i desplega el destí perquè s'hi vegi el que s'hi ha deixat. La selecció queda en el que s'ha mogut (o canviat de nom), al lloc nou, encara que el document obert sigui un altre: no es torna a la carpeta on es treballava.
  - **L'arbre** selecciona sempre el document que s'obre, també per un enllaç o per l'historial; si és una nota del vault, se'n despleguen les carpetes.
  - **Enrere i endavant** (`enrere`, Alt+←; `endavant`, Alt+→): cada vegada que es canvia de document a l'editor (per un enllaç, l'arbre, la paleta…) s'apunta el document d'on se surt i la posició del cursor, fins a 100. Obrir-ne un altre buida l'endavant. Un document que ja no és al disc se salta. A la barra d'eines, els botons `<` i `>` (al costat del lateral esquerre, com a Obsidian) fan el mateix i estan apagats si no hi ha on anar; mantenir-los premuts o el botó dret mostren la llista, el més recent a dalt, i triar-ne un hi va d'un sol cop (els del mig passen a l'altra llista, com si s'hi hagués anat pas a pas).
- **Canviar el nom** (`vault.canvia_nom`, `FinestraPrincipal.canvia_nom_al_vault`; botó dret → *Canvia el nom…*, o F2 amb la selecció al vault, la drecera de *Canvia el títol*): d'una nota, un altre fitxer o una carpeta, a la mateixa carpeta. És un cas de moure, i en fa tot el que hi ha a sobre: els enllaços, la pregunta (*Canvia el nom i actualitza els enllaços*, *Canvia el nom sense actualitzar-los* o cancel·lar; sense preguntar amb `alwaysUpdateLinks`), les còpies a `.versions/`, la nota oberta a l'editor (un sol pas de desfer) i el que segueix el fitxer.
  - **El nom** es demana sense l'extensió (`Llibre`, no `Llibre.md`), i l'extensió es conserva (`vault.nom_amb_extensio`); si s'escriu amb l'extensió, no es repeteix. Una carpeta, amb el nom sencer. Deixar-lo igual no fa res.
  - **No es pot** (`vault.nom_valid`, i es diu): un nom buit, que comenci o acabi per punt, amb `/` o `\` (no es mou de carpeta), amb els caràcters que Windows no admet (`* " < > : | ?`) o amb els que trenquen un enllaç (`# ^ [ ]`); ni si a la carpeta ja hi ha un fitxer o una carpeta amb el mateix nom, sense distingir majúscules. Canviar només les majúscules sí que es pot. L'arrel del vault no en canvia. Moure no mira el nom: un fitxer que ja es diu amb `#` es pot moure.
  - **Els enllaços**: a diferència de moure, un `[[nom]]` d'un nom únic ja no es troba, i es reescriu amb el nom nou (`[[Llibre#Cap|el llibre]]` → `[[Obra#Cap|el llibre]]`; `![[foto.png|200]]` → `![[retrat.png|200]]`). Una carpeta: els camins que hi passen (`[[Fonts/sub/foto.png]]`) i els Markdown relatius. Canviar només les majúscules no en toca cap (es continuen trobant). Com en moure, no es miren els capítols i les fitxes del projecte.
- **Enllaçar arrossegant** (`vault.enllac_a`, `FinestraPrincipal.enllac_per_deixar`): un fitxer del grup Recerca (una nota, un PDF, una imatge…, no una carpeta) arrossegat de l'arbre fins a l'editor hi escriu `[[…]]` on es deixa, en un sol pas de desfer. Només si el document obert és una nota del mateix vault; a un capítol o a una fitxa, l'editor no ho accepta. El camí segueix `newLinkFormat`, com en moure (el més curt si porta al fitxer, i si no, des de l'arrel); una nota va sense `.md` (`[[Llibre]]`), els altres fitxers amb l'extensió (`[[foto.png]]`, sense `!`). Si es deixa en una línia amagada (la separació entre dos paràgrafs, §4 bis), va al final del paràgraf de davant; a la capçalera plegada, just després.

## 20. Idees

`noto/nucli/idees.py` i la finestra emergent `noto/ui/idees.py`. *Idea nova…* (`nova_idea`, Ctrl+Alt+I), als menús Edita i Projecte i a la barra, i el menú del botó dret de l'editor i del panell de consulta: *Crea una idea…* o, amb text seleccionat, *Crea una idea amb aquest text…*. **No és de Fàbula** (a Fàbula, l'eina encara no hi és), però el que escriu és una fitxa normal: Fàbula la mostra en un grup més.

- **On va**: una fitxa al grup `idees/` (la carpeta es crea amb la primera idea; un projecte nou no la porta, com els de Fàbula), amb el nom fet del títol (§8). La fitxa no s'obre: es continua on s'era, i la barra d'estat diu on s'ha desat. L'arbre la mostra al grup *Idees*, entre *Notes* i *Recerca*.
- **La finestra** s'obre amb el que ja se sap: la **font** (el document del panell de consulta, si el focus hi és, o el de l'editor), la **secció** (la capçalera `#`…`######` sota la qual és el principi de la selecció o el cursor, amb les regles de §19; la del títol del document no compta), la **pàgina** (la d'un PDF del panell, amb la numeració impresa si en té, §19), la **cita** (el text seleccionat) i el **capítol** (el del document, si és un capítol). Tot es pot canviar; s'escriu la idea i, si es vol, el títol i les etiquetes (separades per comes). Sense títol, es fan servir les vuit primeres paraules de la idea o, si no n'hi ha, de la cita, sense el marcatge; una idea sense res no es pot desar.
- **La font i el capítol** van com a enllaços d'Obsidian, entre cometes (§2): `font: "[[…]]"`. El nom és el títol per a un capítol o una fitxa (§6), el nom del fitxer sense `.md` per a una nota del vault, i el nom amb l'extensió per a un PDF o una imatge, com els enllaça Obsidian.
- **La plantilla** (§11) és `plantilles/idea.md` si el projecte en té (Projecte → *Edita la plantilla* → *Idea* la hi copia) i, si no, la de fàbrica:

  ```
  ---
  tipus: idea
  data: {{data}}
  font:
  seccio:
  pagina:
  capitol:
  utilitzada: no
  etiquetes: []
  ---

  # {{titol}}

  {{cita}}

  {{text}}
  ```

- **Com s'omple**: a més de `{{titol}}` i `{{data}}` (§11), els camps de la capçalera `font`, `seccio`, `pagina`, `capitol` i `etiquetes` que **la plantilla té** reben el seu valor (les etiquetes s'afegeixen a les que ja hi posa la plantilla); un camp que la plantilla no té no s'hi afegeix, i un de buit es queda buit, per omplir-lo després. Al cos, `{{cita}}` és la cita amb `> ` a cada línia i `{{text}}`, la idea. Si un d'aquests dos no té valor, la seva línia se'n va (amb la línia buida que la segueix); si la plantilla no el té i hi ha valor, va al final del cos. Una fitxa nova del grup feta amb Ctrl+Maj+N passa per les mateixes regles, sense valors.
- **`utilitzada`**: es canvia a mà, com qualsevol metadada. Com el `tancat` de Fàbula, només `si` vol dir que sí.

## 21. Composició

Visualitza → *Desa la composició* (`desa_composicio`, Ctrl+Alt+K) i *Restaura la composició* (`restaura_composicio`, Ctrl+Alt+J), també a la barra d'eines: per anar d'un document a un altre i tornar de pressa a una manera de treballar.

- **Què es desa**: el document obert a l'editor (un capítol, una fitxa o una nota del vault), amb el cursor i el primer caràcter que es veia; el panell de consulta (el document, si es veu i on s'és: el primer caràcter que es veia d'un text, o la pàgina, la part de la pàgina i el zoom d'un PDF o una imatge); les mides dels divisors (els laterals, l'editor i el panell) i on és el panell (a un costat o a sota, abans o després de l'editor).
- **On**: a `posicions.json` (la carpeta de dades de Noto, no el projecte, P3), una per projecte; desar-ne una altra la substitueix. Si es mou o es canvia el nom d'un fitxer del vault (§19), la composició el segueix.
- **Restaurar-la** obre el document (el d'abans es desa, com sempre), hi posa el cursor i el desplaçament, torna a posar el panell com era (també amagat, si ho era) i les mides. El que ja no hi és es deixa com està, i la barra d'estat ho diu.

## 22. Portar la recerca al projecte

`noto/nucli/portar.py` i el diàleg `noto/ui/portar.py`. Botó dret sobre una nota del vault (§19) → *Porta al projecte…*, o arrossegar-la sobre un grup del projecte (o sobre una fitxa o un capítol del grup). **Es copia, no s'enllaça**: el resultat és del projecte i no depèn del vault. **No és de Fàbula** (pendent de valorar, `00 - Principis.md`, §7, 2026-11-30).

- **Què**: una nota `.md` del vault, sencera (si és oberta a l'editor, amb el text de l'editor). Ni PDF ni imatges ni carpetes.
- **On va**: al grup que es tria al diàleg (arrossegant, el grup on anirà es marca sencer, amb el color de selecció): Manuscrit (un capítol nou al final) o un grup de fitxes (`personatges`, `llocs`, `notes`, `idees` o un que ja tingui el projecte; la carpeta es crea si cal). Es proposa pel nom de la primera carpeta de la nota dins del vault, sense accents ni majúscules: `Persones`, `Persona`, `Personatges` → `personatges`; `Llocs`, `Lloc` → `llocs`; una carpeta amb el nom d'un grup del projecte, aquell grup; la resta, `notes`. Arrossegant, el grup és on s'ha deixat. La tria es recorda per a la carpeta mentre la finestra és oberta.
- **El títol**: el nom de la nota. Si té una sola coma (`Barentsdr van der Maes, Barbertje`), es proposa a l'inrevés (`Barbertje Barentsdr van der Maes`). Es pot canviar.
- **La fitxa o el capítol** es fan amb la plantilla del grup (§11), com si es creessin amb Ctrl+Maj+N, i el text de la nota va a `{{text}}` o, si la plantilla no el té, al final.
- **La capçalera**: `origen:` amb el camí de la nota dins del vault (`Persones/Barentsdr van der Maes, Barbertje.md`), sempre, encara que la plantilla no el tingui (és text, no un enllaç). `alies` i `etiquetes`, si la plantilla els té, reben els `aliases` i els `tags` de la nota (sense `#`). A `personatges`, `naixement` i `mort` (§18 bis) reben les dates de la nota (`portar.dates_de_vida`), al lloc de la plantilla o, si no les té, al final: la primera clau de `CLAUS_VIDA` que hi és (comparades com `slug`: `naixement`, `data de naixement`, `nacimiento`, `born`, `birth date`…; `mort`, `defunció`, `muerte`, `death`, `died`…) i comença amb `AAAA`, `AAAA-MM` o `AAAA-MM-DD` vàlida (la resta, com l'hora, se'n va; també dins de `[[…]]`, com un enllaç a una nota diària). Una nota sencera, no un fragment. La resta de la capçalera de la nota no es porta.
- **El text** es copia tal com és, amb aquests canvis, fora dels blocs de codi:
  - La línia `# títol` del principi, si és el nom de la nota o el títol nou, se'n va: la plantilla ja posa el seu.
  - `[[destí]]`, `[[destí#secció]]` i `[[destí|text]]` es tornen el text que es llegeix (§6): `text` si n'hi ha, i si no, `destí` (o `secció`, en un `[[#secció]]`).
  - `![[foto.jpg]]` (una imatge, §19) es torna `(imatge: foto.jpg)`, només el nom; el fitxer no es copia. Un altre adjunt (`![[nota]]`, `![[llibre.pdf]]`) es torna el seu nom, com un enllaç.
  - Els enllaços de Markdown a fitxers, `[text](camí)` i `![text](camí)`, igual: `text` i `(imatge: nom)`. Els que porten a una adreça (`https:`, `mailto:`…) es queden.
- **Si ja s'ha portat** (una fitxa o un capítol amb el mateix `origen:`) o al grup ja hi ha una fitxa amb el mateix títol, es pregunta: fer-ne una de nova o, si és una fitxa, afegir el text al final de la que hi ha (amb una línia buida abans; si és oberta a l'editor, s'hi afegeix i es pot desfer). La fitxa que ja hi és no canvia de capçalera.
- Després s'obre a l'editor el que s'ha creat o canviat.
- **Un fragment**: amb text seleccionat en una nota del vault, a l'editor o al panell de consulta, el botó dret ofereix *Porta la selecció al projecte…*. El mateix diàleg, però la llista del títol porta les fitxes del grup: si el títol és el d'una que ja hi és, el fragment s'hi **afegeix al final** sense preguntar (el diàleg ho diu: «S'afegirà al final de…»); si no, es fa una fitxa (o un capítol) nova, amb `origen:`. El fragment perd els enllaços i les imatges com la nota sencera, però no es mira si té capçalera o títol. **No s'obre res**: es continua llegint on s'era, i la barra d'estat diu on ha anat. Si la fitxa és oberta a l'editor, s'hi afegeix allà (es pot desfer); si no, al disc (el primer desat de la sessió en fa la instantània, P4).


## 23. Cerca a Internet

`noto/nucli/cerca_web.py`. Amb text seleccionat a l'editor, al panell de consulta o en un PDF del visor (§19), el botó dret porta el submenú *Cerca a Internet*, amb un cercador per entrada. El triat s'obre amb el navegador del sistema. No toca cap fitxer i no és de Fàbula.

- **Què es cerca**: la selecció, amb els espais, les tabulacions i els salts de línia (també entre paràgrafs o pàgines) tornats un sol espai. Es cerca tal com és, amb la marca de Markdown que hi hagi. Si passa de 300 caràcters, es talla per l'última paraula que hi cap. Si no queda res, no hi ha submenú.
- **Els cercadors**: Preferències → Recerca, una línia per cercador, `Nom = adreça`, on `%s` és el lloc del text (codificat per a una adreça: `l'àvia` → `l%27%C3%A0via`). Es parteix pel primer `=`, i l'adreça en pot portar d'altres (`?q=%s&lang=ca`). Es deixen estar les línies buides, les que comencen amb `#`, les que no tenen nom i les que no són `http`/`https` amb `%s`; un nom repetit (sense mirar majúscules) es queda amb el primer. Surten en l'ordre en què s'han escrit. Sense cap cercador vàlid, no hi ha submenú.
- **De fàbrica**: DuckDuckGo, Google, Google Llibres, Viquipèdia, Wikipedia en anglès i Viccionari. El botó *Torna als cercadors de fàbrica* els torna a posar.
- Es desa a `[recerca] cercadors` de `noto.ini`.

## 24. Vista de lectura

`noto/nucli/lectura.py` i `noto/ui/lectura.py`. El panell de consulta (P7) té dos modes per a un document de text: el text tal com és al fitxer i la **lectura**, el document formatat com es llegirà. El botó de la capçalera del panell canvia el mode del que s'hi veu; la seva icona mostra el mode d'ara (una pàgina formatada o un `#`, el Markdown del fitxer) i el consell diu què fa el clic. Les icones separen els tres conceptes: el llibre és el panell de consulta, l'ull és *Veure* i la pàgina és el mode. Visualitza → *Panell de consulta en mode lectura*, en marcar-lo, obre el panell amb el document de l'editor, formatat; en desmarcar-lo, torna al text del fitxer. *Veure* (Ctrl+Alt+L, identificador `llegeix_document`; també al menú del botó dret de l'editor, al de l'arbre i a la barra del document, amb la icona de l'ull) hi posa el document de l'editor en mode lectura. A l'inrevés, *Obre a l'editor* (identificador `obre_consulta_a_editor`: botó de la capçalera del panell, botó dret del panell en tots dos modes i Visualitza) obre a l'editor el capítol, la fitxa o la nota del panell; només hi és si el panell mostra un document de text que no és el de l'editor (un PDF o una imatge no). El mode es recorda (`finestra/consulta_lectura` de `noto.ini`). Com el panell, llegeix el fitxer del disc (el que s'edita, en desar-lo) i no hi toca res. Els PDF i les imatges es veuen igual en els dos modes.

**Desplaçar junts.** Quan el panell mostra el mateix document de text que l'editor (no un PDF ni una imatge), es desplacen junts, en tots dos modes i en tots dos sentits: a dalt de tot de l'un hi ha el mateix paràgraf que a dalt de l'altre. Els paràgrafs s'aparellen per les primeres paraules (en minúscula i sense marques), perquè el panell pot mostrar el fitxer del disc (sense els canvis per desar) o la lectura (sense capçalera, comentaris ni marques); un paràgraf sense parella (la capçalera, un comentari, un de nou) es pren per l'anterior que en té. Des del panell, només quan l'usuari hi és (el ratolí o el teclat): un refresc del fitxer no mou l'editor. Si l'editor ha canviat (s'hi escriu), el panell el segueix quan s'atura (300 ms): refer l'aparellament costa ~50 ms en un llibre sencer d'un sol fitxer. Visualitza → *Desplaça junts l'editor i el panell* (identificador `sincronitza_consulta`; botó de la cadena a la capçalera del panell, visible només amb el mateix document) ho activa o desactiva; per defecte, activat, i es recorda (`finestra/consulta_sincronitzada`). `noto/ui/sincronia.py`.

- **Un capítol** es veu com quedarà compilat (§13), amb les opcions per defecte: el títol del capítol com a `#`, les escenes separades per una ratlla, les marques de revisió acceptades, sense comentaris ni notes `%% %%`, els enllaços com a text, sense els adjunts `![[…]]` i els paràgrafs de la manera automàtica.
- **Una fitxa, una nota del vault o `projecte.md`**: la mateixa neteja, sense escenes (un `###` és un títol). El títol (`titol:` o, al vault, el nom del fitxer) va a dalt com a `#` si el cos no comença amb una capçalera `#`. Els adjunts `![[…]]` es veuen com a `(imatge: nom)`, com en portar (§22). Els enllaços `[[…]]` **es poden seguir**: un clic obre el destí al mateix panell, en lectura (amb `#secció`, a la capçalera; un bloc `#^id` no es pot trobar a la lectura i se n'avisa); Ctrl+clic l'obre a l'editor. On porta, com a l'editor (§6, §19).
- **Historial del panell**: cada enllaç seguit al panell (en lectura o, amb Ctrl+Maj+clic, al text del fitxer; també un `[[#secció]]` del mateix document) hi apunta d'on es venia: el document i, del text, el cursor i el desplaçament dels dos modes. *Enrere* hi torna, al mateix lloc, i *Endavant* desfà l'últim Enrere; un enllaç nou buida Endavant. Amb el teclat al panell, Alt+← i Alt+→ (les tecles del sistema) i els botons laterals del ratolí són els del panell, no els de l'editor. Els botons ← → de la capçalera només hi són quan hi ha historial. Els documents que ja no hi són se salten. És de la sessió: es buida en obrir o tancar un projecte, i com a molt guarda els 100 últims (identificadors `consulta_enrere`, `consulta_endavant`).
- **Notes al peu** (§15): la marca es torna un número en superíndex, i les notes van al final, després d'una ratlla, en una llista numerada per l'ordre en què se citen (una nota citada dues vegades té un sol número). Una marca sense definició es deixa com és.
- **Codi**: el codi en línia i els blocs de codi no es toquen.
- **Aspecte**: la lletra i l'amplada de columna de l'editor (Preferències), un interlineat del 135 % i els colors del tema (la paleta). El Markdown el converteix Qt (`QTextDocument.setMarkdown`, CommonMark amb taules, ratllat i llistes de tasques de GitHub).
- **Cercar-hi** (Ctrl+F i F3 amb el teclat al panell): com al mode del fitxer (§16, sense substituir), però en el text que es veu, sense els signes de Markdown ni el que la lectura treu. Cada mode té la seva barra de cerca, i canviar de mode tanca la que hi havia: cercaven en textos diferents.
- **Anar a una escena** (2026-12-06; *Veure* o *Consulta al panell* sobre una escena de l'arbre o de l'outliner): la lectura no té els títols de les escenes (són separadors), així que s'hi va pel text, com quan es desplacen junts: el primer paràgraf de l'escena que té parella a la lectura (`sincronia.correspon_endavant`) es posa a dalt, amb el separador de sobre, si n'hi ha. Una escena sense cap paràgraf que s'hi trobi deixa la lectura on era.
- **Imatges** (2026-12-06): un adjunt `![[…]]` d'una imatge que es troba (§6 bis, la mateixa resolució) es veu a la lectura, també en un capítol (on la compilació el treu, §13), al seu lloc del text i amb les mateixes mides: la natural o la demanada (`|200`, `|200x100`), mai més ampla que la columna ni més alta que el 60 % del panell. Si no es troba, o no és una imatge, un capítol el treu (com la compilació) i una fitxa o una nota en mostra `(imatge: nom)` (§22). Les imatges no es tornen a llegir mentre el document no canvia.

## 25. Aparicions d'una fitxa

`noto/nucli/aparicions.py` i el panell `noto/ui/aparicions.py`, al lateral esquerre (botó dret sobre una fitxa de l'arbre → *On surt al manuscrit…*, o Projecte → *On surt la fitxa…*, Ctrl+Alt+U, amb la seleccionada o l'oberta). Només llegeix. Diu on surt un personatge, un lloc o qualsevol altra fitxa al **manuscrit**, amb el text que és a memòria (el que no s'ha desat també hi compta, §16).

- **Unitats**: cada escena (§5) i el preàmbul del capítol, si té text o si el capítol no té escenes (aleshores el preàmbul és el capítol sencer). En l'ordre del manuscrit.
- **Per les metadades**: `pov`, `lloc` i cada nom de `personatges` d'una escena, amb l'herència del capítol (§5): una escena que no diu `pov` pren el del capítol, i es marca com a *heretat*. El preàmbul pren les del capítol només si el capítol no té escenes. Un valor és de la fitxa si porta on portaria `[[valor]]` (§6: el nom del fitxer, el títol o un àlies, sense majúscules ni accents).
- **Pels enllaços**: els `[[…]]` del text que porten a la fitxa.
- **Per les mencions**: el títol i els àlies de la fitxa al text, com a paraula sencera i sense distingir majúscules ni accents (les regles de la cerca, §16). No compten les de la capçalera, el codi, els comentaris HTML (les metadades d'escena incloses), les notes `%% %%` ni les que són dins d'un enllaç (ja compten com a enllaç). Si un àlies és dins d'un altre nom (`Anna` dins d'`Anna Puig`), es compta una sola vegada.
- **Resum**: quantes unitats i en quants capítols, i en quantes és el POV.
- **Saltar-hi**: a la primera menció o enllaç de la unitat; si només hi és per les metadades, al títol de l'escena (o a l'inici del capítol).
- **Encara no**: les aparicions a les altres fitxes i al vault de recerca.

## 26. Línia temporal

`noto/nucli/cronologia.py` i l'outliner (`noto/ui/outliner.py`, botó *Línia &temporal*). Només llegeix. Les mateixes regles que Fàbula (`fabula/timeline.c`, `timeline_build`; a Fàbula, l'acció de la línia temporal de la vista del projecte), contrastades el 2026-12-06:

- **Unitats**: cada escena del manuscrit i, si un capítol no en té, el capítol. Es numeren en l'ordre del text.
- **Data**: la metadada `data` de l'escena o, si no en diu, la del capítol (§5). `AAAA`, `AAAA-MM` o `AAAA-MM-DD` és un interval de dies: tot l'any, tot el mes o el dia. Una data que no s'entén (o un dia que no existeix, com el 30 de febrer) es marca com a no vàlida i va amb les que no en tenen. Noto entén també les formes de §5 bis (Fàbula no: hi divergeix).
- **Ordre**: primer les que tenen data, per l'inici de l'interval; si comencen el mateix dia, primer la que acaba abans (`1936-07-01` va abans que `1936-07`); si és igual, en l'ordre del text. Al final, les que no tenen data (o no vàlida), en l'ordre del text.
- **Salt enrere** (↶): seguint el text, una unitat datada que s'acaba abans de l'inici més tardà de les anteriors. És on el lector torna enrere en el temps (un record, un flashback).
- **Resum**: quantes tenen data, quantes no, i quants salts enrere.
- A l'outliner (el botó *Línia temporal*, a sota de la taula), la línia temporal és una llista plana (una fila per unitat, amb el capítol i l'escena al títol), amb les mateixes columnes, filtres i edició. *Ordre del manuscrit* torna a l'arbre.

## 27. Escenes i capítols: crear, moure, dividir i unir

*Regles del 2026-12-06, escrites abans del codi i decidides amb l'usuari. Primera fase (feta el mateix dia): les operacions dins del document. Segona (també el 2026-12-06): les que van entre fitxers.* `noto/nucli/escenes_ops.py` (sense Qt; `nova`, `divideix`, `mou`; entre fitxers, `mou_a_capitol`, `divideix_capitol`, `uneix`, `fes_explicites`; els enllaços, `planifica_enllacos` i `reescriu_enllacos`) i la interfície: menú Projecte → *Escenes*, botó dret de l'arbre, de l'outliner i de l'editor (`FinestraPrincipal.escena_nova`, `divideix_escena`, `mou_escena`; entre fitxers, `mou_escena_a_capitol`, `divideix_capitol`, `uneix_capitol`). Sobre què actuen (`_escena_seleccionada`): si el focus era a l'editor abans d'obrir el menú, l'escena del cursor; si no, la fila de l'outliner o de l'arbre. Un capítol que no és l'obert s'obre abans; un de tancat, no es toca.

**Què fa Fàbula** (contrastat el 2026-12-06 amb `fabula/fview.c` i Phileas, `src/outline.c`): Fàbula no té cap operació sobre escenes. Reanomenar o moure una escena ho deixa a Phileas («Les escenes es mouen a Phileas, Alt+↑/↓ a l'esquema»), que intercanvia dos blocs de línies del mateix nivell dins de la mateixa secció pare (`outline_move`), sense sortir del fitxer, i deixa al final les línies buides del final del document. Fàbula tampoc no divideix ni uneix capítols. Per això aquí no hi ha res a imitar més enllà de Phileas: el que diu aquesta secció és de Noto, i el resultat ha de ser un projecte que Fàbula llegeixi igual (§5, §11).

**Un bloc d'escena** és del `###` fins al `###` següent o fins al final del capítol (§5), amb la línia de metadades a dins. El preàmbul no és cap escena i no es mou (només en unir capítols, §27). Les línies buides del final del document no formen part de l'última escena (com a Phileas): s'hi queden.

**Separació**: en posar un bloc darrere d'un altre, si el text d'abans no acaba amb una línia buida, se n'hi afegeix una (§4 bis), perquè el `###` no quedi enganxat al paràgraf anterior. No es toca res més del text dels blocs (P3).

**Dins del document obert** (una sola operació de desfer, Ctrl+Z, com les metadades, §12):

- **Escena nova…**: demana el títol i escriu `### Títol` després de l'escena on és el cursor (al final del capítol, si és l'última; si el cursor és al preàmbul, abans de la primera escena). El cursor queda a la línia buida de sota, a punt d'escriure. Sense metadades: el comentari es crea quan se'n posa alguna (§12).
- **Divideix l'escena aquí…**: demana el títol i escriu `### Títol` davant del paràgraf on és el cursor. Si el cursor és al preàmbul, és la primera escena. No es pot fer al primer paràgraf d'una escena (ja és l'inici) ni dins d'una llista, una cita, una taula o el codi.
- **Mou l'escena amunt / avall** dins del capítol: intercanvia el bloc amb el del costat, com Phileas. La primera no puja per sobre del preàmbul.

**Entre fitxers** (s'escriuen fitxers: abans, una instantània de cada un, §9; P4. No es desfà amb Ctrl+Z, sinó amb les instantànies. Si hi ha canvis sense desar, primer es desen. Un capítol tancat no es toca: s'ha d'obrir abans, com a les operacions dins del document. Totes pregunten abans: el capítol de destinació, el títol o una confirmació. Si s'escriuen dos fitxers, primer el de destinació: si el segon fallés, l'escena quedaria repetida, no perduda):

- **Mou l'escena a un altre capítol…**: tria el capítol de la llista i hi va al final (darrere de l'última escena). Mou l'escena amunt/avall, si és la primera o l'última, després de preguntar-ho, passa al final del capítol anterior o al començament de les escenes del següent (després del preàmbul).
- **Divideix el capítol en aquesta escena…** (a l'escena del cursor o de la fila): demana el títol del capítol nou (de partida, el de l'escena) i hi passen aquella escena i les següents. El capítol nou va just darrere (prefix entre els dos, §11), amb `id:` nou i la capçalera del de l'origen menys `sinopsi`, `objectiu` i `tancat`, amb `id` i `titol` nous al mateix lloc (de manera que les escenes hereten el mateix que abans). Si el de l'origen tenia títol `#`, el nou també. No es pot fer a la primera escena d'un capítol sense preàmbul: seria tot el capítol (n'hi ha prou de canviar-li el títol).
- **Uneix amb el capítol següent…**: les escenes del següent passen al final d'aquest. El seu preàmbul, si té text, es torna una escena amb el títol del capítol. El títol `#` no hi passa. El fitxer del següent va a la paperera (§9), mai no s'esborra. Les metadades que les escenes del següent heretaven es fan explícites respecte d'aquest capítol.

**Metadades heretades en canviar de capítol** (decidit el 2026-12-06): l'escena no canvia de POV, lloc, data, personatges ni estat sense voler-ho. Els camps que heretava i que el capítol nou té diferents (o no té) s'escriuen al comentari de l'escena amb el valor d'abans (§5, §12). La sinopsi no, perquè la del capítol no és la de l'escena.

**Tecles** (decidit el 2026-12-06): Alt+Maj+↑/↓ (avui, *Mou el capítol amunt/avall*, identificadors `mou_amunt`, `mou_avall`, que no canvien) mouen l'escena quan la selecció de l'arbre o de l'outliner és una escena, o quan el focus és a l'editor i el cursor és dins d'una escena. El text del menú passa a *Mou amunt / avall*. Escena nova i Divideix l'escena, sense tecla de partida (la paleta les troba).

**Enllaços** (2026-12-06; `escenes_ops.reescriu_enllacos`): un `[[capítol#escena]]` (§19, seccions) que porta a una escena que canvia de capítol es reescriu perquè hi continuï portant, a tots els capítols i fitxes del projecte (el vault no: és fora del projecte). Només canvia el destí d'abans del `#`; la secció i el text de després de `|` es queden com són, i un adjunt `![[…]]` continua sent-ho.

- **Quins**: els que porten a una escena que es mou, sigui escrivint el capítol (pel títol, el nom del fitxer o un àlies) o, dins del mateix capítol, `[[#escena]]`. Es reconeix l'escena per l'última part de la secció, com quan se segueix l'enllaç (§19). En unir capítols, tots els que porten al capítol que desapareix: amb secció, al capítol que queda; sense, a l'escena feta del preàmbul (si n'hi ha) o al capítol.
- **El destí nou**: el títol del capítol on va l'escena; si l'enllaç escrivia el nom del fitxer, el nom del fitxer nou; si el títol porta a un altre document (dos amb el mateix títol), el nom del fitxer. Un `[[#escena]]` que va amb l'escena (és dins de les escenes que es mouen i porta a una altra que també es mou), o que és al capítol de destinació, es queda sense destí.
- **Dins de les escenes que es mouen**, un `[[#altra]]` cap a una escena que no es mou passa a dur el títol del capítol d'on venia, perquè continuï portant-hi.
- Un bloc `#^id` no es toca: no se sap si va amb l'escena.
- Els fitxers que canvien només per un enllaç es desen amb la seva instantània, com els altres (§9). Un **capítol tancat** no es toca: els seus enllaços es queden com eren, i abans es pregunta si es vol fer igualment. Després, la barra d'estat diu quants se n'han reescrit.

## 28. Mencions d'un document

`noto/nucli/mencions.py` i el panell `noto/ui/mencions.py`, al lateral dret (2026-12-11: un dels panells de la barra del lateral dret, `noto/ui/lateral_dret.py`, amb el de metadades; abans era al lateral esquerre). El panell segueix el document obert (2026-12-11, demanat per l'usuari; `_segueix_document`, `ESPERA_MENCIONS_MS` després d'obrir-lo, sense tornar a mirar el vault: 30–110 ms amb el llibre gran i 3.000 notes), llevat dels que s'obren des del mateix panell (`_obrint_mencio`), perquè es puguin recórrer les mencions d'un document. El botó ↻ hi torna i torna a mirar el vault; el botó de la barra, si el panell encara no té cap document, hi posa l'obert (Projecte → *Mencions del document…*, Ctrl+Alt+B, identificador `mencions`, amb el seleccionat a l'arbre o l'obert; botó dret sobre un document de l'arbre o una nota del vault → *Mencions…*). Com el panell *Backlinks* d'Obsidian (2026-12-11, demanat per l'usuari). Es llegeix el text que és a memòria (l'obert, el de l'editor), de tot el projecte (capítols, fitxes, `projecte.md`) i de totes les notes del vault (§19); el document mateix no compta.

- **Enllaços**: els `[[…]]` (també els adjunts) que porten al document amb les regles de `FinestraPrincipal.destinacio`: des del projecte, primer el projecte (§6) i després el vault; des d'una nota del vault, al revés i relatiu a la nota.
- **Mencions sense enllaç**: el títol o un àlies (`alies`, `aliases`; d'una nota del vault, el nom del fitxer) com a paraula sencera, sense majúscules ni accents, al cos (no a la capçalera), fora dels enllaços, del codi i dels comentaris (les zones de §14). Els noms llargs primer i sense encavalcar-se, com a §25. D'un fitxer que no és una nota (un PDF, una imatge), només els enllaços.
- **Ordre**: els documents del projecte en l'ordre de l'arbre i després el vault en ordre natural; dins de cada document, pel text. Se'n mostren fins a 1.000 de cada classe (el recompte és sencer).
- **Convertir en enllaç** (botó dret: una menció, les d'un document o totes; si n'hi ha més d'una, es pregunta, `pregunta_enllaca_mencions`): `[[menció]]` si ja porta al document; si no, `[[títol|menció]]`, `[[nom del fitxer|menció]]` o, per a una nota del vault, `[[nom|menció]]` o el camí des de l'arrel, el primer que hi porti. El document obert es canvia a l'editor, en un sol pas de desfer; els altres, al fitxer, si encara hi diu el mateix: un capítol amb una instantània al primer desat (P4), una nota del vault amb una còpia a `.versions/` del vault. Un capítol tancat o un document amb canvis per desar es deixen.
- **Rendiment** (llibre realista de 160.000 paraules i un vault de 3.000 notes d'unes 300 paraules, `mesura_rendiment.py`): el primer cop, ~1 s (es prepara el text de tot; cursor d'espera); un altre document, ~0,2 s; quan s'atura d'escriure, ~30 ms (només es torna a mirar el document obert, i la llista no es refà si no ha canviat). Per arribar-hi: cada document es prepara un sol cop (zones, enllaços i el text plegat per cercar) i es recorda mentre no canvia, amb el resultat de l'objectiu; un enllaç només es resol si el seu nom ja pot portar al document, i on porta es recorda per destí i carpeta, sense tornar a llegir la llista de fitxers del vault per cada enllaç que no s'hi troba (era el que feia que tardés 13 s).

## 29. Mode esclau: el document s'escriu a la Pi de BYOK

`noto/nucli/pi.py` (les ordres remotes, sense Qt), `noto/ui/pi.py` (`VigilantPi`) i, a la finestra, `FinestraPrincipal.envia_a_la_pi`, `recupera_de_la_pi` i `torna_de_la_pi`. A la Pi, l'script `esclau` de la imatge (`BYOK/byok/br2-phileas`, `board/pi1b/overlay/usr/bin/esclau`, al menú BYOK de Phileas). És l'única connexió de xarxa de Noto, i només quan l'usuari la demana (`00 - Principis.md`, P11, excepció del 2026-12-13). Escenari a): la Pi i l'ordinador a la mateixa xarxa.

- **Connexió**: l'ordre `ssh` de l'ordinador, amb les seves claus (la imatge de BYOK porta la de l'usuari a `root`), `BatchMode` (mai no demana contrasenya) i `StrictHostKeyChecking=accept-new` (si la clau de la Pi canvia, per exemple amb una targeta nova, ssh s'hi nega i es mostra el que diu). Al Flatpak, `flatpak-spawn --host ssh`: el permís és el del terminal. Preferències → BYOK: l'adreça (per defecte `pi1b`, el nom que la Pi dona per DHCP; si el router no el coneix, la IP que mostra `esclau`) i l'usuari (`root`; buit, el de la configuració d'ssh).
- **Fitxer → Envia a la Pi (mode esclau)**: primer es desa el document obert. Els bytes del fitxer van a la Pi, a `/data/noto/<nom del fitxer>`, i el nom, a `/data/noto/obre`. `esclau` l'obre amb Phileas i desat automàtic als 3 s (`phileas -a 3`). A Noto, el document queda **bloquejat**: l'editor és només de lectura, el panell de metadades no el canvia i la barra d'estat diu «a la Pi». Un sol document a la Pi alhora. Un capítol tancat o una còpia en conflicte no s'hi envien.
- **Els desats de la Pi tornen sols**: una connexió SSH llarga executa a la Pi un bucle (`pi.ordre_vigila`) que, cada segon, compara el fitxer amb el darrer que ha arribat (`cmp` amb `.<nom>.vist`) i, si ha canviat, l'escriu a la sortida (`NOTO-DOC <bytes>`). Noto el desa al fitxer (desat atòmic, `fitxer.desa`) i, si és el document obert, el torna a carregar com qualsevol canvi extern (§9 bis, P3), sense moure el cursor. Cada 10 s el bucle escriu `NOTO-VIU`: si Noto ja no hi és, falla i el bucle s'acaba; un bucle nou fa plegar el d'abans (`.vigila.pid`).
- **Tornar**: en sortir de Phileas, `esclau` crea `/data/noto/tancat`; el darrer desat arriba (`NOTO-FI`) i el document es desbloqueja. *Fitxer → Recupera de la Pi* fa el mateix sense esperar (`pi.ordre_recull`): si Phileas té obert aquest document (`esclau` n'apunta el pid a `.phileas.pid` i el nom a `.phileas.nom`), li envia SIGTERM, Phileas desa i surt (a la pantalla, «Noto ha recollit…»), i el fitxer arriba tal com ha quedat. Tancar el projecte, obrir-ne un altre o sortir de Noto el recuperen abans. Amb un `esclau` d'abans (sense `.phileas.pid`), Phileas continua obert a la Pi i el que s'hi escrigui després ja no arriba.
- **Es recorda** (2026-12-13): quin document és a la Pi es desa a `posicions.json` (`pi`: projecte, camí i títol; `Posicions.a_la_pi`, `recorda_a_la_pi`) en enviar-lo i s'esborra quan torna. Si Noto o l'ordinador es tanquen sense recollir-lo (una aturada, o en tancar no s'arriba a la Pi: s'avisa i es tanca igualment, `torna_de_la_pi`), en tornar a obrir el projecte (`_restaura_pi`) el document continua bloquejat i el bucle torna a començar amb `des_de_zero` (escriu el fitxer encara que no hagi canviat: el darrer desat potser no va arribar). Mentre n'hi ha un d'un altre projecte, no se n'envia cap.
- **Sense connexió**: si es talla, s'avisa i el document continua a la Pi i bloquejat aquí; *Recupera de la Pi* el porta quan torna a haver-hi connexió. Si no es pot recollir, es pregunta (`pregunta_deixa_la_pi`) si s'hi torna a escriure aquí igualment; el que s'hagi escrit a la Pi després del darrer desat que ha arribat es queda a `/data/noto/`.
- **No es trepitja** (`pi.ordre_envia`): `.<nom>.vist` és el darrer que ha arribat a Noto de cada document (el bucle i `ordre_recull` el posen al dia). En enviar, si a la Pi el fitxer és diferent del que s'envia i del darrer que ha arribat (o no n'ha arribat mai res), no s'hi envia (`pi.CanvisALaPi`): Noto el recull i el desa al costat com a `<nom> (còpia en conflicte de la Pi <data> <hora>).md`, una còpia en conflicte (P11), i ho diu (`_copia_de_la_pi`). Tampoc no se n'hi envia cap mentre Phileas en té un d'obert (`pi.ObertALaPi`).
- **Sense fusió**: com que el document només s'escriu en un lloc alhora, no hi ha conflictes. La Pi no té rellotge fiable (BYOK, 03): no es compara mai cap data.
- **Si no s'hi arriba, es busca** (2026-12-13; `pi.cerca`, `FinestraPrincipal._amb_la_pi`, `cerca_la_pi`): quan ssh no arriba a l'adreça (surt amb 255: el nom no es resol, ningú no respon) o no respon a temps, Noto mira a la xarxa local de l'ordinador (el /24 de l'adreça per on surt, `pi.xarxes_locals`) quins aparells tenen el port 22 amb un servidor dropbear (`pi.candidats`, en paral·lel, uns 3 s) i, de cadascun, si l'ssh hi entra i és una BYOK (`cat /etc/byok-version`, `pi.es_byok`; amb `ordre_ssh(de_prova=True)`, que no apunta la clau de cap aparell a `known_hosts`: el router també pot tenir dropbear). La primera que ho és es desa a Preferències → BYOK i es torna a provar. Si no se'n troba cap, s'avisa i el document no queda bloquejat. Un error que no és de connexió (la clau de la Pi ha canviat, l'ordre remota falla) no fa buscar. Al Flatpak, la cerca necessita `--share=network`; l'ssh continua sent el de l'ordinador.
- `esclau` obre de seguida un `obre` que ja hi era en arrencar (Noto pot haver enviat el document abans), i Noto l'esborra en recuperar el document.
- Pendent: l'escenari b), xarxes diferents.
