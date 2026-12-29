# Cómo se usa Noto

Noto es una carpeta de archivos Markdown: un capítulo por archivo en el grupo *Manuscrito*,
y las fichas (personajes, lugares, notas, investigación) en los demás grupos del árbol. Todo
lo que escribes se queda en estos archivos, que se pueden abrir con Fàbula, con Obsidian o
con cualquier editor de texto. Las carpetas de los grupos conservan su nombre en catalán
(`personatges/`, `llocs/`…), que es el del formato de Fàbula.

Un clic en el árbol abre el documento y te deja en el árbol, para continuar con ↑ ↓; el
doble clic o Intro entran a escribir. El árbol siempre marca el documento abierto. La barra
espaciadora abre o cierra el nodo seleccionado (un grupo, un capítulo con escenas, una carpeta).
Los grupos y las carpetas del vault también se abren y se cierran con un clic; un capítulo,
que el clic abre en el editor, se despliega con la flecha.

Sin ningún documento abierto, en medio del editor está el botón *Nota nueva*: al pulsarlo,
eliges qué creas (un capítulo, una ficha de un grupo, una idea o, si el proyecto tiene vault,
una nota en la investigación). Sobre el editor, la barra del documento lleva dónde está el
documento (el grupo y, en el vault, las carpetas: *Investigación / Fuentes / Libro*) y, a la
derecha, *Ver* (el documento formateado en el panel de consulta), las imágenes y la cruz que
lo cierra. Un clic en un grupo o una carpeta de la ruta te lleva al árbol, con esa carpeta
abierta; el panel de consulta tiene la misma ruta. El botón derecho del editor, o sobre el capítulo en el árbol, lo
bloquea o lo desbloquea (el candado, 🔒): bloqueado no se puede escribir en él, pero el
documento sigue abierto. En el archivo, es `tancat: si`.

El lateral izquierdo (F8) también tiene una barra de botones arriba: la carpeta es el árbol
del proyecto, lo que se ve al abrirlo; la lupa, la búsqueda en todo el proyecto; el
rotulador, la lista de marcas por revisar; la cinta, los marcadores de los PDF, y la persona,
dónde aparece en el manuscrito la ficha seleccionada o abierta.

El lateral derecho (F9) tiene una barra de botones arriba para elegir el panel: los metadatos
del capítulo y de la escena, o las menciones del documento. F9 lo oculta y lo vuelve a mostrar
con el mismo panel, y Noto recuerda cuál era.

Un doble clic en el divisor del árbol lo ensancha (o lo estrecha) para que se lea entero el
nombre más largo de los que se ven; otro doble clic lo devuelve a la anchura de antes. En el
divisor del lateral derecho, el doble clic le devuelve la anchura de siempre, y en el del
editor y el panel de consulta, los reparte a partes iguales.

En las listas, Intro escribe la marca del elemento siguiente (`- `, o el número que toca:
`2. `, `3. `…) y actualiza los números de debajo; en un elemento vacío, la lista se acaba.
Si empiezas una línea con `1.-` o `1-`, al escribir el espacio se convierte en `1. `, que es
como Markdown hace las listas numeradas (Ctrl+Z lo deshace). Las citas (`> `) también se
continúan. Retroceso justo después de la marca la quita; Tab mete el elemento dentro del
anterior y Mayús+Tab lo saca. Ctrl+B y Ctrl+I ponen o quitan la negrita (`**`) y la
cursiva (`*`) en la selección o en la palabra del cursor. Con texto seleccionado, escribir
`*`, `=`, `[`, `(` o `"` lo envuelve; `[[` se cierra solo, y pegar una dirección web sobre
una selección la convierte en enlace. Fuera de la línea del cursor, los signos de formato
(`**`, `*`, `==`) no se ven, como los `#` de los títulos (*Ver → Oculta los signos de formato*). Con la cabecera
plegada (Ctrl+Mayús+Y, *Ver → Plegar la cabecera YAML y los enlaces*), de los enlaces
`[texto](dirección)` solo se ve el texto, en el color de los enlaces: el que tiene el cursor
se ve entero, para poder editarlo, y Ctrl+clic sobre el texto lo abre.

En los campos de la cabecera, los enlaces se escriben sin comillas: `llocs: [[Breda]][[Delft]]`,
o separados por comas. Al salir de la línea, Noto pone las comillas y los corchetes que pide
el formato (`llocs: ["[[Breda]]", "[[Delft]]"]`); Ctrl+Z lo deshace.

*Ver → Números de línea* muestra en el margen izquierdo el número de cada línea del archivo
(el de la línea del cursor, más marcado). Las líneas que el editor oculta, como la separación
entre párrafos o la cabecera plegada, no tienen, y la numeración da un salto: es la del
archivo, la que vería cualquier otro editor.

Alt+↑ y Alt+↓ mueven el párrafo del cursor por encima o por debajo del otro (con una
selección, todos los que toca). Un elemento de una lista se mueve solo, y un bloque de
código, entero. Se deshace con Ctrl+Z.

## Atajos principales

{{dreceres}}

Todos los atajos se pueden cambiar en *Editar → Preferencias → Atajos*. La paleta de
órdenes (Ctrl+P) encuentra cualquier acción por el nombre, y *Ir a un documento…* (Ctrl+O),
cualquier capítulo, escena, ficha o nota del vault.

## La barra de herramientas

Clic derecho en la barra (o *Ver → Personalizar la barra de herramientas…*, o *Editar →
Preferencias → Barra*) y eliges qué botones hay y en qué orden. A la izquierda están todas las
acciones, con un filtro; a la derecha, las de la barra: *Añadir* y *Quitar* (o un doble clic)
las pasan de un lado al otro, y se ordenan arrastrándolas o con *Arriba* y *Abajo*.

- *Separador* empieza un grupo nuevo de botones.
- *A la derecha* empuja los que vienen después hacia el extremo derecho.
- La casilla de un botón le pone el texto al lado del icono. Una acción sin icono siempre
  sale con texto.

La barra cambia mientras lo pruebas, y con *Cancelar* vuelve a ser como era. *Volver a la barra
de fábrica* deshace todos los cambios. Si falta algún botón de fábrica, la pestaña dice cuál.

## Temas de colores

*Ver → Temas* cambia los colores de todo Noto. Para hacer uno propio, *Ver → Temas → Editar los
temas…*: elige el que más se parezca, *Duplicar*, y cámbiale el nombre y los colores (haciendo clic
en la muestra o escribiendo el código, como `#1a2b3c`). Son siete: el fondo y el texto del editor,
los de los paneles, los de la selección y el de los enlaces; los demás se calculan.

- Los cambios se ven al instante en todo Noto, pero no se guarda nada hasta que aceptas. El tema
  elegido en la lista es el que se usa.
- Si una combinación cuesta de leer, el diálogo lo dice, pero puedes guardarla igualmente.
- Los temas de fábrica y el del sistema no se cambian: se hace una copia.
- *Exportar…* guarda el tema en un archivo `.json`, e *Importar…* añade uno, para llevarlo a otro
  ordenador o pasárselo a alguien. Un tema solo lleva colores y, si lo tiene, el fondo gráfico.

**Fondo gráfico**, si quieres: en el mismo diálogo, una *pauta* y un *resplandor* arriba, detrás del
texto del editor. Cada uno se pone y se quita con su casilla, y se elige el color y la intensidad (y,
de la pauta, el tamaño). La pauta puede ser una cuadrícula, puntos, cruces, rayas, un cuaderno francés
(Seyès), una isométrica o papel verjurado, el papel antiguo hecho a mano. Es fija: no se mueve con el
texto ni se alinea con él.
*Ver → Fondo gráfico del tema* lo oculta sin cambiar el tema.

Los temas son tuyos, no del proyecto. Como cualquier acción, un tema propio puede tener atajo.

## Datos del proyecto

*Proyecto → Datos del proyecto…* cambia el título, el subtítulo, la autoría, el idioma
(el del corrector y el de la compilación), el objetivo de palabras, la fecha límite, la
sinopsis y la lista de estados, que están en `projecte.md`. Los estados se pueden reordenar
(arrastrándolos o con *Subir* y *Bajar*) y cambiar de nombre con un doble clic: el nombre
nuevo pasa también a los capítulos, las fichas y las escenas que lo usaban, después de
confirmarlo y con una copia de cada archivo en `.versions/`. Quitar un estado de la lista
no cambia ningún archivo: lo que lo usaba lo conserva y se muestra como desconocido. La
lista no puede quedar vacía. Fàbula hace lo mismo con la tecla D.

El estado de un capítulo o de una escena se elige de esta lista, en el panel de metadatos y en
el outliner. En la cabecera (o en la línea de comentario de la escena), un clic en `estat:`
muestra los estados para elegir; uno que no está en la lista queda subrayado, y el panel lo
dice. Para usar uno nuevo, primero se añade aquí.

Un documento puede tener otro idioma para el corrector: lo dice el botón de la barra de estado
(`ca`, `es`…). Un clic (o Mayús+F7) pasa al idioma siguiente de los que tienen diccionario
(`ca` es el catalán de Cataluña; `es`, el castellano de España) y lo escribe en la cabecera del
documento (`idioma: es`); cuando vuelve al del proyecto, la clave desaparece. Se deshace con
Ctrl+Z. Con el corrector desactivado (F7), el botón sale en gris y también funciona. Una
variante (`ca_ES-valencia`, `es_MX`) se escribe a mano en `idioma:`.

En la barra de herramientas, el grupo *Idioma* tiene dos botones: uno activa o desactiva el
corrector (F7) y el otro elige el idioma, para el documento abierto o para todo el proyecto
(`projecte.md`).

## Estadísticas

*Proyecto → Estadísticas…* (una ventana que queda encima del editor y se puede apartar,
mientras se sigue escribiendo) muestra el diario de escritura: las palabras de hoy, de los
últimos 7 y 30 días, la racha de días seguidos, la media y el mejor día, con un gráfico de
las palabras de cada día y la tabla de los días. En la pestaña *Manuscrito*, cuántos
capítulos y palabras hay en cada estado, y cada capítulo con sus palabras y su objetivo. El
diario es `.fabula/diari.csv`, el mismo de Fàbula.

Si el proyecto tiene un objetivo de palabras (*Proyecto → Datos del proyecto…*), la pestaña
*Diario* dice cuántas faltan y, al ritmo de los últimos 30 días, cuándo se llega. Con una
fecha límite, también cuántas palabras hacen falta cada día para llegar a tiempo y cuántas
tocaban hoy. `noto resum` lo dice igual.

Las pestañas *Personajes*, *Lugares* y *Tiempo* usan los metadatos de las escenas (POV,
lugar, fecha y personajes, también los que heredan del capítulo):

