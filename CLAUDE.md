Projecte **Noto**: aplicació d'escriptori en Python (GNOME, KDE i Windows) per escriure, organitzar llibres i fer recerca, en una sola aplicació.

- Els principis i les decisions de partida són a `00 - Principis.md`. Qualsevol decisió que hi vagi en contra s'ha de discutir i, si s'accepta, anotar-hi.
- Projecte independent: no depèn de cap altre repositori ni en comparteix codi. Només n'adopta formats de fitxer (projectes Fàbula, vaults d'Obsidian), descrits a l'annex dels principis.
- Documents numerats (`00 - …`, `01 - …`) en català, com a la resta de l'espai de treball.

## Estructura i ordres

- `noto/nucli/`: model, format i fitxers, sense interfície. `noto/cli.py`: línia d'ordres. `noto/ui/`: interfície Qt (PySide6), que només depèn del nucli.
- `01 - Format.md`: les regles concretes del format. Les marcades **(provisional)** s'han de contrastar amb Fàbula real.
- `proves/dades/fabula-lorem/`: projecte de prova, generat per `proves/eines/genera_fabula_lorem.py`. Els seus bytes són part de les proves (`.gitattributes` hi desactiva la conversió de salts de línia): si es canvia, es regenera amb l'script.
- Entorn: `.venv/` amb PySide6 (`python3 -m venv .venv && .venv/bin/pip install -e .[gui]`).
- Proves: `.venv/bin/python -m unittest discover -s proves -t .` (sense PySide6, les de la interfície se salten).
- Interfície: `.venv/bin/python -m noto.ui [carpeta]`.
- Ordres: `python3 -m noto resum -e <carpeta>`, `python3 -m noto comprova <carpeta>`, `python3 -m noto nou <carpeta> <títol>`, `python3 -m noto compila <carpeta> [-o fitxer.docx]` i `python3 -m noto cerca <carpeta> <text>`.
- Cerca a tot el projecte: `noto/nucli/cerca_projecte.py` (regles a `01 - Format.md`, §16), al text que és a memòria, i el panell `noto/ui/cerca_projecte.py`, que comparteix el lateral esquerre amb l'arbre (`FinestraPrincipal.esquerra`, un `QStackedWidget`). FTS5 és només per al vault d'Obsidian.
- Compilació: `noto/nucli/compilacio.py` (regles a `01 - Format.md`, §13) i el diàleg `noto/ui/compilacio.py`. Els formats que no són `.md` els fa pandoc, si hi és; les proves que el necessiten se salten sense.
- Marques (revisió CriticMarkup, nota per a mi, `TODO`, `[?]`): `noto/nucli/anotacions.py` (regles a `01 - Format.md`, §14) i `FinestraPrincipal.marca`, que les posa a l'editor en un sol pas de desfer.
- Instantànies (`.versions/`) i paperera (`.paperera/`): `noto/nucli/versions.py` i `noto/nucli/paperera.py`, amb les regles de Fàbula (`fabula/project.c`: `project_snapshot`, `project_restore`, `trash_path`; `01 - Format.md`, §9). El diàleg és `noto/ui/versions.py` (`FinestraPrincipal.desa_instantania`, `mostra_versions`, `recupera_versio`). Els `id:` han de complir `noms.es_id_valid` (com `fk_valid_id`), o Fàbula els canvia.
- Estadístiques (diari i manuscrit, només lectura): `noto/nucli/estadistiques.py` (regles a `01 - Format.md`, §18) i el diàleg `noto/ui/estadistiques.py` (`FinestraPrincipal.mostra_estadistiques`). El gràfic es pinta amb `QPainter` i la paleta: PySide6-Essentials no porta QtCharts.
- Llista de marques i revisió (acceptar, rebutjar, tancar): `noto/nucli/revisio.py` (regles a `01 - Format.md`, §17), el panell `noto/ui/revisio.py` (també al lateral esquerre) i `FinestraPrincipal.resol_marca`, `salta_marca` i `resol_totes`.
- Notes al peu (inserir, anar a la nota i tornar, renumerar): `noto/nucli/notes_peu.py` (regles a `01 - Format.md`, §15) i `FinestraPrincipal.nota_peu`, `salta_nota` i `renumera_notes`.
- Gestió del projecte (crear, reordenar, canviar el títol, retirar): `noto/nucli/gestio.py`, regles a `01 - Format.md`, §11. Una operació que toca molts noms de fitxer passa per `noto/nucli/reanomena.py` (registre a `.noto/`).
- Dades del projecte (camps de `projecte.md` i llista d'estats, amb els canvis de nom propagats als capítols, fitxes i escenes): `noto/nucli/dades_projecte.py` (regles a `01 - Format.md`, §3 bis) i el diàleg `noto/ui/dades_projecte.py`, que crida `FinestraPrincipal.dades_projecte`. Fàbula (Phileas, `fabula/project.c`, tecla `D`) fa el mateix: un canvi de regles s'ha de fer als dos llocs.
- Metadades de capítol i d'escena: `noto/nucli/metadades.py` (regles a `01 - Format.md`, §12) i el panell `noto/ui/metadades.py`. Els canvis del panell passen per l'editor (`FinestraPrincipal.aplica_metadada`), no directament al fitxer, perquè es puguin desfer. L'outliner (`noto/ui/outliner.py`) fa el mateix amb el capítol obert i, amb els altres, `metadades.aplica`.
- Recerca: el grup Recerca de l'arbre mostra el vault d'Obsidian que tria l'usuari per al projecte (`noto/nucli/vault.py`, regles a `01 - Format.md`, §19; l'associació a `noto/ui/vaults.py`, `vaults.json` a la carpeta de dades). Les carpetes es llegeixen en desplegar-les (`FinestraPrincipal._desplega_vault`); les notes s'obren a l'editor com a `vault.NotaVault` (`FinestraPrincipal.nota_del_vault`, un objecte per fitxer; la recuperació, les posicions i les instantànies fan servir `element.arrel`, no `projecte.arrel`), i els altres fitxers, amb `FinestraPrincipal.obre_fora` (les proves el substitueixen). Enllaços: `vault.Index` (dins del vault), `FinestraPrincipal.destinacio` (projecte i vault), `segueix_enllac` (Ctrl+clic, el senyal `Editor.enllac_seguit`) i l'historial `enrere`/`endavant`, que s'apunta a `obre_element`. Va per fases (`00 - Principis.md`, §7, 2026-11-25).
- Panell de consulta (només lectura, P7): `noto/ui/consulta.py`, a `FinestraPrincipal.centre` (un `QSplitter` amb l'editor o l'outliner). Llegeix el fitxer del disc, no l'element del model: no s'hi edita mai.
- Rendiment: `.venv/bin/python proves/eines/mesura_rendiment.py` genera un llibre gran (`proves/eines/genera_llibre_gran.py`, també amb `--realista` i `--un-fitxer`) en una carpeta temporal i mesura obrir, escriure, comptar i desar. Cal passar-lo abans i després de tocar l'editor, el ressaltat, el recompte o el que passa mentre s'escriu (desat, recuperació).
- Per provar-lo amb Fàbula, cal generar-ne una còpia fora del repositori (`python3 proves/eines/genera_fabula_lorem.py <carpeta>`): Fàbula hi escriu (diari, instantànies) i les proves depenen dels bytes exactes.
- Empaquetament: `02 - Empaquetament.md` i `empaquetament/`. Tot paquet s'ha de comprovar amb `--prova-arrencada`.
- Temes: `noto/ui/temes.py`, una taula de colors per rol de la paleta. Els colors de la interfície i de l'editor s'han de treure de la paleta, no escriure'ls al codi, perquè segueixin el tema.
- Preferències: `noto/ui/preferencies.py`. Una preferència nova és un camp del model (amb la seva clau INI i, si és numèrica, els límits) i un control al diàleg; `FinestraPrincipal.aplica_preferencies` la porta a l'editor. Una acció nova es crea amb `accio(id, …)` a `FinestraPrincipal._accions`: l'identificador és la clau de la seva drecera a `[dreceres]` i no s'ha de canviar; la paleta i la pestanya Dreceres la troben sola.
- Grups i plantilles: l'ordre dels grups és `ORDRE_GRUPS` (`noto/nucli/projecte.py`) i a la interfície el nom va amb majúscula (`nom_visible`, `noto/ui/arbre.py`), sense canviar la carpeta. Les plantilles de fàbrica són a `noto/dades/plantilles/`; la del projecte (`plantilles/`) mana.
- Barra d'eines: `BARRA_PER_DEFECTE` i `CONSELLS_BARRA` a `noto/ui/finestra.py` (identificadors d'acció); es pot canviar a `[barra]` de `noto.ini`. Cada botó necessita una icona `noto/dades/icones/<identificador>.svg` amb traç `currentColor` (`noto/ui/icones.py` la pinta amb el color del tema).
- Fitxer → *Tanca el projecte* i *Desa el projecte com…*: `FinestraPrincipal.tanca_projecte` (ha de deixar la finestra com si no s'hagués obert cap projecte: si s'hi afegeix estat lligat al projecte, s'ha de netejar aquí) i `desa_projecte_com`, que fa servir `gestio.copia_projecte` (`01 - Format.md`, §11).
- Posició del cursor i darrer document de cada projecte: `noto/ui/posicions.py` (`posicions.json` a la carpeta de dades, no dins del projecte). Es recorda a `deixa_document` i a `closeEvent`, i es restaura a `obre_element`.
- Plegar: `FinestraPrincipal.plega_tot` (outliner o arbre) i la capçalera YAML plegada a l'editor (`Editor.posa_plega_capcalera`, preferència `plega_capcalera`): els blocs s'amaguen amb `setVisible`, i `MaquetacioProsa` no ha de donar alçada a un bloc amagat.
- Colors propis de l'editor per a un tema (quan les barreges de la paleta no es llegeixen): `temes.EDITOR`. `temes.EstilTema` (Fusion) pinta les fletxes dels arbres amb el color del text de la vista.

## Windows

Noto ha de funcionar igual a Linux i a Windows (proves i paquet verificats a Windows 11 el 2026-11-23). Per no trencar Windows des de Linux:

- Tota lectura i escriptura de text porta `encoding="utf-8"`; les escriptures, també `newline=` (a Windows, `\n` es tornaria `\r\n`). També a les proves.
- Moure o reemplaçar fitxers de l'usuari passa per `fitxer.reintenta` (un antivirus o un indexador els pot tenir oberts un moment) i el desat, per `fitxer.desa`.
- Carpetes de l'usuari amb `noto/ui/config.py` (`QStandardPaths`, o `NOTO_CARPETA_CONFIG` i `NOTO_CARPETA_DADES` per apartar-les a les proves). Mai `~/.config` ni les variables `XDG_*`, que Qt no mira a Windows.
- Res que només sigui POSIX (permisos, `umask`, enllaços simbòlics, obrir carpetes) sense la branca de Windows; les proves que en depenen se salten amb un motiu.
- Cap diàleg modal es crida directament des d'una acció: passa per un mètode `demana_…` o `pregunta_…` que les proves puguin substituir. Si a les proves s'obre un diàleg no previst, `BaseFinestra` (`proves/test_ui.py`) el tanca i la prova falla dient quin era.
- Per provar-ho a la màquina virtual Windows: `empaquetament/windows/vm/` (`02 - Empaquetament.md`, *Provar a Windows*).
