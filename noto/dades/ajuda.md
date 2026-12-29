# Com es fa servir Noto

Noto és una carpeta de fitxers Markdown: un capítol per fitxer al grup *Manuscrit*, i
les fitxes (personatges, llocs, notes, recerca) als altres grups de l'arbre. Tot el que
escrius es queda en aquests fitxers, que es poden obrir amb Fàbula, amb Obsidian o amb
qualsevol editor de text.

Un clic a l'arbre obre el document i et deixa a l'arbre, per continuar amb ↑ ↓; el doble
clic o Retorn hi entren a escriure. L'arbre sempre marca el document obert. La barra
espaiadora obre o tanca el node seleccionat (un grup, un capítol amb escenes, una carpeta).
Els grups i les carpetes del vault també s'obren i es tanquen amb un clic; un capítol, que
el clic obre a l'editor, es desplega amb la fletxa.

Sense cap document obert, al mig de l'editor hi ha el botó *Nota nova*: en prémer-lo, tries
què crees (un capítol, una fitxa d'un grup, una idea o, si el projecte té vault, una nota a
la recerca). Sobre l'editor, la barra del document porta on és el document (el grup i, al
vault, les carpetes: *Recerca / Fonts / Llibre*) i, a la dreta, *Veure* (el document
formatat al panell de consulta), les imatges i la creu que el tanca. Un clic a un grup o a
una carpeta de la ruta et porta a l'arbre, amb aquella carpeta oberta; el panell de
consulta té la mateixa ruta. El botó dret
de l'editor, o sobre el capítol a l'arbre, el bloqueja o el desbloqueja (el candau, 🔒): bloquejat
no s'hi pot escriure, però el document continua obert. Al fitxer, és `tancat: si`.

El lateral esquerre (F8) també té una barra de botons a dalt: la carpeta és l'arbre del
projecte, el que es veu en obrir-lo; la lupa, la cerca a tot el projecte; el retolador, la
llista de marques per revisar; la cinta, els punts de llibre dels PDF, i la persona, on surt
al manuscrit la fitxa seleccionada o oberta.

El lateral dret (F9) té una barra de botons a dalt per triar-hi el panell: les metadades del
capítol i de l'escena, o les mencions del document. F9 l'amaga i el torna a mostrar amb el
mateix panell, i Noto recorda quin era.

Un doble clic al divisor de l'arbre l'eixampla (o l'estreny) perquè s'hi llegeixi sencer
el nom més llarg dels que es veuen; un altre doble clic el torna a l'amplada d'abans. Al
divisor del lateral dret, el doble clic li torna l'amplada de sempre, i al de
l'editor i el panell de consulta, els reparteix a parts iguals.

A les llistes, Retorn escriu la marca de l'element següent (`- `, o el número que toca:
`2. `, `3. `…) i posa al dia els números de sota; en un element buit, la llista s'acaba.
Si comences una línia amb `1.-` o `1-`, en escriure l'espai es torna `1. `, que és com
Markdown fa les llistes numerades (Ctrl+Z ho desfà). Les cites (`> `) també es continuen.
Retrocés just després de la marca la treu; Tab fica l'element dins de l'anterior i Maj+Tab
el treu. Ctrl+B i Ctrl+I posen o treuen la negreta (`**`) i la cursiva (`*`) a la
selecció o a la paraula del cursor. Amb text seleccionat, escriure `*`, `=`, `[`, `(` o `"`
l'embolcalla; `[[` es tanca sol, i enganxar una adreça web sobre una selecció en fa un
enllaç. Fora de la línia del cursor, els signes de format (`**`, `*`, `==`) no es veuen,
com els `#` dels títols (*Visualitza → Amaga els signes de format*). Amb la capçalera
plegada (Ctrl+Maj+Y, *Visualitza → Plega la capçalera YAML i els enllaços*), dels enllaços
`[text](adreça)` només es veu el text, en el color dels enllaços: el que té el cursor es
veu sencer, per poder-lo editar, i Ctrl+clic sobre el text l'obre.

Als camps de la capçalera, els enllaços s'escriuen sense cometes: `llocs: [[Breda]][[Delft]]`,
o separats per comes. En sortir de la línia, Noto hi posa les cometes i els claudàtors que
demana el format (`llocs: ["[[Breda]]", "[[Delft]]"]`); Ctrl+Z ho desfà.

*Visualitza → Números de línia* mostra al marge esquerre el número de cada línia del fitxer
(el de la línia del cursor, més marcat). Les línies que l'editor amaga, com la separació
entre paràgrafs o la capçalera plegada, no en tenen, i la numeració hi fa un salt: és la
del fitxer, la que veuria qualsevol altre editor.

Alt+↑ i Alt+↓ mouen el paràgraf del cursor per sobre o per sota de l'altre (amb una
selecció, tots els que toca). Un element d'una llista es mou sol, i un bloc de codi,
sencer. Es desfà amb Ctrl+Z.

## Dreceres principals

{{dreceres}}

Totes les dreceres es poden canviar a *Edita → Preferències → Dreceres*. La paleta
d'ordres (Ctrl+P) troba qualsevol acció pel nom, i *Ves a un document…* (Ctrl+O),
qualsevol capítol, escena, fitxa o nota del vault.

## La barra d'eines

Clic dret a la barra (o *Visualitza → Personalitza la barra d'eines…*, o *Edita →
Preferències → Barra*) i tries quins botons hi ha i en quin ordre. A l'esquerra hi ha totes
les accions, amb un filtre; a la dreta, les de la barra: *Afegeix* i *Treu* (o un doble clic)
les passen d'una banda a l'altra, i s'ordenen arrossegant-les o amb *Amunt* i *Avall*.

- *Separador* comença un grup nou de botons.
- *A la dreta* empeny els que venen després cap a l'extrem dret.
- La casella d'un botó hi posa el text al costat de la icona. Una acció sense icona sempre
  surt amb text.

La barra canvia mentre ho proves, i amb *Cancel·la* torna a ser com era. *Torna a la barra de
fàbrica* en desfà tots els canvis. Si en falta algun botó de fàbrica, la pestanya diu quin.

## Temes de colors

*Visualitza → Temes* canvia els colors de tot Noto. Per fer-ne un de propi, *Visualitza → Temes →
Edita els temes…*: tria el que més s'hi assembli, *Duplica*, i canvia'n el nom i els colors
(clicant la mostra o escrivint el codi, com `#1a2b3c`). Són set: el fons i el text de l'editor, els
dels panells, els de la selecció i el dels enllaços; els altres es calculen.

- Els canvis es veuen a l'instant a tot Noto, però no es desa res fins que acceptes. El tema triat a
  la llista és el que es fa servir.
- Si una combinació costa de llegir, el diàleg ho diu, però la pots desar igualment.
- Els temes de fàbrica i el del sistema no es canvien: se'n fa una còpia.
- *Exporta…* desa el tema en un fitxer `.json`, i *Importa…* n'afegeix un, per portar-lo a un altre
  ordinador o passar-lo a algú. Un tema només porta colors i, si en té, el fons gràfic.

**Fons gràfic**, si en vols: al mateix diàleg, una *pauta* i una *resplendor* a dalt, darrere del text
de l'editor. Cada una es posa i es treu amb la seva casella, i se'n tria el color i la intensitat (i,
de la pauta, la mida). La pauta pot ser una quadrícula, punts, creus, ratlles, un quadern francès
(Seyès), una isomètrica o paper verjurat, el paper antic fet a mà. És fixa: no es mou amb el text ni
s'hi alinea. *Visualitza → Fons gràfic del tema* l'amaga sense canviar el tema.

Els temes són teus, no del projecte. Com qualsevol acció, un tema propi pot tenir drecera.

## Dades del projecte

*Projecte → Dades del projecte…* canvia el títol, el subtítol, l'autoria, l'idioma
(el del corrector i el de la compilació), l'objectiu de paraules, la data límit, la
sinopsi i la llista d'estats, que són a `projecte.md`. Els estats es poden reordenar
(arrossegant-los o amb *Amunt* i *Avall*) i canviar de nom amb un doble clic: el nom
nou passa també als capítols, a les fitxes i a les escenes que el feien servir, després
de confirmar-ho i amb una còpia de cada fitxer a `.versions/`. Treure un estat de la llista
no canvia cap fitxer: el que el feia servir el conserva i es mostra com a desconegut. La
llista no pot quedar buida. Fàbula fa el mateix amb la tecla D.

L'estat d'un capítol o d'una escena es tria d'aquesta llista, al panell de metadades i a
l'outliner. A la capçalera (o a la línia de comentari de l'escena), un clic a `estat:` mostra
els estats per triar; un que no és a la llista queda subratllat, i el panell ho diu. Per
fer-ne servir un de nou, primer s'afegeix aquí.

