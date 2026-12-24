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
| `tags` | Agrupacions que surten de l'ús (A5). | `tags: [tema/militar]` |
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

- **A la capçalera**, `[[` obre la mateixa llista que al text: les notes del vault i els capítols i les fitxes del projecte; després de `#`, els apartats (`per_a: "[[Capítol 1#La casa del pintor]]"`). Si els escrius sense cometes, tal com surten: `font: [[Parker 1972]]`, `llocs: [[Breda]][[Camí Espanyol]]` (o separats per comes). En sortir de la línia, Noto hi posa les cometes i els claudàtors que YAML demana: `llocs: ["[[Breda]]", "[[Camí Espanyol]]"]`. Si els escrius amb un altre programa, sense cometes, Noto els entén igualment, però Obsidian no.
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
| `genere` (Esdeveniment) | setge · batalla · tractat · moti · revolta · epidemia · inundacio · catastrofe · festa · execucio · viatge · etapa |
| `genere` (Lloc) | ciutat · poble · fortalesa · edifici · carrer · canal · riu · regio · cami |
| `genere` (Llicència) | invencio · compressio · desplacament · anacronisme · personatge-compost · omissio |
| `ambit` (Vida material) | vestit · menjar · beguda · moneda · arma · eina · casa · moble · ofici · costum · salut · transport · escriptura · llum |
| `categoria` (Terme) | militar · moneda · mesura · ofici · tractament · religio · insult · institucio |
| `risc` (Terme) | cap · anacronisme · fals-amic · opac |
| `bandol` (Persona) | monarquia · republica · neutral · canviant |
| `utilitzada`, `nota_autor` | si · no |

Si cal un valor nou, s'afegeix aquí abans de fer-lo servir.

**`abast` i `certesa` són dues coses.** `certesa` diu si la dada és bona; `abast`, on val: per a Delft mateix, per a Holanda en general, o només per analogia (una altra ciutat, un altre país o una altra època). Un inventari d'Amsterdam pot ser `certesa: segura` i, per a una casa de Delft, `abast: analogia`. Es deixa buit si la dada no es fa servir per descriure Delft o Holanda (la rendició de Breda, una carta a Madrid): el lloc ja és a `llocs`.

### A5. Camps i etiquetes

Els **camps** organitzen: donen a cada nota una posició fixa (quan, on, de quina mena, amb quina certesa). Les **etiquetes** classifiquen: fan aparèixer agrupacions que no s'havien previst. La utilitat ve de creuar-los, i per això han de ser independents.

| | Camps | Etiquetes |
|---|---|---|
| Es decideixen | Abans, amb la plantilla | Després, amb l'ús |
| Forma | Els mateixos per a totes les notes d'un tipus | Lliures, a qualsevol nota o paràgraf |
| Demanen | Constància: un camp a mig omplir enganya | Intenció: una etiqueta posada per rutina no diu res |
| Responen | El que ja se sap que es voldrà preguntar | El que es comença a veure |
| Si falten | És un buit per omplir (`NOT data:*`) | No vol dir res |

Una persona, un lloc o una font no són cap etiqueta: tenen nota, i s'hi enllaça des d'un camp (`llocs`, `persones`, `font`).

Els exemples que segueixen són possibles, no notes del vault.

#### Quatre regles

**1. Independència.** Si l'etiqueta es pot endevinar mirant els camps, no aporta res.

- Feble: un fet amb `llocs: ["[[Breda]]"]` i `#breda`, o amb `certesa: dubtosa` i `#dubtós`.
- Forta: el mateix fet amb `#rumor`, perquè el que interessa és com en corre la veu. Cap camp no ho diu.

**2. Creuament.** L'etiqueta aplega coses dispars; els camps les ordenen i les parteixen. Si `#rumor` és en una carta, un fet, una persona i una paraula d'època:

| Consulta | Què ensenya |
|---|---|
| `tag:rumor`, ordenada per `camp:data` | Com viatja una notícia |
| `tag:rumor AND llocs=Madrid` | Què se sentia dir a Madrid |
| `tag:rumor AND certesa=llegenda` | El que es deia i no era cert |

Sense l'etiqueta no hi ha conjunt; sense els camps, el conjunt és una pila. Una condició de camp deixa fora les notes que no el tenen: per veure-ho tot, l'etiqueta sola.