- **Personajes**: una franja con el punto de vista a lo largo del libro (un tramo por escena,
  del color de su POV); en cuántas escenas y capítulos aparece cada uno (si es el POV o está en
  la lista de personajes), cuántas veces lo menciona el texto, en cuántas es el POV y qué parte
  del libro se cuenta desde su punto de vista, la primera y la última escena en que aparece, y
  la ausencia más larga (escenas seguidas en que no está). También aparecen las fichas que no
  se usan y, en gris, los nombres que no tienen ficha. Debajo, cuántas escenas comparte cada
  pareja de personajes.
- **Lugares**: escenas, capítulos, menciones y palabras de cada lugar, la primera y la última
  escena, y quién aparece en él.
- **Tiempo**: de qué fecha a cuál va la historia, los saltos atrás, las elipsis más largas (el
  tiempo que se salta entre una escena y la siguiente) y las palabras de cada mes (o de cada
  año, si la historia dura más de dos años).

La pestaña **Revisar** dice dónde los metadatos y el texto no coinciden: un personaje de la
lista que la escena no menciona (si no es su POV), o uno que el texto menciona varias veces y
no está. También las incoherencias: un personaje en dos lugares el mismo día (con fechas de un
día exacto) y, si su ficha dice `naixement:` o `mort:` (por ejemplo, `naixement: 1915-07-20`;
las claves van en catalán, como las demás del formato), dónde aparece antes de nacer o
después de morir. La plantilla de personaje ya trae las dos claves vacías, y al llevar una nota
del vault a Personajes se rellenan con las fechas de su cabecera (`nacimiento`, `born`,
`birth date`, `muerte`, `death`…). Con el nacimiento, la tabla de personajes da su edad, y debajo, en *Qué edad tienen*, se escribe (o se elige en el calendario) una fecha y
se ve la edad de cada uno, si aún no ha nacido o si ya ha muerto. Con doble clic en una escena de
cualquier tabla, o un clic en la franja, el editor va allí; en un nombre de personaje o de lugar (en el color de los enlaces), abre su ficha. `noto resum` también avisa de las
incoherencias.

Arriba de cada pestaña se dice cuántas escenas tienen el campo: si son pocas, las cifras dicen
poco. `noto resum` da un resumen.

## Dónde aparece una ficha

El botón derecho sobre una ficha del árbol → *Dónde aparece en el manuscrito…*, o
*Proyecto → Dónde aparece la ficha…* (Ctrl+Alt+U, con la ficha seleccionada o abierta), lista
en el lateral izquierdo las escenas donde aparece un personaje, un lugar o cualquier ficha:
porque es el POV, el lugar o uno de los personajes (también si lo dice el capítulo), por un
enlace `[[…]]` o porque se menciona el título o un alias. Las flechas llevan el editor a cada
lugar; Intro va, y Esc vuelve al árbol.

## Menciones de un documento

*Proyecto → Menciones del documento…* (Ctrl+Alt+B, con el documento seleccionado o abierto),
o el botón derecho sobre un documento del árbol o una nota de la investigación →
*Menciones…*, lista en el lateral derecho, como el panel de enlaces entrantes de Obsidian,
desde dónde se habla de ese documento en todo el proyecto y en el vault: arriba, los
**enlaces** `[[…]]` que llevan a él (por el nombre del archivo, el título o un alias), también
los de la cabecera (`font: "[[Parker 1972]]"`); abajo,
las **menciones sin enlace**, donde el texto dice el título o un alias sin enlazarlo (sin
mayúsculas ni acentos; no cuentan la cabecera, el código ni los comentarios). Las flechas
llevan el editor a cada lugar; Intro va, y Esc vuelve al editor. El panel sigue el documento
que abres, salvo los que abres desde el mismo panel (para recorrer sus menciones); ↻ vuelve a él
y también mira si hay notas nuevas en el vault. Con el botón derecho, una
mención sin enlace (o las de un documento, o todas) se convierte en enlace: la del documento
abierto, en el editor (se deshace con Ctrl+Z); las demás, en el archivo, con una copia en las
instantáneas. La primera vez se prepara el texto de todo el proyecto y el vault, y con un
vault grande tarda un poco.
De una ficha llevada desde la investigación, el grupo **A través de la investigación** añade los
enlaces que llevan a la nota de donde viene: los hechos, las cartas o las lecturas donde sale esa
persona.

## Etiquetas

Una **etiqueta** es una palabra que empieza con `#`, como `#vestimenta`, escrita en cualquier
lugar del texto (al principio de la línea o después de un espacio). `#vestimenta/sombreros`
es una etiqueta dentro de otra. También cuentan las de la cabecera, en `tags:` o `etiquetes:`
(`tags: [Delft, Vivienda]`). No distinguen mayúsculas: `#Delft` y `#delft` son la misma.
Las fichas nuevas llevan `tags:`, como las notas del vault y Obsidian.

*Proyecto → Etiquetas…* (Ctrl+Alt+E) las muestra en el lateral derecho, en árbol, con cuántas
veces salen. Si el proyecto tiene un vault, la lista de arriba elige de dónde son: *En el
vault de investigación* (de partida), *En el proyecto* o *En el proyecto y en el vault*; si no
tiene ninguno, la lista sale desactivada (se elige uno en *Proyecto → Vault de investigación…*). Se
pueden ordenar alfabéticamente o por frecuencia, y la casilla las filtra. Haz clic en una (o
Intro) y la búsqueda muestra dónde sale. ↻ vuelve a mirar el vault.

## Tareas

Una **tarea** es una línea de lista con una casilla: `- [ ] Pedir el libro`. Para marcarla como
hecha, escribe una `x` dentro: `- [x]`. También valen `- [/]` (empezada) y `- [-]` (cancelada).
Al final de la línea se pueden añadir fechas y prioridad, con los signos del complemento *Tasks*
de Obsidian, y las mismas notas sirven en los dos programas:

| Signo | Qué dice | Ejemplo |
|---|---|---|
| 📅 | vencimiento | `- [ ] Devolver el libro 📅 2027-01-15` |
| ⏳ | cuándo piensas hacerla | `⏳ 2027-01-10` |
| 🛫 | a partir de cuándo | `🛫 2027-01-07` |
| ✅ | cuándo se hizo | `✅ 2027-01-12` |
| 🔺 ⏫ 🔼 🔽 ⏬ | prioridad, de la máxima a la mínima | `- [ ] Llamar al archivo ⏫` |

Las fechas van siempre como `2027-01-15`, y los signos, después del texto: si detrás de un signo
hay más texto, cuenta como texto.

No hace falta recordar los signos. Dentro de una tarea, escribe un espacio y **`;`** y sale la lista:
vencimiento, día programado, día de inicio, prioridad y repetición. Las letras que añadas la filtran:
`;v` es el vencimiento. Elige con ↑ y ↓ y pulsa Intro o Tab; Esc la cierra. De una fecha salen entonces
los días: elige uno o escribe `mañana`, `lunes`, `3` (dentro de 3 días, semanas o meses) o `15/1`.
**Ctrl+Espacio** abre la misma lista sin el `;` y, sobre una fecha que ya está, sirve para cambiarla.

*Proyecto → Investigación → Tareas…* (Ctrl+Alt+X), o el botón de la barra de herramientas que hay al lado de *Tabla*, las muestra en el lateral derecho, del proyecto y
del vault. La lista de arriba elige de dónde son: del proyecto, del vault, de los dos o de una
carpeta del vault (*En la carpeta…*), con las subcarpetas. Las dos listas de debajo del filtro eligen si se ven las
pendientes, solo las empezadas o las que están por hacer, las hechas o todas, y si van por fecha
(las atrasadas primero), por prioridad, por estado o por documento. Las pendientes son las que
están por hacer y las empezadas, que llevan un ◐ delante; las canceladas solo se ven con *Todas*. La fecha que
cuenta es el vencimiento o, si no hay, el día programado (⏳). Un clic lleva el editor a la tarea;
el doble clic o Intro van a ella. Desmarca *Tareas sin fecha* para ocultar las que no tienen ni
vencimiento ni día programado. La carpeta y esta casilla se recuerdan para cada proyecto. Con el ratón encima se ven el documento y todas las fechas. 

Con el botón derecho sobre una tarea, en la lista o en la tabla de un bloque `tasks`, puedes darla
por hecha (le pone la fecha, ✅), dejarla por hacer, empezada o cancelada, aplazarla los días que
quieras y cambiar su prioridad. Una atrasada se aplaza a partir de hoy. Solo cambia la línea de
la tarea. En el documento abierto se puede deshacer con Ctrl+Z; de los otros se guarda antes una
copia en las instantáneas. De las que llevan 🔁, Noto no crea la repetición siguiente: te lo
recuerda cuando das una por hecha.

**Una lista de tareas dentro de un documento.** Escribe un bloque de código con la palabra `tasks` y
una instrucción por línea, en inglés, como en el complemento de Obsidian:

    ```tasks
    not done
    due before next month
    path includes Fuentes
    sort by due
    group by filename
    ```

En la vista de lectura (Ctrl+Alt+L) se ve como una tabla, siempre al día; un clic en una tarea lleva
el editor a su línea. En el editor y en los documentos exportados está el bloque tal como lo has
escrito. En una nota del vault salen las tareas del vault; en un documento del proyecto, también las
del proyecto.

| Instrucción | Qué hace |
|---|---|
| `not done`, `done` | las pendientes (también las empezadas), las terminadas (también las canceladas) |
| `status.type is IN_PROGRESS` | solo las empezadas, `- [/]`; `TODO`, las que están por hacer; `DONE`, las hechas; `CANCELLED`, las canceladas |
| `due before 2027-01-15`, `due this week`, `due today` | por el vencimiento (también `scheduled`, `starts`, `done`) |
| `no due date`, `has due date` | sin vencimiento, o con |
| `priority is high`, `priority above none` | por la prioridad |
| `path includes Fuentes`, `tags include #archivo`, `description includes carta` | por el lugar, la etiqueta o el texto |
| `(due today) OR (priority is high)` | combinadas con `AND`, `OR` y `NOT`, cada una entre paréntesis |
| `sort by due`, `sort by priority reverse` | el orden |
| `group by filename`, `group by due`, `group by priority`, `group by status.type` | en grupos |
| `limit 20`, `hide backlink`, `hide due date` | cuántas, y qué columnas no se ven |

Si una línea no se entiende, la lectura lo dice y no hace la lista.

## Esquema del documento