Un document pot tenir una altra llengua per al corrector: la diu el botó de la barra d'estat
(`ca`, `es`…). Un clic (o Maj+F7) passa a la llengua següent de les que tenen diccionari
(`ca` és el català de Catalunya; `es`, el castellà d'Espanya) i l'escriu a la capçalera del
document (`idioma: es`); quan torna a la del projecte, la clau se'n va. Es desfà amb Ctrl+Z.
Amb el corrector apagat (F7), el botó surt en gris i també funciona. Una variant
(`ca_ES-valencia`, `es_MX`) s'escriu a mà a `idioma:`.

A la barra d'eines, el grup *Llengua* té dos botons: un activa o desactiva el corrector
(F7) i l'altre tria la llengua, per al document obert o per a tot el projecte (`projecte.md`).

## Estadístiques

*Projecte → Estadístiques…* (una finestra que queda damunt de l'editor i es pot apartar,
mentre s'hi continua escrivint) mostra el diari d'escriptura: les paraules d'avui, dels darrers 7
i 30 dies, la ratxa de dies seguits, la mitjana i el millor dia, amb un gràfic de les
paraules de cada dia i la taula dels dies. A la pestanya *Manuscrit*, quants capítols i
paraules hi ha en cada estat, i cada capítol amb les paraules i el seu objectiu. El diari
és `.fabula/diari.csv`, el mateix de Fàbula.

Si el projecte té un objectiu de paraules (*Projecte → Dades del projecte…*), la pestanya
*Diari* diu quantes en falten i, al ritme dels darrers 30 dies, quan s'hi arriba. Amb una data
límit, també quantes paraules calen cada dia per arribar-hi a temps i quantes en tocaven
avui. `noto resum` ho diu igual.

Les pestanyes *Personatges*, *Llocs* i *Temps* fan servir les metadades de les escenes (POV,
lloc, data i personatges, també les que hereten del capítol):

- **Personatges**: una franja amb el punt de vista al llarg del llibre (un tram per escena, del
  color del seu POV); en quantes escenes i capítols surt cadascun (si n'és el POV o és a la
  llista de personatges), quantes vegades l'esmenta el text, en quantes és el POV i quina part
  del llibre s'explica des del seu punt de vista, la primera i la darrera escena on surt, i
  l'absència més llarga (escenes seguides on no hi és). També hi surten les fitxes que no es
  fan servir i, en gris, els noms que no tenen fitxa. A sota, quantes escenes comparteix cada
  parella de personatges.
- **Llocs**: escenes, capítols, mencions i paraules de cada lloc, la primera i la darrera
  escena, i qui hi surt.
- **Temps**: de quina data a quina va la història, els salts enrere, les el·lipsis més
  llargues (el temps que se salta entre una escena i la següent) i les paraules de cada mes (o
  de cada any, si la història dura més de dos anys).

La pestanya **Revisa** diu on les metadades i el text no lliguen: un personatge de la llista
que l'escena no esmenta (si no n'és el POV), o un que el text esmenta diverses vegades i no hi
és. També les incoherències: un personatge a dos llocs el mateix dia (amb dates d'un dia
exacte) i, si la seva fitxa diu `naixement:` o `mort:` (per exemple, `naixement: 1915-07-20`),
on surt abans de néixer o després de morir. La plantilla de personatge ja hi porta les dues
claus buides, i en portar una nota del vault a Personatges s'omplen amb les dates de la seva
capçalera (`naixement`, `born`, `birth date`, `mort`, `death`, `defunció`…). Amb el naixement, la taula de personatges en diu
l'edat, i a sota, a *Quina edat tenen*, s'escriu (o es tria al calendari) una data i
s'hi veu l'edat de cadascun, si encara no ha nascut o si ja és mort. Amb doble clic a una escena de qualsevol taula, o un clic a la franja, l'editor hi va; a un nom de personatge o de lloc (en el color dels enllaços), obre la seva fitxa.
`noto resum` també avisa de les incoherències.

A dalt de cada pestanya es diu quantes escenes tenen el camp: si en són poques, les xifres
diuen poca cosa. `noto resum` en dona un resum.

## On surt una fitxa

El botó dret sobre una fitxa de l'arbre → *On surt al manuscrit…*, o *Projecte → On surt la
fitxa…* (Ctrl+Alt+U, amb la fitxa seleccionada o oberta), llista al lateral esquerre les
escenes on surt un personatge, un lloc o qualsevol fitxa: perquè n'és el POV, el lloc o un
dels personatges (també si ho diu el capítol), per un enllaç `[[…]]` o perquè s'hi menciona
el títol o un àlies. Les fletxes porten l'editor a cada lloc; Retorn hi va, i Esc torna a
l'arbre.

## Mencions d'un document

*Projecte → Mencions del document…* (Ctrl+Alt+B, amb el document seleccionat o obert), o el
botó dret sobre un document de l'arbre o una nota de la recerca → *Mencions…*, llista al
lateral dret, com el panell d'enllaços entrants d'Obsidian, d'on es parla d'aquell
document a tot el projecte i al vault: a dalt, els **enllaços** `[[…]]` que hi porten (pel
nom del fitxer, el títol o un àlies), també els de la capçalera (`font: "[[Parker 1972]]"`); a sota, les **mencions sense enllaç**, on el text en diu
el títol o un àlies sense enllaçar-hi (sense majúscules ni accents; no compten la capçalera,
el codi ni els comentaris). Les fletxes porten l'editor a cada lloc; Retorn hi va, i Esc torna
a l'editor. El panell segueix el document que obres, llevat dels que obres des del mateix
panell (per recórrer-ne les mencions); ↻ hi torna i també mira si hi ha notes noves al vault. Amb el botó dret, una menció sense enllaç (o les d'un document, o totes) es
converteix en enllaç: la del document obert, a l'editor (es desfà amb Ctrl+Z); les altres,
al fitxer, amb una còpia a les instantànies. El primer cop es prepara el text de tot el
projecte i el vault, i amb un vault gran triga una mica.
D'una fitxa portada de la recerca, el grup **A través de la recerca** hi afegeix els enllaços que
porten a la nota d'on ve: els fets, les cartes o les lectures on surt aquella persona.

## Etiquetes

Una **etiqueta** és una paraula que comença amb `#`, com `#vestimenta`, escrita a qualsevol
lloc del text (a l'inici de la línia o després d'un espai). `#vestimenta/barrets` és una
etiqueta dins d'una altra. També compten les de la capçalera, a `tags:` o `etiquetes:`
(`tags: [Delft, Habitatge]`). No distingeixen majúscules: `#Delft` i `#delft` són la mateixa.
Les fitxes noves porten `tags:`, com les notes del vault i Obsidian.

*Projecte → Etiquetes…* (Ctrl+Alt+E) les mostra al lateral dret, en arbre, amb quantes
vegades surten. Si el projecte té un vault, la llista de dalt tria d'on són: *Al vault de
recerca* (de partida), *Al projecte* o *Al projecte i al vault*; si no en té cap, la llista surt
desactivada (se'n tria un a *Projecte → Vault de recerca…*). Es poden ordenar
alfabèticament o per freqüència, i la casella les filtra. Fes clic en una (o Retorn) i la
cerca en mostra on surt. ↻ torna a mirar el vault.

## Tasques

Una **tasca** és una línia de llista amb una casella: `- [ ] Demanar el llibre`. Per marcar-la
com a feta, escriu una `x` a dins: `- [x]`. També valen `- [/]` (començada) i `- [-]`
(cancel·lada). Al final de la línia s'hi poden afegir dates i prioritat, amb els signes del
connector *Tasks* d'Obsidian, i les mateixes notes serveixen als dos programes:

| Signe | Què diu | Exemple |
|---|---|---|
| 📅 | venciment | `- [ ] Tornar el llibre 📅 2027-01-15` |
| ⏳ | quan penses fer-la | `⏳ 2027-01-10` |
| 🛫 | a partir de quan | `🛫 2027-01-07` |
| ✅ | quan es va fer | `✅ 2027-01-12` |
| 🔺 ⏫ 🔼 🔽 ⏬ | prioritat, de la màxima a la mínima | `- [ ] Trucar a l'arxiu ⏫` |

Les dates van sempre com a `2027-01-15`, i els signes, després del text: si darrere d'un signe
hi ha més text, compta com a text.

No cal recordar els signes. Dins d'una tasca, escriu un espai i **`;`** i surt la llista: venciment,
dia programat, dia d'inici, prioritat i repetició. Les lletres que hi afegeixis la filtren: `;v` és
el venciment. Tria amb ↑ i ↓ i prem Retorn o Tab; Esc la tanca. D'una data surten llavors els dies:
tria'n un o escriu `demà`, `dilluns`, `3` (d'aquí a 3 dies, setmanes o mesos) o `15/1`. **Ctrl+Espai**
obre la mateixa llista sense el `;` i, sobre una data que ja hi és, serveix per canviar-la.

*Projecte → Recerca → Tasques…* (Ctrl+Alt+X), o el botó de la barra d'eines que hi ha al costat de *Taula*, les mostra al lateral dret, del projecte i del
vault. La llista de dalt tria d'on són: del projecte, del vault, de tots dos o d'una carpeta
del vault (*A la carpeta…*), amb les subcarpetes. Les dues llistes de sota el filtre trien si es veuen les pendents, només les
començades o les que són per fer, les fetes o totes, i si van per data (les endarrerides primer),
per prioritat, per estat o per document. Les pendents són les que són per fer i les començades,
que porten un ◐ al davant; les cancel·lades només es veuen amb *Totes*. La data que compta és el
venciment o, si no n'hi ha, el dia programat (⏳). Un clic porta l'editor a la tasca; el doble
clic o Retorn hi van. Desmarca *Tasques sense data* per amagar les que no tenen ni venciment ni dia
programat. La carpeta i aquesta casella es recorden per a cada projecte. Amb el ratolí a sobre se'n veuen el document i totes les dates. 

Amb el botó dret sobre una tasca, a la llista o a la taula d'un bloc `tasks`, la pots donar per
feta (hi posa la data, ✅), deixar per fer, començada o cancel·lada, ajornar-la els dies que
vulguis i canviar-ne la prioritat. Una d'endarrerida s'ajorna a partir d'avui. Només
canvia la línia de la tasca. Al document obert es pot desfer amb Ctrl+Z; dels altres es desa abans
una còpia a les instantànies. De les que porten 🔁, Noto no en crea la repetició següent: t'ho
recorda quan en dones una per feta.

**Una llista de tasques dins d'un document.** Escriu un bloc de codi amb la paraula `tasks` i una
instrucció per línia, en anglès, com al connector d'Obsidian:

    ```tasks
    not done
    due before next month
    path includes Fonts
    sort by due
    group by filename
    ```

A la vista de lectura (Ctrl+Alt+L) es veu com una taula, sempre al dia; un clic en una tasca porta
l'editor a la seva línia. A l'editor i als documents exportats hi ha el bloc tal com l'has escrit.
En una nota del vault hi surten les tasques del vault; en un document del projecte, també les del
projecte.

| Instrucció | Què fa |
|---|---|
| `not done`, `done` | les pendents (també les començades), les acabades (també les cancel·lades) |
| `status.type is IN_PROGRESS` | només les començades, `- [/]`; `TODO`, les que són per fer; `DONE`, les fetes; `CANCELLED`, les cancel·lades |
| `due before 2027-01-15`, `due this week`, `due today` | pel venciment (també `scheduled`, `starts`, `done`) |
| `no due date`, `has due date` | sense venciment, o amb |
| `priority is high`, `priority above none` | per la prioritat |
| `path includes Fonts`, `tags include #arxiu`, `description includes carta` | pel lloc, l'etiqueta o el text |
| `(due today) OR (priority is high)` | combinades amb `AND`, `OR` i `NOT`, cada una entre parèntesis |
| `sort by due`, `sort by priority reverse` | l'ordre |
| `group by filename`, `group by due`, `group by priority`, `group by status.type` | en grups |
| `limit 20`, `hide backlink`, `hide due date` | quantes, i quines columnes no es veuen |

Si una línia no s'entén, la lectura ho diu i no fa la llista.

## Esquema del document

*Visualitza → Esquema del document* (Ctrl+Alt+O) mostra al lateral dret els títols del
document obert (`#`, `##`, `###`…), niats, amb les paraules de cada secció. En un capítol, les
escenes (`###`) també hi surten. La secció on és el cursor queda marcada. Un clic porta
l'editor al títol (amb les fletxes recorres el document sense sortir de la llista); el doble
clic o Retorn hi van. ⊞ i ⊟ despleguen i pleguen tot l'arbre, i la casella de dalt filtra els
títols. Alt+↑ i Alt+↓ mouen la secció triada, amb les de dins, per sobre o per sota de la del
costat del mateix nivell; Ctrl+Z ho desfà.

## Línia temporal

A dalt de l'outliner, *Línia temporal* posa les escenes per la data de la història (la
metadada `data`, o la del capítol), no per l'ordre del text: primer les que tenen data i,
al final, les que no. ↶ marca un salt enrere, on el text torna a un moment anterior (un
record, un flashback). *Manuscrit*, al costat, hi torna. És la mateixa línia temporal de
Fàbula.

## Escenes

*Projecte → Escena nova…* (també al botó dret de l'editor, de l'arbre i de l'outliner) escriu
`### Títol` després de l'escena on és el cursor. *Divideix l'escena aquí…* comença una escena
nova al paràgraf del cursor. Alt+Maj+↑ i Alt+Maj+↓ mouen l'escena del cursor (o la
seleccionada a l'arbre o a l'outliner) per sobre o per sota de la del costat, dins del
capítol; amb un capítol seleccionat, mouen el capítol. Tot es desfà amb Ctrl+Z.

*Mou l'escena a un altre capítol…* la porta al final del capítol que es tria; Alt+Maj+↑/↓ a
la primera o l'última escena, després de preguntar-ho, la passen al capítol del costat.
*Divideix el capítol en aquesta escena…* en fa un capítol nou, just darrere, amb aquella escena
i les següents. *Uneix amb el capítol següent…* hi porta les escenes del següent i deixa el seu
fitxer a la paperera. Aquestes tres escriuen fitxers: no es desfan amb Ctrl+Z, però abans es
fa una instantània de cada un (*Fitxer → Versions anteriors…*). Si l'escena heretava del capítol el POV,
el lloc, la data, els personatges o l'estat, s'hi escriuen perquè no canviïn. Un capítol
bloquejat no es toca. Els enllaços `[[capítol#escena]]` que portaven a les escenes que canvien
de capítol es reescriuen a tot el projecte perquè hi continuïn portant (els d'un capítol
bloquejat no: Noto ho diu abans).

## Escenes

Un títol de tres coixinets obre una escena, fins al títol següent:

    ### La cuina
    <!-- pov: Anna; lloc: el mas; data: 1936-07 -->

La línia de comentari just a sota, si n'hi ha, són les metadades de l'escena. També es
poden canviar al panell de metadades (F9), sense haver de saber com s'escriuen: *Projecte →
Metadades de l'escena…*, o el botó dret de l'editor dins d'una escena, l'obre amb l'escena
del cursor. Al panell:

- La **sinopsi**, la del capítol i la de l'escena, pot tenir uns quants paràgrafs: Retorn en fa
  un de nou. Al fitxer queda en una sola línia, amb `¶` entre paràgrafs, perquè Fàbula la
  pugui llegir.
- La **data** es pot triar al calendari (el botó del costat). A sota hi tries quina part se'n
  vol: el dia, només el mes o només l'any, si no se sap exactament quan passa. També es pot
  escriure com vulguis: `01/10/1657`, `1-10-1657`, `1 d'octubre de 1657`, `octubre de 1657`…
  Al fitxer es desa com `1657-10-01`, la forma que entén Fàbula. Noto també entén les que ja
  hi són d'una altra manera; *Revisa*, a les estadístiques, diu quines són.
- Els **personatges** són etiquetes. La creu en treu un; per afegir-ne, escriu el nom al
  final (es completa amb les fitxes) i prem Retorn o escriu una coma. Retrocés, amb el camp
  buit, treu l'últim. La fletxa del costat té la llista de fitxes per marcar-les.
- Un **nom que no té fitxa** (al POV, al lloc o als personatges) es marca: a sota del camp
  hi ha *Crea-la*, i les etiquetes tenen la vora puntejada i un menú per crear-la. La fitxa
  es crea al grup que toca i no s'obre: continues al capítol.
- Si un valor **no es pot escriure** (una data que no és vàlida, un `;`), es diu a sota del
  camp, i el fitxer no canvia.
- El que l'escena no diu, ho hereta del capítol, i es veu en gris. Treure o afegir un
  personatge a una escena que els heretava parteix dels del capítol.

El panell només és una manera de veure i d'escriure aquesta línia: tot el que s'hi canvia va
al fitxer, com si ho haguessis escrit tu, i es desfà amb Ctrl+Z.

L'editor amaga els `#` dels títols, com Obsidian, i només els mostra quan el
cursor és a la línia del títol (*Visualitza → Amaga els # dels títols*, o a Preferències →
Editor, on es pot apagar). El fitxer no canvia.

## Cerca a tot el projecte

*Edita → Cerca a tot el projecte…* (Ctrl+Maj+I) cerca a tots els capítols i fitxes, també
el que encara no s'ha desat. Ocupa el lloc de l'arbre, amb els resultats agrupats per
document. Com a la cerca del document, no distingeix majúscules ni accents si no ho
demanes, i `l'Anna` troba `l’Anna`. Es pot cercar només al manuscrit, només a les fitxes
o, si el projecte en té, al vault de recerca (totes les notes del vault).
Amb la fletxa avall passes als resultats, i moure-t'hi obre cada lloc a l'editor sense
sortir de la llista; Retorn hi va. La barra de cerca de l'editor es queda amb la mateixa
cerca, perquè F3 continuï pel document. Esc torna a l'arbre.

`tag:vestimenta` troba l'etiqueta `#vestimenta` (i les de dins, com `#vestimenta/barrets`),
al text i a la capçalera.

### Consultes

La casella també entén **consultes**, per trobar documents que compleixen diverses
condicions alhora, sobretot al vault de recerca:

- `Anna AND Delft`, `Delft OR Leiden`, `NOT carta` i parèntesis:
  `Anna AND (Delft OR Leiden) NOT carta`. Dues condicions seguides sense res entremig
  també volen dir `AND`, i `-carta` és `NOT carta`.
- `"frase exacta"`, entre cometes.
- Comodins: `cas*` (casa, casament…), `*ment`, `c?sa` (casa, cosa). Són paraules senceres.
- Proximitat: `carta NEAR Anna` (a 10 paraules com a molt, en qualsevol ordre), `NEAR/3`
  (a 3 paraules), `NEAR/S` (a la mateixa frase) i `NEAR/P` (al mateix paràgraf).
- Cerca aproximada: `Vermeer~` troba també les paraules que s'hi assemblen (`Vermer`,
  `Vemreer`…), per als errors de picar o d'OCR. `~2` diu quants canvis s'admeten.