**3. Granularitat.** El camp parla de tota la nota; l'etiqueta pot assenyalar un sol paràgraf. En una lectura llarga sobre finances, `#olor` al costat de la frase que descriu un campament la fa trobable el dia que s'escriu l'escena.

**4. Maduració.** L'etiqueta és el lloc de prova de l'estructura. Quan s'ha fet servir prou, es mira què aplega i se'n decideix el futur:

| Què s'hi observa | Es torna |
|---|---|
| S'hi distingeixen valors: per carta, de viva veu, imprès | Un **camp** amb valors tancats (`via: carta`), a A4 i a la plantilla |
| Hi ha una pregunta a dins: per què Madrid ho sap tan tard? | Una **nota** de Pregunta o de Tema |
| Continua aplegant coses dispars i útils | Una **etiqueta** estable |
| No s'ha cercat mai | S'esborra |

Els camps, doncs, només augmenten quan l'ús n'ha demostrat la necessitat.

#### La prova

- **Abans de crear un camp**: s'omplirà a totes les notes d'aquest tipus?
- **Abans de posar una etiqueta**: què es vol trobar junt que ara quedaria separat?

Sense una resposta clara, no cal ni l'un ni l'altra.

#### Com s'escriuen

- **A la capçalera**, `tags: [tema/militar, rumor]`: val per a tota la nota.
- **Al text**, `#rumor`: val per al paràgraf. Va a l'inici de la línia o després d'un espai.
- **Niades**, quan una àrea en té diverses a dins: `tag:tema` troba totes les de `tema/…`.
- **Sempre igual**, en minúscula i sense accents: `tema/política` i `tema/politica` són dues etiquetes.

`tag:rumor` troba les de la capçalera i les del text. Les carpetes dinàmiques i la taula, per `tags`, només miren la capçalera.

Les de `tema/` que ja hi ha al vault (`militar`, `economia`, `politica`, `religio`, `quotidia`, `art`) són un punt de partida, no una llista tancada: maduren amb la regla 4, com qualsevol altra.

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

El panell de marques (Ctrl+Alt+M), amb l'àmbit del vault, les llista totes o, amb el segon desplegable, només els `[?]`, els `TODO` o les notes:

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

Si la nota ja existeix i no segueix cap plantilla, o n'ha de seguir una altra: s'obre i, botó dret a l'editor → *Aplica una plantilla*. La capçalera passa a ser la de la plantilla (Noto avisa dels valors que es perdran), i al text s'hi afegeixen les seccions que falten.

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

El **Fet** diu què és cert. L'**Esdeveniment** explica com va anar. El **Tema** mira d'entendre per què, o què vol dir.

| | Fet | Esdeveniment | Tema |
|---|---|---|---|
| Què és | Una afirmació | Una cosa que passa, amb parts | Una qüestió per entendre |
| Respon | És cert que…? Quan? Quant? | Què va passar, i en quin ordre? | Per què? Què vol dir? |
| Data | Un dia, un període (`data_fi`) o cap | Un inici i, si dura, un final (`data_fi`) | Cap; en parla de moltes |
| Mida | Unes línies | Una pàgina, amb cronologia | El que calgui |
| El títol | Una frase amb verb | Un nom | Un nom, o un problema |
| S'equivoca si | La font no ho diu, o una altra ho desmenteix | Hi falta una part, o l'ordre no és aquest | L'explicació no aguanta els fets |
| S'acaba | Quan té la font | Quan se sap com va anar | Mai del tot (`esborrany`, `madur`) |
| Al vault | *La guarnició de Breda surt amb honors* | *Setge de Breda* | *Els motins de l'exèrcit de Flandes* |

#### Un exemple sencer: Lisboa, 1755

L'1 de novembre de 1755, dia de Tots Sants, un terratrèmol destrueix Lisboa. Després venen un tsunami i un incendi. Les notes d'aquest exemple no són al vault.

**Els fets.** Cadascun es pot comprovar sense els altres:

| Fet | `data` | Per què és un fet a part |
|---|---|---|
| *El terratrèmol comença cap a tres quarts de deu del matí* | 1755-11-01 | Una hora, i per tant on era la gent: a missa |
| *El mar entra a Lisboa uns quaranta minuts després* | 1755-11-01 | Qui havia fugit cap al port encara no ho sabia |
| *El rei no vol tornar a dormir entre parets* | 1755-11 | Parla d'una persona, no de la ciutat |
| *La Gazette de París en parla el 22 de novembre* | 1755-11-22 | Un altre lloc i una altra data: tres setmanes de camí |
| *A Lisboa moren entre 30.000 i 40.000 persones* | 1755-11 | Una xifra discutida: `certesa: probable` i *Altres versions* |
| *Malagrida publica que el terratrèmol és un càstig de Déu* | 1756 | Una opinió; vegeu més avall |

**L'esdeveniment.** *Terratrèmol de Lisboa* posa els fets en ordre i explica el que cap no diu sol: que una desgràcia porta l'altra.

```markdown
---
tipus: esdeveniment
data: 1755-11-01
data_fi: 1755-11
llocs: ["[[Lisboa]]"]
---

# Terratrèmol de Lisboa

*Un terratrèmol, un tsunami i un incendi destrueixen la ciutat.*

## Cronologia

- 1755-11-01, matí — La terra tremola — [[El terratrèmol comença cap a tres quarts de deu del matí]]
- 1755-11-01, uns quaranta minuts després — [[El mar entra a Lisboa uns quaranta minuts després]]
- 1755-11 — La ciutat crema uns cinc dies

## Com es va viure

Les espelmes de Tots Sants, enceses a les esglésies, ajuden a calar foc a la ciutat.

## Qui ho va saber i quan

- París, tres setmanes després — [[La Gazette de París en parla el 22 de novembre]]
```

El primer dia, l'incendi només és una línia de la cronologia. Si se'n sap prou per explicar-lo (on comença, com s'escampa, qui l'apaga), pot tenir el seu esdeveniment, enllaçat des d'aquest.

**Els temes.** Del mateix esdeveniment en surten més d'un, i cadascun tria uns fets i en deixa d'altres:

- *Càstig de Déu o causa natural?* Hi van Malagrida, que hi veu un càstig; Kant, que el 1756 hi busca causes naturals; i Voltaire, que discuteix que tot estigui bé tal com és. L'hora del terratrèmol hi compta: per què Déu tomba les esglésies a l'hora de missa?
- *Com una catàstrofe dona poder a un ministre.* Hi van les forques contra els saquejadors, el qüestionari a les parròquies i els plans de reconstrucció del 4 de desembre. Malagrida hi torna a sortir, ara com a enemic de Pombal: desterrat el 1756 i executat el 1761.

Un mateix fet, doncs, serveix per a dos temes i hi vol dir coses diferents. Per això el fet va a part i no s'escriu a dins de cap dels dos.

#### La mateixa cosa, tres vegades

| Assumpte | Fet | Esdeveniment | Tema |
|---|---|---|---|
| El Titanic | *El Titanic duia bots per a 1.178 persones i n'hi anaven unes 2.200* | *Enfonsament del Titanic* (14-15 d'abril de 1912) | *Per què complir la norma no va salvar el passatge* |
| Un casament | *L'àvia es va casar de negre* | *El casament dels avis* | *Què s'esperava d'una núvia* |
| Un partit | *El gol va arribar al minut 93* | *La final* | *Per què aquell equip no sabia defensar un resultat* |

El fet del Titanic no té hora ni és cap episodi: ja era cert quan el vaixell va salpar. **Un fet no ha de ser una cosa que passa**; n'hi ha prou que sigui cert.

#### Quatre confusions

**1. Un fet gros no és un esdeveniment.** El que compta no és la importància, sinó si té parts per explicar. «Maurici de Nassau mor l'abril de 1625» és importantíssim i és un Fet. Si s'han d'explicar la malaltia, la successió i l'enterrament, llavors cal un Esdeveniment, i el fet s'hi enllaça.

**2. Una opinió pot ser un fet.** «El terratrèmol és un càstig de Déu» no es pot comprovar. «Malagrida ho publica el 1756», sí. S'escriu qui ho diu i quan, i `certesa: segura` vol dir que ho va dir, no que tingués raó.

**3. Un «perquè» no és un fet.** «Lisboa crema perquè és Tots Sants» ajunta un fet (hi havia espelmes enceses) i una explicació. El fet va a la seva nota. L'explicació va a l'Esdeveniment si és un pas de la història, o al Tema si s'ha de discutir.

