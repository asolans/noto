"""Mesura el rendiment de Noto amb una recerca de molts fets (`01 - Format.md`, §32): milers de
notes petites amb la capçalera plena, totes en una carpeta del vault, amb un llibre obert.

`mesura_rendiment.py` mesura l'escriptura i les notes llargues; aquí compta el nombre de fitxers.

Ús:  .venv/bin/python proves/eines/mesura_fets.py [fets]     (5.000 per defecte)
     .venv/bin/python proves/eines/mesura_fets.py --produccio [escala]

Amb `--produccio`, un vault de tots els tipus de nota i de mides diferents (`genera_recerca.py`;
escala 1, unes 5.500 notes) i el que es fa en una sessió amb el llibre gairebé acabat.
"""

from __future__ import annotations

import random
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# El primer: posa Qt sense pantalla i aparta la configuració i les dades de l'usuari.
from proves.eines.mesura_rendiment import escriu, ms  # noqa: E402

from PySide6.QtWidgets import QApplication  # noqa: E402

from noto.nucli import suggeriments as sg, vault as vlt  # noqa: E402
from noto.ui.finestra import ROL_VAULT, FinestraPrincipal  # noqa: E402
from proves.eines.genera_llibre_gran import PERSONATGES, genera  # noqa: E402
from proves.eines.genera_recerca import genera_recerca  # noqa: E402

MOTS = ("carta guerra setge Breda exèrcit paga soldats notícia port vaixell ciutat església pintor "
        "casa gra preu rei governador tropa any").split()


def fet(r: random.Random, i: int) -> tuple[str, str]:
    """El títol i el text d'un fet, com els de la plantilla Fet (`03 - Recerca amb plantilles.md`)."""
    def mots(n: int) -> str:
        return " ".join(r.choice(MOTS) for _ in range(n))

    titol = f"{mots(9)} {i}"
    return titol, f"""---
tipus: fet
data: {r.randint(1567, 1660)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}
data_fi:
calendari: gregorià
certesa: {r.choice(['segura', 'probable', 'dubtosa'])}
abast: {r.choice(['delft', 'holanda', 'analogia'])}
llocs: ["[[Lloc {r.randrange(200)}]]"]
persones: ["[[{r.choice(PERSONATGES)}]]"]
font: "[[Parker 1972]]"
utilitzada: no
creada: 2026-12-22
tags: [tema/{r.choice(['politica', 'guerra', 'art'])}]
---

# {titol}

*{mots(15)}.*

## Font

> {mots(25)}

— [[Parker 1972.pdf#page={r.randint(1, 300)}|Parker 1972]]

## Altres versions

{mots(20)}

## Per al relat

{mots(20)}
"""


def escriu_nota(cami: Path, text: str) -> None:
    cami.write_text(text, encoding="utf-8", newline="\n")


def sessio(app, f, vault: Path, mesura) -> None:
    """El que es fa escrivint: canviar de capítol, el panell que es posa al dia quan s'atura
    d'escriure, i tancar i tornar a obrir-ho tot."""
    print("Escrivint el llibre")
    capitols = f.projecte.capitols
    mesura("canviar de capítol", lambda: f.obre_element(capitols[10]))
    mesura("obrir un tema (nota llarga)",
           lambda: f.obre_element(f.nota_del_vault(vault / "Temes" / "Tema 0.md")))
    f.obre_element(capitols[0])
    f.cerca_projecte.cerca.blockSignals(True)
    f.cerca_projecte.cerca.setText("inventari")
    f.cerca_projecte.cerca.blockSignals(False)
    mesura("cercar al vault, tornant-lo a mirar", f.cerca_projecte.refes, 3)
    assert f.cerca_projecte.resultat.documents
    for nom, mostra, refes in (
            ("mencions", lambda: f.mostra_mencions(f.projecte.fitxes[0]), lambda: f.mencions.refes()),
            ("etiquetes", f.mostra_etiquetes, lambda: f.etiquetes.refes()),
            ("carpetes", lambda: f.mostra_carpetes("data"), lambda: f.carpetes.refes())):
        mostra()
        app.processEvents()
        tecles = escriu(app, f, " i ara una mica mes")
        print(f"  {f'amb {nom}: una tecla (la pitjor)':<38} {ms(max(tecles))}")
        mesura(f"amb {nom}: en aturar-se", refes, 3)
    f.mostra_panell_dret("metadades")
    mesura("desar el capítol", lambda: f.desa(autodesat=True))
    carpeta = f.projecte.arrel
    f.tanca_projecte()
    app.processEvents()
    mesura("tornar a obrir el projecte", lambda: f.obre_projecte(carpeta))
    inici, tecles = time.perf_counter(), []
    f.obre_element(f.projecte.capitols[3])
    while not f.preparacio_acabada():
        tecles += escriu(app, f, "a")
    print(f"  {'preparació, escrivint alhora':<38} {ms(time.perf_counter() - inici)}")
    if tecles:
        tecles.sort()
        print(f"  {'  una tecla mentrestant (mediana)':<38} {ms(tecles[len(tecles) // 2])}")
        print(f"  {'  una tecla mentrestant (la pitjor)':<38} {ms(tecles[-1])}")
    try:
        import resource
        print(f"  memòria màxima: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")
    except ImportError:  # Windows
        pass


