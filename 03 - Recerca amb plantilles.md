# 03 · Recerca amb plantilles (2026-12-22)

Com es fa servir un sistema de plantilles de recerca històrica per a una novel·la, amb les eines de Noto per al vault (§19 i §19 bis de `01 - Format.md`): les convencions (A), com s'utilitzen i s'afinen (B) i com se n'aprofiten les cerques i les carpetes dinàmiques (C).

El sistema es va decidir per al vault de recerca del projecte Holanda (`Literatura/recerca/Holanda`), on són les quinze plantilles (`Plantilles/`) i la proposta amb els arguments (`Inbox/Proposta de plantilles.md`). Els exemples són notes reals d'aquell vault, fetes a partir de Parker, Elliott, Israel i González de León; els noms en cursiva són notes del vault. Les consultes amb `=` sobre enllaços i les claus comparades sense accents són de Noto 0.21.9 (commit `c2965e8`).

## 0. El mapa

| Capa | Pregunta | Plantilles | Carpeta |
|---|---|---|---|
| Fonts | D'on ho sé? | Font, Lectura, Document, Imatge | `Fonts/`, `Clippings/`, `Iconografia/` |
| Món | Què hi havia? | Fet, Esdeveniment, Persona, Lloc, Vida material, Terme | `Fets/`, `Esdeveniments/`, `Persones/`, `Llocs/`, `Vida material/`, `Lexic/` |
| Síntesi | Què n'entenc? | Tema, Pregunta | `Temes/`, `Preguntes/` |
| Relat | Què en faig? | Guia d'escriptura, Llicència, Diari de recerca | `Relat/`, `Diari/` |

Una dada fa aquest camí:

```
Inbox → Font → Lectura → Fet (i Persona, Lloc, Terme, Vida material, Esdeveniment)
                           → Tema i Pregunta → Guia d'escriptura → Porta al projecte, Llicència
```

La unitat central és el **Fet**: una afirmació, una data, una font. Com més petita i ben datada és la unitat, més rendeixen les consultes.

---

## A. Convencions

### A1. La capçalera

Totes les notes comencen amb una capçalera YAML. Les claus comunes:

| Clau | A què serveix | Exemple |
|---|---|---|
| `tipus` | Quina mena de nota és. A totes, sempre. | `tipus: fet` |
| `creada` | Quan es va fer la nota (la plantilla la posa sola). | `creada: 2026-12-22` |
| `tags` | Temes que travessen els tipus. | `tags: [tema/militar]` |
| `utilitzada` | Si ja s'ha fet servir al relat (només `si` vol dir sí). | `utilitzada: no` |

Les claus de cada plantilla són a l'annex 1.

**Claus sense accents i en minúscula**: `titol`, `capitol`, `pagines`, `regio`, `bandol`, `confessio`. Els valors sí que porten accents (`confessio: "catòlica"`). Noto ja compara les claus sense accents, però Obsidian no: per a ell, `capítol` i `capitol` són dues propietats diferents. Sense accents, les dues aplicacions hi veuen el mateix.

**Camps buits**: es deixen (`data:`), no s'esborren. Un camp buit diu «encara no ho sé» i es pot trobar: `NOT data:*`.

### A2. Les dates

Les dates són el que fa la cronologia. Les regles:

1. **`data` només per al temps històric**: quan va passar. Res de dates d'avui ni d'anys d'edició. Per a la resta:

   | Què | Clau |
   |---|---|
   | Quan va passar (o quan es va fer el document, el quadre) | `data`, i `data_fi` si dura |
   | Quan es va publicar un llibre | `any` |
   | Quan es va fer la nota | `creada` |
   | El dia del diari | `dia` |
   | Període en què una cosa es fa servir (Vida material, Terme) | `des_de`, `fins_a` (anys) |
   | Naixement i mort (Persona) | `naixement`, `mort` |

2. **Forma**: `AAAA`, `AAAA-MM` o `AAAA-MM-DD`. Noto entén `5/6/1625` o `5 de juny de 1625` i, quan les desa ell, les escriu en la forma bona; a mà, escriviu-les ja així.

3. **Només la precisió que dona la font.** Israel diu que Maurici va morir «l'abril de 1625»: `data: 1625-04`, no `1625-04-23`. El dia que sabeu de memòria va al cos, amb `[?]`. Exemple: *Maurici mor abans que caigui Breda*.