*Ver → Esquema del documento* (Ctrl+Alt+O) muestra en el lateral derecho los títulos del
documento abierto (`#`, `##`, `###`…), anidados, con las palabras de cada sección. En un
capítulo, las escenas (`###`) también salen. La sección donde está el cursor queda marcada.
Un clic lleva el editor al título (con las flechas recorres el documento sin salir de la
lista); el doble clic o Intro van allí. ⊞ y ⊟ despliegan y pliegan todo el árbol, y la
casilla de arriba filtra los títulos. Alt+↑ y Alt+↓ mueven la sección elegida, con las de
dentro, por encima o por debajo de la de al lado del mismo nivel; Ctrl+Z lo deshace.

## Línea temporal

Arriba del outliner, *Línea temporal* pone las escenas por la fecha de la historia (el
metadato `data`, o el del capítulo), no por el orden del texto: primero las que tienen fecha
y, al final, las que no. ↶ marca un salto atrás, donde el texto vuelve a un momento anterior
(un recuerdo, un flashback). *Manuscrito*, al lado, vuelve a él. Es la misma línea temporal
de Fàbula.

## Escenas

*Proyecto → Escena nueva…* (también en el botón derecho del editor, del árbol y del outliner)
escribe `### Título` después de la escena donde está el cursor. *Dividir la escena aquí…*
empieza una escena nueva en el párrafo del cursor. Alt+Mayús+↑ y Alt+Mayús+↓ mueven la escena
del cursor (o la seleccionada en el árbol o en el outliner) por encima o por debajo de la de al
lado, dentro del capítulo; con un capítulo seleccionado, mueven el capítulo. Todo se deshace
con Ctrl+Z.

*Mover la escena a otro capítulo…* la lleva al final del capítulo que se elige; Alt+Mayús+↑/↓
en la primera o la última escena, después de preguntarlo, la pasan al capítulo de al lado.
*Dividir el capítulo en esta escena…* hace un capítulo nuevo, justo detrás, con esa escena y
las siguientes. *Unir con el capítulo siguiente…* trae las escenas del siguiente y deja su
archivo en la papelera. Estas tres escriben archivos: no se deshacen con Ctrl+Z, pero antes se
hace una instantánea de cada uno (*Archivo → Versiones anteriores…*). Si la escena heredaba del capítulo
el POV, el lugar, la fecha, los personajes o el estado, se escriben en ella para que no
cambien. Un capítulo bloqueado no se toca. Los enlaces `[[capítol#escena]]` que llevaban a las
escenas que cambian de capítulo se reescriben en todo el proyecto para que sigan llevando a
ellas (los de un capítulo bloqueado no: Noto lo dice antes).

## Escenas

Un título de tres almohadillas abre una escena, hasta el título siguiente:

    ### La cocina
    <!-- pov: Anna; lloc: el mas; data: 1936-07 -->

La línea de comentario justo debajo, si la hay, son los metadatos de la escena. Las claves
(`pov`, `lloc`, `data`…) son las del formato y van en catalán. También se pueden cambiar en
el panel de metadatos (F9), sin tener que saber cómo se escriben: *Proyecto → Metadatos de
la escena…*, o el botón derecho del editor dentro de una escena, lo abre con la escena del
cursor. En el panel:

- La **sinopsis**, la del capítulo y la de la escena, puede tener varios párrafos: Intro crea
  uno nuevo. En el archivo queda en una sola línea, con `¶` entre párrafos, para que Fàbula la
  pueda leer.
- La **fecha** se puede elegir en el calendario (el botón de al lado). Debajo eliges qué
  parte se quiere: el día, solo el mes o solo el año, si no se sabe exactamente cuándo pasa.
  También se puede escribir como quieras: `01/10/1657`, `1-10-1657`, `1 de octubre de 1657`,
  `octubre de 1657`… En el fichero se guarda como `1657-10-01`, la forma que entiende Fàbula.
  Noto también entiende las que ya están de otra manera; *Revisar*, en las estadísticas, dice
  cuáles son.
- Los **personajes** son etiquetas. La cruz quita uno; para añadir otro, escribe el nombre al
  final (se completa con las fichas) y pulsa Intro o escribe una coma. Retroceso, con el
  campo vacío, quita el último. La flecha de al lado tiene la lista de fichas para marcarlas.
- Un **nombre que no tiene ficha** (en el POV, el lugar o los personajes) se marca: debajo del
  campo está *Créala*, y las etiquetas tienen el borde punteado y un menú para crearla. La
  ficha se crea en el grupo que corresponde y no se abre: sigues en el capítulo.
- Si un valor **no se puede escribir** (una fecha que no es válida, un `;`), se dice debajo
  del campo, y el archivo no cambia.
- Lo que la escena no dice, lo hereda del capítulo, y se ve en gris. Quitar o añadir un
  personaje a una escena que los heredaba parte de los del capítulo.

El panel solo es una manera de ver y escribir esta línea: todo lo que se cambia en él va al
archivo, como si lo hubieras escrito tú, y se deshace con Ctrl+Z.

El editor oculta los `#` de los títulos, como Obsidian, y solo los muestra
cuando el cursor está en la línea del título (*Ver → Oculta los # de los títulos*, o en
Preferencias → Editor, donde se puede desactivar). El archivo no cambia.

## Buscar en todo el proyecto

*Editar → Buscar en todo el proyecto…* (Ctrl+Mayús+I) busca en todos los capítulos y fichas,
también lo que todavía no se ha guardado. Ocupa el lugar del árbol, con los resultados
agrupados por documento. Como en la búsqueda del documento, no distingue mayúsculas ni
acentos si no lo pides, y `l'Anna` encuentra `l’Anna`. Se puede buscar solo en el
manuscrito, solo en las fichas o, si el proyecto lo tiene, en el vault de investigación
(todas las notas del vault). Con la flecha abajo pasas a los resultados, y moverte por ellos
abre cada lugar en el editor sin salir de la lista; Intro va allí. La barra de búsqueda del
editor se queda con la misma búsqueda, para que F3 siga por el documento. Esc vuelve al árbol.

`tag:vestimenta` encuentra la etiqueta `#vestimenta` (y las de dentro, como
`#vestimenta/sombreros`), en el texto y en la cabecera.

### Consultas

La casilla también entiende **consultas**, para encontrar documentos que cumplen varias
condiciones a la vez, sobre todo en el vault de investigación:

- `Anna AND Delft`, `Delft OR Leiden`, `NOT carta` y paréntesis:
  `Anna AND (Delft OR Leiden) NOT carta`. Dos condiciones seguidas sin nada en medio
  también significan `AND`, y `-carta` es `NOT carta`.
- `"frase exacta"`, entre comillas.
- Comodines: `cas*` (casa, casamiento…), `*mente`, `c?sa` (casa, cosa). Son palabras enteras.
- Proximidad: `carta NEAR Anna` (a 10 palabras como mucho, en cualquier orden), `NEAR/3`
  (a 3 palabras), `NEAR/S` (en la misma frase) y `NEAR/P` (en el mismo párrafo).
- Búsqueda aproximada: `Vermeer~` encuentra también las palabras que se le parecen
  (`Vermer`, `Vemreer`…), para los errores de tecleo o de OCR. `~2` dice cuántos cambios se
  admiten.
- Etiquetas: `tag:viaje -tag:hecho`.
- Campos de la cabecera: `estat:esborrany` (lo contiene), `estat=final` (es exactamente),
  `estat:*` (lo tiene), `NOT resum:*` (no lo tiene), `estat<>final`, y comparaciones de
  números y de fechas: `paginas>100`, `data>=1657`, `data<1-11-1657`. Una fecha incompleta
  solo cuenta si es seguro: `data: 1657` no es ni antes ni después del 1 de junio de 1657.
  La clave no distingue mayúsculas ni acentos (`capitol=3` encuentra `capítol: 3`), y un
  valor que es un enlace (`llocs: ["[[Breda]]"]`, `font: "[[Parker 1972|Parker]]"`) vale por
  el nombre de la nota: `llocs=Breda`, `font="Parker 1972"`.

Una búsqueda es una consulta cuando lleva `AND`, `OR` o `NOT` en mayúsculas, un campo con
valor, un comodín pegado a una palabra, una `palabra~` o una `-palabra` detrás de otra; si no, se busca el texto tal cual, como siempre
(`¿qué?` o `Nota: res` se siguen buscando tal como se escriben). Las opciones de mayúsculas,
acentos y palabra entera también cuentan. El resultado son los documentos que encajan, con
las condiciones que se cumplen marcadas; un documento que encaja solo por un `NOT` sale sin
nada marcado, y al elegirlo se abre. Si la consulta no se entiende, el panel dice por qué.
Con una consulta no se puede reemplazar.

#### Ejemplos

Supongamos un vault de investigación con notas de lectura como esta:

```
---
autor: Simon Schama
any: 1987
tipus: libro
estat: leido
paginas: 698
tags: [holanda, siglo-xvii]
---
# The Embarrassment of Riches

La cultura holandesa del Siglo de Oro: la casa, la mesa, el comercio de Delft…
```

| Consulta | Encuentra |
|---|---|
| `Delft AND Leiden` | las notas que hablan de las dos ciudades |
| `Delft OR Leiden` | las que hablan de alguna |
| `Delft -Amsterdam` | las de Delft que no mencionan Amsterdam |
| `"Siglo de Oro" AND (pintura OR pintores)` | la frase exacta y alguna de las dos palabras |
| `comerc* AND puert*` | comercio, comerciantes… y puerto, puertos… |
| `tag:holanda -tag:leido` | las etiquetadas `#holanda` (o `#holanda/…`) sin `#leido` |
| `tipus=libro AND estat:pendiente` | los libros que aún están por leer |
| `autor:schama` | las notas de un autor (el campo contiene «schama») |
| `any>=1980 AND any<2000` | las obras de los años ochenta y noventa |
| `paginas<200 tipus=articulo` | los artículos cortos |
| `data>=1650 AND data<1-1-1660` | las notas fechadas entre 1650 y 1659 |
| `estat:* NOT estat=leido` | las que tienen estado y no es `leido` |
| `NOT tags:*` | las notas sin ninguna etiqueta en la cabecera, para ordenarlas |
| `tipus:*` | las que tienen el campo `tipus`, sea cual sea |

Con la proximidad se encuentran ideas que van juntas, no solo palabras que salen en la
misma nota:

| Consulta | Encuentra |
|---|---|
| `Vermeer NEAR/5 luz` | «luz» a cinco palabras o menos de «Vermeer» |
| `Delft NEAR/S (pintor* OR pintura)` | Delft y la pintura dentro de la misma frase |
| `carta NEAR/P (Anna OR Pere)` | un párrafo que habla de una carta y de Anna o Pere |
| `"Siglo de Oro" NEAR/10 comerc*` | la frase exacta y comercio, comerciantes… cerca |
| `agua NEAR/S pozo -sequía` | el agua y el pozo en la misma frase, en notas sin «sequía» |