**4. Una matèria no és un tema.** «La religió» és una etiqueta (`tema/religio`): aplega notes. *Càstig de Déu o causa natural?* és un Tema: hi ha una cosa per entendre, i la nota hi respon. Si la línia de sota del títol (*Què vull entendre*) no surt, encara no hi ha tema.

I entre **Tema i Pregunta**: la Pregunta es tanca quan es troba la dada (*Quant trigava una notícia de Breda a Madrid*: deu dies); el Tema creix amb cada lectura.

#### Com es decideix

Per ordre, i s'atura al primer sí:

1. Es pot dir en una frase i comprovar en una font? **Fet.**
2. Té un abans, un durant i un després que cal explicar? **Esdeveniment.**
3. Vull entendre per què, o què vol dir? **Tema.**
4. Només em falta una dada? **Pregunta** (B7).

Si la frase té una «i», mira si són dos fets. «Breda es rendeix el 5 de juny i la notícia arriba a Madrid el 15» ho són: tenen dates i persones diferents, i un personatge pot saber-ne un i no l'altre.

En cas de dubte, fes un **Fet**. És el més petit i no fa nosa: quan n'hi hagi uns quants que s'expliquin junts, l'Esdeveniment o el Tema es fa enllaçant-los, sense refer res.

#### Prova-ho

| Què has llegit | Què és |
|---|---|
| El Consell d'Estat calcula que el 1622 s'han gastat en va uns 3,7 milions de ducats | Fet |
| Els veterans espanyols ocupen Amberes, trien un electo, negocien i cobren | Esdeveniment |
| Els soldats s'amotinaven perquè era l'única manera de cobrar sense esperar el final de la guerra | Tema: és una explicació, i es pot discutir |
| Parker veu en els motins una de les primeres formes de negociació col·lectiva | Va al *Debat* del Tema: és una interpretació moderna, no una dada de l'època |
| Una carta entre Madrid i els Països Baixos trigava de dotze dies a un mes | Fet, sense data (A2, regla 6) |