4. **La incertesa va a `certesa`, no a la data.** Res de `c. 1625` ni `1625?`: es posa el que és segur (`1625`, que vol dir tot l'any) i `certesa: probable`. Valors: `segura`, `probable`, `dubtosa`, `llegenda`.

5. **Estil nou (calendari gregorià).** Els Països Baixos espanyols van canviar el febrer de 1583 (l'exèrcit va deixar de cobrar deu dies per això: *El febrer de 1583 l'exèrcit no cobra deu dies pel calendari nou*); Holanda i Zelanda, el 1582-1583; Gelderland, Utrecht, Frísia i Groningen, el 1700-1701; Anglaterra, el 1752. Si una font data en estil antic, `data` porta la data convertida i:

   ```yaml
   data: 1625-06-15
   data_original: "5 de juny de 1625 (st. v.)"
   calendari: julià
   ```

   Al segle XVII, la diferència és de deu dies.

6. **Fets sense data**: n'hi ha que són normes, no instants («una carta trigava de dotze dies a un mes»). `data` es queda buida i el fet surt a *(sense valor)* de la cronologia. No s'hi inventa un període.

### A3. Enllaços

- **A la capçalera**, escriu-los tal com surten: `font: [[Parker 1972]]`, `llocs: [[Breda]][[Camí Espanyol]]` (o separats per comes). En sortir de la línia, Noto hi posa les cometes i els claudàtors que YAML demana: `llocs: ["[[Breda]]", "[[Camí Espanyol]]"]`. Si els escrius amb un altre programa, sense cometes, Noto els entén igualment, però Obsidian no.
- **El nom de la nota**, sense carpeta: `[[Breda]]`, no `[[Llocs/Breda]]`.
- **A un lloc que encara no té nota**, també: `[[Amberes]]`, `[[Veere]]`, `[[Hoogstraten]]` hi són sense nota. Ctrl+clic a Noto pregunta si es crea. Un enllaç sense nota és una tasca, no un error.
- **A una pàgina d'un PDF**: `[[Parker 1972.pdf#page=151|Parker 1972, p. 151]]`. El número de `#page=` és el del fitxer; el del text, el de la pàgina impresa. A Parker coincideixen; a Elliott no (`[[Elliot 1986.pdf#page=273|Elliott 1986, p. 271]]`), ni a Israel (`#page=89`, p. 74). *Cita a la nota* (Ctrl+Alt+Q) des del PDF ho fa sol, amb l'àncora al text citat.
- **Mai a una plantilla**: `[[Llicència]]` portaria a la plantilla. Per parlar d'un tipus de nota, en text pla.

### A4. Valors tancats

Els camps que s'agrupen o es comparen tenen una llista de valors. Una paraula, sense variants (`moti`, no `motí` un dia i `revolta` un altre):

| Camp | Valors |
|---|---|
| `certesa` | segura · probable · dubtosa · llegenda |
| `abast` (Fet, Vida material) | delft · holanda · analogia |
| `fiabilitat` | alta · mitjana · baixa |
| `estat` (Font) | per llegir · llegint · llegida · consultada |
| `estat` (Pregunta) | oberta · parcial · resposta · abandonada |
| `estat` (Tema, Guia) | esborrany · madur |
| `estat` (Llicència) | proposada · aplicada · descartada |
| `prioritat` (Pregunta) | 1 (bloqueja l'escriptura) · 2 · 3 |
| `calendari` | gregorià · julià |
| `genere` (Font) | llibre · article · capitol · tesi · web · cataleg |
| `genere` (Document) | carta · informe · cronica · contracte · inventari · testament · sermo · pamflet · registre |
| `genere` (Imatge) | pintura · gravat · mapa · planol · dibuix · objecte |
| `genere` (Esdeveniment) | setge · batalla · tractat · moti · revolta · epidemia · inundacio · festa · execucio · viatge |
| `genere` (Lloc) | ciutat · poble · fortalesa · edifici · carrer · canal · riu · regio · cami |
| `genere` (Llicència) | invencio · compressio · desplacament · anacronisme · personatge-compost · omissio |
| `ambit` (Vida material) | vestit · menjar · beguda · moneda · arma · eina · casa · moble · ofici · costum · salut · transport · escriptura · llum |
| `categoria` (Terme) | militar · moneda · mesura · ofici · tractament · religio · insult · institucio |
| `risc` (Terme) | cap · anacronisme · fals-amic · opac |
| `bandol` (Persona) | monarquia · republica · neutral · canviant |
| `utilitzada`, `nota_autor` | si · no |

Si cal un valor nou, s'afegeix aquí abans de fer-lo servir.

**`abast` i `certesa` són dues coses.** `certesa` diu si la dada és bona; `abast`, on val: per a Delft mateix, per a Holanda en general, o només per analogia (una altra ciutat, un altre país o una altra època). Un inventari d'Amsterdam pot ser `certesa: segura` i, per a una casa de Delft, `abast: analogia`. Es deixa buit si la dada no es fa servir per descriure Delft o Holanda (la rendició de Breda, una carta a Madrid): el lloc ja és a `llocs`.

### A5. Etiquetes o camps

- **Camp**, si té valors per comparar o agrupar: la data, el lloc, la certesa.
- **Etiqueta**, si és un tema que travessa els tipus: un fet, una persona i una paraula poden ser tots `tema/militar`.

Etiquetes del vault (niades sota `tema/`): `tema/militar`, `tema/economia`, `tema/politica`, `tema/religio`, `tema/quotidia`, `tema/art`. A la capçalera, `tags: [tema/militar, tema/economia]`; al text, `#tema/militar` també compta.

### A6. Àlies

Persona, Lloc i Terme porten `aliases`: les **altres** maneres de dir el mateix, no el títol. Les mencions de Noto (Ctrl+Alt+B) les fan servir per trobar a tots els llibres el nom que no és enllaç:

```yaml
aliases: [Olivares, comte-duc d'Olivares, conde-duque de Olivares, Count-Duke of Olivares, el comte-duc]
```

Amb aquests àlies, les mencions de *Guzmán y Pimentel, Gaspar de* troben totes les notes del vault (i del projecte) que diuen «Olivares» o «el comte-duc» sense enllaçar-lo. Les mencions miren les notes, no els PDF.

### A7. Noms de fitxer

| Tipus | Nom | Exemple |
|---|---|---|
| Font | Autor Any | `Parker 1972` |
| Lectura | Autor Any - NN - Capítol | `Parker 1972 - 08 - Los motines` |
| Document | AAAA-MM-DD Gènere Autor | `1625-06-05 Capitulació Spinola` |
| Imatge | Autor, Títol | `Callot, El setge de Breda` |
| Fet | L'afirmació | `La notícia de Breda arriba a Madrid deu dies després` |
| Persona | Cognom, Nom | `Spinola, Ambrogio` |
| Lloc, Terme, Vida material | El nom | `Breda`, `Electo`, `Banda vermella` |
| Pregunta | La pregunta, sense `?` | `Quant trigava una notícia de Breda a Madrid` |
| Guia d'escriptura | Guia i el tema | `Guia El dolhuis de Delft` |
| Llicència | El que faig, en primera persona | `Faig morir Maurici després de la rendició` |
| Diari | AAAA-MM-DD | `2026-12-22` |

`Cognom, Nom` amb una sola coma: *Porta al projecte* el gira (`Spinola, Ambrogio` → `Ambrogio Spinola`).

### A8. Marques per a mi

El panell de marques (Ctrl+Alt+M), amb l'àmbit del vault, les llista totes:

| Marca | Vol dir | Exemple |
|---|---|---|
| `[?]` | Dada per comprovar (de memòria, càlcul propi, pàgina dubtosa) | `1567-11-14 — Neix. [?] (de memòria)` |
| `TODO` | Feina pendent | `Mirar si Parker 1979 ho corregeix. TODO` |
| `%% … %%` | Nota per a mi, que no es veu a la lectura | `%% Fiabilitat baixa: per orientar-se %%` |

Tot el que no ve d'una font del vault porta `[?]`. Ara són 16 notes de recerca: és la llista del que s'ha de verificar.

---

## B. Com s'utilitzen i s'afinen

### B1. Fer una nota

1. Botó dret sobre la carpeta (`Fets/`) → *Nota nova des de plantilla* → *Món* → *Fet*.
2. El nom és el títol de la nota (A7).
3. Noto omple `{{title}}` i `{{date}}` i obre la nota amb el cursor al final.
4. Es posen la capçalera i el que se sap. **Les seccions buides es deixen**: són el que falta.

La nota va a la carpeta on s'ha fet clic. Feta a una altra carpeta, es mou arrossegant-la a l'arbre: Noto reescriu els enllaços que hi porten.

### B2. De la lectura als fets: un exemple sencer

**1. La font.** *Parker 1972* ja tenia fitxa. A la capçalera, l'estat de lectura i la fiabilitat:

```yaml
tipus: font
autor: "Parker, Geoffrey"
any: 1972
fitxer: "[[Parker 1972.pdf]]"
estat: llegint
fiabilitat: alta
```

**2. La lectura.** Una per capítol: *Parker 1972 - 08 - Los motines*. Hi van les idees, amb la pàgina, i el que pot servir per al relat. És la nota ràpida: es pren llegint.

**3. Els fets.** Del que s'ha llegit, el que té data, lloc o xifra i es pot fer servir es torna Fet. A la secció *Fets que en surten* de la lectura, l'enllaç:

```markdown
## Fets que en surten

- [[Més de quaranta-cinc motins entre 1572 i 1607]]
- [[Els amotinats cobren a l'església, dins del barret]]
- [[La guarnició de la ciutadella d'Amberes s'amotina després de quinze mesos sense paga]]
```

El fet porta la capçalera completa i, a *Font*, el que diu la font i la pàgina:

```yaml
tipus: fet
data: 1598-08-08
certesa: segura
llocs: ["[[Amberes]]"]
font: "[[Parker 1972]]"
utilitzada: no
tags: [tema/militar, tema/economia]
```

**4. El lèxic i les coses.** El que és una paraula d'època va a Terme (*Electo*, *Sustento*, *Pica seca*); el que és un objecte, una moneda o un costum, a Vida material (*Banda vermella*, *Escut d'or*).

**5. La síntesi.** Quan hi ha prou fets, un Tema els lliga i diu què n'entenc: *Els motins de l'exèrcit de Flandes*.

### B3. Fet, Esdeveniment o Tema?

| | Fet | Esdeveniment | Tema |
|---|---|---|---|
| Què és | Una afirmació | Una cosa que passa, amb durada i parts | Una qüestió per entendre |
| Data | Un instant, o res | Un interval (`data` i `data_fi`) | No |
| Mida | Unes línies | Una pàgina, amb cronologia | El que calgui |
| Exemple | *La guarnició de Breda surt amb honors* | *Setge de Breda* | *Els motins de l'exèrcit de Flandes* |

Proves per decidir:

- Si es pot dir en una frase i és cert o fals, és un **Fet**.
- Si té un abans, un durant i un després, és un **Esdeveniment**, i la seva cronologia apunta a fets.
- Si la pregunta és per què, és un **Tema**.

Un fet per afirmació. «Breda es rendeix el 5 de juny i la notícia arriba a Madrid el 15» són dos fets: tenen dates i persones diferents, i un personatge pot saber-ne un i no l'altre.

### B4. Quan les fonts no coincideixen

La secció *Altres versions* del Fet és sovint la més valuosa. A *Maurici mor abans que caigui Breda*:

- **Israel**: Maurici mor l'abril de 1625, abans de la rendició (5 de juny).
- **Parker**: el fa morir «a fines de ese año» i recull la llegenda que el va matar el disgust de Breda.

El fet porta la versió que guanya (`certesa: segura`, `font: "[[Israel 1990]]"`), i l'altra s'explica. Si el relat vol la versió perdedora, es fa una Llicència: *Faig morir Maurici després de la rendició*.

### B5. Persones

- `naixement` i `mort` en forma de data: Noto en calcula l'edat i *Porta al projecte* les passa a la fitxa del personatge.
- **A l'època del relat** és la secció que importa en escriure: quina edat té, què fa, què vol el 1625.
- **Què en diuen les fonts**: com el veu cadascuna. A *Nassau, Maurits van*, Parker el diu «el temible caudillo enemigo»; Israel diu que als anys 1620 la seva autoritat ja s'erosionava.
- No cal una Persona per a cada nom. Se'n fa una quan surt en dues notes o més o pot ser un personatge. Luis de Velasco, de moment, només és a *Spinola rep el comandament suprem el 1603*.

**Portar-la al projecte**: botó dret sobre la nota → *Porta al projecte…*. Com que és a `Persones/`, Noto proposa el grup `personatges`.

### B6. Llocs

Les tres seccions que no dona una enciclopèdia:

- **Com es percep**: llum, sorolls, olors, aigua.
- **Com s'hi arriba**: distància i temps. A *Camí Espanyol*: de Milà a Namur, 48 dies de mitjana.
- **Avui, i no llavors**: el que no s'ha d'escriure.

`jurisdiccio` diu qui governa als anys del relat. A *Breda*: «Províncies Unides fins al 1625; monarquia hispànica del 1625 al 1637».

### B7. Preguntes

La Pregunta neix escrivint i té un cicle: `oberta` → `parcial` → `resposta` (o `abandonada`).

- **On buscar** és una llista de tasques (`- [ ]`, `- [x]`), amb la graella per desmuntar la pregunta (B7 bis).
- **El que he trobat** enllaça els fets.
- **Resposta** és una frase, amb la certesa.

Les tres que hi ha ara:

- *Quant trigava una notícia de Breda a Madrid*: resposta (deu dies).
- *On dormia la tropa a Breda després del 1625*: parcial (Parker cita l'arxiu de Breda).
- *Quant cobrava un soldat de la guarnició de Breda el 1625*: oberta.

### B7 bis. De «com era?» a la Guia d'escriptura

Un Fet respon *quan*, *quant* i *és cert que*. Una pregunta de *com era* («com era la casa d'un pintor de Delft el 1650?») no la respon cap nota sola: es desmunta en peces i es torna a muntar en una pàgina.

1. **Lligar-la a una escena.** A `per_a`, l'escena que la demana: què veu, què toca i amb qui parla el personatge. Sense escena, la pregunta no s'acaba mai.
2. **Desmuntar-la** amb la graella d'*On buscar*. Les línies que l'escena no demana s'esborren.
3. **Mirar què hi ha al vault** abans de llegir res: `tipus=material AND ambit=casa`, `tipus=lloc AND taller`, les mencions (Ctrl+Alt+B).
4. **Llegir només pels buits.** Cada troballa va a la seva nota:

   | Línia de la graella | On va |
   |---|---|
   | Espai | Lloc, Imatge |
   | Objectes, diners | Vida material, Document (inventaris, contractes) |
   | Gent i qui mana | Persona, Fet |
   | Gestos i horari | Vida material (`ambit: ofici` o `costum`), Imatge |
   | Sentits | Lloc, *Com es percep*; Vida material, *Com és* |
   | Paraules | Terme |
   | Què no hi havia encara | Lloc, *Avui, i no llavors*; Vida material, *Anacronismes a evitar* |

5. **Muntar la Guia d'escriptura**, a `Relat/`: una pàgina, amb enllaços a les notes d'on surt. El Tema diu què n'entenc; la Guia, què hi poso. El que només val per analogia, s'hi diu. A *Zones lliures*, el que no se sap i es pot inventar.
6. **Portar-la al projecte** (*Porta al projecte…*) i escriure. Omplir un buit no demana cap Llicència; anar contra el que se sap, sí (B8).

La pregunta es pot deixar en `parcial` quan l'escena ja es pot escriure.

### B8. Llicències i nota de l'autor

Cada vegada que el relat s'aparta de la història, una Llicència. Amb `fet` (el fet que es modifica), `estat` i `nota_autor: si`, la nota de l'autor del final es fa amb una consulta (C3). La secció *Per a la nota de l'autor* ja és el text.

### B9. El diari

Un per dia de recerca (*2026-12-22*): què he fet, què he trobat (enllaços), preguntes noves, pendent. És el que permet tornar a la recerca al cap d'un mes.

### B10. Afinar el sistema

**Fer servir:**

- Seccions buides: es deixen; no cal omplir-ho tot.
- Enllaçar, no copiar: si una dada ja és en un fet, la lectura hi enllaça.
- `utilitzada: si` quan un fet entra en un capítol.
- Les mencions (Ctrl+Alt+B) en lloc d'índexs a mà: la fitxa d'una font no necessita la llista de les seves lectures, perquè cada lectura té `font: "[[…]]"`.
- Repassar els `[?]` (panell de marques) abans d'escriure un capítol amb aquelles dades.

**Canviar una plantilla:**

1. S'edita a `Plantilles/`: és una nota com les altres.
2. Un camp nou: sense accents; si té valors tancats, s'afegeixen a A4.
3. Les notes que ja hi ha no canvien soles: el camp nou s'hi posa quan es tornen a obrir.

**Fonts de fora:**

- El Web Clipper d'Obsidian fa servir la seva plantilla, amb claus amb accents (`títol`, `descripció`) i `etiquetes`. Convé canviar-la perquè escrigui `tipus: font`, `genere: web`, `titol`, `fitxer` (l'adreça) i `tags`. Mentrestant, es corregeix a mà, com s'ha fet amb el clipping de la Viquipèdia.
- Una font de fiabilitat baixa és per orientar-se, no per citar. Al clipping de la Viquipèdia, l'enllaç a Alejandro Farnesio porta a un altre Farnesio, del segle XVII.

---

## C. Explotar-les: cerques i carpetes dinàmiques

### C1. Cerca o consulta

Al panell de cerca (Ctrl+Maj+I), amb l'àmbit **Vault**:

- `Breda` cerca el text.
- `llocs:Breda`, `tipus=fet`, `data>1600` o qualsevol cosa amb `AND`, `OR`, `NOT` és una **consulta**: mira la capçalera.

Les dues coses es combinen: `tipus=fet AND motí` són els fets que diuen «motí».

### C2. Els operadors

| Operador | Fa | Exemple |
|---|---|---|
| `camp:valor` | Conté la paraula | `llocs:Breda`, `font:Parker` |
| `camp=valor` | És igual (un enllaç `[[Breda]]` és `Breda`) | `llocs=Breda`, `certesa=dubtosa` |
| `camp<>valor` | No és igual (cap element de la llista) | `utilitzada<>si`, `risc<>cap` |
| `>`, `<`, `>=`, `<=` | Números o dates | `data>=1624`, `des_de<=1625` |
| `camp:*` | Té valor | `data:*` |
| `NOT camp:*` | Està buit o no hi és | `NOT data:*` |
| `tag:nom` | Etiqueta (i les niades) | `tag:tema/quotidia` |
| `NEAR/n` | A menys de n paraules | `Breda NEAR/10 notícia` |
| `paraula~` | Aproximada (errors d'escriptura) | `Hoogstratten~` |
| `"…"` | Valor amb espais o comes | `persones="Spinola, Ambrogio"` |

**Les dates són intervals, i Noto només dona el que és segur.** `1625` és tot l'any; `1625-04`, tot el mes. Per això:

- `mort>1625` vol dir «mor després de tot el 1625» i deixa fora Maurici (`mort: 1625-04`).
- `mort>=1625` hi inclou els que moren durant el 1625.

Vegeu la diferència a C3, «Qui és viu el 1625».

### C3. Receptari

Consultes reals sobre aquest vault, amb el que donen avui:

**El que sé de Breda el 1624-1625**
`llocs:Breda AND data>=1624 AND data<=1625`
→ *Setge de Breda*, *La guarnició de Breda surt amb honors*, *La notícia de Breda arriba a Madrid deu dies després*, *Maurici mor abans que caigui Breda*

**Els fets de Breda que encara no he fet servir**
`tipus=fet AND llocs=Breda AND utilitzada<>si`
→ els tres fets de Breda

**On surt Spinola**
`persones="Spinola, Ambrogio"`
→ el setge, la sortida de la guarnició, el comandament del 1603 i el gravat de Callot

**Qui és viu el 1625**
`tipus=persona AND naixement<1625 AND mort>=1625`
→ Olivares, Justí de Nassau, Maurici i Spinola. Amb `mort>1625`, Maurici en queda fora.

**Què es pot fer servir el 1625**
`tipus=material AND des_de<=1625 AND fins_a>=1625`
→ *Banda vermella*, *Escut d'or*

**Paraules que demanen una decisió**
`tipus=terme AND risc<>cap`
→ *Electo* (fals amic), *Sustento* i *Pica seca* (opacs)

**Feina pendent**
`tipus=pregunta AND estat<>resposta`, ordenat per `camp:prioritat`
→ *On dormia la tropa a Breda després del 1625*, *Quant cobrava un soldat de la guarnició de Breda el 1625*

**Fets sense data**
`tipus=fet AND NOT data:*`
→ el pagament a l'església, les sis setmanes de Milà a Namur, les cartes de dotze dies a un mes

**Tot el que ve de Parker**
`font:Parker AND tipus=fet`
→ set fets

**La nota de l'autor**
`tipus=llicencia AND nota_autor=si AND estat=aplicada`
→ cap encara (l'única llicència és `proposada`)

**Dades per comprovar**
`[?]`
→ 16 notes de recerca (és text, no consulta: troba la marca)

**El que només val per analogia**
`abast=analogia`
→ cap encara (el camp és nou: les notes d'abans no el tenen)

**Fonts de poca confiança**
`tipus=font AND fiabilitat=baixa`
→ el clipping de la Viquipèdia

**Un tema, tots els tipus**
`tag:tema/quotidia`
→ dos fets, una pregunta i la banda vermella

**Text a prop de text**
`Breda NEAR/10 notícia`
→ sis notes, el diari inclòs

### C4. La cronologia, ordenada

Amb l'ordre *Per camp* → `data` (al panell, el desplegable d'ordre; a la línia d'ordres, `--ordre camp:data`), `tipus=fet AND data:*` dona els fets en ordre cronològic:

```
1572        Els rebels prenen l'arsenal de Veere el 1572
1572-1607   Més de quaranta-cinc motins entre 1572 i 1607
1583-02     El febrer de 1583 l'exèrcit no cobra deu dies pel calendari nou
1598-08-08  La guarnició de la ciutadella d'Amberes s'amotina…
1603        Spinola rep el comandament suprem el 1603
1625-04     Maurici mor abans que caigui Breda
1625-06-05  La guarnició de Breda surt amb honors
1625-06-15  La notícia de Breda arriba a Madrid deu dies després
```

### C5. Consultes desades

Les que es fan servir sovint es desen amb la ★ del panell, amb un nom. Proposta per començar:

| Nom | Consulta |
|---|---|
| Pendent | `tipus=pregunta AND estat<>resposta` |
| Per comprovar | `certesa=dubtosa OR certesa=llegenda` |
| Breda | `llocs=Breda` |
| No usat | `tipus=fet AND utilitzada<>si` |
| Nota de l'autor | `tipus=llicencia AND nota_autor=si` |

### C6. Carpetes dinàmiques

El panell de carpetes (Ctrl+Alt+C), amb l'àmbit Vault i un **camp**, fa una carpeta per cada valor. No hi ha res al disc: es refan amb el text.

**Per `data`: la cronologia de tot el vault, per anys i mesos.**

```
1572 (2)     Veere · Més de quaranta-cinc motins
1574 (1)     Motí d'Amberes de 1574
1583 (1)
  1583-02    El febrer de 1583…
1598 (1)
  1598-08    La guarnició de la ciutadella d'Amberes…
1602 (1)     Motí de Hoogstraten
1603 (1)     Spinola rep el comandament suprem
1624 (1)     Setge de Breda
1625 (3)
  1625-04    Maurici mor abans que caigui Breda
  1625-06    La guarnició surt amb honors · La notícia arriba a Madrid
1626 (1)     Callot, El setge de Breda
(sense valor)
```

Hi surten fets, esdeveniments i imatges junts: és la convenció A2 la que ho permet. El diari, amb `dia` en lloc de `data`, no hi surt.

**Per `persones`**: qui surt on. Spinola (4), Maurici (2), Justí (2), Olivares (2).

**Per `llocs`**: Breda (8), Amberes (2), Camí Espanyol (2), Hoogstraten (1), Veere (1). Un lloc amb moltes notes i sense nota pròpia (Amberes) és la propera nota de Lloc per fer.

**Per `tipus`, ordenat *Per nombre***: l'estat del vault. Avui, 12 fets, 7 fonts, 5 lectures, 5 persones… Si les lectures creixen i els fets no, s'està llegint sense extreure.

**Per `estat`, amb *Només els de la cerca***: primer es cerca `tipus=pregunta` i després s'agrupa per `estat`. Avui: oberta (2), parcial (1), resposta (1).

Un doble clic a una carpeta en fa la consulta (`llocs=Breda`) al panell de cerca, i a partir d'aquí es pot afinar (C7).

### C6 bis. La taula de resultats

La taula (Ctrl+Alt+Y) ensenya el que troba una consulta amb els camps en columnes. Les carpetes diuen *quants* n'hi ha de cada; la taula deixa *comparar-los* de cop.

| Per veure | Consulta | Columnes |
|---|---|---|
| La cronologia, amb qui i on | `tipus=fet` | `data`, `llocs`, `persones`, `certesa` |
| El que falta comprovar | `certesa=dubtosa OR certesa=llegenda` | `data`, `certesa`, `llocs` |
| El que encara no s'ha fet servir | `tipus=fet AND utilitzada<>si` | `data`, `llocs`, `persones` |

Un clic a `data` ordena per la data històrica. Una cel·la buida és un camp per omplir: ordenant per la columna, tots queden junts al final. Les que es miren sovint es desen amb la ★.

### C7. Afinar un resultat

- **Refina**: cerca només dins del resultat que hi ha. Després de `tipus=fet`, *Refina* amb `llocs=Breda` dona els tres fets de Breda; i amb `certesa<>segura`, el que és dubtós (avui, res).
- **Ordre**: per data (`camp:data`), per prioritat, per títol, o per rellevància, si es cerca text.
- **Per escenes** no té sentit al vault: és per al manuscrit.

### C8. Un recorregut: preparar una escena

Una escena a Madrid el juny de 1625, el dia que arriba la notícia de Breda:

1. `data=1625-06`: què passa aquell mes. Surten la rendició (dia 5) i la notícia a Madrid (dia 15).
2. Carpetes per `persones`, amb *Només els de la cerca*: qui hi és. Justí de Nassau i Spinola, a Breda; Olivares, a Madrid.
3. *Guzmán y Pimentel, Gaspar de* → *A l'època del relat*: el seu any bo, però parla de la ruïna de la hisenda.
4. `tipus=persona AND naixement<1625 AND mort>=1625`: qui és viu i en pot parlar.
5. `tipus=terme`: com parlen.
6. `[?]` als resultats: abans d'escriure, comprovar el que és de memòria.
7. En acabar: `utilitzada: si` als fets que han entrat a l'escena, i una Llicència si s'ha canviat res.

### C9. A la línia d'ordres

El mateix sense obrir Noto:

```
python3 -m noto cerca --vault <vault> 'llocs=Breda AND data>=1624'
python3 -m noto cerca --vault <vault> --ordre camp:data 'tipus=fet AND data:*'
python3 -m noto agrupa --vault <vault> data
python3 -m noto agrupa --vault <vault> estat -c 'tipus=pregunta'
python3 -m noto agrupa --vault <vault> tipus --nombre
```

La línia d'ordres no sap quina és la carpeta de plantilles, i les plantilles hi surten (amb els camps buits). A la interfície de Noto, no.

---

## Annex 1. Claus de cada plantilla

| Plantilla | `tipus` | Claus pròpies |
|---|---|---|
| Font | `font` | autor, titol, subtitol, any, editorial, llengua, genere, fitxer, estat, fiabilitat |
| Lectura | `lectura` | font, capitol, pagines |
| Document | `document` | genere, data, data_original, calendari, autor, destinatari, llocs, persones, arxiu, signatura, edicio, llengua, fitxer, fiabilitat |
| Imatge | `imatge` | genere, autor, data, conservacio, fitxer, llocs, persones, fiabilitat |
| Fet | `fet` | data, data_fi, calendari, certesa, abast, llocs, persones, font, utilitzada |
| Esdeveniment | `esdeveniment` | genere, data, data_fi, calendari, certesa, llocs, persones, utilitzada |
| Persona | `persona` | aliases, naixement, mort, rol, bandol, confessio, llocs, utilitzada |
| Lloc | `lloc` | aliases, genere, jurisdiccio, regio, coordenades |
| Vida material | `material` | ambit, des_de, fins_a, abast, llocs, grup, preu, utilitzada |
| Terme | `terme` | aliases, llengua, categoria, des_de, risc, utilitzada |
| Tema | `tema` | estat |
| Pregunta | `pregunta` | estat, prioritat, per_a |
| Guia d'escriptura | `guia` | estat, per_a |
| Llicència | `llicencia` | genere, fet, capitol, estat, nota_autor |
| Diari de recerca | `diari` | dia |

Totes, a més: `creada` i `tags` (el diari, només `dia`).

## Annex 2. Abans de tancar una nota

- [ ] `tipus` hi és.
- [ ] Les dates, en forma `AAAA[-MM[-DD]]`, en estil nou, i amb la precisió de la font.
- [ ] Els enllaços de la capçalera, entre cometes (Noto les posa sol).
- [ ] Els valors tancats, de la llista d'A4.
- [ ] Cada afirmació, amb la pàgina (o `[?]`).
- [ ] Les etiquetes, de `tema/`.