- Etiquetes: `tag:viatge -tag:fet`.
- Camps de la capçalera: `estat:esborrany` (el conté), `estat=final` (és exactament),
  `estat:*` (en té), `NOT resum:*` (no en té), `estat<>final`, i comparacions de números i
  de dates: `pagines>100`, `data>=1657`, `data<1-11-1657`. Una data incompleta només compta
  si és segur: `data: 1657` no és ni abans ni després de l'1 de juny de 1657. La clau no
  distingeix majúscules ni accents (`capitol=3` troba `capítol: 3`), i un valor que és un
  enllaç (`llocs: ["[[Breda]]"]`, `font: "[[Parker 1972|Parker]]"`) val pel nom de la nota:
  `llocs=Breda`, `font="Parker 1972"`.

Una cerca és una consulta quan porta `AND`, `OR` o `NOT` en majúscules, un camp amb valor,
un comodí enganxat a una paraula, una `paraula~` o una `-paraula` darrere d'una altra; si no, es cerca el text tal com és, com sempre (`què?`
o `Nota: res` es continuen cercant tal com s'escriuen). Les opcions de majúscules, accents i
paraula sencera també hi compten. El resultat són els documents que hi encaixen, amb les
condicions que s'hi compleixen marcades; un document que hi encaixa només per un `NOT` surt
sense res marcat, i en triar-lo s'obre. Si la consulta no s'entén, el panell diu per què.
Amb una consulta no es pot substituir.

#### Exemples

Suposem un vault de recerca amb notes de lectura com aquesta:

```
---
autor: Simon Schama
any: 1987
tipus: llibre
estat: llegit
pagines: 698
tags: [holanda, segle-xvii]
---
# The Embarrassment of Riches

La cultura holandesa del Segle d'Or: la casa, la taula, el comerç de Delft…
```

| Consulta | Troba |
|---|---|
| `Delft AND Leiden` | les notes que parlen de les dues ciutats |
| `Delft OR Leiden` | les que en parlen d'alguna |
| `Delft -Amsterdam` | les de Delft que no esmenten Amsterdam |
| `"Segle d'Or" AND (pintura OR pintors)` | la frase exacta i alguna de les dues paraules |
| `comer* AND port*` | comerç, comerciants… i port, ports, portuaris… |
| `tag:holanda -tag:llegit` | les etiquetades `#holanda` (o `#holanda/…`) sense `#llegit` |
| `tipus=llibre AND estat:pendent` | els llibres que encara són per llegir |
| `autor:schama` | les notes d'un autor (el camp conté «schama») |
| `any>=1980 AND any<2000` | les obres dels anys vuitanta i noranta |
| `pagines<200 tipus=article` | els articles curts |
| `data>=1650 AND data<1-1-1660` | les notes datades entre 1650 i el 1659 |
| `estat:* NOT estat=llegit` | les que tenen estat i no és `llegit` |
| `NOT tags:*` | les notes sense cap etiqueta a la capçalera, per endreçar-les |
| `tipus:*` | les que tenen el camp `tipus`, sigui quin sigui |

Amb la proximitat es troben idees que van juntes, no només paraules que surten en la
mateixa nota:

| Consulta | Troba |
|---|---|
| `Vermeer NEAR/5 llum` | «llum» a cinc paraules o menys de «Vermeer» |
| `Delft NEAR/S (pintor* OR pintura)` | Delft i la pintura dins de la mateixa frase |
| `carta NEAR/P (Anna OR Pere)` | un paràgraf que parla d'una carta i de l'Anna o en Pere |
| `"Segle d'Or" NEAR/10 comer*` | la frase exacta i comerç, comerciants… a prop |
| `aigua NEAR/S pou -sequera` | l'aigua i el pou a la mateixa frase, en notes sense «sequera» |

**Cerca aproximada.** Una paraula acabada amb `~` troba també les que hi difereixen en poques
lletres: una de més, una de menys, una de canviada o dues del costat girades. Quantes, depèn
de la llargada: cap fins a 3 lletres, una fins a 6 i dues a partir de 7. Amb un número es
diu exactament: `~0` (només la paraula, amb les opcions de majúscules i accents), `~1`, `~2`
o `~3`. Són sempre paraules senceres, i no hi pot haver comodins ni frases.

