# Com es fa servir Noto

Noto és una carpeta de fitxers Markdown: un capítol per fitxer al grup *Manuscrit*, i
les fitxes (personatges, llocs, notes, recerca) als altres grups de l'arbre. Tot el que
escrius es queda en aquests fitxers, que es poden obrir amb Fàbula, amb Obsidian o amb
qualsevol editor de text.

## Dreceres principals

{{dreceres}}

Totes les dreceres es poden canviar a *Edita → Preferències → Dreceres*. La paleta
d'ordres (Ctrl+Maj+P) troba qualsevol acció pel nom.

## Dades del projecte

*Projecte → Dades del projecte…* canvia el títol, el subtítol, l'autoria, l'idioma
(el del corrector i el de la compilació), l'objectiu de paraules, la data límit, la
sinopsi i la llista d'estats, que són a `projecte.md`. Els estats es poden reordenar
(arrossegant-los o amb *Amunt* i *Avall*) i canviar de nom amb un doble clic: el nom
nou passa també als capítols, a les fitxes i a les escenes que el feien servir, després
de confirmar-ho i amb una còpia de cada fitxer a `.versions/`. Treure un estat de la llista
no canvia cap fitxer: el que el feia servir el conserva i es mostra com a desconegut. La
llista no pot quedar buida. Fàbula fa el mateix amb la tecla D.

## Escenes

Un títol de tres coixinets obre una escena, fins al títol següent:

    ### La cuina
    <!-- pov: Anna; lloc: el mas; data: 1936-07 -->

La línia de comentari just a sota, si n'hi ha, són les metadades de l'escena. També es
poden canviar al panell de metadades (F9).

## Panell de consulta

Per llegir una fitxa o un altre capítol mentre escrius: *Ves → Consulta un document…*
(Ctrl+Maj+J), o *Consulta al panell* al menú contextual de l'arbre. S'obre al costat de
l'editor (o a sota, amb *Visualitza → Panell de consulta a sota*) i és només per llegir:
el document que s'edita continua sent el de l'editor. Si el fitxer canvia, el panell es
refresca sense perdre el lloc. Ctrl+2 hi porta el teclat i Esc torna a l'editor.

## Enllaços

- `[[Anna Puig]]` enllaça amb una fitxa o un capítol pel títol o per l'àlies.
- `[[Anna Puig|l'Anna]]` mostra un altre text; `[[el pou#Fons]]` va a una secció.
- `![[mapa.png]]` és un adjunt. En compilar, els enllaços es queden amb el text que es veu.

## Notes i pendents

- `%% una nota %%`: una nota per a tu. No surt al manuscrit compilat ni la revisa el corrector.
- `TODO`: una cosa per fer. Es conserva al text, i en compilar se n'avisa.
- `[?]`: un dubte (una dada per comprovar, una paraula per decidir). També se n'avisa en compilar.

## Marques de revisió (CriticMarkup)

| Marca | Vol dir | En compilar |
|---|---|---|
| `{++text++}` | text afegit | es queda el text |
| `{--text--}` | text esborrat | desapareix |
| `{~~abans~>després~~}` | substitució | es queda *després* |
| `{==text==}` | text ressaltat | es queda el text |
| `{>>comentari<<}` | comentari | desapareix |

Una marca no pot passar d'un paràgraf a un altre.

## Desat i còpies

Per defecte, Noto desa sol quan deixes d'escriure uns segons, quan canvies de document i
quan surts. Es pot apagar a *Preferències → Desat*: aleshores només es desa amb Ctrl+S, i
en canviar de document o en sortir es pregunta què fer amb els canvis. Sempre es guarda
una còpia de recuperació per si l'ordinador o Noto fallen, i abans del primer desat de
cada document se'n guarda la versió anterior a `.versions/`.