*Dades de l'exemple*: [terratrèmol de Lisboa](https://en.wikipedia.org/wiki/1755_Lisbon_earthquake), [Malagrida](https://en.wikipedia.org/wiki/Gabriel_Malagrida), [el poema de Voltaire](https://en.wikipedia.org/wiki/Po%C3%A8me_sur_le_d%C3%A9sastre_de_Lisbonne) i [els bots del Titanic](https://en.wikipedia.org/wiki/Lifeboats_of_the_Titanic), a la Viquipèdia en anglès; la notícia a París, de l'article de Jürgen Wilke a [EGO](https://ego-ploneui.uni-trier.de/resolveuid/0000bc30f95443af84476e6e71589400). Les xifres de morts i la durada de l'incendi varien segons la font. El casament i el partit són inventats.

### B4. Quan les fonts no coincideixen

La secció *Altres versions* del Fet és sovint la més valuosa. A *Maurici mor abans que caigui Breda*:

- **Israel**: Maurici mor l'abril de 1625, abans de la rendició (5 de juny).
- **Parker**: el fa morir «a fines de ese año» i recull la llegenda que el va matar el disgust de Breda.

El fet porta la versió que guanya (`certesa: segura`, `font: "[[Israel 1990]]"`), i l'altra s'explica. Si el relat vol la versió perdedora, es fa una Llicència: *Faig morir Maurici després de la rendició*.

### B5. Persones

- `naixement` i `mort` en forma de data: Noto en calcula l'edat i *Porta al projecte* les passa a la fitxa del personatge.
- **A l'època del relat** és la secció que importa en escriure: quina edat té, què fa, què vol el 1625.
- **Què en diuen les fonts**: com el veu cadascuna. A *Nassau, Maurits van*, Parker el diu «el temible caudillo enemigo»; Israel diu que als anys 1620 la seva autoritat ja s'erosionava.
- Si la persona és al centre del relat i la biografia creix, es reparteix en notes (B5 bis).
- No cal una Persona per a cada nom. Se'n fa una quan surt en dues notes o més o pot ser un personatge. Luis de Velasco, de moment, només és a *Spinola rep el comandament suprem el 1603*.

**Portar-la al projecte**: botó dret sobre la nota → *Porta al projecte…*. Com que és a `Persones/`, Noto proposa el grup `personatges`.

El personatge és una còpia i pot allunyar-se de la història, però no perd la Persona de vista:

- Amb el personatge obert, el panell de metadades (F9) diu *Recerca: Spinola, Ambrogio*. Un clic mostra la Persona al costat del que s'escriu.
- Les mencions del personatge (Ctrl+Alt+B) tenen el grup *A través de la recerca*: els fets, les lectures i les guies que enllacen la Persona amb el camp `persones` o al text.
- Des de la Persona, el botó dret → *Obre «Ambrogio Spinola», del projecte*.

### B5 bis. Una persona central: la biografia repartida

La plantilla Persona fa per a gairebé tothom. Quan la vida d'algú és al centre del relat i se'n sap molt, un sol document no va bé: `data`, `certesa` i `font` valen per a tota la nota, i una biografia té moltes dates, certeses i fonts. Les consultes no hi poden entrar. Llavors la Persona es queda curta i fa de portal, i la vida es reparteix.

L'exemple és Carel Fabritius. Les notes són possibles, no notes del vault, i les dates són de memòria: `[?]`.

| Què | Nota | Exemple |
|---|---|---|
| Qui és, en una o dues pàgines | Persona | *Fabritius, Carel* |
| Un període de la vida | Esdeveniment, amb `genere: etapa` | *Fabritius a Delft* |
| Una dada amb font | Fet | *Fabritius entra al gremi de Delft el 1652* |
| Un episodi que no és només seu | Esdeveniment | *Explosió del polvorí de Delft* |
| Un quadre | Imatge | *Fabritius, La cadernera* |
| Algú amb pes propi | Persona | *Rembrandt* |
| Una qüestió per entendre | Tema | *Què aprèn Fabritius de Rembrandt i què en deixa* |
| Una dada que falta | Pregunta | *Va conèixer Fabritius Vermeer* |

**La Persona.** A *Biografia*, una línia per etapa, amb l'enllaç; la resta de seccions, com sempre (B5):

```markdown
## Biografia

- 1622-1641 — Infantesa i ofici — [[Fabritius a Middenbeemster]]
- 1641-1643 — Aprenentatge a Amsterdam — [[Fabritius al taller de Rembrandt]]
- 1643-1650 — Vidu, torna al poble — [[Fabritius torna a Middenbeemster]]
- 1650-1654 — Els anys de Delft — [[Fabritius a Delft]]
- 1654-10-12 — Mor — [[Explosió del polvorí de Delft]]
```

**Les etapes.** Es fan amb la plantilla Esdeveniment. Expliquen el fil, que els fets sols no donen, i enllacen els fets:

```yaml
tipus: esdeveniment
genere: etapa
data: 1650
data_fi: 1654-10-12
certesa: probable
llocs: ["[[Delft]]"]
persones: ["[[Fabritius, Carel]]"]
```

**On van.** Les etapes, a `Esdeveniments/`, com totes les notes d'aquest tipus, en una subcarpeta amb el nom de la Persona:

```
Persones/
  Fabritius, Carel.md
Esdeveniments/
  Explosió del polvorí de Delft.md
  Fabritius, Carel/
    Fabritius a Middenbeemster.md
    Fabritius al taller de Rembrandt.md
    Fabritius torna a Middenbeemster.md
    Fabritius a Delft.md
```

- L'explosió queda fora de la subcarpeta: és de tota la ciutat, no només seva.
- Els fets i les imatges van a `Fets/` i `Iconografia/`, sense subcarpeta per persona. Un fet sovint és de dues persones alhora, i el camp `persones` ja els aplega.
- A l'arbre, les etapes surten per ordre alfabètic. L'ordre cronològic el donen la *Biografia* de la Persona i les consultes.

**El camp `persones` ho lliga tot.** El porten les etapes, els fets, els esdeveniments i les imatges. La cronologia de la vida no es manté a mà, sinó que és una consulta:

| Per veure | Consulta |
|---|---|
| La vida sencera, ordenada per `camp:data` | `persones="Fabritius, Carel" AND data:*` |
| Només les etapes | `persones="Fabritius, Carel" AND genere=etapa` |
| Els fets que encara no he fet servir | `tipus=fet AND persones="Fabritius, Carel" AND utilitzada<>si` |
| El que no és segur | `persones="Fabritius, Carel" AND certesa<>segura` |

El Tema i la Pregunta no tenen `persones`: enllacen la Persona al text, i es troben amb les seves mencions (Ctrl+Alt+B).

Perquè no es descontroli:

- **Una dada viu en un sol lloc.** Si té un Fet, l'etapa hi enllaça i no la repeteix.
- **No tot ha de ser un Fet.** Un detall que no es buscarà mai sol es queda al text de l'etapa, amb la pàgina de la font.
- **Es parteix quan cal, no abans.** Es comença amb la Persona sola. Quan un apartat passa d'una pàgina, o se'n volen datar les parts, es torna nota.
- **El que és inventat no hi entra.** Va al personatge del projecte o, si contradiu el que se sap, a una Llicència (B8).

**Si la biografia ja és escrita**, no cal partir-la de cop. Si és d'un altre autor, és una Font, amb les seves Lectures; si és pròpia, es deixa a l'`Inbox/`. Les notes se'n treuen a mesura que el relat les demana.

### B6. Llocs

Les tres seccions que no dona una enciclopèdia:

- **Com es percep**: llum, sorolls, olors, aigua.
- **Com s'hi arriba**: distància i temps. A *Camí Espanyol*: de Milà a Namur, 48 dies de mitjana.
- **Avui, i no llavors**: el que no s'ha d'escriure.

`jurisdiccio` diu qui governa als anys del relat. A *Breda*: «Províncies Unides fins al 1625; monarquia hispànica del 1625 al 1637».

### B7. Preguntes

La Pregunta neix escrivint i té un cicle: `oberta` → `parcial` → `resposta` (o `abandonada`).

- **On buscar** és una llista de tasques (`- [ ]`, `- [x]`). La plantilla hi porta vuit línies, per a les preguntes de «com era?» (B7 bis); si només falta una dada, s'esborren i s'hi posa on mirar.
- **El que he trobat** enllaça els fets.
- **Resposta** és una frase, amb la certesa.

Les tres que hi ha ara:

- *Quant trigava una notícia de Breda a Madrid*: resposta (deu dies).
- *On dormia la tropa a Breda després del 1625*: parcial (Parker cita l'arxiu de Breda).
- *Quant cobrava un soldat de la guarnició de Breda el 1625*: oberta.

### B7 bis. De «com era?» a la Guia d'escriptura

Hi ha preguntes que es responen amb una dada: *Quant trigava una notícia de Breda a Madrid?* Deu dies. N'hi ha que no: *Com era una barraca de soldats a Breda?* Per escriure-hi una escena cal saber quants hi dormien, en què, amb qui, què s'hi sentia i com en deien. No és una pregunta: en són vuit o deu de petites.

Aquestes preguntes es treballen en tres passos, i cada pas té la seva nota:

| Pas | Nota | Què hi ha |
|---|---|---|
| 1. Partir la pregunta gran en preguntes petites | **Pregunta** | El que em falta saber |
| 2. Buscar cada resposta i desar-la | **Vida material**, Lloc, Terme, Fet… | El que he trobat, amb la font |
| 3. Ajuntar el que serveix per a l'escena | **Guia d'escriptura** | El que faré servir, en una pàgina |

Si la resposta cap en una frase, no cal res d'això: n'hi ha prou amb la Pregunta (B7).

L'exemple que segueix fa tot el camí. Les dades són de Parker 1972, p. 138-140. L'escena és inventada, i les notes noves encara no són al vault.

#### Pas 1. Partir la pregunta

**Primer, l'escena.** *Un soldat acabat d'arribar a Breda, l'hivern de 1626, entra de nit a la barraca on ha de dormir.* S'apunta a la Pregunta, a *Per què la necessito*, i l'enllaç a l'escena, a `per_a`. L'escena diu què cal saber i què no. Sense escena, sobre les barraques sempre es pot llegir un llibre més.

**Després, les preguntes petites.** La plantilla de Pregunta porta vuit línies a *On buscar*. A cada línia s'escriu el que l'escena necessita, i les que no necessita s'esborren:

```markdown
## On buscar

- [ ] Espai: quanta gent hi dormia? De què era feta?
- [ ] Objectes: hi havia llits? Qui els posava?
- [ ] Gent i qui mana: només soldats, o també dones?
- [ ] Sentits: quina llum, quina olor, quin fred?
- [ ] Paraules: com en deien?
- [ ] Què no hi havia encara: anaven d'uniforme?
```

Se n'han esborrat dues: *Diners* (ningú no hi paga res) i *Gestos i horari* (el soldat entra i s'adorm).

#### Pas 2. Buscar i desar

**Primer, al vault.** Potser una part ja hi és. La cerca `barraques` troba la nota *Breda* (els espanyols n'hi van construir després del 1625) i la pregunta *On dormia la tropa a Breda després del 1625*, que dona la pàgina de Parker. I l'última línia ja està resposta: *Banda vermella* diu que no hi havia uniforme.

**Després, als llibres**, només pel que falta. Cada resposta va a la nota que li toca, no a la Pregunta. Així servirà per a altres escenes:

| Pregunta petita | Què he trobat | On ho deso |
|---|---|---|
| Quanta gent hi dormia? | Quatre persones en dos llits; a la barraca doble, vuit en quatre llits (p. 140) | Vida material, *Barraca de guarnició* |
| De què era feta? | De pedra i fusta, en altres ciutats de guarnició (p. 140) | La mateixa nota |
| Qui posava els llits? | A les ciutadelles, els magistrats de la ciutat, de mala gana (p. 140) | La mateixa nota |
| També hi havia dones? | Sí: quatre solters o dos casats per barraca (p. 140) | La mateixa nota |
| Com en deien? | *Barraca*, igual que la cabana de campanya, que es cremava en marxar (p. 139-140) | Terme, *Barraca* |
| Anaven d'uniforme? | No: una banda o una creu vermelles | Ja hi era: *Banda vermella* |
| Quina llum, quina olor, quin fred? | No ho he trobat | Enlloc: anirà a *Zones lliures* |

A la Pregunta, es marquen les línies fetes (`- [x]`) i, a *El que he trobat*, s'enllacen les notes.

Per a altres preguntes, aquesta és la nota que sol tocar a cada línia:

| Línia d'*On buscar* | Nota |
|---|---|
| Espai | Lloc, si és un lloc concret; Vida material, si és una mena de lloc (una barraca, un taller) |
| Objectes, Diners | Vida material |
| Gent i qui mana | Persona, si té nom; si no, Fet o Vida material |
| Gestos i horari | Vida material, amb `ambit: ofici` o `ambit: costum` |
| Sentits | Lloc, a *Com es percep*; Vida material, a *Com és* |
| Paraules | Terme |
| Què no hi havia encara | Lloc, a *Avui, i no llavors*; Vida material, a *Anacronismes a evitar* |

Si la resposta surt d'un quadre o d'un document d'època (un inventari, un contracte), també se'n fa la nota d'Imatge o de Document: és la font.

#### Pas 3. Fer la Guia

La Guia és la pàgina que es té al costat mentre s'escriu. Es fa a `Relat/`, amb la plantilla *Guia d'escriptura*, i no porta res de nou: tria, de les notes, el que serveix per a aquesta escena.

```markdown
# Guia La barraca de Breda

## El lloc

Petita: dos llits per a quatre persones ([[Barraca de guarnició]]).
Pedra i fusta: és d'altres ciutats, no de Breda.

## Qui hi ha i qui mana

Quatre solters, o dos matrimonis. Hi pot haver una dona.

## Què s'hi fa

El soldat ha de compartir llit amb un desconegut.

## Com es parla

En diuen «barraca» ([[Barraca]]).

## Evitar

Uniformes ([[Banda vermella]]). Un dormitori llarg, amb fileres de llits.

## Zones lliures

La llum, l'olor, el fred. Qui li fa lloc al llit, i de mala gana o no.
```

Tres coses a vigilar:

- **El que ve d'un altre lloc s'ha de dir.** Parker parla de pedra i fusta en altres ciutats. És probable que a Breda fos igual, però no ho diu. (En una nota sobre Delft o Holanda, això es marca amb `abast: analogia`; A4.)
- **Zones lliures** és el que s'ha buscat i no s'ha trobat. Aquí es pot inventar, i no cal cap Llicència. La Llicència és per anar contra el que se sap: posar-hi vint llits, per exemple (B8).
- **La Guia no és un Tema.** El Tema explica què n'entenc (*com s'allotjava l'exèrcit, i qui ho pagava*) i serveix per a tot el llibre. La Guia diu què poso en una escena.

Per tenir-la al projecte, botó dret → *Porta al projecte…*. Noto en fa una còpia, on els enllaços es tornen text, i proposa el grup `notes`.

#### Quan es deixa de buscar

Quan l'escena ja es pot escriure, encara que quedin línies sense marcar. La Pregunta es queda en `parcial`, i el que falta és a la vista si algun dia una altra escena ho demana.

A l'exemple, l'arxiu municipal de Breda conserva documents sobre aquelles barraques (els cita Parker, p. 274). Consultar-los no cal per escriure com un soldat hi entra de nit.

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

- El Web Clipper d'Obsidian fa servir la seva plantilla, amb claus amb accents (`títol`, `descripció`) i `etiquetes`. S'ha de canviar perquè escrigui els camps d'una Font (a sota). El que s'hagi desat abans es corregeix a mà, com s'ha fet amb el clipping de la Viquipèdia.
- Una font de fiabilitat baixa és per orientar-se, no per citar. Al clipping de la Viquipèdia, l'enllaç a Alejandro Farnesio porta a un altre Farnesio, del segle XVII.

**El Web Clipper: canviar-ne els camps.** No es fa a l'Obsidian, sinó a l'extensió del navegador:

1. Al navegador, la icona del Web Clipper i després l'engranatge (*Settings*).
2. A la barra lateral, la plantilla que es fa servir (normalment *Default*), o una de nova amb *New template*.
3. A *Properties*, cada fila és un camp: el nom i el valor. Es canvien els noms, s'esborren les files que sobren i s'afegeixen les que falten. Els canvis es desen sols.

| Camp | Valor |
|---|---|
| `tipus` | `font` |
| `autor` | `{{author}}` |
| `titol` (abans `títol`) | `{{title}}` |
| `any` | `{{published\|date:"YYYY"}}` |
| `genere` | `web` |
| `fitxer` | `{{url}}` |
| `estat` | `per llegir` |
| `fiabilitat` | (buit) |
| `creada` | `{{date\|date:"YYYY-MM-DD"}}` |
| `tags` (abans `etiquetes`) | (buit) |

La `\` d'abans de la barra és només per a la taula: al Web Clipper s'escriu `|` sola.

**O importar la plantilla feta.** Es desa això com a `font-web-clipper.json`:

```json
{
  "schemaVersion": "0.1.0",
  "name": "Font web",
  "behavior": "create",
  "noteNameFormat": "{{title}}",
  "path": "Clippings",
  "noteContentFormat": "{{content}}",
  "properties": [
    {"name": "tipus", "value": "font", "type": "text"},
    {"name": "autor", "value": "{{author}}", "type": "text"},
    {"name": "titol", "value": "{{title}}", "type": "text"},
    {"name": "any", "value": "{{published|date:\"YYYY\"}}", "type": "number"},
    {"name": "genere", "value": "web", "type": "text"},
    {"name": "fitxer", "value": "{{url}}", "type": "text"},
    {"name": "estat", "value": "per llegir", "type": "text"},
    {"name": "fiabilitat", "value": "", "type": "text"},
    {"name": "creada", "value": "{{date|date:\"YYYY-MM-DD\"}}", "type": "date"},
    {"name": "tags", "value": "", "type": "multitext"}
  ],
  "triggers": []
}
```

1. A l'engranatge, s'obre qualsevol plantilla i es clica *Import*, a dalt a la dreta (o s'hi arrossega el fitxer).
2. S'arrossega *Font web* al capdamunt de la llista: la primera és la que es fa servir quan cap altra no encaixa amb la pàgina.

Les notes van a la carpeta `Clippings` (`path`). Després de cada captura, cal mirar `any` i `autor`, perquè moltes webs no en donen la data o l'autor, i posar-hi la `fiabilitat`.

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

Un doble clic a una fila obre la nota, amb una tira a sobre per tornar a la taula o passar al resultat següent: serveix per repassar-los un per un. Per només llegir-los, el botó de l'ull mostra la fila triada al panell de consulta, sense deixar la taula. Un clic a `data` ordena per la data històrica. Una cel·la buida és un camp per omplir: ordenant per la columna, tots queden junts al final. Les que es miren sovint es desen amb la ★, també amb l'amplada de les columnes, i es classifiquen en seccions amb el nom (`Biografies/Fabritius, Carel`). I des de la mateixa ★ s'exporten a un fitxer i s'importen en un altre projecte (*Exporta les taules…*, *Importa taules…*).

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
- [ ] Cada etiqueta diu alguna cosa que els camps no diuen (A5).