**Búsqueda aproximada.** Una palabra acabada en `~` encuentra también las que difieren en
pocas letras: una de más, una de menos, una cambiada o dos contiguas intercambiadas.
Cuántas, depende de la longitud: ninguna hasta 3 letras, una hasta 6 y dos a partir de 7. Con
un número se indica exactamente: `~0` (solo la palabra, con las opciones de mayúsculas y
acentos), `~1`, `~2` o `~3`. Son siempre palabras enteras, y no puede haber comodines ni
frases.

| Consulta | Encuentra |
|---|---|
| `Vermeer~` | Vermeer, Vermer, Vemreer, Veermer… (también mal transcrito por el OCR) |
| `Huygens~2 NEAR/S carta` | Huygens escrito de cualquier manera, cerca de una carta |
| `Leeuwenhoek~ OR Leuwenhoek~` | las grafías antiguas y modernas del nombre |
| `Delft~1 tipus=libro` | los libros que dicen Delft, aunque sea con una errata |

`NEAR` liga más que `AND`: `tipus=libro Delft NEAR/S puerto` significa los libros donde Delft y
puerto están en la misma frase. A ambos lados puede haber palabras, frases, comodines,
etiquetas o grupos con `OR`, pero no campos (no están en el texto). Una frase acaba con un
punto, una interrogación, una exclamación o puntos suspensivos; las abreviaturas (`Sr.`,
`pág.`) y las iniciales (`J. Puig`) no la cortan. Un párrafo acaba con una línea vacía, un
título o un elemento de lista.

En el manuscrito funciona igual con los campos de los capítulos y las fichas: `estat=esborrany
AND pov:Anna`, `lloc:Delft -personatges:Pere`, `objectiu>3000`.

**Por escenas.** Con la casilla *Por escenas* (en todo el proyecto o en el manuscrito), cada
escena se mira por separado: las palabras tienen que estar dentro de la misma escena, y los
campos son los de la escena (la línea `<!-- pov: …; lloc: … -->`) y, los que no dice, los del
capítulo. Los resultados se agrupan por escena dentro de cada capítulo. El preámbulo de un
capítulo con escenas no es de ninguna escena; un capítulo sin escenas se mira entero. Por
ejemplo:

| Consulta | Encuentra |
|---|---|
| `pov:Anna AND carta` | las escenas que cuenta Anna donde sale una carta |
| `lloc:Delft data>=1657-06` | las escenas en Delft a partir de junio de 1657 |
| `personatges:Pere NOT pov:Pere` | las escenas donde sale Pere sin ser el narrador |
| `NOT data:*` | las escenas que aún no tienen fecha, ni propia ni del capítulo |
| `estat=esborrany Anna NEAR/S Pere` | escenas en borrador donde Anna y Pere salen en la misma frase |

Una escena que encaja sin nada que marcar dentro (por un `NOT`, o por un campo que hereda del
capítulo) se marca en el título `###`, para poder ir a ella.

También desde la línea de órdenes, con el proyecto o directamente con un vault (`-e` es
*Por escenas*):

```
noto cerca ~/Libros/Delft "estat=esborrany AND pov:Anna"
noto cerca -e ~/Libros/Delft "pov:Anna AND carta NEAR/S Pere"
noto cerca --vault ~/Investigacion "tipus=libro AND any<1900 -tag:leido"
noto cerca --vault ~/Investigacion "Vermeer NEAR/5 luz"
noto cerca --vault ~/Investigacion "tipus=libro" --ordre camp:any --desc
noto cerca --vault ~/Investigacion "Vermeer~ NEAR/S luz" --ordre rellevancia
```

#### Ordenar, refinar y guardar consultas

Debajo de las opciones está el **orden** de los documentos encontrados: el del árbol (el de
siempre), por **relevancia** (los que más tienen que ver con la búsqueda, primero), por
coincidencias (los que tienen más, primero), por título, por fecha de
modificación (los tocados hace menos, primero) o por el valor de un campo de la cabecera
(*Por un campo…*, que pide la clave: `any`, `data`, `autor`…). La flecha del lado (↑ ↓)
cambia el sentido. Por campo, los números y las fechas se ordenan como tales (`1650` va antes
que `1650-03` y que `1900`), y los documentos que no tienen el campo van siempre al final.

La relevancia funciona como los buscadores: pesa más una palabra rara (que sale en pocos
documentos) que una muy común, cuenta las repeticiones pero cada vez menos, tiene en cuenta
que un documento largo tiene más palabras por azar, y las coincidencias en la cabecera o en
un título `#` cuentan más. Por ejemplo, `Vermeer~ OR Fabritius` pone primero las notas que
hablan de Fabritius, que hay pocas, o que llevan Vermeer en el título.

**Refinar** hace que las búsquedas siguientes se hagan solo dentro de los documentos
encontrados ahora, para ir estrechando paso a paso; se puede refinar más de una vez, y la ✕
de la franja que lo indica vuelve a buscar en todas partes.

La **★**, a la izquierda de la consulta, guarda la consulta que hay (el texto, dónde se busca, las opciones y el orden) con un
nombre, y la lista de las guardadas vuelve a ella con un clic. También se pueden eliminar. Se
guardan para cada proyecto, en los datos de Noto del ordenador, no dentro del proyecto.

Para clasificarlas, el nombre puede llevar una sección delante: guardada como
`Biografías/Fabritius, Carel`, sale en el menú de la ★ dentro de *Biografías*. Puede haber una
dentro de otra (`Lugares/Delft/Explosión`), y mientras se escribe se proponen las que ya hay.
El nombre de la que se usa se ve en negrita delante del número de documentos encontrados, con
«(modificada)» si se ha retocado. Para mover una ya guardada, se abre, se guarda con el nombre
nuevo y se elimina la antigua.

Por ejemplo, en el vault de investigación:

| Qué se quiere | Cómo |
|---|---|
| los libros, del más nuevo al más antiguo | `tipus=libro`, orden *Por campo: any* con ↓ |
| las notas que mencionan más veces a Vermeer | `Vermeer`, orden *Por coincidencias* |
| lo que se ha tocado esta semana sobre Delft | `Delft`, orden *Por fecha de modificación* |
| ir estrechando | `tag:holanda`, **Refinar**, después `pintura`, **Refinar**, después `Vermeer NEAR/S luz` |
| tener a mano las lecturas pendientes | `tipus:* estat=pendiente`, **★ → Guardar la consulta…** «Por leer» |

En el manuscrito, guardar `NOT data:*` *Por escenas* (con el nombre «Escenas sin fecha») da una
lista de trabajo que se puede volver a mirar siempre que haga falta.

*Editar → Reemplazar en todo el proyecto…* (Ctrl+Alt+H) abre el mismo panel con una casilla
más, *Reemplazar por*. *Reemplazarlas todas…* cambia todas las coincidencias después de
preguntarlo. El documento abierto se puede deshacer con Ctrl+Z; de los demás queda una
instantánea. Los capítulos bloqueados no se tocan.

### Carpetas dinámicas

*Proyecto → Carpetas dinámicas…* (Ctrl+Alt+C), o el botón de la carpeta en el lateral
derecho, agrupa los documentos por el valor de un campo de la cabecera: se elige el campo
(la lista propone los que hay, los más usados primero, y se puede escribir otro) y cada
valor es una carpeta con los documentos que lo tienen. No se mueve ni se crea nada: las
carpetas se hacen cada vez con lo que dicen las cabeceras, y cambian solas cuando se cambia
un campo.

- Un campo con una lista (`personatges: [Anna, Pere]`, o `Anna, Pere`) pone el documento en
  cada carpeta. En un texto, varios valores se separan con punto y coma (`autor: Martínez,
  José; Mesalles, Olga`); una coma sola no separa (`autor: Israel, Jonathan I` es un solo
  autor), salvo en los personajes y las etiquetas.
- Un valor que es un enlace (`"[[Breda]]"`, `[[Breda|texto]]`) va a la carpeta del
  nombre de la nota, `Breda`. El campo no distingue mayúsculas ni acentos: `capítol` y
  `capitol` hacen las mismas carpetas.
- Un campo con fechas hace una carpeta por año y, dentro, una por mes.
- Los documentos que no tienen el campo van a *(sin valor)*, al final.
- En el manuscrito, *Por escenas* agrupa las escenas, con los campos que heredan del capítulo.
- *Solo los de la búsqueda* agrupa solo lo que ha encontrado la búsqueda en todo el proyecto.
- *Ordenar por valor* ordena las carpetas por el valor (números y fechas de menos a más, después los
  textos); *Ordenar por número de documentos*, las más llenas primero.

Un clic en un documento lo abre (una escena, en su sitio). Un doble clic en una carpeta (o
Intro) abre su consulta en la búsqueda, por ejemplo `autor=Puig` o `NOT data:*`.

Por ejemplo:

| Qué se quiere ver | Campo | Opciones |
|---|---|---|
| las lecturas del vault por autor | `autor` | en el vault de investigación |
| las fuentes por años y meses | `data` o `any` | en el vault de investigación |
| en qué estado está cada capítulo | `estat` | en el manuscrito |
| las escenas de cada narrador | `pov` | en el manuscrito, *Por escenas* |
| dónde sale cada personaje, los más presentes primero | `personatges` | *Por escenas*, *Ordenar por número de documentos* |
| las notas sobre Delft, por tipo | `tipus` | buscar `Delft` y *Solo los de la búsqueda* |

También desde la línea de órdenes (sin campo, lista los que hay):

```
noto agrupa ~/Libros/Delft estat
noto agrupa -e ~/Libros/Delft pov
noto agrupa --vault ~/Investigacion autor -c "tag:holanda"
noto agrupa --vault ~/Investigacion
```

### Tabla de resultados

*Ver → Tabla de resultados* (Ctrl+Alt+Y, o el botón *Tabla* de la barra) pone en el lugar del editor los documentos que
encuentra una consulta, con los campos de la cabecera que se quieran en columnas. La consulta
es la misma que en la búsqueda (*Consultas*, más arriba); vacía, salen todos los documentos.

- *Dónde*: todo el proyecto, el manuscrito, las fichas, el vault o, con *En la carpeta…*, una
  carpeta del vault con sus subcarpetas.
- *Columnas*: un clic en el campo vacío (o ↓) muestra los campos que hay; también se puede
  escribir el nombre e Intro. La × de una etiqueta la quita.
  Al principio están los campos más usados. Arrastrando una cabecera se cambia el orden.
- Un clic en una cabecera ordena por esa columna; otro, al revés; el tercero vuelve al orden
  del árbol. Las fechas se ordenan como fechas, también `1 d'octubre de 1657`, y los
  documentos sin el campo van al final.