| Consulta | Troba |
|---|---|
| `Vermeer~` | Vermeer, Vermer, Vemreer, Veermer… (també mal transcrit per l'OCR) |
| `Huygens~2 NEAR/S carta` | Huygens escrit de qualsevol manera, prop d'una carta |
| `Leeuwenhoek~ OR Leuwenhoek~` | les grafies antigues i modernes del nom |
| `Delft~1 tipus=llibre` | els llibres que diuen Delft, encara que sigui amb una errada |

`NEAR` lliga més que `AND`: `tipus=llibre Delft NEAR/S port` vol dir els llibres on Delft i
port són a la mateixa frase. A banda i banda hi pot haver paraules, frases, comodins,
etiquetes o grups amb `OR`, però no camps (no són al text). Una frase s'acaba amb un punt,
un interrogant, una exclamació o uns punts suspensius; les abreviatures (`Sr.`, `pàg.`) i
les inicials (`J. Puig`) no la tallen. Un paràgraf s'acaba amb una línia buida, un títol o
un element de llista.

Al manuscrit funciona igual amb els camps dels capítols i les fitxes: `estat=esborrany
AND pov:Anna`, `lloc:Delft -personatges:Pere`, `objectiu>3000`.

**Per escenes.** Amb la casella *Per escenes* (a tot el projecte o al manuscrit), cada escena
es mira per separat: les paraules han de ser dins de la mateixa escena, i els camps són els
de l'escena (la línia `<!-- pov: …; lloc: … -->`) i, els que no diu, els del capítol. Els
resultats s'agrupen per escena dins de cada capítol. El preàmbul d'un capítol amb escenes
no és de cap escena; un capítol sense escenes es mira sencer. Per exemple:

| Consulta | Troba |
|---|---|
| `pov:Anna AND carta` | les escenes que explica l'Anna on surt una carta |
| `lloc:Delft data>=1657-06` | les escenes a Delft a partir de juny de 1657 |
| `personatges:Pere NOT pov:Pere` | les escenes on surt en Pere sense ser-ne el narrador |
| `NOT data:*` | les escenes que encara no tenen data, ni pròpia ni del capítol |
| `estat=esborrany Anna NEAR/S Pere` | escenes en esborrany on l'Anna i en Pere surten a la mateixa frase |

Una escena que hi encaixa sense res per marcar a dins (per un `NOT`, o per un camp que
hereta del capítol) es marca al títol `###`, perquè s'hi pugui anar.

També des de la línia d'ordres, amb el projecte o directament amb un vault (`-e` és
*Per escenes*):

```
noto cerca ~/Llibres/Delft "estat=esborrany AND pov:Anna"
noto cerca -e ~/Llibres/Delft "pov:Anna AND carta NEAR/S Pere"
noto cerca --vault ~/Recerca "tipus=llibre AND any<1900 -tag:llegit"
noto cerca --vault ~/Recerca "Vermeer NEAR/5 llum"
noto cerca --vault ~/Recerca "tipus=llibre" --ordre camp:any --desc
noto cerca --vault ~/Recerca "Vermeer~ NEAR/S llum" --ordre rellevancia
```

#### Ordenar, refinar i desar consultes

Sota les opcions hi ha l'**ordre** dels documents trobats: el de l'arbre (el de sempre), per
**rellevància** (els que més tenen a veure amb la cerca, primer), per coincidències (els que
en tenen més, primer), per títol, per data de modificació (els tocats
fa menys, primer) o pel valor d'un camp de la capçalera (*Per un camp…*, que demana la clau:
`any`, `data`, `autor`…). La fletxa del costat (↑ ↓) en canvia el sentit. Pel camp, els
números i les dates s'ordenen com a tals (`1650` va abans que `1650-03` i que `1900`), i els
documents que no tenen el camp van sempre al final.

La rellevància fa com els cercadors: hi pesa més una paraula rara (que surt en pocs
documents) que una de molt comuna, compta les repeticions però cada cop menys, té en compte
que un document llarg té més paraules per atzar, i les coincidències a la capçalera o en un
títol `#` compten més. Per exemple, `Vermeer~ OR Fabritius` posa primer les notes que parlen
de Fabritius, que n'hi ha poques, o que porten Vermeer al títol.

**Refina** fa que les cerques següents es facin només dins dels documents trobats ara, per
anar estrenyent pas a pas; es pot refinar més d'una vegada, i la ✕ de la franja que ho diu
torna a cercar a tot arreu.

La **★**, a l'esquerra de la consulta, desa la consulta que hi ha (el text, on es cerca, les opcions i l'ordre) amb un nom,
i la llista de les desades hi torna amb un clic. També s'hi poden suprimir. Es desen per a
cada projecte, a les dades de Noto de l'ordinador, no dins del projecte.

Per classificar-les, el nom pot portar una secció al davant: desada com a
`Biografies/Fabritius, Carel`, surt al menú de la ★ dins de *Biografies*. N'hi pot haver una
dins d'una altra (`Llocs/Delft/Explosió`), i mentre s'escriu es proposen les que ja hi ha.
El nom de la que es fa servir es veu en negreta davant del nombre de documents trobats, amb
«(modificada)» si s'ha retocat. Per moure'n una que ja és desada, s'obre, es desa amb el nom
nou i se suprimeix l'antiga.

Per exemple, al vault de recerca:

| Què es vol | Com |
|---|---|
| els llibres, del més nou al més antic | `tipus=llibre`, ordre *Per camp: any* amb ↓ |
| les notes que esmenten més vegades Vermeer | `Vermeer`, ordre *Per coincidències* |
| el que s'ha tocat aquesta setmana sobre Delft | `Delft`, ordre *Per data de modificació* |
| anar estrenyent | `tag:holanda`, **Refina**, després `pintura`, **Refina**, després `Vermeer NEAR/S llum` |
| tenir a mà les lectures pendents | `tipus:* estat=pendent`, **★ → Desa la consulta…** «Per llegir» |

Al manuscrit, desar `NOT data:*` *Per escenes* (amb el nom «Escenes sense data») dona una
llista de feina que es pot tornar a mirar sempre que calgui.

*Edita → Substitueix a tot el projecte…* (Ctrl+Alt+H) obre el mateix panell amb una casella
més, *Substitueix per*. *Substitueix-les totes…* canvia totes les coincidències després de
preguntar-ho. El document obert es pot desfer amb Ctrl+Z; dels altres en queda una
instantània. Els capítols bloquejats no es toquen.

### Carpetes dinàmiques

*Projecte → Carpetes dinàmiques…* (Ctrl+Alt+C), o el botó de la carpeta al lateral dret,
agrupa els documents pel valor d'un camp de la capçalera: es tria el camp (la llista
proposa els que hi ha, els més usats primer, i se'n pot escriure un altre) i cada valor
és una carpeta amb els documents que el tenen. No es mou ni es crea res: les carpetes es
fan cada vegada amb el que diuen les capçaleres, i canvien soles quan es canvia un camp.

- Un camp amb una llista (`personatges: [Anna, Pere]`, o `Anna, Pere`) posa el document a
  cada carpeta. En un text, diversos valors se separen amb punt i coma (`autor: Martínez,
  José; Mesalles, Olga`); una coma sola no separa (`autor: Israel, Jonathan I` és un sol
  autor), llevat dels personatges i les etiquetes.
- Un valor que és un enllaç (`"[[Breda]]"`, `[[Breda|text]]`) va a la carpeta del
  nom de la nota, `Breda`. El camp no distingeix majúscules ni accents: `capítol` i
  `capitol` fan les mateixes carpetes.
- Un camp amb dates fa una carpeta per any i, a dins, una per mes.
- Els documents que no tenen el camp van a *(sense valor)*, al final.
- Al manuscrit, *Per escenes* agrupa les escenes, amb els camps que hereten del capítol.
- *Només els de la cerca* agrupa només el que ha trobat la cerca a tot el projecte.
- *Ordenar per valor* ordena les carpetes pel valor (números i dates de menys a més, després els
  textos); *Ordenar per nombre de documents*, les més plenes primer.

Un clic a un document l'obre (una escena, al seu lloc). Un doble clic a una carpeta (o
Retorn) obre la seva consulta a la cerca, per exemple `autor=Puig` o `NOT data:*`.

Per exemple:

| Què es vol veure | Camp | Opcions |
|---|---|---|
| les lectures del vault per autor | `autor` | al vault de recerca |
| les fonts per anys i mesos | `data` o `any` | al vault de recerca |
| en quin estat és cada capítol | `estat` | al manuscrit |
| les escenes de cada narrador | `pov` | al manuscrit, *Per escenes* |
| on surt cada personatge, els més presents primer | `personatges` | *Per escenes*, *Ordenar per nombre de documents* |
| les notes sobre Delft, per tipus | `tipus` | cercar `Delft` i *Només els de la cerca* |

També des de la línia d'ordres (sense camp, llista els que hi ha):

```
noto agrupa ~/Llibres/Delft estat
noto agrupa -e ~/Llibres/Delft pov
noto agrupa --vault ~/Recerca autor -c "tag:holanda"
noto agrupa --vault ~/Recerca
```

### Taula de resultats

*Visualitza → Taula de resultats* (Ctrl+Alt+Y, o el botó *Taula* de la barra) posa al lloc de l'editor els documents que
troba una consulta, amb els camps de la capçalera que es vulguin en columnes. La consulta és
la mateixa que a la cerca (*Consultes*, més amunt); buida, hi surten tots els documents.

- *On*: tot el projecte, el manuscrit, les fitxes, el vault o, amb *A la carpeta…*, una
  carpeta del vault amb les seves subcarpetes.
- *Columnes*: un clic al camp buit (o ↓) ensenya els camps que hi ha; també s'hi pot
  escriure el nom i Retorn. La × d'una etiqueta la treu.
  D'entrada hi ha els camps més usats. Arrossegant una capçalera se'n canvia l'ordre.
