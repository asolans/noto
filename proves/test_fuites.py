"""Res del que s'obre i es tanca no pot quedar viu a la finestra (`01 - Format.md`, §32 bis).

Es compten els objectes de Qt que pengen de la finestra, i no els MB, que depenen de la màquina. Les
altres proves no ho veurien: cadascuna té una finestra nova i l'elimina en acabar."""

import gc
import re
import unittest
import weakref
from collections import Counter
from pathlib import Path

try:
    from PySide6.QtCore import QEvent, QObject, QPoint, QTimer
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtWidgets import QApplication, QMenu

    from noto.ui import icones, temes
except ImportError:  # pragma: no cover
    QApplication = None

from . import test_ui

UI = Path(__file__).resolve().parents[1] / "noto" / "ui"
COPS = 3


class ExecNomesAmbLAjudant(unittest.TestCase):
    # Fitxer: quants `.exec(` propis hi pot haver, i per què.
    PERMESOS = {
        "un_cop.py": 1,  # l'ajudant (i la seva explicació)
        "aplicacio.py": 1,  # el bucle de l'aplicació
        "pi.py": 1,  # un QEventLoop; el seu diàleg s'elimina a continuació
        "desades.py": 1,  # el mateix diàleg es pot tornar a obrir; s'elimina en acabar
        "finestra.py": 1,  # el menú de l'historial, que és del botó i sempre el mateix
    }

    def test_cap_dialeg_ni_menu_sense_eliminar(self):
        """Un diàleg o un menú nou s'ha d'obrir amb `un_cop.executa`, que l'elimina."""
        trobats = {}
        for cami in sorted(UI.glob("*.py")):
            codi = re.sub(r'"""[\s\S]*?"""', "", cami.read_text(encoding="utf-8"))
            if n := len(re.findall(r"\.exec\(", codi)):
                trobats[cami.name] = n
        self.assertEqual(trobats, self.PERMESOS)

    def test_cap_fila_treta_sense_eliminar(self):
        """`takeChildren` i `takeChild` no eliminen les files amb PySide: `esquema.buida_item`."""
        trobats = [cami.name for cami in sorted(UI.glob("*.py"))
                   if re.search(r"\.take(Children|Child|TopLevelItem)\(", cami.read_text(encoding="utf-8"))]
        self.assertEqual(trobats, [])