- Intro o un doble clic en una fila abre el documento (una escena, en su sitio). Encima sale
  una tira: *Tabla: …* vuelve a la tabla, tal como estaba, y las flechas pasan al
  resultado anterior o al siguiente sin volver a ella. La × quita la tira.
- El botón del ojo activa la *vista previa*: la fila elegida, con un clic o ↑ ↓, se lee en el
  panel de consulta sin dejar la tabla. Al salir de la tabla, el panel vuelve a ser como era.
- En el manuscrito, *Por escenas* hace una fila por escena.
- El botón de la lupa pasa la consulta a la búsqueda, que muestra dónde sale dentro del texto;
  en la búsqueda, el botón de la tabla hace el camino contrario.
- **★ → Guardar la tabla…** la guarda con un nombre: la consulta, dónde se busca (el proyecto,
  el vault, una carpeta…), las columnas con su anchura y el orden. Para cambiar una, se abre, se
  retoca y se vuelve a guardar: Noto ya propone el nombre que tenía.
  Como las consultas, se pueden clasificar en secciones: `Biografías/Fabritius, Carel`.
- **★ → Exportar las tablas…** pone las tablas guardadas que se elijan en un archivo `.json`, e
  **★ → Importar tablas…** las añade a las de otro proyecto o de otro ordenador. Van las
  consultas, con su sección, no los documentos que encuentran. Si ya hay una distinta con el mismo nombre,
  Noto pregunta si se sustituye o se conservan las dos.

La tabla solo lee: para cambiar un campo, se abre el documento.

| Qué se quiere ver | Consulta | Columnas |
|---|---|---|
| los hechos de 1657 en Leiden | `tipus=fet AND data=1657 AND llocs=Leiden` | `data`, `persones`, `font` |
| las lecturas pendientes | `tipus:* AND estat=pendent` | `tipus`, `autor`, `any` |
| las escenas de Anna | `pov=Anna`, *Por escenas* | `data`, `lloc`, `estat` |

Desde la línea de órdenes sale separada por tabuladores, para abrirla con una hoja de cálculo:

```
noto taula --vault ~/Investigacion data llocs persones -c "tipus=fet" -o data > hechos.tsv
```

## Plan del libro

*Visualiza → Plan del libro* (Ctrl+Alt+Mayús+P) muestra el libro por las sinopsis: cada capítulo
con la suya y, al lado, las escenas. Leyéndolas de arriba abajo, se tiene el resumen del libro.
El botón *Escenas* las oculta y deja solo los capítulos. Es una vista del outliner, como
*Manuscrito* y *Línea temporal*, con los mismos filtros.

- **Editar**: doble clic en el título o en la sinopsis (si está vacía, basta un clic). Con el
  teclado, Intro edita la sinopsis y F2, el título. Al escribir, Intro crea un párrafo nuevo, Tab
  pasa a la sinopsis siguiente y Esc termina. Todo se guarda solo.
- **Crear**: *+ Capítulo* y *+ Escena* piden el título y, si se quiere, la sinopsis, sin salir
  del Plan. Ctrl+N pone el capítulo nuevo después del elegido.
- **Moverse**: ↑ y ↓ pasan de una pieza a otra, ← vuelve al capítulo y → va a la primera escena.
  Ctrl+Intro, o un doble clic fuera del texto, abre la pieza en el editor.
- **Reordenar**: arrastra un capítulo o una escena; una línea dice adónde irá. Una escena puede ir a
  cualquier punto de otro capítulo. Con el teclado, Alt+Mayús+↑ y ↓. Esc, al arrastrar, lo
  cancela.
- **Deshacer**: el botón *Deshacer* o Ctrl+Z deshacen los movimientos, uno tras otro, hasta que se
  cierra el proyecto; Ctrl+Mayús+Z los rehace. Si el texto de una escena movida ha cambiado
  después, no se deshace y Noto lo dice.

**Para revisar**, cada tarjeta tiene a la izquierda una raya con el color de su estado (una escena sin
estado propio, el del capítulo) y, si tiene texto, una barra con la longitud, comparada con el
capítulo o la escena más largos del libro. Abajo del todo está la leyenda, con cuántas piezas hay en
cada estado. El filtro *Huecos* deja solo las que no tienen sinopsis o no tienen texto: con *Sin
sinopsis*, escribe y pulsa Tab para ir llenándolas una tras otra.

*Archivo → Exportar → Exportar el resumen del libro…* hace un documento (Word, PDF, Markdown…) con los títulos y
las sinopsis, con las escenas o sin ellas. Va todo el libro, aunque haya un filtro puesto.

**La bandeja** es la franja de abajo, para las piezas que aún no sabes adónde van. Arrástralas ahí
(o botón derecho, *Apartar a la bandeja*) y, cuando lo sepas, arrástralas hacia el libro. No se
compilan ni cuentan como palabras del manuscrito. Doble clic abre una en el editor. Están en la
carpeta `safata/` del proyecto: los capítulos, con su archivo, y las escenas, en
`escenes-soltes.md`.

Los demás metadatos están en el panel (F9). Si cambias el título de una escena, los enlaces
`[[capítulo#escena]]` que llevaban a ella no cambian.

## Outliner

*Ver → Outliner* (Ctrl+Mayús+L) muestra el manuscrito en una tabla, un capítulo o una escena
por fila. Cada celda se edita en su sitio: doble clic, F2 o empezando a escribir, e Intro
para terminar. El botón derecho abre un menú para cambiar el estado, editar el POV, el
lugar, la fecha, los personajes, la sinopsis o el objetivo, bloquear o desbloquear el capítulo,
abrirlo en el editor o consultarlo en el panel. Al escribir el POV, el lugar o los
personajes, se sugieren las fichas del proyecto. Un capítulo bloqueado (🔒) no se puede editar
hasta que lo desbloqueas. Con Ctrl+clic o Mayús+clic se seleccionan varias filas; el botón derecho
cambia el estado de todas a la vez.

Arriba se elige la vista, *Manuscrito* o *Línea temporal*. Un clic en el nombre de una columna
ordena por esa columna; el tercer clic, o un clic en la vista marcada, vuelve al orden de
siempre. Se puede filtrar por texto, estado, POV, personaje (donde es el POV o sale en la
lista) y lugar.

*Columnas* (o el botón derecho sobre los nombres de las columnas) elige cuáles se ven; de
fábrica, *Lugar* y *Bloqueado* están ocultas. La sinopsis se lee entera, en varias líneas, si no
desactivas *Sinopsis entera*; la que una escena hereda del capítulo no se repite entera. Noto
recuerda las columnas y la anchura que les das.

El panel de metadatos (F9) muestra los de la fila elegida, y se pueden cambiar sin abrir el
capítulo.

## Panel de consulta

Para leer una ficha u otro capítulo mientras escribes: *Ir → Consultar un documento…*
(Ctrl+Mayús+J), o *Ver* en el menú contextual del árbol, que lo muestra formateado. Se abre al lado
del editor y es solo para leer: el documento que se edita sigue siendo el del editor. Si el
archivo cambia, el panel se refresca sin perder el sitio. Ctrl+2 lleva allí el teclado y Esc
vuelve al editor. Con el teclado en el panel, Inicio y Fin (o Ctrl+Inicio y Ctrl+Fin) van al
principio y al final del documento, también en un PDF o un EPUB. Ctrl+F busca en él (también en un PDF y en modo lectura) y F3 va
a la siguiente. Si el panel muestra el mismo documento que el editor, se desplazan juntos
(también en modo lectura); el botón de la cadena de la cabecera lo desactiva, para leer otra
parte del documento mientras escribes.

En modo lectura, las imágenes `![[…]]` se ven en su sitio, y *Ver* sobre una escena del
árbol va a ella (la lectura no muestra su título: se va por el primer párrafo).

Las imágenes de Markdown, `![texto](imagenes/foto.png)` (la ruta, desde la nota) y
`![texto](https://…)`, también se ven en el editor y en la lectura, como las `![[…]]`; un
tamaño, como en Obsidian: `![texto|200](…)`. Las de Internet solo se leen con el botón de las
imágenes encendido (Visualizar → *Mostrar las imágenes*): con el botón apagado, Noto no se
conecta a ningún sitio. No se guardan: se quedan en la memoria mientras Noto está abierto.

El botón del panel en la barra de herramientas lo muestra y lo oculta. En la cabecera del
panel, ⇄ lo lleva al otro lado del editor (izquierda o derecha) y ⇅, arriba o abajo: si
estaba al lado, primero lo pone arriba o debajo, y otro clic lo cambia. Noto recuerda dónde
lo dejaste.

