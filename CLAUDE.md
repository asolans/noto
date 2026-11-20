Projecte **Noto**: aplicació d'escriptori en Python (GNOME, KDE i Windows) per escriure, organitzar llibres i fer recerca, en una sola aplicació.

- Els principis i les decisions de partida són a `00 - Principis.md`. Qualsevol decisió que hi vagi en contra s'ha de discutir i, si s'accepta, anotar-hi.
- Projecte independent: no depèn de cap altre repositori ni en comparteix codi. Només n'adopta formats de fitxer (projectes Fàbula, vaults d'Obsidian), descrits a l'annex dels principis.
- Documents numerats (`00 - …`, `01 - …`) en català, com a la resta de l'espai de treball.

## Estructura i ordres

- `noto/nucli/`: model, format i fitxers, sense interfície. `noto/cli.py`: línia d'ordres.
- `01 - Format.md`: les regles concretes del format. Les marcades **(provisional)** s'han de contrastar amb Fàbula real.
- `proves/dades/fabula-lorem/`: projecte de prova, generat per `proves/eines/genera_fabula_lorem.py`. Els seus bytes són part de les proves (`.gitattributes` hi desactiva la conversió de salts de línia): si es canvia, es regenera amb l'script.
- Proves: `python3 -m unittest discover -s proves -t .`
- Ordres: `python3 -m noto resum -e <carpeta>` i `python3 -m noto comprova <carpeta>`.
- Per provar-lo amb Fàbula, cal generar-ne una còpia fora del repositori (`python3 proves/eines/genera_fabula_lorem.py <carpeta>`): Fàbula hi escriu (diari, instantànies) i les proves depenen dels bytes exactes.
