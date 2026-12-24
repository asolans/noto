"""Mesura el rendiment de Noto amb el llibre gran (P8, P13).

Genera el llibre (variant realista) en una carpeta temporal, l'obre amb la
finestra real sense pantalla (`offscreen`) i mesura el que nota qui escriu:
obrir el projecte, obrir un capítol, escriure, el recompte i el desat.

No és una prova automàtica: els temps depenen de la màquina. Serveix per
trobar colls d'ampolla i per comparar abans i després d'un canvi.

Ús:  .venv/bin/python proves/eines/mesura_rendiment.py [paraules]
"""

from __future__ import annotations

import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_config = tempfile.TemporaryDirectory()
os.environ["NOTO_CARPETA_CONFIG"] = os.path.join(_config.name, "config")  # no toca la de l'usuari
os.environ["NOTO_CARPETA_DADES"] = os.path.join(_config.name, "dades")  # ni la seva recuperació

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QTextCursor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from noto.nucli import temes_propis  # noqa: E402
from noto.nucli.projecte import Projecte  # noqa: E402
from noto.ui import temes  # noqa: E402
from noto.ui.finestra import FinestraPrincipal  # noqa: E402
from proves.eines.genera_llibre_gran import genera  # noqa: E402


def cronometra(f):
    inici = time.perf_counter()
    resultat = f()
    return time.perf_counter() - inici, resultat


def ms(segons: float) -> str:
    return f"{segons * 1000:8.1f} ms"


def escriu(app, finestra, text: str) -> list[float]:
    """Escriu caràcter a caràcter i torna el temps de cadascun (tecla + pintat)."""
    temps = []
    for c in text:
        inici = time.perf_counter()
        QTest.keyClicks(finestra.editor, c)
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    return temps


def resum_tecles(nom: str, temps: list[float]) -> None:
    temps = sorted(temps)
    p95 = temps[int(len(temps) * 0.95) - 1]
    print(f"  {nom:<38} mitjana {ms(statistics.mean(temps))}  p95 {ms(p95)}  màx {ms(temps[-1])}")


