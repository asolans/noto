# 01 · Format (2026-11-20)

Aquest document concreta l'annex A dels principis fins al nivell que cal per programar-lo i provar-lo. Cada regla té una prova a `proves/` i un exemple al projecte de prova `proves/dades/fabula-lorem/`.

Les regles marcades amb **(provisional)** no surten de l'annex: són decisions de Noto que s'han de contrastar amb un projecte real de Fàbula. Si Fàbula fa una altra cosa, es canvia aquest document primer i el codi després (P5).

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

Els valors són sempre text o llistes de text. La conversió (nombres, dates, `si`/`no`) la fa el model, no el lector. Quan el model espera una llista i troba un text (`personatges: Anna, Neus`), el separa per comes **(provisional)**.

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

## 4. Capítol

- **Títol**: `titol:`; si no n'hi ha, el primer títol `#` (d'un sol coixinet) del cos que no sigui dins d'un bloc de codi; si no n'hi ha, el nom del fitxer sense el prefix numèric ni l'extensió, amb els `-` i els `_` convertits en espais (`40-sense-capcalera.md` → `sense capcalera`, `30-consectetur.md` → `consectetur`). Un `##` **no** fa de títol, encara que l'annex A digui que sí. *Verificat amb Fàbula el 2026-11-20, tant per a `#` com per a `##`.* La mateixa regla s'aplica a les fitxes. *Verificat amb Fàbula el 2026-11-20.*
- **`tancat`**: és tancat només si el valor és exactament `si`. Qualsevol altre valor (`sí`, `Si`, `true`, `yes`) vol dir que no ho és. *Verificat amb Fàbula el 2026-11-20.*
- **`id`**: si no n'hi ha, el model ho indica però no n'escriu cap fins que l'usuari canviï el fitxer per una altra raó.
  *Observat el 2026-11-20*: Fàbula canvia l'`id` d'un capítol **cada cop** que es desbloqueja i es torna a bloquejar (`7e4d2b90` → `f0dac1e7`, i en una segona prova → `bbae8083`). Va contra el que diu l'annex A sobre la identitat i la sincronització. Noto no ho fa: l'`id` no es toca mai (P5).

## 4 bis. Paràgrafs

Noto mostra cada línia del fitxer com un paràgraf: entre dues línies seguides s'hi veu un espai (per defecte, mitja línia; es tria a Preferències → Editor, del 0 al 200 %), però al fitxer només hi ha un salt de línia (P2, P3). Els fitxers que ja separen els paràgrafs amb una línia buida es veuen igual que abans.

**Conseqüència per a l'exportació (pendent de decidir)**: en Markdown estricte, un sol salt de línia **no** separa paràgrafs, i pandoc ajunta les línies seguides en un de sol. La compilació de Noto haurà de tractar cada línia com un paràgraf (per exemple, convertint els salts simples en dobles abans de passar el text a pandoc). Cal comprovar què fa Fàbula en compilar.

## 5. Escenes

- Cada títol `###` (exactament tres `#` i un espai) fora d'un bloc de codi obre una escena, que dura fins al `###` següent o fins al final.
- El text abans de la primera escena és el **preàmbul** del capítol. El títol del capítol (`#`/`##`) no en forma part com a prosa.
- **Metadades d'escena**: la línia immediatament sota el títol, si és un comentari complet `<!-- … -->` d'una línia i **tots** els trossos separats per `;` són `clau: valor`. Si un tros no ho és, el comentari no són metadades i es respecta com a text. *Verificat amb Fàbula el 2026-11-20: el comentari de l'escena «Ut enim» es mostra com a text de l'escena.*
- Camps: `pov`, `lloc`, `data`, `personatges`, `sinopsi`, `estat`. `personatges` és una llista separada per comes **(provisional)**. Les claus desconegudes es conserven.
- `data`: `AAAA`, `AAAA-MM` o `AAAA-MM-DD`. Una altra forma es conserva com a text i es marca com a no vàlida.
- **Herència**: una escena pren del capítol els camps que no diu.

## 6. Enllaços

- Formes: `[[destí]]`, `[[destí|text]]`, `[[destí#secció]]`, `[[destí#^bloc]]`, i els adjunts `![[destí]]`.
- No compten dins de la capçalera, de les metadades d'escena, dels blocs de codi, del codi en línia, dels comentaris HTML ni de les notes `%% %%` **(provisional per a les dues darreres)**.
- **Resolució**: es compara el destí, sense distingir majúscules ni accents, amb el nom del fitxer, el títol, `alies` i `aliases` de cada capítol i fitxa. Si en coincideix més d'un, guanya el primer per aquest ordre: nom de fitxer, títol, àlies; i dins de cada tipus, l'ordre del projecte. Les ambigüitats es poden consultar.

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
- **`id` nou**: 8 xifres hexadecimals en minúscula, a l'atzar, que no coincideixin amb cap `id` del projecte.

## 9. Diari i instantànies

**Diari** (`.fabula/diari.csv`): una línia `AAAA-MM-DD,inici,final` per dia. `inici` és el total de paraules del projecte quan comença el dia (el `final` del dia anterior) i `final`, el total actual; les paraules del dia són la diferència. *Observat a Fàbula el 2026-11-20.* Noto hi escriu així: si la darrera línia és d'avui, en canvia només el `final`; si no, afegeix `avui,<final del darrer dia>,<total>` (o, si el diari és buit, el total en obrir el projecte com a inici). Un dia sense canvis al total no s'hi apunta. Es conserva el salt de línia del fitxer, i també la manca de salt al final; les línies que no entén es deixen tal com són. Si hi ha una línia d'un dia posterior (un rellotge desajustat), no s'hi escriu res. Si el fitxer canvia mentre s'hi escriu, es torna a llegir. **(provisional)**: si el projecte no té `.fabula/`, Noto la crea només amb `diari.csv`; cal comprovar que Fàbula ho accepta.

**Instantànies** (`.versions/<grup>/`): `<nom del fitxer sense .md>.<AAAAMMDD-HHMMSS>.md`, amb el contingut exacte del fitxer abans del canvi (`.versions/manuscrit/10-lorem-ipsum.20261120-135948.md`). *Observat a Fàbula el 2026-11-20.* Si el nom ja existeix i el contingut és diferent, Noto hi afegeix `-2`, `-3`… abans de `.md`. Els fitxers de l'arrel, com `projecte.md`, van a `.versions/` directament. Quan el fitxer ha canviat al disc i l'usuari tria una de les dues versions, l'altra s'hi desa amb el mateix nom: la del disc, si conserva la seva, o el text de l'editor (que mai no va arribar al fitxer), si carrega la del disc.

Noto en fa una abans del primer desat de cada document en una sessió (com Fàbula) i abans de qualsevol operació que no sigui escriure (P4). Si el fitxer ha canviat al disc, el desat normal s'atura per conflicte i no en fa cap fins que l'usuari tria.

**Paperera** (`.paperera/<grup>/`): `<AAAAMMDD-HHMMSS>-<nom del fitxer>`, amb el fitxer mogut tal com era (`.paperera/manuscrit/20261120-135948-10-lorem-ipsum.md`). Si el nom ja existeix, `-2`, `-3`… abans de l'extensió. **(provisional)**: el prefix de data és el de l'annex A, però cal contrastar amb Fàbula si fa servir subcarpetes per grup.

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

El corrector no revisa la capçalera, els blocs de codi, el codi en línia, els enllaços `[[…]]`, els comentaris HTML, les notes `%% %%`, les etiquetes ni les adreces.