@unittest.skipIf(QApplication is None or test_ui.FinestraPrincipal is None, "PySide6 no hi és")
class Fuites(getattr(test_ui, "BaseFinestra", unittest.TestCase)):
    def buida(self):
        for _ in range(3):
            QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QApplication.processEvents()

    def vius(self) -> Counter:
        self.buida()
        return Counter(type(o).__name__ for o in self.f.findChildren(QObject))

    def comprova(self, nom: str, fes, n_dialegs: int = 0):
        """Repetir `fes` no hi deixa res. `n_dialegs`, quants n'ha d'obrir cada cop: si no n'obrís
        cap, la prova no provaria res."""
        with self.subTest(nom):
            fes()  # el primer cop es pot crear el que després es torna a fer servir
            abans = self.vius()
            del self.dialegs_inesperats[:]
            for _ in range(COPS):
                fes()
                self.buida()
            self.assertEqual(len(self.dialegs_inesperats), n_dialegs * COPS, self.dialegs_inesperats)
            del self.dialegs_inesperats[:]
            self.assertEqual(dict(self.vius() - abans), {})

    def test_dialegs(self):
        f = self.f
        f.obre_element(f.projecte.capitols[0])
        f.desa_instantania()
        for nom, fes in (
                ("preferències", f._dialeg_preferencies),
                ("compila", f.compila),
                ("exporta el document", f.exporta_document),
                ("exporta el resum", f.exporta_resum),
                ("dades del projecte", f.dades_projecte),
                ("instantànies", f.mostra_versions),
                ("temes", f.edita_temes),
                ("idea", f.nova_idea),
                ("projecte nou", f.nou_projecte),
                ("desa el projecte com", f.desa_projecte_com),
                ("vault nou", f.nou_vault),
                ("peça del pla", lambda: f.demana_peca("Capítol nou")),
                ("correu", lambda: f.demana_correu(f.prefs.compte_correu(), False)),
                ("canvis sense desar", f.pregunta_canvis),
                ("conflicte", f.pregunta_conflicte)):
            self.comprova(nom, fes, 1)

    def test_projecte(self):
        """En tornar a obrir un projecte, els camps es refan sencers (també els completadors)."""
        self.f.show()
        self.comprova("obre un projecte", lambda: self.f.obre_projecte(self.projecte))
        self.comprova("tanca'l i obre'l", lambda: (self.f.tanca_projecte(), self.f.obre_projecte(self.projecte)))

    def test_files_de_l_arbre(self):
        """Les files no són `QObject`: les que es treuen s'han d'eliminar igualment."""
        f = self.f
        vault = self.tmp / "vault"
        vault.mkdir()
        for nom in ("A.md", "B.md"):
            (vault / nom).write_text("# Nota\n", encoding="utf-8", newline="\n")
        f.demana_vault = lambda: vault
        f.tria_vault()
        capitol = next(c for c in f.projecte.capitols if len(c.escenes) > 1)
        f.obre_element(capitol)
        f._mostra_grup_vault()
        carpeta = f._item_del_vault(vault)

        def treu_una_nota():
            (vault / "B.md").unlink()
            self.assertTrue(f.actualitza_arbre_vault())

        for nom, item, fes in (("recompte", f._items[id(capitol)], f._recompta),
                               ("una nota que ja no hi és", carpeta, treu_una_nota),
                               ("carpeta del vault", carpeta, lambda: f._reomple_carpeta_vault(vault))):
            with self.subTest(nom):
                self.assertGreater(item.childCount(), 0)
                darrera = weakref.ref(item.child(item.childCount() - 1))
                fes()
                self.buida()
                gc.collect()
                self.assertIsNone(darrera())

    def test_una_fila_eliminada_mentre_es_fa_servir(self):
        """Obrir un capítol n'elimina les files de les escenes, també la que s'ha clicat."""
        f = self.f
        f.show()
        capitols = [c for c in f.projecte.capitols if len(c.escenes) > 1]
        for activat in (False, True):
            f.obre_element(f.projecte.capitols[0])
            f._item_activat(f._items[id(capitols[0])].child(1), activat)
            self.assertIs(f.element, capitols[0])
            self.assertEqual(f.escena_del_cursor(), 1)
        # Arrossegant, l'arbre es pot refer: ni el destí marcat ni la fila per obrir no hi són.
        arbre = f.arbre
        arbre.desti_marcat = arbre.per_obrir = f._items[id(capitols[0])].child(0)
        f._recompta()
        self.assertIsNone(arbre.rectangle_desti())
        arbre._obre_en_arrossegar()

    def test_fletxes_i_icones_del_tema(self):
        """El que es pinta es guarda per color: ni cada repintat ni cada tema no hi han d'afegir res."""
        self.addCleanup(temes.aplica, temes.actual())
        temes.aplica("fosc")
        estil = temes._Estat.estil_tema
        arbre = self.f.arbre
        paleta = arbre.palette()
        self.assertEqual(estil._paleta_fletxes(paleta).cacheKey(), estil._paleta_fletxes(paleta).cacheKey())
        self.f.show()
        for _ in range(COPS):
            arbre.viewport().repaint()
        paletes = len(estil._paletes)
        for _ in range(COPS):
            arbre.viewport().repaint()
        self.assertEqual(len(estil._paletes), paletes)
        self.assertGreater(paletes, 0)
        for tema in ("clar", "fosc"):
            temes.aplica(tema)
            self.buida()
            quantes = icones._pinta.cache_info().currsize
        temes.aplica("clar")
        self.buida()
        temes.aplica("fosc")
        self.buida()
        self.assertLessEqual(icones._pinta.cache_info().currsize, quantes)

    def test_dialegs_no_modals(self):
        f = self.f
        for nom, obre in (("paleta d'ordres", f.mostra_paleta),
                          ("ves a un document", lambda: f.mostra_paleta(documents=True)),
                          ("ajuda", f.mostra_ajuda), ("quant a", f.mostra_quant_a),
                          ("projectes", f.mostra_projectes),
                          ("estadístiques", f.mostra_estadistiques)):
            self.comprova(nom, lambda: obre().close())
        self.comprova("taula de resultats", lambda: (f.mostra_taula(True), f.mostra_taula(False)))
        self.comprova("paleta, triant-hi", lambda: f.mostra_paleta(documents=True).executa())

    def test_menus(self):
        f = self.f
        vault = self.tmp / "vault"
        (vault / "Plantilles" / "Llocs").mkdir(parents=True)
        (vault / "Plantilles" / "Llocs" / "Ciutat.md").write_text("# {{title}}\n", encoding="utf-8", newline="\n")
        (vault / "Nota.md").write_text("# Nota\n", encoding="utf-8", newline="\n")
        f.demana_vault = lambda: vault
        f.tria_vault()
        f.posa_carpeta_plantilles(vault / "Plantilles")
        f.obre_element(f.projecte.capitols[0])
        p = QPoint(5, 5)

        def boto_dret(giny):
            giny.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, p, p))

        def selecciona_i_menu():
            f.editor.selectAll()  # amb «Cerca a Internet»
            boto_dret(f.editor)

        oberts = []

        def tanca():
            """El menú s'obre de debò (PySide no deixa substituir `QMenu.exec`) i es tanca sol."""
            menu = QApplication.activePopupWidget()
            if menu is not None:
                oberts.append(type(menu).__name__)
                menu.close()

        for nom, obre in (
                ("arbre", lambda: f._menu_arbre(p)),
                ("editor", lambda: boto_dret(f.editor)),
                ("editor, amb selecció", selecciona_i_menu),
                ("barra d'eines", lambda: f._menu_barra(p)),
                ("lectura", lambda: boto_dret(f.consulta.lectura)),
                ("visor", lambda: f.consulta.visor.menu(p)),
                ("outliner", lambda: f.outliner.menu_demanat.emit(p))):
            if nom == "outliner":
                f.mostra_outliner(True)
            del oberts[:]
            self.comprova(nom, lambda: (QTimer.singleShot(0, tanca), obre()))
            self.assertEqual(len(oberts), COPS + 1, nom)
        f.mostra_outliner(False)
        f.obre_element(f.nota_del_vault(vault / "Nota.md"))
        self.comprova("nota nova", f.boto_nou._omple)
        self.assertTrue(f.boto_nou.menu_nou.findChildren(QMenu))  # els submenús de les plantilles
        self.comprova("aplica una plantilla", f._omple_menu_aplica_plantilla)
        self.assertTrue(f.m_aplica_plantilla.findChildren(QMenu))


if __name__ == "__main__":
    unittest.main()