- Un clic a una capçalera ordena per aquella columna; un altre, al revés; el tercer torna a
  l'ordre de l'arbre. Les dates s'ordenen com a dates, també `1 d'octubre de 1657`, i els
  documents sense el camp van al final.
- Retorn o un doble clic a una fila obre el document (una escena, al seu lloc). A sobre hi
  surt una tira: *Taula: …* torna a la taula, tal com era, i les fletxes passen al
  resultat anterior o al següent sense tornar-hi. La × treu la tira.
- El botó de l'ull activa la *vista prèvia*: la fila triada, amb un clic o ↑ ↓, es llegeix al
  panell de consulta sense deixar la taula. En sortir de la taula, el panell torna a ser com era.
- Al manuscrit, *Per escenes* fa una fila per escena.
- El botó de la lupa passa la consulta a la cerca, que ensenya on surt dins del text; a la
  cerca, el botó de la taula fa el camí contrari.
- **★ → Desa la taula…** la desa amb un nom: la consulta, on es cerca (el projecte,
  el vault, una carpeta…), les columnes amb la seva amplada i l'ordre. Per canviar-ne una, s'obre,
  es retoca i es torna a desar: Noto ja proposa el nom que tenia.
  Com les consultes, es poden classificar en seccions: `Biografies/Fabritius, Carel`.
- **★ → Exporta les taules…** posa les taules desades que es triïn en un fitxer `.json`, i
  **★ → Importa taules…** les afegeix a les d'un altre projecte o d'un altre ordinador. Hi van
  les consultes, amb la seva secció, no els documents que troben. Si ja n'hi ha una de diferent amb el mateix nom,
  Noto pregunta si se substitueix o es conserven totes dues.

La taula només llegeix: per canviar un camp, s'obre el document.

| Què es vol veure | Consulta | Columnes |
|---|---|---|
| els fets de 1657 a Leiden | `tipus=fet AND data=1657 AND llocs=Leiden` | `data`, `persones`, `font` |
| les lectures pendents | `tipus:* AND estat=pendent` | `tipus`, `autor`, `any` |
| les escenes de l'Anna | `pov=Anna`, *Per escenes* | `data`, `lloc`, `estat` |

Des de la línia d'ordres surt separada per tabuladors, per obrir-la amb un full de càlcul:

```
noto taula --vault ~/Recerca data llocs persones -c "tipus=fet" -o data > fets.tsv
```

## Pla del llibre

*Visualitza → Pla del llibre* (Ctrl+Alt+Maj+P) mostra el llibre per les sinopsis: cada capítol
amb la seva i, al costat, les escenes. Llegint-les de dalt a baix, es té el resum del llibre.
El botó *Escenes* les amaga i deixa només els capítols. És una vista de l'outliner, com
*Manuscrit* i *Línia temporal*, amb els mateixos filtres.

- **Editar**: doble clic al títol o a la sinopsi (si és buida, amb un clic n'hi ha prou). Amb
  el teclat, Retorn edita la sinopsi i F2, el títol. Escrivint, Retorn fa un paràgraf nou, Tab
  passa a la sinopsi següent i Esc acaba. Tot es desa sol.
- **Crear**: *+ Capítol* i *+ Escena* demanen el títol i, si es vol, la sinopsi, sense sortir
  del Pla. Ctrl+N posa el capítol nou després del triat.
- **Moure's**: ↑ i ↓ passen d'una peça a l'altra, ← torna al capítol i → va a la primera escena.
  Ctrl+Retorn, o un doble clic fora del text, obre la peça a l'editor.
- **Reordenar**: arrossega un capítol o una escena; una línia diu on anirà. Una escena pot anar a
  qualsevol punt d'un altre capítol. Amb el teclat, Alt+Maj+↑ i ↓. Esc, arrossegant, ho deixa
  estar.
- **Desfer**: el botó *Desfés* o Ctrl+Z desfan els moviments, un darrere l'altre, fins que es
  tanca el projecte; Ctrl+Maj+Z els refà. Si el text d'una escena moguda ha canviat després, no
  es desfà i Noto ho diu.

**Per revisar**, cada targeta té a l'esquerra una ratlla amb el color del seu estat (una escena sense
estat propi, el del capítol) i, si té text, una barra amb la llargada, comparada amb el capítol o
l'escena més llargs del llibre. A baix de tot hi ha la llegenda, amb quantes peces hi ha a cada
estat. El filtre *Buits* deixa només les que no tenen sinopsi o no tenen text: amb *Sense sinopsi*,
escriu i prem Tab per anar-les omplint una rere l'altra.

*Fitxer → Exporta → Exporta el resum del llibre…* fa un document (Word, PDF, Markdown…) amb els títols i les
sinopsis, amb les escenes o sense. Hi va tot el llibre, encara que hi hagi un filtre posat.

**La safata** és la franja de baix, per a les peces que encara no saps on van. Arrossega-les-hi (o
botó dret, *Aparta a la safata*) i, quan ho sàpigues, arrossega-les cap al llibre. No es compilen
ni compten com a paraules del manuscrit. Doble clic n'obre una a l'editor. Són a la carpeta
`safata/` del projecte: els capítols, amb el seu fitxer, i les escenes, a `escenes-soltes.md`.

Les altres metadades són al panell (F9). Si canvies el títol d'una escena, els enllaços
`[[capítol#escena]]` que hi portaven no canvien.

## Outliner

*Visualitza → Outliner* (Ctrl+Maj+L) mostra el manuscrit en una taula, un capítol o una
escena per fila. Cada cel·la s'edita al lloc: doble clic, F2 o començant a escriure, i
Retorn per acabar. El botó dret obre un menú per canviar l'estat, editar el POV, el lloc,
la data, els personatges, la sinopsi o l'objectiu, bloquejar o desbloquejar el capítol, obrir-lo a
l'editor o consultar-lo al panell. En escriure el POV, el lloc o els personatges, se
suggereixen les fitxes del projecte. Un capítol bloquejat (🔒) no es pot editar fins que el desbloqueges.
Amb Ctrl+clic o Maj+clic se seleccionen diverses files; el botó dret canvia l'estat de totes
alhora.

A dalt es tria la vista, *Manuscrit* o *Línia temporal*. Un clic al nom d'una columna ordena
per aquella columna; el tercer clic, o un clic a la vista marcada, torna a l'ordre de sempre.
Es pot filtrar per text, estat, POV, personatge (on n'és el POV o surt a la llista) i lloc.

*Columnes* (o el botó dret sobre els noms de les columnes) tria quines es veuen; de fàbrica,
*Lloc* i *Bloquejat* són amagades. La sinopsi es llegeix sencera, en diverses línies, si no
desactives *Sinopsi sencera*; la que una escena hereta del capítol no es repeteix sencera.
Noto recorda les columnes i l'amplada que els dones.

El panell de metadades (F9) mostra les de la fila triada, i s'hi poden canviar sense obrir el
capítol.

## Panell de consulta

Per llegir una fitxa o un altre capítol mentre escrius: *Ves → Consulta un document…*
(Ctrl+Maj+J), o *Veure* al menú contextual de l'arbre, que el mostra formatat. S'obre al costat de
l'editor i és només per llegir: el document que s'edita continua sent el de l'editor. Si
el fitxer canvia, el panell es refresca sense perdre el lloc. Ctrl+2 hi porta el teclat i
Esc torna a l'editor. Amb el teclat al panell, Inici i Fi (o Ctrl+Inici i Ctrl+Fi) van al
principi i al final del document, també en un PDF o un EPUB. Ctrl+F hi cerca (també en un PDF i en mode lectura) i F3 va a la
següent. Si el panell mostra el mateix document que l'editor, es desplacen junts (també en
mode lectura); el botó de la cadena de la capçalera ho desactiva, per llegir una altra part
del document mentre escrius.

En mode lectura, les imatges `![[…]]` es veuen al seu lloc, i *Veure* sobre una escena de
l'arbre hi va (la lectura no en mostra el títol: s'hi va pel primer paràgraf).

Les imatges de Markdown, `![text](imatges/foto.png)` (el camí, des de la nota) i
`![text](https://…)`, també es veuen a l'editor i a la lectura, com les `![[…]]`; una mida,
com a Obsidian: `![text|200](…)`. Les d'Internet només es llegeixen amb el botó de les
imatges encès (Visualitza → *Mostra les imatges*): amb el botó apagat, Noto no es connecta
enlloc. No es desen: es guarden a la memòria mentre Noto és obert.

El botó del panell a la barra d'eines el mostra i l'amaga. A la capçalera del panell, ⇄
el porta a l'altre costat de l'editor (esquerra o dreta) i ⇅, a dalt o a baix: si era al
costat, primer el posa a dalt o a sota, i un altre clic el canvia. Noto recorda on el vas
deixar.

També s'hi poden llegir els PDF i les imatges del vault de recerca: pàgines ajustades a
l'amplada, amb − i + (o Ctrl+roda) per fer zoom. El botó de la capçalera els obre amb el
programa del sistema, si cal. A *Preferències → Recerca* es pot triar que s'obrin sempre fora.
Per anar a una pàgina d'un PDF, escriu-la a la caixa *pàg.* (o Ctrl+Alt+G) i prem Retorn. Si el
PDF porta la numeració del llibre imprès, és aquesta (la que cites: 125, xii); si no, o amb
`#` davant (#160), és la posició dins del fitxer.

El text d'un PDF es pot seleccionar i copiar. Amb una nota del vault oberta a l'editor,
*Edita → Cita a la nota* (Ctrl+Alt+Q, o el botó dret sobre el PDF) hi escriu la
selecció com a cita, amb l'enllaç a la pàgina i al text citat:
`> — [[Llibre.pdf#page=63&text=Les primeres paraules,les darreres|Llibre, p. 47]]`.
Ctrl+clic en un enllaç així obre el PDF al panell de consulta, en aquella pàgina, amb el
text citat seleccionat i a la vista (si el PDF ha canviat i no s'hi troba, la pàgina); si ja
hi era, només hi salta, i *Enrere* del panell torna a la pàgina d'abans. Obsidian, d'aquest
enllaç, només en fa servir la pàgina.

Per enllaçar una línia del PDF sense citar-la, fes-hi clic amb el botó dret (sense text
seleccionat) i tria *Enllaça aquí a la nota*: al cursor de la nota s'hi escriu
`[[Llibre.pdf#page=63&text=…|Llibre, p. 47]]`, que porta a aquella línia. Si a la nota hi
tens text seleccionat, l'enllaç es fa sobre aquest text.

Per tornar a un lloc d'un PDF, posa-hi un punt de llibre: botó dret → *Afegeix un punt de
llibre aquí*, o Ctrl+D. Agafa el nom de la línia o del text seleccionat i deixa un senyal
al marge de la pàgina. Amb el mateix botó dret pots anar als altres punts del PDF (*Ves a un
punt de llibre*) i esborrar el que hi ha on has fet clic.

*Marques → Punts de llibre…*, o la cinta del lateral esquerre, mostra tots els PDF que en
tenen i, a dins de cadascun, els seus punts. Un clic hi va, i *Enrere* del panell torna on
eres. Supr esborra el punt (sobre un PDF, tots els seus, i ho pregunta) i F2 en canvia el nom.
*Enllaça a la nota* en fa un enllaç a la nota del vault oberta, encara que el PDF no ho
sigui. Els punts es desen amb el projecte; el PDF no es toca mai. Si mous el PDF des de
Noto, el segueixen, i si ja no hi és, surten com a «no trobat».

Per portar a la nota un gràfic, una taula o una figura com a imatge, arrossega amb Alt
premuda sobre la zona del PDF (o d'una imatge), o activa el botó de retallar de la capçalera
del panell de consulta (també a *Edita → Retalla una zona a la nota*) i arrossega. La zona es desa a la carpeta `Imatges` del vault, amb el nom del document i un
número (`article_1.png`), i a la nota hi va la imatge amb l'enllaç a la pàgina a sota. Les
zones de text o de colors plans es desen en PNG i les fotos, en JPG. Ctrl+Z treu la imatge de
la nota, però el fitxer es queda a `Imatges`. Si l'escriptori fa servir Alt+arrossegar per
moure finestres (KDE, per exemple), fes servir el botó.

Els llibres EPUB també es llegeixen al panell, com un sol text amb la lletra i la columna de
l'editor (sense la maqueta del llibre). Es poden cercar (Ctrl+F) i copiar, i Noto recorda on
eres. El botó de la llista, a la capçalera del panell, és l'índex del llibre. Els enllaços
(a les notes, per exemple) s'hi poden seguir, i *Enrere* (Alt+←) torna on eres. *Cita a la
nota* també funciona: la referència porta el capítol, `[[Llibre.epub#Capítol III|Llibre,
«Capítol III»]]`, i Ctrl+clic hi torna. Un EPUB amb DRM s'obre amb el programa del sistema.

Les pàgines web desades (`.html`, `.htm`) es llegeixen igual: el text i l'estructura, sense la
maqueta ni els scripts de la pàgina, amb les imatges que té al costat o a dins, i les de la xarxa
si *Mostra les imatges* és encès. L'índex són els seus títols, i *Cita a la nota* hi funciona com amb un EPUB.

Si el que llegeixes et fa venir una idea per al llibre, selecciona el text i, amb el botó dret,
tria *Crea una idea amb aquest text…* (o Ctrl+Alt+I). Funciona amb un PDF, un EPUB, una pàgina
web, una nota o un capítol: la finestra ja porta la cita i la font, i la idea es desa al grup
*Idees* del projecte sense obrir-se, perquè puguis continuar llegint. La font és un enllaç al
lloc exacte (la pàgina, el capítol o l'apartat): Ctrl+clic, a la fitxa de la idea, hi torna.

### Composicions

Una composició és una manera de tenir la finestra: el document obert i el del panell de
consulta (i on ets a cadascun), el panell de cada lateral, les mides i si al centre hi ha
l'editor, l'outliner o la taula de resultats. En pots tenir tantes com vulguis, cadascuna amb
el seu nom (*Tasques*, *Tauler d'encàrrecs*…), i cada projecte té les seves.

- *Visualitza → Composició → Desa la composició com a…* en crea una i en demana el nom. Amb
  `Secció/Nom`, la llista l'agrupa en un submenú.
- El botó *Restaura la composició* de la barra d'eines (Ctrl+Alt+J) torna a la darrera que has
  fet servir. La fletxa del costat obre la llista, per triar-ne una altra, canviar-ne el nom o
  suprimir-la.
- *Desa la composició…* (Ctrl+Alt+K) desa com ho tens ara, i abans et pregunta on: pots
  actualitzar la darrera que has fet servir (la pregunta diu quina és i quins documents hi ha) o
  fer-ne una de nova. Si l'actualitzes, es perd com era.

També surten a la paleta d'ordres, pel nom, i a l'esquerra de la barra d'estat, a baix: el botó
diu la darrera que has fet servir i obre la mateixa llista. Al seu costat, el botó amb el títol
del projecte obre la dels projectes preferits (★) i recents, per canviar-ne.

Les composicions, com les cerques i les taules desades, el vault i el mode recerca, es desen dins
del projecte, al fitxer `noto.json`: si mous la carpeta, la copies o en canvies el nom, hi van.
On t'havies quedat a cada document és a part, a `.noto/estat.json`, que es pot esborrar sense
perdre res més que la posició. Si sincronitzes el projecte entre ordinadors, val la pena excloure
la carpeta `.noto/`.

## Recerca: el vault d'Obsidian

A *Projecte → Vault de recerca…* es tria una carpeta de qualsevol lloc de l'ordinador,
normalment un vault d'Obsidian. Llavors el grup *Recerca* de l'arbre mostra aquest vault
en lloc de la carpeta `recerca/` del projecte: les carpetes i els fitxers que Noto sap
obrir. Les notes (`.md`) s'obren a l'editor, com un capítol, però no compten al
manuscrit; les seves instantànies van a la carpeta `.versions/` del vault. Els PDF, els EPUB, les
pàgines web i les imatges s'obren al panell de consulta amb un clic (o Retorn), i els documents d'office,
amb el programa del sistema, amb un doble clic o Retorn. Una imatge ocupa tota l'amplada del panell; si és
més petita, es veu a la mida real, al mig. Amb el botó dret, una nota també es pot obrir al panell de consulta, per llegir-la
al costat del capítol; *Ves → Consulta un document…* també troba les notes del vault.
Amb el botó dret també es crea una *Nota nova* a la carpeta seleccionada (només el nom: el
`.md` s'hi posa sol; Ctrl+Maj+N fa el mateix dins del vault) i *Mou a la paperera…* (o Supr)
hi porta un fitxer o una carpeta: la del sistema o la `.trash/` del vault, com ho tingui Obsidian.
*Canvia el nom* (F2) canvia el d'un fitxer o d'una carpeta (l'extensió es conserva), i
arrossegar-los a una altra carpeta, o *Mou a…* del botó dret, els hi mou; en tots dos casos, Noto actualitza els enllaços
que hi portaven, com Obsidian.
Amb Ctrl+clic o Maj+clic es poden triar diversos fitxers i carpetes del vault (només del vault):
es poden arrossegar junts i, amb el botó dret, *Mou a…* els porta a la carpeta que es tria i
*Crea una subcarpeta amb els elements…* els aplega en una carpeta nova. *Mou a la paperera…*
(o Supr) els retira tots alhora, després de confirmar-ho.
*Copia a…*, també al botó dret i també amb diversos de triats, en fa una còpia a la carpeta que es
tria i deixa els originals on eren. Si ja hi ha el mateix nom, la còpia es diu `nom 2`. Els enllaços
no es toquen: si hi ha dues notes amb el mateix nom, `[[nom]]` porta a la més propera.
El botó dret sobre una carpeta també porta *Plega-ho des d'aquí* i *Desplega-ho des d'aquí*, per a
aquella carpeta i totes les de dins.
Per afegir-hi fitxers o carpetes de l'ordinador, arrossega'ls des del gestor de fitxers fins a
la carpeta del vault (o fins a *Recerca*, per deixar-los a l'arrel). Se'n fa una còpia: els
originals es queden on eren. Si ja hi ha el mateix nom, la còpia es diu `nom 2`.
L'arbre només mostra els formats que Noto coneix. *Visualitza → Mostra tots els fitxers del
vault* (també al botó dret sobre *Recerca* i a *Preferències → Recerca*) hi fa sortir la resta, com un `.txt` o un
`.zip`, que s'obren amb el programa del sistema. S'activa sol si copies un fitxer d'aquests.
Per trobar notes del vault per les seves condicions (autor, any, estat, etiquetes…), la
cerca a tot el projecte, a l'àmbit *Al vault de recerca*, entén consultes: vegeu
*Cerca a tot el projecte → Consultes*.
El que s'afegeix, es retira o canvia de nom al vault des de fora (Obsidian, el gestor de
fitxers) surt a l'arbre tot sol, sense tornar a obrir Noto.
*Projecte → Nou vault de recerca…* en crea un des de zero i el tria per al projecte: una carpeta
que també es pot obrir amb Obsidian, amb una `Inbox` per a les notes noves i una carpeta
`Plantilles` amb uns exemples curts (fet, font, lectura, lloc i persona) per adaptar. La carpeta
`Manuals` porta aquesta ajuda, la part de cerques i consultes, i una guia de les plantilles; són
una còpia, i no canvien quan s'actualitza Noto.
*Projecte → Deixa de fer servir el vault* torna a mostrar la carpeta del projecte.
*Obre un terminal aquí* (botó dret, també als capítols i les fitxes) obre el terminal a la carpeta del document.
*Copia el camí* (botó dret sobre un fitxer `.md`) el posa al porta-retalls: des de la carpeta del vault
(o del projecte, als capítols i les fitxes) o des de l'arrel del sistema.

Amb text seleccionat (a l'editor, al panell de consulta o en un PDF), el botó dret porta
*Cerca a Internet*: tria un cercador i el text s'hi cerca amb el navegador. Els cercadors es
canvien a *Preferències → Recerca*, un per línia (`Nom = adreça`, amb `%s` on va el text).

Sobre un enllaç a una pàgina web (a l'editor, al panell de consulta, a la lectura, en un EPUB o
en un PDF), el botó dret porta *Obre l'enllaç al navegador* i *Copia l'adreça de l'enllaç*.
A l'editor, Ctrl+clic també l'obre; a la lectura i en un EPUB, un clic.

### Mode recerca

*Visualitza → Mode recerca* amaga la part literària, per treballar només amb la recerca. L'arbre
es queda amb la *Recerca* i les *Idees*, i desapareixen els capítols, les escenes, l'outliner, les
estadístiques, la compilació, la revisió, les aparicions i les metadades: dels menús, de la barra
d'eines, dels laterals i de la paleta d'ordres. Les seves dreceres tampoc no responen.
Només canvia el que es veu: la cerca, les mencions i els enllaços funcionen igual, i un enllaç a un
capítol l'obre. *Fitxa nova* (Ctrl+Maj+N) crea una nota al vault, si n'hi ha, llevat que hi hagi
una idea seleccionada.
Mentre és actiu, la barra d'estat diu *Mode recerca*: un clic el treu. Es recorda per a cada projecte.

### De la recerca al projecte, i al revés

El botó dret sobre una nota → *Porta al projecte…* (o arrossegar-la sobre un grup) en fa una
fitxa o un capítol: una Persona es torna un Personatge. És una **còpia**: pots canviar-la sense
tocar la recerca, i a l'inrevés. A la capçalera hi queda `origen:`, el camí de la nota, i amb això
Noto va d'una a l'altra:

- Amb la fitxa oberta, el panell de metadades (F9) diu *Recerca: Spinola, Ambrogio*; un clic mostra
  la nota al panell de consulta, al costat del que escrius. També, a l'arbre, el botó dret sobre la
  fitxa → *Veure la nota de la recerca*.
- El botó dret sobre la nota del vault → *Obre «Ambrogio Spinola», del projecte*.
- El panell de mencions de la fitxa té el grup *A través de la recerca*.

Si mous la nota o en canvies el nom amb Noto, l'`origen:` la segueix (el d'un capítol bloquejat, no:
Noto t'ho diu). Si ho fas amb Obsidian, el panell avisa que ja no hi és i, si al vault n'hi ha una
de sola amb el mateix nom, te la proposa: *És aquesta* ho corregeix.

### Plantilles de la recerca

Les plantilles de la recerca són notes del vault, en una carpeta que es tria amb el botó dret
sobre una carpeta → *Carpeta de plantilles*. Si no se n'ha triat cap, Noto fa servir la que tingui
configurada Obsidian (el connector *Plantilles* o Templater). A l'arbre, la carpeta de plantilles
va en cursiva, i les seves notes s'editen com qualsevol altra.

Amb el botó dret sobre una carpeta o una nota del vault, *Nota nova des de plantilla* en llista
les plantilles (les subcarpetes, en submenús): se'n tria una, s'escriu el nom i la nota nova
s'obre amb el text de la plantilla. Les marques són les d'Obsidian: `{{title}}` (el nom de la
nota), `{{date}}` i `{{time}}` (amb el format que tingui Obsidian), `{{date:DD/MM/YYYY}}` o
`{{time:HH:mm}}` (amb el que s'hi escrigui). També `{{titol}}` i `{{data}}`. Les de Templater
(`<% … %>`) no s'executen: es queden tal com són. Amb la plantilla de la nota diària (la que té
`tipus: diari` o la que diu el connector *Notes diàries* d'Obsidian), el nom ja surt posat: la data d'avui.

Per aplicar una plantilla a un document que ja té text, obre'l i tria *Aplica una plantilla* (botó
dret a l'editor, o menú *Projecte*): a una nota del vault, les del vault; a una fitxa del projecte,
les de personatge, lloc, nota… La capçalera passa a ser la de la plantilla (només se'n conserven
`id` i `origen`); si s'hi han de perdre valors, Noto te'ls ensenya i ho pregunta abans. El text no es
perd: s'hi afegeixen, al seu lloc, les seccions de la plantilla que falten, i les teves es queden.
Ctrl+Z ho desfà, i a *Versions anteriors* hi ha el document d'abans.

Les plantilles no surten a la cerca, les mencions, les etiquetes, les marques per a mi, les
carpetes dinàmiques ni els suggeriments de `[[`, perquè no hi facin soroll.

### Mida del projecte i del vault

Noto no fa índexs: cerca, troba les mencions i compta les etiquetes amb el text de les notes, que
té a la memòria. El que limita és el text de les notes del vault (`.md`), no el manuscrit: una
novel·la sencera fa un o dos MB i no s'hi acosta.

- **Fins a unes 10.000 notes** (uns 20 MB de text): tot respon al moment.
- **Fins a unes 30.000 notes** (uns 50 MB): es pot treballar. En obrir el projecte, Noto
  prepara les notes en segon pla durant uns segons, i mentrestant es pot escriure (si s'obre el
  panell de mencions o el d'etiquetes, o es cerca al vault, ho diu i ho mostra quan acaba); després, la
  cerca triga unes dècimes de segon a cada tecla, el panell de mencions menys d'un segon, i
  Noto ocupa entre 400 i 500 MB de memòria (més si s'ha cercat).
- **Més enllà**, no és recomanable: tot es torna lent, perquè cada cerca recorre totes les notes.

Temps mesurats amb un llibre de 160.000 paraules i notes d'unes 300 paraules. La *preparació* és
la feina en segon pla en obrir el projecte o triar el vault, i dura el mateix si mentrestant
s'escriu. Les *mencions* i les *etiquetes* són el temps d'obrir-ne el panell quan la preparació
ja s'ha acabat. La *memòria* és la de tot Noto.

| Notes del vault | Text | Preparació | Mencions | Etiquetes | Memòria |
|---:|---:|---:|---:|---:|---:|
| 1.000 | 1,7 MB | 0,4 s | 0,05 s | 0,01 s | 160 MB |
| 5.000 | 9 MB | 1,5 s | 0,15 s | 0,04 s | 200 MB |
| 10.000 | 17 MB | 3 s | 0,25 s | 0,08 s | 240 MB |
| 20.000 | 34 MB | 6 s | 0,5 s | 0,16 s | 330 MB |
| 30.000 | 52 MB | 8,5 s | 0,7 s | 0,24 s | 410 MB |

Amb **moltes notes petites** (un fet per nota, d'1 KB), compta més el nombre de fitxers que el
text. Temps amb totes en una mateixa carpeta; la *consulta* és de camps (`tipus:fet AND data>1640`),
i la *taula* i les *carpetes*, obrir-les:

| Fets | Preparació | Obrir un fet | Consulta | Taula | Carpetes per data | Memòria |
|---:|---:|---:|---:|---:|---:|---:|
| 1.000 | 0,4 s | 0,02 s | 0,02 s | 0,15 s | 0,1 s | 175 MB |
| 5.000 | 1,6 s | 0,02 s | 0,1 s | 0,4 s | 0,3 s | 250 MB |
| 10.000 | 3 s | 0,03 s | 0,15 s | 0,7 s | 0,6 s | 340 MB |
| 20.000 | 6 s | 0,05 s | 0,3 s | 1,4 s | 1,3 s | 520 MB |

Escriure va igual de ràpid amb qualsevol nombre de notes.

El temps creix en proporció al text: uns 0,3 s per cada 1.000 notes. La primera vegada després
d'engegar l'ordinador pot trigar més, perquè les notes s'han de llegir del disc.

Els PDF, els EPUB i les imatges no hi compten, pesin el que pesin: no es llegeixen per cercar.
Només ocupa memòria el que és obert al panell de consulta, mentre ho és.
Són xifres d'un ordinador actual; en un de més modest, o a Windows, tot va una mica més lent.

## Enllaços

- `[[Anna Puig]]` enllaça amb una fitxa o un capítol pel títol o per l'àlies.
- `[[Anna Puig|l'Anna]]` mostra un altre text; `[[el pou#Fons]]` va a una secció.
- `![[mapa.png]]` és un adjunt. En compilar, els enllaços es queden amb el text que es veu.
- En escriure `[[`, al text o a un camp de la capçalera (`per_a: "[[…"`), surt una llista de
  capítols, fitxes i fitxers del vault per enllaçar: sense
  res escrit, primer els que s'han obert darrerament i després la resta, per ordre alfabètic;
  mentre s'escriu, només els que hi casen (primer els que hi comencen, després els que tenen
  una paraula que hi comença, els que ho contenen i els que tenen les lletres en ordre), i dins
  de cada grup per ordre alfabètic. Els àlies hi surten com una entrada més. ↑ i ↓ trien;
  **Retorn** o **Tab** escriuen l'enllaç; **Maj+Retorn** deixa el que s'ha escrit; **Esc**
  tanca la llista. Després de `#` (`[[nota#`, o `[[#` per a la mateixa nota) surten els títols
  de la nota, en l'ordre del text i sagnats per nivell, i després de `#^`, els paràgrafs que ja
  tenen un `^id`.
- A la capçalera d'una nota del vault, un clic a un camp que sempre té els mateixos valors
  (`certesa`, `estat`, `genere`…), o escriure-hi, mostra els que ja té a les altres notes del
  mateix `tipus`, els més usats primer i amb quantes notes els tenen. ↑ i ↓ trien i **Retorn**
  l'escriu; **Tab** completa el que s'ha començat a escriure. Per posar-ne un de nou, s'escriu i
  prou. **Ctrl+Espai** mostra els valors de qualsevol camp d'un sol valor.
- **Ctrl+clic** sobre un enllaç (o *Ves → Segueix l'enllaç* amb el cursor a sobre) obre
  on porta: un capítol, una fitxa o una nota del vault, a l'editor; un PDF o una imatge, al
  panell de consulta; un document d'office, amb el programa del sistema. **Ctrl+Maj+clic** l'obre al panell de consulta.
- Una adreça web (`[text](https://…)`, `<https://…>` o `https://…` tal com és) s'obre amb el
  navegador amb **Ctrl+clic** o amb el botó dret, *Obre l'enllaç al navegador*.
- Un enllaç d'un capítol o d'una fitxa es busca primer al projecte i després al vault; un
  de les notes del vault, al revés.
- `[[nota#Secció]]` i `[[nota#^bloc]]` porten a aquell lloc de la nota; `[[#Secció]]`, a una
  secció del mateix document.
- Si un enllaç no porta enlloc, Noto pregunta si vols crear la nota: al vault, a la carpeta
  on la crearia Obsidian, o, si el projecte no té vault, com una fitxa.
- *Ves → Enrere* i *Endavant* (Alt+← i Alt+→, o els botons `<` i `>` de la barra) tornen als
  documents on eres, al mateix lloc. Mantenint premut un botó, o amb el botó dret, surt la
  llista dels documents per anar a qualsevol d'ells.

## Notes i pendents

- `%% una nota %%`: una nota per a tu. No surt al manuscrit compilat ni la revisa el corrector.
- `TODO`: una cosa per fer. Es conserva al text, i en compilar se n'avisa.
- `[?]`: un dubte (una dada per comprovar, una paraula per decidir). També se n'avisa en compilar. A l'inici d'un element de
  llista (`- [?] Era a Delft?`) és un dubte, no una tasca.

## Marques de revisió (CriticMarkup)

| Marca | Vol dir | En compilar |
|---|---|---|
| `{++text++}` | text afegit | es queda el text |
| `{--text--}` | text esborrat | desapareix |
| `{~~abans~>després~~}` | substitució | es queda *després* |
| `{==text==}` | text ressaltat | es queda el text |
| `{>>comentari<<}` | comentari | desapareix |

Una marca no pot passar d'un paràgraf a un altre.

*Marques → Llista de marques…* (Ctrl+Alt+M) mostra totes les marques del manuscrit, o només
les del document obert, al lloc de l'arbre. Si el projecte té un vault de recerca, també
pots veure les del vault: només les notes per a tu, els `TODO` i els `[?]`, que ajuden a
seguir la recerca. Les marques de revisió són per al text que es compilarà, i a les notes
del vault no s'hi posen. El segon desplegable tria quines es veuen: per exemple, només els
`TODO` (el que queda per fer) o només els dubtes `[?]`, tant al manuscrit com al vault.
Moure-t'hi amb les fletxes porta l'editor a cada
marca. *Accepta* deixa el canvi i *Rebutja* torna al text d'abans; un comentari, un ressalt,
una nota, un `TODO` o un `[?]` es tanquen amb *Tanca*. Des de l'editor, Ctrl+Alt+N i
Ctrl+Alt+P van a la marca següent i a l'anterior, i Ctrl+Alt+A i Ctrl+Alt+R accepten o
rebutgen la marca on és el cursor. Tot es pot desfer amb Ctrl+Z.

## Compilar

*Fitxer → Exporta → Compila el manuscrit…* (Ctrl+Maj+X) fa un sol document amb els capítols que es
marquen, en Markdown o, si hi ha pandoc, en Word, OpenDocument, EPUB, HTML o PDF (amb Typst, que va amb
Noto: parteix els mots segons l'idioma del projecte i posa les notes a peu de pàgina). Les
marques de revisió s'accepten i les notes per a tu es treuen, tret que es marqui *Conserva
les marques de revisió* o *Conserva les notes per a mi*: per a un document que ha de llegir
qui t'ajuda a revisar. Les `#etiquetes` es deixen sense el `#` (`va a #Delft` queda «va a
Delft»); a *Etiquetes* es poden deixar tal com són o treure.

En PDF, *Aspecte del PDF* tria com queda el manuscrit: un **llibre** (de 15 × 23 cm, de
14 × 21 o en A5), amb portada, cada capítol en pàgina senar, el títol del llibre i el del
capítol a dalt de les pàgines i el número al peu; o el **manuscrit per enviar** a una
editorial o a un concurs: A4, interlineat doble, una pàgina amb el títol i les paraules
aproximades, i l'autor, el títol i el número a dalt de cada pàgina. Exportar un sol
document fa un PDF senzill.

En EPUB, el manuscrit també té aspecte de llibre (paràgrafs amb sagnat, `* * *` entre
escenes) i porta coberta: la imatge que triïs a *Coberta* (qualsevol, on sigui: Noto la recorda per al
projecte), o si no, `coberta.jpg` o `coberta.png` de la carpeta del projecte, i si no n'hi
ha cap, una amb el títol i l'autor.

Un **perfil** és un nom per a un joc d'opcions (el format, les escenes, els paràgrafs, els
títols, el salt de pàgina i les dues de revisió): tria les opcions i *Desa com a perfil…*.
Després n'hi ha prou de triar-lo a *Perfil*. Els perfils serveixen per a tots els llibres;
els capítols marcats es recorden per a cada un.

*Fitxer → Exporta → Exporta el document…* fa el mateix amb un sol document: el capítol, la fitxa o la
nota oberta. També hi és al botó dret de l'editor, del panell de consulta i de l'arbre,
amb el document sobre el qual es fa clic (sobre el Manuscrit, *Compila el manuscrit…*).

## Desat i còpies

Fitxer → *Desa una instantània* (Ctrl+Alt+S) guarda una còpia del capítol o la fitxa a
`.versions/`, i *Versions anteriors…* (Ctrl+Alt+V) les mostra amb la data, les paraules i el
text, per recuperar-ne una (abans se'n desa una de l'estat d'ara, i es pot desfer amb Ctrl+Z).
La pestanya *Canvis fins ara* compara la versió amb el document d'ara, paraula per paraula:
ratllat, el que s'ha tret des d'aleshores; subratllat, el que s'ha afegit. Les fletxes van d'un
canvi a l'altre. El botó dret sobre un document de l'arbre o una nota de la recerca → *Obre
l'històric de versions…* ho mostra sense obrir-lo a l'editor; només s'obre si se'n recupera una.
L'històric segueix el document quan es reordenen els capítols i quan, a Noto, es mou una nota
o una carpeta del vault o se'n canvia el nom (si es fa des d'Obsidian o del gestor de fitxers, no).
Són les mateixes instantànies que fa i llegeix Fàbula. Se'n guarden 50 de cada document. Quan
no n'hi caben més, s'aclareixen, com més antigues més: es queden totes les dels dos darrers dies,
l'última de cada dia durant un mes i, d'abans, l'última de cada setmana (també les fetes a mà).
Les altres van a `.paperera/`.

L'últim botó del lateral dret (el rellotge) mostra el mateix sense obrir cap finestra: les
versions del document obert i, a sota, el text de la triada o els canvis fins ara, que es posen
al dia mentre escrius. *Fes instantània* en desa una del document tal com és ara. Només se'n recupera una amb el botó *Recupera aquesta versió*.

Per defecte, Noto desa sol quan deixes d'escriure uns segons, quan canvies de document i
quan surts. Es pot apagar a *Preferències → Desat*: aleshores només es desa amb Ctrl+S, i
en canviar de document o en sortir es pregunta què fer amb els canvis. Sempre es guarda
una còpia de recuperació per si l'ordinador o Noto fallen, i abans del primer desat de
cada document se'n guarda la versió anterior a `.versions/`. Mentre hi continues escrivint, se'n
guarda una altra com a molt cada hora. Si obres el projecte amb Fàbula, dels documents que hi obris
només en deixa les 20 més noves; la resta van a `.paperera/`.

### Còpia de seguretat per correu

El botó del sobre, a la barra d'eines, envia el projecte sencer, comprimit en un
fitxer `.zip`, a l'adreça que hagis triat. Abans desa el document obert. S'envia en segon pla, i a
la barra d'estat es diu quan ha sortit. Per recuperar una còpia, descomprimeix-la i obre la carpeta.

La primera vegada demana a qui s'envia i amb quin compte: la teva adreça, la contrasenya i el
servidor de sortida (amb Gmail, iCloud i Yahoo s'omple sol). Després, l'adreça i el
compte es canvien a *Edita → Preferències → Correu*, on també es tria si el botó es veu o no.

- **Gmail** no accepta la contrasenya de sempre: cal una *contrasenya d'aplicació*, que es crea a
  `myaccount.google.com/apppasswords` amb la verificació en dos passos activada. Outlook.com no
  admet programes que envien amb contrasenya.
- La contrasenya es desa al clauer del sistema, mai en un fitxer de Noto. Si no n'hi ha cap, o si
  desmarques la casella, Noto la recorda només fins que el tanques.
- El vault de recerca no hi va si és en una altra carpeta.
- Hi caben uns 18 MB. Si el projecte n'ocupa més, es pot enviar sense les versions anteriors ni la
  paperera, si així hi cap.
- La connexió va xifrada, però el fitxer no: el pot obrir qui tingui accés a la bústia.

## Escriure a la Raspberry Pi

Amb la Raspberry Pi a la mateixa xarxa, *Fitxer → Pi → Envia a la Pi (mode esclau)* hi porta el
document obert. A la Pi, tria *esclau* al menú BYOK de Phileas: el document s'hi obre sol.
Mentre hi és, el document està **cedit**: a Noto no es pot canviar, ni moure, ni retirar, i
porta una icona a l'arbre, a l'outliner i a la barra d'estat («Cedit a la Pi»).

També es pot fer des de l'arbre, sense obrir el document: el botó dret sobre un capítol, una
fitxa o una nota de la recerca → *Pi (mode esclau)* l'envia, el recupera o en cancel·la la cessió.

Per trobar el document cedit, *Fitxer → Pi → Ves a «…»*, amb el seu títol, l'obre i el selecciona
a l'arbre. Si és d'un altre projecte, Noto et diu de quin i et pregunta si el vols obrir.

A partir d'aquí Noto no torna a parlar amb la Pi fins que li ho dius. Pots tancar Noto, apagar
l'ordinador o la Pi, i sortir de Phileas: el document continua cedit, amb el text que tenia en
enviar-lo. El que escrius a la Pi és només a la Pi fins que el recuperes.

Si la Pi és apagada quan hi envies el document, el pots deixar **pendent d'enviar**: aquí queda
bloquejat, i Noto l'hi porta quan la troba engegada. Ho prova cada 30 segons, sense dir res, i cal
que Noto sigui obert; si el tanques, hi torna quan obres un projecte. *Cancel·la la cessió a la Pi…*
ho deixa córrer.

*Fitxer → Pi → Recupera de la Pi* porta el document tal com és a la Pi, i s'hi torna a poder
escriure aquí. Si a la Pi encara és obert des d'*esclau*, Phileas el desa i se'n surt. Si l'hi has
obert a mà (per exemple, després de tornar-la a engegar), desa'l i surt-ne abans de recuperar-lo.

*Fitxer → Pi → Cancel·la la cessió a la Pi…* et deixa tornar a escriure aquí sense esperar la Pi,
amb el text que tenia en enviar-lo. El que hi hagi de nou a la Pi no es porta, però no es perd:
es queda a la Pi i, quan hi tornis a enviar el document, arriba com una còpia en conflicte.

Res del que s'escriu a la Pi no es perd: si hi ha una versió que no ha arribat mai a Noto, no
s'hi envia res al damunt, i es desa al costat com una còpia en conflicte.

La connexió és per SSH, amb les claus de l'ordinador. Si Noto no troba la Pi a l'adreça de
*Preferències → Raspberry Pi* (per defecte, `pi1b`), la busca a la xarxa local i se'n desa l'adreça.
També s'hi pot posar a mà la IP que mostra la Pi en el mode esclau.

**Aparellar un ordinador.** La Pi només deixa entrar els ordinadors aparellats, i cada
ordinador s'aparella una sola vegada, sense terminal ni cap altre ordinador:

1. A la Pi, tria *aparella* al menú BYOK de Phileas. S'hi mostra un codi de 6 xifres, que
   val 2 minuts.
2. A Noto, *Fitxer → Pi → Aparella amb la Pi…* i escriu-hi el codi. Noto busca la Pi a la xarxa
   local i li envia la clau de l'ordinador; si l'ordinador no en té cap, abans la crea.
3. La Pi diu *Aparellat* i Noto ho comprova. Ja s'hi poden enviar documents.

Si s'envia un document a una Pi que no coneix l'ordinador, Noto ofereix d'aparellar-lo en
aquell moment. La Pi i l'ordinador han de ser a la mateixa xarxa. Cal el programa `ssh` de
l'ordinador: a Linux sol ser-hi (si no, el paquet `openssh-client` o, a Fedora, `openssh-clients`), i a Windows 10 i 11
també (si no, *Configuració → Sistema → Funcions opcionals → Client OpenSSH*).

Els ordinadors aparellats es guarden a la partició de textos de la targeta: posar-hi al dia
la imatge no els esborra. Amb una targeta nova, la Pi té una altra clau i Noto avisa que ha
canviat: cal oblidar l'antiga amb `ssh-keygen -R pi1b` (o amb la IP) en un terminal i tornar a
aparellar l'ordinador.
