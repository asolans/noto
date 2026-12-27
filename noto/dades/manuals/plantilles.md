# Recerca amb plantilles

Una manera de començar una recerca amb les plantilles d'aquest vault, i de treure'n profit
amb les cerques de Noto. És un punt de partida: canvia el que et convingui.

## El camí d'una dada

```
Inbox → Font → Lectura → Fet, Persona, Lloc → el manuscrit
```

1. El que trobes i encara no saps on va, a la carpeta `Inbox`.
2. De cada llibre, article o web, una **Font**.
3. De cada capítol o sessió de lectura, una **Lectura**, amb les idees i les pàgines.
4. De cada dada que puguis fer servir, un **Fet**: una afirmació, una data i una font.
5. De qui i on, una **Persona** o un **Lloc**.

Com més petita i més ben datada és una nota, més rendeixen les cerques.

## Fer una nota

1. Crea les carpetes que et calguin amb el botó dret → *Carpeta nova…* (per exemple, `Fonts`,
   `Fets`, `Persones` i `Llocs`).
2. Botó dret sobre la carpeta → *Nota nova des de plantilla*, i tria la plantilla.
3. Escriu el nom, que serà el títol de la nota. Un fet es diu com el que afirma: *El pont
   s'ensorra durant la crescuda*.
4. Omple el que sàpigues. Els camps i els apartats buits es deixen: són el que falta.

## Els camps

| Plantilla | `tipus` | Camps propis |
|---|---|---|
| Fet | `fet` | `data`, `certesa`, `llocs`, `persones`, `font`, `utilitzada` |
| Font | `font` | `autor`, `titol`, `any`, `genere`, `estat` |
| Lectura | `lectura` | `font`, `pagines` |
| Lloc | `lloc` | `aliases`, `genere`, `regio` |
| Nota diària | `diari` | `dia` |
| Persona | `persona` | `aliases`, `naixement`, `mort`, `rol`, `llocs` |

Totes tenen, a més, `creada` (la plantilla la posa sola) i `tags`.

- **`tipus`** diu quina mena de nota és. No el treguis: moltes cerques en depenen.
- **`data`** és quan va passar, no quan ho escrius. Va com a `1650`, `1650-04` o `1650-04-12`, només amb
  la precisió que dona la font. L'any d'edició d'un llibre va a `any`.
- **`certesa`** diu si la dada és bona: `segura`, `probable`, `dubtosa` o `llegenda`.
- **`estat`** d'una font: `per llegir`, `llegint` o `llegida`.
- **`utilitzada`** passa a `si` quan el fet entra al manuscrit.
- **`aliases`** són les altres maneres de dir el mateix nom. Les mencions les fan servir.
- **Els enllaços** s'escriuen amb `[[`, també als camps: `llocs: [[Delft]][[Leiden]]`. Noto hi posa
  les cometes en sortir de la línia.
- **`tags`** són per a les agrupacions que no diu cap camp, com un tema. Si ho diu un camp, no
  cal cap etiqueta.

Fes servir sempre les mateixes paraules per al mateix valor: `segura` un dia i `certa` un altre
són dos valors diferents a les cerques.

## Trobar-ho

A *Edita → Cerca a tot el projecte…* (Ctrl+Maj+I), a l'àmbit del vault:

| Què busques | Consulta |
|---|---|
| Els fets que encara no has fet servir | `tipus=fet AND utilitzada<>si` |
| Els fets d'un lloc | `tipus=fet AND llocs=Delft` |
| Els fets d'uns anys | `tipus=fet AND data>=1650 AND data<=1655` |
| Els fets sense data | `tipus=fet AND NOT data:*` |
| El que cal comprovar | `certesa=dubtosa OR certesa=llegenda` |
| Les fonts per llegir | `tipus=font AND estat="per llegir"` |
| Qui era viu el 1650 | `tipus=persona AND naixement<1650 AND mort>=1650` |

- **La cronologia**: les carpetes dinàmiques (Ctrl+Alt+C) pel camp `data`.
- **Una taula per comparar**: la taula de resultats (Ctrl+Alt+Y), amb la consulta `tipus=fet` i les
  columnes `data`, `llocs` i `certesa`.
- **Tot el que parla d'una nota**: les mencions (Ctrl+Alt+B). Una font troba així les seves
  lectures i els seus fets.

Totes les condicions són al manual *Cerques i consultes*. Aquests manuals també surten a les
cerques; `tipus<>manual` els en treu.

## Del vault al manuscrit

Botó dret sobre una nota → *Porta al projecte…* en fa una còpia a les fitxes del projecte. La
nota del vault no canvia.

## El dia a dia

La **Nota diària** és per a cada dia de feina. Noto li proposa de nom la data d'avui, com
`2027-01-15`: crea-la el mateix dia, perquè és la data que hi queda. Ho fa amb qualsevol plantilla
que tingui `tipus: diari`.

- A la vista de lectura (Ctrl+Alt+L), els blocs de tasques es tornen taules: les vençudes, les
  d'avui i les dels propers 7 dies, de tot el projecte i tot el vault. Amb el botó dret, una
  tasca es dona per feta o s'ajorna. Obsidian també els entén, amb el connector Tasks.
- Aquestes tres llistes sempre són les del dia que les mires, també en una nota antiga. *Fet avui*,
  en canvi, es queda amb la data de la nota.
- Les tasques noves es poden escriure a la mateixa nota. Sense cap data no surten a les tres
  llistes, però sí al panell de tasques (Ctrl+Alt+X).
- Els apartats que no et calguin, treu-los de la plantilla.

## Canviar les plantilles

Són notes de la carpeta `Plantilles`: s'obren, es canvien i es desen com qualsevol altra. Per
fer-ne una de nova, crea-hi una nota.

- `{{title}}` és el nom de la nota nova, i `{{date}}`, la data d'avui.
- Els noms dels camps, en minúscula i sense accents (`titol`, no `Títol`), perquè Noto i
  Obsidian hi vegin el mateix.
- Les notes que ja has fet no canvien: un camp nou s'hi ha d'afegir a mà.
