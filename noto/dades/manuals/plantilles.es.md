# Investigación con plantillas

Una manera de empezar una investigación con las plantillas de este vault, y de sacarles
partido con las búsquedas de Noto. Es un punto de partida: cambia lo que te convenga.

## El camino de un dato

```
Inbox → Fuente → Lectura → Hecho, Persona, Lugar → el manuscrito
```

1. Lo que encuentras y aún no sabes dónde va, en la carpeta `Inbox`.
2. De cada libro, artículo o web, una **Fuente**.
3. De cada capítulo o sesión de lectura, una **Lectura**, con las ideas y las páginas.
4. De cada dato que puedas usar, un **Hecho**: una afirmación, una fecha y una fuente.
5. De quién y dónde, una **Persona** o un **Lugar**.

Cuanto más pequeña y mejor fechada es una nota, más rinden las búsquedas.

## Hacer una nota

1. Crea las carpetas que necesites con el botón derecho → *Carpeta nueva…* (por ejemplo,
   `Fuentes`, `Hechos`, `Personas` y `Lugares`).
2. Botón derecho sobre la carpeta → *Nota nueva desde plantilla*, y elige la plantilla.
3. Escribe el nombre, que será el título de la nota. Un hecho se llama como lo que afirma: *El
   puente se hunde durante la crecida*.
4. Rellena lo que sepas. Los campos y los apartados vacíos se dejan: son lo que falta.

## Los campos

Los nombres de los campos y los valores de `tipus` están en catalán, como en el resto de Noto.

| Plantilla | `tipus` | Campos propios |
|---|---|---|
| Hecho | `fet` | `data`, `certesa`, `llocs`, `persones`, `font`, `utilitzada` |
| Fuente | `font` | `autor`, `titol`, `any`, `genere`, `estat` |
| Lectura | `lectura` | `font`, `pagines` |
| Lugar | `lloc` | `aliases`, `genere`, `regio` |
| Nota diaria | `diari` | `dia` |
| Persona | `persona` | `aliases`, `naixement`, `mort`, `rol`, `llocs` |

Todas tienen, además, `creada` (la plantilla la pone sola) y `tags`.

- **`tipus`** dice qué clase de nota es. No lo quites: muchas búsquedas dependen de él.
- **`data`** es cuándo ocurrió, no cuándo lo escribes. Va como `1650`, `1650-04` o `1650-04-12`, solo
  con la precisión que da la fuente. El año de edición de un libro va en `any`.
- **`certesa`** dice si el dato es bueno: `segura`, `probable`, `dudosa` o `leyenda`.
- **`estat`** de una fuente: `por leer`, `leyendo` o `leída`.
- **`utilitzada`** pasa a `si` cuando el hecho entra en el manuscrito.
- **`aliases`** son las otras maneras de decir el mismo nombre. Las menciones las usan.
- **Los enlaces** se escriben con `[[`, también en los campos: `llocs: [[Delft]][[Leiden]]`. Noto pone
  las comillas al salir de la línea.
- **`tags`** son para las agrupaciones que no dice ningún campo, como un tema. Si lo dice un
  campo, no hace falta ninguna etiqueta.

Usa siempre las mismas palabras para el mismo valor: `segura` un día y `cierta` otro son dos
valores distintos en las búsquedas.

## Encontrarlo

En *Editar → Buscar en todo el proyecto…* (Ctrl+Mayús+I), en el ámbito del vault:

| Qué buscas | Consulta |
|---|---|
| Los hechos que aún no has usado | `tipus=fet AND utilitzada<>si` |
| Los hechos de un lugar | `tipus=fet AND llocs=Delft` |
| Los hechos de unos años | `tipus=fet AND data>=1650 AND data<=1655` |
| Los hechos sin fecha | `tipus=fet AND NOT data:*` |
| Lo que hay que comprobar | `certesa=dudosa OR certesa=leyenda` |
| Las fuentes por leer | `tipus=font AND estat="por leer"` |
| Quién vivía en 1650 | `tipus=persona AND naixement<1650 AND mort>=1650` |

- **La cronología**: las carpetas dinámicas (Ctrl+Alt+C) por el campo `data`.
- **Una tabla para comparar**: la tabla de resultados (Ctrl+Alt+Y), con la consulta `tipus=fet` y las
  columnas `data`, `llocs` y `certesa`.
- **Todo lo que habla de una nota**: las menciones (Ctrl+Alt+B). Una fuente encuentra así sus
  lecturas y sus hechos.

Todas las condiciones están en el manual *Búsquedas y consultas*. Estos manuales también salen
en las búsquedas; `tipus<>manual` los quita.

## Del vault al manuscrito

Botón derecho sobre una nota → *Llevar al proyecto…* hace una copia en las fichas del proyecto.
La nota del vault no cambia.

## El día a día

La **Nota diaria** es para cada día de trabajo. Noto le propone por nombre la fecha de hoy,
como `2027-01-15`: créala el mismo día, porque es la fecha que queda en ella. Lo hace con
cualquier plantilla que tenga `tipus: diari`.

- En la vista de lectura (Ctrl+Alt+L), los bloques de tareas se convierten en tablas: las vencidas,
  las de hoy y las de los próximos 7 días, de todo el proyecto y todo el vault. Con el clic
  derecho, una tarea se da por hecha o se aplaza. Obsidian también los entiende, con el complemento Tasks.
- Estas tres listas siempre son las del día en que las miras, también en una nota antigua. *Hecho
  hoy*, en cambio, se queda con la fecha de la nota.
- Las tareas nuevas se pueden escribir en la misma nota. Sin ninguna fecha no salen en las tres
  listas, pero sí en el panel de tareas (Ctrl+Alt+X).
- Los apartados que no necesites, quítalos de la plantilla.

## Cambiar las plantillas

Son notas de la carpeta `Plantillas`: se abren, se cambian y se guardan como cualquier otra. Para
hacer una nueva, crea una nota en esa carpeta.

- `{{title}}` es el nombre de la nota nueva, y `{{date}}`, la fecha de hoy.
- Los nombres de los campos, en minúscula y sin acentos, para que Noto y Obsidian vean lo mismo.
- Las notas que ya has hecho no cambian: un campo nuevo hay que añadirlo a mano.