def mesura_capitol(app, finestra, capitol, etiqueta: str) -> None:
    mida = len(capitol.document.text())
    print(f"\n{etiqueta}: {capitol.relatiu}, {capitol.paraules} paraules, {mida / 1e6:.2f} MB")
    t, _ = cronometra(lambda: (finestra.obre_element(capitol), app.processEvents()))
    print(f"  {'obrir (text, ressaltat, recompte)':<38} {ms(t)}")

    editor = finestra.editor
    cursor = editor.textCursor()
    cursor.setPosition(editor.document().characterCount() // 2)
    cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
    editor.setTextCursor(cursor)
    app.processEvents()

    frase = " una frase nova amb «cometes» i... punts"
    resum_tecles("escriure al mig", escriu(app, finestra, frase))

    finestra.editor.posa_enfocament(True)
    resum_tecles("escriure al mig, amb enfocament", escriu(app, finestra, frase))
    finestra.editor.posa_enfocament(False)

    finestra.editor.posa_maquina_escriure(True)
    resum_tecles("escriure al mig, màquina d'escriure", escriu(app, finestra, frase))
    finestra.editor.posa_maquina_escriure(False)

    finestra.editor.posa_numeros_linia(True)
    resum_tecles("escriure al mig, números de línia", escriu(app, finestra, frase))
    finestra.editor.posa_numeros_linia(False)

    # El fons gràfic del tema (§33): escriure i desplaçar-se, amb el fons i sense.
    grafic = temes_propis.FonsGrafic(temes_propis.Quadricula("#2b3e62"), temes_propis.Resplendor("#5ec4d6"))
    abans, barra = temes.fons_grafic, editor.verticalScrollBar()
    lloc = barra.value()
    for etiqueta_, valor in (("sense fons gràfic", abans()), ("amb fons gràfic", grafic)):
        temes.fons_grafic = lambda valor=valor: valor
        editor.colors_canviats()
        app.processEvents()
        resum_tecles(f"escriure, {etiqueta_}", escriu(app, finestra, frase))
        barra.setValue(0)
        app.processEvents()
        resum_tecles(f"desplaçar-se, {etiqueta_}", [
            cronometra(lambda i=i: (barra.setValue(i), app.processEvents()))[0] for i in range(1, 100)])
        barra.setValue(lloc)
    temes.fons_grafic = abans
    editor.colors_canviats()

    # Els `#` dels títols amagats fora de la línia del cursor: activar-ho (es torna a ressaltar
    # tot), baixar línia a línia (passant per títols) i escriure.
    t, _ = cronometra(lambda: (editor.posa_amaga_titols(True), app.processEvents()))
    print(f"  {'amagar els # dels títols':<38} {ms(t)}")
    doc = editor.document()
    titol = next((b for b in (doc.findBlockByNumber(i) for i in range(doc.blockCount()))
                  if b.text().startswith("#")), doc.firstBlock())
    cursor = editor.textCursor()
    cursor.setPosition(titol.position())
    editor.setTextCursor(cursor)
    app.processEvents()
    temps = []
    for _ in range(60):
        inici = time.perf_counter()
        QTest.keyClick(editor, Qt.Key.Key_Down)
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    resum_tecles("baixar una línia, títols amagats", temps)
    cursor.setPosition(doc.characterCount() // 2)
    cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
    editor.setTextCursor(cursor)
    resum_tecles("escriure al mig, títols amagats", escriu(app, finestra, frase))
    editor.posa_amaga_titols(False)

    # Els signes de format (`**`, `*`, `==`) amagats fora de la línia del cursor: el mateix.
    editor.posa_amaga_format(False)
    app.processEvents()
    t, _ = cronometra(lambda: (editor.posa_amaga_format(True), app.processEvents()))
    print(f"  {'amagar els signes de format':<38} {ms(t)}")
    cursor.setPosition(titol.position())
    editor.setTextCursor(cursor)
    app.processEvents()
    temps = []
    for _ in range(60):
        inici = time.perf_counter()
        QTest.keyClick(editor, Qt.Key.Key_Down)
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    resum_tecles("baixar una línia, format amagat", temps)

    t, _ = cronometra(finestra._recompta)
    print(f"  {'recompte (en aturar-se)':<38} {ms(t)}")
    t, _ = cronometra(finestra.guarda_recuperacio)
    print(f"  {'còpia de recuperació (cada 5 s)':<38} {ms(t)}")
    t, _ = cronometra(lambda: finestra.desa(autodesat=True))
    print(f"  {'desat automàtic':<38} {ms(t)}")

    barra = editor.verticalScrollBar()
    t, _ = cronometra(lambda: (barra.setValue(barra.maximum()), app.processEvents()))
    print(f"  {'anar al final':<38} {ms(t)}")
    t, _ = cronometra(lambda: (barra.setValue(0), app.processEvents()))
    print(f"  {'tornar al principi':<38} {ms(t)}")

    # Cerca: escriure a la barra, anar a la següent, escriure amb la barra oberta.
    cerca = finestra.barra_cerca
    cerca.mostra()
    temps = []
    for i in range(1, len("casa") + 1):
        inici = time.perf_counter()
        cerca.cerca.setText("casa"[:i])
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    resum_tecles(f"cercar «casa» ({len(cerca.rangs)})", temps)
    temps = []
    for _ in range(20):
        inici = time.perf_counter()
        cerca.seguent()
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    resum_tecles("cerca la següent", temps)
    cursor = editor.textCursor()
    cursor.clearSelection()
    editor.setTextCursor(cursor)
    resum_tecles("escriure amb la barra oberta", escriu(app, finestra, frase))
    t, _ = cronometra(lambda: (cerca.refes(salta=False), app.processEvents()))
    print(f"  {'tornar a cercar (en aturar-se)':<38} {ms(t)}")
    cerca.substitucio.setText("CASA")
    n = len(cerca.rangs)
    t, _ = cronometra(lambda: (cerca.substitueix_tot(), app.processEvents()))
    print(f"  {f'substituir-les totes ({n})':<38} {ms(t)}")
    t, _ = cronometra(lambda: (editor.undo(), app.processEvents()))
    print(f"  {'desfer la substitució':<38} {ms(t)}")
    cerca.amaga()
    finestra.desa(autodesat=True)


def genera_vault(carpeta: Path, notes: int) -> None:
    """Un vault de `notes` notes d'unes 300 paraules, en 30 carpetes, amb enllaços entre elles
    i al projecte, i noms dels personatges."""
    import random

    from proves.eines.genera_llibre_gran import PERSONATGES

    r = random.Random(7)
    mots = "casa mar camí llibre carta guerra poble font aigua terra nit dia veu mà porta".split()
    for i in range(notes):
        cami = carpeta / f"Carpeta {i % 30}" / f"Nota {i}.md"
        cami.parent.mkdir(parents=True, exist_ok=True)
        cos = []
        for _ in range(300):
            x = r.random()
            cos.append(f"[[Nota {r.randrange(notes)}]]" if x < 0.02 else
                       f"[[{r.choice(PERSONATGES)}]]" if x < 0.025 else
                       r.choice(PERSONATGES) if x < 0.035 else r.choice(mots))
        cami.write_text(f"---\ntags: [prova]\n---\n# Nota {i}\n\n" + " ".join(cos) + "\n",
                        encoding="utf-8", newline="\n")


def mesura_mencions(app, finestra, vault: Path) -> None:
    """Mencions d'un document (§28): el primer cop (es prepara tot), un altre document (ja és
    preparat), mentre s'escriu (només l'obert) i tornant a mirar el vault."""
    print(f"\nMencions, amb el vault ({sum(1 for _ in vault.rglob('*.md'))} notes)")
    finestra.demana_vault = lambda: vault
    finestra.tria_vault()
    fitxes = finestra.projecte.fitxes
    t, _ = cronometra(lambda: (finestra.mostra_mencions(fitxes[0]), app.processEvents()))
    print(f"  {'el primer cop (espera la preparació)':<38} {ms(t)}")
    inici = time.perf_counter()
    while finestra.mencions.esperant is not None:
        app.processEvents()
    r = finestra.mencions.resultat
    print(f"  {'fins que es mostren':<38} {ms(time.perf_counter() - inici)}  ({r.total_enllacos} enllaços, "
          f"{r.total_sense_enllac} sense)")
    t, _ = cronometra(lambda: (finestra.mostra_mencions(fitxes[1]), app.processEvents()))
    print(f"  {'un altre document':<38} {ms(t)}")
    nota = vault / "Carpeta 3" / "Nota 3.md"
    t, _ = cronometra(lambda: (finestra.mostra_mencions(nota), app.processEvents()))
    r = finestra.mencions.resultat
    print(f"  {'una nota del vault':<38} {ms(t)}  ({r.total_enllacos} enllaços, {r.total_sense_enllac} sense)")
    # Seguir el document obert (sense tornar a mirar el vault): un capítol i una altra fitxa.
    for nom, element in (("seguir un capítol obert", finestra.projecte.capitols[2]),
                         ("seguir una fitxa oberta", fitxes[2])):
        finestra.obre_element(element)
        finestra._t_mencions.stop()
        t, _ = cronometra(lambda: (finestra._segueix_document(), app.processEvents()))
        print(f"  {nom:<38} {ms(t)}")
    finestra.obre_element(finestra.projecte.capitols[0])
    finestra.mostra_mencions(fitxes[0])
    escriu(app, finestra, " i ara")
    t, _ = cronometra(lambda: (finestra.mencions.refes(), app.processEvents()))
    print(f"  {'en aturar-se (només l’obert)':<38} {ms(t)}")
    t, _ = cronometra(lambda: (finestra.mencions.refes(rellegeix=True), app.processEvents()))
    print(f"  {'tornant a mirar el vault':<38} {ms(t)}")
    finestra.tanca_cerca_projecte()
    finestra.desa(autodesat=True)


def mesura_preparacio(app, finestra) -> None:
    """La preparació en segon pla (§32): quant dura i com responen les tecles mentrestant; després,
    les mencions i les etiquetes ja la troben feta."""
    print("\nPreparació en segon pla")
    finestra.obre_element(finestra.projecte.capitols[0])
    finestra._comenca_preparacio()
    inici, tecles = time.perf_counter(), []
    while not finestra.preparacio_acabada():
        tecles += escriu(app, finestra, "a")
    print(f"  {'preparar el projecte i el vault':<38} {ms(time.perf_counter() - inici)}")
    if tecles:
        resum_tecles("escriure mentrestant", tecles)
    t, _ = cronometra(lambda: (finestra.mostra_mencions(finestra.projecte.fitxes[3]), app.processEvents()))
    print(f"  {'mencions, ja preparat':<38} {ms(t)}")
    t, _ = cronometra(lambda: (finestra.mostra_etiquetes(), app.processEvents()))
    print(f"  {'etiquetes, ja preparat':<38} {ms(t)}")
    finestra.editor.undo()
    finestra.desa(autodesat=True)


PARAGRAF_ENLLACOS = (
    'En 1433, el [Duque de Borgoña](https://es.wikipedia.org/wiki/Felipe_el_Bueno "Felipe el Bueno") '
    'había asumido el control de los [Países Bajos Borgoñones](https://es.wikipedia.org/wiki/'
    'Pa%C3%ADses_Bajos_Borgo%C3%B1ones "Países Bajos Borgoñones"). Bajo el control de [Carlos V]'
    '(https://es.wikipedia.org/wiki/Carlos_I_de_Espa%C3%B1a "Carlos I de España") y [Felipe II]'
    '(https://es.wikipedia.org/wiki/Felipe_II "Felipe II"), el territorio pasó al [Imperio de España]'
    '(https://es.wikipedia.org/wiki/Imperio_espa%C3%B1ol "Imperio español"). El contraataque fue dirigido '
    'por el [Duque de Alba](https://es.wikipedia.org/wiki/Fernando_%C3%81lvarez_de_Toledo_y_Pimentel '
    '"Fernando Álvarez de Toledo y Pimentel") y por [Alejandro Farnesio](https://es.wikipedia.org/wiki/'
    'Alejandro_Farnesio_\\(1635-1689\\) "Alejandro Farnesio (1635-1689)").'
)


def mesura_enllacos(app, finestra, paragrafs: int = 2000) -> None:
    """Els enllaços plegats amb la capçalera (§4 ter): un text com els de la Viquipèdia, amb
    set enllaços per paràgraf, sense plegar i plegat (obrir, plegar, moure's i escriure)."""
    editor = finestra.editor
    text = "\n\n".join([PARAGRAF_ENLLACOS] * paragrafs)
    print(f"\nEnllaços plegats: {paragrafs} paràgrafs, {7 * paragrafs} enllaços, {len(text) / 1e6:.2f} MB")
    for plegat in (False, True):
        editor.posa_plega_capcalera(plegat)
        t, _ = cronometra(lambda: (editor.posa_text(text), app.processEvents()))
        print(f"  {'posar el text, ' + ('plegat' if plegat else 'sense plegar'):<38} {ms(t)}")
    editor.posa_plega_capcalera(False)
    app.processEvents()
    t, _ = cronometra(lambda: (editor.posa_plega_capcalera(True), app.processEvents()))
    print(f"  {'plegar els enllaços':<38} {ms(t)}")
    cursor = editor.textCursor()
    cursor.setPosition(editor.document().findBlockByNumber(paragrafs).position())
    editor.setTextCursor(cursor)
    app.processEvents()
    temps = []
    for _ in range(150):  # entra i surt dels enllaços
        inici = time.perf_counter()
        QTest.keyClick(editor, Qt.Key.Key_Right)
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    resum_tecles("dreta, entrant i sortint d'enllaços", temps)
    resum_tecles("escriure dins d'un enllaç", escriu(app, finestra, " una frase"))
    cursor = editor.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
    editor.setTextCursor(cursor)
    resum_tecles("escriure en un paràgraf amb enllaços", escriu(app, finestra, " una frase nova"))
    temps = []
    for _ in range(60):
        inici = time.perf_counter()
        QTest.keyClick(editor, Qt.Key.Key_Down)
        app.processEvents()
        temps.append(time.perf_counter() - inici)
    resum_tecles("baixar una línia, enllaços plegats", temps)
    editor.posa_plega_capcalera(False)
    editor.document().setModified(False)


def main() -> None:
    paraules = int(sys.argv[1]) if len(sys.argv) > 1 else 160_000
    app = QApplication.instance() or QApplication([])
    QMessageBox.warning = staticmethod(lambda *a, **k: print("  avís:", a[1]))
    with tempfile.TemporaryDirectory() as tmp:
        capitols = Path(tmp) / "capitols"
        un_fitxer = Path(tmp) / "un-fitxer"
        n = genera(capitols, paraules, realista=True)
        genera(un_fitxer, paraules, realista=True, un_fitxer=True)
        print(f"Llibre de {n} paraules ({tmp})")

        t, p = cronometra(lambda: Projecte.obre(capitols))
        print(f"\nNucli: obrir el projecte {ms(t)}")
        t, _ = cronometra(lambda: p.paraules)
        print(f"Nucli: recompte del llibre {ms(t)}")

        finestra = FinestraPrincipal()
        finestra.resize(1200, 800)
        finestra.show()
        app.processEvents()
        t, _ = cronometra(lambda: (finestra.obre_projecte(capitols), app.processEvents()))
        print(f"Interfície: obrir el projecte (i el primer capítol) {ms(t)}")

        llarg = max(finestra.projecte.capitols, key=lambda c: len(c.document.text()))
        mesura_capitol(app, finestra, finestra.projecte.capitols[0], "Capítol normal")
        mesura_capitol(app, finestra, llarg, "Capítol llarg")
        vault = Path(tmp) / "vault"
        genera_vault(vault, int(os.environ.get("NOTO_NOTES_VAULT", "3000")))
        mesura_mencions(app, finestra, vault)
        mesura_preparacio(app, finestra)
        mesura_enllacos(app, finestra)

        t, _ = cronometra(lambda: (finestra.obre_projecte(un_fitxer), app.processEvents()))
        print(f"\nInterfície: obrir el llibre d'un sol fitxer {ms(t)}")
        mesura_capitol(app, finestra, finestra.projecte.capitols[0], "Tot el llibre en un fitxer")

        finestra.editor.document().setModified(False)
        finestra.close()


if __name__ == "__main__":
    main()