También se pueden leer los PDF y las imágenes del vault de investigación: páginas ajustadas
al ancho, con − y + (o Ctrl+rueda) para hacer zoom. El botón de la cabecera los abre con el
programa del sistema, si hace falta. En *Preferencias → Investigación* se puede elegir que
se abran siempre fuera. Para ir a una página de un PDF, escríbela en la caja *pág.* (o
Ctrl+Alt+G) y pulsa Intro. Si el PDF lleva la numeración del libro impreso, es esta (la que
citas: 125, xii); si no, o con `#` delante (#160), es la posición dentro del archivo.

El texto de un PDF se puede seleccionar y copiar. Con una nota del vault abierta en el
editor, *Editar → Citar en la nota* (Ctrl+Alt+Q, o el botón derecho sobre el PDF)
escribe en ella la selección como cita, con el enlace a la página y al texto citado:
`> — [[Libro.pdf#page=63&text=Las primeras palabras,las últimas|Libro, p. 47]]`. Ctrl+clic
en un enlace así abre el PDF en el panel de consulta, en esa página, con el texto citado
seleccionado y a la vista (si el PDF ha cambiado y no se encuentra, la página); si ya estaba,
solo salta a ella, y *Atrás* del panel vuelve a la página anterior. Obsidian, de este enlace,
solo usa la página.

Para enlazar una línea del PDF sin citarla, haz clic en ella con el botón derecho (sin texto
seleccionado) y elige *Enlazar aquí en la nota*: en el cursor de la nota se escribe
`[[Libro.pdf#page=63&text=…|Libro, p. 47]]`, que lleva a esa línea. Si en la nota tienes texto
seleccionado, el enlace se hace sobre ese texto.

Para volver a un sitio de un PDF, pon un marcador: botón derecho → *Añadir un marcador aquí*,
o Ctrl+D. Toma el nombre de la línea o del texto seleccionado y deja una señal en el margen
de la página. Con el mismo botón derecho puedes ir a los otros marcadores del PDF (*Ir a un
marcador*) y borrar el que hay donde has hecho clic.

*Marcas → Marcadores…*, o la cinta del lateral izquierdo, muestra todos los PDF que tienen
alguno y, dentro de cada uno, sus marcadores. Un clic va a él, y *Atrás* del panel vuelve a
donde estabas. Supr borra el marcador (sobre un PDF, todos los suyos, y lo pregunta) y F2 le
cambia el nombre. *Enlazar en la nota* escribe un enlace a él en la nota del vault abierta,
aunque el PDF no lo esté. Los marcadores se guardan con el proyecto; el PDF no se toca nunca.
Si mueves el PDF desde Noto, lo siguen, y si ya no está, salen como «no encontrado».

Para llevar a la nota un gráfico, una tabla o una figura como imagen, arrastra con Alt
pulsada sobre la zona del PDF (o de una imagen), o activa el botón de recortar de la cabecera
del panel de consulta (también en *Editar → Recortar una zona en la nota*) y arrastra. La zona se guarda en la carpeta `Imatges` del vault, con el nombre del
documento y un número (`articulo_1.png`), y en la nota va la imagen con el enlace a la página
debajo. Las zonas de texto o de colores planos se guardan en PNG y las fotos, en JPG. Ctrl+Z
quita la imagen de la nota, pero el archivo se queda en `Imatges`. Si el escritorio usa
Alt+arrastrar para mover ventanas (KDE, por ejemplo), usa el botón.

Los libros EPUB también se leen en el panel, como un solo texto con la letra y la columna del
editor (sin la maqueta del libro). Se pueden buscar (Ctrl+F) y copiar, y Noto recuerda dónde
estabas. El botón de la lista, en la cabecera del panel, es el índice del libro. Los enlaces
(a las notas, por ejemplo) se pueden seguir, y *Atrás* (Alt+←) vuelve adonde estabas.
*Citar en la nota* también funciona: la referencia lleva el capítulo,
`[[Libro.epub#Capítulo III|Libro, «Capítulo III»]]`, y Ctrl+clic vuelve a él. Un EPUB con DRM
se abre con el programa del sistema.

Las páginas web guardadas (`.html`, `.htm`) se leen igual: el texto y la estructura, sin la
maqueta ni los scripts de la página, con las imágenes que tiene al lado o dentro, y las de la red
si *Mostrar las imágenes* está activado. El índice son sus títulos, y *Citar en la nota* funciona como con un EPUB.

Si lo que lees te sugiere una idea para el libro, selecciona el texto y, con el botón derecho,
elige *Crear una idea con este texto…* (o Ctrl+Alt+I). Funciona con un PDF, un EPUB, una página
web, una nota o un capítulo: la ventana ya lleva la cita y la fuente, y la idea se guarda en
el grupo *Ideas* del proyecto sin abrirse, para que puedas seguir leyendo. La fuente es un enlace
al lugar exacto (la página, el capítulo o el apartado): Ctrl+clic, en la ficha de la idea, vuelve a él.

### Composiciones

Una composición es una forma de tener la ventana: el documento abierto y el del panel de
consulta (y dónde estás en cada uno), el panel de cada lateral, los tamaños y si en el centro
está el editor, el outliner o la tabla de resultados. Puedes tener tantas como quieras, cada
una con su nombre (*Tareas*, *Tablero de encargos*…), y cada proyecto tiene las suyas.

- *Ver → Composición → Guardar la composición como…* crea una y pide el nombre. Con
  `Sección/Nombre`, la lista la agrupa en un submenú.
- El botón *Restaurar la composición* de la barra de herramientas (Ctrl+Alt+J) vuelve a la
  última que has usado. La flecha de al lado abre la lista, para elegir otra, cambiarle el
  nombre o eliminarla.
- *Guardar la composición…* (Ctrl+Alt+K) guarda cómo lo tienes ahora, y antes te pregunta dónde:
  puedes actualizar la última que has usado (la pregunta dice cuál es y qué documentos tiene) o
  crear una nueva. Si la actualizas, se pierde como estaba.

También salen en la paleta de órdenes, por el nombre, y a la izquierda de la barra de estado,
abajo: el botón dice la última que has usado y abre la misma lista. A su lado, el botón con el
título del proyecto abre la de los proyectos preferidos (★) y recientes, para cambiar de uno a otro.

Las composiciones, como las búsquedas y las tablas guardadas, el vault y el modo investigación, se
guardan dentro del proyecto, en el archivo `noto.json`: si mueves la carpeta, la copias o le cambias
el nombre, van con ella. El punto donde te habías quedado en cada documento está aparte, en
`.noto/estat.json`, que se puede borrar sin perder nada más que la posición. Si sincronizas el
proyecto entre ordenadores, vale la pena excluir la carpeta `.noto/`.

## Investigación: el vault de Obsidian

En *Proyecto → Vault de investigación…* se elige una carpeta de cualquier lugar del
ordenador, normalmente un vault de Obsidian. Entonces el grupo *Investigación* del árbol
muestra este vault en lugar de la carpeta `recerca/` del proyecto: las carpetas y los
archivos que Noto sabe abrir. Las notas (`.md`) se abren en el editor, como un capítulo,
pero no cuentan en el manuscrito; sus instantáneas van a la carpeta `.versions/` del vault.
Los PDF, los EPUB, las páginas web y las imágenes se abren en el panel de consulta con un clic (o Intro), y los
documentos de office, con el programa del sistema, con un doble clic o Intro. Una imagen ocupa todo el
ancho del panel; si es más pequeña, se ve a su tamaño real, en el centro. Con el botón derecho, una nota también se
puede abrir en el panel de consulta, para leerla al lado del capítulo; *Ir → Consultar un
documento…* también encuentra las notas del vault.
Con el botón derecho también se crea una *Nota nueva* en la carpeta seleccionada (solo el
nombre: el `.md` se pone solo; Ctrl+Mayús+N hace lo mismo dentro del vault) y *Mover a la
papelera…* (o Supr) lleva allí un archivo o una carpeta: la del sistema o la `.trash/` del vault,
según lo tenga Obsidian. *Cambiar el nombre* (F2) cambia el de un archivo o una carpeta (la
extensión se conserva), y arrastrarlos a otra carpeta, o *Mover a…* del botón derecho, los
mueve allí; en los dos casos, Noto
actualiza los enlaces que llevaban a ellos, como Obsidian.
Con Ctrl+clic o Mayús+clic se pueden elegir varios archivos y carpetas del vault (solo del
vault): se pueden arrastrar juntos y, con el botón derecho, *Mover a…* los lleva a la carpeta
que se elija y *Crear una subcarpeta con los elementos…* los reúne en una carpeta nueva.
*Mover a la papelera…* (o Supr) los retira todos a la vez, después de confirmarlo.
*Copiar a…*, también en el botón derecho y también con varios elegidos, hace una copia en la carpeta
que se elija y deja los originales donde estaban. Si ya existe el mismo nombre, la copia se llama
`nombre 2`. Los enlaces no se tocan: si hay dos notas con el mismo nombre, `[[nombre]]` lleva a la más próxima.
El botón derecho sobre una carpeta también tiene *Plegarlo desde aquí* y *Desplegarlo desde aquí*,
para esa carpeta y todas las de dentro.
Para añadir archivos o carpetas del ordenador, arrástralos desde el gestor de archivos hasta la
carpeta del vault (o hasta *Investigación*, para dejarlos en la raíz). Se hace una copia: los
originales se quedan donde estaban. Si ya existe el mismo nombre, la copia se llama `nombre 2`.
El árbol solo muestra los formatos que Noto conoce. *Ver → Mostrar todos los archivos del vault*
(también en el botón derecho sobre *Investigación* y en *Preferencias → Investigación*) muestra los demás, como un `.txt`
o un `.zip`, que se abren con el programa del sistema. Se activa solo si copias un archivo de estos.
Para encontrar notas del vault por sus condiciones (autor, año, estado, etiquetas…), la
búsqueda en todo el proyecto, en el ámbito *En el vault de investigación*, entiende consultas:
véase *Buscar en todo el proyecto → Consultas*.
Lo que se añade, se retira o cambia de nombre en el vault desde fuera (Obsidian, el gestor
de archivos) aparece en el árbol solo, sin volver a abrir Noto.
*Proyecto → Nuevo vault de investigación…* crea uno desde cero y lo elige para el proyecto: una
carpeta que también se puede abrir con Obsidian, con una `Inbox` para las notas nuevas y una
carpeta de plantillas con unos ejemplos cortos (hecho, fuente, lectura, lugar y persona) para adaptar. La carpeta
`Manuales` lleva esta ayuda, la parte de búsquedas y consultas, y una guía de las plantillas; son
una copia, y no cambian cuando se actualiza Noto.
*Proyecto → Dejar de usar el vault* vuelve a mostrar la carpeta del proyecto.
*Abrir un terminal aquí* (botón derecho, también en los capítulos y las fichas) abre el
terminal en la carpeta del documento.
*Copiar la ruta* (botón derecho sobre un archivo `.md`) la pone en el portapapeles: desde la carpeta del
vault (o del proyecto, en los capítulos y las fichas) o desde la raíz del sistema.

Con texto seleccionado (en el editor, en el panel de consulta o en un PDF), el botón derecho
lleva *Buscar en Internet*: elige un buscador y el texto se busca con el navegador. Los
buscadores se cambian en *Preferencias → Investigación*, uno por línea (`Nombre = dirección`,
con `%s` donde va el texto).

Sobre un enlace a una página web (en el editor, en el panel de consulta, en la lectura, en un
EPUB o en un PDF), el botón derecho lleva *Abrir el enlace en el navegador* y *Copiar la
dirección del enlace*. En el editor, Ctrl+clic también lo abre; en la lectura y en un EPUB, un clic.

### Modo investigación

*Ver → Modo investigación* oculta la parte literaria, para trabajar solo con la investigación. El
árbol se queda con la *Investigación* y las *Ideas*, y desaparecen los capítulos, las escenas, el
outliner, las estadísticas, la compilación, la revisión, las apariciones y los metadatos: de los
menús, de la barra de herramientas, de los laterales y de la paleta de órdenes. Sus atajos tampoco
responden.
Solo cambia lo que se ve: la búsqueda, las menciones y los enlaces funcionan igual, y un enlace a un
capítulo lo abre. *Ficha nueva* (Ctrl+Mayús+N) crea una nota en el vault, si lo hay, salvo que haya
una idea seleccionada.
Mientras está activo, la barra de estado dice *Modo investigación*: un clic lo quita. Se recuerda
para cada proyecto.

### De la investigación al proyecto, y al revés

El botón derecho sobre una nota → *Llevar al proyecto…* (o arrastrarla sobre un grupo) hace de ella una
ficha o un capítulo: una Persona se convierte en un Personaje. Es una **copia**: puedes cambiarla
sin tocar la investigación, y al revés. En la cabecera queda `origen:`, la ruta de la nota, y con
eso Noto va de una a otra:

- Con la ficha abierta, el panel de metadatos (F9) dice *Investigación: Spinola, Ambrogio*; un clic
  muestra la nota en el panel de consulta, al lado de lo que escribes. También, en el árbol, el
  botón derecho sobre la ficha → *Ver la nota de la investigación*.
- El botón derecho sobre la nota del vault → *Abrir «Ambrogio Spinola», del proyecto*.
- El panel de menciones de la ficha tiene el grupo *A través de la investigación*.

Si mueves la nota o le cambias el nombre con Noto, el `origen:` la sigue (el de un capítulo
bloqueado, no: Noto te lo dice). Si lo haces con Obsidian, el panel avisa de que ya no está y, si en
el vault hay una sola con el mismo nombre, te la propone: *Es esta* lo corrige.

### Plantillas de la investigación

Las plantillas de la investigación son notas del vault, en una carpeta que se elige con el botón
derecho sobre una carpeta → *Carpeta de plantillas*. Si no se ha elegido ninguna, Noto usa la que
tenga configurada Obsidian (el complemento *Plantillas* o Templater). En el árbol, la carpeta de
plantillas va en cursiva, y sus notas se editan como cualquier otra.

Con el botón derecho sobre una carpeta o una nota del vault, *Nota nueva desde plantilla* lista
las plantillas (las subcarpetas, en submenús): se elige una, se escribe el nombre y la nota nueva
se abre con el texto de la plantilla. Las marcas son las de Obsidian: `{{title}}` (el nombre de
la nota), `{{date}}` y `{{time}}` (con el formato que tenga Obsidian), `{{date:DD/MM/YYYY}}` o
`{{time:HH:mm}}` (con el que se escriba). También `{{titol}}` y `{{data}}`. Las de Templater
(`<% … %>`) no se ejecutan: se quedan tal cual. Con la plantilla de la nota diaria (la que tiene
`tipus: diari` o la que indica el complemento *Notas diarias* de Obsidian), el nombre ya sale puesto: la fecha de hoy.

Para aplicar una plantilla a un documento que ya tiene texto, ábrelo y elige *Aplica una plantilla*
(botón derecho en el editor, o menú *Proyecto*): a una nota del vault, las del vault; a una ficha del
proyecto, las de personaje, lugar, nota… La cabecera pasa a ser la de la plantilla (solo se conservan
`id` y `origen`); si se van a perder valores, Noto te los enseña y lo pregunta antes. El texto no se
pierde: se añaden, en su sitio, las secciones de la plantilla que faltan, y las tuyas se quedan.
Ctrl+Z lo deshace, y en *Versiones anteriores* está el documento de antes.

Las plantillas no salen en la búsqueda, las menciones, las etiquetas, las marcas para mí, las
carpetas dinámicas ni las sugerencias de `[[`, para que no hagan ruido.

### Tamaño del proyecto y del vault

Noto no crea índices: busca, encuentra las menciones y cuenta las etiquetas con el texto de las
notas, que tiene en la memoria. Lo que limita es el texto de las notas del vault (`.md`), no el
manuscrito: una novela entera ocupa uno o dos MB y no se acerca.

- **Hasta unas 10.000 notas** (unos 20 MB de texto): todo responde al momento.
- **Hasta unas 30.000 notas** (unos 50 MB): se puede trabajar. Al abrir el proyecto, Noto
  prepara las notas en segundo plano durante unos segundos, y mientras tanto se puede escribir
  (si se abre el panel de menciones o el de etiquetas, o se busca en el vault, lo indica y lo muestra cuando termina);
  después, la búsqueda tarda unas décimas de segundo en cada tecla, el panel de menciones menos
  de un segundo, y Noto ocupa entre 400 y 500 MB de memoria (más si se ha buscado).
- **Más allá**, no es recomendable: todo se vuelve lento, porque cada búsqueda recorre todas las notas.

Tiempos medidos con un libro de 160.000 palabras y notas de unas 300 palabras. La *preparación*
es el trabajo en segundo plano al abrir el proyecto o elegir el vault, y dura lo mismo si mientras
tanto se escribe. Las *menciones* y las *etiquetas* son el tiempo de abrir su panel cuando la
preparación ya ha terminado. La *memoria* es la de todo Noto.

| Notas del vault | Texto | Preparación | Menciones | Etiquetas | Memoria |
|---:|---:|---:|---:|---:|---:|
| 1.000 | 1,7 MB | 0,4 s | 0,05 s | 0,01 s | 160 MB |
| 5.000 | 9 MB | 1,5 s | 0,15 s | 0,04 s | 200 MB |
| 10.000 | 17 MB | 3 s | 0,25 s | 0,08 s | 240 MB |
| 20.000 | 34 MB | 6 s | 0,5 s | 0,16 s | 330 MB |
| 30.000 | 52 MB | 8,5 s | 0,7 s | 0,24 s | 410 MB |

Con **muchas notas pequeñas** (un hecho por nota, de 1 KB), cuenta más el número de archivos que
el texto. Tiempos con todas en una misma carpeta; la *consulta* es de campos
(`tipus:fet AND data>1640`), y la *tabla* y las *carpetas*, abrirlas:

| Hechos | Preparación | Abrir un hecho | Consulta | Tabla | Carpetas por fecha | Memoria |
|---:|---:|---:|---:|---:|---:|---:|
| 1.000 | 0,4 s | 0,02 s | 0,02 s | 0,15 s | 0,1 s | 175 MB |
| 5.000 | 1,6 s | 0,02 s | 0,1 s | 0,4 s | 0,3 s | 250 MB |
| 10.000 | 3 s | 0,03 s | 0,15 s | 0,7 s | 0,6 s | 340 MB |
| 20.000 | 6 s | 0,05 s | 0,3 s | 1,4 s | 1,3 s | 520 MB |

Escribir va igual de rápido con cualquier número de notas.

El tiempo crece en proporción al texto: unos 0,3 s por cada 1.000 notas. La primera vez después
de encender el ordenador puede tardar más, porque las notas se tienen que leer del disco.

Los PDF, los EPUB y las imágenes no cuentan, pesen lo que pesen: no se leen para buscar.
Solo ocupa memoria lo que está abierto en el panel de consulta, mientras lo está.
Son cifras de un ordenador actual; en uno más modesto, o en Windows, todo va algo más lento.

## Enlaces

- `[[Anna Puig]]` enlaza con una ficha o un capítulo por el título o por el alias.
- `[[Anna Puig|Anna]]` muestra otro texto; `[[el pozo#Fondo]]` va a una sección.
- `![[mapa.png]]` es un adjunto. Al compilar, los enlaces se quedan con el texto que se ve.
- Al escribir `[[`, en el texto o en un campo de la cabecera (`per_a: "[[…"`), aparece una
  lista de capítulos, fichas y archivos del vault para enlazar:
  sin nada escrito, primero los que se han abierto últimamente y después el resto, por orden
  alfabético; mientras se escribe, solo los que coinciden (primero los que empiezan por lo
  escrito, después los que tienen una palabra que empieza así, los que lo contienen y los que
  tienen las letras en orden), y dentro de cada grupo por orden alfabético. Los alias aparecen
  como una entrada más. ↑ y ↓ eligen; **Intro** o **Tab** escriben el enlace; **Mayús+Intro**
  deja lo escrito; **Esc** cierra la lista. Después de `#` (`[[nota#`, o `[[#` para la misma
  nota) aparecen los títulos de la nota, en el orden del texto y sangrados por nivel, y después
  de `#^`, los párrafos que ya tienen un `^id`.
- En la cabecera de una nota del vault, un clic en un campo que siempre tiene los mismos valores
  (`certesa`, `estat`, `genere`…), o escribir en él, muestra los que ya tiene en las demás notas
  del mismo `tipus`, los más usados primero y con cuántas notas los tienen. ↑ y ↓ eligen e
  **Intro** lo escribe; **Tab** completa lo que se ha empezado a escribir. Para poner uno nuevo,
  basta con escribirlo. **Ctrl+Espacio** muestra los valores de cualquier campo de un solo valor.
- **Ctrl+clic** sobre un enlace (o *Ir → Seguir el enlace* con el cursor encima) abre
  adonde lleva: un capítulo, una ficha o una nota del vault, en el editor; un PDF o una
  imagen, en el panel de consulta; un documento de office, con el programa del sistema.
  **Ctrl+Mayús+clic** lo abre en el panel de consulta.
- Una dirección web (`[texto](https://…)`, `<https://…>` o `https://…` tal cual) se abre con
  el navegador con **Ctrl+clic** o con el botón derecho, *Abrir el enlace en el navegador*.
- Un enlace de un capítulo o de una ficha se busca primero en el proyecto y después en el
  vault; uno de las notas del vault, al revés.
- `[[nota#Sección]]` y `[[nota#^bloque]]` llevan a ese lugar de la nota; `[[#Sección]]`, a
  una sección del mismo documento.
- Si un enlace no lleva a ninguna parte, Noto pregunta si quieres crear la nota: en el
  vault, en la carpeta donde la crearía Obsidian, o, si el proyecto no tiene vault, como
  una ficha.
- *Ir → Atrás* y *Adelante* (Alt+← y Alt+→, o los botones `<` y `>` de la barra) vuelven a
  los documentos donde estabas, en el mismo sitio. Manteniendo pulsado un botón, o con el
  botón derecho, sale la lista de los documentos para ir a cualquiera de ellos.

## Notas y pendientes

- `%% una nota %%`: una nota para ti. No sale en el manuscrito compilado ni la revisa el corrector.
- `TODO`: algo por hacer. Se conserva en el texto, y al compilar se avisa.
- `[?]`: una duda (un dato por comprobar, una palabra por decidir). También se avisa al compilar. Al principio de un elemento
  de lista (`- [?] ¿Estaba en Delft?`) es una duda, no una tarea.

## Marcas de revisión (CriticMarkup)

| Marca | Quiere decir | Al compilar |
|---|---|---|
| `{++texto++}` | texto añadido | se queda el texto |
| `{--texto--}` | texto borrado | desaparece |
| `{~~antes~>después~~}` | sustitución | se queda *después* |
| `{==texto==}` | texto resaltado | se queda el texto |
| `{>>comentario<<}` | comentario | desaparece |

Una marca no puede pasar de un párrafo a otro.

*Marcas → Lista de marcas…* (Ctrl+Alt+M) muestra todas las marcas del manuscrito, o solo
las del documento abierto, en el lugar del árbol. Si el proyecto tiene un vault de
investigación, también puedes ver las del vault: solo las notas para ti, los `TODO` y los
`[?]`, que ayudan a seguir la investigación. Las marcas de revisión son para el texto que se
compilará, y en las notas del vault no se ponen. El segundo desplegable elige cuáles se ven:
por ejemplo, solo los `TODO` (lo que queda por hacer) o solo las dudas `[?]`, tanto en el
manuscrito como en el vault. Moverte por ellas con las flechas lleva el
editor a cada marca. *Aceptar* deja el cambio y *Rechazar* vuelve al texto de antes; un
comentario, un resaltado, una nota, un `TODO` o un `[?]` se cierran con *Cerrar*. Desde el
editor, Ctrl+Alt+N y Ctrl+Alt+P van a la marca siguiente y a la anterior, y Ctrl+Alt+A y
Ctrl+Alt+R aceptan o rechazan la marca donde está el cursor. Todo se puede deshacer con Ctrl+Z.

## Compilar

*Archivo → Exportar → Compilar el manuscrito…* (Ctrl+Mayús+X) hace un solo documento con los capítulos
que se marcan, en Markdown o, si hay pandoc, en Word, OpenDocument, EPUB, HTML o PDF (con Typst, que va con
Noto: divide las palabras según el idioma del proyecto y pone las notas a pie de página). Las
marcas de revisión se aceptan y las notas para ti se quitan, salvo que se marque *Conservar
las marcas de revisión* o *Conservar las notas para mí*: para un documento que ha de leer
quien te ayuda a revisar. Las `#etiquetas` se dejan sin el `#` (`va a #Delft` queda «va a
Delft»); en *Etiquetas* se pueden dejar tal como están o quitar.

En PDF, *Aspecto del PDF* elige cómo queda el manuscrito: un **libro** (de 15 × 23 cm, de
14 × 21 o en A5), con portada, cada capítulo en página impar, el título del libro y el del
capítulo arriba de las páginas y el número al pie; o el **manuscrito para enviar** a una
editorial o a un concurso: A4, interlineado doble, una página con el título y las palabras
aproximadas, y el autor, el título y el número arriba de cada página. Exportar un solo
documento hace un PDF sencillo.

En EPUB, el manuscrito también tiene aspecto de libro (párrafos con sangría, `* * *` entre
escenas) y lleva cubierta: la imagen que elijas en *Cubierta* (cualquiera, donde esté: Noto la recuerda
para el proyecto), o si no, `coberta.jpg` o `coberta.png` de la carpeta del proyecto, y si no
hay ninguna, una con el título y el autor.

Un **perfil** es un nombre para un juego de opciones (el formato, las escenas, los párrafos,
los títulos, el salto de página y las dos de revisión): elige las opciones y *Guardar como
perfil…*. Después basta con elegirlo en *Perfil*. Los perfiles sirven para todos los libros;
los capítulos marcados se recuerdan para cada uno.

*Archivo → Exportar → Exportar el documento…* hace lo mismo con un solo documento: el capítulo, la ficha
o la nota abierta. También está en el botón derecho del editor, del panel de consulta y del
árbol, con el documento sobre el que se hace clic (sobre el Manuscrito, *Compilar el manuscrito…*).

## Guardado y copias

Archivo → *Guardar una instantánea* (Ctrl+Alt+S) guarda una copia del capítulo o la ficha
en `.versions/`, y *Versiones anteriores…* (Ctrl+Alt+V) las muestra con la fecha, las
palabras y el texto, para recuperar una (antes se guarda una del estado actual, y se puede
deshacer con Ctrl+Z). La pestaña *Cambios hasta ahora* compara la versión con el documento
actual, palabra por palabra: tachado, lo que se ha quitado desde entonces; subrayado, lo que se
ha añadido. Las flechas van de un cambio a otro. El botón derecho sobre un documento del árbol o
una nota de la investigación → *Abrir el historial de versiones…* lo muestra sin abrirlo en el
editor; solo se abre si se recupera una. El historial sigue al documento cuando se
reordenan los capítulos y cuando, en Noto, se mueve una nota o una carpeta del vault o se le
cambia el nombre (si se hace desde Obsidian o el gestor de archivos, no). Son las mismas instantáneas que hace y lee Fàbula. Se guardan 50 de
cada documento. Cuando no caben más, se van aclarando, cuanto más antiguas más: se quedan todas las
de los dos últimos días, la última de cada día durante un mes y, de antes, la última de cada semana
(también las hechas a mano). Las demás van a `.paperera/`.

El último botón del lateral derecho (el reloj) muestra lo mismo sin abrir ninguna ventana: las
versiones del documento abierto y, debajo, el texto de la elegida o los cambios hasta ahora, que se
actualizan mientras escribes. *Hacer instantánea* guarda una del documento tal como está ahora. Solo se recupera una con el botón *Recuperar esta versión*.

Por defecto, Noto guarda solo cuando dejas de escribir unos segundos, cuando cambias de
documento y cuando sales. Se puede desactivar en *Preferencias → Guardado*: entonces solo
se guarda con Ctrl+S, y al cambiar de documento o al salir se pregunta qué hacer con los
cambios. Siempre se guarda una copia de recuperación por si el ordenador o Noto fallan, y
antes del primer guardado de cada documento se guarda la versión anterior en `.versions/`.
Mientras sigues escribiendo en él, se guarda otra como mucho cada hora. Si abres el proyecto con
Fàbula, de los documentos que abras en ella solo deja las 20 más nuevas; el resto van a `.paperera/`.

### Copia de seguridad por correo

El botón del sobre, en la barra de herramientas, envía el proyecto entero, comprimido
en un archivo `.zip`, a la dirección que hayas elegido. Antes guarda el documento abierto. Se envía
en segundo plano, y en la barra de estado se dice cuándo ha salido. Para recuperar una copia,
descomprímela y abre la carpeta.

La primera vez pregunta a quién se envía y con qué cuenta: tu dirección, la contraseña y el
servidor de salida (con Gmail, iCloud y Yahoo se rellena solo). Después, la
dirección y la cuenta se cambian en *Editar → Preferencias → Correo*, donde también se elige si el
botón se ve o no.

- **Gmail** no acepta la contraseña de siempre: hace falta una *contraseña de aplicación*, que se
  crea en `myaccount.google.com/apppasswords` con la verificación en dos pasos activada.
  Outlook.com no admite programas que envían con contraseña.
- La contraseña se guarda en el llavero del sistema, nunca en un archivo de Noto. Si no hay
  ninguno, o si desmarcas la casilla, Noto la recuerda solo hasta que lo cierras.
- El vault de investigación no se incluye si está en otra carpeta.
- Caben unos 18 MB. Si el proyecto ocupa más, se puede enviar sin las versiones anteriores ni la
  papelera, si así cabe.
- La conexión va cifrada, pero el archivo no: lo puede abrir quien tenga acceso al buzón.

## Escribir en la Raspberry Pi

Con la Raspberry Pi en la misma red, *Archivo → Pi → Enviar a la Pi (modo esclavo)* lleva allí el
documento abierto. En la Pi, elige *esclau* en el menú BYOK de Phileas: el documento se abre
solo. Mientras está allí, el documento está **cedido**: en Noto no se puede cambiar, ni mover, ni
retirar, y lleva un icono en el árbol, en el outliner y en la barra de estado («Cedido a la Pi»).

También se puede hacer desde el árbol, sin abrir el documento: el botón derecho sobre un capítulo, una
ficha o una nota de la investigación → *Pi (modo esclavo)* lo envía, lo recupera o cancela su cesión.

Para encontrar el documento cedido, *Archivo → Pi → Ir a «…»*, con su título, lo abre y lo selecciona
en el árbol. Si es de otro proyecto, Noto te dice de cuál y te pregunta si quieres abrirlo.

A partir de aquí Noto no vuelve a hablar con la Pi hasta que se lo dices. Puedes cerrar Noto, apagar
el ordenador o la Pi, y salir de Phileas: el documento sigue cedido, con el texto que tenía al
enviarlo. Lo que escribes en la Pi está solo en la Pi hasta que lo recuperas.

Si la Pi está apagada cuando envías el documento, puedes dejarlo **pendiente de enviar**: aquí queda
bloqueado, y Noto lo lleva cuando la encuentra encendida. Lo intenta cada 30 segundos, sin decir nada,
y Noto tiene que estar abierto; si lo cierras, sigue cuando abres un proyecto. *Cancelar la cesión a
la Pi…* lo anula.

*Archivo → Pi → Recuperar de la Pi* trae el documento tal como está en la Pi, y se puede volver a
escribir aquí. Si en la Pi sigue abierto desde *esclau*, Phileas lo guarda y se cierra. Si lo has
abierto a mano (por ejemplo, después de volver a encenderla), guárdalo y sal antes de recuperarlo.

*Archivo → Pi → Cancelar la cesión a la Pi…* te deja volver a escribir aquí sin esperar a la Pi, con
el texto que tenía al enviarlo. Lo que haya de nuevo en la Pi no se trae, pero no se pierde: se queda
en la Pi y, cuando vuelvas a enviar el documento, llega como una copia en conflicto.

Nada de lo que se escribe en la Pi se pierde: si hay una versión que nunca ha llegado a Noto, no se
envía nada encima, y se guarda al lado como una copia en conflicto.

La conexión es por SSH, con las claves del ordenador. Si Noto no encuentra la Pi en la
dirección de *Preferencias → Raspberry Pi* (por defecto, `pi1b`), la busca en la red local y guarda su
dirección. También se puede poner a mano la IP que muestra la Pi en el modo esclavo.

**Emparejar un ordenador.** La Pi solo deja entrar a los ordenadores emparejados, y cada
ordenador se empareja una sola vez, sin terminal ni ningún otro ordenador:

1. En la Pi, elige *aparella* en el menú BYOK de Phileas. Se muestra un código de 6 cifras,
   que vale 2 minutos.
2. En Noto, *Archivo → Pi → Emparejar con la Pi…* y escribe el código. Noto busca la Pi en la red
   local y le envía la clave del ordenador; si el ordenador no tiene ninguna, antes la crea.
3. La Pi dice *Aparellat* y Noto lo comprueba. Ya se le pueden enviar documentos.

Si se envía un documento a una Pi que no conoce el ordenador, Noto ofrece emparejarlo en ese
momento. La Pi y el ordenador tienen que estar en la misma red. Hace falta el programa `ssh`
del ordenador: en Linux suele estar (si no, el paquete `openssh-client` o, en Fedora, `openssh-clients`), y en Windows 10 y
11 también (si no, *Configuración → Sistema → Características opcionales → Cliente OpenSSH*).

Los ordenadores emparejados se guardan en la partición de textos de la tarjeta: actualizar la
imagen no los borra. Con una tarjeta nueva, la Pi tiene otra clave y Noto avisa de que ha
cambiado: hay que olvidar la antigua con `ssh-keygen -R pi1b` (o con la IP) en un terminal y
volver a emparejar el ordenador.