def main() -> None:
    produccio = "--produccio" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    escala = float(args[0]) if args and produccio else 1
    n = int(args[0]) if args and not produccio else 5000
    base = Path(tempfile.mkdtemp())
    r = random.Random(3)
    vault, fets, llocs = base / "vault", base / "vault" / "Fets", base / "vault" / "Llocs"
    if produccio:
        quantes = genera_recerca(vault, escala)
        n = quantes["Fets"]
    else:
        fets.mkdir(parents=True)
        llocs.mkdir()
        for i in range(200):
            escriu_nota(llocs / f"Lloc {i}.md", f"---\ntipus: lloc\n---\n# Lloc {i}\n")
        for i in range(n):
            titol, text = fet(r, i)
            escriu_nota(fets / f"{titol}.md", text)
    genera(base / "llibre", 160_000, realista=True)
    app = QApplication.instance() or QApplication([])
    f = FinestraPrincipal()
    f.resize(1200, 800)
    f.show()
    f.obre_projecte(base / "llibre")
    app.processEvents()
    if produccio:
        mides = [c.stat().st_size for c in vault.rglob("*.md")]
        print(f"Vault: {len(mides)} notes ({n} fets), {sum(mides) / 1e6:.1f} MB; llibre: "
              f"{len(f.projecte.capitols)} capítols, {f.projecte.paraules} paraules")
    else:
        print(f"{n} fets, tots a la mateixa carpeta")

    def mesura(nom: str, accio, vegades: int = 1) -> None:
        temps = []
        for _ in range(vegades):
            inici = time.perf_counter()
            accio()
            app.processEvents()
            temps.append(time.perf_counter() - inici)
        print(f"  {nom:<38} {ms(statistics.median(temps))}", flush=True)

    def prepara() -> None:
        while not f.preparacio_acabada():
            app.processEvents()

    f.demana_vault = lambda: vault
    f.tria_vault()
    mesura("preparació en segon pla", prepara)

    f._item_del_vault(llocs)  # desplega l'arrel del vault
    item = f._item_del_vault(fets)
    mesura("desplegar la carpeta a l'arbre", lambda: item.setExpanded(True))
    nous = iter(range(n, n + 10))

    def fet_nou() -> None:
        titol, text = fet(r, next(nous))
        escriu_nota(fets / f"{titol}.md", text)
        f.actualitza_arbre_vault()

    mesura("un fet nou: l'arbre al dia", fet_nou, 3)
    f._t_vault.stop()
    nota = next(e.data(0, ROL_VAULT).cami for e in (item.child(i) for i in range(item.childCount()))
                if e.data(0, ROL_VAULT).tipus == vlt.NOTA)
    mesura("obrir un fet", lambda: f.obre_element(f.nota_del_vault(nota)))

    cerca = f.cerca_projecte
    cerca.ambit.setCurrentIndex(cerca.ambit.findData("vault"))

    def cerca_de(consulta: str):
        def accio() -> None:
            cerca.cerca.blockSignals(True)
            cerca.cerca.setText(consulta)
            cerca.cerca.blockSignals(False)
            cerca._refes(escrivint=True)
        return accio

    mesura("cercar una paraula rara", cerca_de("Lloc 77"), 3)
    mesura("cercar una paraula molt freqüent", cerca_de("setge"), 3)
    mesura("una consulta de camps", cerca_de("tipus:fet AND abast=delft AND data>1640"), 3)
    cerca_de("")()
    mesura("mencions d'un lloc", lambda: f.mostra_mencions(llocs / "Lloc 7.md"))
    if produccio:
        r_m = None
        for nom, cami in (("del lloc més citat", llocs / "Lloc 0.md"),
                          ("de la persona més citada", vault / "Persones" / "Persona 0.md"),
                          ("de la font més citada", vault / "Fonts" / "Fitxes" / "Autor 0.md")):
            mesura(f"mencions {nom}", lambda: f.mostra_mencions(cami))
            r_m = f.mencions.resultat
            print(f"      ({r_m.total_enllacos} enllaços, {r_m.total_sense_enllac} sense)")
    mesura("etiquetes", f.mostra_etiquetes)
    mesura("carpetes per data", lambda: f.mostra_carpetes("data"))
    f.taula.consulta.setText("tipus:fet")
    mesura("taula de resultats, obrir-la", f.mostra_taula)
    mesura("taula de resultats, refer-la", f.taula.refes, 3)
    f.mostra_taula(False)

    f.obre_element(f.projecte.capitols[0])
    f.mostra_panell_dret("metadades")

    def suggeriments() -> None:
        candidats, recents = f.suggeriments_enllac()
        sg.filtra(candidats, "setge", recents)

    mesura("suggeriments en escriure [[", suggeriments, 3)
    tecles = escriu(app, f, " una frase sense accents")  # `QTest` no en sap teclejar
    print(f"  {'una tecla a l’editor (la pitjor)':<38} {ms(max(tecles))}")
    if produccio:
        sessio(app, f, vault, mesura)
    f.editor.document().setModified(False)
    f.close()
    shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
