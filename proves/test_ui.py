"""Proves de la interfície sense pantalla (`offscreen`). Se salten sense PySide6."""

import gc
import json
import os
import shutil
import sys
from pathlib import Path
import tempfile
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QEvent, QMimeData, QObject, QPoint, Qt, QTimer, QUrl
    from PySide6.QtGui import QFontMetricsF, QKeySequence, QPalette, QTextCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QApplication, QDialog, QFileDialog, QInputDialog, QMenu, QMessageBox, QToolButton, QWidget,
    )

    from noto.nucli import corrector
    from noto.ui.arbre import ROL_ELEMENT, ROL_ESCENA, nom_visible
    from noto.ui.finestra import VIGILA_VAULT, FinestraPrincipal, submenus
    from noto.nucli.projecte import Capitol
    from noto.ui.metadades import CAPITOL
except ImportError:  # pragma: no cover
    FinestraPrincipal = None
    VIGILA_VAULT = False

from .base import AmbCopia, escriu_epub

# Un tema de l'usuari amb el text dels panells fosc i el de l'editor clar.
COLORS_BLAU = {"fons": "#0000aa", "text": "#c8c8c8", "fons_panells": "#aaaaaa", "text_panells": "#000000",
               "seleccio": "#000000", "text_seleccio": "#ffffff", "enllac": "#55ffff"}


def elimina_finestres() -> None:
    """En acabar cada prova, totes les finestres i els diàlegs (també els que la prova ha obert de
    més): tancar-los no els elimina, i amb una finestra viva per prova la memòria s'esgota."""
    for _ in range(3):  # els temporitzadors de 0 ms (que en poden programar d'altres), abans que
        QApplication.processEvents()  # no hi siguin els ginys
    for w in QApplication.topLevelWidgets():
        # Els que tenen pare cauen amb ell. Les emergents sense pare (la llista d'un completador)
        # són d'un altre objecte, que també les elimina: dues vegades, Qt peta.
        if w.parent() is None and w.windowType() != Qt.WindowType.Popup:
            # Mentre es destrueix, cap senyal (un desplegable amb la llista oberta emetria
            # `activated` cap a un panell ja mig destruït).
            for fill in [w, *w.findChildren(QObject)]:
                fill.blockSignals(True)
            w.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()  # el que encara hi ha pendent no ha d'arribar a la prova següent
    # Els cicles (connexions amb lambdes, referències entre ginys) retenen objectes de Qt grans que
    # el recol·lector no veu: pesen poc a Python i no s'arriben a recollir mai sols.
    gc.collect()


def deixa_anar_les_tecles() -> None:
    """Un Ctrl+clic simulat deixa la tecla premuda, per a Qt, fins al clic o la tecla següents, també
    en una altra prova, i qui mira `keyboardModifiers()` (`VistaLectura._clic`) la hi trobaria."""
    if QApplication.keyboardModifiers() != Qt.KeyboardModifier.NoModifier:
        giny = QWidget()
        QTest.mouseClick(giny, Qt.MouseButton.LeftButton)
        giny.deleteLater()


class ClauerFals:
    """El clauer del sistema (`noto/nucli/clauer.py`), a la memòria."""

    def __init__(self, funciona=True):
        self.funciona, self.desades = funciona, {}

    def desa(self, compte, contrasenya):
        if self.funciona:
            self.desades[compte] = contrasenya
        return self.funciona

    def llegeix(self, compte):
        return self.desades.get(compte)

    def esborra(self, compte):
        self.desades.pop(compte, None)


class BaseFinestra(AmbCopia):
    @classmethod
    def setUpClass(cls):
        cls._config = tempfile.TemporaryDirectory()
        os.environ["NOTO_CARPETA_CONFIG"] = os.path.join(cls._config.name, "config")
        os.environ["NOTO_CARPETA_DADES"] = os.path.join(cls._config.name, "dades")  # la recuperació
        cls.app = QApplication.instance() or QApplication([])

    @classmethod
    def tearDownClass(cls):
        cls._config.cleanup()

    def prepara(self):
        """Per canviar el projecte de prova abans d'obrir la finestra."""

    def setUp(self):
        super().setUp()
        deixa_anar_les_tecles()
        self.prepara()
        self.missatges = []
        self._originals = (QMessageBox.question, QMessageBox.warning)
        QMessageBox.question = staticmethod(
            lambda *a, **k: self.missatges.append(a[1]) or QMessageBox.StandardButton.Yes
        )
        QMessageBox.warning = staticmethod(lambda *a, **k: self.missatges.append(a[1]))
        self._bloqueja_dialegs()
        # En un ordinador lent, els 100 ms d'espera no basten per preparar el vault, i un panell
        # quedaria esperant-lo. Les proves de l'espera la posen a 0.
        from unittest import mock
        espera = mock.patch("noto.ui.finestra.ESPERA_PREPARACIO_MS", 30_000)
        espera.start()
        self.addCleanup(espera.stop)
        # Les neteges van al revés: després de les de la prova (que encara poden fer servir la
        # finestra), s'eliminen les finestres i, al final de tot, es restauren els diàlegs. En
        # eliminar-les encara hi pot saltar un temporitzador que pregunti alguna cosa.
        self.addCleanup(self._restaura_dialegs)
        self.addCleanup(elimina_finestres)
        self.f = FinestraPrincipal()
        # Mai la xarxa de debò: les imatges `![](https://…)` les dona `self.de_la_xarxa`.
        self.de_la_xarxa: dict[str, bytes] = {}
        self.demanades_a_la_xarxa: list[str] = []

        def llegeix(url):
            self.demanades_a_la_xarxa.append(url)
            if url not in self.de_la_xarxa:
                raise OSError("no hi és")
            return self.de_la_xarxa[url]
        self.f.imatges_xarxa.llegeix = llegeix
        # Ni el clauer del sistema ni cap servidor de correu de debò.
        self.f.clauer = ClauerFals()
        self.correus: list = []
        self.f.envia_correu = lambda compte, contrasenya, m: self.correus.append((compte, contrasenya, m))
        # Mai la paperera de debò de l'usuari: sense, va a .trash/ del vault.
        self.f.paperera_del_sistema = lambda cami: False
        self.assertTrue(self.f.obre_projecte(self.projecte))

    def tearDown(self):
        if self.f.a_consulta_lectura.isChecked():  # Veure la posa: no passa a la prova següent
            self.f._posa_mode_lectura(False)
        self.f.editor.document().setModified(False)
        self.f.close()  # pot fer preguntes: els diàlegs es restauren després, a les neteges
        super().tearDown()
        if self.dialegs_inesperats:
            self.fail("S'ha obert un diàleg que la prova no esperava: "
                      + " | ".join(self.dialegs_inesperats))

    def _restaura_dialegs(self):
        QMessageBox.question, QMessageBox.warning = self._originals
        for classe, nom, original in self._dialegs_originals:
            if original is None:
                delattr(classe, nom)  # el feia servir de la classe base
            else:
                setattr(classe, nom, original)

    def _bloqueja_dialegs(self):
        """Sense pantalla, un diàleg modal que la prova no esperava la deixaria
        penjada per sempre: es tanca de seguida i la prova falla dient quin era."""
        self.dialegs_inesperats = []
        inesperats = self.dialegs_inesperats

        def exec_(dialeg, *a, **k):
            text = dialeg.text() if isinstance(dialeg, QMessageBox) else ""
            inesperats.append(f"{dialeg.windowTitle()}: {text}".strip(": "))
            return QDialog.DialogCode.Rejected.value

        def estatic(nom, resposta):
            def f(*a, **k):
                inesperats.append(f"{nom}: " + " · ".join(str(x) for x in a[1:3]))
                return resposta
            return staticmethod(f)

        canvis = [
            (QDialog, "exec", exec_),
            (QMessageBox, "exec", exec_),
            (QMessageBox, "critical", estatic("critical", QMessageBox.StandardButton.Ok)),
            (QMessageBox, "information", estatic("information", QMessageBox.StandardButton.Ok)),
            (QInputDialog, "getText", estatic("getText", ("", False))),
            (QInputDialog, "getItem", estatic("getItem", ("", False))),
            (QFileDialog, "getExistingDirectory", estatic("getExistingDirectory", "")),
            (QFileDialog, "getSaveFileName", estatic("getSaveFileName", ("", ""))),
        ]
        self._dialegs_originals = [(c, n, c.__dict__.get(n)) for c, n, _ in canvis]
        for classe, nom, valor in canvis:
            setattr(classe, nom, valor)

    def capitol(self, nom):
        return next(c for c in self.f.projecte.capitols if c.cami.name == nom)

    def bytes_(self):
        """Els fitxers del projecte, llevat d'on s'és (`.noto/estat.json`, §35), que canvia en navegar."""
        estat = self.projecte / ".noto" / "estat.json"
        return {p: p.read_bytes() for p in self.projecte.rglob("*") if p.is_file() and p != estat}

    def escriu_al_final(self, text):
        cursor = self.f.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.f.editor.setTextCursor(cursor)
        if text.isascii() and text.isprintable():
            QTest.keyClicks(self.f.editor, text)  # com si s'escrivís
        else:
            cursor.insertText(text)  # QTest no sap teclejar salts de línia ni fora de l'ASCII


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class Finestra(BaseFinestra):
    def test_navegar_sense_editar_no_canvia_res(self):
        abans = self.bytes_()
        for e in self.f.projecte.elements():
            self.assertTrue(self.f.obre_element(e))
        self.assertTrue(self.f.desa())
        self.assertEqual(self.bytes_(), abans)

    def test_tancat_crlf_i_espai_no_separable(self):
        c = self.capitol("20-dolor-sit.md")
        self.f.obre_element(c)
        self.assertTrue(self.f.editor.isReadOnly())
        QTest.keyClicks(self.f.editor, "x")
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertFalse(self.f.editor.isReadOnly())
        self.escriu_al_final("amb espai")
        self.assertTrue(self.f.desa())
        dades = c.cami.read_bytes()
        self.assertNotIn(b"\n", dades.replace(b"\r\n", b""))
        self.assertIn("amb espai".encode(), dades)
        self.assertIn(b"id: ee4d2b90\r\n", dades)

    def test_diari(self):
        from datetime import date

        diari = self.projecte / ".fabula" / "diari.csv"
        abans = diari.read_bytes()
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.escriu_al_final(" tres paraules noves")
        self.assertTrue(self.f.desa())
        self.assertTrue(self.f._t_diari.isActive())
        self.assertEqual(diari.read_bytes(), abans)  # encara no: s'espera
        self.f.close()
        avui = date.today().isoformat()
        self.assertEqual(diari.read_bytes(), abans + f"{avui},174,177\n".encode())

    def test_recuperacio_despres_d_una_fallada(self):
        c = self.capitol("10-lorem-ipsum.md")
        disc = c.cami.read_bytes()
        self.f.obre_element(c)
        self.f._t_autodesat.stop()
        self.f._avisat_conflicte = True  # com si el desat automàtic estigués aturat
        self.escriu_al_final(" perdut")
        self.f._t_autodesat.stop()
        self.assertTrue(self.f._t_recuperacio.isActive())
        self.f.guarda_recuperacio()
        pendents = self.f.recuperacio.pendents(self.projecte)
        self.assertEqual([p.relatiu for p in pendents], [c.relatiu])
        # «Fallada»: la finestra desapareix sense tancar-se.
        self.f._tancada = True
        self.f._t_recuperacio.stop()
        self.f = FinestraPrincipal()
        self.f.paperera_del_sistema = lambda cami: False  # mai la de debò
        self.f.pregunta_recuperacio = lambda pendent, element: True
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.f.ofereix_recuperacio()
        self.assertEqual(self.f.element.relatiu, c.relatiu)
        self.assertTrue(self.f.editor.text_cru().endswith(" perdut"))
        self.assertTrue(self.f.editor.document().isModified())
        self.assertEqual(c.cami.read_bytes(), disc)
        self.assertTrue(self.f.desa())
        self.assertTrue(c.cami.read_bytes().endswith(" perdut".encode()))
        self.assertEqual(self.f.recuperacio.pendents(self.projecte), [])

    def test_recuperacio_descartada_va_a_versions(self):
        from noto.nucli import versions

        c = self.capitol("5-proleg.md")
        self.f.recuperacio.desa(self.projecte, c.relatiu, "Text no desat.\n", c.empremta.resum)
        abans = set(versions.llista(self.projecte, c.relatiu))
        self.f.pregunta_recuperacio = lambda pendent, element: False
        self.f.ofereix_recuperacio()
        noves = set(versions.llista(self.projecte, c.relatiu)) - abans
        self.assertEqual([p.read_text(encoding="utf-8") for p in noves], ["Text no desat.\n"])
        self.assertEqual(self.f.recuperacio.pendents(self.projecte), [])

    def test_recuperacio_igual_al_disc_no_pregunta(self):
        c = self.capitol("5-proleg.md")
        self.f.recuperacio.desa(self.projecte, c.relatiu, c.document.text(), c.empremta.resum)
        self.f.pregunta_recuperacio = lambda *a: self.fail("no calia preguntar")
        self.f.ofereix_recuperacio()
        self.assertEqual(self.f.recuperacio.pendents(self.projecte), [])

    def test_paleta_d_ordres(self):
        paleta = self.f.mostra_paleta()
        self.assertEqual(paleta.windowTitle(), "Paleta d'ordres")
        self.assertNotIn("Manuscrit", [e.detall for e in paleta.visibles()])  # només ordres
        QTest.keyClicks(paleta.cercador, "MAQ esc")
        self.assertEqual([e.titol for e in paleta.visibles()], ["Mode màquina d'escriure"])
        self.assertFalse(self.f.a_maquina.isChecked())
        QTest.keyClick(paleta.cercador, Qt.Key.Key_Return)
        self.assertTrue(self.f.a_maquina.isChecked())
        self.assertFalse(paleta.isVisible())

    def test_paleta_ordena_i_no_mostra_les_desactivades(self):
        from noto.ui.paleta import Entrada, ordena

        entrades = [Entrada(t, "", lambda: None) for t in ["Desa", "Mode concentració", "Cerca", "Recerca d'aigua"]]
        self.assertEqual([e.titol for e in ordena(entrades, "cer")], ["Cerca", "Recerca d'aigua"])
        self.assertEqual([e.titol for e in ordena(entrades, "CONCENTRACIO")], ["Mode concentració"])
        titols = [e.titol for e in self.f._entrades_accions()]
        self.assertNotIn("Mou la còpia en conflicte a la paperera…", titols)
        self.assertIn("Desa", titols)

    def test_ves_a_una_escena(self):
        self.assertEqual(self.f.accions["ves_a"].shortcut().toString(), "Ctrl+O")
        self.assertEqual(self.f.accions["paleta"].shortcut().toString(), "Ctrl+P")
        paleta = self.f.mostra_paleta(documents=True)
        self.assertEqual(paleta.windowTitle(), "Ves a un document")
        self.assertNotIn("Desa", [e.titol for e in paleta.visibles()])
        escenes = [e for e in paleta.visibles() if e.detall.startswith("escena de")]
        self.assertTrue(escenes)
        QTest.keyClicks(paleta.cercador, escenes[-1].titol)
        QTest.keyClick(paleta.cercador, Qt.Key.Key_Return)
        bloc = self.f.editor.textCursor().block().text()
        self.assertEqual(bloc, "### " + escenes[-1].titol)

    def conflicte(self, tria=None):
        """Obre un capítol, l'edita i un altre programa el canvia. `tria` respon el diàleg
        del fitxer desaparegut (l'únic que queda)."""
        from noto.nucli import versions

        self.preguntes = []
        self.f.pregunta_conflicte = lambda: self.preguntes.append(True) or tria
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final("zzz")
        c.cami.write_text("Un altre programa.\n", encoding="utf-8", newline="\n")
        self.versions_abans = set(versions.llista(self.projecte, c.relatiu))
        return c

    def versions_noves(self, c):
        from noto.nucli import versions

        return [p.read_text(encoding="utf-8") for p in set(versions.llista(self.projecte, c.relatiu)) - self.versions_abans]

    def test_canvi_extern_amb_canvis_s_incorpora_sense_preguntar(self):
        c = self.conflicte()
        self.f.comprova_canvis_externs()
        self.assertEqual(self.preguntes, [])
        self.assertEqual(self.f.editor.text_cru(), "Un altre programa.\n")
        self.assertFalse(self.f.editor.document().isModified())
        self.assertTrue(any("zzz" in v for v in self.versions_noves(c)))  # P4: no es perd
        self.assertIn(".versions/", self.f.statusBar().currentMessage())
        self.assertTrue(self.f.desa(autodesat=True))
        self.assertEqual(c.cami.read_text(encoding="utf-8"), "Un altre programa.\n")

    def test_conflicte_en_desar_s_incorpora(self):
        c = self.conflicte()  # el vigilant encara no hi ha passat
        self.assertTrue(self.f.desa())
        self.assertEqual(self.preguntes, [])
        self.assertEqual(c.cami.read_text(encoding="utf-8"), "Un altre programa.\n")
        self.assertEqual(self.f.editor.text_cru(), "Un altre programa.\n")
        self.assertTrue(any("zzz" in v for v in self.versions_noves(c)))

    def test_fitxer_esborrat_torna_a_desar(self):
        from noto.ui.finestra import CONSERVA

        c = self.conflicte(CONSERVA)
        c.cami.unlink()
        self.f.comprova_canvis_externs()
        self.assertEqual(self.preguntes, [True])
        self.assertIn("zzz", c.cami.read_text(encoding="utf-8"))

    def test_fitxer_esborrat_decideix_mes_tard(self):
        from noto.ui.finestra import DESPRES

        c = self.conflicte(DESPRES)
        c.cami.unlink()
        self.f.comprova_canvis_externs()
        self.assertFalse(self.f.desa(autodesat=True))  # l'autodesat no torna a preguntar
        self.assertEqual(self.preguntes, [True])
        self.assertFalse(c.cami.exists())
        self.assertIn("zzz", self.f.editor.text_cru())

    def test_canvi_extern_sense_canvis_es_recarrega(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        cursor = self.f.editor.textCursor()
        cursor.setPosition(40)
        self.f.editor.setTextCursor(cursor)
        nou = c.cami.read_text(encoding="utf-8") + "Una línia nova.\n"
        c.cami.write_text(nou, encoding="utf-8", newline="\n")
        self.f.comprova_canvis_externs()
        self.assertEqual(self.f.editor.text_cru(), nou)
        self.assertEqual(self.f.editor.textCursor().position(), 40)
        self.assertFalse(self.f.editor.document().isModified())
        self.assertEqual(self.missatges, [])

    def test_el_vigilant_ho_detecta_sol(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        # Com ho fan els editors i les eines de sincronització: un temporal i un rename.
        temporal = c.cami.with_name(".temporal")
        temporal.write_text("Des de fora.\n", encoding="utf-8", newline="\n")
        # A Windows, el vigilant (o un antivirus) pot tenir el fitxer obert un moment.
        from noto.nucli import fitxer
        fitxer.reintenta(os.replace, temporal, c.cami)
        for _ in range(40):
            QTest.qWait(50)
            if self.f.editor.text_cru() == "Des de fora.\n":
                break
        self.assertEqual(self.f.editor.text_cru(), "Des de fora.\n")

    def test_recompte_en_escriure(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.assertEqual(self.f.l_paraules.text(), "21 paraules")
        self.escriu_al_final(" dues paraules")
        self.f._recompta()
        self.assertEqual(self.f.l_paraules.text(), "23 paraules")

    def test_corrector(self):
        if self.f._diccionaris.get("ca", 0) is None or corrector.troba_diccionari("ca") is None:
            self.skipTest("no hi ha el diccionari català")
        self.f._canvia_preferencia("corrector", True)
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.escriu_al_final("\nUna canço de [[Neus]] amb l'Anna.")
        self.app.processEvents()
        bloc = self.f.editor.document().lastBlock()
        subratllats = {
            bloc.text()[r.start : r.start + r.length]
            for r in bloc.layout().formats()
            if r.format.underlineStyle() == r.format.UnderlineStyle.SpellCheckUnderline
        }
        self.assertEqual(subratllats, {"canço"})  # ni l'enllaç ni l'Anna (és una fitxa)
        self.f._afegeix_al_diccionari("canço")
        self.assertEqual((self.projecte / "diccionari.txt").read_text(encoding="utf-8"), "canço\n")

    def test_llengua_del_corrector_a_la_barra(self):
        """Un clic al botó de la llengua (o Maj+F7) passa al diccionari següent i l'escriu a la
        capçalera; la del projecte en treu la clau. Ctrl+Z la torna."""
        from unittest import mock

        from noto.nucli.document import Document

        if corrector.troba_diccionari("ca") is None or corrector.troba_diccionari("es_ES") is None:
            self.skipTest("no hi ha els diccionaris")
        self.f._canvia_preferencia("corrector", True)
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        original = self.f.editor.text_cru()
        b = self.f.b_idioma
        self.assertTrue(b.isVisibleTo(self.f))
        self.assertTrue(b.text().startswith("ca"))
        with mock.patch.object(corrector, "disponibles", lambda: ("ca", "es")):
            b.click()
            self.assertEqual(Document.de_text(self.f.editor.text_cru()).capcalera.text_de("idioma"), "es")
            self.assertTrue(b.text().startswith("es"))
            self.assertIs(self.f.editor.ressaltador.corrector, self.f._diccionaris["es"])
            self.f.accions["idioma_corrector"].trigger()  # torna al del projecte: sense clau
            self.assertEqual(self.f.editor.text_cru(), original)
            self.assertTrue(b.text().startswith("ca"))
            self.f.editor.undo()  # Ctrl+Z: el corrector la segueix en el recompte
            self.f._recompta()
            self.assertTrue(b.text().startswith("es"))
            self.assertIs(self.f.editor.ressaltador.corrector, self.f._diccionaris["es"])
            # un capítol tancat no es toca
            self.f.editor.setReadOnly(True)
            text = self.f.editor.text_cru()
            self.assertFalse(self.f.canvia_idioma_corrector())
            self.assertEqual(self.f.editor.text_cru(), text)
            self.f.editor.setReadOnly(False)
        # Amb el corrector apagat, el botó hi és (en gris) i també canvia la llengua.
        self.f._canvia_preferencia("corrector", False)
        self.assertTrue(b.isVisibleTo(self.f))
        self.assertIn("apagat", b.toolTip())
        self.assertIsNone(self.f.editor.ressaltador.corrector)
        with mock.patch.object(corrector, "disponibles", lambda: ("ca", "es")):
            b.click()
        self.assertEqual(b.text(), "ca")
        self.assertEqual(self.f.editor.text_cru(), original)
        self.f.tanca_document()
        self.assertFalse(b.isVisibleTo(self.f))

        self.f._canvia_preferencia("corrector", True)

    def test_tria_la_llengua_a_la_barra_d_eines(self):
        """El botó de la barra d'eines: la llengua per al document (idioma: a la capçalera) o
        per al projecte (projecte.md); el document que en diu una de pròpia la conserva."""
        from noto.nucli.document import Document

        self.assertIn("tria_idioma", self.f.botons_barra)
        self.assertIn("corrector", self.f.botons_barra)
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        original = self.f.editor.text_cru()
        demanats = []
        self.f.demana_idioma = lambda *a: demanats.append(a) or ("es_MX", False)
        self.assertTrue(self.f.tria_idioma())
        self.assertEqual(demanats[0][2], "ca")  # la del projecte
        self.assertEqual(Document.de_text(self.f.editor.text_cru()).capcalera.text_de("idioma"), "es_MX")
        self.f.demana_idioma = lambda *a: ("ca", False)  # la del projecte: sense clau
        self.assertTrue(self.f.tria_idioma())
        self.assertEqual(self.f.editor.text_cru(), original)
        # Per al projecte: projecte.md canvia, i el document l'hereta.
        self.f.demana_idioma = lambda *a: ("es", True)
        self.assertTrue(self.f.tria_idioma())
        self.assertEqual(self.f.projecte.idioma, "es")
        self.assertIn("idioma: es", (self.projecte / "projecte.md").read_text(encoding="utf-8"))
        self.assertEqual(self.f._idioma(), "es")
        # Un capítol tancat no es toca, però el projecte sí.
        self.f.editor.setReadOnly(True)
        self.f.demana_idioma = lambda *a: ("en", False)
        self.assertFalse(self.f.tria_idioma())
        self.f.editor.setReadOnly(False)

    def test_menu_marques(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        e = self.f.editor
        self.escriu_al_final("\nUna paraula.")
        text = e.text_cru()
        cursor = e.textCursor()
        cursor.setPosition(len(text) - len("paraula."))
        cursor.setPosition(len(text) - 1, QTextCursor.MoveMode.KeepAnchor)
        e.setTextCursor(cursor)
        self.assertTrue(self.f.marca("comentari"))
        QTest.keyClicks(e, "dubtosa")  # el cursor és dins del comentari
        self.assertTrue(e.text_cru().endswith("\nUna {==paraula==}{>>dubtosa<<}."))
        e.undo()
        e.undo()  # un sol pas desfà la marca
        self.assertEqual(e.text_cru(), text)
        # sense selecció, al cursor; i el menú té una entrada per secció, cadascuna amb el seu submenú
        self.f.accions["marca_dubte"].trigger()
        self.assertTrue(e.text_cru().endswith("\nUna paraula [?]."))
        menus = submenus(self.f.m_marques)
        noms = [a.text().replace("&", "") for a in self.f.m_marques.actions() if a in menus]
        self.assertEqual(noms, ["Revisió", "Per a mi", "Revisa", "Notes al peu"])
        self.assertIn(self.f.accions["marca_dubte"], menus[self.f.m_marques.actions()[1]].actions())
        # ni a la capçalera ni més enllà d'un paràgraf
        cursor.setPosition(1)
        e.setTextCursor(cursor)
        abans = e.text_cru()
        self.assertFalse(self.f.marca("afegit"))
        cursor.setPosition(len(abans) - 20)
        cursor.setPosition(len(abans), QTextCursor.MoveMode.KeepAnchor)
        e.setTextCursor(cursor)
        self.assertIn(".\n\nUna", abans[-20:])  # dos paràgrafs
        self.assertFalse(self.f.marca("afegit"))
        self.assertEqual(e.text_cru(), abans)

    def test_notes_al_peu(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        e = self.f.editor
        self.escriu_al_final("\nUn 🙂 emoji")
        text = e.text_cru()
        self.assertTrue(self.f.nota_peu())
        e.undo()  # un sol pas desfà la marca i la nota
        self.assertEqual(e.text_cru(), text)
        self.f.accions["nota_peu"].trigger()
        QTest.keyClicks(e, "La nota.")
        self.assertTrue(e.text_cru().endswith("\nUn 🙂 emoji[^1]\n\n[^1]: La nota.\n"))
        # de la nota, al text, just després de la marca (Qt compta l'emoji com a dos)
        self.f.accions["salta_nota"].trigger()
        nou = e.text_cru()
        fi_marca = nou.index("[^1]") + 4
        self.assertEqual(e.textCursor().position(), len(nou[:fi_marca].encode("utf-16-le")) // 2)
        # i de la marca, a la nota
        self.f.accions["salta_nota"].trigger()
        QTest.keyClicks(e, "Ara ")
        self.assertIn("[^1]: Ara La nota.", e.text_cru())
        # fora de cap nota, no fa res
        cursor = e.textCursor()
        cursor.setPosition(0)
        e.setTextCursor(cursor)
        self.assertFalse(self.f.salta_nota())
        # renumerar, en un sol pas de desfer
        self.escriu_al_final(" i dues[^3].\n[^3]: Una altra.")
        abans = e.text_cru()
        self.assertTrue(self.f.renumera_notes())
        self.assertTrue(e.text_cru().endswith(" i dues[^2].\n[^2]: Una altra."))
        e.undo()
        self.assertEqual(e.text_cru(), abans)

    def test_tipografia(self):
        self.f._canvia_preferencia("tipografia", True)
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.escriu_al_final("\n")
        self.escriu_al_final('--Va dir "hola" a l\'Anna...')
        self.assertTrue(self.f.editor.text_cru().endswith("\n—Va dir «hola» a l’Anna…"))
        # dins de la capçalera YAML no es toca res
        cursor = self.f.editor.textCursor()
        cursor.setPosition(len("---\nid: da1b2c3d"))
        self.f.editor.setTextCursor(cursor)
        QTest.keyClicks(self.f.editor, ' "x"')
        self.assertIn('id: da1b2c3d "x"\n', self.f.editor.text_cru())

    def test_mida_i_tipus_de_lletra(self):
        from PySide6.QtGui import QFont

        from noto.ui.config import config

        e = self.f.editor
        inicial = e.font().pointSize()
        self.assertEqual(e.font_per_defecte.pointSizeF(), e.font_per_defecte.pointSize())  # sencer
        e.canvia_mida(2)
        self.assertEqual(e.font().pointSize(), inicial + 2)
        cfg = config()
        cfg.sync()
        self.assertIn(f"font_mida={inicial + 2}\n", Path(cfg.fileName()).read_text(encoding="utf-8"))  # sense decimals
        self.assertEqual(self.f.prefs.font_mida, inicial + 2)
        e.canvia_mida(-200)
        self.assertEqual(e.font().pointSize(), 6)  # mínim
        e.restableix_mida()
        self.assertEqual(e.font().pointSize(), e.font_per_defecte.pointSize())
        e.posa_font(QFont("Serif", 15))
        self.assertEqual(config().value("editor/font_mida", type=int), 15)
        # una finestra nova recorda la tria
        nova = FinestraPrincipal()
        self.assertEqual(nova.editor.font().pointSize(), 15)
        self.assertEqual(nova.editor.font().family(), e.font().family())
        nova.close()

    def test_mida_interficie(self):
        from noto.ui.preferencies import DialegPreferencies, Preferencies, font_interficie_sistema

        sistema = font_interficie_sistema().pointSize()
        editor = self.f.editor.font().pointSize()
        mida = sistema + 4
        try:
            # el diàleg mostra la del sistema i, si no es toca, es queda amb el 0
            d = DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte)
            self.assertEqual(d.mida_interficie.value(), sistema)
            self.assertEqual(d.valors().mida_interficie, 0)
            d.mida_interficie.setValue(mida)
            self.assertEqual(d.valors().mida_interficie, mida)
            self.f.prefs = d.valors()
            self.f.aplica_preferencies()
            self.assertEqual(QApplication.font().pointSize(), mida)
            QApplication.processEvents()  # el canvi arriba als widgets amb un esdeveniment
            self.assertEqual(self.f.arbre.font().pointSize(), mida)
            self.assertEqual(self.f.consulta.titol.font().pointSize(), mida)  # en negreta, però la mateixa mida
            self.assertIn("font-weight: bold", self.f.consulta.titol.etiqueta.text())  # el títol de la ruta
            self.assertEqual(self.f.editor.font().pointSize(), editor)  # l'editor té la seva
            self.f.prefs.desa()
            self.assertEqual(Preferencies.llegeix().mida_interficie, mida)
            # 0: torna la del sistema
            self.f.prefs = Preferencies()
            self.f.aplica_preferencies()
            self.assertEqual(QApplication.font().pointSize(), sistema)
        finally:
            Preferencies().desa()
            self.f.aplica_mida_interficie(0)

    def test_preferencies(self):
        from noto.ui.preferencies import DialegPreferencies, Preferencies

        d = DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte)
        d.columna.setValue(90)
        d.autodesat.setValue(10)
        d.maquina.setChecked(True)
        d.idioma.setCurrentIndex(d.idioma.findData("es"))
        nova = d.valors()
        self.assertEqual((nova.columna, nova.autodesat_s, nova.maquina_escriure, nova.idioma), (90, 10, True, "es"))
        # els valors per defecte
        d._mostra(Preferencies())
        self.assertEqual(d.valors(), Preferencies())
        # aplicar-les a la finestra i recuperar-les d'un fitxer nou
        self.f.prefs = nova
        nova.desa()
        self.f.aplica_preferencies()
        self.assertEqual(self.f.editor.columna, 90)
        self.assertEqual(self.f._t_autodesat.interval(), 10_000)
        self.assertTrue(self.f.a_maquina.isChecked())
        self.assertEqual(Preferencies.llegeix(), nova)
        Preferencies().desa()

    def test_idioma_de_la_interficie(self):
        from noto import i18n
        from noto.ui import ajuda
        from noto.ui.arbre import nom_visible
        from noto.ui.config import config
        from noto.ui.preferencies import DialegPreferencies, Preferencies

        self.assertEqual(Preferencies().idioma_interficie, i18n.SISTEMA)
        d = DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte)
        d.idioma_interficie.setCurrentIndex(d.idioma_interficie.findData("es"))
        nova = d.valors()
        self.assertEqual(nova.idioma_interficie, "es")
        nova.desa()
        try:
            self.assertEqual(Preferencies.llegeix().idioma_interficie, "es")
            config().setValue("aparenca/idioma", "klingon")  # un que no hi és: el del sistema
            self.assertEqual(Preferencies.llegeix().idioma_interficie, i18n.SISTEMA)
        finally:
            Preferencies().desa()
        # Els grups de fàbrica es tradueixen; la resta, el nom de la carpeta.
        self.assertEqual(nom_visible("personatges"), "Personatges")
        self.assertEqual(ajuda.fitxer_ajuda(), ajuda.FITXER_AJUDA)
        self.assertEqual(Preferencies().idioma_per_defecte(), "ca")
        try:
            i18n.posa_idioma("es")
            self.assertEqual(nom_visible("personatges"), "Personajes")
            self.assertEqual(nom_visible("objectes"), "Objectes")
            self.assertEqual(ajuda.fitxer_ajuda().name, "ajuda.es.md")
            self.assertIn("# Cómo se usa Noto", ajuda.text_ajuda([("Guardar", "Ctrl+S")]))
            self.assertIn("| Guardar | Ctrl+S |", ajuda.text_ajuda([("Guardar", "Ctrl+S")]))
            # Sense idioma triat per al corrector, el de la interfície: també per a un projecte nou.
            self.assertEqual(Preferencies().idioma_per_defecte(), "es")
            self.assertEqual(Preferencies(idioma="ca").idioma_per_defecte(), "ca")
            from noto.ui.projectes import DialegNouProjecte
            self.f.prefs = Preferencies()
            dialeg = DialegNouProjecte(self.tmp, self.f.prefs.idioma_per_defecte(), self.f)
            self.assertEqual(dialeg.idioma.currentText(), "es")
        finally:
            i18n.posa_idioma(i18n.ORIGINAL)

    def dialeg_amb_dreceres(self):
        from noto.ui.preferencies import DialegPreferencies

        accions = [(i, a.text(), self.f.dreceres_defecte[i]) for i, a in self.f.accions.items()]
        return DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte, accions=accions)

    def test_dreceres_configurables(self):
        from PySide6.QtGui import QKeySequence
        from noto.ui.preferencies import Preferencies

        d = self.dialeg_amb_dreceres()
        self.assertEqual(d.valors().dreceres, {})  # sense tocar res, cap canvi (tampoc Ctrl++ i les seves)
        d._editors_tecles["maquina_escriure"].setKeySequence(QKeySequence("Ctrl+Alt+Shift+J"))
        d._editors_tecles["tipografia"].setKeySequence(QKeySequence("Ctrl+,"))  # la de Preferències
        self.assertEqual(len(d.repetides()), 1)
        d.accept()
        self.assertEqual(self.missatges, ["Dreceres repetides"])
        d._editors_tecles["tipografia"].setKeySequence(QKeySequence("Ctrl+Alt+,"))
        d._editors_tecles["desa"].clear()
        self.assertEqual(d.repetides(), [])
        nova = d.valors()
        self.assertEqual(nova.dreceres, {"maquina_escriure": "Ctrl+Alt+Shift+J", "tipografia": "Ctrl+Alt+,", "desa": ""})
        nova.desa()
        self.assertEqual(Preferencies.llegeix().dreceres, nova.dreceres)
        self.f.prefs = Preferencies.llegeix()
        self.f.aplica_preferencies()
        self.assertEqual(self.f.a_maquina.shortcuts(), [QKeySequence("Ctrl+Alt+Shift+J")])
        self.assertEqual(self.f.accions["desa"].shortcuts(), [])
        self.assertEqual(len(self.f.accions["amplia_lletra"].shortcuts()), len(self.f.dreceres_defecte["amplia_lletra"]))
        # Una altra vegada al diàleg: es veuen les noves i, sense tocar-les, es conserven.
        self.assertEqual(self.dialeg_amb_dreceres().valors().dreceres, nova.dreceres)
        # Tornar a la de fàbrica la treu del fitxer.
        d = self.dialeg_amb_dreceres()
        d._mostra(Preferencies())
        self.assertEqual(d.valors().dreceres, {})
        Preferencies().desa()

    def test_mida_antiga_amb_decimals(self):
        from noto.ui.config import config
        from noto.ui.preferencies import Preferencies

        config().setValue("editor/font_mida", "27.099999999999998")
        self.assertEqual(Preferencies.llegeix().font_mida, 27)
        config().remove("editor/font_mida")

    def test_preferencia_estranya_no_trenca_res(self):
        from noto.ui.config import config
        from noto.ui.preferencies import Preferencies

        config().setValue("editor/columna", "moltes")
        self.assertEqual(Preferencies.llegeix().columna, Preferencies().columna)
        config().remove("editor/columna")

    def test_cap_drecera_repetida(self):
        """Una drecera repetida és ambigua i Qt no l'executa (va passar amb Ctrl++)."""
        vistes = {}
        for accio in self.f.actions():
            for drecera in accio.shortcuts():
                nom = drecera.toString()
                self.assertNotIn(nom, vistes, f"{nom}: «{vistes.get(nom)}» i «{accio.text()}»")
                vistes[nom] = accio.text()

    def test_ctrl_mes_amplia(self):
        from PySide6.QtCore import Qt

        self.f.show()
        self.f.activateWindow()  # les dreceres només funcionen a la finestra activa
        self.f.editor.setFocus()
        self.app.processEvents()
        for tecla in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            abans = self.f.editor.font().pointSize()
            QTest.keyClick(self.f.editor, tecla, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(self.f.editor.font().pointSize(), abans + 1, tecla)
        self.f.editor.restableix_mida()

    def test_espai_entre_paragrafs(self):
        c = self.capitol("40-sense-capcalera.md")
        self.f.obre_element(c)
        self.f._canvia_preferencia("espai_paragrafs", 100)
        self.f.editor.selectAll()
        self.f.editor.insertPlainText("Primer.\nSegon.\n\nTercer.")
        self.app.processEvents()
        doc = self.f.editor.document()
        maqueta = doc.documentLayout()

        def alcada(n):
            return maqueta.blockBoundingRect(doc.findBlockByNumber(n)).height()

        linia = QFontMetricsF(doc.defaultFont()).lineSpacing()
        self.assertAlmostEqual(alcada(0), 2 * linia, delta=1)  # 100 %: com dos Retorns
        self.assertAlmostEqual(alcada(1), 2 * linia, delta=1)  # l'espai de la separació
        self.assertEqual(alcada(2), 0)  # la separació (la línia buida) no es veu
        self.assertEqual(self.f.editor.text_cru(), "Primer.\nSegon.\n\nTercer.")  # el text no canvia
        # escriure a la línia buida la torna a fer visible
        cursor = self.f.editor.textCursor()
        cursor.setPosition(len("Primer.\nSegon.\n"))
        cursor.insertText("x")
        self.app.processEvents()
        self.assertAlmostEqual(alcada(2), 2 * linia, delta=1)
        for percentatge, esperat in ((50, 1.5), (0, 1.0)):
            self.f._canvia_preferencia("espai_paragrafs", percentatge)
            self.app.processEvents()
            self.assertAlmostEqual(alcada(0), esperat * linia, delta=1, msg=percentatge)
        self.f.editor.document().setModified(False)

    def test_espai_en_premer_retorn(self):
        """Retorn escriu la separació (dos salts) i l'espai hi és des del Retorn."""
        e = self.f.editor
        c = self.capitol("40-sense-capcalera.md")
        self.f.obre_element(c)
        self.f._canvia_preferencia("espai_paragrafs", 100)
        e.selectAll()
        e.insertPlainText("Primer.\n\nTercer.")
        doc = e.document()
        maqueta = doc.documentLayout()

        def alcada(n):
            self.app.processEvents()
            return maqueta.blockBoundingRect(doc.findBlockByNumber(n)).height()

        def visibles():
            self.app.processEvents()
            b, v = doc.firstBlock(), []
            while b.isValid():
                v.append(b.isVisible())
                b = b.next()
            return v

        linia = QFontMetricsF(doc.defaultFont()).lineSpacing()
        # Retorn al final del primer paràgraf
        cursor = e.textCursor()
        cursor.setPosition(len("Primer."))
        e.setTextCursor(cursor)
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(e.text_cru(), "Primer.\n\n\n\nTercer.")
        self.assertEqual(visibles(), [True, False, True, False, True])  # una separació a cada costat
        self.assertAlmostEqual(alcada(0), 2 * linia, delta=1)  # ja hi ha l'espai
        QTest.keyClicks(e, "S")
        self.assertAlmostEqual(alcada(0), 2 * linia, delta=1)  # i no canvia
        self.assertEqual(e.text_cru(), "Primer.\n\nS\n\nTercer.")
        # Un segon Retorn en una línia buida deixa una línia buida de debò; en sortir-ne,
        # sobra la separació de sota.
        QTest.keyClick(e, Qt.Key.Key_Return)
        QTest.keyClick(e, Qt.Key.Key_Return)
        e.moveCursor(e.textCursor().MoveOperation.End)
        self.app.processEvents()
        self.assertEqual(e.text_cru(), "Primer.\n\nS\n\n\n\nTercer.")
        self.assertEqual(visibles(), [True, False, True, False, True, True, True])
        # tot el Retorn es desfà d'un cop, també la neteja
        e.document().undo()
        e.document().undo()
        self.assertEqual(e.text_cru(), "Primer.\n\nS\n\nTercer.")
        e.document().setModified(False)

    def test_retorn_com_phileas(self):
        """Retorn, Retrocés i Supr amb la separació (01 - Format.md, §4 bis)."""
        e = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))

        def prova(text, on, tecles, esperat, desplacament=0):
            e.selectAll()
            e.insertPlainText(text)
            e.document().clearUndoRedoStacks()
            cursor = e.textCursor()
            cursor.setPosition(text.index(on) + desplacament)
            e.setTextCursor(cursor)
            for t in tecles:
                QTest.keyClicks(e, t) if isinstance(t, str) else QTest.keyClick(e, t)
            self.app.processEvents()
            self.assertEqual(e.text_cru(), esperat, (text, on, tecles))

        R, B, D, U = Qt.Key.Key_Return, Qt.Key.Key_Backspace, Qt.Key.Key_Delete, Qt.Key.Key_Up
        prova("Un.\n\nDos.", "Un", [R], "Un\n\n.\n\nDos.", 2)  # partir un paràgraf
        prova("Un.\n\nDos.", "Un", [R], "\nUn.\n\nDos.")  # a l'inici: una línia buida
        prova("- a\n- b\n\nText.", "- b", [R, "c"], "- a\n- b\n- c\n\nText.", 3)  # llista (§4 ter)
        prova("> a", "> a", [R, "b"], "> a\n> b", 3)  # cita (§4 ter)
        prova("Vers  \nb", "Vers", [R], "Vers  \n\nb", 6)  # salt dur
        prova("Un.\n\nDos.", "Dos", [B], "Un.Dos.")  # Retrocés ajunta, separació inclosa
        prova("Un.\n\nDos.", "Un.", [D], "Un.Dos.", 3)
        prova("Un.\n\nDos.", "Un.", [R, B], "Un.\n\nDos.", 3)
        prova("Un.\nDos.", "Dos.", [R, U], "Un.\nDos.", 4)  # al final, sense escriure: com abans
        prova("```\nx", "x", [R, "y"], "```\nx\ny", 1)  # codi

    def test_cometes_als_enllacos_de_la_capcalera(self):
        """En sortir d'una línia de la capçalera s'hi posen les cometes dels enllaços (§2)."""
        e = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))

        def situa(text, a):
            e.posa_text(text)
            cursor = e.textCursor()
            cursor.setPosition(text.index(a) + len(a))
            e.setTextCursor(cursor)
            self.app.processEvents()

        escrit = "---\nllocs: [[Breda]][[Camí Espanyol]]\nrol: x\n---\n\nText."
        be = escrit.replace("[[Breda]][[Camí Espanyol]]", '["[[Breda]]", "[[Camí Espanyol]]"]')
        situa("---\nllocs: [[Breda]]\nrol: x\n---\n\nText.", "[[Breda]]")
        e.insertFromMimeData(self._mime("[[Camí Espanyol]"))
        QTest.keyClicks(e, "]")
        self.app.processEvents()
        self.assertEqual(e.text_cru(), escrit)  # mentre s'hi escriu, res
        QTest.keyClick(e, Qt.Key.Key_Down)
        self.app.processEvents()
        self.assertEqual(e.text_cru(), be)
        self.assertEqual(e.textCursor().block().text(), "rol: x")  # el cursor no es mou
        e.document().undo()
        self.app.processEvents()
        self.assertEqual(e.text_cru(), escrit)
        QTest.keyClick(e, Qt.Key.Key_End)
        QTest.keyClick(e, Qt.Key.Key_Down)
        self.app.processEvents()
        self.assertEqual(e.text_cru(), escrit)  # desfet, no s'hi torna
        # Retorn també en surt
        situa("---\nllocs: [[A]\n---\n\nText.", "[[A]")
        QTest.keyClicks(e, "]")
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertEqual(e.text_cru(), '---\nllocs: "[[A]]"\n\n---\n\nText.')
        # Passar-hi sense escriure no canvia el fitxer
        situa(escrit, "Espanyol]]")
        QTest.keyClick(e, Qt.Key.Key_Down)
        self.app.processEvents()
        self.assertEqual(e.text_cru(), escrit)

    @staticmethod
    def _mime(text):
        m = QMimeData()
        m.setText(text)
        return m

    def test_retorn_a_les_llistes(self):
        """Retorn continua la llista, renumera la de sota i l'acaba en un element buit (§4 ter)."""
        e = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        R = Qt.Key.Key_Return

        def prova(text, on, tecles, esperat, desplacament=0):
            e.selectAll()
            e.insertPlainText(text)
            e.document().clearUndoRedoStacks()
            cursor = e.textCursor()
            cursor.setPosition(text.index(on) + desplacament)
            e.setTextCursor(cursor)
            for t in tecles:
                QTest.keyClicks(e, t) if isinstance(t, str) else QTest.keyClick(e, t)
            self.app.processEvents()
            self.assertEqual(e.text_cru(), esperat, (text, on, tecles))

        prova("1. a", "a", [R, "b"], "1. a\n2. b", 1)
        prova("1. a\n2. b\n3. c\n\nText.", "a", [R, "x"], "1. a\n2. x\n3. b\n4. c\n\nText.", 1)
        prova("- [x] a", "a", [R, "b"], "- [x] a\n- [ ] b", 1)
        prova("- ab", "b", [R], "- a\n- b")  # al mig: la resta va a l'element nou
        prova("- a", "a", [R, R, "Text."], "- a\n\nText.", 1)  # element buit: s'acaba la llista
        prova("- a", "- a", [R], "\n- a")  # abans de la marca: com sempre
        prova("1.", "1.", ["- x"], "1. x", 2)  # 1.- es torna 1.
        prova("", "", ["3- x"], "3. x")
        prova("", "", ["1.- "], "1. ")  # Ctrl+Z la desfà
        e.document().undo()
        self.assertEqual(e.text_cru(), "1.- ")
        # cites: es continuen i s'acaben com les llistes
        prova("> a", "a", [R, "b", R, R, "Text."], "> a\n> b\n\nText.", 1)
        prova("> - a", "a", [R, "b", R, R], "> - a\n> - b\n> ", 1)  # surt de la llista, no de la cita
        # Retrocés just després de la marca la treu sencera
        B = Qt.Key.Key_Backspace
        prova("- a\n- b", "b", [B], "- a\nb")
        prova("1. a\n2. ", "2. ", [B], "1. a\n", 3)
        prova("> a", "a", [B], "a")
        prova("- ab", "b", [B], "- b")  # més enllà, com sempre
        # Tab i Maj+Tab: dins de l'anterior i fora, amb els números al dia
        T, BT = Qt.Key.Key_Tab, Qt.Key.Key_Backtab
        prova("1. a\n2. b\n3. c", "b", [T], "1. a\n   1. b\n2. c")
        prova("1. a\n   1. b\n2. c", "b", [BT], "1. a\n2. b\n3. c")
        prova("- a\n- b", "b", [T, "x"], "- a\n  - bx", 1)
        prova("- a", "a", [T], "- a")  # el primer no es pot ficar enlloc
        prova("Text", "Text", [T], "\tText")  # fora d'una llista, la tabulació
        e.document().undo()
        prova("1. a\n2. b\n3. c", "b", [T], "1. a\n   1. b\n2. c")
        e.document().undo()  # tot d'un cop
        self.assertEqual(e.text_cru(), "1. a\n2. b\n3. c")
        # Retorn i la renumeració, un sol pas de desfer
        prova("1. a\n2. b", "a", [R], "1. a\n2. \n3. b", 1)
        e.document().undo()
        self.assertEqual(e.text_cru(), "1. a\n2. b")
        e.document().setModified(False)

    def test_negreta_i_cursiva(self):
        """Ctrl+B i Ctrl+I posen i treuen `**` i `*`, a la selecció o a la paraula (§4 ter)."""
        e, f = self.f.editor, self.f
        f.obre_element(self.capitol("40-sense-capcalera.md"))
        e.selectAll()
        e.insertPlainText("Un dos tres.")
        cursor = e.textCursor()
        cursor.setPosition(4)  # dins de «dos»
        e.setTextCursor(cursor)
        f.accions["negreta"].trigger()
        self.assertEqual(e.text_cru(), "Un **dos** tres.")
        self.assertEqual(e.textCursor().selectedText(), "dos")
        f.accions["cursiva"].trigger()
        self.assertEqual(e.text_cru(), "Un ***dos*** tres.")
        f.accions["negreta"].trigger()
        self.assertEqual(e.text_cru(), "Un *dos* tres.")
        e.document().undo()
        self.assertEqual(e.text_cru(), "Un ***dos*** tres.")
        cursor = e.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        e.setTextCursor(cursor)
        QTest.keyClick(e, Qt.Key.Key_Space)
        f.accions["negreta"].trigger()
        QTest.keyClicks(e, "x")
        self.assertEqual(e.text_cru(), "Un ***dos*** tres. **x**")
        e.document().setModified(False)

    def test_parelles_i_enllacos(self):
        """Un signe amb selecció l'embolcalla, `[[` es tanca sol i un URL enganxat fa l'enllaç (§4 ter)."""
        e, f = self.f.editor, self.f
        f.obre_element(self.capitol("40-sense-capcalera.md"))
        tipografia = f.prefs.tipografia
        self.addCleanup(f._canvia_preferencia, "tipografia", tipografia)
        f._canvia_preferencia("tipografia", True)

        def posa(text, inici, fi=None):
            e.selectAll()
            e.insertPlainText(text)
            cursor = e.textCursor()
            cursor.setPosition(inici)
            cursor.setPosition(inici if fi is None else fi, cursor.MoveMode.KeepAnchor)
            e.setTextCursor(cursor)

        posa("Un dos tres.", 3, 6)
        QTest.keyClicks(e, "**")
        self.assertEqual(e.text_cru(), "Un **dos** tres.")
        self.assertEqual(e.textCursor().selectedText(), "dos")
        QTest.keyClicks(e, '"')
        self.assertEqual(e.text_cru(), "Un **«dos»** tres.")  # amb la tipografia, « »
        e.document().undo()
        self.assertEqual(e.text_cru(), "Un **dos** tres.")
        posa("Vegeu ", 6)
        QTest.keyClicks(e, "[[Mas Roig]] i")
        self.assertEqual(e.text_cru(), "Vegeu [[Mas Roig]] i")
        posa("Vegeu ", 6)
        QTest.keyClicks(e, "[[")
        QTest.keyClick(e, Qt.Key.Key_Backspace)
        self.assertEqual(e.text_cru(), "Vegeu []")  # se'n va un parell: [ i ]
        # un URL enganxat sobre una selecció
        posa("Mireu Noto ara.", 6, 10)
        mime = QMimeData()
        mime.setText("https://exemple.cat/noto")
        e.insertFromMimeData(mime)
        self.assertEqual(e.text_cru(), "Mireu [Noto](https://exemple.cat/noto) ara.")
        posa("Mireu Noto ara.", 6)  # sense selecció, l'URL tal qual
        e.insertFromMimeData(mime)
        self.assertEqual(e.text_cru(), "Mireu https://exemple.cat/notoNoto ara.")
        e.document().setModified(False)

    def test_separa_paragrafs_del_projecte(self):
        """Projecte → Separa els paràgrafs: el capítol obert es torna a mostrar i es pot desfer amb .versions/."""
        f = self.f
        cap = self.capitol("20-dolor-sit.md")
        f.obre_element(cap)
        preguntes = []
        f.pregunta_separa_paragrafs = lambda pla: preguntes.append([e.relatiu for e in pla.canvien]) or True
        self.assertTrue(f.separa_paragrafs())
        self.assertEqual(preguntes, [["manuscrit/20-dolor-sit.md"]])
        self.assertIn("voluptatem.\n\n[[Mas Roig#Història]]", f.editor.text_cru())
        self.assertFalse(f.editor.document().isModified())
        self.assertIn("voluptatem.\n\n[[Mas Roig#Història]]", cap.cami.read_text(encoding="utf-8"))
        # la segona vegada no hi ha res a fer, i ho diu
        avisos = []
        f.informa = lambda titol, text: avisos.append(text)
        self.assertFalse(f.separa_paragrafs())
        self.assertEqual(len(preguntes), 1)
        self.assertIn("ja separen", avisos[0])

    def test_cursor_salta_la_separacio(self):
        e = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        e.selectAll()
        e.insertPlainText("Un.\n\nDos.")
        cursor = e.textCursor()
        cursor.setPosition(len("Un.\n\n"))
        e.setTextCursor(cursor)
        QTest.keyClick(e, Qt.Key.Key_Left)
        self.assertEqual(e.textCursor().position(), 3)  # al final d'«Un.»
        QTest.keyClick(e, Qt.Key.Key_Right)
        self.assertEqual(e.textCursor().position(), 5)  # a l'inici de «Dos.»
        QTest.keyClick(e, Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual((e.textCursor().anchor(), e.textCursor().position()), (5, 3))
        e.document().setModified(False)

    def test_vista_previa_i_cancel_la(self):
        self.f._canvia_preferencia("espai_paragrafs", 50)
        self.f._vista_previa(type(self.f.prefs)(**{**vars(self.f.prefs), "espai_paragrafs": 150, "columna": 50}))
        self.assertEqual(self.f.editor.maquetacio.proporcio, 1.5)
        self.assertEqual(self.f.editor.columna, 50)
        self.assertEqual(self.f.prefs.espai_paragrafs, 50)  # no s'ha desat res
        self.f.aplica_preferencies()  # el que fa «Cancel·la»
        self.assertEqual(self.f.editor.maquetacio.proporcio, 0.5)
        self.assertEqual(self.f.editor.columna, self.f.prefs.columna)

    def test_les_linies_llargues_s_ajusten_a_la_columna(self):
        """Es va escapar: el text s'ajustava a l'amplada de l'editor i no a la de la columna."""
        e = self.f.editor
        self.f.resize(1000, 600)
        self.f.show()
        e.posa_text("Paraula " * 200)
        for columna in (72, 40, 120):
            e.posa_columna(columna)
            self.app.processEvents()
            layout = e.document().firstBlock().layout()
            mes_ampla = max(layout.lineAt(i).naturalTextWidth() for i in range(layout.lineCount()))
            self.assertLessEqual(mes_ampla, e.viewport().width(), columna)
            self.assertGreater(layout.lineCount(), 1)
        self.assertFalse(e.horizontalScrollBar().isVisible())
        e.posa_columna(72)

    def test_la_columna_fa_els_caracters_demanats_amb_qualsevol_font(self):
        """Es va escapar: amb SF Pro Display la columna era tres vegades més ampla.

        La font declara una amplada mitjana (`xAvgCharWidth`) que no és la de les
        seves lletres, i la columna es calculava amb `averageCharWidth()`, que la
        llegeix tal qual. La font de prova té totes les lletres iguals i en declara
        el triple.
        """
        from PySide6.QtGui import QFont, QFontDatabase

        from proves.eines.font_prova import font

        id_font = QFontDatabase.addApplicationFontFromData(font("Noto Prova Ampla", mitjana=1500))
        self.assertNotEqual(id_font, -1)
        self.addCleanup(QFontDatabase.removeApplicationFont, id_font)
        e = self.f.editor
        original = QFont(e.font())
        self.addCleanup(e.posa_font, original)
        self.addCleanup(e.posa_columna, e.columna)
        self.f.resize(1400, 600)
        self.f.show()
        e.posa_font(QFont("Noto Prova Ampla", 12))
        self.assertGreater(e.fontMetrics().averageCharWidth(), 2 * e.fontMetrics().horizontalAdvance("n"))
        e.posa_text("Paraula " * 200)
        for columna in (40, 72):
            e.posa_columna(columna)
            self.app.processEvents()
            bloc = e.document().firstBlock()
            linia = bloc.layout().lineAt(0)
            caracters = len(bloc.text()[linia.textStart() : linia.textStart() + linia.textLength()])
            # Les línies es parteixen per paraules: la primera, de 8 caràcters amb
            # l'espai, omple la columna fins a 7 caràcters de la vora.
            self.assertLessEqual(caracters, columna, columna)
            self.assertGreater(caracters, columna - 8, columna)

    def test_maquina_escriure_salt_i_fixa(self):
        """Salt: s'escriu baixant i, passat el 80 %, el text puja i el cursor torna al mig."""
        from noto.ui.editor import FIXA, LIMIT_SALT, SALT

        e = self.f.editor
        self.f.show()
        self.f.resize(900, 600)
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        e.selectAll()
        e.insertPlainText("")
        e.posa_maquina_escriure(True, SALT)
        self.app.processEvents()
        alcada = e.viewport().height()
        posicions = []
        for i in range(80):
            QTest.keyClicks(e, f"Linia {i}")
            QTest.keyClick(e, Qt.Key.Key_Return)
            posicions.append(e.cursorRect().center().y())
        # mai per sota del límit, i comença a dalt (no al mig)
        self.assertLess(posicions[0], alcada * 0.25)
        self.assertTrue(all(y <= alcada * LIMIT_SALT + e.cursorRect().height() for y in posicions))
        # hi ha hagut salts: el cursor ha tornat cap al mig més d'una vegada
        salts = [b for a, b in zip(posicions, posicions[1:]) if b < a]
        self.assertGreaterEqual(len(salts), 2)
        for y in salts:
            self.assertLess(abs(y - alcada / 2), e.cursorRect().height() * 1.5)
        self.assertLess(len(salts), 40)
        # línia fixa: sempre al mig
        e.posa_maquina_escriure(True, FIXA)
        QTest.keyClicks(e, "Mes")
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertLess(abs(e.cursorRect().center().y() - alcada / 2), e.cursorRect().height())
        e.posa_maquina_escriure(False)
        e.document().setModified(False)

    def test_maquina_escriure_cicle_i_barra(self):
        """F10 (o un clic a la barra d'estat): clàssic → salt → fixa → clàssic."""
        from noto.ui.config import config
        from noto.ui.preferencies import Preferencies

        f = self.f
        f.prefs.maquina_escriure = False
        f.aplica_preferencies()
        self.assertEqual(f.b_maquina.text(), "clàssic")
        vistos = []
        for _i in range(3):
            f.a_maquina_mode.trigger()
            vistos.append((f.prefs.maquina_escriure, f.prefs.maquina_mode, f.b_maquina.text(),
                           f.a_maquina.isChecked(), f.editor.maquina_escriure, f.editor.maquina_mode))
        self.assertEqual(vistos, [
            (True, "salt", "salt", True, True, "salt"),
            (True, "fixa", "fixa", True, True, "fixa"),
            (False, "fixa", "clàssic", False, False, "fixa"),
        ])
        f.b_maquina.click()
        self.assertEqual((f.prefs.maquina_escriure, f.prefs.maquina_mode), (True, "salt"))
        self.assertEqual(Preferencies.llegeix().maquina_mode, "salt")
        # un valor desconegut al fitxer torna al per defecte
        config().setValue("editor/maquina_mode", "boja")
        self.assertEqual(Preferencies.llegeix().maquina_mode, "salt")
        f.prefs.maquina_escriure = False
        f.prefs.desa()
        f.aplica_preferencies()

    def test_enfocament_per_linia_mentre_s_escriu(self):
        e = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        e.selectAll()
        e.insertPlainText("Primer paràgraf.\nSegon paràgraf.\nTercer paràgraf.")
        e.posa_enfocament(True)

        def visibles():
            """El text que no queda atenuat."""
            text = e.text_cru()
            atenuat = set()
            for s in e.extraSelections():
                atenuat.update(range(s.cursor.selectionStart(), s.cursor.selectionEnd()))
            return "".join(c for i, c in enumerate(text) if i not in atenuat).strip()

        cursor = e.textCursor()
        cursor.setPosition(len("Primer paràgraf.\nSeg"))
        e.setTextCursor(cursor)
        self.assertEqual(visibles(), "Segon paràgraf.")
        # en escriure i fer Retorn, l'enfocament passa a la línia nova
        cursor.movePosition(cursor.MoveOperation.EndOfBlock)
        e.setTextCursor(cursor)
        QTest.keyClick(e, Qt.Key.Key_Return)
        QTest.keyClicks(e, "Nou")
        self.assertEqual(visibles(), "Nou")
        e.posa_enfocament(False)
        e.document().setModified(False)


    # -- cerca i substitució

    def cerca(self, text, substitueix=False):
        b = self.f.barra_cerca
        b.mostra(substitueix=substitueix)
        b.cerca.setText(text)
        return b

    def seleccionat(self):
        return self.f.editor.textCursor().selectedText()

    def test_cerca(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.f.editor.moveCursor(self.f.editor.textCursor().MoveOperation.Start)
        b = self.cerca("DOLOR")
        self.assertTrue(b.oberta)
        self.assertEqual(len(b.rangs), 2)  # dolor i dolore
        self.assertEqual(self.seleccionat(), "dolor")
        self.assertEqual(b.resultat.text(), "1 de 2")
        QTest.keyClick(b.cerca, Qt.Key.Key_Return)
        self.assertEqual(self.seleccionat(), "dolor")
        self.assertEqual(b.resultat.text(), "2 de 2")
        QTest.keyClick(b.cerca, Qt.Key.Key_Return)  # torna a començar
        self.assertEqual(b.resultat.text(), "1 de 2")
        QTest.keyClick(b.cerca, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(b.resultat.text(), "2 de 2")
        b.paraula.setChecked(True)
        self.assertEqual(len(b.rangs), 1)
        b.cerca.setText("prò")  # sense accents: la capçalera també és text
        b.paraula.setChecked(False)
        self.assertEqual(b.rangs and self.seleccionat(), "Prò")
        b.cerca.setText("res d'això")
        self.assertEqual(b.resultat.text(), "Cap")
        # Esc tanca la barra i treu els ressaltats
        self.f._escapa()
        self.assertFalse(b.oberta)
        self.assertEqual(self.f.editor.extraSelections(), [])

    def test_cerca_segueix_els_canvis(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        b = self.cerca("lorem")
        self.assertEqual(len(b.rangs), 1)
        self.escriu_al_final(" Lorem!")
        b._t_refes.timeout.emit()  # sense esperar el temporitzador
        self.assertEqual(len(b.rangs), 2)

    def test_substitueix(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.f.editor.moveCursor(self.f.editor.textCursor().MoveOperation.Start)
        b = self.cerca("dolor", substitueix=True)
        b.paraula.setChecked(True)
        b.substitucio.setText("dolç")
        QTest.keyClick(b.substitucio, Qt.Key.Key_Return)
        text = self.f.editor.text_cru()
        self.assertIn("ipsum dolç sit", text)
        self.assertIn("et dolore magna", text)
        # Totes alhora, i un sol Ctrl+Z ho desfà
        b.paraula.setChecked(False)
        b.cerca.setText("or")
        b.substitucio.setText("OR")
        n = len(b.rangs)
        self.assertGreater(n, 3)
        b.substitueix_tot()
        self.assertEqual(self.f.editor.text_cru().count("OR"), n)
        self.assertEqual(b.rangs and len(b.rangs), n)  # sense distingir majúscules, OR també és «or»
        self.f.editor.undo()
        self.assertIn("ipsum dolç sit", self.f.editor.text_cru())
        self.assertNotIn("OR", self.f.editor.text_cru())
        self.assertTrue(self.f.desa())
        self.assertIn("ipsum dolç sit", c.cami.read_text(encoding="utf-8"))

    def test_substitueix_en_un_capitol_tancat(self):
        c = self.capitol("20-dolor-sit.md")
        self.f.obre_element(c)
        b = self.cerca("voluptas", substitueix=True)
        b.substitucio.setText("x")
        QMessageBox.question = staticmethod(
            lambda *a, **k: self.missatges.append(a[1]) or QMessageBox.StandardButton.No
        )
        b.substitueix_tot()
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertIn("voluptas", self.f.editor.text_cru())

    def test_cerca_despres_d_un_emoji(self):
        # Qt compta les posicions en UTF-16: un emoji n'ocupa dues.
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.escriu_al_final("\nUn 🙂 i la paraula clau.")
        b = self.cerca("clau")
        self.assertEqual(self.seleccionat(), "clau")


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class CopiesEnConflicte(BaseFinestra):
    nom_copia = "10-lorem-ipsum (conflicted copy 2026-11-20 135948).md"

    def prepara(self):
        original = self.projecte / "manuscrit" / "10-lorem-ipsum.md"
        self.copia = original.with_name(self.nom_copia)
        self.copia.write_bytes(original.read_bytes() + b"Altra maquina.\n")

    def item_copia(self):
        return self.f._items[id(self.f.projecte.conflictes[0])]

    def test_avis_i_grup_a_l_arbre(self):
        self.assertEqual(self.missatges, ["Conflictes de sincronització"])
        item = self.item_copia()
        self.assertEqual(item.text(0), self.nom_copia)
        self.assertEqual(item.parent().text(0), "⚠ Còpies en conflicte")

    def test_nomes_lectura(self):
        self.f._item_activat(self.item_copia())
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertEqual(self.f.l_estat.text(), "⚠ còpia en conflicte")
        QTest.keyClicks(self.f.editor, "x")
        self.assertNotIn("x" + "Altra", self.f.editor.text_cru())
        self.assertEqual(self.missatges, ["Conflictes de sincronització"])  # cap diàleg més
        self.assertEqual(self.item_copia().text(0), self.nom_copia)

    def test_retira(self):
        self.f._item_activat(self.item_copia())
        self.assertTrue(self.f.a_retira_conflicte.isEnabled())
        self.assertTrue(self.f.retira_conflicte())
        self.assertFalse(self.copia.exists())
        self.assertEqual(len([p for p in (self.projecte / ".paperera").iterdir() if "conflicted copy" in p.name]), 1)
        self.assertEqual(self.f.element.cami.name, "10-lorem-ipsum.md")
        self.assertFalse(self.f.a_retira_conflicte.isEnabled())
        noms = [self.f.arbre.topLevelItem(i).text(0) for i in range(self.f.arbre.topLevelItemCount())]
        self.assertNotIn("⚠ Còpies en conflicte", noms)

    def test_copia_nova_mentre_s_escriu(self):
        c = self.capitol("30-consectetur.md")
        self.f.obre_element(c)
        nova = c.cami.with_name("30-consectetur.sync-conflict-20261120-140000-ABCDEF7.md")
        nova.write_bytes(c.cami.read_bytes())
        self.f.comprova_canvis_externs()
        self.assertIn(nova, [x.cami for x in self.f.projecte.conflictes])
        self.assertEqual(self.item_copia().parent().text(1), "2")


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class GestioDelProjecte(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.titols = []
        self.f.demana_titol = lambda *a: self.titols.pop(0) if self.titols else None

    def noms_arbre(self):
        m = self.f.arbre.manuscrit()
        return [m.child(i).data(0, ROL_ELEMENT).cami.name for i in range(m.childCount())]

    def selecciona(self, element):
        self.f.arbre.setCurrentItem(self.f._items[id(element)])

    def test_capitol_nou_despres_del_seleccionat(self):
        self.selecciona(self.capitol("10-lorem-ipsum.md"))
        self.titols = ["L'arribada"]
        c = self.f.nou_capitol()
        self.assertEqual(c.cami.name, "15-l-arribada.md")
        self.assertIs(self.f.element, c)
        self.assertEqual(self.noms_arbre()[2], "15-l-arribada.md")
        self.assertIs(self.f.arbre.currentItem(), self.f._items[id(c)])
        self.escriu_al_final("Hola")
        self.assertTrue(self.f.desa())
        self.assertTrue(c.cami.read_text(encoding="utf-8").endswith("Hola"))

    def test_capitol_nou_cancel_lat(self):
        abans = self.bytes_()
        self.assertIsNone(self.f.nou_capitol())
        self.assertEqual(self.bytes_(), abans)

    def test_canvia_el_titol_del_document_obert_amb_canvis(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final("Afegit")
        self.titols = ["Títol nou"]
        self.assertTrue(self.f.canvia_titol())
        text = c.cami.read_text(encoding="utf-8")
        self.assertIn("titol: Títol nou", text)
        self.assertTrue(text.endswith("Afegit"))  # primer s'ha desat el que s'escrivia
        self.assertIn("titol: Títol nou", self.f.editor.text_cru())
        self.assertFalse(self.f.editor.document().isModified())
        self.assertTrue(self.f._items[id(c)].text(0).startswith("Títol nou"))
        self.assertTrue(self.f.windowTitle().startswith("Títol nou"))

    def test_canvia_el_titol_d_un_tancat_demana_permis(self):
        c = self.capitol("20-dolor-sit.md")
        self.selecciona(c)
        self.titols = ["Un altre"]
        self.assertTrue(self.f.canvia_titol())
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertTrue(c.tancat)
        self.assertEqual(c.titol, "Un altre")

    def test_mou_arrossegant_i_amb_el_teclat(self):
        obert = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(obert)
        darrer = self.capitol("40-sense-capcalera.md")
        self.assertTrue(self.f.mou_capitol(darrer, 0))
        self.assertEqual(self.noms_arbre(), [
            "10-sense-capcalera.md", "20-proleg.md", "30-lorem-ipsum.md", "40-dolor-sit.md", "50-consectetur.md",
        ])
        self.assertIs(self.f.element, obert)
        self.assertIn(str(obert.cami), self.f._vigilant.files())
        self.escriu_al_final("x")
        self.assertTrue(self.f.desa())
        self.assertTrue((self.projecte / "manuscrit" / "30-lorem-ipsum.md").read_text(encoding="utf-8").endswith("x"))
        self.assertFalse((self.projecte / "manuscrit" / "10-lorem-ipsum.md").exists())
        self.selecciona(obert)
        self.assertTrue(self.f.mou_capitol_pas(-1))
        self.assertEqual(self.noms_arbre()[1], "20-lorem-ipsum.md")
        self.selecciona(self.f.projecte.capitols[0])
        self.assertFalse(self.f.mou_capitol_pas(-1))

    def test_on_es_deixa_en_arrossegar(self):
        from PySide6.QtWidgets import QAbstractItemView
        P = QAbstractItemView.DropIndicatorPosition
        a = self.f.arbre
        m = a.manuscrit()
        primer, tercer = m.child(0), m.child(2)
        self.assertEqual(a.posicio_per_deixar(primer, tercer, P.BelowItem), 2)
        self.assertEqual(a.posicio_per_deixar(primer, tercer, P.AboveItem), 1)
        self.assertEqual(a.posicio_per_deixar(tercer, primer, P.AboveItem), 0)
        self.assertEqual(a.posicio_per_deixar(primer, m, P.OnItem), 4)
        escena = m.child(1).child(0)  # una escena de 10-lorem-ipsum: com deixar-lo després del capítol
        self.assertEqual(a.posicio_per_deixar(m.child(4), escena, P.OnItem), 2)
        grup = a.topLevelItem(1)
        self.assertIsNone(a.posicio_per_deixar(primer, grup, P.OnItem))
        self.assertIsNone(a.posicio_per_deixar(grup.child(0), primer, P.BelowItem))
        self.assertFalse(primer.flags() & Qt.ItemFlag.ItemIsDropEnabled)
        self.assertTrue(primer.flags() & Qt.ItemFlag.ItemIsDragEnabled)
        self.assertFalse(grup.child(0).flags() & Qt.ItemFlag.ItemIsDragEnabled)

    def test_retira_el_document_obert(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.assertTrue(self.f.retira_element())
        self.assertEqual(self.missatges, ["Mou a la paperera"])
        self.assertFalse(c.cami.exists())
        self.assertEqual([p.name[16:] for p in (self.projecte / ".paperera").iterdir() if "lorem" in p.name],
                         ["10-lorem-ipsum.md"])
        self.assertNotIn("10-lorem-ipsum.md", self.noms_arbre())
        self.assertEqual(self.f.element.cami.name, "20-dolor-sit.md")  # el següent
        self.assertIs(self.f.arbre.currentItem(), self.f._items[id(self.f.element)])
        self.assertEqual(self.f.arbre.manuscrit().text(1), str(self.f.projecte.paraules))

    def test_en_retirar_l_arbre_es_queda_al_grup(self):
        obert = self.f.element
        for obre in (False, True):  # una fitxa que no és oberta i, després, l'oberta
            grup = "personatges" if obre else "llocs"
            while fitxes := list(self.f.projecte.grups[grup]):
                fitxa = fitxes[-1] if len(fitxes) > 2 else fitxes[0]
                if obre:
                    self.f.obre_element(fitxa)
                self.f.arbre.setCurrentItem(self.f._items[id(fitxa)])
                self.f.arbre.setFocus()
                self.assertTrue(self.f.retira_element())
                actual = self.f.arbre.currentItem()
                if len(fitxes) > 1:
                    vei = fitxes[-2] if fitxa is fitxes[-1] else fitxes[1]
                    self.assertIs(actual, self.f._items[id(vei)])
                    self.assertIs(self.f.element, vei if obre else obert)
                else:
                    self.assertEqual(actual.text(0), grup.capitalize())  # s'ha quedat buit
                self.assertIs(self.f.focusWidget(), self.f.arbre)

    def test_fitxa_nova_al_grup_seleccionat(self):
        grup = next(self.f.arbre.topLevelItem(i) for i in range(self.f.arbre.topLevelItemCount())
                    if self.f.arbre.topLevelItem(i).text(0) == "Llocs")
        self.f.arbre.setCurrentItem(grup)
        self.titols = ["La font vella"]
        f = self.f.nova_fitxa()
        self.assertEqual(f.relatiu, "llocs/la-font-vella.md")
        self.assertIs(self.f.element, f)
        self.assertIs(self.f.projecte.resol("la font vella"), f)

    def test_fitxa_nova_demana_el_grup(self):
        self.f.demana_grup = lambda grups, actual: "objectes"
        self.titols = ["La clau"]
        f = self.f.nova_fitxa()
        self.assertEqual(f.relatiu, "objectes/la-clau.md")
        noms = [self.f.arbre.topLevelItem(i).text(0) for i in range(self.f.arbre.topLevelItemCount())]
        self.assertIn("Objectes", noms)

    def test_demana_grup_torna_la_carpeta(self):
        from PySide6.QtWidgets import QInputDialog
        original = QInputDialog.getItem
        try:
            QInputDialog.getItem = staticmethod(lambda *a, **k: ("Personatges", True))
            self.assertEqual(self.f.demana_grup(["personatges", "llocs"], None), "personatges")
            QInputDialog.getItem = staticmethod(lambda *a, **k: ("Objectes", True))
            self.assertEqual(self.f.demana_grup(["personatges", "llocs"], None), "Objectes")
        finally:
            QInputDialog.getItem = original

    def test_ordre_i_noms_dels_grups(self):
        noms = [self.f.arbre.topLevelItem(i).text(0) for i in range(self.f.arbre.topLevelItemCount())]
        self.assertEqual(noms[:5], ["Manuscrit", "Personatges", "Llocs", "Notes", "Recerca"])

    def test_edita_plantilla(self):
        cami = self.projecte / "plantilles" / "personatge.md"
        self.assertFalse(cami.exists())
        self.assertEqual([a.text() for a in (self.f._omple_menu_plantilles() or self.f.m_plantilles.actions())],
                         ["Capítol", "Personatge", "Lloc", "Nota", "Idea", "Recerca"])
        p = self.f.edita_plantilla("personatges")
        self.assertIs(self.f.element, p)
        self.assertTrue(cami.is_file())
        self.assertIn("{{titol}}", self.f.editor.toPlainText())
        self.assertIn("Plantilla plantilles/personatge.md", self.f.windowTitle())
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.f.editor.insertPlainText("## Notes\n")
        self.assertTrue(self.f.desa())
        self.assertNotIn("plantilles", self.f.projecte.grups)
        self.titols = ["Joan Mas"]
        self.f.demana_grup = lambda grups, actual: "personatges"
        self.f.arbre.setCurrentItem(None)
        f = self.f.nova_fitxa()
        self.assertTrue(f.cami.read_text(encoding="utf-8").endswith("## Notes\n"))

    def test_aplica_una_plantilla_a_la_fitxa_oberta(self):
        """§19 quater: les dels grups; l'id es conserva i sense valors perduts no es pregunta."""
        self.titols = ["Joan Mas"]
        self.f.demana_grup = lambda grups, actual: "notes"
        self.f.arbre.setCurrentItem(None)
        fitxa = self.f.nova_fitxa()
        self.assertTrue(self.f.m_aplica_plantilla.isEnabled())
        self.assertIn(self.f.m_aplica_plantilla.menuAction(),
                      self.f.editor.menu_contextual(self.f.editor.rect().center()).actions())
        self.f._omple_menu_aplica_plantilla()
        self.assertEqual([a.text() for a in self.f.m_aplica_plantilla.actions()],
                         ["Personatge", "Lloc", "Nota", "Idea"])
        id_ = fitxa.capcalera.text_de("id")
        perduts = []
        self.f.pregunta_aplica_plantilla = lambda nom, p: perduts.extend(c for c, _v in p) or True
        self.assertTrue(self.f.aplica_plantilla("personatges"))
        self.assertEqual(perduts, ["tipus", "creada"])
        self.assertTrue(self.f.desa())
        text = fitxa.cami.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(f"---\nid: {id_}\ntipus: personatge\n"), text)
        self.assertEqual(text.count("# Joan Mas\n"), 1)
        self.assertIn("## Relacions", text)
        self.assertFalse(self.f.aplica_plantilla("personatges"))  # ja la segueix
        self.f.obre_element(self.f.projecte.capitols[0])  # un capítol, no
        self.assertFalse(self.f.m_aplica_plantilla.isEnabled())

    def test_barra_eines(self):
        ids = list(self.f.botons_barra)
        self.assertEqual(ids[0], "arbre")  # els laterals, a cada extrem
        self.assertEqual(ids[-1], "metadades")
        self.assertEqual(ids[1:4], ["enrere", "endavant", "nou_capitol"])
        self.assertNotIn("tanca_document", ids)  # és a la barra del document, al menú Fitxer i al botó dret
        for id_ in ids:
            a = self.f.accions[id_]
            self.assertFalse(a.icon().isNull(), id_)
            boto = self.f.botons_barra[id_]
            self.assertFalse(boto.icon().isNull(), id_)
            self.assertIs(boto.defaultAction(), a)
            S = Qt.ToolButtonStyle
            self.assertEqual(boto.toolButtonStyle(), S.ToolButtonTextBesideIcon if id_ == "taula" else S.ToolButtonIconOnly)
        self.assertEqual(self.f.botons_barra["taula"].text(), "Taula")  # el menú diu «Taula de resultats»
        self.assertIn("Taula de resultats", self.f.accions["taula"].toolTip())
        self.assertIn("Ctrl+N", self.f.accions["nou_capitol"].toolTip())
        self.assertIn("Crea un capítol", self.f.accions["nou_capitol"].toolTip())
        self.assertIn("F8", self.f.accions["arbre"].toolTip())
        grups = [[b.objectName()[6:] for b in m.findChildren(QToolButton)] for m in self.f._grups_barra]
        self.assertEqual(grups, [["arbre"], ["enrere", "endavant"], ["nou_capitol", "nova_fitxa", "nova_idea"], ["cerca", "cerca_projecte", "paleta"],
                                 ["outliner", "concentracio", "consulta"], ["desa_composicio", "restaura_composicio"], ["envia_copia_correu"],
                             ["maquina_escriure", "enfocament"], ["corrector", "tria_idioma"], ["taula", "tasques"], ["metadades"]])
        self.assertEqual([m.toolTip() for m in self.f._grups_barra][1:8], ["Navega", "Crea", "Troba", "Vista", "Composició", "Còpia per correu", "Escriptura"])
        self.f.accions["concentracio"].trigger()
        self.assertFalse(self.f.barra.isVisible())
        self.f.accions["concentracio"].trigger()
        self.assertEqual(self.f.barra.isVisible(), self.f.a_barra.isChecked())
        self.f.a_barra.trigger()
        self.assertFalse(self.f.barra.isVisibleTo(self.f))
        self.f.a_barra.trigger()

    def dialeg_barra(self):
        from noto.ui.preferencies import DialegPreferencies

        accions = [(i, a.text(), self.f.dreceres_defecte[i]) for i, a in self.f.accions.items()]
        return DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte, self.f, self.f._vista_previa, accions)

    def test_personalitza_la_barra(self):
        from noto.ui.barra import BARRA_PER_DEFECTE
        from noto.ui.preferencies import Preferencies

        self.addCleanup(lambda: Preferencies().desa())
        de_fabrica = list(self.f.botons_barra)
        d = self.dialeg_barra()
        b = d.barra
        self.assertEqual((b.ids(), b.accions(), b.amb_text()), (list(BARRA_PER_DEFECTE), "", "taula"))
        self.assertTrue(b.falten.isHidden())
        # Treu l'arbre i posa, després del que queda triat, una acció sense icona i una que en té al menú.
        b.llista.setCurrentRow(0)
        b.treu()
        self.assertIn("Arbre", b.falten.text())
        b.llista.setCurrentRow(b.ids().index("taula"))
        b.filtre.setText("negreta")
        visibles = [b.disponibles.item(i) for i in range(b.disponibles.count()) if not b.disponibles.item(i).isHidden()]
        self.assertEqual([i.text() for i in visibles], ["Negreta"])  # sense la pista del menú
        visibles[0].setSelected(True)
        b.afegeix()
        b._insereix(["retira"])
        self.assertEqual(b.ids()[-6:], ["taula", "negreta", "retira", "tasques", ">", "metadades"])
        b.mou(-1)
        self.assertEqual(b.ids()[-6:], ["taula", "retira", "negreta", "tasques", ">", "metadades"])
        b.llista.item(b.ids().index("consulta")).setCheckState(Qt.CheckState.Checked)
        self.assertEqual(b.amb_text(), "consulta, taula")
        # Es veu a la barra abans d'acceptar.
        S = Qt.ToolButtonStyle
        botons = self.f.botons_barra
        self.assertNotIn("arbre", botons)
        self.assertEqual(botons["consulta"].toolButtonStyle(), S.ToolButtonTextBesideIcon)
        self.assertEqual((botons["negreta"].toolButtonStyle(), botons["negreta"].text()), (S.ToolButtonTextOnly, "Negreta"))
        self.assertIsNot(botons["retira"].defaultAction(), self.f.accions["retira"])
        self.assertTrue(self.f.accions["retira"].isIconVisibleInMenu())  # al menú, com sempre
        # Cancel·lat, torna la d'abans; acceptat, es desa i es llegeix igual.
        noves = d.valors()
        self.f.aplica_preferencies()
        self.assertEqual(list(self.f.botons_barra), de_fabrica)
        noves.desa()
        llegides = Preferencies.llegeix()
        self.assertEqual((llegides.barra_accions, llegides.barra_amb_text), (noves.barra_accions, noves.barra_amb_text))
        self.f.prefs = llegides
        self.f.aplica_preferencies()
        self.assertEqual(list(self.f.botons_barra)[-4:], ["retira", "negreta", "tasques", "metadades"])
        self.assertEqual(self.dialeg_barra().valors().barra_accions, noves.barra_accions)
        # La de fàbrica es treu del fitxer.
        d = self.dialeg_barra()
        d.barra.fabrica()
        self.assertEqual(d.valors().barra_accions, "")
        self.assertEqual(list(self.f.botons_barra), de_fabrica)

    def test_boto_afegit_a_la_barra_fa_l_accio(self):
        self.f.prefs.barra_accions = "arbre, |, numeros_linia, no_existeix, arbre"
        self.f.aplica_preferencies()
        self.assertEqual(list(self.f.botons_barra), ["arbre", "numeros_linia"])
        boto, original = self.f.botons_barra["numeros_linia"], self.f.accions["numeros_linia"]
        abans = original.isChecked()
        boto.click()
        QApplication.processEvents()
        self.assertEqual((original.isChecked(), boto.isChecked()), (not abans, not abans))
        original.trigger()  # des del menú: el botó ho segueix
        self.assertEqual(self.f.botons_barra["numeros_linia"].isChecked(), abans)
        self.f.prefs.barra_accions = ""
        self.f.aplica_preferencies()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        original.trigger()  # el representant ja no hi és
        original.trigger()

    def test_personalitza_obre_la_pestanya(self):
        from unittest import mock
        from noto.ui.preferencies import DialegPreferencies

        vistes = []

        def exec_(dialeg):
            vistes.append(dialeg.pestanyes.currentWidget() is dialeg.barra)
            return DialegPreferencies.DialogCode.Rejected

        with mock.patch.object(DialegPreferencies, "exec", exec_):
            self.f.accions["personalitza_barra"].trigger()
            self.f.accions["preferencies"].trigger()
        self.assertEqual(vistes, [True, False])

    def test_icones_del_color_del_tema(self):
        from PySide6.QtGui import QPalette

        def lluminositat():
            imatge = self.f.accions["cerca"].icon().pixmap(48, 48).toImage()
            colors = [imatge.pixelColor(x, y) for x in range(48) for y in range(48)]
            return max((c for c in colors if c.alpha() > 200), key=lambda c: c.alpha()).lightness()

        try:
            self.f._canvia_preferencia("tema", "fosc")
            fons = QApplication.palette().color(QPalette.ColorRole.Button).lightness()
            self.assertGreater(lluminositat(), fons + 100)
            self.f._canvia_preferencia("tema", "clar")
            fons = QApplication.palette().color(QPalette.ColorRole.Button).lightness()
            self.assertLess(lluminositat(), fons - 100)
        finally:
            self.f._canvia_preferencia("tema", "sistema")
        self.f.a_barra.trigger()

    def test_accions_al_menu_i_a_la_paleta(self):
        for id_ in ("dades_projecte", "nou_capitol", "nova_fitxa", "canvia_titol", "mou_amunt", "mou_avall", "retira",
                    "nou_projecte", "projectes", "preferit"):
            self.assertTrue(self.f.accions[id_].isEnabled(), id_)
        titols = [e.titol for e in self.f._entrades_accions()]
        self.assertIn("Capítol nou…", titols)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class Projectes(BaseFinestra):
    def test_llista_de_recents_i_preferits(self):
        from PySide6.QtCore import QSettings
        from noto.ui.projectes import LlistaProjectes
        cfg = QSettings(str(self.tmp / "prova.ini"), QSettings.Format.IniFormat)
        l = LlistaProjectes(cfg)
        self.assertEqual(l.recents, [])
        l.obert(self.tmp / "a")
        self.assertEqual(LlistaProjectes(cfg).recents, [str(self.tmp / "a")])  # un sol element
        l.obert(self.tmp / "b")
        l.obert(self.tmp / "a")
        self.assertEqual(l.recents, [str(self.tmp / "a"), str(self.tmp / "b")])
        l.posa_preferit(self.tmp / "b", True)
        self.assertTrue(l.es_preferit(self.tmp / "b"))
        self.assertEqual(LlistaProjectes(cfg).preferits, [str(self.tmp / "b")])
        l.treu(self.tmp / "b")
        self.assertEqual((l.recents, l.preferits), ([str(self.tmp / "a")], []))
        self.assertEqual(l.descriu(str(self.projecte)), ("Lorem ipsum", True))
        self.assertEqual(l.descriu(str(self.tmp / "no")), ("no", False))

    def test_el_projecte_obert_va_als_recents(self):
        self.assertEqual(self.f.projectes.recents[0], str(self.projecte))
        self.assertFalse(self.f.a_preferit.isChecked())
        self.f.a_preferit.trigger()
        self.assertTrue(self.f.projectes.es_preferit(self.projecte))

    def test_projecte_nou(self):
        pare = self.tmp / "llibres"
        self.f.demana_nou_projecte = lambda: (pare, "El llibre nou", "Anna", "ca")
        self.assertTrue(self.f.nou_projecte())
        arrel = pare / "el-llibre-nou"
        self.assertEqual(self.f.projecte.arrel, arrel)
        self.assertEqual(self.f.projecte.titol, "El llibre nou")
        self.assertEqual(self.f.element.cami, arrel / "manuscrit" / "10-capitol-1.md")
        self.assertEqual(self.f.projectes.recents[:2], [str(arrel), str(self.projecte)])
        self.assertEqual(self.f.carpeta_per_a_projectes_nous(), pare)

    def test_dialeg(self):
        from noto.ui.projectes import OBRE, DialegProjectes
        altre = self.tmp / "altre"
        altre.mkdir()
        self.f.projectes.obert(altre)  # ja no és un projecte
        self.f.projectes.posa_preferit(self.projecte, True)
        d = self.f.mostra_projectes()
        noms = [d.arbre.topLevelItem(i).text(0) for i in range(d.arbre.topLevelItemCount())]
        self.assertEqual(noms, ["Preferits", "★ Lorem ipsum", "Recents", "altre  (no es troba)"])
        self.assertEqual(d.cami_seleccionat(), str(self.projecte))
        d.filtre.setText("altr")
        self.assertEqual(d.cami_seleccionat(), str(altre))
        self.assertFalse(d.b_obre.isEnabled())
        d.b_treu.click()
        self.assertNotIn(str(altre), self.f.projectes.recents)
        d.filtre.setText("lorem")
        d.b_obre.click()
        self.assertEqual((d.accio, d.cami), (OBRE, self.projecte))
        d.close()

    def test_paleta_amb_projectes(self):
        altre = self.tmp / "altre"
        import shutil
        shutil.copytree(self.projecte, altre)
        self.f.projectes.obert(altre)
        entrades = self.f._entrades_projectes()
        self.assertEqual([e.detall for e in entrades], [str(altre)])

    def test_selector_de_projectes_a_la_barra_d_estat(self):
        import shutil
        altre, perdut = self.tmp / "altre", self.tmp / "perdut"
        shutil.copytree(self.projecte, altre)
        f, b = self.f, self.f.barra_estat
        for cami in f.projectes.preferits + f.projectes.recents:  # els de les altres proves
            f.projectes.treu(cami)
        f.projectes.obert(self.projecte)
        f.projectes.obert(altre)
        f.projectes.obert(perdut)
        f.projectes.posa_preferit(altre, True)

        def entrades():
            f.m_projectes.aboutToShow.emit()
            return [a for a in f.m_projectes.actions() if not a.isSeparator()]
        self.assertIs(b.projecte.menu(), f.m_projectes)
        self.assertEqual(b.projecte.text(), "Lorem ipsum")
        llista = entrades()
        self.assertEqual([a.text() for a in llista[:3]], ["★ Lorem ipsum", "perdut  (no es troba)", "Lorem ipsum"])
        self.assertEqual([a.toolTip() for a in llista[:3]], [str(altre), str(perdut), str(self.projecte)])
        self.assertEqual([a.isChecked() for a in llista[:3]], [False, False, True])
        self.assertFalse(llista[1].isEnabled())
        self.assertEqual(llista[3:], [f.accions[i] for i in ("projectes", "obre_projecte", "nou_projecte")])
        obert = f.projecte
        llista[2].trigger()  # ja és obert
        self.assertIs(f.projecte, obert)
        entrades()[0].trigger()
        self.assertEqual(f.projecte.arrel, altre)
        self.assertIn(str(altre), b.projecte.toolTip())
        self.assertTrue(entrades()[0].isChecked())
        self.assertTrue(f.tanca_projecte())
        self.assertEqual(b.projecte.text(), "Cap projecte")
        self.assertTrue(b.composicio.isHidden())
        self.assertFalse(any(a.isChecked() for a in entrades()))

    def test_els_missatges_no_tapen_els_selectors(self):
        f, b = self.f, self.f.barra_estat
        f.resize(1000, 600)
        f.show()
        b.showMessage("Un missatge " * 40)
        self.app.processEvents()
        self.assertTrue(b.projecte.isVisible() and b.composicio.isVisible())
        self.assertEqual(b.missatge.text(), b.currentMessage())
        self.assertEqual(b.missatge.toolTip(), b.currentMessage())  # no hi cap
        self.assertLessEqual(f.width(), 1000)
        b.clearMessage()
        self.assertEqual((b.missatge.text(), b.missatge.toolTip()), ("", ""))


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class PanellDeMetadades(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()  # el panell només s'omple si es veu
        self.p = self.f.panell
        self.c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(self.c)

    def cursor_a(self, text):
        pos = self.f.editor.text_cru().index(text)
        cursor = self.f.editor.textCursor()
        cursor.setPosition(pos)
        self.f.editor.setTextCursor(cursor)
        self.f.actualitza_panell()

    def escriu_camp(self, w, text):
        if hasattr(w, "lineEdit"):  # POV i lloc: desplegables on també s'escriu
            w = w.lineEdit()
        w.setFocus()
        w.selectAll()
        if text:
            QTest.keyClicks(w, text)
        else:
            QTest.keyClick(w, Qt.Key.Key_Backspace)
        QTest.keyClick(w, Qt.Key.Key_Return)

    def test_mostra_el_capitol_i_l_escena_del_cursor(self):
        self.assertEqual(self.p.c["pov"].currentText(), "Anna")
        self.assertEqual(self.p.c["personatges"].text(), "Anna, Neus")
        self.assertEqual(self.p.c["objectiu"].value(), 4000)
        self.assertRegex(self.p.c_progres.text(), r"de 4\D?000 paraules")
        self.assertFalse(self.p.g_escena.isVisible())  # el cursor és al principi
        self.cursor_a("Duis aute")
        self.assertEqual(self.p.escena, 1)
        self.assertTrue(self.p.e_titol.text().startswith("Consectetur"))
        self.assertEqual(self.p.e["pov"].currentText(), "")
        self.assertEqual(self.p.e["pov"].lineEdit().placeholderText(), "Anna")  # heretat del capítol
        self.assertEqual(self.p.e["sinopsi"].toPlainText(), "Una escena sense pov propi")
        self.cursor_a("Lorem ipsum dolor sit amet, consectetur")
        self.assertEqual(self.p.escena, 0)
        self.assertEqual(self.p.e["pov"].currentText(), "Neus")

    def test_canvi_al_capitol_es_desa_i_es_pot_desfer(self):
        abans = self.c.cami.read_bytes()
        self.escriu_camp(self.p.c["pov"], "Neus")
        text = self.c.cami.read_text(encoding="utf-8")
        self.assertIn("pov: Neus\n", text)
        self.assertEqual(len(text.splitlines()), len(abans.decode().splitlines()))
        self.assertIn("pov: Neus", self.f.editor.text_cru())
        self.assertFalse(self.f.editor.document().isModified())
        self.f.editor.undo()
        self.assertIn("pov: Anna", self.f.editor.text_cru())
        self.assertTrue(self.f.desa())
        self.assertEqual(self.c.cami.read_bytes(), abans)

    def test_el_cursor_no_es_mou(self):
        self.cursor_a("exercitation")
        pos = self.f.editor.textCursor().position()
        self.escriu_camp(self.p.c["lloc"], "El pou")
        nou = self.f.editor.text_cru().index("exercitation")
        self.assertEqual(self.f.editor.textCursor().position(), nou)
        self.assertEqual(nou, pos - len("Mas Roig") + len("El pou"))

    def test_canvi_a_l_escena(self):
        self.cursor_a("Duis aute")
        self.escriu_camp(self.p.e["pov"], "Neus")
        self.assertIn("<!-- personatges: Anna, Neus; sinopsi: Una escena sense pov propi; pov: Neus -->",
                      self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.p.escena, 1)
        self.assertEqual(self.p.e["pov"].currentText(), "Neus")

    def test_estat_amb_la_llista_del_projecte(self):
        w = self.p.c["estat"]
        self.assertFalse(w.isEditable())  # es tria: no s'hi escriu
        self.assertEqual([w.itemText(i) for i in range(w.count())], ["Sense estat", "esborrany", "revisat", "final"])
        w.setCurrentIndex(3)
        w.activated.emit(3)
        self.assertIn("estat: final\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertIn("estat final", self.f._items[id(self.c)].toolTip(0).replace(":", ""))
        w.setCurrentIndex(0)
        w.activated.emit(0)
        self.assertNotIn("\nestat:", self.c.cami.read_text(encoding="utf-8").split("---")[1])

    def test_un_estat_que_no_es_a_la_llista(self):
        """Es conserva i es diu, i en triar-ne un altre deixa de sortir."""
        w, avis = self.p.c["estat"], self.p.avisos[("capitol", "estat")]
        self.assertFalse(avis.isVisibleTo(self.p))
        self.f.aplica_metadada("capitol", "estat", "a mitges")
        self.f.actualitza_panell()
        self.assertEqual((w.valor(), w.currentText()), ("a mitges", "a mitges (no és a la llista)"))
        self.assertTrue(avis.isVisibleTo(self.p))
        obertes = []
        self.f.demana_dades_projecte = lambda: obertes.append(1)
        avis.linkActivated.emit("estats")
        self.assertEqual(obertes, [1])
        w.setCurrentIndex(1)
        w.activated.emit(1)
        self.assertIn("estat: esborrany\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(w.count(), 4)
        self.assertFalse(avis.isVisibleTo(self.p))

    def test_l_estat_de_l_escena(self):
        self.f.aplica_metadada("capitol", "estat", "revisat")
        self.cursor_a("Duis aute")
        w = self.p.e["estat"]
        self.assertEqual((w.valor(), w.currentText()), ("", "El del capítol: revisat"))
        w.setCurrentIndex(3)
        w.activated.emit(3)
        self.assertIn("estat: final -->", self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(w.valor(), "final")

    def test_la_roda_no_canvia_l_estat(self):
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        w = self.p.c["estat"]
        abans = w.valor()
        for d in (120, -120):
            QApplication.sendEvent(w, QWheelEvent(
                QPointF(5, 5), QPointF(w.mapToGlobal(QPoint(5, 5))), QPoint(), QPoint(0, d), Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
        self.assertEqual(w.valor(), abans)

    def test_sense_llista_d_estats_els_de_fabrica(self):
        self.f.projecte.capcalera.treu("estats")
        self.f.actualitza_panell()
        self.assertEqual(self.p.c["estat"].count(), 4)

    # -- a l'editor (§6 quater)

    def _subratllats(self):
        """Els trossos subratllats de les línies amb un estat."""
        trossos, bloc = [], self.f.editor.document().firstBlock()
        while bloc.isValid():
            if "estat:" in bloc.text():
                trossos += [bloc.text()[r.start:r.start + r.length] for r in bloc.layout().formats()
                            if r.format.underlineStyle() != r.format.UnderlineStyle.NoUnderline]
            bloc = bloc.next()
        return trossos

    def test_l_editor_subratlla_l_estat_que_no_es_a_la_llista(self):
        self.f.aplica_metadada("capitol", "estat", "final")
        self.f.aplica_metadada(1, "estat", "revisat")
        self.assertEqual(self._subratllats(), [])
        self.f.aplica_metadada("capitol", "estat", "a mitges")
        self.f.aplica_metadada(1, "estat", "un altre")
        self.assertEqual(self._subratllats(), ["a mitges", "un altre"])
        self.f.demana_dades_projecte = lambda: ({}, ["esborrany", "a mitges", "un altre", "final"], {})
        self.assertTrue(self.f.dades_projecte())
        self.assertEqual(self._subratllats(), [])

    def test_l_editor_proposa_els_estats(self):
        self.f.editor.posa_plega_capcalera(False)
        self.f.aplica_metadada("capitol", "estat", "final")
        self.f.aplica_metadada(1, "estat", "final")
        e = self.f.editor
        for abans, triat in (("\nestat: ", "estat: esborrany"), ("; estat: ", "; estat: esborrany -->")):
            text = e.text_cru()
            cursor = e.textCursor()
            cursor.setPosition(text.index(abans) + len(abans))
            e.setTextCursor(cursor)
            self.assertTrue(e.obre_valors())
            l = e.llista_suggeriments
            self.assertEqual([l.item(i).text() or l.item(i).data(Qt.ItemDataRole.UserRole).nom
                              for i in range(l.count())], ["esborrany", "revisat", "final"])
            QTest.keyClick(e, Qt.Key.Key_Down)
            QTest.keyClick(e, Qt.Key.Key_Return)
            self.assertTrue(e.textCursor().block().text().endswith(triat), e.textCursor().block().text())
        self.assertEqual(self.f.suggeriments_valor("pov", ""), ([], False))

    def test_valor_no_valid(self):
        abans = self.c.cami.read_bytes()
        self.escriu_camp(self.p.c["data"], "ahir")
        self.assertEqual(self.c.cami.read_bytes(), abans)
        self.assertIn("No s'ha canviat", self.f.statusBar().currentMessage())
        self.assertEqual(self.p.c["data"].text(), "1936-07-18")

    def test_buidar_treu_la_clau(self):
        self.escriu_camp(self.p.c["lloc"], "")
        self.assertNotIn("\nlloc:", self.c.cami.read_text(encoding="utf-8"))  # la de la capçalera; la de l'escena es queda

    def test_sinopsi_en_sortir(self):
        w = self.p.c["sinopsi"]
        w.setFocus()
        w.selectAll()
        w.insertPlainText("Una\nsinopsi nova")
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QFocusEvent
        QApplication.sendEvent(w, QFocusEvent(QEvent.Type.FocusOut))  # sense pantalla, el focus no surt sol
        self.assertIn("sinopsi: Una ¶ sinopsi nova\n", self.c.cami.read_text(encoding="utf-8"))
        w.clearFocus()
        self.f.actualitza_panell()
        self.assertEqual(w.toPlainText(), "Una\nsinopsi nova")

    def test_sinopsi_d_escena_amb_paragrafs(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QFocusEvent
        from noto.ui import outliner as o
        self.cursor_a("Duis aute")
        w = self.p.e["sinopsi"]
        w.setFocus()
        w.selectAll()
        w.insertPlainText("Una; dues\ntres")
        QApplication.sendEvent(w, QFocusEvent(QEvent.Type.FocusOut))
        self.assertIn("sinopsi: Una； dues ¶ tres", self.c.cami.read_text(encoding="utf-8"))
        self.f.outliner.omple(self.f.projecte)
        self.assertTrue(self.f.outliner.selecciona(self.c, 1))
        cel = self.f.outliner.vista.currentIndex().siblingAtColumn(o.COL_SINOPSI)
        self.assertEqual(cel.data(), "Una; dues\ntres")
        self.assertEqual(cel.data(o.ROL_PROPI), "Una; dues ¶ tres")

    def test_tancar_i_obrir(self):
        self.p.c["tancat"].setChecked(True)
        self.assertIn("tancat: si\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertFalse(self.p.c["pov"].isEnabled())
        self.assertTrue(self.f._items[id(self.c)].text(0).endswith("🔒"))
        self.p.c["tancat"].setChecked(False)  # demana confirmació (la prova diu que sí)
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertNotIn("tancat", self.c.cami.read_text(encoding="utf-8"))
        self.assertFalse(self.f.editor.isReadOnly())
        self.assertTrue(self.p.c["pov"].isEnabled())

    def test_capitol_tancat_crlf(self):
        c = self.capitol("20-dolor-sit.md")
        self.f.obre_element(c)
        self.assertFalse(self.p.c["pov"].isEnabled())
        self.f._demana_editar_tancat()
        self.assertTrue(self.p.c["pov"].isEnabled())
        self.escriu_camp(self.p.c["pov"], "Anna")
        dades = c.cami.read_bytes()
        self.assertIn(b"pov: Anna\r\n---\r\n", dades)
        self.assertNotIn(b"\r\r", dades)
        self.assertEqual(dades.count(b"\n"), dades.count(b"\r\n"))

    def test_desplegables_de_pov_i_lloc(self):
        w = self.p.c["pov"]
        self.assertEqual([w.itemText(i) for i in range(w.count())], ["", "Anna Puig", "Neus Roig"])
        w.setCurrentIndex(2)
        w.activated.emit(2)
        self.assertIn("pov: Neus Roig\n", self.c.cami.read_text(encoding="utf-8"))
        llocs = self.p.c["lloc"]
        self.assertIn("El pou", [llocs.itemText(i) for i in range(llocs.count())])

    def test_tria_de_personatges(self):
        self.p._tria_personatge(CAPITOL, self.p.c["personatges"], "Anna", False)
        self.assertIn("personatges: [Neus]\n", self.c.cami.read_text(encoding="utf-8"))
        self.p._tria_personatge(CAPITOL, self.p.c["personatges"], "Anna Puig", True)
        self.assertIn("personatges: [Neus, Anna Puig]\n", self.c.cami.read_text(encoding="utf-8"))

    def test_fitxa_i_panell_amagat(self):
        self.f.obre_element(self.f.projecte.grups["personatges"][0])
        self.assertFalse(self.p.g_capitol.isVisible())
        self.assertTrue(self.p.buit.isVisible())
        self.f.a_panell.trigger()
        self.assertFalse(self.p.isVisible())
        self.f.a_panell.trigger()
        self.assertTrue(self.p.isVisible())

    def test_instantania_un_cop_per_sessio(self):
        self.escriu_al_final("x")
        self.assertTrue(self.f.desa())  # primera instantània: l'original
        carpeta = self.projecte / ".versions" / "manuscrit"
        n = len(list(carpeta.glob("10-lorem-ipsum.*")))
        self.escriu_camp(self.p.c["pov"], "Neus")
        self.escriu_camp(self.p.c["lloc"], "El pou")
        self.assertEqual(len(list(carpeta.glob("10-lorem-ipsum.*"))), n + 1)

    # -- més fàcil per a qui no coneix el format (00 - Principis.md, 2026-12-11)

    def test_data_del_calendari_amb_precisio(self):
        from PySide6.QtCore import QDate
        from noto.ui.camps import TriaData
        self.cursor_a("Duis aute")
        boto = self.p.findChild(TriaData, "escena_data_tria")
        boto.prepara()
        self.assertEqual(boto.calendari.selectedDate(), QDate(1936, 7, 18))  # la que hereta del capítol
        self.assertEqual(boto.precisio_triada(), "dia")
        boto.posa_precisio("mes")
        self.assertEqual(boto.tria(QDate(1937, 3, 5)), "1937-03")
        self.assertIn("pov propi; data: 1937-03 -->", self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.p.e["data"].text(), "1937-03")
        boto.prepara()  # torna a obrir-lo: la precisió és la de la data que hi ha
        self.assertEqual(boto.precisio_triada(), "mes")
        self.assertEqual(boto.calendari.selectedDate(), QDate(1937, 3, 1))
        boto.posa_precisio("any")
        boto.tria(QDate(1938, 1, 1))
        self.assertIn("data: 1938 -->", self.c.cami.read_text(encoding="utf-8"))

    def test_personatges_en_etiquetes(self):
        w = self.p.c["personatges"]
        self.assertEqual([e.nom for e in w.etiquetes()], ["Anna", "Neus"])
        w.etiquetes()[0].treu.click()
        self.assertIn("personatges: [Neus]\n", self.c.cami.read_text(encoding="utf-8"))
        w.entrada.setFocus()
        QTest.keyClicks(w.entrada, "Anna Puig")
        QTest.keyClick(w.entrada, Qt.Key.Key_Return)
        self.assertIn("personatges: [Neus, Anna Puig]\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(w.entrada.text(), "")
        QTest.keyClicks(w.entrada, "Joan, Pe")  # la coma tanca el nom
        self.assertIn("personatges: [Neus, Anna Puig, Joan]\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(w.entrada.text(), "Pe")
        w.entrada.clear()
        QTest.keyClick(w.entrada, Qt.Key.Key_Backspace)  # amb el camp buit, treu l'últim
        self.assertIn("personatges: [Neus, Anna Puig]\n", self.c.cami.read_text(encoding="utf-8"))
        self.f.editor.undo()  # cada canvi és una edició de l'editor
        self.assertIn("personatges: [Neus, Anna Puig, Joan]", self.f.editor.text_cru())

    def test_l_escena_parteix_dels_heretats(self):
        self.cursor_a("Lorem ipsum dolor sit amet, consectetur")
        w = self.p.e["personatges"]
        self.assertEqual(w.text(), "")
        self.assertEqual([e.nom for e in w.etiquetes()], ["Anna", "Neus"])  # en gris, del capítol
        w.etiquetes()[1].treu.click()
        self.assertIn("estat: esborrany; personatges: Anna -->", self.c.cami.read_text(encoding="utf-8"))
        self.assertIn("personatges: [Anna, Neus]\n", self.c.cami.read_text(encoding="utf-8"))  # el capítol, igual

    def test_nom_sense_fitxa_es_pot_crear(self):
        self.cursor_a("Duis aute")
        self.escriu_camp(self.p.e["pov"], "Joan")
        avis = self.p.avisos[("escena", "pov")]
        self.assertFalse(avis.isHidden())
        self.assertIn("Joan", avis.text())
        avis.linkActivated.emit("Joan")
        self.assertIn("Joan", [f.titol for f in self.f.projecte.grups["personatges"]])
        self.assertIs(self.f.element, self.c)  # no se'n va del capítol
        self.assertTrue(avis.isHidden())
        pov = self.p.e["pov"]
        self.assertIn("Joan", [pov.itemText(i) for i in range(pov.count())])
        # Una etiqueta sense fitxa: vora puntejada i el menú per crear-la.
        w = self.p.e["personatges"]
        w.afegeix(["Pere"])
        pere = w.etiquetes()[-1]
        self.assertEqual(pere.nom, "Pere")
        self.assertIsNotNone(pere.boto.menu())
        self.assertIsNone(w.etiquetes()[0].boto.menu())  # l'Anna sí que en té (un àlies)
        pere.boto.menu().actions()[0].trigger()
        self.assertIn("Pere", [f.titol for f in self.f.projecte.grups["personatges"]])
        self.assertIsNone(w.etiquetes()[-1].boto.menu())

    def test_error_sota_el_camp(self):
        self.escriu_camp(self.p.c["data"], "ahir")
        avis = self.p.avisos[("capitol", "data")]
        self.assertFalse(avis.isHidden())
        self.assertIn("No s'ha canviat", avis.text())
        self.f.actualitza_panell()  # el panell es refà (el recompte): l'avís es queda
        self.assertFalse(avis.isHidden())
        w = self.p.c["data"]
        w.setFocus()
        w.selectAll()
        QTest.keyClicks(w, "1936-")  # mentre s'escriu, diu com ha de ser
        self.assertIn("01/10/1657", avis.text())
        QTest.keyClicks(w, "10")
        self.assertTrue(avis.isHidden())
        QTest.keyClick(w, Qt.Key.Key_Return)
        self.assertIn("data: 1936-10\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertTrue(avis.isHidden())

    def test_data_escrita_a_l_espanyola(self):
        self.escriu_camp(self.p.c["data"], "01/10/1657")  # §5 bis: al fitxer, la forma de Fàbula
        self.assertIn("data: 1657-10-01\n", self.c.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.p.c["data"].text(), "1657-10-01")
        self.escriu_camp(self.p.c["data"], "octubre de 1657")
        self.assertIn("data: 1657-10\n", self.c.cami.read_text(encoding="utf-8"))

    def test_aspecte_del_panell(self):
        objectiu = self.p.c["objectiu"]  # el full d'estil l'havia deixat sense lloc per al valor
        self.assertGreater(objectiu.lineEdit().width(), 60)
        self.assertTrue(self.p.c_barra.isVisible())
        tancat = self.p.c["tancat"]
        QTest.mouseClick(tancat, Qt.MouseButton.LeftButton, pos=tancat.rect().center())  # tota la fila
        self.assertTrue(self.c.tancat)

    def test_els_noms_dels_camps_conserven_la_tecla(self):
        from noto.ui.camps import EtiquetaCamp
        noms = [w for w in self.p.g_capitol.findChildren(EtiquetaCamp)]
        self.assertEqual(len(noms), 7)
        for w in noms:
            self.assertIn("&", w.text())
            self.assertIn(w.buddy(), self.p.c.values())

    def test_el_panell_segueix_el_tema(self):
        from noto.ui import temes
        abans = temes.actual()
        self.addCleanup(temes.aplica, abans)
        for tema in (temes.CLAR, temes.SEPIA):
            temes.aplica(tema)
            QTest.qWait(1)
            fons = temes.COLORS[tema][QPalette.ColorRole.Base]
            self.assertIn(fons, self.p.widget().styleSheet())
            for panell in (self.f.cerca_projecte, self.f.marques, self.f.aparicions, self.f.mencions,
                           self.f.etiquetes, self.f.esquema, self.f.carpetes):
                with self.subTest(tema=tema, panell=type(panell).__name__):
                    self.assertIn(fons, panell.styleSheet())
            self.assertIn(temes.COLORS[tema][QPalette.ColorRole.Window], self.f.arbre.header().styleSheet())

    def test_tancar_la_finestra_no_deixa_ginys(self):
        """Un menú sense pare no cau amb la finestra i en reté la memòria: a les proves, que n'obren
        centenars en un sol procés, l'esgotava (CI, 2026-12-24)."""
        orfes = [m for m in QApplication.topLevelWidgets() if isinstance(m, QMenu) and m.parent() is None]
        self.assertEqual([m.title() for m in orfes], [])

    def test_els_avisos_de_qt_es_vesteixen_en_sortir(self):
        from PySide6.QtWidgets import QInputDialog, QPushButton
        for caixa in (QMessageBox(QMessageBox.Icon.Question, "t", "?", QMessageBox.StandardButton.Yes, self.f),
                      QInputDialog(self.f)):
            with self.subTest(type(caixa).__name__):
                self.addCleanup(caixa.deleteLater)
                caixa.show()
                self.assertIn('QPushButton[pla="true"]', caixa.styleSheet())
                self.assertTrue(all(b.property("pla") for b in caixa.findChildren(QPushButton)))
                caixa.close()

    def test_un_dialeg_obert_segueix_el_tema(self):
        from noto.ui import temes
        from noto.ui.tria_idioma import DialegIdioma
        self.addCleanup(temes.aplica, temes.actual())
        d = DialegIdioma("ca", ["ca", "es"], "ca", True, self.f)
        self.addCleanup(d.deleteLater)
        d.show()
        for tema in (temes.FOSC, temes.SEPIA):
            temes.aplica(tema)
            QTest.qWait(1)
            self.assertIn(temes.COLORS[tema][QPalette.ColorRole.Base], d.styleSheet())

    def test_les_pastilles_no_fixen_l_amplada_del_lateral(self):
        cerca = self.f.cerca_projecte
        caselles = [cerca.majuscules, cerca.accents, cerca.paraula, cerca.escenes]
        # Només la seva fila: a la màquina Windows del CI, sense lletres, el títol del panell fa 322 px.
        fila = next(f for f in cerca.layout().children() if f.indexOf(cerca.majuscules) >= 0)
        self.assertLess(fila.minimumSize().width(), sum(c.sizeHint().width() for c in caselles))
        QTest.mouseClick(cerca.paraula, Qt.MouseButton.LeftButton, pos=cerca.paraula.rect().center())
        self.assertTrue(cerca.opcions().paraula)

    def test_sense_escena_ho_explica(self):
        self.assertFalse(self.p.sense_escena.isHidden())
        self.assertIn("escena", self.p.sense_escena.text())
        self.cursor_a("Duis aute")
        self.assertTrue(self.p.sense_escena.isHidden())

    def test_metadades_de_l_escena(self):
        self.f.a_panell.trigger()
        self.assertFalse(self.p.isVisible())
        self.cursor_a("Duis aute")
        accio = self.f.accions["metadades_escena"]
        menu = self.f.editor.menu_contextual(self.f.editor.cursorRect().center())
        self.assertIn(accio, menu.actions())
        accio.trigger()
        self.assertTrue(self.p.isVisible())
        self.assertEqual(self.p.escena, 1)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class Laterals(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()

    def test_amagar_i_mostrar(self):
        self.assertTrue(self.f.arbre.isVisible() and self.f.panell.isVisible())
        self.f.a_arbre.trigger()
        self.assertFalse(self.f.arbre.isVisible())
        self.f.a_panell.trigger()
        self.assertFalse(self.f.panell.isVisible())
        self.assertTrue(self.f.editor.isVisible())
        self.f.a_arbre.trigger()
        self.f.a_panell.trigger()
        self.assertTrue(self.f.arbre.isVisible() and self.f.panell.isVisible())
        self.assertGreater(self.f.divisor.sizes()[0], 0)

    def test_es_recorda(self):
        self.f.a_arbre.trigger()
        self.f.close()
        self.f = FinestraPrincipal()
        self.f.paperera_del_sistema = lambda cami: False  # mai la de debò
        self.f.show()
        self.assertFalse(self.f.a_arbre.isChecked())
        self.assertFalse(self.f.arbre.isVisible())
        self.assertTrue(self.f.panell.isVisible())
        self.f.a_arbre.trigger()  # que la propera prova comenci igual

    def test_plegar_arrossegant(self):
        mides = self.f.divisor.sizes()
        self.f.divisor.setSizes([0, mides[0] + mides[1], mides[2]])
        self.f._lateral_plegat()  # el que fa el senyal splitterMoved en arrossegar
        self.assertFalse(self.f.a_arbre.isChecked())
        self.f.a_arbre.trigger()
        self.assertTrue(self.f.arbre.isVisible())
        self.assertGreater(self.f.divisor.sizes()[0], 0)

    def test_mode_concentracio(self):
        self.f.a_panell.trigger()  # amagat abans d'entrar-hi
        self.f.a_concentracio.trigger()
        self.assertFalse(self.f.arbre.isVisible() or self.f.panell.isVisible())
        self.f.a_concentracio.trigger()
        self.assertTrue(self.f.arbre.isVisible())
        self.assertFalse(self.f.panell.isVisible())  # continua amagat
        self.f.a_panell.trigger()

    def test_a_la_paleta(self):
        titols = [e.titol for e in self.f._entrades_accions()]
        self.assertIn("Arbre del projecte  ✓", titols)
        self.assertIn("Panell lateral dret (metadades, mencions)  ✓", titols)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class NavegacioArbre(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)  # sense finestra activa, el focus no és de ningú
        self.f.ves_a_arbre()

    def prem(self, tecla, vegades=1):
        for _ in range(vegades):
            QTest.keyClick(self.f.arbre, tecla)
        self.f.obre_seleccionat()  # el que fa el temporitzador quan la tecla s'atura

    def test_fletxes_obren_el_que_seleccionen(self):
        self.assertEqual(self.f.element.cami.name, "5-proleg.md")
        self.assertIs(self.f.arbre.currentItem(), self.f._items[id(self.f.element)])
        self.prem(Qt.Key.Key_Down)
        self.assertEqual(self.f.element.cami.name, "10-lorem-ipsum.md")
        self.assertTrue(self.f.arbre.hasFocus())  # el focus es queda a l'arbre
        self.prem(Qt.Key.Key_Right)  # desplega
        self.prem(Qt.Key.Key_Down)  # la primera escena
        item = self.f.arbre.currentItem()
        self.assertEqual(item.data(0, ROL_ESCENA), 0)
        self.prem(Qt.Key.Key_Down)
        self.assertEqual(self.f.arbre.currentItem().data(0, ROL_ESCENA), 1)
        linia = self.f.editor.textCursor().block().text()
        self.assertEqual(linia, "### Consectetur")
        self.prem(Qt.Key.Key_Up, 3)
        self.assertEqual(self.f.element.cami.name, "5-proleg.md")

    def test_fletxa_gran_plega_i_desplega(self):
        # Una mida coneguda: amb la de per defecte del CI (Ubuntu), l'arbre feia 109 píxels
        # d'amplada, desplaçat de costat, i la fletxa no quedava on la prova la buscava.
        self.f.resize(1000, 600)
        self.f.divisor.setSizes([300, 700, 0])
        arbre = self.f.arbre
        self.assertGreaterEqual(arbre.indentation(), arbre.fontMetrics().height())  # prou lloc per a la fletxa
        font = arbre.font()
        font.setPointSizeF(font.pointSizeF() * 2)
        arbre.setFont(font)  # el sagnat segueix la lletra
        self.assertGreaterEqual(arbre.indentation(), arbre.fontMetrics().height())
        item = self.f._items[id(self.capitol("10-lorem-ipsum.md"))]
        self.assertFalse(item.isExpanded())
        rect = arbre.visualItemRect(item)
        fletxa = QPoint(rect.left() - arbre.indentation() // 2, rect.center().y())
        QTest.mouseClick(arbre.viewport(), Qt.MouseButton.LeftButton, pos=fletxa)
        self.assertTrue(item.isExpanded())
        arbre.horizontalScrollBar().setValue(0)
        imatge = arbre.viewport().grab().toImage()
        rect = arbre.visualItemRect(item)
        columna = range(rect.left() - arbre.indentation(), rect.left())
        fons = imatge.pixelColor(columna[0], rect.top())  # el racó: la fletxa va al mig
        def diferencia(c):
            return abs(c.red() - fons.red()) + abs(c.green() - fons.green()) + abs(c.blue() - fons.blue())
        # La fletxa és pintada: amb l'antialiàsing (i el grup de la paleta, segons el focus) no
        # hi ha cap píxel del color exacte del text, però n'hi ha de ben diferents del fons.
        maxim = max(diferencia(imatge.pixelColor(x, y)) for x in columna
                    for y in range(rect.top(), rect.bottom()))
        self.assertGreater(maxim, 150, f"fila {rect}, imatge {imatge.size()}, sagnat {arbre.indentation()}, "
                           f"fons {fons.name()}, estil {arbre.style().name()}")
        QTest.mouseClick(arbre.viewport(), Qt.MouseButton.LeftButton, pos=fletxa)
        self.assertFalse(item.isExpanded())

    def test_fletxa_amb_un_estil_que_la_fa_petita(self):
        """Com l'estil de Windows: per a Qt, la fletxa és un quadret a l'esquerra del sagnat."""
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QProxyStyle, QStyle

        class Petita(QProxyStyle):
            def subElementRect(self, element, opcio, giny=None):
                r = super().subElementRect(element, opcio, giny)
                if element == QStyle.SubElement.SE_TreeViewDisclosureItem:
                    return QRect(r.left(), r.top(), 4, 4)
                return r

        arbre = self.f.arbre
        estil = Petita("Fusion")
        arbre.setStyle(estil)
        self.addCleanup(arbre.setStyle, None)
        item = self.f._items[id(self.capitol("10-lorem-ipsum.md"))]
        obert = self.f.element
        rect = arbre.visualItemRect(item)
        fletxa = QPoint(rect.left() - arbre.indentation() // 2, rect.center().y())
        QTest.mouseClick(arbre.viewport(), Qt.MouseButton.LeftButton, pos=fletxa)
        self.assertTrue(item.isExpanded())
        QTest.mouseDClick(arbre.viewport(), Qt.MouseButton.LeftButton, pos=fletxa)
        self.assertTrue(item.isExpanded())  # dos clics més: tancada i oberta
        self.assertIs(self.f.element, obert)  # la fletxa no obre el capítol

    def test_escena_d_un_altre_capitol(self):
        lorem = self.capitol("10-lorem-ipsum.md")
        self.f._items[id(lorem)].setExpanded(True)
        self.f.arbre.setCurrentItem(self.f._items[id(self.f.element)])
        self.prem(Qt.Key.Key_Down, 3)  # pròleg → lorem → escena 0 → escena 1
        self.assertIs(self.f.element, lorem)
        item = self.f.arbre.currentItem()
        self.assertEqual((item.parent().data(0, ROL_ELEMENT), item.data(0, ROL_ESCENA)), (lorem, 1))

    def test_els_grups_no_obren_res(self):
        abans = self.f.element
        self.f.arbre.setCurrentItem(self.f.arbre.topLevelItem(1))  # «llocs»
        self.f.obre_seleccionat()
        self.assertIs(self.f.element, abans)

    def clica(self, item, doble=False):
        self.f.arbre.scrollToItem(item)
        centre = self.f.arbre.visualItemRect(item).center()
        QTest.mouseClick(self.f.arbre.viewport(), Qt.MouseButton.LeftButton, pos=centre)
        if doble:  # el segon clic d'un doble clic: Qt no hi emet `itemClicked`
            QTest.mouseDClick(self.f.arbre.viewport(), Qt.MouseButton.LeftButton, pos=centre)

    def test_un_clic_obre_i_tanca_els_grups(self):
        grup = self.f.arbre.topLevelItem(1)  # «llocs»
        abans = self.f.element
        estat = grup.isExpanded()
        self.clica(grup)
        self.assertEqual(grup.isExpanded(), not estat)
        self.clica(grup)
        self.assertEqual(grup.isExpanded(), estat)
        self.clica(grup, doble=True)  # el doble clic no el torna a tancar
        self.assertEqual(grup.isExpanded(), not estat)
        self.assertIs(self.f.element, abans)

    def test_un_clic_no_desplega_el_capitol(self):
        lorem = self.capitol("10-lorem-ipsum.md")
        item = self.f._items[id(lorem)]
        item.setExpanded(False)
        self.clica(item)
        self.assertIs(self.f.element, lorem)
        self.assertFalse(self.f._items[id(lorem)].isExpanded())  # les escenes, amb la fletxa

    def test_retorn_i_esc_tornen_a_l_editor(self):
        self.prem(Qt.Key.Key_Down)
        QTest.keyClick(self.f.arbre, Qt.Key.Key_Return)
        self.assertTrue(self.f.editor.hasFocus())
        self.f.ves_a_arbre()
        self.f._escapa()
        self.assertTrue(self.f.editor.hasFocus())

    def test_ctrl_1_mostra_l_arbre_amagat(self):
        self.f.a_arbre.trigger()
        self.assertFalse(self.f.arbre.isVisible())
        self.f.ves_a_arbre()
        self.assertTrue(self.f.arbre.isVisible() and self.f.arbre.hasFocus())

    def test_navegar_desa_el_que_s_escrivia(self):
        self.f.editor.setFocus()
        self.escriu_al_final("Afegit")
        self.f.ves_a_arbre()
        self.prem(Qt.Key.Key_Down)
        self.assertTrue(self.capitol("5-proleg.md").cami.read_text(encoding="utf-8").endswith("Afegit"))


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class PanellDeConsulta(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()

    def fitxa(self, nom):
        return next(f for f in self.f.projecte.fitxes if f.cami.name == nom)

    def test_consultar_no_canvia_el_document_obert(self):
        obert = self.f.element
        abans = self.bytes_()
        anna = self.fitxa("anna-puig.md")
        self.assertTrue(self.f.consulta_element(anna))
        self.assertTrue(self.f.consulta.isVisible() and self.f.a_consulta.isChecked())
        self.assertIs(self.f.element, obert)
        self.assertTrue(self.f.editor.isVisible())
        self.assertEqual(self.f.consulta.editor.text_cru(), anna.cami.read_text(encoding="utf-8"))
        self.assertIn(anna.titol, self.f.consulta.titol.text())
        self.assertTrue(self.f.consulta.editor.isReadOnly())
        QTest.keyClicks(self.f.consulta.editor, "x")  # no s'hi escriu
        self.assertEqual(self.f.consulta.editor.text_cru(), anna.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.bytes_(), abans)

    def test_cerca_al_panell(self):
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        anna = self.fitxa("anna-puig.md")
        self.assertTrue(self.f.consulta_element(anna))
        c = self.f.consulta
        c.editor.setFocus()
        self.f.accions["cerca"].trigger()  # Ctrl+F amb el teclat al panell: la cerca del panell
        self.assertTrue(c.barra_cerca.oberta)
        self.assertFalse(self.f.barra_cerca.oberta)
        self.assertFalse(c.barra_cerca.substitucio.isVisible())  # és de lectura
        QTest.keyClicks(c.barra_cerca.cerca, "anna")
        c.barra_cerca.refes(salta=True)
        self.assertTrue(c.barra_cerca.rangs)
        self.assertEqual(c.editor.textCursor().selectedText().casefold(), "anna")
        primera = c.editor.textCursor().selectionStart()
        self.f.accions["cerca_seguent"].trigger()  # F3, també al panell
        if len(c.barra_cerca.rangs) > 1:
            self.assertGreater(c.editor.textCursor().selectionStart(), primera)
        self.f._escapa()  # Esc
        self.assertFalse(c.barra_cerca.oberta)

    def test_mostrar_sense_res_hi_posa_el_document_obert(self):
        self.f.a_consulta.trigger()
        self.assertIs(self.f.consulta.element, self.f.element)
        self.assertTrue(self.f.consulta.isVisible())
        self.f.a_consulta.trigger()
        self.assertFalse(self.f.consulta.isVisible())

    def test_es_refresca_en_desar_i_conserva_la_posicio(self):
        c = self.f.element
        self.f.consulta_element(c)
        cursor = self.f.consulta.editor.textCursor()
        cursor.setPosition(40)
        self.f.consulta.editor.setTextCursor(cursor)
        self.escriu_al_final("Afegit")
        self.assertTrue(self.f.desa())
        for _ in range(40):
            QTest.qWait(50)
            if self.f.consulta.editor.text_cru().endswith("Afegit"):
                break
        self.assertTrue(self.f.consulta.editor.text_cru().endswith("Afegit"))
        self.assertEqual(self.f.consulta.editor.textCursor().position(), 40)

    def test_crlf(self):
        c = self.capitol("20-dolor-sit.md")
        self.f.consulta_element(c)
        self.assertNotIn("\r", self.f.consulta.editor.text_cru())

    def test_una_escena_des_de_l_arbre(self):
        c = next(c for c in self.f.projecte.capitols if c.escenes)
        item = self.f._items[id(c)]
        self.f.arbre.setCurrentItem(item.child(item.childCount() - 1))
        self.assertTrue(self.f._consulta_seleccionat())
        self.assertIs(self.f.consulta.element, c)
        bloc = self.f.consulta.editor.textCursor().block().text()
        self.assertEqual(bloc, "### " + c.escenes[-1].titol)
        self.assertTrue(self.f.consulta.en_lectura())  # Veure: formatat

    def test_des_de_la_paleta(self):
        paleta = self.f.mostra_paleta(documents=True, consulta=True)
        QTest.keyClicks(paleta.cercador, "Neus Roig")
        QTest.keyClick(paleta.cercador, Qt.Key.Key_Return)
        self.assertEqual(self.f.consulta.element.cami.name, "neus-roig.md")
        self.assertNotEqual(self.f.element.cami.name, "neus-roig.md")

    def test_retirar_el_consultat_el_buida(self):
        anna = self.fitxa("anna-puig.md")
        self.f.consulta_element(anna)
        self.f.arbre.setCurrentItem(self.f._items[id(anna)])
        self.assertTrue(self.f.retira_element())
        self.assertIsNone(self.f.consulta.element)
        self.assertFalse(self.f.consulta.isVisible())

    def test_a_sota_i_concentracio(self):
        self.f.consulta_element(self.f.element)
        self.f.a_consulta_a_sota.trigger()
        self.assertEqual(self.f.centre.orientation(), Qt.Orientation.Vertical)
        self.assertGreater(self.f.centre.sizes()[1], 0)
        self.f.a_concentracio.trigger()
        self.assertFalse(self.f.consulta.isVisible())
        self.f.a_concentracio.trigger()
        self.assertTrue(self.f.consulta.isVisible())
        self.f.a_consulta_a_sota.trigger()  # que la propera prova comenci igual
        self.assertEqual(self.f.centre.orientation(), Qt.Orientation.Horizontal)

    def test_botons_de_la_capcalera(self):
        botons = {b.defaultAction().objectName(): b for b in self.f.consulta.findChildren(QToolButton)
                  if b.defaultAction() is not None and not b.defaultAction().objectName().startswith("_q_")}
        self.assertEqual(set(botons), {"consulta_enrere", "consulta_endavant", "obre_consulta_a_editor", "sincronitza_consulta", "consulta_lectura", "consulta_costat", "consulta_dalt_baix", "retalla_zona"})  # (no els de les caselles)
        self.assertFalse(botons["retalla_zona"].isVisibleTo(self.f.consulta))  # només per als PDF i les imatges
        for b in botons.values():
            self.assertFalse(b.icon().isNull())
        self.assertFalse(self.f.consulta.b_fora.isVisibleTo(self.f.consulta))  # només per als fitxers
        self.assertIn("consulta", self.f.botons_barra)
        self.f.botons_barra["consulta"].click()  # el botó de la barra el mostra i l'amaga
        self.assertTrue(self.f.consulta.isVisible())
        self.f.botons_barra["consulta"].click()
        self.assertFalse(self.f.consulta.isVisible())

    def test_canvia_de_costat(self):
        from noto.ui.config import config
        self.f.consulta_element(self.f.element)
        # Si falla a mitges, que la prova següent no comenci amb el panell a l'esquerra.
        self.addCleanup(config().setValue, "finestra/consulta_primer", False)
        QTest.qWait(50)  # que la finestra faci lloc al panell abans de mesurar
        self.f.centre.setSizes([600, 300])
        editor, panell = self.f.centre.sizes()
        self.f.a_consulta_costat.trigger()  # ⇄: a l'esquerra
        self.assertTrue(self.f.consulta_primer())
        self.assertEqual(self.f.centre.orientation(), Qt.Orientation.Horizontal)
        self.assertIs(self.f.centre.widget(0), self.f.consulta)
        mides = self.f.centre.sizes()  # cadascun amb la seva mida (el divisor es pot moure un poc)
        self.assertAlmostEqual(mides[0], panell, delta=8)  # a Windows, 4 px menys (CI, 2026-12-01)
        self.assertAlmostEqual(mides[1], editor, delta=8)
        self.assertFalse(self.f.centre.isCollapsible(1))  # l'editor no es plega
        self.assertTrue(self.f.centre.isCollapsible(0))
        self.assertIn(config().value("finestra/consulta_primer"), (True, "true"))
        self.f.a_consulta.trigger()  # amagat: moure'l el torna a mostrar
        self.f.a_consulta_costat.trigger()  # ⇄: a la dreta
        self.assertFalse(self.f.consulta_primer())
        self.assertTrue(self.f.consulta.isVisible())
        self.assertIs(self.f.centre.widget(1), self.f.consulta)
        self.assertFalse(self.f.centre.isCollapsible(0))

    def posicio(self):
        vertical = self.f.centre.orientation() == Qt.Orientation.Vertical
        self.assertEqual(self.f.a_consulta_a_sota.isChecked(), vertical)  # el menú ho diu igual
        return {(False, True): "esquerra", (False, False): "dreta", (True, True): "dalt",
                (True, False): "baix"}[vertical, self.f.consulta_primer()]

    def test_dalt_i_baix(self):
        self.f.consulta_element(self.f.element)
        self.assertEqual(self.posicio(), "dreta")
        self.f.a_consulta_dalt_baix.trigger()  # ⇅: de la dreta, a baix
        self.assertEqual(self.posicio(), "baix")
        self.assertGreater(self.f.centre.sizes()[1], 0)
        self.f.a_consulta_dalt_baix.trigger()  # ⇅: a dalt
        self.assertEqual(self.posicio(), "dalt")
        self.f.a_consulta_costat.trigger()  # ⇄: de dalt, a l'esquerra
        self.assertEqual(self.posicio(), "esquerra")
        self.f.a_consulta_dalt_baix.trigger()  # ⇅: de l'esquerra, a dalt
        self.assertEqual(self.posicio(), "dalt")
        self.f.a_consulta_a_sota.trigger()  # el menú: al costat, a la mateixa banda
        self.assertEqual(self.posicio(), "esquerra")
        self.f.a_consulta_costat.trigger()  # que la propera prova comenci igual
        self.assertEqual(self.posicio(), "dreta")

    def test_a_sota_i_concentracio_amb_els_botons(self):
        self.f.consulta_element(self.f.element)
        self.f.a_consulta_dalt_baix.trigger()
        self.f.a_concentracio.trigger()
        self.assertFalse(self.f.consulta.isVisible())
        self.f.a_concentracio.trigger()
        self.assertTrue(self.f.consulta.isVisible())
        self.f.a_consulta_costat.trigger()
        self.assertEqual(self.posicio(), "dreta")

    def test_plegat_es_torna_a_obrir_a_l_altra_banda(self):
        self.f.consulta_element(self.f.element)
        self.f.a_consulta_costat.trigger()
        self.f.centre.setSizes([0, 900])  # plegat arrossegant el divisor
        self.f.a_consulta.trigger()
        self.f.a_consulta.trigger()
        self.assertGreater(self.f.centre.sizes()[0], 0)
        self.f.a_consulta_costat.trigger()  # que la propera prova comenci igual

    def test_esc_torna_a_l_editor(self):
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.f.consulta_element(self.f.element)
        self.f.ves_a_consulta()
        self.assertTrue(self.f.consulta.editor.hasFocus())
        self.f._escapa()
        self.assertTrue(self.f.editor.hasFocus())

    def test_un_altre_projecte_el_buida(self):
        altre = self.tmp / "altre"
        shutil.copytree(self.projecte, altre)
        self.f.consulta_element(self.f.element)
        self.assertTrue(self.f.obre_projecte(altre))
        self.assertIsNone(self.f.consulta.element)
        self.assertFalse(self.f.consulta.isVisible())

    def test_es_recorda_en_tornar_a_obrir(self):
        anna = self.fitxa("anna-puig.md")
        self.assertTrue(self.f.consulta_element(anna))
        self.f.close()
        g = FinestraPrincipal(obre_darrer=False)
        try:
            g.show()
            self.assertTrue(g.obre_projecte(self.projecte))
            self.assertEqual(g.consulta.element.relatiu, anna.relatiu)
            self.assertTrue(g.a_consulta.isChecked() and g.consulta.isVisible())
            g.a_consulta.trigger()  # tancat: es recorda què hi havia, però no es mostra
        finally:
            g.close()
        g = FinestraPrincipal(obre_darrer=False)
        try:
            self.assertTrue(g.obre_projecte(self.projecte))
            self.assertEqual(g.consulta.element.relatiu, anna.relatiu)
            self.assertFalse(g.a_consulta.isChecked())
            anna.cami.unlink()  # ja no hi és: el panell es queda buit
            g.close()
            g = FinestraPrincipal(obre_darrer=False)
            self.assertTrue(g.obre_projecte(self.projecte))
            self.assertIsNone(g.consulta.element)
        finally:
            g.close()


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class LecturaAlPanell(BaseFinestra):
    """El panell de consulta en mode lectura (§24)."""

    def setUp(self):
        super().setUp()
        self.f.show()

    def tearDown(self):
        if self.f.a_consulta_lectura.isChecked():  # la preferència no passa a la prova següent
            self.f.a_consulta_lectura.trigger()
        super().tearDown()

    def fitxa(self, nom):
        return next(f for f in self.f.projecte.fitxes if f.cami.name == nom)

    def test_llegeix_el_document_obert(self):
        abans = self.bytes_()
        obert = self.f.element
        self.assertTrue(self.f.llegeix_document())
        c = self.f.consulta
        self.assertTrue(c.isVisible() and c.en_lectura())
        self.assertIs(c.pila.currentWidget(), c.lectura)
        self.assertIs(self.f.element, obert)
        text = c.lectura.toPlainText()
        self.assertTrue(text.startswith(obert.titol))
        self.assertNotIn("[[", text)
        self.assertNotIn("{==", text)
        self.assertEqual(self.bytes_(), abans)

    def test_els_numeros_de_les_llistes_hi_caben(self):
        from PySide6.QtGui import QFont, QFontMetricsF
        lectura = self.f.consulta.lectura
        for mida in (10, 28):
            lectura.posa_font(QFont("Monospace", mida))
            ample = QFontMetricsF(lectura.document().defaultFont()).horizontalAdvance("12. ")
            self.assertGreaterEqual(lectura.document().indentWidth(), ample)

    def test_veure_una_escena_hi_va(self):
        from PySide6.QtGui import QTextFormat
        lorem = self.capitol("10-lorem-ipsum.md")
        self.f.a_consulta_lectura.trigger()
        c = self.f.consulta
        c.resize(400, 120)  # que la lectura s'hagi de desplaçar
        self.assertTrue(self.f.consulta_element(lorem, 1))
        self.app.processEvents()
        doc = c.lectura.document()
        b = doc.firstBlock()
        while b.isValid() and not b.text().startswith("Duis aute"):
            b = b.next()
        self.assertTrue(b.isValid())
        self.assertTrue(b.previous().blockFormat().hasProperty(QTextFormat.Property.BlockTrailingHorizontalRulerWidth))
        y = int(doc.documentLayout().blockBoundingRect(b.previous()).top())
        barra = c.lectura.verticalScrollBar()
        self.assertGreater(barra.maximum(), 0)
        self.assertEqual(barra.value(), min(y, barra.maximum()))

    def test_torna_al_text_del_fitxer(self):
        self.f.llegeix_document()
        self.f.a_consulta_lectura.trigger()
        c = self.f.consulta
        self.assertFalse(c.en_lectura())
        self.assertIs(c.pila.currentWidget(), c.editor)
        self.assertIn("[[", c.editor.text_cru())

    def test_enllacos_de_fora_a_la_lectura(self):
        oberts = []
        self.f.obre_url = lambda url: oberts.append(url) or True
        anna = self.fitxa("anna-puig.md")
        anna.cami.write_text(anna.cami.read_text(encoding="utf-8")
                             + "\nLa [seva web](https://anna.example/) i https://nua.example/.\n",
                             encoding="utf-8", newline="\n")
        self.f.a_consulta_lectura.trigger()
        self.assertTrue(self.f.consulta_element(anna))
        c = self.f.consulta
        c.lectura.resize(600, 400)
        QTest.qWait(20)
        doc = c.lectura.document()

        def punt(text):
            cursor = doc.find(text)
            cursor.setPosition(cursor.selectionStart() + 1)
            return c.lectura.cursorRect(cursor).center()
        self.assertEqual(c.lectura.url_a(punt("seva web")), "https://anna.example/")
        menu = c.lectura.menu_contextual(punt("seva web"))
        self.assertEqual(menu.actions()[0].text(), "&Obre l'enllaç al navegador")
        menu.actions()[0].trigger()
        self.assertEqual(oberts, ["https://anna.example/"])
        self.assertEqual(c.lectura.url_a(punt("nua.example")), "https://nua.example/")  # Qt en fa l'enllaç
        # Qt 6.12.1 hi posa el punt del final, i el clic l'obriria: es treu.
        c.lectura._clic(QUrl("https://nua.example/."))
        self.assertEqual(oberts[-1], "https://nua.example/")
        del oberts[-1]
        self.assertIsNone(c.lectura.url_a(punt("Neus Roig")))  # un `[[…]]`
        self.assertNotIn("&Obre l'enllaç al navegador",
                         [a.text() for a in c.lectura.menu_contextual(punt("Neus Roig")).actions()])
        # Un clic també l'obre (com en un EPUB).
        c.lectura.anchorClicked.emit(QUrl("https://anna.example/"))
        self.assertEqual(oberts[-1], "https://anna.example/")
        self.assertIs(c.element, anna)

    def test_un_clic_segueix_l_enllac_al_panell(self):
        obert = self.f.element
        self.f.a_consulta_lectura.trigger()
        self.assertTrue(self.f.consulta_element(self.fitxa("anna-puig.md")))
        c = self.f.consulta
        self.assertEqual([e.desti for e in c.lectura._lectura.enllacos], ["Neus Roig"])
        c.lectura.anchorClicked.emit(QUrl("noto-enllac:0"))
        self.assertEqual(c.element.cami.name, "neus-roig.md")
        self.assertTrue(c.en_lectura())
        self.assertIs(self.f.element, obert)

    def test_es_refresca_en_desar(self):
        self.f.llegeix_document()
        self.escriu_al_final("Afegit al final")
        self.assertTrue(self.f.desa())
        for _ in range(40):
            QTest.qWait(50)
            if "Afegit al final" in self.f.consulta.lectura.toPlainText():
                break
        self.assertIn("Afegit al final", self.f.consulta.lectura.toPlainText())

    def test_enrere_torna_on_s_era(self):
        obert = self.f.element
        self.f.a_consulta_lectura.trigger()
        c = self.f.consulta
        self.f.resize(1200, 300)  # que la fitxa no hi càpiga i s'hagi de desplaçar
        self.assertTrue(self.f.consulta_element(self.fitxa("anna-puig.md")))
        self.assertFalse(self.f.accions["consulta_enrere"].isEnabled())
        self.assertFalse(c.botons["consulta_enrere"].isVisibleTo(c))  # sense historial, no hi són
        barra = c.lectura.verticalScrollBar()
        barra.setValue(barra.maximum())
        on_era = barra.value()
        c.lectura.anchorClicked.emit(QUrl("noto-enllac:0"))
        self.assertEqual(c.element.cami.name, "neus-roig.md")
        self.assertTrue(self.f.accions["consulta_enrere"].isEnabled())
        self.assertTrue(c.botons["consulta_enrere"].isVisibleTo(c))
        self.assertTrue(self.f.consulta_enrere())
        self.assertEqual(c.element.cami.name, "anna-puig.md")
        self.assertEqual(barra.value(), on_era)
        self.assertTrue(c.en_lectura())
        self.assertFalse(self.f.accions["consulta_enrere"].isEnabled())
        self.assertTrue(self.f.accions["consulta_endavant"].isEnabled())
        self.assertTrue(self.f.consulta_endavant())
        self.assertEqual(c.element.cami.name, "neus-roig.md")
        self.assertIs(self.f.element, obert)  # l'editor no s'ha mogut

    def test_alt_esquerra_al_panell_no_mou_l_editor(self):
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        obert = self.f.element
        self.f.a_consulta_lectura.trigger()
        c = self.f.consulta
        self.f.consulta_element(self.fitxa("anna-puig.md"))
        c.lectura.anchorClicked.emit(QUrl("noto-enllac:0"))
        c.lectura.setFocus()
        QTest.keySequence(c.lectura, QKeySequence(QKeySequence.StandardKey.Back))
        self.assertEqual(c.element.cami.name, "anna-puig.md")
        self.assertIs(self.f.element, obert)

    def test_ctrl_clic_a_l_editor_no_apunta(self):
        self.f.a_consulta_lectura.trigger()
        c = self.f.consulta
        self.f.consulta_element(self.fitxa("anna-puig.md"))
        QTest.keyPress(c.lectura, Qt.Key.Key_Control)  # (només per als modificadors)
        c.lectura.enllac_seguit.emit(c.lectura._lectura.enllacos[0], True)
        QTest.keyRelease(c.lectura, Qt.Key.Key_Control)
        self.assertEqual(self.f.element.cami.name, "neus-roig.md")
        self.assertEqual(c.element.cami.name, "anna-puig.md")
        self.assertEqual(c.enrere, [])

    def test_el_menu_obre_el_document_de_l_editor(self):
        obert = self.f.element
        c = self.f.consulta
        self.assertFalse(c.isVisible())
        self.f.a_consulta_lectura.trigger()  # Visualitza → Panell de consulta en mode lectura
        self.assertTrue(c.isVisible() and c.en_lectura())
        self.assertIs(c.element, obert)
        self.assertTrue(self.f.a_lectura_panell.isChecked())
        self.f.a_consulta_lectura.trigger()  # desmarcat: el text del fitxer, el mateix document
        self.assertFalse(c.en_lectura() or self.f.a_lectura_panell.isChecked())
        self.assertIs(c.element, obert)

    def test_el_boto_del_panell_nomes_canvia_el_mode(self):
        anna = self.fitxa("anna-puig.md")
        self.f.consulta_element(anna)
        self.f.a_lectura_panell.trigger()
        c = self.f.consulta
        self.assertTrue(c.en_lectura() and self.f.a_consulta_lectura.isChecked())
        self.assertIs(c.element, anna)  # no hi posa el de l'editor

    def test_visualitzacio_amb_la_icona_del_llibre(self):
        a = self.f.accions["llegeix_document"]
        self.assertEqual(a.text(), "&Veure")
        self.assertFalse(a.icon().isNull())
        self.assertEqual(self.f.accions["obre_consulta_a_editor"].text(), "Obre a l'&editor")

    def test_obre_a_l_editor_el_document_del_panell(self):
        c, obre = self.f.consulta, self.f.a_obre_consulta
        boto = c.botons["obre_consulta_a_editor"]
        self.f.llegeix_document()  # el mateix de l'editor: no hi ha res a obrir
        self.assertFalse(obre.isEnabled() or boto.isVisibleTo(c))
        self.assertNotIn(obre, c.lectura.menu_contextual(QPoint(5, 5)).actions())
        anna = self.fitxa("anna-puig.md")
        self.f.consulta_element(anna)  # un altre: sí, al botó i al botó dret dels dos modes
        self.assertTrue(obre.isEnabled() and boto.isVisibleTo(c))
        self.assertIn(obre, c.lectura.menu_contextual(QPoint(5, 5)).actions())
        self.f.a_lectura_panell.trigger()
        self.assertIn(obre, c.editor.menu_contextual(QPoint(5, 5)).actions())
        self.assertNotIn(obre, self.f.editor.menu_contextual(QPoint(5, 5)).actions())
        obert = self.f.element
        obre.trigger()
        self.assertIs(self.f.element, anna)
        self.assertIs(c.element, anna)  # el panell el continua mostrant
        self.assertFalse(obre.isEnabled() or boto.isVisibleTo(c))
        self.f.consulta_element(obert)  # el cicle: l'anterior, al panell, i torna a l'editor
        self.assertTrue(obre.isEnabled())
        obre.trigger()
        self.assertIs(self.f.element, obert)
        self.f.tanca_document()  # sense document a l'editor, el del panell s'hi pot obrir
        self.assertTrue(obre.isEnabled())
        c.buida()
        self.assertFalse(obre.isEnabled())

    def test_al_menu_del_boto_dret_de_l_editor(self):
        accions = self.f.editor.menu_contextual(QPoint(5, 5)).actions()
        self.assertIn(self.f.accions["llegeix_document"], accions)
        self.assertNotIn(self.f.accions["llegeix_document"], self.f.consulta.editor.menu_contextual(QPoint(5, 5)).actions())
        self.f.accions["llegeix_document"].trigger()
        self.assertTrue(self.f.consulta.en_lectura())
        self.assertIs(self.f.consulta.element, self.f.element)

    def test_candau_al_menu_del_boto_dret_de_l_editor(self):
        """Al botó dret de l'editor no es tanca el document: s'hi tanca (o s'obre) el capítol."""
        self.assertNotIn(self.f.a_tanca_document, self.f.editor.menu_contextual(QPoint(5, 5)).actions())
        candau = self.f.a_candau
        self.assertIsInstance(self.f.element, Capitol)
        self.assertIn(candau, self.f.editor.menu_contextual(QPoint(5, 5)).actions())
        self.assertNotIn(candau, self.f.consulta.editor.menu_contextual(QPoint(5, 5)).actions())
        self.assertEqual(candau.text(), "&Bloqueja el capítol")
        candau.trigger()
        self.assertTrue(self.f.element.tancat)
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertIsNotNone(self.f.element)  # el document continua obert
        self.f.editor.menu_contextual(QPoint(5, 5))
        self.assertEqual(candau.text(), "&Desbloqueja el capítol…")
        self.f.pregunta_obre_tancat = lambda c: False
        candau.trigger()
        self.assertTrue(self.f.element.tancat)
        self.f.pregunta_obre_tancat = lambda c: True
        candau.trigger()
        self.assertFalse(self.f.element.tancat)
        self.assertFalse(self.f.editor.isReadOnly())
        self.f.obre_element(self.f.projecte.fitxes[0])  # una fitxa no té candau
        self.assertNotIn(candau, self.f.editor.menu_contextual(QPoint(5, 5)).actions())

    def test_candau_al_menu_de_l_arbre(self):
        c, obert = self.capitol("30-consectetur.md"), self.f.element
        self.assertIsNot(c, obert)

        def textos(element):
            self.f.arbre.setCurrentItem(self.f._items[id(element)])
            return {a.text().replace("&", "").split("\t")[0]: a for a in self.f.menu_arbre().actions()}
        textos(c)["Bloqueja el capítol"].trigger()
        self.assertTrue(c.tancat)
        self.assertIn("tancat: si\n", c.cami.read_text(encoding="utf-8"))
        self.assertTrue(self.f._items[id(c)].text(0).endswith("🔒"))
        self.assertIs(self.f.element, obert)  # no s'ha obert
        self.f.pregunta_obre_tancat = lambda _c: False
        textos(c)["Desbloqueja el capítol…"].trigger()
        self.assertTrue(c.tancat)
        self.f.pregunta_obre_tancat = lambda _c: True
        textos(c)["Desbloqueja el capítol…"].trigger()
        self.assertFalse(c.tancat)
        # L'obert: tancar el document i bloquejar el capítol, dues coses.
        t = textos(obert)
        self.assertIn("Tanca el document", t)
        t["Bloqueja el capítol"].trigger()
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertNotIn("Bloqueja el capítol", textos(self.f.projecte.fitxes[0]))

    def test_veure_a_la_barra_del_document(self):
        veure = self.f.accions["llegeix_document"]
        boto = self.f.barra_document.boto(veure)
        self.assertIsNotNone(boto)
        # L'ull: no el llibre del panell ni la pàgina del seu mode.
        self.assertEqual(boto.defaultAction().objectName(), "veure")
        self.assertTrue(self.f.a_lectura_panell.toolTip().startswith("Es veu el text del fitxer"))
        self.assertEqual(boto.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonIconOnly)
        boto.click()
        self.assertTrue(self.f.consulta.en_lectura())
        self.assertIs(self.f.consulta.element, self.f.element)
        self.assertTrue(self.f.a_lectura_panell.toolTip().startswith("Es veu el document formatat"))

    def test_veure_al_menu_de_l_arbre(self):
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(1))
        segon = self.f.projecte.capitols[1]
        veure = next(a for a in self.f.menu_arbre().actions() if a.text() == "&Veure")
        self.assertFalse(veure.icon().isNull())  # el llibre obert
        veure.trigger()
        self.assertIs(self.f.consulta.element, segon)
        self.assertTrue(self.f.consulta.en_lectura())

    def test_boto_nota_nova_a_l_editor_buit(self):
        boto = self.f.boto_nou
        self.assertFalse(boto.isVisible())  # hi ha un document obert
        self.f.tanca_document()
        self.assertTrue(boto.isVisible())
        self.assertEqual(boto.text(), "Nota nova")
        menu = boto.menu()
        menu.aboutToShow.emit()
        textos = [a.text() for a in menu.actions() if not a.isSeparator()]
        self.assertIn("&Capítol…", textos)
        self.assertIn(self.f.accions["nova_idea"].text(), textos)
        fitxes = [t for t in textos if t.startswith("Fitxa: ")]
        self.assertTrue(fitxes)
        self.assertNotIn("Fitxa: Idees…", textos)  # la idea té la seva entrada
        grup = self.f.projecte.fitxes[0].grup
        self.f.demana_titol = lambda *a, **k: "Fitxa del botó"
        next(a for a in menu.actions() if a.text() == f"Fitxa: {nom_visible(grup)}…").trigger()
        self.assertEqual(self.f.element.titol, "Fitxa del botó")
        self.assertEqual(self.f.element.grup, grup)
        self.assertFalse(boto.isVisible())
        self.f.tanca_projecte()
        self.assertFalse(boto.isVisible())  # sense projecte, res a crear

    def test_la_lectura_no_desborda_amb_codi_ni_paraules_llargues(self):
        """Es va escapar: una línia llarga d'un bloc de codi, o un camí sense espais, feia
        sortir la barra horitzontal al panell de consulta."""
        from noto.nucli.lectura import Lectura
        from noto.ui.lectura import VistaLectura
        v = VistaLectura()
        v.resize(400, 600)
        v.show()
        llarga = "camp: " + ", ".join(f"valor{n}" for n in range(60))
        v.posa(Lectura(text=f"Prosa.\n\n```yaml\n{llarga}\n```\n\n{'carpeta/' * 60}fitxer.md\n"))
        self.app.processEvents()
        self.assertLessEqual(v.document().size().width(), v.viewport().width())
        self.assertEqual(v.horizontalScrollBar().maximum(), 0)
        codi = v.document().findBlock(v.document().toPlainText().index("camp:"))
        self.assertGreater(codi.layout().lineCount(), 1)  # es parteix
        v.deleteLater()

    def test_cerca_a_la_lectura(self):
        self.f.llegeix_document()
        c = self.f.consulta
        self.assertTrue(c.en_lectura())
        self.assertTrue(c.mostra_cerca())
        barra = c.barra_cerca_lectura
        self.assertTrue(barra.oberta)
        self.assertFalse(c.barra_cerca.oberta)
        self.assertFalse(barra.substitucio.isVisible())  # és de lectura
        paraula = max(c.lectura.text_cru().split(), key=len).strip(".,;:!?«»")
        barra.cerca.setText(paraula)
        self.assertTrue(barra.rangs)
        a, b = barra.rangs[barra.actual]
        cursor = c.lectura.textCursor()
        self.assertEqual((cursor.selectionStart(), cursor.selectionEnd()), (a, b))
        self.assertEqual(cursor.selectedText(), paraula)
        self.assertEqual(len(c.lectura.extraSelections()), len(barra.rangs))
        c.cerca_seguent()  # F3 cerca a la lectura, no al text del fitxer
        self.assertEqual(c.lectura.textCursor().selectedText().casefold(), paraula.casefold())
        self.assertTrue(c.cerca_oberta())
        c.posa_lectura(False)  # l'altre mode té un altre text: la barra es tanca
        self.assertFalse(barra.oberta)
        self.assertEqual(c.lectura.extraSelections(), [])
        self.assertTrue(c.mostra_cerca())
        self.assertTrue(c.barra_cerca.oberta)
        c.amaga_cerca()
        self.assertFalse(c.cerca_oberta())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class Temes(BaseFinestra):
    def tearDown(self):
        self.f.accions["tema_sistema"].trigger()  # la paleta és de tota l'aplicació
        super().tearDown()

    def fons(self):
        from PySide6.QtGui import QPalette
        return QApplication.palette().color(QPalette.ColorRole.Base).name()

    def test_divisors_gruixuts_i_ressaltats(self):
        from noto.ui import temes
        from noto.ui.divisor import NansaDivisor
        self.f.show()
        for divisor in (self.f.divisor, self.f.centre):
            self.assertEqual(divisor.handleWidth(), temes.GRUIX_DIVISOR)
        nansa = self.f.divisor.handle(1)
        self.assertIsInstance(nansa, NansaDivisor)
        self.assertFalse(nansa.ressaltada())
        QTest.mousePress(nansa, Qt.MouseButton.LeftButton, pos=nansa.rect().center())
        self.assertTrue(nansa.ressaltada())  # mentre s'arrossega
        QTest.mouseRelease(nansa, Qt.MouseButton.LeftButton, pos=nansa.rect().center())
        self.assertFalse(nansa.premuda)

    def test_fosc_clar_i_sistema(self):
        from noto.ui import temes
        original = self.fons()
        self.assertEqual(self.f.prefs.tema, "sistema")
        self.assertTrue(self.f.accions["tema_sistema"].isChecked())
        self.f.accions["tema_fosc"].trigger()
        self.assertEqual(self.fons(), "#191919")
        estil = QApplication.style()
        self.assertEqual(getattr(estil, "baseStyle", lambda: estil)().name().lower(), "fusion")
        self.assertEqual(self.f.editor.ressaltador.f_afegit.foreground().color().name(), "#5fbf6f")
        self.assertTrue(self.f.accions["tema_fosc"].isChecked())
        self.assertFalse(self.f.accions["tema_clar"].isChecked())
        self.f.accions["tema_clar"].trigger()
        self.assertEqual(self.fons(), "#ffffff")
        self.assertEqual(self.f.editor.ressaltador.f_afegit.foreground().color().name(), "#1f7a33")
        self.f.accions["tema_sistema"].trigger()
        self.assertEqual(self.fons(), original)
        self.assertEqual(temes.actual(), "sistema")

    def test_temes_de_phileas(self):
        from noto.ui import temes
        for codi, fons, fosc in (("fosc_phileas", "#171421", True), ("fosc_pur", "#000000", True), ("contrast_alt", "#000000", True), ("sepia", "#f4ecd8", False), ("fosfor", "#0a120a", True)):
            self.f.accions[f"tema_{codi}"].trigger()
            self.assertEqual(temes.actual(), codi)
            self.assertEqual(self.fons(), fons)
            self.assertEqual(temes.es_fosc(codi), fosc)
            self.assertTrue(self.f.accions[f"tema_{codi}"].isChecked())
            boto = self.f.barra_document.boto(self.f.a_mostra_imatges)  # premut, amb el color de la selecció
            self.assertEqual(boto.palette().highlight().color(), QApplication.palette().highlight().color())
            if codi == "fosfor":
                self.assertEqual(self.f.editor.ressaltador.f_afegit.foreground().color().name(), "#5fbf6f")

    def test_un_tema_que_ja_no_hi_es(self):
        from noto.ui.config import config
        from noto.ui.preferencies import Preferencies
        self.assertNotIn("tema_wordperfect", self.f.accions)
        config().setValue("aparenca/tema", "wordperfect")  # qui el tenia triat passa al del sistema
        self.assertEqual(Preferencies.llegeix().tema, "sistema")

    def test_fletxes_de_l_arbre_amb_el_color_del_text(self):
        from PySide6.QtGui import QImage, QPainter, QPalette
        from PySide6.QtWidgets import QStyle, QStyleOption
        from noto.nucli import temes_propis as tp
        from noto.ui import temes
        # Un tema de l'usuari amb el text dels panells negre i el de l'editor clar.
        temes.posa_previa(tp.Tema("Blau", COLORS_BLAU))
        self.addCleanup(temes.posa_previa, None)
        temes.aplica(temes.PREVIA)
        imatge = QImage(16, 16, QImage.Format.Format_ARGB32)
        imatge.fill(0)
        opcio = QStyleOption()
        opcio.rect = imatge.rect()
        opcio.palette = QApplication.palette()
        opcio.state = QStyle.StateFlag.State_Children | QStyle.StateFlag.State_Enabled | QStyle.StateFlag.State_Item
        pintor = QPainter(imatge)
        QApplication.style().drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorBranch, opcio, pintor)
        pintor.end()
        colors = [imatge.pixelColor(x, y) for x in range(16) for y in range(16) if imatge.pixelColor(x, y).alpha() > 0]
        self.assertTrue(colors)
        # El gris clar del text (#c8c8c8), no el negre del text de la finestra, que sobre el blau no es veu.
        self.assertTrue(all(c.lightness() > 180 for c in colors), [c.name() for c in colors])

    def test_els_separadors_dels_menus_es_veuen(self):
        from PySide6.QtGui import QImage, QPainter, QPalette
        from PySide6.QtWidgets import QStyle, QStyleOptionMenuItem
        from noto.ui import temes
        # Amb el tema del sistema, si és Fusion (al Flatpak, sempre), també es fa servir EstilTema.
        if QApplication.style().baseStyle().name().lower() == "fusion":
            self.assertIsInstance(QApplication.style(), temes.EstilTema)
        for codi in ("fosc", "fosc_pur", "contrast_alt", "clar"):
            self.f.accions[f"tema_{codi}"].trigger()
            imatge = QImage(100, 9, QImage.Format.Format_RGB32)
            fons = QApplication.palette().color(QPalette.ColorRole.Window)
            imatge.fill(fons)
            opcio = QStyleOptionMenuItem()
            opcio.rect = imatge.rect()
            opcio.palette = QApplication.palette()
            opcio.menuItemType = QStyleOptionMenuItem.MenuItemType.Separator
            pintor = QPainter(imatge)
            QApplication.style().drawControl(QStyle.ControlElement.CE_MenuItem, opcio, pintor)
            pintor.end()
            ratlla = imatge.pixelColor(50, 4)
            self.assertGreater(abs(ratlla.lightness() - fons.lightness()), 40, (codi, ratlla.name(), fons.name()))

    def test_es_recorda(self):
        from noto.ui.preferencies import Preferencies
        self.f.accions["tema_fosc"].trigger()
        self.assertEqual(Preferencies.llegeix().tema, "fosc")
        from noto.ui.config import config
        config().setValue("aparenca/tema", "lila")  # un tema que no existeix
        self.assertEqual(Preferencies.llegeix().tema, "sistema")

    def test_dialeg_amb_vista_previa_i_cancel_la(self):
        from noto.ui.preferencies import DialegPreferencies
        vistes = []
        d = DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte, self.f,
                               lambda p: (vistes.append(p.tema), self.f._vista_previa(p)))
        d.tema.setCurrentIndex(d.tema.findData("fosc"))
        self.assertEqual(vistes[-1], "fosc")
        self.assertEqual(self.fons(), "#191919")  # es veu de seguida
        d.reject()
        self.f.aplica_preferencies()  # el que fa la finestra en cancel·lar
        self.assertNotEqual(self.fons(), "#191919")
        self.assertEqual(d.valors().tema, "fosc")

    def test_a_la_paleta_d_ordres(self):
        entrades = {e.titol: e.detall for e in self.f._entrades_accions()}
        self.assertEqual(entrades["Tema fosc"], "Visualitza › Temes")
        self.assertIn("Tema del sistema  ✓", entrades)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class TemesPropis(BaseFinestra):
    def tearDown(self):
        import shutil
        from noto.ui import temes
        self.f.accions["tema_sistema"].trigger()
        shutil.rmtree(self.f.carpeta_temes, ignore_errors=True)
        temes.posa_propis({})
        super().tearDown()

    def fons(self):
        from PySide6.QtGui import QPalette
        return QApplication.palette().color(QPalette.ColorRole.Base).name()

    def edita(self, fes, accepta=True):
        """Obre l'editor de temes, hi fa `fes(dialeg)` i l'accepta o el cancel·la."""
        def demana(dialeg):
            fes(dialeg)
            (dialeg.accept if accepta else dialeg.reject)()
            return dialeg.result() == QDialog.DialogCode.Accepted
        self.f.demana_temes = demana
        self.f.accions["edita_temes"].trigger()

    def crea(self, nom="Nit", de="fosc", **colors):
        def fes(d):
            d.tria(de)
            d.duplica()
            d._canvia_nom(nom)
            for clau, color in colors.items():
                d.posa_color(clau, color)
        self.edita(fes)
        return self.f.prefs.tema

    def test_crear_i_fer_servir(self):
        from noto.ui import temes
        from noto.ui.preferencies import Preferencies
        vistos = []

        def fes(d):
            d.tria("fosc")
            self.assertFalse(d.nom.isEnabled())
            d.duplica()
            self.assertEqual(d.nom.text(), "Fosc (còpia)")
            QTest.keyClicks(d.nom, "Nit")  # el nom surt seleccionat
            d.codis["fons"].selectAll()
            QTest.keyClicks(d.codis["fons"], "#10203")
            self.assertEqual(self.fons(), "#191919")  # a mitges, no canvia res
            QTest.keyClicks(d.codis["fons"], "0")
            vistos.append(self.fons())
            self.assertFalse(self.f.carpeta_temes.exists())  # fins que s'accepta, cap fitxer
        self.edita(fes)
        self.assertEqual(vistos, ["#102030"])
        self.assertEqual(self.f.prefs.tema, "propi_tema-nit")
        self.assertEqual(Preferencies.llegeix().tema, "propi_tema-nit")
        self.assertEqual([p.name for p in self.f.carpeta_temes.iterdir()], ["tema-nit.json"])
        self.assertEqual(self.fons(), "#102030")
        self.assertEqual(temes.actual(), "propi_tema-nit")
        a = self.f.accions["tema_propi_tema-nit"]
        self.assertTrue(a.isChecked())
        self.assertIn(a, self.f.m_temes.actions())
        self.assertEqual([x.isSeparator() for x in self.f.m_temes.actions()[-5:]],
                         [True, False, True, False, False])  # Edita els temes i Fons gràfic, al final
        self.assertIn("Tema «Nit»  ✓", {e.titol for e in self.f._entrades_accions()})
        self.f.accions["tema_clar"].trigger()
        self.assertFalse(a.isChecked())
        a.trigger()
        self.assertEqual(self.fons(), "#102030")

    def test_cancellar_no_deixa_res(self):
        abans, tema = self.fons(), self.f.prefs.tema
        self.edita(lambda d: (d.tria("sepia"), d.duplica(), d.posa_color("fons", "#ffeeaa")), accepta=False)
        self.assertIn("Edita els temes", self.missatges)  # ha preguntat si es descartava
        self.assertEqual((self.fons(), self.f.prefs.tema), (abans, tema))
        self.assertFalse(self.f.carpeta_temes.exists())
        self.assertNotIn("previa", self.f.accions_tema)

    def test_canviar_el_tema_que_es_fa_servir(self):
        codi = self.crea(fons="#102030")
        self.edita(lambda d: (d.posa_color("fons", "#203040"), d._canvia_nom("Vespre & nit")))
        self.assertEqual(self.f.prefs.tema, codi)  # el fitxer, i la drecera, són els mateixos
        self.assertEqual(self.fons(), "#203040")
        self.assertEqual(self.f.accions[f"tema_{codi}"].text(), "Tema «Vespre && nit»")
        self.assertEqual(self.f.editor.ressaltador.document().defaultFont(), self.f.editor.document().defaultFont())

    def test_drecera_i_barra(self):
        codi = self.crea()
        id_ = f"tema_{codi}"
        self.f.prefs.dreceres[id_] = "Ctrl+Alt+F12"
        self.f.prefs.barra_accions = f"arbre, {id_}"
        self.f.aplica_preferencies()
        self.assertEqual(self.f.accions[id_].shortcut().toString(), "Ctrl+Alt+F12")
        self.assertIn(id_, self.f.botons_barra)
        self.edita(lambda d: d.suprimeix())
        QApplication.sendPostedEvents(None, 52)  # DeferredDelete
        self.assertNotIn(id_, self.f.accions)
        self.assertNotIn(id_, self.f.botons_barra)
        self.f.aplica_preferencies()
        self.f.prefs.barra_accions = ""
        self.f.prefs.dreceres.clear()
        self.f.prefs.desa()

    def color_a(self, x, y):
        """El color que es veu a l'editor, també als marges."""
        return self.f.editor.grab().toImage().pixelColor(x, y).name()

    def test_fons_grafic(self):
        from noto.nucli import temes_propis as tp
        from noto.ui import temes
        ed = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        ed.selectAll()
        ed.insertPlainText("\n\n".join(f"Paràgraf {i}." for i in range(200)))
        self.addCleanup(ed.document().setModified, False)
        self.f.show()
        self.addCleanup(self.f.hide)
        self.addCleanup(self.f._canvia_preferencia, "fons_grafic", True)

        def fes(d):
            d.tria("fosc")
            self.assertFalse(d.parts["pauta"].isEnabled())
            d.duplica()
            self.assertFalse(d.tema().grafic)  # de partida, llis
            self.assertIsNone(ed._grafic)
            d.parts["pauta"].click()
            d.nombres_fons["pauta", "mida"].setValue(40)
            d.nombres_fons["pauta", "intensitat"].setValue(50)
            d.canvia_part("pauta", color="#ff0000")
            self.assertEqual(ed._grafic, d.tema().grafic)  # es veu a l'instant
            d.parts["resplendor"].click()
            d.parts["pauta"].click()
            self.assertIsNone(d.tema().grafic.pauta)
            d.parts["pauta"].click()  # torna com era
            d.parts["resplendor"].click()
            d._canvia_nom("Nit")
        self.edita(fes)
        grafic = tp.FonsGrafic(tp.Pauta("#ff0000", 40, 50))
        self.assertEqual(temes.fons_grafic(), grafic)
        self.assertEqual(tp.llegeix_fitxer(self.f.carpeta_temes / "tema-nit.json").grafic, grafic)
        # La línia de y = 39 és la mateixa al marge i a la columna, i no es mou en desplaçar-se.
        # Marges amples amb una columna estreta, no amb una finestra gran: pot no cabre a la pantalla.
        # Sense els laterals: en una pantalla petita (el CI de Windows), l'editor es quedaria sense marge.
        self.f.esquerra.hide()
        self.f.dret.hide()
        ed.posa_columna(15)
        self.app.processEvents()
        marge = ed.viewportMargins().left()
        self.assertGreater(marge, 60)
        for valor in (0, 25):
            ed.verticalScrollBar().setValue(valor)
            self.app.processEvents()
            # Fora de les línies verticals (x = 39, 79…), que en l'encreuament es veuen més.
            linia = {self.color_a(x - (x % 40 == 39), 39) for x in (10, marge - 5, marge + 3)}
            self.assertEqual(len(linia), 1)
            self.assertNotEqual(linia, {self.fons()})
            self.assertEqual(self.color_a(10, 20), self.fons())
        # Una còpia el conserva; la preferència l'amaga; un tema de fàbrica no en té.
        self.edita(lambda d: (d.duplica(), self.assertEqual(d.tema().grafic, grafic)), accepta=False)
        self.f.accions["fons_grafic"].trigger()
        self.assertEqual(self.color_a(10, 39), self.fons())
        self.f.accions["fons_grafic"].trigger()
        self.assertNotEqual(self.color_a(10, 39), self.fons())
        self.f.accions["tema_fosc"].trigger()
        self.assertEqual(self.color_a(10, 39), self.fons())
        self.assertFalse(self.f.accions["fons_grafic"].isEnabled())

    def test_pautes(self):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QColor
        from noto.nucli import temes_propis as tp
        from noto.ui import fons
        from noto.ui.temes_propis import NOMS_PAUTES
        self.assertEqual(set(fons._PAUTES), set(tp.PAUTES))
        self.assertEqual(set(NOMS_PAUTES), set(tp.PAUTES))
        vistes = set()
        for tipus in tp.PAUTES:
            for mida in (tp.PAS_MINIM, 25, tp.PAS_MAXIM):
                for densitat in (1, 1.25, 2):
                    imatge = fons.pinta(QSize(300, 200), densitat, QColor("#ffffff"), tp.FonsGrafic(
                        tp.Pauta("#000000", mida, 50, tipus))).toImage()
                    self.assertEqual(imatge.width(), 300 * densitat)
                    colors = {imatge.pixelColor(x, y).name() for x in range(imatge.width())
                              for y in range(0, imatge.height(), 1 if densitat == 1 else 7)}
                    if densitat == 1:
                        self.assertGreater(len(colors), 1, (tipus, mida))  # hi ha dibuix
                        self.assertIn("#ffffff", colors, (tipus, mida))  # i no ho tapa tot
                    if (mida, densitat) == (25, 1):
                        vistes.add(bytes(imatge.constBits()))
        self.assertEqual(len(vistes), len(tp.PAUTES))  # cada una és diferent

        def fes(d):
            d.tria("sepia")
            d.duplica()
            self.assertFalse(d.tipus_pauta.isEnabled())
            d.parts["pauta"].click()
            d.tipus_pauta.setCurrentIndex(d.tipus_pauta.findData("verjurat"))
            self.assertEqual(self.f.editor._grafic.pauta.tipus, "verjurat")
            d._canvia_nom("Paper")
        self.edita(fes)
        self.assertEqual(tp.llegeix_fitxer(self.f.carpeta_temes / "tema-paper.json").grafic.pauta.tipus, "verjurat")

    def test_desplacar_se_repinta_tot_el_fons(self):
        """Qt mou els píxels en desplaçar-se: sense repintar-ho tot, el fons aniria amb el text."""
        from unittest import mock
        from PySide6.QtCore import QEvent, QObject
        from noto.nucli import temes_propis as tp
        ed = self.f.editor
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        ed.selectAll()
        ed.insertPlainText("\n\n".join(f"Paràgraf {i}." for i in range(200)))
        self.addCleanup(ed.document().setModified, False)
        self.f.show()
        self.addCleanup(self.f.hide)
        with mock.patch("noto.ui.temes.fons_grafic", lambda: tp.FonsGrafic(tp.Pauta("#ff0000"))):
            ed.colors_canviats()
            ed.verticalScrollBar().setValue(0)
            self.app.processEvents()
            rects = []

            class Mira(QObject):
                def eventFilter(self, _objecte, event):
                    if event.type() == QEvent.Type.Paint:
                        rects.append(event.rect())
                    return False
            mira = Mira()
            ed.viewport().installEventFilter(mira)
            ed.verticalScrollBar().setValue(2)
            self.app.processEvents()
            ed.viewport().removeEventFilter(mira)
            self.assertIn(ed.viewport().rect(), rects)
        ed.colors_canviats()
        self.assertIsNone(ed._grafic)

    def test_suprimir_el_que_es_fa_servir(self):
        codi = self.crea()
        self.edita(lambda d: d.suprimeix())
        self.assertEqual(list(self.f.carpeta_temes.iterdir()), [])
        self.assertNotEqual(self.f.prefs.tema, codi)
        self.assertNotIn(f"tema_{codi}", self.f.accions)

    def test_el_del_sistema_i_un_amb_colors_de_ressaltat(self):
        from noto.nucli import temes_propis as tp
        # Els colors del ressaltat només els porta el fitxer: el diàleg els conserva.
        tp.escriu(self.f.carpeta_temes / "tema-blau.json",
                  tp.Tema("Blau", COLORS_BLAU, {"titol": "#ffffff", "yaml_clau": "#55ffff"}))
        self.f._llegeix_temes()
        self.f._omple_temes()
        r = self.f.editor.ressaltador
        self.f.accions["tema_propi_tema-blau"].trigger()
        self.assertEqual(r.f_titol.foreground().color().name(), "#ffffff")
        self.assertEqual(r.f_yaml_clau.foreground().color().name(), "#55ffff")
        self.f.accions["tema_fosc"].trigger()  # i els altres temes tornen als de la paleta
        self.assertEqual(r.f_titol.foreground().style(), Qt.BrushStyle.NoBrush)

        def fes(d):
            d.tria("sistema")
            self.assertFalse(d.b_exporta.isEnabled())
            d.duplica()
            d.tria("propi_tema-blau")
            d.duplica()
            self.assertEqual(self.f.editor.ressaltador.f_titol.foreground().color().name(), "#ffffff")
            d.posa_color("fons", "#ffffff")  # el blanc dels títols no s'hi veuria
            self.assertEqual(d.tema().editor, {})
            d.posa_color("fons", "#0000aa")
            self.assertEqual(d.tema().editor["titol"], "#ffffff")
        self.edita(fes)
        self.assertEqual(len(list(self.f.carpeta_temes.iterdir())), 3)
        self.assertEqual(self.f.editor.ressaltador.f_titol.foreground().color().name(), "#ffffff")

    def test_un_color_per_nivell_de_titol(self):
        from noto.nucli import temes_propis as tp
        nivells = {"titol": "#ffffff", "titol1": "#ff0001", "titol3": "#ff0003", "titol5": "#ff0005", "escena": "#00ff00"}
        tp.escriu(self.f.carpeta_temes / "tema-blau.json", tp.Tema("Blau", COLORS_BLAU, nivells))
        tp.escriu(self.f.carpeta_temes / "tema-llis.json",
                  tp.Tema("Llis", COLORS_BLAU, {"titol": "#ffffff", "escena": "#00ff00"}))
        self.f._llegeix_temes()
        self.f._omple_temes()
        text = "".join(f"{'#' * n} Nivell {n}\n\n" for n in range(1, 7))

        def colors(ed):
            trobats, bloc = [], ed.document().firstBlock()
            while bloc.isValid():
                if (t := bloc.text()).startswith("#"):
                    n = t.index(" ")
                    trobats.append(next(r.format.foreground().color().name() for r in bloc.layout().formats()
                                        if r.start <= n + 2 < r.start + r.length))
                bloc = bloc.next()
            return trobats

        amb_nivells = ["#ff0001", "#ffffff", "#ff0003", "#ffffff", "#ff0005", "#ffffff"]
        capitol, fitxa = self.f.projecte.capitols[0], self.f.projecte.fitxes[0]
        self.f.accions["tema_propi_tema-blau"].trigger()
        for element, tercer in ((capitol, "#00ff00"), (fitxa, "#ff0003"), (capitol, "#00ff00")):
            element.cami.write_text(text, encoding="utf-8", newline="\n")
            self.assertTrue(self.f.obre_element(element))
            self.f.consulta.mostra(element)
            esperat = amb_nivells[:2] + [tercer] + amb_nivells[3:]
            self.assertEqual(colors(self.f.editor), esperat)
            self.assertEqual(colors(self.f.consulta.editor), esperat)
        self.f.obre_element(fitxa)
        self.f.accions["tema_propi_tema-llis"].trigger()  # sense nivells, com sempre
        self.assertEqual(colors(self.f.editor), ["#ffffff"] * 2 + ["#00ff00"] + ["#ffffff"] * 3)

    def test_el_ressaltat_amb_emojis(self):
        """Un emoji ocupa dues posicions per a Qt: el format no se n'ha de desplaçar."""
        ed = self.f.editor
        r = ed.ressaltador

        def amb(text, f):
            """El que té aquest color o aquest gruix a la primera línia."""
            bloc = ed.document().firstBlock()
            cru = bloc.text().encode("utf-16-le")
            return "".join(cru[2 * t.start:2 * (t.start + t.length)].decode("utf-16-le") for t in bloc.layout().formats()
                           if t.format.foreground() == f.foreground() and t.format.fontWeight() == f.fontWeight())
        ed.posa_amaga_titols(False)
        ed.posa_amaga_format(False)
        ed.posa_amaga_enllacos(False)
        for signe in ("\u2705", "\U0001f534", "\U0001f534\U0001f7e0"):
            for text, format_, esperat in (
                    (f"## {signe} Avui", r.f_titol, f" {signe} Avui"),
                    (f"{signe} un **mot** i prou", r.f_negreta, "mot"),
                    (f"{signe} vegeu [[Nota]] {signe} i [[Altra]].", r.f_enllac, "NotaAltra"),
                    (f"{signe} `codi` final", r.f_codi, "codi")):
                ed.posa_text(text)
                self.assertEqual(amb(text, format_), esperat, text)
        # Els enllaços plegats, i el del cursor, que es desplega.
        ed.posa_amaga_enllacos(True)
        text = "\U0001f534 [web](https://web.example/) final"
        ed.posa_text(text)
        c = ed.textCursor()
        for posicio, obert in ((len(text) + 1, False), (3, True), (2, False), (text.index(")") + 2, True), (text.index(")") + 3, False)):
            c.setPosition(posicio)
            ed.setTextCursor(c)
            self.assertEqual(ed._enllac_obert is not None, obert, posicio)

    def test_el_corrector_amb_emojis(self):
        ed = self.f.editor

        class Corrector:
            def es_correcta(self, paraula):
                return paraula != "dolnt"
        ed.ressaltador.corrector = Corrector()
        ed.posa_text("\U0001f534 un mot dolnt final")
        c = ed.textCursor()
        c.setPosition(14)
        inici, fi, paraula = ed._paraula_incorrecta_a(ed.cursorRect(c).center())
        self.assertEqual(paraula, "dolnt")
        c.setPosition(inici)
        c.setPosition(fi, QTextCursor.MoveMode.KeepAnchor)
        self.assertEqual(c.selectedText(), "dolnt")
        ones = [(t.start, t.start + t.length) for t in ed.document().firstBlock().layout().formats()
                if t.format.underlineStyle() != t.format.UnderlineStyle.NoUnderline]
        self.assertEqual(ones, [(inici, fi)])

    def test_avisa_si_costa_de_llegir(self):
        def fes(d):
            d.tria("clar")
            d.duplica()
            self.assertNotIn("Costa", d.nota.text())
            d.posa_color("text", "#dddddd")
            self.assertIn("Costa de llegir el text de l'editor", d.nota.text())
        self.edita(fes)  # només avisa: es pot desar
        self.assertEqual(len(list(self.f.carpeta_temes.iterdir())), 1)

    def test_noms_repetits_o_buits(self):
        avisos = []

        def fes(d):
            d.avisa_error = lambda titol, text: avisos.append(text)
            d.tria("clar")
            d.duplica()
            for nom in ("Fosc", "  "):
                d._canvia_nom(nom)
                d.accept()
                self.assertNotEqual(d.result(), QDialog.DialogCode.Accepted)
            d._canvia_nom("Dia")
        self.edita(fes)
        self.assertEqual(len(avisos), 2)
        self.assertEqual(self.f.prefs.tema, "propi_tema-dia")

    def test_exportar_i_importar(self):
        fora = Path(self._config.name) / "tema.json"
        self.crea(fons="#102030")

        def exporta(d):
            d.demana_fitxer_per_exportar = lambda nom: fora
            d.exporta()
        self.edita(exporta)
        noms = lambda d: [t.nom for t in d._propis.values()]  # noqa: E731
        respostes, avisos = [], []

        def importa(d):
            d.demana_fitxer_per_importar = lambda: fora
            d.pregunta_tema_repetit = lambda nom: respostes.pop(0)
            d.avisa_error = lambda titol, text: avisos.append(text)
            d.importa()  # el mateix: no pregunta res ni s'hi repeteix
            self.assertEqual(noms(d), ["Nit"])
            d.posa_color("fons", "#000000")
            respostes[:] = [None, False, True]
            d.importa()
            self.assertEqual(noms(d), ["Nit"])
            d.importa()
            self.assertEqual(noms(d), ["Nit", "Nit (2)"])
            self.assertEqual(d.tema().colors["fons"], "#102030")
            d.importa()
            self.assertEqual({t.colors["fons"] for t in d._propis.values()}, {"#102030"})
            fora.write_text("{}", encoding="utf-8", newline="")
            d.importa()
            self.assertIn("no és un tema de Noto", avisos[0])
        self.edita(importa)
        self.assertEqual(len(list(self.f.carpeta_temes.iterdir())), 2)

    def test_si_falta_el_fitxer(self):
        from noto.ui.preferencies import Preferencies
        codi = self.crea()
        fitxer = self.f.carpeta_temes / "tema-nit.json"
        text = fitxer.read_bytes()
        fitxer.write_bytes(b"{")
        f = FinestraPrincipal(obre_darrer=False)
        QApplication.processEvents()
        self.assertIn("El tema triat no hi és", f.statusBar().currentMessage())
        self.assertTrue(f.accions["tema_sistema"].isChecked())
        self.assertEqual(f._temes_dolents, ["tema-nit.json"])
        f._canvia_preferencia("corrector", f.prefs.corrector)
        self.assertEqual(Preferencies.llegeix().tema, codi)  # no s'oblida: el fitxer pot tornar
        f.close()
        fitxer.write_bytes(text)
        f = FinestraPrincipal(obre_darrer=False)
        self.assertTrue(f.accions[f"tema_{codi}"].isChecked())
        f.close()

    def test_no_es_pot_desar(self):
        self.f.carpeta_temes.write_text("x", encoding="utf-8", newline="")  # un fitxer on hi va la carpeta
        self.addCleanup(self.f.carpeta_temes.unlink, True)
        avisos = []

        def fes(d):
            d.avisa_error = lambda titol, text: avisos.append(text)
            d.tria("clar")
            d.duplica()
            d.accept()
            self.assertEqual(len(avisos), 1)
            self.assertIsNotNone(d.tema())  # la feina hi continua sent
        self.edita(fes, accepta=False)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class OutlinerUI(BaseFinestra):
    def setUp(self):
        super().setUp()
        from noto.ui import outliner as o
        self.o = o
        self.f.show()
        self.assertTrue(self.f.mostra_outliner(True))
        self.ol = self.f.outliner

    def fila(self, nom, escena=None):
        """L'índex (de la vista) de la fila d'un capítol o d'una escena."""
        for i in range(self.ol.filtre.rowCount()):
            index = self.ol.filtre.index(i, 0)
            if index.data(self.o.ROL_CAPITOL).cami.name == nom:
                return index if escena is None else self.ol.filtre.index(escena, 0, index)
        return None

    def cel(self, nom, col, escena=None):
        return self.fila(nom, escena).siblingAtColumn(col)

    def titols(self):
        return [self.ol.filtre.index(i, 0).data(self.o.ROL_CAPITOL).cami.name for i in range(self.ol.filtre.rowCount())]

    def test_mostra_el_manuscrit(self):
        self.assertTrue(self.ol.isVisible())
        self.assertFalse(self.f.editor.isVisible())
        self.assertEqual(self.titols(), ["5-proleg.md", "10-lorem-ipsum.md", "20-dolor-sit.md",
                                         "30-consectetur.md", "40-sense-capcalera.md"])
        self.assertEqual(self.cel("10-lorem-ipsum.md", self.o.COL_POV).data(), "Anna")
        self.assertEqual(self.cel("10-lorem-ipsum.md", self.o.COL_PARAULES).data(), "68")
        self.assertIn("%", self.cel("10-lorem-ipsum.md", self.o.COL_OBJECTIU).data())
        escena = self.cel("10-lorem-ipsum.md", self.o.COL_POV, escena=1)
        self.assertEqual(escena.data(), "Anna")  # heretat
        self.assertEqual(escena.data(self.o.ROL_PROPI), "")
        self.assertTrue(escena.data(Qt.ItemDataRole.FontRole).italic())
        self.assertEqual(self.cel("10-lorem-ipsum.md", self.o.COL_POV, escena=0).data(), "Neus")
        self.assertIn("5 capítols", self.ol.resum.text())

    def files_planes(self):
        return [self.ol.filtre.index(i, 0).data() for i in range(self.ol.filtre.rowCount())]

    def test_linia_temporal(self):
        self.ol.b_temps.click()
        self.assertTrue(self.ol.cronologia)
        self.assertEqual(self.files_planes()[:3], [
            "↶ Lorem ipsum · Consectetur",  # 1936-07-18, del capítol, però el text hi arriba després
            "Lorem ipsum · Dolor sit amet",  # 1936-07-19
            "consectetur · Quis autem",  # 1936-08
        ])
        self.assertEqual(self.files_planes()[3], "Pròleg")  # sense data, en l'ordre del text
        self.assertEqual(self.ol.resum.text(), "Línia temporal: 3 amb data · 4 sense · 1 salt enrere")
        self.assertTrue(self.ol.b_temps.isChecked())
        self.assertFalse(self.ol.b_manuscrit.isChecked())
        # Ordenar per data, a la inversa, i tornar-hi; els filtres també hi van.
        self.ol.ordena((self.o.COL_DATA, Qt.SortOrder.DescendingOrder))
        self.assertEqual(self.ol.filtre.index(4, 0).data(), "consectetur · Quis autem")  # les 4 sense data, primer
        self.ol.ordena(None)
        self.ol.f_pov.setCurrentIndex(self.ol.f_pov.findData("Neus Roig"))
        self.assertEqual(self.files_planes(), ["Lorem ipsum · Dolor sit amet"])
        self.ol.f_pov.setCurrentIndex(0)
        # Seleccionar i editar: la mateixa escena.
        lorem = self.capitol("10-lorem-ipsum.md")
        self.assertTrue(self.ol.selecciona(lorem, 0))
        self.assertEqual(self.ol.actual(), (lorem, 0))
        self.ol.edita(self.ol.vista.currentIndex().siblingAtColumn(self.o.COL_DATA), "1936-09-01")
        self.assertEqual(self.files_planes()[2], "Lorem ipsum · Dolor sit amet")
        self.assertEqual(self.ol.actual(), (lorem, 0))
        # Un altre clic a la vista marcada no la canvia, i en treu l'ordre per columna.
        self.ol.ordena((self.o.COL_TITOL, Qt.SortOrder.DescendingOrder))
        self.ol.b_temps.click()
        self.assertTrue(self.ol.cronologia and self.ol.b_temps.isChecked())
        self.assertEqual(self.files_planes()[2], "Lorem ipsum · Dolor sit amet")
        # Manuscrit torna a l'arbre, amb la fila.
        self.ol.b_manuscrit.click()
        self.assertFalse(self.ol.cronologia)
        self.assertFalse(self.ol.b_temps.isChecked())
        self.assertEqual(self.titols()[0], "5-proleg.md")
        self.assertEqual(self.ol.actual(), (lorem, 0))

    def test_edita_un_capitol_que_no_es_obert(self):
        c = self.capitol("30-consectetur.md")
        self.assertIsNot(c, self.f.element)
        self.ol.edita(self.cel("30-consectetur.md", self.o.COL_POV), "Neus")
        self.assertIn("pov: Neus\n", c.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.cel("30-consectetur.md", self.o.COL_POV).data(), "Neus")
        self.ol.edita(self.cel("30-consectetur.md", self.o.COL_LLOC, escena=0), "El pou")
        self.assertIn("### Ut enim\n<!-- lloc: El pou -->\n", c.cami.read_text(encoding="utf-8"))

    def test_edita_el_capitol_obert_passa_per_l_editor(self):
        c = self.f.element
        self.ol.edita(self.cel(c.cami.name, self.o.COL_ESTAT), "revisat")
        self.assertIn("estat: revisat\n", c.cami.read_text(encoding="utf-8"))
        self.assertIn("estat: revisat", self.f.editor.text_cru())
        self.f.editor.undo()
        self.assertIn("estat: final", self.f.editor.text_cru())

    def test_delegat_de_l_estat(self):
        delegat = self.ol.vista.itemDelegate()
        c = self.capitol("10-lorem-ipsum.md")
        for escena, buit in ((None, "Sense estat"), (1, "El del capítol")):
            index = self.cel("10-lorem-ipsum.md", self.o.COL_ESTAT, escena=escena)
            editor = delegat.createEditor(self.ol.vista, None, index)
            delegat.setEditorData(editor, index)
            self.assertFalse(editor.isEditable())
            self.assertEqual(editor.itemText(0), buit)
            abans = c.cami.read_bytes()
            delegat.setModelData(editor, self.ol.filtre, index)  # sense triar res, no canvia
            self.assertEqual(c.cami.read_bytes(), abans)
            editor.setCurrentIndex(editor.findData("final"))
            delegat.setModelData(editor, self.ol.filtre, index)
        self.assertEqual(c.cami.read_text(encoding="utf-8").count("estat: final"), 2)

    def test_delegat_edita_el_valor_propi(self):
        from PySide6.QtWidgets import QComboBox
        delegat = self.ol.vista.itemDelegate()
        index = self.cel("10-lorem-ipsum.md", self.o.COL_POV, escena=1)
        editor = delegat.createEditor(self.ol.vista, None, index)
        delegat.setEditorData(editor, index)
        self.assertEqual(editor.currentText(), "")  # no l'heretat
        editor.setCurrentText("Neus")
        delegat.setModelData(editor, self.ol.filtre, index)
        self.assertIn("pov: Neus -->", self.capitol("10-lorem-ipsum.md").cami.read_text(encoding="utf-8"))
        self.assertIsInstance(editor, QComboBox)

    def test_valor_no_valid(self):
        c = self.capitol("10-lorem-ipsum.md")
        abans = c.cami.read_bytes()
        self.ol.edita(self.cel("10-lorem-ipsum.md", self.o.COL_DATA), "ahir")
        self.assertEqual(c.cami.read_bytes(), abans)
        self.assertIn("No s'ha canviat", self.f.statusBar().currentMessage())

    def test_titol(self):
        c = self.capitol("30-consectetur.md")
        self.ol.edita(self.cel("30-consectetur.md", self.o.COL_TITOL), "Un títol")
        self.assertEqual(c.titol, "Un títol")
        self.assertTrue(self.f._items[id(c)].text(0).startswith("Un títol"))
        self.assertEqual(self.cel("30-consectetur.md", self.o.COL_TITOL).data(), "Un títol")

    def test_capitol_tancat(self):
        c = self.capitol("20-dolor-sit.md")
        self.assertFalse(self.cel("20-dolor-sit.md", self.o.COL_POV).flags() & Qt.ItemFlag.ItemIsEditable)
        tancat = self.ol.model.itemFromIndex(self.ol.filtre.mapToSource(self.cel("20-dolor-sit.md", self.o.COL_TANCAT)))
        tancat.setCheckState(Qt.CheckState.Unchecked)  # com un clic
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertFalse(c.tancat)
        self.assertNotIn(b"tancat", c.cami.read_bytes())
        self.assertTrue(self.cel("20-dolor-sit.md", self.o.COL_POV).flags() & Qt.ItemFlag.ItemIsEditable)
        self.assertFalse(self.f._items[id(c)].text(0).endswith("🔒"))

    def test_filtres(self):
        self.ol.f_estat.setCurrentIndex(self.ol.f_estat.findData("revisat"))
        # Lorem (revisat) i Dolor (una escena revisada); les escenes hereten l'estat del capítol.
        self.assertEqual(self.titols(), ["10-lorem-ipsum.md", "20-dolor-sit.md"])
        self.assertEqual(self.ol.filtre.rowCount(self.fila("10-lorem-ipsum.md")), 1)  # la que hereta «revisat»
        self.assertIn("filtrat", self.ol.resum.text())
        self.ol.f_estat.setCurrentIndex(0)
        self.ol.cerca.setText("pou tapat")
        self.assertEqual(self.titols(), ["10-lorem-ipsum.md"])
        self.ol.cerca.setText("")
        self.ol.f_pov.setCurrentIndex(self.ol.f_pov.findData("Neus Roig"))
        self.assertEqual(self.titols(), ["10-lorem-ipsum.md"])

    def test_filtres_de_personatge_i_lloc(self):
        f = self.ol.f_personatge
        # Pel títol de la fitxa, encara que al text hi hagi l'àlies («Anna»), i un sol cop.
        self.assertEqual([f.itemText(i) for i in range(f.count())].count("Anna Puig"), 1)
        self.assertEqual(f.findData("Anna"), -1)
        f.setCurrentIndex(f.findData("Anna Puig"))
        # A consectetur, només n'és el POV d'una escena.
        self.assertEqual(self.titols(), ["10-lorem-ipsum.md", "20-dolor-sit.md", "30-consectetur.md"])
        self.assertEqual(self.ol.filtre.rowCount(self.fila("30-consectetur.md")), 1)
        f.setCurrentIndex(f.findData(self.o.SENSE))
        self.assertEqual(self.titols(), ["5-proleg.md", "30-consectetur.md", "40-sense-capcalera.md"])
        f.setCurrentIndex(0)
        lloc = self.ol.f_lloc
        lloc.setCurrentIndex(lloc.findText("El pou"))
        self.assertGreater(lloc.currentIndex(), 0)
        self.assertEqual(self.titols(), ["10-lorem-ipsum.md"])
        self.assertEqual(self.ol.filtre.rowCount(self.fila("10-lorem-ipsum.md")), 1)

    def test_el_filtre_te_els_estats_de_les_escenes(self):
        self.ol.edita(self.cel("5-proleg.md", self.o.COL_ESTAT), "")
        c = self.capitol("10-lorem-ipsum.md")
        c.cami.write_text(c.cami.read_text(encoding="utf-8").replace("estat: esborrany", "estat: estrany"),
                          encoding="utf-8", newline="")
        self.f.obre_projecte(self.projecte)
        self.f.mostra_outliner(True)
        self.assertGreater(self.ol.f_estat.findData("estrany"), 0)

    def test_columnes(self):
        from noto.ui.config import config
        o, v = self.o, self.ol.vista
        self.assertTrue(v.isColumnHidden(o.COL_LLOC) and v.isColumnHidden(o.COL_TANCAT))
        self.ol._omple_menu_columnes()
        noms = {a.text(): a for a in self.ol.m_columnes.actions()}
        self.assertNotIn("Títol", noms)
        self.assertFalse(noms["Lloc"].isChecked())
        noms["Lloc"].trigger()
        noms["POV"].trigger()
        noms["&Sinopsi sencera, en diverses línies"].trigger()
        v.setColumnWidth(o.COL_ESTAT, 133)
        self.assertFalse(v.isColumnHidden(o.COL_LLOC))
        # Es recorda (també l'amplada) en una finestra nova.
        self.f.close()
        self.assertTrue(config().value("finestra/outliner_columnes"))
        self.addCleanup(config().remove, "finestra/outliner_columnes")
        nova = FinestraPrincipal()
        self.addCleanup(nova.close)
        ol = nova.outliner
        self.assertTrue(ol.vista.isColumnHidden(o.COL_POV))
        self.assertFalse(ol.vista.isColumnHidden(o.COL_LLOC))
        self.assertEqual(ol.vista.columnWidth(o.COL_ESTAT), 133)
        self.assertFalse(ol.sinopsi_sencera)
        ol.restaura_columnes("no és JSON")
        self.assertTrue(ol.vista.isColumnHidden(o.COL_POV))
        ol.columnes_de_fabrica()
        self.assertFalse(ol.vista.isColumnHidden(o.COL_POV))
        self.assertEqual(ol.vista.columnWidth(o.COL_ESTAT), o.AMPLADES[o.COL_ESTAT])

    def test_editar_una_columna_amagada_la_mostra(self):
        self.ol.vista.setCurrentIndex(self.fila("30-consectetur.md"))
        self.assertTrue(self.ol.edita_columna(self.o.COL_LLOC))
        self.assertFalse(self.ol.vista.isColumnHidden(self.o.COL_LLOC))

    def test_sinopsi_sencera(self):
        self.ol.edita(self.cel("30-consectetur.md", self.o.COL_SINOPSI), "Una sinopsi força llarga. " * 12)
        self.app.processEvents()
        alcada = lambda escena=None: self.ol.vista.visualRect(self.fila("30-consectetur.md", escena)).height()
        self.assertGreater(alcada(), 2 * self.ol.alcada_linia())
        self.assertEqual(alcada(0), self.ol.alcada_linia())  # l'escena que l'hereta no la repeteix
        self.assertGreaterEqual(self.ol.vista.columnWidth(self.o.COL_SINOPSI), self.o.MIN_SINOPSI)
        self.ol.posa_sinopsi_sencera(False)
        self.app.processEvents()
        self.assertEqual(alcada(), self.ol.alcada_linia())

    def test_l_heretat_segueix_el_tema(self):
        """El color no es desa a la fila: canviar de tema amb l'outliner obert el deixava il·legible."""
        index = self.cel("10-lorem-ipsum.md", self.o.COL_POV, escena=1)
        self.assertTrue(index.data(self.o.ROL_HERETAT))
        self.assertIsNone(index.data(Qt.ItemDataRole.ForegroundRole))

    def test_ordena_i_torna_a_l_ordre_del_manuscrit(self):
        self.ol.ordena((self.o.COL_PARAULES, Qt.SortOrder.DescendingOrder))
        self.assertEqual(self.titols()[0], "10-lorem-ipsum.md")
        self.ol._capcalera_clicada(self.o.COL_PARAULES)  # el tercer clic
        self.assertEqual(self.titols()[0], "5-proleg.md")
        self.ol.ordena((self.o.COL_PARAULES, Qt.SortOrder.DescendingOrder))
        self.ol.b_manuscrit.click()  # o un clic a la vista
        self.assertEqual(self.titols()[0], "5-proleg.md")
        self.assertTrue(self.ol.b_manuscrit.isChecked())

    def test_el_panell_de_metadades_segueix_la_fila(self):
        p = self.f.panell
        obert, c = self.f.element, self.capitol("10-lorem-ipsum.md")
        self.assertIsNot(c, obert)
        self.assertTrue(p.isVisible())
        self.ol.vista.setCurrentIndex(self.fila("10-lorem-ipsum.md"))
        self.assertEqual((p.capitol, p.escena), (c, None))
        self.assertEqual(p.c["pov"].currentText(), "Anna")
        self.ol.vista.setCurrentIndex(self.fila("10-lorem-ipsum.md", escena=0))
        self.assertEqual((p.capitol, p.escena), (c, 0))
        # Un canvi va al que mostra, no al document obert.
        abans = obert.cami.read_bytes()
        p.canvi.emit(0, "lloc", "El pou nou")
        self.assertIn("lloc: El pou nou", c.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.cel("10-lorem-ipsum.md", self.o.COL_LLOC, escena=0).data(), "El pou nou")
        self.assertEqual(obert.cami.read_bytes(), abans)
        self.assertEqual((p.capitol, p.escena), (c, 0))
        self.assertIs(self.f.element, obert)
        # El de l'editor, si és el de la fila, passa per l'editor, i la taula el segueix.
        self.ol.vista.setCurrentIndex(self.fila(obert.cami.name))
        p.canvi.emit("capitol", "pov", "Neus")
        self.assertIn("pov: Neus", self.f.editor.text_cru())
        self.assertEqual(self.cel(obert.cami.name, self.o.COL_POV).data(), "Neus")
        # Un capítol bloquejat, sense editar; i l'interruptor el desbloqueja a ell.
        d = self.capitol("20-dolor-sit.md")
        self.ol.vista.setCurrentIndex(self.fila("20-dolor-sit.md"))
        self.assertFalse(p.c["pov"].isEnabled())
        p.c["tancat"].setChecked(False)
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertFalse(d.tancat)
        self.assertTrue(p.c["pov"].isEnabled())
        # En tornar a l'editor, les del document obert.
        self.f.mostra_outliner(False)
        self.assertIs(p.capitol, obert)

    def test_escriure_al_panell_no_treu_el_teclat(self):
        self.f.activateWindow()
        self.assertTrue(QTest.qWaitForWindowActive(self.f))
        p = self.f.panell
        self.ol.vista.setCurrentIndex(self.fila("10-lorem-ipsum.md"))
        p.c["data"].setFocus()
        p.c["data"].selectAll()
        QTest.keyClicks(p.c["data"], "ahir")
        QTest.keyClick(p.c["data"], Qt.Key.Key_Return)
        self.assertIn("No s'ha canviat", self.f.statusBar().currentMessage())
        self.assertIs(p.capitol, self.capitol("10-lorem-ipsum.md"))
        self.assertEqual(p.c["data"].text(), "1936-07-18")
        self.assertTrue(p.c["data"].hasFocus())
        p.c["data"].selectAll()
        QTest.keyClicks(p.c["data"], "1937")
        QTest.keyClick(p.c["data"], Qt.Key.Key_Return)
        QTest.qWait(50)
        self.assertIn("data: 1937\n", self.capitol("10-lorem-ipsum.md").cami.read_text(encoding="utf-8"))
        self.assertTrue(p.isAncestorOf(QApplication.focusWidget()))

    def test_retorn_obre_a_l_editor(self):
        self.ol.vista.setCurrentIndex(self.fila("10-lorem-ipsum.md", escena=1))
        self.ol._activat(self.ol.vista.currentIndex())
        self.assertFalse(self.f.outliner_visible())
        self.assertFalse(self.f.a_outliner.isChecked())
        self.assertEqual(self.f.element.cami.name, "10-lorem-ipsum.md")
        self.assertEqual(self.f.editor.textCursor().block().text(), "### Consectetur")

    def test_accions_del_projecte_sobre_la_fila(self):
        self.ol.vista.setCurrentIndex(self.fila("5-proleg.md"))
        self.assertTrue(self.f.mou_capitol_pas(1))
        self.assertEqual(self.titols()[:2], ["10-lorem-ipsum.md", "20-proleg.md"])
        self.assertEqual(self.ol.actual()[0].cami.name, "20-proleg.md")

    def test_l_arbre_selecciona_la_fila(self):
        c = self.capitol("30-consectetur.md")
        self.f._item_activat(self.f._items[id(c)])
        self.assertTrue(self.f.outliner_visible())
        self.assertIs(self.ol.actual()[0], c)

    def test_esc_torna_a_l_editor(self):
        self.ol.vista.setFocus()
        self.f._escapa()
        self.assertFalse(self.f.outliner_visible())
        self.assertTrue(self.f.editor.isVisible())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class CompilacioUI(BaseFinestra):
    def test_compila_el_que_es_veu_sense_desar(self):
        from noto.nucli import compilacio as comp
        c = self.capitol("5-proleg.md")
        abans = c.cami.read_bytes()
        self.f.obre_element(c)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " Encara no desat.")
        desti = self.tmp / "llibre.md"
        self.f.demana_compilacio = lambda: (comp.Opcions(), desti)
        self.assertTrue(self.f.compila())
        self.assertIn("Encara no desat.", desti.read_text(encoding="utf-8"))
        self.assertEqual(c.cami.read_bytes(), abans)
        self.assertTrue(self.f.editor.document().isModified())

    def test_no_es_desa_dins_del_projecte_com_a_md(self):
        from noto.nucli import compilacio as comp
        desti = self.projecte / "llibre.md"
        self.f.demana_compilacio = lambda: (comp.Opcions(), desti)
        self.assertFalse(self.f.compila())
        self.assertFalse(desti.exists())
        self.assertEqual(len(self.missatges), 1)

    def test_dialeg(self):
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        d = DialegCompila("La casa del pou", self.tmp, config())
        self.assertEqual(d.desti(), self.tmp / "la-casa-del-pou.md")
        i = d.c_format.findData("docx")
        d.c_format.setCurrentIndex(i)
        if d.te_pandoc:
            self.assertEqual(d.desti(), self.tmp / "la-casa-del-pou.docx")
        d.c_escenes.setCurrentIndex(d.c_escenes.findData("titols"))
        self.assertFalse(d.x_salt.isChecked())
        d.x_salt.setChecked(True)
        opcions, _desti = d.valors()
        self.assertEqual((opcions.escenes, opcions.salt_de_pagina), ("titols", True))
        d2 = DialegCompila("La casa del pou", self.tmp, config())
        self.assertEqual(d2.opcions().escenes, "titols")  # es recorda
        self.assertTrue(d2.opcions().salt_de_pagina)
        d.close()
        d2.close()

    def test_exporta_el_document_obert(self):
        from noto.nucli import compilacio as comp
        c = self.capitol("5-proleg.md")
        abans = c.cami.read_bytes()
        self.f.obre_element(c)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " Encara no desat.")
        self.assertIn(self.f.accions["exporta_document"], self.f.editor.menu_contextual(QPoint(5, 5)).actions())
        desti = self.tmp / "proleg.md"
        demanat = []
        self.f.demana_exportacio = lambda e: demanat.append(e) or (comp.Opcions(), desti)
        self.f.accions["exporta_document"].trigger()
        self.assertEqual(demanat, [c])
        text = desti.read_text(encoding="utf-8")
        self.assertTrue(text.startswith('---\ntitle: "Pròleg"'))
        self.assertIn("Encara no desat.", text)
        self.assertNotIn("[[", text)
        self.assertNotIn("# Pròleg", text)  # el títol és a les metadades
        self.assertNotIn("Lorem ipsum dolor sit amet, consectetur", text)  # només aquest capítol
        self.assertEqual(c.cami.read_bytes(), abans)

    @unittest.skipIf(shutil.which("pandoc") is None, "pandoc no hi és")
    def test_exporta_pdf_sense_motor(self):
        """Sense LaTeX (Flatpak, Windows), el PDF el fa Qt amb l'HTML de pandoc."""
        from noto.nucli import compilacio as comp
        self.f.obre_element(self.capitol("5-proleg.md"))
        desti = self.tmp / "proleg.pdf"
        self.f.demana_exportacio = lambda e: (comp.Opcions(), desti)
        with mock.patch.object(comp, "motor_pdf", return_value=None):
            self.assertTrue(self.f.exporta_document())
        self.assertTrue(desti.read_bytes().startswith(b"%PDF"))

    def test_exporta_des_del_panell_de_consulta(self):
        """Botó dret del panell (lectura i text): el document del panell, no el de l'editor."""
        from noto.nucli import compilacio as comp
        anna = next(f for f in self.f.projecte.fitxes if f.cami.name == "anna-puig.md")
        self.f._posa_mode_lectura(True)
        self.f.consulta_element(anna)
        exporta = self.f.a_exporta_consulta
        self.assertIn(exporta, self.f.consulta.lectura.menu_contextual(QPoint(5, 5)).actions())
        self.assertIn(exporta, self.f.consulta.editor.menu_contextual(QPoint(5, 5)).actions())
        self.assertNotIn(self.f.accions["exporta_document"], self.f.consulta.editor.menu_contextual(QPoint(5, 5)).actions())
        desti = self.tmp / "anna-panell.md"
        demanat = []
        self.f.demana_exportacio = lambda e: demanat.append(e) or (comp.Opcions(), desti)
        exporta.trigger()
        self.assertEqual(demanat, [anna])
        self.assertIn("Anna", desti.read_text(encoding="utf-8"))
        self.assertIsNot(self.f.element, anna)

    def test_exporta_des_de_l_arbre(self):
        """Botó dret de l'arbre: el document seleccionat, encara que no sigui l'obert."""
        from noto.nucli import compilacio as comp
        anna = next(f for f in self.f.projecte.fitxes if f.cami.name == "anna-puig.md")
        self.f.obre_element(anna)
        item = self.f.arbre.currentItem()
        self.f.obre_element(self.capitol("5-proleg.md"))
        self.f.arbre.setCurrentItem(item)
        exporta = next(a for a in self.f.menu_arbre().actions() if a.text() == "E&xporta el document…")
        desti = self.tmp / "anna-arbre.md"
        demanat = []
        self.f.demana_exportacio = lambda e: demanat.append(e) or (comp.Opcions(), desti)
        exporta.trigger()
        self.assertEqual(demanat, [anna])
        self.assertIn("Germana de Neus Roig.", desti.read_text(encoding="utf-8"))
        self.assertIsNot(self.f.element, anna)
        # Un grup no exporta el document obert; el Manuscrit es compila.
        self.f.arbre.setCurrentItem(self.f.arbre.topLevelItem(1))  # «llocs»
        textos = [a.text() for a in self.f.menu_arbre().actions()]
        self.assertNotIn("E&xporta el document…", textos)
        self.assertNotIn(self.f.a_compila.text(), textos)
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit())
        accions = self.f.menu_arbre().actions()
        self.assertIn(self.f.a_compila, accions)
        self.assertNotIn("&Veure", [a.text() for a in accions])
        self.assertNotIn("E&xporta el document…", [a.text() for a in accions])

    def test_exporta_una_fitxa(self):
        from noto.nucli import compilacio as comp
        anna = next(f for f in self.f.projecte.fitxes if f.cami.name == "anna-puig.md")
        self.f.obre_element(anna)
        desti = self.tmp / "anna.md"
        self.f.demana_exportacio = lambda e: (comp.Opcions(), desti)
        self.assertTrue(self.f.exporta_document())
        self.assertIn("Germana de Neus Roig.", desti.read_text(encoding="utf-8"))

    def test_exporta_no_desa_dins_del_projecte_com_a_md(self):
        from noto.nucli import compilacio as comp
        desti = self.projecte / "proleg.md"
        self.f.demana_exportacio = lambda e: (comp.Opcions(), desti)
        self.assertFalse(self.f.exporta_document())
        self.assertFalse(desti.exists())
        self.assertEqual(len(self.missatges), 1)

    def test_dialeg_coberta_de_l_epub(self):
        """La coberta només es veu amb l'EPUB del manuscrit; Tria… i Treu."""
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        imatge = self.tmp / "portada.webp"
        imatge.write_bytes(b"x")
        d = DialegCompila("La casa del pou", self.tmp, config(), coberta=imatge)
        d.c_format.setCurrentIndex(d.c_format.findData("pdf"))
        self.assertTrue(d.w_coberta.isHidden())
        d.c_format.setCurrentIndex(d.c_format.findData("epub"))
        self.assertFalse(d.w_coberta.isHidden())
        self.assertEqual(d.coberta(), imatge)
        self.assertEqual(d.e_coberta.text(), str(imatge))
        d.b_treu_coberta.click()
        self.assertIsNone(d.coberta())
        self.assertFalse(d.b_treu_coberta.isEnabled())
        altra = self.tmp / "altra.png"
        d.demana_imatge_coberta = lambda: altra
        d.b_tria_coberta.click()
        self.assertEqual(d.coberta(), altra)
        self.assertIn("no es troba", d.e_coberta.text())  # encara no existeix
        d2 = DialegCompila("La casa del pou", self.tmp, config(), document="Anna Puig", capitol=False)
        d2.c_format.setCurrentIndex(d2.c_format.findData("epub"))
        self.assertTrue(d2.w_coberta.isHidden())  # un sol document: sense coberta
        d.close()
        d2.close()

    def test_coberta_recordada_per_al_projecte(self):
        """La imatge triada es recorda per al projecte; la que pandoc no pot posar es fa PNG."""
        from PySide6.QtGui import QImage
        arrel = self.f.projecte.arrel
        self.assertIsNone(self.f.posicions.coberta_epub(arrel))
        self.assertIsNone(self.f._coberta_per_exportar(self.tmp))
        png = self.tmp / "portada.png"
        bmp = self.tmp / "portada.bmp"
        imatge = QImage(16, 24, QImage.Format.Format_RGB32)
        imatge.fill(0x336699)
        self.assertTrue(imatge.save(str(png)) and imatge.save(str(bmp)))
        self.f.posicions.recorda_coberta_epub(arrel, png)
        self.assertEqual(self.f._coberta_per_exportar(self.tmp), png)
        self.f.posicions.recorda_coberta_epub(arrel, bmp)
        feta = self.f._coberta_per_exportar(self.tmp)
        self.assertEqual((feta.name, QImage(str(feta)).width()), ("coberta.png", 16))
        bmp.unlink()
        self.assertIsNone(self.f._coberta_per_exportar(self.tmp))  # ja no hi és: la del projecte
        self.f.posicions.recorda_coberta_epub(arrel, None)
        self.assertIsNone(self.f.posicions.coberta_epub(arrel))

    @unittest.skipIf(shutil.which("pandoc") is None, "pandoc no hi és")
    def test_compila_epub_amb_la_coberta_triada(self):
        import zipfile
        from PySide6.QtGui import QImage
        from noto.nucli import compilacio as comp
        tif = self.tmp / "portada.bmp"  # un format que pandoc no posa; el TIFF és un connector que el Qt de Debian no porta
        imatge = QImage(20, 30, QImage.Format.Format_RGB32)
        imatge.fill(0x804020)
        self.assertTrue(imatge.save(str(tif)))
        self.f.posicions.recorda_coberta_epub(self.f.projecte.arrel, tif)
        desti = self.tmp / "llibre.epub"
        self.f.demana_compilacio = lambda: (comp.Opcions(), desti)
        with mock.patch.object(comp, "typst", return_value=None):
            self.assertTrue(self.f.compila())
        with zipfile.ZipFile(desti) as z:
            cobertes = [n for n in z.namelist() if n.startswith("EPUB/media/")]
            self.assertEqual(len(cobertes), 1)
            self.assertEqual(QImage.fromData(z.read(cobertes[0])).size().width(), 20)

    def test_dialeg_aspecte_del_pdf(self):
        """L'aspecte del PDF només es veu amb el PDF del manuscrit, i es recorda."""
        from noto.nucli import compilacio as comp
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        d = DialegCompila("La casa del pou", self.tmp, config())
        d.c_format.setCurrentIndex(d.c_format.findData("docx"))
        self.assertTrue(d.c_pdf.isHidden())
        d.c_format.setCurrentIndex(d.c_format.findData("pdf"))
        self.assertFalse(d.c_pdf.isHidden())
        self.assertEqual(d.opcions().pdf, comp.PDF_LLIBRE_15X23)
        d.c_pdf.setCurrentIndex(d.c_pdf.findData(comp.PDF_ENVIAR))
        self.assertEqual(d.valors()[0].pdf, comp.PDF_ENVIAR)
        d2 = DialegCompila("La casa del pou", self.tmp, config())
        self.assertEqual(d2.opcions().pdf, comp.PDF_ENVIAR)  # es recorda
        d3 = DialegCompila("La casa del pou", self.tmp, config(), document="Anna Puig", capitol=False)
        self.assertTrue(d3.c_pdf.isHidden())  # un sol document: l'estil senzill
        for x in (d, d2, d3):
            x.close()

    def test_dialeg_d_un_document(self):
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        d = DialegCompila("La casa del pou", self.tmp, config(), document="Anna Puig", capitol=False)
        self.assertEqual(d.windowTitle(), "Exporta el document")
        self.assertEqual(d.desti().stem, "anna-puig")
        self.assertTrue(d.x_titols.isHidden() and d.x_salt.isHidden() and d.c_escenes.isHidden())
        d.close()

    def test_dialeg_tria_capitols(self):
        from PySide6.QtWidgets import QDialog
        from noto.ui import compilacio as uic
        desti = self.tmp / "llibre.md"
        vist = []

        class Dialeg(uic.DialegCompila):
            def exec(dialeg):
                vist.append([dialeg.l_capitols.item(i).checkState() == Qt.CheckState.Checked
                             for i in range(dialeg.l_capitols.count())])
                dialeg.c_format.setCurrentIndex(dialeg.c_format.findData("md"))
                dialeg.e_desti.setText(str(desti))
                dialeg.marca(False)
                self.assertFalse(dialeg.b_compila.isEnabled())  # cap capítol: no es pot compilar
                dialeg.l_capitols.item(0).setCheckState(Qt.CheckState.Checked)
                self.assertTrue(dialeg.b_compila.isEnabled())
                return QDialog.DialogCode.Accepted

        import noto.ui.finestra as fin
        original = fin.DialegCompila
        fin.DialegCompila = Dialeg
        try:
            self.assertTrue(self.f.compila())
            capitols = self.f.projecte.capitols
            text = desti.read_text(encoding="utf-8")
            self.assertIn(f"# {capitols[0].titol}", text)
            self.assertNotIn(f"# {capitols[1].titol}", text)
            self.assertTrue(all(vist[0]))  # la primera vegada, tots
            self.assertTrue(self.f.compila())
            self.assertEqual(vist[1], [True] + [False] * (len(capitols) - 1))  # es recorda per al projecte
        finally:
            fin.DialegCompila = original

    def test_l_accio_es_a_la_paleta_i_actiu_amb_projecte(self):
        self.assertTrue(self.f.accions["compila"].isEnabled())

    def test_perfils(self):
        from noto.nucli import compilacio as comp
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        d = DialegCompila("La casa del pou", self.tmp, config())
        self.assertFalse(d.c_perfil.isEnabled())  # encara no n'hi ha cap
        d._tria_dades(d.c_escenes, comp.ESCENES_TITOLS)
        d.x_notes.setChecked(True)
        d.demana_nom_perfil = lambda nom: "Per revisar"
        self.assertTrue(d.desa_perfil())
        self.assertEqual(d.perfil(), "Per revisar")
        self.assertEqual(d.l_modificat.text(), "")
        d.x_notes.setChecked(False)
        self.assertEqual(d.l_modificat.text(), "(modificat)")
        d.c_perfil.setCurrentIndex(0)
        d.aplica_perfil(None)  # (cap): les opcions es queden com són
        self.assertFalse(d.x_notes.isChecked())
        d._tria_dades(d.c_perfil, "Per revisar")
        d.aplica_perfil("Per revisar")
        self.assertTrue(d.x_notes.isChecked())
        self.assertEqual(d.c_escenes.currentData(), comp.ESCENES_TITOLS)
        d.valors()  # es recorda el perfil triat

        # Un altre diàleg (un altre projecte): el perfil hi és, i el darrer, triat.
        d2 = DialegCompila("Un altre llibre", self.tmp, config())
        self.assertEqual(d2.perfil(), "Per revisar")
        self.assertTrue(d2.opcions().conserva_notes)
        # Desar amb el nom d'un altre perfil pregunta; suprimir, també.
        d2.demana_nom_perfil = lambda nom: "Editorial"
        self.assertTrue(d2.desa_perfil())
        d2.demana_nom_perfil = lambda nom: "Per revisar"
        preguntes = []
        d2.pregunta_sobreescriu_perfil = lambda nom: preguntes.append(nom) or False
        self.assertFalse(d2.desa_perfil())
        self.assertEqual(preguntes, ["Per revisar"])
        d2.pregunta_suprimeix_perfil = lambda nom: True
        self.assertTrue(d2.suprimeix_perfil())
        self.assertEqual(list(comp.llegeix_perfils(config().value("compilacio/perfils"))), ["Per revisar"])
        self.assertIsNone(d2.perfil())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class DadesDelProjecte(BaseFinestra):
    def test_dialeg(self):
        from noto.ui.dades_projecte import DialegDadesProjecte
        d = DialegDadesProjecte(self.f.projecte, self.f)
        self.assertEqual(d.e_titol.text(), "Lorem ipsum")
        self.assertEqual(d.s_objectiu.value(), 80000)
        self.assertEqual((d.camps(), d.estats(), d.noms()), ({}, ["esborrany", "revisat", "final"], {}))
        d.e_subtitol.setText("Novel·la")
        d.s_objectiu.setValue(0)
        d.l_estats.item(1).setText("corregit")
        d._afegeix()
        d.l_estats.item(3).setText("publicat")
        d.l_estats.setCurrentRow(0)
        d._mou(1)
        self.assertEqual(d.camps(), {"subtitol": "Novel·la", "objectiu": ""})
        self.assertEqual(d.estats(), ["corregit", "esborrany", "final", "publicat"])
        self.assertEqual(d.noms(), {"revisat": "corregit"})
        d.close()

    def test_canvi_de_nom_al_document_obert(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final("Afegit")
        self.f.demana_dades_projecte = lambda: (
            {"titol": "La casa del pou"}, ["esborrany", "corregit", "final"], {"revisat": "corregit"})
        self.assertTrue(self.f.dades_projecte())
        self.assertEqual(self.missatges, ["Canvi de nom d'estats"])  # i un dels capítols és tancat
        text = c.cami.read_text(encoding="utf-8")
        self.assertIn("estat: corregit\n", text)
        self.assertTrue(text.endswith("Afegit"))  # primer s'ha desat el que s'escrivia
        self.assertIn("estat: corregit", self.f.editor.text_cru())
        self.assertFalse(self.f.editor.document().isModified())
        self.assertEqual(self.f.projecte.estats, ["esborrany", "corregit", "final"])
        self.assertTrue(self.f.windowTitle().endswith("La casa del pou — Noto"))
        self.assertIn(b"<!-- estat: corregit -->", self.capitol("20-dolor-sit.md").cami.read_bytes())

    def test_si_no_es_confirma_no_es_toca_res(self):
        abans = self.bytes_()
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
        self.f.demana_dades_projecte = lambda: ({}, ["esborrany", "corregit", "final"], {"revisat": "corregit"})
        self.assertFalse(self.f.dades_projecte())
        self.f.demana_dades_projecte = lambda: ({}, ["esborrany"], {})
        self.assertFalse(self.f.dades_projecte())
        self.assertEqual(self.bytes_(), abans)

    def test_treure_un_estat_usat_avisa(self):
        self.f.demana_dades_projecte = lambda: ({}, ["esborrany", "revisat"], {})
        self.assertTrue(self.f.dades_projecte())
        self.assertEqual(self.missatges, ["Estats que es fan servir"])
        self.assertEqual(self.f.projecte.estats, ["esborrany", "revisat"])


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class DesatManual(BaseFinestra):
    """Preferències → Desat amb el desat automàtic apagat."""

    def setUp(self):
        super().setUp()
        self.f.prefs.autodesat = False
        self.f.aplica_preferencies()
        self.c = self.capitol("10-lorem-ipsum.md")
        self.disc = self.c.cami.read_bytes()
        self.f.obre_element(self.c)
        self.respostes = []
        self.f.pregunta_canvis = lambda: self.respostes.pop(0)

    def tearDown(self):
        self.f.prefs.autodesat = True
        super().tearDown()

    def test_el_model_i_el_dialeg(self):
        from noto.ui.preferencies import DialegPreferencies, Preferencies

        self.assertTrue(Preferencies().autodesat)
        p = Preferencies(autodesat=False, autodesat_s=7)
        p.desa()
        try:
            self.assertEqual(Preferencies.llegeix(), p)
            d = DialegPreferencies(p, self.f.editor.font_per_defecte)
            self.assertFalse(d.autodesat_actiu.isChecked())
            self.assertFalse(d.autodesat.isEnabled())  # l'interval no té sentit sense autodesat
            d.autodesat_actiu.setChecked(True)
            self.assertTrue(d.autodesat.isEnabled())
            self.assertEqual((d.valors().autodesat, d.valors().autodesat_s), (True, 7))
            d.close()
        finally:
            Preferencies().desa()

    def test_no_desa_sol_pero_guarda_la_recuperacio(self):
        self.escriu_al_final(" manual")
        self.assertFalse(self.f._t_autodesat.isActive())
        self.assertTrue(self.f._t_recuperacio.isActive())
        self.f.guarda_recuperacio()
        self.assertEqual([p.relatiu for p in self.f.recuperacio.pendents(self.projecte)], [self.c.relatiu])
        self.assertEqual(self.c.cami.read_bytes(), self.disc)
        self.assertTrue(self.f.desa())  # Ctrl+S
        self.assertNotEqual(self.c.cami.read_bytes(), self.disc)
        self.assertEqual(self.f.recuperacio.pendents(self.projecte), [])

    def test_tornar_a_activar_l_autodesat(self):
        self.f.prefs.autodesat = True
        self.f.aplica_preferencies()
        self.escriu_al_final(" auto")
        self.assertTrue(self.f._t_autodesat.isActive())

    def test_canviar_de_document_pregunta(self):
        from noto.nucli import versions
        from noto.ui.finestra import DESA, DESCARTA

        altre = self.capitol("30-consectetur.md")
        self.escriu_al_final(" primer")
        self.respostes = [None]  # cancel·la: es queda on era, amb els canvis
        self.assertFalse(self.f.obre_element(altre))
        self.assertIs(self.f.element, self.c)
        self.assertTrue(self.f.editor.document().isModified())
        abans = set(versions.llista(self.projecte, self.c.relatiu))
        self.respostes = [DESCARTA]  # no desa, però el text va a .versions/
        self.assertTrue(self.f.obre_element(altre))
        self.assertEqual(self.c.cami.read_bytes(), self.disc)
        noves = set(versions.llista(self.projecte, self.c.relatiu)) - abans
        self.assertEqual(len(noves), 1)
        self.assertIn(" primer", noves.pop().read_text(encoding="utf-8"))
        self.assertFalse(self.c.modificat)
        self.assertEqual(self.f.recuperacio.pendents(self.projecte), [])
        self.respostes = [DESA]
        self.escriu_al_final(" segon")
        self.assertTrue(self.f.obre_element(self.c))
        self.assertIn(" segon", altre.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.respostes, [])

    def test_sense_canvis_no_pregunta(self):
        self.assertTrue(self.f.obre_element(self.capitol("20-dolor-sit.md")))

    def test_tancar_pregunta(self):
        from noto.ui.finestra import DESA

        self.escriu_al_final(" tancant")
        self.respostes = [None]
        self.assertFalse(self.f.close())  # cancel·la
        self.assertEqual(self.c.cami.read_bytes(), self.disc)
        self.respostes = [DESA]
        self.assertTrue(self.f.close())
        self.assertIn(" tancant", self.c.cami.read_text(encoding="utf-8"))

    def test_tancar_sense_desar(self):
        from noto.nucli import versions
        from noto.ui.finestra import DESCARTA

        self.escriu_al_final(" perdut")
        abans = set(versions.llista(self.projecte, self.c.relatiu))
        self.respostes = [DESCARTA]
        self.assertTrue(self.f.close())
        self.assertEqual(self.c.cami.read_bytes(), self.disc)
        noves = set(versions.llista(self.projecte, self.c.relatiu)) - abans
        self.assertIn(" perdut", noves.pop().read_text(encoding="utf-8"))


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class Menus(BaseFinestra):
    def test_en_castella_tampoc_no_hi_ha_tecles_repetides(self):
        from noto import i18n
        from noto.ui.menus import lletra
        i18n.posa_idioma("es")
        self.addCleanup(i18n.posa_idioma, "ca")
        f = FinestraPrincipal(obre_darrer=False)
        self.addCleanup(f.deleteLater)
        for menu in submenus(f.menuBar()).values():
            lletres = [x for x in (lletra(a.text()) for a in menu.actions()) if x]
            self.assertEqual(len(lletres), len(set(lletres)), [a.text() for a in menu.actions()])

    def test_les_seccions_son_submenus_sense_tecles_repetides(self):
        def revisa(menu, cami):
            visibles = [a for a in menu.actions() if not a.isSeparator()]  # recents i plantilles: buits fins que s'obren
            lletres = [t.replace("&&", "").split("&")[1][0].lower()
                       for t in (a.text() for a in visibles) if "&" in t.replace("&&", "")]
            self.assertEqual(len(lletres), len(set(lletres)), (cami, [a.text() for a in visibles]))
            for a in visibles:
                if a in menus:
                    revisa(menus[a], cami + " › " + a.text())

        menus = submenus(self.f.menuBar())
        for a in self.f.menuBar().actions():
            revisa(menus[a], a.text())
        fitxer = menus[self.f.menuBar().actions()[0]]
        projectes = next(menus[a] for a in fitxer.actions() if a.text().replace("&", "") == "Projectes")
        self.assertIn(self.f.accions["nou_projecte"], projectes.actions())
        # Les més corrents, sense submenú.
        for id_ in ("desa", "tanca_document", "surt"):
            self.assertIn(self.f.accions[id_], fitxer.actions())
        exporta = next(menus[a] for a in fitxer.actions() if a.text().replace("&", "") == "Exporta")
        self.assertEqual([a for a in exporta.actions() if not a.isSeparator()],
                         [self.f.accions[i] for i in ("exporta_document", "exporta_resum", "compila")])
        # La lletra i els temes, dos submenús de Visualitza, sense cap altre nivell.
        visualitza = next(menus[a] for a in self.f.menuBar().actions() if a.text().replace("&", "") == "Visualitza")
        dins = {a.text().replace("&", ""): menus[a] for a in visualitza.actions() if a in menus}
        self.assertEqual(dins["Lletra"].actions(),
                         [self.f.accions[i] for i in ("amplia_lletra", "redueix_lletra", "mida_original")])
        self.assertEqual([a for a in dins["Temes"].actions() if not a.isSeparator()],
                         [*self.f.accions_tema.values(), self.f.accions["edita_temes"], self.f.accions["fons_grafic"]])
        self.assertNotIn("Lletra i colors", dins)
        # La paleta d'ordres diu on és cada acció.
        entrada = next(e for e in self.f._entrades_accions() if e.titol == "Nou projecte…")
        self.assertIn("Fitxer › Projectes", entrada.detall)

    def test_totes_les_accions_son_a_un_menu(self):
        """Una acció nova s'ha de posar a `noto/ui/menus.py`: si no, no surt enlloc, ni a la paleta."""
        hi_son = {a for m in submenus(self.f.menuBar()).values() for a in m.actions()}
        from noto.ui.menus import NOMES_BARRA
        self.assertEqual({i for i, a in self.f.accions.items() if a not in hi_son}, NOMES_BARRA)

    def test_cap_separador_sobrer(self):
        for menu in submenus(self.f.menuBar()).values():
            separadors = [a.isSeparator() for a in menu.actions()]
            if separadors and menu is not self.f.m_temes:  # el dels temes de l'usuari, que hi van al mig
                self.assertFalse(separadors[0] or separadors[-1], menu.title())
                self.assertNotIn((True, True), list(zip(separadors, separadors[1:])), menu.title())

    def test_icones_dels_menus(self):
        from noto.ui import icones, menus
        for entrades in menus.MENUS.values():
            for e in entrades:
                if isinstance(e, menus.Submenu):
                    self.assertTrue(icones.existeix(e.icona), e)
        n = self.f.accions
        for id_ in ("desa", "compila", "preferencies", "nou_capitol", "nova_fitxa", "retira", "retalla_zona", "ajuda"):
            self.assertFalse(n[id_].icon().isNull(), id_)
            self.assertTrue(n[id_].isIconVisibleInMenu(), id_)
        # Una opció que es marca ensenya la casella, no la icona (que sí que és al botó de la barra).
        for id_ in ("arbre", "outliner", "mostra_imatges", "corrector"):
            self.assertFalse(n[id_].isIconVisibleInMenu(), id_)

    def test_la_icona_del_boto_no_es_la_del_menu(self):
        """Marcar l'acció, que torna a posar la seva icona al botó, no treu la del botó."""
        boto, accio = self.f.botons_barra["cerca"], self.f.accions["cerca"]
        clau = boto.icon().cacheKey()
        accio.setToolTip("un altre consell")
        accio.setIcon(self.f.accions["desa"].icon())
        self.assertEqual(boto.icon().cacheKey(), clau)
        self.f._pinta_icones()


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class Ajuda(BaseFinestra):
    def test_el_menu_ajuda_va_l_ultim_sense_tecles_repetides(self):
        submenu = submenus(self.f.menuBar())
        menus = [a for a in self.f.menuBar().actions() if a in submenu]
        self.assertEqual(menus[-1].text(), "&Ajuda")
        lletres = [a.text().split("&")[1][0].lower() for a in menus if "&" in a.text()]
        self.assertEqual(lletres.count("a"), 1)
        dins = [a.text() for a in submenu[menus[-1]].actions() if a.text()]
        lletres = [t.split("&")[1][0].lower() for t in dins]
        self.assertEqual(len(lletres), len(set(lletres)), dins)
        for id_ in ("ajuda", "quant_a", "quant_a_qt"):
            self.assertIn(id_, self.f.accions)
        self.assertIn("F1", [d.toString() for d in self.f.accions["ajuda"].shortcuts()])

    def test_l_ajuda_explica_el_format_i_les_dreceres(self):
        d = self.f.mostra_ajuda()
        text = d.text.toPlainText()
        for tros in ("{++", "{~~", "{>>", "%%", "TODO", "[?]", "###", "[[", "Ctrl+S", "F1", "Desa"):
            self.assertIn(tros, text)
        self.assertNotIn("{{dreceres}}", text)
        d.close()

    def test_l_ajuda_mostra_les_dreceres_canviades(self):
        self.f.prefs.dreceres["desa"] = "Ctrl+Alt+D"
        self.f.aplica_preferencies()
        try:
            d = self.f.mostra_ajuda()
            self.assertIn("Ctrl+Alt+D", d.text.toPlainText())
            d.close()
        finally:
            del self.f.prefs.dreceres["desa"]
            self.f.aplica_preferencies()

    def test_quant_a(self):
        from noto import __version__

        d = self.f.mostra_quant_a()
        text = d.text.text()
        import re
        pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(__version__, re.search(r'^version = "(.+)"', pyproject, re.M).group(1))
        for tros in (f"Noto {__version__}", "Llicència", "https://github.com/asolans/noto"):
            self.assertIn(tros, text)
        # Tot el text hi cap (a Linux quedava tallat).
        d.show()
        self.app.processEvents()
        self.assertGreaterEqual(d.text.height(), d.text.heightForWidth(d.text.width()))
        d.close()


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class CercaAlProjecte(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)

    def cerca(self, text):
        p = self.f.mostra_cerca_projecte()
        p.cerca.setText(text)
        p.refes()
        return p

    def test_substitueix_a_tot_el_projecte(self):
        from noto.nucli.cerca import Opcions as OpcionsCerca
        preguntes = []
        self.f.pregunta_substitueix = lambda *a: preguntes.append(a) or True
        lorem = next(c for c in self.f.projecte.capitols if c.cami.name == "10-lorem-ipsum.md")
        self.f.obre_element(lorem)
        abans_obert = self.f.editor.text_cru()
        p = self.f.mostra_cerca_projecte("lorem", substitueix=True)
        self.assertTrue(p.substitucio.isVisible() and p.substitucio.hasFocus())
        self.assertTrue(p.b_substitueix.isEnabled())
        p.substitucio.setText("Pruna")
        QTest.keyClick(p.substitucio, Qt.Key.Key_Return)
        consulta, nou, total, documents, tancats = preguntes[0]
        self.assertEqual((consulta, nou, tancats), ("lorem", "Pruna", 0))
        self.assertGreaterEqual(documents, 5)
        self.assertGreater(total, documents)
        # L'obert, a l'editor (es pot desfer d'un cop); els altres, al disc.
        self.assertNotIn("lorem", self.f.editor.text_cru().casefold())
        self.assertIn("Pruna", self.f.editor.text_cru())
        proleg = self.projecte / "manuscrit/5-proleg.md"
        self.assertIn("Pruna ipsum", proleg.read_text(encoding="utf-8"))
        self.assertIn("Lorem", (self.projecte / "projecte.md").read_text(encoding="utf-8"))  # no és del projecte
        self.assertFalse(p.resultat and p.resultat.total)  # ja no n'hi ha
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), abans_obert)
        # Un capítol tancat es deixa.
        preguntes.clear()
        self.assertEqual(self.f.substitueix_al_projecte("perspiciatis", OpcionsCerca(), "x"), 1)
        self.assertEqual(preguntes[0][2:], (1, 1, 1))
        self.assertIn("perspiciatis", (self.projecte / "manuscrit/20-dolor-sit.md").read_text(encoding="utf-8"))
        self.assertNotIn("perspiciatis", (self.projecte / "llocs/mas-roig.md").read_text(encoding="utf-8"))
        # Si es diu que no, res.
        self.f.pregunta_substitueix = lambda *a: False
        self.assertEqual(self.f.substitueix_al_projecte("ipsum", OpcionsCerca(), "x"), 0)
        self.assertIn("ipsum", proleg.read_text(encoding="utf-8"))

    def test_mostra_al_lateral_i_esc_torna_a_l_arbre(self):
        p = self.cerca("anna")
        self.assertIs(self.f.esquerra.currentWidget(), p)
        self.assertTrue(p.isVisible() and p.cerca.hasFocus())
        self.assertFalse(self.f.arbre.isVisible())
        self.assertGreater(p.llista.topLevelItemCount(), 1)
        self.assertIn("coincidències", p.resum.text())
        QTest.keyClick(p.cerca, Qt.Key.Key_Escape)
        self.assertIs(self.f.esquerra.currentWidget(), self.f.arbre)
        self.assertTrue(self.f.arbre.isVisible() and self.f.editor.hasFocus())

    def test_amb_el_lateral_amagat_el_mostra(self):
        self.f.a_arbre.trigger()
        self.assertFalse(self.f.esquerra.isVisible())
        p = self.cerca("anna")
        self.assertTrue(p.isVisible() and self.f.a_arbre.isChecked())
        self.f.ves_a_arbre()
        self.assertIs(self.f.esquerra.currentWidget(), self.f.arbre)

    def test_retorn_obre_la_primera_i_selecciona_la(self):
        p = self.cerca("anna")
        primer = p.llista.topLevelItem(0).data(0, Qt.ItemDataRole.UserRole)
        self.f.obre_element(self.f.projecte.fitxes[-1])
        QTest.keyClick(p.cerca, Qt.Key.Key_Return)
        self.assertIs(self.f.element, primer)
        self.assertEqual(self.f.editor.textCursor().selectedText().casefold(), "anna")
        self.assertTrue(self.f.editor.hasFocus())
        # La barra de cerca continua la mateixa cerca pel document (F3).
        self.assertTrue(self.f.barra_cerca.oberta)
        self.assertEqual(self.f.barra_cerca.cerca.text(), "anna")
        self.assertIsNotNone(self.f.barra_cerca.actual)

    def test_fletxes_obren_sense_treure_el_focus(self):
        p = self.cerca("anna")
        QTest.keyClick(p.cerca, Qt.Key.Key_Down)  # a la primera coincidència, que s'obre
        self.assertTrue(p.llista.hasFocus())
        self.assertIs(p.llista.currentItem(), p.llista.topLevelItem(0).child(0))
        # Fins a una coincidència d'un altre document.
        primer = self.f.element
        while self.f.element is primer:
            QTest.keyClick(p.llista, Qt.Key.Key_Down)
        item = p.llista.currentItem()
        self.assertIsNotNone(item.data(0, Qt.ItemDataRole.UserRole + 1))
        self.assertIs(self.f.element, item.data(0, Qt.ItemDataRole.UserRole))
        self.assertTrue(p.llista.hasFocus())
        c = item.data(0, Qt.ItemDataRole.UserRole + 1)
        self.assertEqual(self.f.editor.textCursor().selectionStart(), c.inici)

    def test_troba_el_que_no_s_ha_desat(self):
        self.f.prefs.autodesat = False
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " xilofon")
        p = self.cerca("xilofon")
        self.assertEqual(p.resultat.total, 1)
        self.assertIs(p.resultat.documents[0].clau, self.f.element)

    def test_parteix_de_la_seleccio(self):
        c = self.f.editor.textCursor()
        text = self.f.editor.text_cru()
        i = text.casefold().find("lorem")
        c.setPosition(i)
        c.setPosition(i + 5, QTextCursor.MoveMode.KeepAnchor)
        self.f.editor.setTextCursor(c)
        self.f.a_cerca_projecte.trigger()
        self.assertEqual(self.f.cerca_projecte.cerca.text().casefold(), "lorem")
        self.assertGreater(self.f.cerca_projecte.resultat.total, 0)

    def test_ambit_i_opcions(self):
        p = self.cerca("anna")
        tot = p.resultat.total
        p.ambit.setCurrentIndex(p.ambit.findData("fitxes"))
        self.assertLess(p.resultat.total, tot)
        self.assertTrue(all(not d.clau.relatiu.startswith("manuscrit/") for d in p.resultat.documents))
        p.majuscules.setChecked(True)
        p.cerca.setText("ANNA")
        p.refes()
        self.assertEqual(p.resultat.total, 0)
        self.assertIn("No s'ha trobat", p.resum.text())

    def test_un_altre_projecte_la_buida(self):
        p = self.cerca("anna")
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertEqual(p.llista.topLevelItemCount(), 0)


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class OperacionsEscena(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.lorem = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(self.lorem)
        self.f.demana_titol_escena = lambda _t: "Nova"

    def cursor_a(self, tros: str) -> None:
        text = self.f.editor.text_cru()
        cursor = self.f.editor.textCursor()
        cursor.setPosition(text.index(tros))
        self.f.editor.setTextCursor(cursor)
        self.f.editor.setFocus()
        QApplication.processEvents()

    def escenes(self) -> list[str]:
        return [e.titol for e in self.lorem.escenes]

    def test_escena_nova_des_de_l_editor_i_es_desfa(self):
        original = self.f.editor.text_cru()
        self.cursor_a("Ut enim")
        self.assertTrue(self.f.escena_nova())
        self.assertEqual(self.escenes(), ["Dolor sit amet", "Nova", "Consectetur"])
        self.assertTrue(self.f.editor.hasFocus())
        item = self.f._items[id(self.lorem)]
        self.assertEqual(item.child(1).text(0), "Nova")  # l'arbre, de seguida
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), original)

    def test_divideix_l_escena(self):
        self.cursor_a("Ut enim")
        self.assertTrue(self.f.divideix_escena())
        self.assertIn("magna\n{~~aliqua~>aliquam~~}. {>>Revisar aquesta frase.<<}\n\n### Nova\n\nUt enim",
                      self.f.editor.text_cru())
        self.cursor_a("Lorem ipsum dolor sit amet")  # el primer paràgraf: no es pot
        demanat = []
        self.f.demana_titol_escena = lambda t: demanat.append(t)
        self.assertFalse(self.f.divideix_escena())
        self.assertEqual(demanat, [])  # no es pregunta el títol si no es pot fer
        self.assertIn("ja és l'inici de l'escena", self.f.statusBar().currentMessage())

    def test_alt_maj_avall_a_l_editor_mou_l_escena(self):
        original = self.f.editor.text_cru()
        self.cursor_a("Ut enim")
        QTest.keyClick(self.f.editor, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(self.escenes(), ["Consectetur", "Dolor sit amet"])
        self.assertTrue(self.f.editor.textCursor().block().text().startswith("### Dolor sit amet"))
        self.assertIs(self.f.projecte.capitols[1], self.lorem)  # el capítol no s'ha mogut
        # A l'última escena passaria al capítol següent, però és tancat.
        QTest.keyClick(self.f.editor, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertIn("bloquejat", self.f.statusBar().currentMessage())
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), original)

    def test_des_de_l_arbre_i_l_outliner(self):
        item = self.f._items[id(self.lorem)].child(1)
        self.f.arbre.setCurrentItem(item)
        self.f.arbre.setFocus()
        QApplication.processEvents()
        self.assertTrue(self.f.mou_capitol_pas(-1))
        self.assertEqual(self.escenes(), ["Consectetur", "Dolor sit amet"])
        self.assertEqual(self.f.arbre.currentItem().text(0), "Consectetur")
        self.f.mostra_outliner(True)
        self.f.outliner.selecciona(self.lorem, 0)
        self.f.outliner.vista.setFocus()
        QApplication.processEvents()
        self.assertTrue(self.f.mou_capitol_pas(1))
        self.assertEqual(self.escenes(), ["Dolor sit amet", "Consectetur"])
        self.assertEqual(self.f.outliner.actual(), (self.lorem, 1))
        # Amb el capítol seleccionat (no una escena), es mou el capítol, com sempre.
        self.f.outliner.selecciona(self.lorem, None)
        self.assertTrue(self.f.mou_capitol_pas(1))
        self.assertIs(self.f.projecte.capitols[2], self.lorem)

    def test_capitol_tancat(self):
        tancat = self.capitol("20-dolor-sit.md")
        self.f.arbre.setCurrentItem(self.f._items[id(tancat)])
        self.f.arbre.setFocus()
        QApplication.processEvents()
        self.assertFalse(self.f.escena_nova())
        self.assertIn("bloquejat", self.f.statusBar().currentMessage())

    def test_alt_amunt_i_avall_mouen_el_paragraf(self):
        original = self.f.editor.text_cru()
        self.cursor_a("Ut enim")
        alt = Qt.KeyboardModifier.AltModifier
        QTest.keyClick(self.f.editor, Qt.Key.Key_Up, alt)
        text = self.f.editor.text_cru()
        self.assertNotEqual(text, original)
        self.assertLess(text.index("Ut enim"), text.index("{~~aliqua~>aliquam~~}"))
        self.assertTrue(self.f.editor.textCursor().block().text().startswith("Ut enim"))
        QTest.keyClick(self.f.editor, Qt.Key.Key_Down, alt)
        self.assertEqual(self.f.editor.text_cru(), original)
        QTest.keyClick(self.f.editor, Qt.Key.Key_Up, alt)
        self.f.editor.undo()  # un sol pas de desfer
        self.assertEqual(self.f.editor.text_cru(), original)
        # Amb el focus a l'arbre, no toca res.
        self.f.arbre.setFocus()
        QApplication.processEvents()
        self.assertFalse(self.f.mou_paragraf(-1))

    def test_al_menu_de_l_editor(self):
        textos = [a.text() for a in self.f.editor.menu_contextual(self.f.editor.rect().center()).actions()]
        self.assertIn("&Escena nova…", textos)
        self.assertIn("&Divideix l'escena aquí…", textos)
        # Una fitxa no té escenes: no hi són (al menú Projecte, sí, per a l'escena de l'arbre).
        fitxa = next(f for f in self.f.projecte.fitxes if f.cami.name == "anna-puig.md")
        self.f.obre_element(fitxa)
        textos = [a.text() for a in self.f.editor.menu_contextual(self.f.editor.rect().center()).actions()]
        self.assertNotIn("&Escena nova…", textos)
        self.assertNotIn("Metadades de &l'escena…", textos)
        self.assertTrue(self.f.accions["escena_nova"].isEnabled())


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class EscenesEntreCapitols(OperacionsEscena):
    def setUp(self):
        super().setUp()
        self.preguntes = []
        self.f.pregunta_entre_capitols = lambda t, text: self.preguntes.append(text) or True

    def llegeix(self, nom: str) -> str:
        return (self.projecte / "manuscrit" / nom).read_text(encoding="utf-8")

    def test_mou_a_un_altre_capitol(self):
        cons = self.capitol("30-consectetur.md")
        self.f.demana_capitol = lambda t, caps: cons
        self.cursor_a("Ut enim")  # la primera escena, «Dolor sit amet»
        self.assertTrue(self.f.mou_escena_a_capitol())
        self.assertEqual(self.escenes(), ["Consectetur"])
        self.assertNotIn("### Dolor sit amet", self.llegeix("10-lorem-ipsum.md"))
        text = self.llegeix("30-consectetur.md")
        # el que heretava (els personatges del capítol), escrit a l'escena
        self.assertTrue(text[text.index("### Dolor sit amet"):].split("\n")[1].endswith("; personatges: Anna, Neus -->"))
        self.assertIs(self.f.element, cons)
        self.assertTrue(self.f.editor.textCursor().block().text().startswith("### Dolor sit amet"))
        self.assertEqual(self.preguntes, [])  # s'ha triat el capítol: no cal preguntar més
        self.assertTrue(list((self.projecte / ".versions").rglob("*lorem*")))  # instantània (P4)

    def test_alt_maj_amunt_a_la_primera_escena_va_al_capitol_d_abans(self):
        self.cursor_a("Ut enim")
        QTest.keyClick(self.f.editor, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(len(self.preguntes), 1)
        self.assertIn("Pròleg", self.preguntes[0])
        proleg = self.capitol("5-proleg.md")
        self.assertEqual([e.titol for e in proleg.escenes], ["Dolor sit amet"])
        self.assertEqual(self.escenes(), ["Consectetur"])

    def enllaca(self, text):
        anna = next(f for f in self.f.projecte.fitxes if f.titol == "Anna Puig")
        anna.cami.write_text(anna.cami.read_text(encoding="utf-8") + text, encoding="utf-8", newline="")
        anna.recarrega()
        return anna

    def test_divideix_el_capitol(self):
        anna = self.enllaca("\n[[Lorem ipsum#Consectetur]] i [[Lorem ipsum#Dolor sit amet]]\n")
        self.f.demana_titol = lambda t, e, v="": "Segona part"
        self.cursor_a("### Consectetur")
        self.assertTrue(self.f.divideix_capitol())
        self.assertEqual(self.escenes(), ["Dolor sit amet"])
        nou = self.f.projecte.capitols[2]
        self.assertEqual(nou.titol, "Segona part")
        self.assertIs(self.f.element, nou)
        self.assertEqual([e.titol for e in nou.escenes], ["Consectetur"])
        self.assertEqual(nou.capcalera.text_de("pov"), "Anna")  # les escenes hereten el mateix
        self.assertIsNone(nou.capcalera.text_de("sinopsi"))
        self.assertNotEqual(nou.id, self.lorem.id)
        self.assertEqual(nou.cami.read_text(encoding="utf-8"), nou.document.text())
        self.assertIn("[[Segona part#Consectetur]] i [[Lorem ipsum#Dolor sit amet]]", anna.cami.read_text(encoding="utf-8"))

    def test_uneix_amb_el_seguent(self):
        anna = self.enllaca("\n[[sense capcalera]]\n")
        cons = self.capitol("30-consectetur.md")
        self.f.obre_element(cons)
        self.cursor_a("Ut enim")
        self.assertTrue(self.f.uneix_capitol())
        self.assertIn("sense", self.preguntes[0])
        self.assertNotIn("40-sense-capcalera.md", [c.cami.name for c in self.f.projecte.capitols])
        self.assertTrue(list((self.projecte / ".paperera").rglob("*sense-capcalera*")))
        self.assertEqual([e.titol for e in cons.escenes], ["Ut enim", "Quis autem", "sense capcalera"])
        self.assertTrue(self.f.editor.textCursor().block().text().startswith("### sense capcalera"))
        self.assertIn("[[consectetur#sense capcalera]]", anna.cami.read_text(encoding="utf-8"))

    def test_reescriu_els_enllacos(self):
        anna = next(f for f in self.f.projecte.fitxes if f.titol == "Anna Puig")
        anna.cami.write_text(anna.cami.read_text(encoding="utf-8") + "\n[[Lorem ipsum#Consectetur|aquí]]\n",
                             encoding="utf-8", newline="")
        anna.recarrega()
        self.f.demana_capitol = lambda t, caps: self.capitol("30-consectetur.md")
        self.cursor_a("### Consectetur")
        self.assertTrue(self.f.mou_escena_a_capitol())
        self.assertIn("[[consectetur#Consectetur|aquí]]", anna.cami.read_text(encoding="utf-8"))
        self.assertIn("1 enllaç reescrit", self.f.statusBar().currentMessage())
        self.assertEqual(self.preguntes, [])

    def test_un_capitol_tancat_no_es_toca(self):
        dolor = self.capitol("20-dolor-sit.md")
        abans = dolor.cami.read_bytes()
        text = dolor.cami.read_text(encoding="utf-8").replace("[[Mas Roig#Història]]", "[[Lorem ipsum#Consectetur]]")
        dolor.cami.write_text(text, encoding="utf-8", newline="")
        dolor.recarrega()
        abans = dolor.cami.read_bytes()
        self.f.demana_capitol = lambda t, caps: self.capitol("30-consectetur.md")
        self.cursor_a("### Consectetur")
        self.assertTrue(self.f.mou_escena_a_capitol())
        self.assertIn("bloquejat", self.preguntes[0])
        self.assertEqual(dolor.cami.read_bytes(), abans)

@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class Aparicions(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.anna = next(f for f in self.f.projecte.fitxes if f.titol == "Anna Puig")

    def test_llista_i_salta(self):
        p = self.f.mostra_aparicions(self.anna)
        self.assertIs(self.f.esquerra.currentWidget(), p)
        self.assertTrue(p.llista.hasFocus())
        self.assertIn("Anna Puig", p.titol.text())
        self.assertEqual(p.resum.text(), "5 aparicions en 4 capítols · POV en 2")
        capitols = [p.llista.topLevelItem(i).text(0) for i in range(p.llista.topLevelItemCount())]
        self.assertEqual(capitols, ["Pròleg", "Lorem ipsum", "Dolor: sit amet", "consectetur"])
        lorem = p.llista.topLevelItem(1)
        self.assertEqual(lorem.child(1).text(0), "Consectetur — POV (del capítol) · personatge · 1 menció")
        # Les fletxes porten l'editor a cada lloc sense treure el focus de la llista.
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(0))
        QTest.keyClick(p.llista, Qt.Key.Key_Down)  # el pare de Lorem ipsum
        QTest.keyClick(p.llista, Qt.Key.Key_Down)
        self.assertEqual(self.f.element.titol, "Lorem ipsum")
        self.assertTrue(self.f.editor.textCursor().block().text().startswith("### Dolor sit amet"))
        self.assertTrue(p.llista.hasFocus())
        p._ves(lorem.child(1), ves=True)
        self.assertEqual(self.f.editor.textCursor().selectedText(), "[[La Puig]]")
        self.assertTrue(self.f.editor.hasFocus())
        self.f.mostra_aparicions(self.anna)
        QTest.keyClick(p.llista, Qt.Key.Key_Escape)
        self.assertIs(self.f.esquerra.currentWidget(), self.f.arbre)

    def test_el_text_sense_desar_compta(self):
        self.f.obre_element(self.f.projecte.capitols[-1])
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " La Puig torna.")
        p = self.f.mostra_aparicions(self.anna)
        self.assertIn(self.f.element.titol, [p.llista.topLevelItem(i).text(0)
                                             for i in range(p.llista.topLevelItemCount())])

    def test_des_de_l_arbre_i_sense_fitxa(self):
        self.f.obre_element(self.anna)
        accio = next(a for a in self.f.menu_arbre().actions() if a.text() == "On &surt al manuscrit…")
        accio.trigger()
        self.assertIs(self.f.aparicions.fitxa, self.anna)
        self.f.tanca_cerca_projecte()
        self.f.obre_element(self.f.projecte.capitols[0])
        self.assertFalse(any(a.text() == "On &surt al manuscrit…" for a in self.f.menu_arbre().actions()))
        self.assertIsNone(self.f.mostra_aparicions())
        self.assertIn("selecciona o obre una fitxa", self.f.statusBar().currentMessage())


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class LlistaDeMarques(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.lorem = self.capitol("10-lorem-ipsum.md")

    def test_llista_el_manuscrit(self):
        p = self.f.mostra_marques()
        self.assertIs(self.f.esquerra.currentWidget(), p)
        self.assertTrue(p.llista.hasFocus())
        capitols = [c for c, _ms in p.capitols]
        self.assertIn(self.lorem, capitols)
        tipus = [m.tipus for c, ms in p.capitols if c is self.lorem for m in ms]
        self.assertEqual(tipus, ["afegit", "tret", "substitucio", "comentari", "nota", "ressalt"])
        self.assertIn("Afegit: 1", p.resum.text())
        p.filtre.setCurrentIndex(p.filtre.findData("per_a_mi"))
        self.assertEqual([m.tipus for _c, ms in p.capitols for m in ms], ["nota"])
        QTest.keyClick(p.llista, Qt.Key.Key_Escape)
        self.assertIs(self.f.esquerra.currentWidget(), self.f.arbre)

    def test_navegar_i_acceptar_al_panell(self):
        self.f.obre_element(self.f.projecte.capitols[0])
        p = self.f.mostra_marques()
        pare = next(p.llista.topLevelItem(i) for i in range(p.llista.topLevelItemCount())
                    if p.llista.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) is self.lorem)
        p.llista.setCurrentItem(pare.child(0))
        p._ves(pare.child(0), ves=False)
        self.assertIs(self.f.element, self.lorem)
        self.assertEqual(self.f.editor.textCursor().selectedText(), "{++incididunt++}")
        p.b_accepta.click()
        text = self.f.editor.text_cru()
        self.assertIn("tempor incididunt ut", text)
        # Queda seleccionada la següent (el tret), i l'editor hi és.
        self.assertEqual(p.actual()[1].tipus, "tret")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "{--et dolore--}")
        p.b_rebutja.click()
        self.assertIn("ut labore et dolore magna", self.f.editor.text_cru())
        self.assertEqual(p.actual()[1].tipus, "substitucio")
        self.assertTrue(p.b_rebutja.isEnabled())
        p.b_accepta.click()  # la substitució
        self.assertIn("magna\naliquam.", self.f.editor.text_cru())
        self.assertEqual(p.actual()[1].tipus, "comentari")
        self.assertFalse(p.b_rebutja.isEnabled())
        self.assertEqual(p.b_accepta.text(), "Tanca")
        # Es desfà pas a pas.
        self.f.editor.undo()
        self.assertIn("{~~aliqua~>aliquam~~}", self.f.editor.text_cru())
        self.f.editor.undo()
        self.assertIn("{--et dolore--}", self.f.editor.text_cru())

    def test_al_cursor_i_seguent(self):
        self.f.obre_element(self.lorem)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.Start)
        self.assertTrue(self.f.salta_marca(1))
        self.assertEqual(self.f.editor.textCursor().selectedText(), "{++incididunt++}")
        self.assertTrue(self.f.salta_marca(1))
        self.assertEqual(self.f.editor.textCursor().selectedText(), "{--et dolore--}")
        self.assertTrue(self.f.resol_marca(True))
        self.assertIn("ut labore magna", self.f.editor.text_cru())
        self.assertTrue(self.f.salta_marca(-1))
        self.assertEqual(self.f.editor.textCursor().selectedText(), "{++incididunt++}")
        self.assertTrue(self.f.resol_marca(False))
        self.assertIn("tempor ut labore", self.f.editor.text_cru())
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.assertTrue(self.f.salta_marca(1))  # torna a començar
        self.assertTrue(self.f.editor.textCursor().selectedText().startswith("{~~"))

    def test_rebutjar_una_nota_no_fa_res(self):
        self.f.obre_element(self.lorem)
        text = self.f.editor.text_cru()
        c = self.f.editor.textCursor()
        c.setPosition(text.index("%%nota") + 3)
        self.f.editor.setTextCursor(c)
        self.assertFalse(self.f.resol_marca(False))
        self.assertEqual(self.f.editor.text_cru(), text)
        self.assertTrue(self.f.resol_marca(True))
        self.assertNotIn("%%", self.f.editor.text_cru())

    def test_totes_del_capitol_en_un_pas(self):
        self.f.obre_element(self.lorem)
        abans = self.f.editor.text_cru()
        self.assertTrue(self.f.resol_totes(self.lorem, True))
        text = self.f.editor.text_cru()
        self.assertNotIn("{++", text)
        self.assertNotIn("{--", text)
        self.assertIn("%%nota", text)  # les notes per a mi no es toquen
        self.assertTrue(self.missatges)  # s'ha preguntat
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), abans)

    def test_capitol_tancat_demana_permis(self):
        tancat = self.capitol("20-dolor-sit.md")
        self.f.obre_element(tancat)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.f.editor.setReadOnly(False)
        self.f.editor.insertPlainText(" TODO mirar")
        self.f.editor.setReadOnly(True)
        c = self.f.editor.textCursor()
        c.setPosition(self.f.editor.text_cru().rindex("TODO") + 1)
        self.f.editor.setTextCursor(c)
        self.missatges.clear()
        self.assertTrue(self.f.resol_marca(True))  # la pregunta del capítol tancat diu que sí
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertNotIn("TODO", self.f.editor.text_cru())

    def test_es_refa_quan_s_escriu(self):
        self.f.obre_element(self.lorem)
        p = self.f.mostra_marques()
        n = len([m for c, ms in p.capitols if c is self.lorem for m in ms])
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " TODO mirar")
        self.assertTrue(self.f._t_marques.isActive())
        self.f._t_marques.timeout.emit()
        self.assertEqual(len([m for c, ms in p.capitols if c is self.lorem for m in ms]), n + 1)


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class Estadistiques(BaseFinestra):
    def test_apunta_avui_i_mostra_el_diari(self):
        from datetime import date

        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " una dues tres quatre")
        self.assertTrue(self.f.desa())
        d = self.f.mostra_estadistiques()
        self.assertTrue((self.projecte / ".fabula" / "diari.csv").is_file())
        self.assertEqual(d.xifres["Avui"].text(), "4")
        self.assertIn(date.today().isoformat(), [d.t_dies.item(i, 0).text() for i in range(d.t_dies.rowCount())])
        self.assertEqual(d.grafic.dies[-1].paraules, 4)
        d.periode.setCurrentIndex(d.periode.count() - 1)  # des del primer dia
        self.assertEqual(d.grafic.dies[-1].data, date.today())
        d.close()

    def test_manuscrit(self):
        d = self.f.mostra_estadistiques()
        self.assertEqual(d.t_capitols.rowCount(), len(self.f.projecte.capitols))
        self.assertEqual(d.t_capitols.item(0, 0).text(), self.f.projecte.capitols[0].titol)
        estats = [d.t_estats.item(i, 0).text() for i in range(d.t_estats.rowCount())]
        self.assertEqual(estats[: len(self.f.projecte.estats)], self.f.projecte.estats)
        self.assertIn("capítols", d.l_total.text())
        d.close()

    def test_objectiu_i_data_limit(self):
        # El projecte de prova té objectiu: 80000 i data-limit: 2027-06-30.
        d = self.f.mostra_estadistiques()
        self.assertIn("per a l'objectiu de 80.000", d.l_objectiu.text())
        self.assertIn("Data límit: 30/06/2027", d.l_objectiu.text())
        d.close()
        cami = self.projecte / "projecte.md"
        cami.write_text(cami.read_text(encoding="utf-8").replace("objectiu: 80000\n", ""),
                        encoding="utf-8", newline="")
        from noto.nucli.projecte import Projecte
        from noto.ui.estadistiques import DialegEstadistiques

        sense = DialegEstadistiques(Projecte.obre(self.projecte))
        self.assertIn("Dades del projecte", sense.l_objectiu.text())
        sense.close()

    def test_personatges_llocs_i_temps(self):
        d = self.f.mostra_estadistiques()
        t = d.t_personatges
        self.assertEqual([t.item(i, 0).text() for i in range(t.rowCount())], ["Anna Puig", "Neus Roig"])
        self.assertEqual(t.item(0, 3).text(), "3")  # mencions
        self.assertEqual(t.item(0, 4).text(), "2")  # POV a dues escenes
        self.assertEqual(t.item(0, 10).text(), "consectetur › Quis autem")
        self.assertTrue(t.isColumnHidden(8))  # cap fitxa no té naixement: sense edat
        self.assertIn("El POV és a 3 de 7 escenes", d.l_personatges.text())
        self.assertEqual(d.t_llocs.item(0, 8).text(), "Anna Puig, Neus Roig")
        self.assertEqual(d.t_parelles.item(0, 2).text(), "3")
        self.assertEqual(d.franja.llegenda, ["Anna Puig", "Neus Roig"])
        self.assertEqual(d.t_revisa.rowCount(), 4)
        self.assertIn("La història va de 1936-07-18", d.l_temps.text())
        self.assertEqual(d.t_elipsis.item(0, 2).text(), "12")
        self.assertEqual(d.t_periodes.rowCount(), 2)
        d.close()

    def test_no_es_modal_i_nomes_n_hi_ha_una(self):
        d = self.f.mostra_estadistiques()
        self.assertFalse(d.isModal())
        self.assertIsNone(QApplication.activeModalWidget())  # l'editor es pot fer servir
        d.pestanyes.setCurrentIndex(2)
        d.move(d.x() + 40, d.y())
        lloc = d.geometry()
        d2 = self.f.mostra_estadistiques()  # la refà, al mateix lloc i pestanya
        self.assertEqual([w for w in QApplication.topLevelWidgets()
                          if isinstance(w, type(d2)) and w.isVisible()], [d2])
        self.assertEqual((d2.geometry(), d2.pestanyes.currentIndex()), (lloc, 2))
        self.assertIs(self.f._estadistiques, d2)
        self.assertTrue(self.f.tanca_projecte())  # és del projecte: es tanca amb ell
        self.assertFalse(d2.isVisible())
        self.assertIsNone(self.f._estadistiques)

    def test_doble_clic_al_nom_obre_la_fitxa(self):
        lorem = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(lorem)
        d = self.f.mostra_estadistiques()
        t = d.t_personatges
        t.itemDoubleClicked.emit(t.item(0, 0))
        self.assertEqual(self.f.element.titol, "Anna Puig")
        t.itemDoubleClicked.emit(t.item(0, 1))  # una xifra: la primera escena, no la fitxa
        self.assertIs(self.f.element, lorem)
        p = d.t_parelles
        p.itemDoubleClicked.emit(p.item(0, 1))
        self.assertEqual(self.f.element.titol, p.item(0, 1).text())
        self.f.obre_element(lorem)
        p.itemDoubleClicked.emit(p.item(0, 2))  # el nombre d'escenes no porta enlloc
        self.assertIs(self.f.element, lorem)
        d.close()

    def test_edat_en_una_data(self):
        d = self.f.mostra_estadistiques()
        self.assertFalse(hasattr(d, "t_edats"))  # cap fitxa no té naixement
        d.close()
        cami = self.projecte / "personatges" / "anna-puig.md"
        cami.write_text(cami.read_text(encoding="utf-8").replace("---\n", "---\nnaixement: 1915-07-20\n", 1),
                        encoding="utf-8", newline="")
        self.f.obre_projecte(self.projecte)
        d = self.f.mostra_estadistiques()
        self.assertEqual(d.e_data_edat.text(), "1936-07-18")  # la primera data de la història
        self.assertEqual([(d.t_edats.item(0, 0).text(), d.t_edats.item(0, 1).text())], [("Anna Puig", "20")])
        d.e_data_edat.setText("1910")
        self.assertEqual(d.t_edats.item(0, 2).text(), "encara no ha nascut")
        d.e_data_edat.setText("1 d'octubre de 1950")
        self.assertEqual(d.t_edats.item(0, 1).text(), "35")
        d.e_data_edat.setText("algun dia")
        self.assertEqual(d.t_edats.rowCount(), 0)
        self.assertEqual(d.l_data_edat.text(), "Aquesta data no s'entén.")
        d.e_data_edat.setText("1936")
        d.t_edats.itemDoubleClicked.emit(d.t_edats.item(0, 0))
        self.assertEqual(self.f.element.titol, "Anna Puig")
        d.close()

    def test_el_text_de_l_editor_i_anar_a_l_escena(self):
        consectetur = self.capitol("30-consectetur.md")
        self.f.obre_element(consectetur)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, " La Neus i la Neus.")  # sense desar
        d = self.f.mostra_estadistiques()
        revisa = [(d.t_revisa.item(i, 0).text(), d.t_revisa.item(i, 1).text()) for i in range(d.t_revisa.rowCount())]
        self.assertIn(("consectetur › Quis autem", "Neus Roig"), revisa)
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        fila = revisa.index(("consectetur › Quis autem", "Neus Roig"))
        d.t_revisa.itemDoubleClicked.emit(d.t_revisa.item(fila, 2))
        self.assertIs(self.f.element, consectetur)
        self.assertIn("### Quis autem", self.f.editor.textCursor().block().text())
        d.close()


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class Instantanies(BaseFinestra):
    def setUp(self):
        super().setUp()
        self.lorem = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(self.lorem)

    def llista(self):
        from noto.nucli import versions

        return versions.llista(self.projecte, self.lorem.relatiu)

    def test_desa_una_instantania_i_no_en_repeteix(self):
        abans = len(self.llista())
        cami = self.f.desa_instantania()
        self.assertEqual(cami.read_bytes(), self.lorem.cami.read_bytes())
        self.assertRegex(cami.name, r"^10-lorem-ipsum\.\d{8}-\d{6}\.md$")  # el nom que llegeix Fàbula
        self.assertEqual(len(self.llista()), abans + 1)
        self.f.desa_instantania()
        self.assertEqual(len(self.llista()), abans + 1)
        self.assertIn("idèntica", self.f.statusBar().currentMessage())

    def test_recupera_una_versio_i_es_desfa(self):
        self.f.desa_instantania()
        original = self.f.editor.text_cru()
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, "Afegit despres.")
        self.assertTrue(self.f.desa())
        triades = []

        def tria(dialeg):
            self.assertEqual(dialeg.llista.count(), len(self.llista()))
            self.assertIn("Lorem ipsum", dialeg.text.toPlainText())
            triades.append(dialeg.versions[0])
            return dialeg.versions[0]

        self.f.demana_versio = tria
        self.assertTrue(self.f.mostra_versions())
        self.assertEqual(self.f.editor.text_cru(), original)
        self.assertEqual(self.lorem.cami.read_text(encoding="utf-8"), original)
        # L'estat d'abans de recuperar també és a .versions/.
        self.assertTrue(any("Afegit despres." in p.read_text(encoding="utf-8") for p in self.llista()))
        self.f.editor.undo()
        self.assertIn("Afegit despres.", self.f.editor.text_cru())

    def test_el_dialeg(self):
        from noto.nucli import versions
        from noto.ui.versions import DialegVersions

        self.f.desa_instantania()
        vs = versions.versions(self.projecte, self.lorem.relatiu)
        d = DialegVersions(self.lorem.titol, vs, self.lorem.paraules + 5)
        self.assertIn("(-5)", d.llista.item(0).text())
        d._recupera()
        self.assertIs(d.triada, vs[0])
        buit = DialegVersions("x", [], 0)
        self.assertFalse(buit.b_recupera.isEnabled())
        self.assertFalse(buit.pestanyes.isTabEnabled(1))

    def test_el_dialeg_ensenya_els_canvis(self):
        from noto.nucli import versions
        from noto.ui.versions import DialegVersions

        cap = "---\nid: {}\n---\n"
        relatiu = "notes/prova.md"
        for hora, text in ((9, cap.format("a1111111") + "Un dos tres.\n\nQuatre.\n"),
                           (10, cap.format("b2222222") + "Un dos sis tres.\n\nCinc, quatre.\n")):
            versions.desa(self.projecte, relatiu, text.encode(), datetime(2026, 12, 1, hora))
        d = DialegVersions("x", versions.versions(self.projecte, relatiu), 0,
                           actual=cap.format("b2222222") + "Un dos sis tres.\r\n\r\nCinc, quatre.\r\n")
        self.assertEqual(d.canvis.text.toPlainText(), "")  # no es compara fins que es demana
        d.pestanyes.setCurrentWidget(d.canvis)
        self.assertEqual(d.canvis.llocs, [])  # la darrera és igual que ara (els salts no compten)
        self.assertIn("igual", d.canvis.quants.text())
        d.llista.setCurrentRow(1)
        self.assertEqual(len(d.canvis.llocs), 2)  # l'`id:` no hi surt: en recuperar-la, no canvia
        self.assertIn("Un dos sis tres.", d.canvis.text.toPlainText())
        cursor = d.canvis.text.textCursor()
        self.assertEqual(cursor.position(), d.canvis.llocs[0])
        cursor.movePosition(QTextCursor.MoveOperation.Right)
        cursor.movePosition(QTextCursor.MoveOperation.Right)
        self.assertTrue(cursor.charFormat().fontUnderline())
        self.assertFalse(d.canvis.b_anterior.isEnabled())
        d.canvis.b_seguent.click()
        self.assertEqual(d.canvis.actual, 1)
        marques = d.canvis.text.extraSelections()  # amb nom: el cursor és d'elles
        self.assertIn("Cinc", marques[0].cursor.selectedText())
        self.assertFalse(d.canvis.b_seguent.isEnabled())

    def test_el_panell_del_lateral_dret(self):
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.assertEqual(list(self.f.dret.botons)[-1], "versions")  # el darrer botó
        self.f.dret.botons["versions"].click()
        p = self.f.versions
        self.assertTrue(p.isVisible())
        self.assertIn(self.lorem.titol, p.titol.text())
        abans = len(self.llista())
        p.b_fes.click()
        self.assertEqual(len(self.llista()), abans + 1)
        self.assertEqual(p.vista.triada().cami, self.llista()[-1])  # la nova queda triada
        p.b_fes.click()  # idèntica: no se'n fa cap més
        self.assertEqual(len(self.llista()), abans + 1)
        self.assertEqual(p.vista.llista.count(), len(self.llista()))
        self.assertIn("Lorem ipsum", p.vista.text.toPlainText())
        self.assertTrue(p.b_recupera.isEnabled())
        # Mentre s'escriu, els canvis fins ara es posen al dia, i la triada es queda.
        original = self.f.editor.text_cru()
        triada = p.vista.triada()
        p.vista.pestanyes.setCurrentWidget(p.vista.canvis)
        self.assertEqual(p.vista.canvis.llocs, [])
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, "Afegit despres.")
        self.assertTrue(self.f._t_marques.isActive())
        self.f._t_marques.timeout.emit()
        self.assertEqual(len(p.vista.canvis.llocs), 1)
        self.assertIn("Afegit despres.", p.vista.canvis.text.toPlainText())
        self.assertTrue(self.f.desa())
        self.assertEqual(p.vista.triada().cami, triada.cami)
        # Un doble clic no en recupera cap; el botó, sí, i es desfà.
        p.vista.llista.itemActivated.emit(p.vista.llista.currentItem())
        self.assertNotEqual(self.f.editor.text_cru(), original)
        p.b_recupera.click()
        self.assertEqual(self.f.editor.text_cru(), original)
        self.assertEqual(p.vista.llista.count(), len(self.llista()))  # amb la d'abans de recuperar
        self.f.editor.undo()
        self.assertIn("Afegit despres.", self.f.editor.text_cru())
        # Segueix el document obert, i Esc torna el teclat a l'editor.
        altre = self.capitol("30-consectetur.md")
        self.f.obre_element(altre)
        self.assertIn(altre.titol, p.titol.text())
        p.vista.llista.setFocus()
        QTest.keyClick(p.vista.llista, Qt.Key.Key_Escape)
        self.assertTrue(self.f.editor.hasFocus())
        self.f.tanca_document()
        self.assertEqual(p.vista.llista.count(), 0)
        self.assertFalse(p.b_recupera.isEnabled())
        self.assertFalse(p.b_fes.isEnabled())

    def accio_historic(self):
        return next((a for a in self.f.menu_arbre().actions() if a.text() == "Obre l'&històric de versions…"), None)

    def test_des_de_l_arbre_sense_obrir_el_document(self):
        from noto.nucli import versions

        altre = self.capitol("30-consectetur.md")
        original = altre.cami.read_text(encoding="utf-8")
        versions.desa(self.projecte, altre.relatiu, original.encode("utf-8"), datetime(2026, 12, 1, 9))
        altre.cami.write_text(original + "\nAfegit fora.\n", encoding="utf-8", newline="")
        self.f.arbre.setCurrentItem(self.f._items[id(altre)])
        self.f.obre_element(self.lorem)
        self.f.arbre.blockSignals(True)
        self.f.arbre.setCurrentItem(self.f._items[id(altre)])
        self.f.arbre.blockSignals(False)
        vistos = []

        def mira(dialeg):
            vistos.append(dialeg)
            return None

        self.f.demana_versio = mira
        self.accio_historic().trigger()
        self.assertIs(self.f.element, self.lorem)  # mirar-les no canvia l'editor
        self.assertIn("consectetur", vistos[0].windowTitle())
        self.assertIn("Afegit fora.", vistos[0].actual)  # el que hi ha al disc
        self.f.demana_versio = lambda d: d.versions[-1]
        self.accio_historic().trigger()
        self.assertIs(self.f.element, altre)
        self.assertEqual(altre.cami.read_text(encoding="utf-8"), original)
        self.assertTrue(any("Afegit fora." in p.read_text(encoding="utf-8")
                            for p in versions.llista(self.projecte, altre.relatiu)))

    def test_nomes_sobre_un_document(self):
        self.f.arbre.setCurrentItem(self.f._items[id(self.lorem)].parent())
        self.assertIsNone(self.accio_historic())


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class CarpetaQueNoHiEs(BaseFinestra):
    def test_avisa_i_no_canvia_el_projecte(self):
        obert = self.f.projecte
        self.assertFalse(self.f.obre_projecte(self.tmp / "no-hi-es"))
        self.assertEqual(self.missatges, ["Obre un projecte"])
        self.assertIs(self.f.projecte, obert)

    def test_amb_una_carpeta_no_s_obre_el_darrer(self):
        f = FinestraPrincipal(obre_darrer=False)
        try:
            QApplication.processEvents()
            self.assertIsNone(f.projecte)  # el darrer era el de la prova, i no s'ha obert
        finally:
            f.close()


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class SaltAEscenaAmbParagrafsLlargs(BaseFinestra):
    """La vista no es pot desplaçar pel número de paràgraf: un paràgraf llarg ocupa
    diverses línies de pantalla (passava amb el llibre gran)."""

    def setUp(self):
        super().setUp()
        self.f.resize(900, 600)
        self.f.show()
        frase = "Una frase prou llarga perquè el paràgraf ocupi unes quantes línies a la pantalla. " * 8
        escenes = "".join(f"### Escena {i}\n\n" + (frase + "\n\n") * 12 for i in range(1, 6))
        self.f.editor.posa_text(f"---\nid: abcdef01\n---\n\n# Llarg\n\n{escenes}")
        self.app.processEvents()

    def test_l_escena_queda_a_dalt(self):
        for i in (3, 0, 2, 4, 1):
            self.f._ves_a_escena(i)
            self.app.processEvents()
            self.assertEqual(self.f.editor.textCursor().block().text(), f"### Escena {i + 1}")
            self.assertEqual(self.f.editor.firstVisibleBlock().text(), f"### Escena {i + 1}")


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class PlaDelLlibre(BaseFinestra):
    """El Pla (§37): les mateixes files que la taula, en targetes."""

    def setUp(self):
        super().setUp()
        from noto.ui import outliner, pla
        from noto.ui.config import config
        self.o, self.m = outliner, pla
        self.f.show()
        self.assertTrue(self.f.mostra_outliner(True))
        self.ol = self.f.outliner
        self.addCleanup(config().remove, "finestra/outliner_vista")
        self.ol.posa_vista(self.o.PLA)
        self.v = self.ol.vista_pla
        QApplication.processEvents()

    def llegeix(self, nom):
        return self.capitol(nom).cami.read_text(encoding="utf-8")

    def tria(self, nom, escena=None):
        self.assertTrue(self.ol.selecciona(self.capitol(nom), escena))

    def escriu(self, text):
        self.v._editor.selectAll()
        self.v._editor.insertPlainText(text) if hasattr(self.v._editor, "insertPlainText") else self.v._editor.setText(text)

    def tecla(self, tecla, mod=Qt.KeyboardModifier.NoModifier):
        QTest.keyClick(self.v._editor or self.v, tecla, mod)

    def test_mostra_capitols_i_escenes(self):
        self.assertTrue(self.v.isVisible())
        self.assertFalse(self.ol.vista.isVisible())
        self.assertFalse(self.ol.b_columnes.isVisible())
        lorem = [p for p in self.v.peces if p.capitol is self.capitol("10-lorem-ipsum.md")]
        self.assertEqual([p.escena for p in lorem], [None, 0, 1])
        self.assertEqual(lorem[2].sinopsi, "Una escena sense pov propi")
        self.assertEqual(lorem[1].sinopsi, "")  # la del capítol no s'hereta
        self.assertTrue(lorem[0].marc.contains(lorem[1].marc))
        self.ol.b_escenes.setChecked(False)
        self.assertTrue(all(p.escena is None for p in self.v.peces))
        self.assertEqual(len(self.v.peces), len(self.f.projecte.capitols))

    def test_edita_la_sinopsi_i_tab_passa_a_la_seguent(self):
        self.tria("10-lorem-ipsum.md")
        self.tecla(Qt.Key.Key_Return)
        self.assertTrue(self.v.editant)
        self.escriu("Primer; paràgraf.\nSegon.")
        self.tecla(Qt.Key.Key_Tab)
        self.assertIn("\nsinopsi: Primer; paràgraf. ¶ Segon.\n", self.llegeix("10-lorem-ipsum.md"))
        self.assertTrue(self.v.editant)  # ja és a la de la primera escena
        self.assertEqual(self.ol.actual()[1], 0)
        self.escriu("Una; dues")
        self.tecla(Qt.Key.Key_Escape)
        self.assertFalse(self.v.editant)
        self.assertTrue(self.f.outliner_visible())  # Esc no ha sortit de l'outliner
        self.assertIn("sinopsi: Una； dues", self.llegeix("10-lorem-ipsum.md"))
        self.assertEqual(self.v.actual().sinopsi, "Una; dues")

    def test_un_capitol_que_no_es_obert(self):
        obert = self.f.element
        self.tria("30-consectetur.md")
        self.v.edita(self.m.SINOPSI)
        self.escriu("Nova")
        self.v.acaba_edicio()
        self.assertIn("sinopsi: Nova\n", self.llegeix("30-consectetur.md"))
        self.assertIs(self.f.element, obert)

    def test_el_que_s_escriu_no_es_perd(self):
        for surt in (lambda: self.f.mostra_outliner(False), lambda: self.ol.posa_vista(self.o.MANUSCRIT), self.f.desa,
                     self.f.deixa_document, lambda: self.ol.cerca.setText("dolor sit")):
            with self.subTest(surt=surt):
                self.f.mostra_outliner(True)
                self.ol.cerca.clear()
                self.ol.posa_vista(self.o.PLA)
                self.tria("30-consectetur.md")
                self.v.edita(self.m.SINOPSI)
                text = f"Escrit {id(surt)}"
                self.escriu(text)
                surt()
                self.assertFalse(self.v.editant)
                self.assertIn(f"sinopsi: {text}\n", self.llegeix("30-consectetur.md"))

    def test_si_no_es_pot_desar_el_text_es_queda(self):
        self.tria("30-consectetur.md")
        self.v.edita(self.m.SINOPSI)
        self.escriu("Molta feina")
        with mock.patch("noto.nucli.metadades.aplica", side_effect=OSError("disc ple")):
            self.v.acaba_edicio()
        self.assertTrue(self.v.editant)
        self.assertEqual(self.v._editor.toPlainText(), "Molta feina")
        self.v.acaba_edicio()
        self.assertIn("sinopsi: Molta feina\n", self.llegeix("30-consectetur.md"))

    def test_refer_la_vista_no_tanca_el_camp(self):
        self.tria("30-consectetur.md")
        self.v.edita(self.m.SINOPSI)
        self.escriu("A mitges")
        self.ol.omple(self.f.projecte)
        self.assertTrue(self.v.editant)
        self.assertEqual(self.v._editor.toPlainText(), "A mitges")

    def test_titols(self):
        self.tria("10-lorem-ipsum.md", 1)
        self.f.canvia_titol()  # F2
        self.escriu("Nou títol")
        self.tecla(Qt.Key.Key_Return)  # i passa a la sinopsi
        self.assertIn("### Nou títol\n<!-- personatges:", self.llegeix("10-lorem-ipsum.md"))
        self.assertEqual(self.v._editat[1], self.m.SINOPSI)
        self.v.acaba_edicio()
        self.tria("30-consectetur.md")
        self.f.canvia_titol()
        self.escriu("Rebatejat")
        self.v.acaba_edicio()
        self.assertIn("Rebatejat", [c.titol for c in self.f.projecte.capitols])

    def test_escena_nova(self):
        self.f.demana_peca = lambda _t: ("La clau", "No entra; han canviat\nel pany.")
        self.ol.nova_peca.emit(self.capitol("10-lorem-ipsum.md"), None)
        c = self.capitol("10-lorem-ipsum.md")
        self.assertEqual([e.titol for e in c.escenes][-1], "La clau")
        self.assertIn("### La clau\n<!-- sinopsi: No entra； han canviat ¶ el pany. -->\n", self.llegeix("10-lorem-ipsum.md"))
        self.assertTrue(self.f.pla_visible())
        self.assertEqual(self.v.actual().titol, "La clau")
        self.tria("10-lorem-ipsum.md", 0)
        self.f.demana_peca = lambda _t: ("Entremig", "")
        self.assertTrue(self.f.escena_nova())
        self.assertEqual(self.capitol("10-lorem-ipsum.md").escenes[1].titol, "Entremig")
        self.assertEqual(self.ol.actual()[1], 1)

    def test_capitol_nou(self):
        self.f.demana_peca = lambda _t: ("Al mig", "Primer.\nSegon.")
        self.tria("10-lorem-ipsum.md")
        obert = self.f.element
        nou = self.f.nou_capitol()
        self.assertEqual(self.f.projecte.capitols[2], nou)
        self.assertIn("sinopsi: Primer. ¶ Segon.\n", nou.cami.read_text(encoding="utf-8"))
        self.assertIs(self.f.element, obert)
        self.assertTrue(self.f.pla_visible())
        self.assertEqual(self.v.actual().titol, "Al mig")
        self.ol.nova_peca.emit(None, None)
        self.assertEqual(self.f.projecte.capitols[-1].titol, "Al mig")
        self.f.demana_peca = lambda _t: None
        n = len(self.f.projecte.capitols)
        self.assertIsNone(self.f.nou_capitol())
        self.assertEqual(len(self.f.projecte.capitols), n)

    def test_un_capitol_bloquejat_no_s_edita(self):
        self.f._canvi_outliner(self.capitol("30-consectetur.md"), None, "tancat", True)
        self.tria("30-consectetur.md")
        self.assertFalse(self.v.edita(self.m.SINOPSI))
        self.assertTrue(self.v.actual().r_nova.isNull())

    def test_teclat_i_ratoli(self):
        self.tria("10-lorem-ipsum.md")
        self.tecla(Qt.Key.Key_Down)
        self.assertEqual(self.ol.actual()[1], 0)
        self.tecla(Qt.Key.Key_Left)
        self.assertIsNone(self.ol.actual()[1])
        self.tecla(Qt.Key.Key_End)
        self.assertIs(self.v.actual(), self.v.peces[-1])
        self.tria("10-lorem-ipsum.md", 0)
        self.v.mostra_actual()
        punt = self.v.actual().r_sinopsi.center()
        punt.setY(punt.y() - self.v.verticalScrollBar().value())
        QTest.mouseClick(self.v.viewport(), Qt.MouseButton.LeftButton, pos=punt)
        self.assertTrue(self.v.editant)  # una de buida, amb un clic
        self.v.acaba_edicio()
        menu = self.f.menu_outliner()
        noms = [a.text().replace("&", "") for a in menu.actions()]
        self.assertIn("Edita la sinopsi", noms)
        self.assertFalse(any("POV" in n for n in noms))
        self.v.grab()

    def test_l_accio_i_la_composicio(self):
        self.f.mostra_pla()
        self.assertFalse(self.f.outliner_visible())
        self.f.mostra_pla()
        self.assertTrue(self.f.pla_visible())
        d = self.f._composicio_d_ara()
        self.assertEqual(d["outliner"], "pla")
        self.ol.posa_vista(self.o.TEMPS)
        self.f._restaura_vista(d)
        self.assertTrue(self.f.pla_visible())


class MouAlPla(BaseFinestra):
    """Arrossegar al Pla, la safata i desfer (§37, fase 2)."""

    A, B = "10-lorem-ipsum.md", "30-consectetur.md"

    def setUp(self):
        super().setUp()
        from noto.nucli import safata
        from noto.ui.config import config
        self.sf = safata
        self.addCleanup(config().remove, "finestra/outliner_vista")
        self.f.resize(1200, 900)
        self.f.show()
        self.f.mostra_pla()
        self.ol = self.f.outliner
        self.v = self.ol.vista_pla
        QApplication.processEvents()

    def disc(self):
        arrel = self.f.projecte.arrel
        return {p.relative_to(arrel).as_posix(): p.read_bytes() for g in ("manuscrit", "safata", "notes", "personatges")
                for p in (arrel / g).glob("*.md")}

    def escenes(self, nom):
        return [e.titol for e in self.capitol(nom).escenes]

    def titols(self):
        return [c.titol for c in self.f.projecte.capitols]

    def punt(self, element, escena=None, dalt=True):
        """Un punt de la pantalla a la meitat de dalt (o de baix) d'una peça, que es porta a la vista."""
        self.ol.selecciona(element, escena)
        self.v.mostra_actual()
        r = self.v._peca_de((element.cami, escena)).marc
        y = r.top() + 6 if dalt else r.bottom() - 6
        return self.v.viewport().mapToGlobal(QPoint(r.left() + 8, y - self.v.verticalScrollBar().value()))

    def ratoli(self, giny, tipus, punt, boto=True):
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QMouseEvent
        esquerre, cap = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        T = QEvent.Type
        QApplication.sendEvent(giny.viewport(), QMouseEvent(
            {"prem": T.MouseButtonPress, "mou": T.MouseMove, "deixa": T.MouseButtonRelease}[tipus],
            QPointF(giny.viewport().mapFromGlobal(punt)), QPointF(punt),
            cap if tipus == "mou" else esquerre, cap if tipus == "deixa" else esquerre, Qt.KeyboardModifier.NoModifier))

    def arrossega(self, giny, d_on, fins, deixa=True):
        self.ratoli(giny, "prem", d_on)
        self.ratoli(giny, "mou", d_on + QPoint(0, 30))
        self.ratoli(giny, "mou", fins)
        if deixa:
            self.ratoli(giny, "deixa", fins)

    def a_la_safata(self):
        return self.ol.safata.viewport().mapToGlobal(self.ol.safata.viewport().rect().center())

    def test_arrossega_un_capitol(self):
        caps, abans = self.titols(), self.disc()
        c = self.f.projecte.capitols
        d_on = self.punt(c[0])
        self.v.verticalScrollBar().setValue(0)
        r = self.v._peca_de((c[1].cami, None)).marc
        fins = self.v.viewport().mapToGlobal(QPoint(r.left() + 8, min(r.bottom() - 2, self.v.viewport().height() - 2)))
        self.arrossega(self.v, d_on, fins, deixa=False)
        self.assertIsNotNone(self.v.arrossegat)
        self.v.grab()
        self.ratoli(self.v, "deixa", fins)
        self.assertEqual(self.titols(), [caps[1], caps[0], *caps[2:]])
        self.assertTrue(self.f.pla_visible())
        self.assertTrue(self.ol.b_desfes.isEnabled())
        self.v.setFocus()
        QTest.keyClick(self.v, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.disc(), abans)
        self.assertEqual(self.titols(), caps)
        self.assertFalse(self.ol.b_desfes.isEnabled())
        self.assertTrue(self.f.desfes_moviment(refes=True))
        self.assertEqual(self.titols(), [caps[1], caps[0], *caps[2:]])

    def test_arrossega_una_escena_a_un_punt_d_un_altre_capitol(self):
        a, b = self.capitol(self.A), self.capitol(self.B)
        titol, altres = a.escenes[1].titol, self.escenes(self.B)
        self.f.mou_capitol(b, self.f.projecte.capitols.index(a) + 1)  # de costat, que càpiguen a la vista
        abans = self.disc()
        fins = self.punt(b, 1)
        d_on = self.punt(a, 1)
        r = self.v._peca_de((b.cami, 1)).marc
        fins = self.v.viewport().mapToGlobal(QPoint(r.left() + 8, r.top() + 4 - self.v.verticalScrollBar().value()))
        self.arrossega(self.v, d_on, fins)
        self.assertEqual([e.titol for e in b.escenes], [altres[0], titol, altres[1]])
        self.assertNotIn(titol, [e.titol for e in a.escenes])
        self.assertEqual(self.ol.actual(), (b, 1))
        self.assertTrue(self.f.desfes_moviment())
        self.assertEqual(self.disc(), abans)

    def test_dins_del_capitol_i_deixar_la_on_era(self):
        a = self.capitol(self.A)
        una, dues = self.escenes(self.A)
        abans = self.disc()
        self.arrossega(self.v, self.punt(a, 0), self.punt(a, 0, dalt=False) + QPoint(3, 0))
        self.assertEqual(self.disc(), abans)
        self.arrossega(self.v, self.punt(a, 0), self.punt(a, 1, dalt=False))
        self.assertEqual(self.escenes(self.A), [dues, una])
        self.f.desfes_moviment()
        self.assertEqual(self.disc(), abans)

    def test_esc_cancella(self):
        a, abans = self.capitol(self.A), self.disc()
        self.arrossega(self.v, self.punt(a, 0), self.a_la_safata(), deixa=False)
        self.assertTrue(self.ol.safata.ressaltada)
        QTest.keyClick(self.v, Qt.Key.Key_Escape)
        self.assertIsNone(self.v.arrossegat)
        self.assertIsNone(QApplication.overrideCursor())
        self.ratoli(self.v, "deixa", self.a_la_safata())
        self.assertEqual(self.disc(), abans)
        self.assertTrue(self.f.outliner_visible())

    def test_el_capitol_obert_a_la_safata_i_tornar(self):
        a = self.capitol(self.A)
        self.assertTrue(self.f.obre_element(a))
        self.f.consulta_element(a)
        abans, caps, paraules = self.disc(), self.titols(), a.paraules
        total = self.f.projecte.paraules
        self.arrossega(self.v, self.punt(a), self.a_la_safata())
        (f,) = self.sf.capitols(self.f.projecte)
        self.assertIs(self.f.element, f)
        self.assertIs(self.f.consulta.element, f)
        self.assertEqual(self.f.projecte.paraules, total - paraules)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.f.editor.insertPlainText("\n\nEscrit a la safata.")
        self.assertTrue(self.f.desa())
        self.assertTrue(self.f.desfes_moviment())  # només s'havia mogut: conserva el text nou
        self.assertEqual(self.titols(), caps)
        self.assertIn("Escrit a la safata.", self.capitol(self.A).document.text())
        self.assertIs(self.f.element, self.capitol(self.A))
        self.assertEqual({k: v for k, v in self.disc().items() if self.A not in k},
                         {k: v for k, v in abans.items() if self.A not in k})

    def test_de_la_safata_al_manuscrit(self):
        a, b = self.capitol(self.A), self.capitol(self.B)
        titol = a.escenes[0].titol
        self.assertTrue(self.f.mou_peca(a, 0, self.sf.SAFATA))
        s = self.ol.safata
        self.assertEqual([(t.titol, t.escena) for t in s.targetes], [(titol, 0)])
        s.grab()
        QApplication.processEvents()
        fins = self.punt(b, 0)
        d_on = s.viewport().mapToGlobal(s.targetes[0].marc.center())
        self.arrossega(s, d_on, fins)
        self.assertEqual([e.titol for e in b.escenes][0], titol)
        self.assertEqual(s.targetes, [])
        self.f.mou_peca(b, None, self.sf.SAFATA)
        (t,) = s.targetes
        self.assertIsNone(t.escena)
        self.ol.selecciona(self.f.projecte.capitols[0])
        menu = self.f.menu_safata(t.element, None)
        menu.actions()[0].trigger()
        self.assertEqual(self.f.projecte.capitols[1].titol, t.titol)
        self.assertEqual(s.targetes, [])

    def test_si_algu_ha_tocat_el_fitxer_no_es_desfa(self):
        a, b = self.capitol(self.A), self.capitol(self.B)
        self.f.mou_peca(a, 0, b, 0)
        b.cami.write_text(b.cami.read_text(encoding="utf-8") + "\nD'un altre programa.\n", encoding="utf-8", newline="")
        abans = self.disc()
        self.assertFalse(self.f.desfes_moviment())
        self.assertEqual(self.disc(), abans)
        self.assertIn("no es pot desfer", self.f.statusBar().currentMessage())
        self.assertFalse(self.ol.b_desfes.isEnabled())

    def test_el_que_s_escrivia_es_desa_abans_de_moure(self):
        a = self.capitol(self.A)
        self.ol.selecciona(a, None)
        self.v.edita("sinopsi")
        self.v._editor.setPlainText("A mig escriure")
        self.assertTrue(self.f.mou_peca(a, None, self.sf.SAFATA))
        (f,) = self.sf.capitols(self.f.projecte)
        self.assertEqual(f.capcalera.text_de("sinopsi"), "A mig escriure")

    def test_bloquejat(self):
        b = self.capitol(self.B)
        self.f._canvi_outliner(b, None, "tancat", True)
        a, abans = self.capitol(self.A), self.disc()
        self.assertFalse(self.f.mou_peca(a, 0, b, 0))
        self.arrossega(self.v, self.punt(b, 0), self.a_la_safata())
        self.assertEqual(self.disc(), abans)

    def test_amb_filtre_la_posicio_es_la_del_llibre(self):
        caps = self.f.projecte.capitols
        a, b = self.capitol(self.A), self.capitol(self.B)
        self.ol.cerca.setText(b.escenes[0].titol)
        self.assertEqual([p.capitol for p in self.v.peces if p.escena is None], [b])
        self.v.arrossegat = (a, None, "")
        punt = self.punt(b)
        self.assertEqual(self.v._desti_a(punt)[:2], (None, caps.index(b) - 1))  # comptada sense ell
        self.v.arrossegat = None

    def test_teclat(self):
        a = self.capitol(self.A)
        b = self.capitol(self.B)
        una, dues = self.escenes(self.A)
        self.f.mou_capitol(b, self.f.projecte.capitols.index(a) + 1)
        self.ol.selecciona(a, 0)
        self.assertTrue(self.f.mou_capitol_pas(1))
        self.assertEqual([e.titol for e in a.escenes], [dues, una])
        self.assertTrue(self.f.mou_capitol_pas(1))  # al capítol següent, sense preguntar
        self.assertEqual(b.escenes[0].titol, una)
        self.f.desfes_moviment()
        self.f.desfes_moviment()
        self.assertEqual([e.titol for e in a.escenes], [una, dues])
        self.assertFalse(self.f.desfes_moviment())

    def test_en_tancar_el_projecte_s_obliden(self):
        self.f.mou_peca(self.capitol(self.A), None, self.sf.SAFATA)
        self.f.tanca_projecte()
        self.assertEqual(self.f._moviments, [])
        self.assertEqual(self.ol.safata.targetes, [])


class RevisaAlPla(BaseFinestra):
    """Color per estat, llargada, buits i exportar el resum (§37, fase 3)."""

    A, B = "10-lorem-ipsum.md", "30-consectetur.md"

    def setUp(self):
        super().setUp()
        from noto.ui import outliner
        from noto.ui.config import config
        self.o = outliner
        self.addCleanup(config().remove, "finestra/outliner_vista")
        self.addCleanup(config().remove, "resum")
        self.f.resize(1200, 900)
        self.f.show()
        self.f.mostra_pla()
        self.ol = self.f.outliner
        self.v = self.ol.vista_pla

    def peca(self, nom, escena=None):
        return self.v._peca_de((self.capitol(nom).cami, escena))

    def test_estat_propi_i_heretat(self):
        self.assertEqual(self.peca(self.A).estat, "revisat")
        self.assertEqual(self.peca(self.A, 0).estat, "esborrany")
        self.assertIn("esborrany", self.peca(self.A, 0).peu)
        self.assertEqual(self.peca(self.A, 1).estat, "revisat")  # el del capítol: no es repeteix
        self.assertNotIn("revisat", self.peca(self.A, 1).peu)
        n = sum(len(c.escenes) or 1 for c in self.f.projecte.capitols)
        self.assertEqual(sum(self.v.compte_d_estats().values()), n)
        self.assertIn("■", self.ol.resum.text())
        self.v.grab()
        self.ol.posa_vista(self.o.MANUSCRIT)
        self.assertNotIn("■", self.ol.resum.text())

    def test_colors_es_distingeixen_a_tots_els_temes(self):
        from noto.nucli import temes_propis as tp
        from noto.ui import temes
        R = QPalette.ColorRole
        for tema, _nom in temes.noms():
            pal = temes.paleta(tema)
            base, finestra = pal.color(R.Base), pal.color(R.Window)
            fons = (base, finestra, temes.barreja(finestra, pal.color(R.WindowText), 0.05))
            colors = temes.colors_estats(["a", "b", "c", "d", "e"], *fons)
            with self.subTest(tema=tema):
                self.assertEqual(len({c.name() for c in colors.values()}), 5)
                for c in colors.values():
                    self.assertGreaterEqual(min(tp.contrast(c.name(), x.name()) for x in fons), 3)
        self.assertEqual(temes.colors_estats([], base), {})

    def test_llargada(self):
        parts = [p.part for p in self.v.peces if p.escena is None]
        self.assertEqual(max(parts), 1)
        llarg = max(self.f.projecte.capitols, key=lambda c: c.paraules)
        a = self.peca(self.A)
        self.assertAlmostEqual(a.part, a.capitol.paraules / llarg.paraules)
        self.ol.cerca.setText(self.capitol(self.B).escenes[0].titol)  # el filtre no canvia l'escala
        b = self.peca(self.B)
        self.assertAlmostEqual(b.part, b.capitol.paraules / llarg.paraules)

    def test_filtre_de_buits(self):
        c = self.f.projecte.capitols
        self.ol.f_buits.setCurrentIndex(self.ol.f_buits.findData(self.o.SENSE_SINOPSI))
        esperat = {(x.cami, i) for x in c for i, e in enumerate(x.escenes) if not (e.metadades or {}).get("sinopsi")}
        self.assertEqual({p.clau for p in self.v.peces if p.escena is not None}, esperat)
        for vista in (self.o.MANUSCRIT, self.o.TEMPS, self.o.PLA):
            self.ol.posa_vista(vista)  # el filtre val per a totes
        self.ol.f_buits.setCurrentIndex(self.ol.f_buits.findData(self.o.SENSE_TEXT))
        for p in self.v.peces:
            total, escenes = p.capitol.recompte()
            self.assertTrue(p.escena is None or escenes[p.escena] == 0)
        self.f.demana_peca = lambda _t: ("Per escriure", "")
        self.f.nova_peca(self.capitol(self.B))
        self.assertIn("Per escriure", [p.titol for p in self.v.peces])

    def test_omplir_les_sinopsis_buides_amb_tab(self):
        """Amb el filtre, la peça que s'acaba d'omplir desapareix: Tab va a la següent, sense saltar-ne cap."""
        self.ol.f_buits.setCurrentIndex(self.ol.f_buits.findData(self.o.SENSE_SINOPSI))
        buides = [p.clau for p in self.v.peces if p.escena is not None and p.editable]
        i = next(k for k in range(len(buides) - 1) if buides[k][0] == buides[k + 1][0])
        cami, escena = buides[i]
        self.ol.selecciona(self.capitol(cami.name), escena)
        self.v.edita("sinopsi")
        self.v._editor.setPlainText("Ja en té")
        QTest.keyClick(self.v._editor, Qt.Key.Key_Tab)
        self.assertTrue(self.v.editant)
        self.assertEqual(self.v._editat[0], buides[i + 1])
        self.assertIn("Ja en té", self.capitol(cami.name).cami.read_text(encoding="utf-8"))
        self.v.acaba_edicio()

    def test_exporta_el_resum(self):
        abans = {p: p.read_bytes() for p in self.f.projecte.arrel.rglob("*.md")}
        with tempfile.TemporaryDirectory() as d:
            desti = Path(d) / "resum.md"
            self.f.demana_resum = lambda: (True, desti)
            self.f.accions["exporta_resum"].trigger()
            text = desti.read_text(encoding="utf-8")
            self.assertIn("L'Anna arriba al mas i troba el pou tapat.", text)
            self.assertIn("## Consectetur\n\nUna escena sense pov propi", text)
            self.assertNotIn("Duis aute", text)
            self.f.demana_resum = lambda: (False, desti)
            self.assertTrue(self.f.exporta_resum())
            self.assertNotIn("\n## ", desti.read_text(encoding="utf-8"))
        self.assertEqual({p: p.read_bytes() for p in self.f.projecte.arrel.rglob("*.md")}, abans)
        self.f.demana_resum = lambda: None
        self.assertFalse(self.f.exporta_resum())

    def test_dialeg_del_resum(self):
        from noto.ui.config import config
        from noto.ui.resum_pla import DialegResum
        d = DialegResum(self.f.projecte, Path("/tmp/x"), config(), self.f)
        self.assertTrue(d.desti().name.endswith("-resum.md"))
        d.e_desti.setText("/tmp/x/Llibre v1.2")
        self.assertEqual(d.desti().name, "Llibre v1.2.md")
        d.x_escenes.setChecked(False)
        self.assertEqual(d.valors(), (False, Path("/tmp/x/Llibre v1.2.md")))
        self.assertFalse(DialegResum(self.f.projecte, Path("/tmp/x"), config(), self.f).x_escenes.isChecked())


class MenuOutliner(OutlinerUI):
    """El menú del botó dret, els suggeriments i el focus després d'editar."""

    def menu(self, nom, escena=None):
        self.ol.vista.setCurrentIndex(self.fila(nom, escena))
        return self.f.menu_outliner()

    def accio(self, menu, text):
        menus = submenus(menu)
        for a in menu.actions():
            if a.text().replace("&", "").startswith(text):
                return a
            if a in menus and (b := self.accio(menus[a], text)) is not None:
                return b
        return None

    def submenu(self, menu, text):
        return submenus(menu)[self.accio(menu, text)]

    def test_estat_des_del_menu(self):
        c = self.capitol("30-consectetur.md")
        m = self.menu("30-consectetur.md")
        estat = self.submenu(m, "Estat")
        noms = [a.text() for a in estat.actions()]
        self.assertEqual(noms[1:4], self.f.projecte.estats)
        self.assertEqual(noms[4], "corregint (no és a la llista)")  # el que té ara, marcat
        self.assertTrue(estat.actions()[4].isChecked())
        self.accio(estat, "revisat").trigger()
        self.assertIn("estat: revisat\n", c.cami.read_text(encoding="utf-8"))
        self.assertEqual(self.cel("30-consectetur.md", self.o.COL_ESTAT).data(), "revisat")
        # Una escena pot tornar a fer servir el del capítol.
        m = self.menu("10-lorem-ipsum.md", escena=0)
        self.accio(m, "El del capítol").trigger()
        self.assertNotIn("estat: esborrany -->", self.capitol("10-lorem-ipsum.md").cami.read_text(encoding="utf-8"))

    def test_estat_de_diverses_files(self):
        from PySide6.QtCore import QItemSelectionModel
        sel = self.ol.vista.selectionModel()
        self.ol.vista.setCurrentIndex(self.fila("5-proleg.md"))
        for nom, escena in (("30-consectetur.md", None), ("10-lorem-ipsum.md", 0)):
            sel.select(self.fila(nom, escena),
                       QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
        files = self.ol.seleccionades()
        self.assertEqual([(c.cami.name, e) for c, e in files],
                         [("5-proleg.md", None), ("10-lorem-ipsum.md", 0), ("30-consectetur.md", None)])
        m = self.f.menu_outliner()
        estat = self.submenu(m, "Estat de les 3 files")
        self.assertIsNone(self.accio(m, "Edita el POV"))  # només el que val per a totes
        self.accio(estat, "revisat").trigger()
        for nom in ("5-proleg.md", "30-consectetur.md"):
            self.assertIn("estat: revisat\n", self.capitol(nom).cami.read_text(encoding="utf-8"))
            self.assertEqual(self.cel(nom, self.o.COL_ESTAT).data(), "revisat")
        self.assertIn("estat: revisat -->", self.capitol("10-lorem-ipsum.md").cami.read_text(encoding="utf-8"))
        self.assertEqual(len(self.ol.seleccionades()), 3)  # la selecció es conserva
        # Un capítol tancat es deixa.
        self.f._canvi_outliner(self.capitol("30-consectetur.md"), None, "tancat", True)
        self.assertEqual(self.f.estat_a_files([(self.capitol("5-proleg.md"), None),
                                               (self.capitol("30-consectetur.md"), None)], ""), 1)
        self.assertIn("estat: revisat\n", self.capitol("30-consectetur.md").cami.read_text(encoding="utf-8"))
        self.assertNotIn("estat:", self.capitol("5-proleg.md").cami.read_text(encoding="utf-8").split("---")[1])

    def test_edita_un_camp_des_del_menu(self):
        from PySide6.QtWidgets import QComboBox

        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        m = self.menu("30-consectetur.md")
        self.accio(m, "Edita el POV").trigger()
        self.assertEqual(self.ol.vista.currentIndex().column(), self.o.COL_POV)
        self.assertIsInstance(QApplication.focusWidget(), QComboBox)

    def test_tancar_i_obrir(self):
        c = self.capitol("30-consectetur.md")
        self.accio(self.menu("30-consectetur.md"), "Bloqueja el capítol").trigger()
        self.assertTrue(c.tancat)
        m = self.menu("30-consectetur.md")
        self.assertFalse(self.accio(m, "Edita el POV").isEnabled())
        self.assertFalse(self.accio(m, "Estat").isEnabled())
        self.accio(m, "Desbloqueja el capítol").trigger()
        self.assertEqual(self.missatges, ["Capítol bloquejat"])
        self.assertFalse(c.tancat)
        self.assertIsNone(self.accio(self.menu("30-consectetur.md", escena=0), "Bloqueja el capítol"))

    def test_obre_i_consulta(self):
        c = self.capitol("30-consectetur.md")
        self.accio(self.menu("30-consectetur.md"), "Consulta al panell").trigger()
        self.assertIs(self.f.consulta.element, c)
        self.accio(self.menu("30-consectetur.md", escena=0), "Obre a l'editor").trigger()
        self.assertIs(self.f.element, c)
        self.assertFalse(self.f.outliner_visible())

    def test_desplegables_i_suggeriments(self):
        from PySide6.QtWidgets import QComboBox

        delegat = self.ol.vista.itemDelegate()
        pov = delegat.createEditor(self.ol.vista, None, self.cel("30-consectetur.md", self.o.COL_POV))
        self.assertIsInstance(pov, QComboBox)  # un desplegable amb les fitxes de personatges
        self.assertIn("Anna Puig", [pov.itemText(i) for i in range(pov.count())])
        model = pov.completer().model()
        self.assertIn("Anna", [model.index(i, 0).data() for i in range(model.rowCount())])  # i els àlies
        lloc = delegat.createEditor(self.ol.vista, None, self.cel("30-consectetur.md", self.o.COL_LLOC))
        self.assertIn("Mas Roig", [lloc.itemText(i) for i in range(lloc.count())])
        index = self.cel("30-consectetur.md", self.o.COL_LLOC)
        lloc.setCurrentText("Mas Roig")
        delegat.setModelData(lloc, self.ol.filtre, index)
        self.assertIn("lloc: Mas Roig\n", self.capitol("30-consectetur.md").cami.read_text(encoding="utf-8"))

        # Els personatges: el que es tria del desplegable s'afegeix a la llista.
        pers = delegat.createEditor(self.ol.vista, None, self.cel("30-consectetur.md", self.o.COL_PERSONATGES))
        pers.setEditText("Neus")
        pers._abans = pers.currentText()  # com showPopup
        pers.textActivated.emit("Anna Puig")
        self.assertEqual(pers.currentText(), "Neus, Anna Puig")
        pers._abans = pers.currentText()
        pers.textActivated.emit("Anna Puig")  # no es repeteix
        self.assertEqual(pers.currentText(), "Neus, Anna Puig")
        # Escrivint, es completa el darrer nom.
        camp = pers.lineEdit()
        camp.setText("Neus, An")
        camp.setCursorPosition(len("Neus, An"))
        pers.completador._tria("Anna Puig")
        self.assertEqual(camp.text(), "Neus, Anna Puig")

    def test_el_focus_torna_a_l_outliner_despres_d_editar(self):
        self.f.activateWindow()
        self.assertTrue(QTest.qWaitForWindowActive(self.f))
        v = self.ol.vista
        # La sinopsi no té suggeriments: la llista que s'obre és una finestra a part, i sense
        # pantalla (offscreen) desactiva la principal.
        v.setCurrentIndex(self.cel("30-consectetur.md", self.o.COL_SINOPSI))
        v.setFocus()
        for text in ("Una sinopsi", "Una altra"):
            QTest.keyClick(v, Qt.Key.Key_F2)
            editor = QApplication.focusWidget()
            editor.selectAll()
            QTest.keyClicks(editor, text)
            QTest.keyClick(editor, Qt.Key.Key_Return)
            # El focus hi torna quan l'editor de la cel·la ja s'ha tancat (en una màquina
            # lenta, com les de GitHub, pot tardar més).
            for _ in range(20):
                QTest.qWait(50)
                if QApplication.focusWidget() is v:
                    break
            self.assertIs(QApplication.focusWidget(), v)
            self.assertEqual(self.cel("30-consectetur.md", self.o.COL_SINOPSI).data(), text)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class TancaIDesaCom(BaseFinestra):
    def test_tanca_el_projecte(self):
        from noto.ui.config import config
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final(" tancant")
        self.assertTrue(self.f.tanca_projecte())
        self.assertIn(b" tancant", c.cami.read_bytes())  # s'ha desat
        self.assertIsNone(self.f.projecte)
        self.assertIsNone(self.f.element)
        self.assertEqual(self.f.arbre.topLevelItemCount(), 0)
        self.assertEqual(self.f.editor.text_cru(), "")
        self.assertTrue(self.f.editor.isReadOnly())
        for id_ in ("tanca_projecte", "desa_projecte_com", "nou_capitol", "outliner", "cerca_projecte", "preferit"):
            self.assertFalse(self.f.accions[id_].isEnabled(), id_)
        for id_ in ("nou_projecte", "projectes", "obre_projecte"):
            self.assertTrue(self.f.accions[id_].isEnabled(), id_)
        self.assertIsNone(config().value("projecte/darrer"))
        self.assertEqual(self.f.windowTitle(), "Noto")
        self.assertTrue(self.f.tanca_projecte())  # sense projecte, no fa res
        self.assertTrue(self.f.obre_projecte(self.projecte))  # i es pot tornar a obrir
        self.assertTrue(self.f.accions["tanca_projecte"].isEnabled())
        self.assertFalse(self.f.editor.isReadOnly() and not self.f._es_tancat())

    def test_tanca_el_document(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final(" tancant")
        self.assertTrue(self.f.accions["tanca_document"].isEnabled())
        self.f.accions["tanca_document"].trigger()
        self.assertIn(b" tancant", c.cami.read_bytes())  # s'ha desat
        self.assertIsNone(self.f.element)
        self.assertIsNotNone(self.f.projecte)  # el projecte es queda obert
        self.assertEqual(self.f.editor.text_cru(), "")
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertIsNone(self.f.arbre.currentItem())
        self.assertEqual(self.f.windowTitle(), f"{self.f.projecte.titol} — Noto")
        self.assertFalse(self.f.tanca_document())  # sense document, no fa res
        self.assertTrue(self.f.enrere())  # Alt+← el torna a obrir
        self.assertIs(self.f.element, c)
        self.assertFalse(self.f.editor.isReadOnly())

    def test_tancar_el_document_deixa_tot_el_centre_a_la_consulta(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.f.consulta_element(c)
        self.assertFalse(self.f.pila.isHidden())
        self.assertTrue(self.f.tanca_document())
        self.assertTrue(self.f.pila.isHidden())  # el panell de consulta ocupa tot el centre
        self.assertFalse(self.f.consulta.isHidden())
        self.assertTrue(self.f.enrere())  # en tornar a obrir un document, l'editor hi torna
        self.assertFalse(self.f.pila.isHidden())
        self.assertGreater(self.f.centre.sizes()[self.f.centre.indexOf(self.f.pila)], 0)
        self.assertTrue(self.f.tanca_document())
        self.f.a_consulta.trigger()  # amagar el panell també el torna
        self.assertTrue(self.f.consulta.isHidden())
        self.assertFalse(self.f.pila.isHidden())

    def test_tancar_el_document_amb_cancel_la_no_tanca(self):
        self.f.prefs.autodesat = False
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final(" x")
        self.f.pregunta_canvis = lambda: None
        self.assertFalse(self.f.tanca_document())
        self.assertIs(self.f.element, c)

    def test_el_lateral_nomes_fa_cas_de_la_pagina_visible(self):
        # Els panells de cerca i de marques, amagats, no impedeixen estrènyer l'arbre (fins a
        # la barra de botons de dalt).
        self.assertLessEqual(self.f.esquerra.minimumSizeHint().width(),
                             max(self.f.arbre.minimumSizeHint().width(), self.f.esquerra.barra.minimumSizeHint().width()))
        self.f.esquerra.setCurrentWidget(self.f.cerca_projecte)
        self.assertGreaterEqual(self.f.esquerra.minimumSizeHint().width(),
                                self.f.cerca_projecte.minimumSizeHint().width())

    def test_tanca_amb_l_outliner_obert(self):
        self.f.a_outliner.trigger()
        self.assertTrue(self.f.tanca_projecte())
        self.assertFalse(self.f.outliner_visible())
        self.assertEqual(self.f.outliner.model.rowCount(), 0)

    def test_desat_manual_i_cancel_la_no_tanca(self):
        self.f.prefs.autodesat = False
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.escriu_al_final(" x")
        self.f.pregunta_canvis = lambda: None
        self.assertFalse(self.f.tanca_projecte())
        self.assertIsNotNone(self.f.projecte)

    def test_desa_el_projecte_com(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        self.escriu_al_final(" a la còpia")
        cursor = self.f.editor.textCursor().position()
        pare = self.tmp / "copies"
        self.f.demana_copia_projecte = lambda: (pare, "Lorem ipsum, segona")
        self.assertTrue(self.f.desa_projecte_com())
        arrel = pare / "lorem-ipsum-segona"
        self.assertEqual(self.f.projecte.arrel, arrel)
        self.assertEqual(self.f.projecte.titol, "Lorem ipsum, segona")
        self.assertIn(b" a la c", c.cami.read_bytes())  # desat a l'original abans de copiar
        self.assertIn(b" a la c", (arrel / "manuscrit" / "10-lorem-ipsum.md").read_bytes())
        self.assertEqual(Path(self.f.projectes.recents[0]), arrel)
        # Es continua al mateix document de la còpia, al mateix lloc.
        self.assertEqual(self.f.element.cami, arrel / "manuscrit" / "10-lorem-ipsum.md")
        self.assertEqual(self.f.editor.textCursor().position(), cursor)
        self.assertIn("Lorem ipsum, segona", self.f.windowTitle())

    def test_desa_com_cancel_lat_o_dins_del_projecte(self):
        self.f.demana_copia_projecte = lambda: None
        self.assertFalse(self.f.desa_projecte_com())
        self.f.demana_copia_projecte = lambda: (self.projecte / "dins", "Còpia")
        self.assertFalse(self.f.desa_projecte_com())
        self.assertEqual(self.missatges, ["No s'ha pogut copiar el projecte"])
        self.assertEqual(self.f.projecte.arrel, self.projecte)

    def test_dialeg_de_la_copia(self):
        from noto.ui.projectes import DialegNouProjecte
        d = DialegNouProjecte(self.tmp, "ca", self.f, copia_de="Lorem ipsum")
        self.assertEqual(d.windowTitle(), "Desa el projecte com")
        self.assertEqual(d.titol.text(), "Lorem ipsum (còpia)")
        self.assertIn(str(self.tmp / "lorem-ipsum-copia"), d.resultat.text())
        self.assertEqual(d.valors()[:2], (self.tmp, "Lorem ipsum (còpia)"))
        d.close()

    def test_les_dreceres_de_les_etiquetes_van_a_un_camp(self):
        """Una etiqueta amb «&» sense camp lligat mostra el «&» (va passar a «Dins de:»)."""
        from PySide6.QtWidgets import QLabel
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        from noto.ui.dades_projecte import DialegDadesProjecte
        from noto.ui.projectes import DialegNouProjecte
        ginys = [
            DialegNouProjecte(self.tmp, "ca", self.f),
            DialegNouProjecte(self.tmp, "ca", self.f, copia_de="Lorem ipsum"),
            DialegCompila("Lorem ipsum", self.tmp, config(), self.f),
            DialegDadesProjecte(self.f.projecte, self.f),
            self.f.panell,
        ]
        for giny in ginys:
            for etiqueta in giny.findChildren(QLabel):
                text = etiqueta.text().replace("&&", "")
                if "&" not in text or etiqueta.textFormat() == Qt.TextFormat.RichText:
                    continue
                with self.subTest(giny=type(giny).__name__, etiqueta=text):
                    camp = etiqueta.buddy()
                    self.assertIsNotNone(camp)
                    self.assertNotEqual(camp.focusPolicy(), Qt.FocusPolicy.NoFocus)
        for giny in ginys[:4]:
            giny.close()


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class Plegar(BaseFinestra):
    def items(self, item=None):
        arrel = self.f.arbre.invisibleRootItem() if item is None else item
        for i in range(arrel.childCount()):
            fill = arrel.child(i)
            yield fill
            yield from self.items(fill)

    def test_arbre(self):
        amb_fills = [i for i in self.items() if i.childCount()]
        self.assertTrue(any(i.parent() is not None for i in amb_fills))  # capítols amb escenes
        self.f.accions["plega_tot"].trigger()
        self.assertFalse(any(i.isExpanded() for i in amb_fills))
        self.f.accions["desplega_tot"].trigger()
        self.assertTrue(all(i.isExpanded() for i in amb_fills))

    def test_outliner(self):
        self.f.a_outliner.trigger()
        o = self.f.outliner
        files = [o.filtre.index(i, 0) for i in range(o.filtre.rowCount()) if o.filtre.rowCount(o.filtre.index(i, 0))]
        self.assertTrue(files)
        self.f.accions["plega_tot"].trigger()
        self.assertFalse(any(o.vista.isExpanded(i) for i in files))
        self.assertTrue(self.f.arbre.manuscrit().isExpanded())  # l'arbre no es toca
        self.f.accions["desplega_tot"].trigger()
        self.assertTrue(all(o.vista.isExpanded(i) for i in files))
        self.assertIsNotNone(self.f.menu_outliner())

    def test_capcalera_yaml(self):
        from noto.ui.preferencies import Preferencies
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        ed = self.f.editor
        text = ed.text_cru()
        rang = ed.rang_capcalera()
        self.assertIsNotNone(rang)
        # Fins al `---` de tancament; la línia buida de sota és la separació, que no es veu.
        blocs = lambda: [ed.document().findBlockByNumber(i).isVisible() for i in range(rang[1] + 1)]
        self.assertTrue(all(blocs()))
        self.f.accions["plega_capcalera"].trigger()
        self.assertTrue(Preferencies.llegeix().plega_capcalera)
        self.assertTrue(ed.capcalera_plegada())
        self.assertEqual(blocs(), [True] + [False] * rang[1])
        self.assertEqual(ed.text_cru(), text)  # només és la vista
        self.assertFalse(ed.document().isModified())
        self.assertIn("titol", ed._resum_plegat)
        # El cursor hi entra (una cerca, un clic): es desplega; en surt: es torna a plegar.
        cursor = ed.textCursor()
        cursor.setPosition(ed.document().findBlockByNumber(2).position())
        ed.setTextCursor(cursor)
        self.assertFalse(ed.capcalera_plegada())
        self.assertTrue(all(blocs()))
        cursor.movePosition(QTextCursor.MoveOperation.End)
        ed.setTextCursor(cursor)
        self.assertTrue(ed.capcalera_plegada())
        # En obrir un altre document, també plegada.
        self.f.obre_element(self.capitol("30-consectetur.md"))
        self.assertTrue(ed.capcalera_plegada())
        # Un canvi a la capçalera des del panell (una línia nova) la manté plegada.
        cursor = ed.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        ed.setTextCursor(cursor)
        self.assertTrue(self.f.aplica_metadada(CAPITOL, "pov", "Anna"))
        self.app.processEvents()
        rang = ed.rang_capcalera()
        self.assertIn("pov: Anna", ed.text_cru())
        self.assertEqual(blocs(), [True] + [False] * rang[1])
        self.assertIn("pov", ed._resum_plegat)
        self.f.accions["plega_capcalera"].trigger()
        self.assertFalse(ed.capcalera_plegada())
        self.assertTrue(all(blocs()))

    def test_sense_capcalera_no_es_plega(self):
        self.f.accions["plega_capcalera"].trigger()
        try:
            self.f.obre_element(self.capitol("40-sense-capcalera.md"))
            self.assertIsNone(self.f.editor.rang_capcalera())
            self.assertFalse(self.f.editor.capcalera_plegada())
        finally:
            self.f.accions["plega_capcalera"].trigger()


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class TitolsSenseCoixinets(BaseFinestra):
    """Els `#` dels títols, amagats fora de la línia del cursor (decisió del 2026-12-04)."""

    def setUp(self):
        super().setUp()
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.ed = self.f.editor
        self.titol = next(i for i in range(self.ed.document().blockCount())
                          if self.ed.document().findBlockByNumber(i).text() == "# Lorem ipsum")
        self.escena = self.titol + 2  # «### Dolor sit amet», després de la separació
        self.f._canvia_preferencia("amaga_titols", False)  # les preferències es comparteixen entre proves
        self.addCleanup(self.f._canvia_preferencia, "amaga_titols", False)

    def amagat(self, numero: int) -> int:
        """Quants caràcters de l'inici de la línia són amagats (0: es veuen)."""
        from noto.ui.editor import MIDA_AMAGAT
        bloc = self.ed.document().findBlockByNumber(numero)
        for r in bloc.layout().formats():
            if r.start == 0 and r.format.fontPointSize() == MIDA_AMAGAT and r.format.foreground().color().alpha() == 0:
                return r.length
        return 0

    def ves_a(self, numero: int, columna: int = 0) -> None:
        cursor = self.ed.textCursor()
        cursor.setPosition(self.ed.document().findBlockByNumber(numero).position() + columna)
        self.ed.setTextCursor(cursor)

    def test_per_defecte_s_amaguen(self):
        from noto.ui.preferencies import Preferencies
        self.assertTrue(Preferencies().amaga_titols)

    def test_s_amaguen_fora_de_la_linia_del_cursor(self):
        from noto.ui.preferencies import Preferencies
        text = self.ed.text_cru()
        self.ves_a(self.titol + 5)
        self.assertEqual(self.amagat(self.titol), 0)  # apagat (el setUp)
        self.f.accions["amaga_titols"].trigger()
        self.assertTrue(Preferencies.llegeix().amaga_titols)
        self.assertEqual(self.amagat(self.titol), 2)  # «# »
        self.assertEqual(self.amagat(self.escena), 4)  # «### »
        canvis = []
        self.ed.textChanged.connect(lambda: canvis.append(1))
        self.ves_a(self.titol, 3)
        self.assertEqual(self.amagat(self.titol), 0)  # el cursor hi és: es veuen
        self.assertEqual(self.amagat(self.escena), 4)
        self.ves_a(self.escena)
        self.assertEqual(self.amagat(self.titol), 2)
        self.assertEqual(self.amagat(self.escena), 0)
        self.assertEqual(canvis, [])  # moure el cursor no és cap canvi del text
        self.assertFalse(self.ed.document().isModified())
        self.assertEqual(self.ed.text_cru(), text)
        # Retorn al final del títol: el cursor en surt i els `#` s'amaguen.
        self.ves_a(self.titol, len("# Lorem ipsum"))
        QTest.keyClick(self.ed, Qt.Key.Key_Return)
        self.assertNotEqual(self.ed.textCursor().blockNumber(), self.titol)
        self.assertEqual(self.amagat(self.titol), 2)
        self.ed.undo()
        self.assertEqual(self.ed.text_cru(), text)
        self.f.accions["amaga_titols"].trigger()
        self.assertEqual(self.amagat(self.titol), 0)
        self.assertEqual(self.amagat(self.escena), 0)

    def test_en_obrir_un_document(self):
        self.f.accions["amaga_titols"].trigger()
        self.f.obre_element(self.capitol("30-consectetur.md"))
        doc = self.ed.document()
        titols = [i for i in range(doc.blockCount()) if doc.findBlockByNumber(i).text().startswith("#")]
        self.assertTrue(titols)
        actual = self.ed.textCursor().blockNumber()
        for i in titols:
            self.assertEqual(self.amagat(i) > 0, i != actual, doc.findBlockByNumber(i).text())

    def test_un_titol_sense_text_es_veu(self):
        self.f.accions["amaga_titols"].trigger()
        self.ves_a(self.titol, len("# Lorem ipsum"))
        cursor = self.ed.textCursor()
        cursor.insertText("\n\n#")
        numero = cursor.blockNumber()
        self.ves_a(self.titol)
        self.assertEqual(self.amagat(numero), 0)  # només `#`: amagar-lo deixaria una línia buida


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class SignesDeFormatAmagats(BaseFinestra):
    """`**`, `*`, `_` i `==` amagats fora de la línia del cursor (§4 ter, decisió del 2026-12-06)."""

    def setUp(self):
        super().setUp()
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        self.ed = self.f.editor
        self.ed.selectAll()
        self.ed.insertPlainText("Un **dos** i *tres*, ***quatre*** i ==cinc==.\n\n{==revisió==} 2*3*4 snake_case.\n\nFi.")
        self.ed.document().setModified(False)
        self.f._canvia_preferencia("amaga_format", False)
        self.addCleanup(self.f._canvia_preferencia, "amaga_format", True)
        self.addCleanup(self.ed.document().setModified, False)

    def amagats(self, numero: int) -> str:
        """Els caràcters amagats de la línia, en ordre."""
        from noto.ui.editor import MIDA_AMAGAT_FORMAT
        bloc = self.ed.document().findBlockByNumber(numero)
        return "".join(bloc.text()[r.start:r.start + r.length] for r in sorted(bloc.layout().formats(), key=lambda r: r.start)
                       if r.format.fontPointSize() == MIDA_AMAGAT_FORMAT and r.format.foreground().color().alpha() == 0)

    def ves_a(self, numero: int) -> None:
        cursor = self.ed.textCursor()
        cursor.setPosition(self.ed.document().findBlockByNumber(numero).position())
        self.ed.setTextCursor(cursor)
        self.app.processEvents()

    def test_per_defecte_s_amaguen(self):
        from noto.ui.preferencies import Preferencies
        self.assertTrue(Preferencies().amaga_format)

    def test_s_amaguen_fora_de_la_linia_del_cursor(self):
        text = self.ed.text_cru()
        self.ves_a(4)
        self.assertEqual(self.amagats(0), "")
        self.f.accions["amaga_format"].trigger()
        self.assertEqual(self.amagats(0), "*" * 12 + "====")
        self.assertEqual(self.amagats(2), "")  # CriticMarkup, multiplicacions i noms amb _, no
        self.ves_a(0)
        self.assertEqual(self.amagats(0), "")  # el cursor hi és: es veuen
        self.ves_a(2)
        self.assertEqual(self.amagats(0), "*" * 12 + "====")
        self.assertEqual(self.ed.text_cru(), text)
        self.assertFalse(self.ed.document().isModified())
        self.f.accions["amaga_format"].trigger()
        self.assertEqual(self.amagats(0), "")


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class NumerosDeLinia(BaseFinestra):
    """Els números de línia al marge esquerre de l'editor (Visualitza → Números de línia)."""

    def setUp(self):
        super().setUp()
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        self.ed = self.f.editor
        self.ed.selectAll()
        self.ed.insertPlainText("Primer paràgraf.\n\nSegon paràgraf.\n\n\n\nTercer, després de línies buides.")
        self.ed.document().setModified(False)
        self.addCleanup(self.ed.document().setModified, False)
        self.addCleanup(self.f._canvia_preferencia, "numeros_linia", False)
        self.app.processEvents()

    def numeros(self) -> list[int]:
        marge = self.ed.marge_linies
        return [n for n, _b in marge.numeros(0, marge.height())]

    def test_per_defecte_no_es_veuen(self):
        from noto.ui.preferencies import Preferencies
        self.assertFalse(Preferencies().numeros_linia)
        self.assertIsNone(self.ed.marge_linies)

    def test_l_accio_els_mostra_i_els_amaga(self):
        from noto.ui.preferencies import Preferencies
        self.f.accions["numeros_linia"].trigger()
        self.assertTrue(Preferencies.llegeix().numeros_linia)
        self.assertIsNotNone(self.ed.marge_linies)
        self.assertIsNotNone(self.f.consulta.editor.marge_linies)
        self.assertGreaterEqual(self.ed.viewportMargins().left(), self.ed.marge_linies.amplada())
        self.assertEqual(self.ed.marge_linies.width(), self.ed.viewportMargins().left())
        self.f.accions["numeros_linia"].trigger()
        self.assertIsNone(self.ed.marge_linies)
        self.assertFalse(Preferencies.llegeix().numeros_linia)

    def test_els_numeros_son_els_del_fitxer(self):
        self.f._canvia_preferencia("numeros_linia", True)
        self.app.processEvents()
        # La separació entre paràgrafs (línies 2 i 4) s'amaga; les altres línies buides, no.
        self.assertEqual(self.numeros(), [1, 3, 5, 6, 7])
        self.assertEqual(self.ed.text_cru().count("\n"), 6)

    def test_en_una_finestra_estreta_els_numeros_hi_caben(self):
        self.f._canvia_preferencia("numeros_linia", True)
        self.ed.resize(200, self.ed.height())
        self.app.processEvents()
        self.assertGreaterEqual(self.ed.viewportMargins().left(), self.ed.marge_linies.amplada())

    def test_amb_mes_xifres_el_marge_s_eixampla(self):
        self.f._canvia_preferencia("numeros_linia", True)
        self.ed.resize(200, self.ed.height())
        self.app.processEvents()
        abans = self.ed.marge_linies.amplada()
        self.ed.moveCursor(QTextCursor.MoveOperation.End)
        self.ed.insertPlainText("\nlínia" * 120)
        self.app.processEvents()
        self.assertGreater(self.ed.marge_linies.amplada(), abans)
        self.assertGreaterEqual(self.ed.viewportMargins().left(), self.ed.marge_linies.amplada())
        self.ed.marge_linies.grab()  # es pinta sense errors

    def test_boto_a_la_barra_del_document(self):
        from noto.ui.preferencies import Preferencies
        boto = self.f.barra_document.boto(self.f.a_numeros_linia)
        self.assertIsNotNone(boto)
        self.assertTrue(boto.isVisibleTo(self.f))
        boto.click()
        self.assertTrue(Preferencies.llegeix().numeros_linia)
        self.assertIsNotNone(self.ed.marge_linies)
        boto.click()
        self.assertIsNone(self.ed.marge_linies)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class EnllacosPlegats(BaseFinestra):
    """Amb la capçalera plegada, dels enllaços `[text](destí)` només es veu el text, llevat del
    que té el cursor (§4 ter, decisió del 2026-12-18)."""

    LINIA = ('Un [Carlos V](https://es.wikipedia.org/wiki/Carlos_I_de_Espa%C3%B1a "Carlos I de España") '
             'i [Felipe II](https://es.wikipedia.org/wiki/Felipe_II "Felipe II"), ![i](a.png) i `[c](x)`.')

    def setUp(self):
        super().setUp()
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        self.ed = self.f.editor
        self.ed.selectAll()
        self.ed.insertPlainText(self.LINIA + "\n\nFi.")
        self.ed.document().setModified(False)
        self.addCleanup(self.f._canvia_preferencia, "plega_capcalera", False)
        self.addCleanup(self.ed.document().setModified, False)

    def amagats(self, numero: int = 0) -> list[str]:
        """Els trossos amagats de la línia, en ordre."""
        from noto.ui.editor import MIDA_AMAGAT_FORMAT
        bloc = self.ed.document().findBlockByNumber(numero)
        return [bloc.text()[r.start:r.start + r.length] for r in sorted(bloc.layout().formats(), key=lambda r: r.start)
                if r.format.fontPointSize() == MIDA_AMAGAT_FORMAT and r.format.foreground().color().alpha() == 0]

    def ves_a(self, posicio: int) -> None:
        cursor = self.ed.textCursor()
        cursor.setPosition(posicio)
        self.ed.setTextCursor(cursor)
        self.app.processEvents()

    def cursor_a(self, posicio: int):
        from PySide6.QtGui import QTextCursor
        cursor = QTextCursor(self.ed.document())
        cursor.setPosition(posicio)
        return cursor

    def cua(self, nom: str) -> str:
        linia = self.ed.document().firstBlock().text()
        inici = linia.index("[" + nom) + len(nom) + 1
        return linia[inici:linia.index(")", linia.index('"', linia.index('"', inici) + 1)) + 1]

    def test_es_plega_amb_la_capcalera(self):
        text = self.ed.text_cru()
        self.ves_a(len(text))
        self.assertEqual(self.amagats(), [])
        self.f.accions["plega_capcalera"].trigger()
        self.assertEqual(self.amagats(), ["[", self.cua("Carlos V"), "[", self.cua("Felipe II")])
        self.assertEqual(self.ed.text_cru(), text)
        self.assertFalse(self.ed.document().isModified())
        self.f.accions["plega_capcalera"].trigger()
        self.assertEqual(self.amagats(), [])

    def test_el_tros_amagat_no_ocupa_amplada(self):
        self.ves_a(len(self.ed.text_cru()))
        self.f.accions["plega_capcalera"].trigger()
        linia = self.ed.document().firstBlock().text()
        a, b = linia.index("V]") + 1, linia.index(" i [Felipe")
        ra, rb = (self.ed.cursorRect(self.cursor_a(p)) for p in (a, b))
        self.assertEqual(ra.top(), rb.top())  # a la mateixa línia de pantalla
        amplada = rb.left() - ra.left()
        self.assertGreaterEqual(amplada, -0.5)
        self.assertLessEqual(amplada, 3)  # amb la mida sola, uns 60 píxels

    def test_l_enllac_del_cursor_es_veu_sencer(self):
        self.ves_a(len(self.ed.text_cru()))
        self.f.accions["plega_capcalera"].trigger()
        felip = ["[", self.cua("Felipe II")]
        self.ves_a(self.LINIA.index("Carlos") + 2)  # a dins
        self.assertEqual(self.amagats(), felip)
        self.ves_a(self.LINIA.index("[Carlos"))  # a tocar del `[`: Supr l'esborraria
        self.assertEqual(self.amagats(), felip)
        self.ves_a(self.LINIA.index(" i [Felipe"))  # a tocar del `)`: Retrocés l'esborraria
        self.assertEqual(self.amagats(), felip)
        cursor = self.ed.textCursor()
        cursor.insertText("!")
        self.app.processEvents()
        self.assertEqual(len(self.amagats()), 4)  # escrivint després del `)`, se'n surt
        self.ves_a(self.LINIA.index("Carlos") + 2)
        self.ed.textCursor().insertText("xx")
        self.app.processEvents()
        self.assertEqual(self.amagats(), felip)  # s'hi escriu a dins i continua sencer
        self.ves_a(self.LINIA.index("[Carlos"))
        self.ed.textCursor().insertText("y")
        self.app.processEvents()
        self.assertEqual(self.amagats(), felip)  # i al davant del `[`
        self.ves_a(0)
        self.assertEqual(len(self.amagats()), 4)

    def test_en_obrir_un_document(self):
        self.f.accions["plega_capcalera"].trigger()
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.f.obre_element(self.capitol("40-sense-capcalera.md"))
        self.ed.selectAll()
        self.ed.insertPlainText("Fi.")
        self.ed.posa_text(self.LINIA)
        self.app.processEvents()
        # El cursor és al principi, a tocar del «Un», no de cap enllaç: tots dos plegats.
        self.assertEqual(len(self.amagats()), 4)


class PosicioDelCursor(BaseFinestra):
    def posa_cursor(self, posicio):
        cursor = self.f.editor.textCursor()
        cursor.setPosition(posicio)
        self.f.editor.setTextCursor(cursor)

    def test_cada_fitxer_recorda_el_seu(self):
        a, b = self.capitol("10-lorem-ipsum.md"), self.capitol("30-consectetur.md")
        self.f.obre_element(a)
        self.posa_cursor(120)
        self.f.obre_element(b)
        self.assertEqual(self.f.editor.textCursor().position(), 0)  # encara no s'hi havia estat
        self.posa_cursor(80)
        self.f.obre_element(a)
        self.assertEqual(self.f.editor.textCursor().position(), 120)
        self.f.obre_element(b)
        self.assertEqual(self.f.editor.textCursor().position(), 80)

    def test_en_tornar_a_obrir_el_projecte(self):
        b = self.capitol("30-consectetur.md")
        self.f.obre_element(b)
        self.posa_cursor(95)
        self.f.close()
        g = FinestraPrincipal(obre_darrer=False)
        try:
            self.assertTrue(g.obre_projecte(self.projecte))
            self.assertEqual(g.element.relatiu, b.relatiu)
            self.assertEqual(g.editor.textCursor().position(), 95)
        finally:
            g.close()

    def test_un_fitxer_mes_curt_o_que_ja_no_hi_es(self):
        b = self.capitol("30-consectetur.md")
        self.f.obre_element(b)
        self.posa_cursor(len(self.f.editor.text_cru()))
        self.f.tanca_projecte()
        b.cami.write_text("---\nid: bf6a7b8c\n---\nCurt.\n", encoding="utf-8", newline="\n")
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertEqual(self.f.element.relatiu, b.relatiu)
        self.assertEqual(self.f.editor.textCursor().position(), len(self.f.editor.text_cru()))
        self.f.tanca_projecte()
        b.cami.unlink()
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertEqual(self.f.element, self.f.projecte.capitols[0])

    def test_fitxer_de_posicions(self):
        from noto.ui.posicions import MAX_FITXERS, Posicions
        cami = self.tmp / "posicions.json"
        p = Posicions(cami)
        self.assertIsNone(p.darrer("/a"))
        p.recorda("/a", "manuscrit/x.md", 10)
        p.recorda("/a", "notes/y.md", 3)
        q = Posicions(cami)
        self.assertEqual((q.darrer("/a"), q.cursor("/a", "manuscrit/x.md")), ("notes/y.md", 10))
        # Desar com (§35): la còpia de la carpeta ja porta les dades; la coberta de fora se segueix trobant.
        una, dues = self.tmp / "una", self.tmp / "sota" / "dues"
        shutil.copytree(self.projecte, una)
        q.recorda_consultes(una, [{"nom": "x", "consulta": "a AND b"}])
        q.recorda(una, "notes/y.md", 3)
        q.recorda_coberta_epub(una, self.tmp / "coberta.png")
        shutil.copytree(una, dues)
        q.copia(una, dues)
        r = Posicions(cami)
        self.assertEqual((r.cursor(dues, "notes/y.md"), r.consultes(dues), r.coberta_epub(dues)),
                         (3, [{"nom": "x", "consulta": "a AND b"}], self.tmp / "coberta.png"))
        q.recorda_consultes("/b", [{"nom": "x", "consulta": "a AND b"}])
        q.recorda("/b", "manuscrit/x.md", 10)
        q.recorda("/b", "notes/y.md", 3)
        self.assertEqual(Posicions(cami).cursor("/b", "notes/y.md"), 3)
        self.assertEqual(Posicions(cami).consultes("/b"), [{"nom": "x", "consulta": "a AND b"}])
        self.assertEqual(Posicions(cami).consultes("/c"), [])
        # Un fitxer o una carpeta moguts (el vault, §19): les posicions els segueixen.
        q.mou("/b", "notes", "arxiu/notes")
        self.assertEqual((Posicions(cami).darrer("/b"), Posicions(cami).cursor("/b", "arxiu/notes/y.md")),
                         ("arxiu/notes/y.md", 3))
        self.assertEqual(Posicions(cami).cursor("/b", "manuscrit/x.md"), 10)
        self.assertIsNone(Posicions(cami).cursor("/b", "notes/y.md"))
        for i in range(MAX_FITXERS + 5):
            q.recorda("/a", f"f{i}.md", i)
        self.assertIsNone(Posicions(cami).cursor("/a", "f0.md"))
        self.assertEqual(Posicions(cami).cursor("/a", f"f{MAX_FITXERS + 4}.md"), MAX_FITXERS + 4)
        cami.write_text("no és json", encoding="utf-8", newline="\n")
        self.assertIsNone(Posicions(cami).darrer("/a"))

    def test_les_composicions_segueixen_el_que_es_mou_al_vault(self):
        from noto.ui.posicions import Posicions
        cami = self.tmp / "posicions.json"
        p = Posicions(cami)
        self.assertIsNone(p.composicio("/p"))
        p.recorda_composicio("/p", "Una", {"document": {"relatiu": "Fonts/a.md", "vault": True},
                                           "consulta": {"relatiu": "Fonts/b.pdf", "vault": True, "pagina": 3},
                                           "divisor": [1, 2, 3]})
        p.recorda_composicio("/p", "Altra", {"taula": {"ambit": "carpeta:Fonts"}, "consulta": None})
        p.mou("/v", "Fonts", "Arxiu/Fonts", projecte="/p")
        q = Posicions(cami)
        d = q.composicio("/p", "una").dades
        self.assertEqual((d["document"]["relatiu"], d["consulta"]["relatiu"], d["consulta"]["pagina"]),
                         ("Arxiu/Fonts/a.md", "Arxiu/Fonts/b.pdf", 3))
        self.assertEqual(q.composicio("/p", "Altra").dades["taula"]["ambit"], "carpeta:Arxiu/Fonts")

    def test_composicions_amb_nom(self):
        from noto.ui.posicions import Posicions
        cami = self.tmp / "posicions.json"
        # La d'abans, única i sense nom, es conserva.
        cami.write_text(json.dumps({"projectes": {"/p": {"darrer": "x.md", "composicio": {"divisor": [1]}}}}),
                        encoding="utf-8", newline="\n")
        p = Posicions(cami)
        noms = lambda: [c.nom for c in Posicions(cami).composicions("/p")]  # noqa: E731
        actual = lambda: Posicions(cami).composicio("/p").nom  # noqa: E731
        self.assertEqual((noms(), actual()), (["Composició"], "Composició"))
        p.recorda_composicio("/p", "Tasques", {"divisor": [2]})
        p.recorda_composicio("/p", "Tauler d'Encàrrecs", {"divisor": [3]})
        self.assertEqual((noms(), actual()), (["Composició", "Tasques", "Tauler d'Encàrrecs"], "Tauler d'Encàrrecs"))
        self.assertEqual(p.composicio("/p", "Composició").dades, {"divisor": [1]})
        p.tria_composicio("/p", "Tasques")
        self.assertEqual(actual(), "Tasques")
        p.recorda_composicio("/p", "tasques", {"divisor": [4]})  # la mateixa, al seu lloc
        self.assertEqual(noms(), ["Composició", "tasques", "Tauler d'Encàrrecs"])
        p.canvia_nom_composicio("/p", "tasques", "Feina")
        self.assertEqual((noms(), actual()), (["Composició", "Feina", "Tauler d'Encàrrecs"], "Feina"))
        p.canvia_nom_composicio("/p", "Composició", "Tauler d'Encàrrecs")  # en substitueix una altra
        self.assertEqual((noms(), actual()), (["Tauler d'Encàrrecs", "Feina"], "Feina"))
        self.assertEqual(p.composicio("/p", "Tauler d'Encàrrecs").dades, {"divisor": [1]})
        p.suprimeix_composicio("/p", "Feina")
        self.assertEqual((noms(), actual()), (["Tauler d'Encàrrecs"], "Tauler d'Encàrrecs"))
        p.suprimeix_composicio("/p", "Tauler d'Encàrrecs")
        self.assertIsNone(Posicions(cami).composicio("/p"))
        self.assertEqual(Posicions(cami).darrer("/p"), "x.md")

    def test_fitxer_de_posicions_amb_recerca(self):
        from noto.ui.posicions import Posicions
        cami = self.tmp / "posicions.json"
        p = Posicions(cami)
        # Una nota del vault: el cursor, amb la clau del vault; el projecte apunta que era l'última.
        p.recorda("/p", "manuscrit/x.md", 5, projecte="/p")
        p.recorda("/v", "Fonts/n.md", 7, projecte="/p")
        q = Posicions(cami)
        self.assertEqual((q.darrer("/p"), q.darrer_vault("/p"), q.cursor("/v", "Fonts/n.md")),
                         ("manuscrit/x.md", "Fonts/n.md", 7))
        q.recorda("/p", "manuscrit/x.md", 6, projecte="/p")  # torna a ser del projecte
        self.assertIsNone(Posicions(cami).darrer_vault("/p"))
        # La pàgina de cada PDF i el panell de consulta.
        q.recorda_pagina("/v", "Fonts/a.pdf", 4, 0.25, None)
        q.recorda_pagina("/v", "Fonts/b.pdf", 1, -0.01, 1.5)
        q.recorda_consulta("/p", {"relatiu": "Fonts/a.pdf", "vault": True, "visible": True, "posicio": None})
        q.recorda("/v", "Fonts/n.md", 7, projecte="/p")
        r = Posicions(cami)
        self.assertEqual(r.pagina("/v", "Fonts/a.pdf"), (4, 0.25, None))
        self.assertEqual(r.pagina("/v", "Fonts/b.pdf"), (1, -0.01, 1.5))
        self.assertIsNone(r.pagina("/v", "Fonts/c.pdf"))
        self.assertEqual(r.consulta("/p"), {"relatiu": "Fonts/a.pdf", "vault": True, "visible": True,
                                            "posicio": None})
        # Es mou la carpeta del vault: tot el que hi apunta la segueix.
        r.mou("/v", "Fonts", "Arxiu/Fonts", projecte="/p")
        s = Posicions(cami)
        self.assertEqual(s.pagina("/v", "Arxiu/Fonts/a.pdf"), (4, 0.25, None))
        self.assertEqual(s.consulta("/p")["relatiu"], "Arxiu/Fonts/a.pdf")
        self.assertEqual(s.darrer_vault("/p"), "Arxiu/Fonts/n.md")
        s.recorda_consulta("/p", None)
        self.assertIsNone(Posicions(cami).consulta("/p"))


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class BaseVault(BaseFinestra):
    """Un projecte amb un vault de recerca al costat (encara sense triar)."""

    def setUp(self):
        super().setUp()
        self.vault = self.tmp / "vault"
        for relatiu in ("Fonts/Article.pdf", "Fonts/Llibre.md", "Fonts/sub/foto.png", "Idea.md", "dades.xyz",
                        ".obsidian/app.json"):
            cami = self.vault / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text("# Llibre\n\nText de la nota.\n" if cami.suffix == ".md" else "x",
                            encoding="utf-8", newline="\n")
        self.oberts = []
        self.f.obre_fora = lambda cami: self.oberts.append(cami) or True

    def grup_recerca(self):
        from noto.ui.arbre import ROL_GRUP
        for i in range(self.f.arbre.topLevelItemCount()):
            g = self.f.arbre.topLevelItem(i)
            if g.data(0, ROL_GRUP) == "recerca":
                return g
        return None

    def fill(self, item, text):
        for i in range(item.childCount()):
            if item.child(i).text(0) == text:
                return item.child(i)
        self.fail(f"{text} no és a {item.text(0)}: {[item.child(i).text(0) for i in range(item.childCount())]}")

    def tria(self):
        self.f.demana_vault = lambda: self.vault
        self.assertTrue(self.f.tria_vault())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class CopiaPerCorreu(BaseFinestra):
    """El botó del sobre: tot el projecte, a l'adreça configurada (§36)."""

    def setUp(self):
        from noto.nucli import copia_correu as cc
        super().setUp()
        self.cc = cc
        self.compte = cc.Compte("copia@exemple.cat", "jo@exemple.cat", "smtp.exemple.cat", 465)
        self.avisos, self.demanats = [], []
        self.f.avisa_correu = self.avisos.append
        self.resposta = (self.compte, "clau", True)
        self.f.demana_correu = lambda *a: self.demanats.append(a) or self.resposta
        self.addCleanup(self.oblida)

    def oblida(self):
        """La configuració és comuna a tota la classe."""
        prefs = self.f.prefs
        prefs.posa_compte_correu(self.cc.Compte("", "", "", 465))
        prefs.desa()

    def configura(self):
        self.f.prefs.posa_compte_correu(self.compte)
        self.f.clauer.desades[self.compte.clau] = "clau"

    def espera(self):
        fi = time.monotonic() + 10
        while self.f._enviament is not None and time.monotonic() < fi:
            self.app.processEvents()
            time.sleep(0.005)
        self.assertIsNone(self.f._enviament)

    def adjunt(self, i=-1):
        import io
        import zipfile
        a, = self.correus[i][2].iter_attachments()
        return zipfile.ZipFile(io.BytesIO(a.get_content()))

    def test_la_primera_vegada_demana_el_compte_i_despres_no(self):
        self.assertTrue(self.f.envia_copia_correu())
        self.espera()
        self.assertEqual(self.demanats, [(self.cc.Compte("", "", "", 465), False)])
        self.assertEqual(self.f.clauer.desades, {self.compte.clau: "clau"})
        self.assertEqual(self.correus[0][:2], (self.compte, "clau"))
        self.assertIn("copia@exemple.cat", self.f.statusBar().currentMessage())
        self.assertTrue(self.f.a_envia_copia.isEnabled())
        self.f.a_envia_copia.trigger()
        self.espera()
        self.assertEqual((len(self.demanats), len(self.correus), self.avisos), (1, 2, []))
        self.assertIsNone(self.adjunt().testzip())

    def test_la_contrasenya_no_va_a_cap_fitxer(self):
        self.resposta = (self.compte, "MoltSecreta", True)
        self.f.envia_copia_correu()
        self.espera()
        from noto.ui.config import carpeta_config
        for arrel in (carpeta_config(), self.projecte):
            for p in arrel.rglob("*"):
                if p.is_file():
                    self.assertNotIn(b"MoltSecreta", p.read_bytes(), p)
        from noto.ui.preferencies import Preferencies
        self.assertEqual(Preferencies.llegeix().compte_correu(), self.compte)

    def test_hi_va_el_que_s_acaba_d_escriure(self):
        self.configura()
        self.f.obre_element(self.f.projecte.capitols[0])
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.f.editor.insertPlainText("Acabat d'escriure")
        self.f.envia_copia_correu()
        self.espera()
        z = self.adjunt()
        self.assertTrue(any(b"Acabat d'escriure" in z.read(n) for n in z.namelist() if n.endswith(".md")))

    def test_cancel_lar_no_envia_res(self):
        self.resposta = None
        self.assertFalse(self.f.envia_copia_correu())
        self.assertEqual((self.correus, self.f._enviament), ([], None))

    def test_sense_clauer_es_recorda_nomes_la_sessio(self):
        self.f.clauer = ClauerFals(funciona=False)
        self.f.envia_copia_correu()
        self.espera()
        self.assertEqual(len(self.avisos), 1)
        self.f.envia_copia_correu()
        self.espera()
        self.assertEqual((len(self.demanats), len(self.correus)), (1, 2))

    def test_sense_recordar_la_treu_del_clauer(self):
        self.configura()
        self.resposta = (self.compte, "nova", False)
        self.assertTrue(self.f.configura_correu())
        self.assertEqual(self.f.clauer.desades, {})
        self.f.envia_copia_correu()
        self.espera()
        self.assertEqual(self.correus[0][1], "nova")

    def test_canviar_de_compte_treu_la_contrasenya_d_abans(self):
        self.configura()
        nou = self.cc.Compte("copia@exemple.cat", "altre@exemple.cat", "smtp.exemple.cat", 465)
        self.resposta = (nou, "altra", True)
        self.f.configura_correu()
        self.assertEqual(self.f.clauer.desades, {nou.clau: "altra"})

    def test_contrasenya_rebutjada_es_torna_a_demanar(self):
        self.configura()
        self.resposta = (self.compte, "bona", True)
        fetes = []

        def envia(compte, contrasenya, m):
            fetes.append(contrasenya)
            if contrasenya != "bona":
                raise self.cc.ErrorCorreu("no", credencials=True)
        self.f.envia_correu = envia
        self.f.envia_copia_correu()
        self.espera()
        self.assertEqual(fetes, ["clau", "bona"])
        self.assertEqual(self.demanats, [(self.compte, False)])
        self.assertEqual(len(self.avisos), 1)

    def test_un_error_s_avisa_i_es_pot_tornar_a_provar(self):
        self.configura()

        def envia(*a):
            raise RuntimeError("inesperat")
        self.f.envia_correu = envia
        self.f.envia_copia_correu()
        self.espera()
        self.assertIn("inesperat", self.avisos[0])
        self.assertEqual(self.demanats, [])
        self.assertTrue(self.f.a_envia_copia.isEnabled())

    def test_massa_gran(self):
        self.configura()
        (self.projecte / ".versions").mkdir(exist_ok=True)
        (self.projecte / ".versions" / "gros").write_bytes(os.urandom(200_000))
        preguntes = []
        self.f.pregunta_sense_historia = lambda mida: preguntes.append(mida) or len(preguntes) > 1
        with mock.patch.object(self.cc, "MIDA_MAXIMA", 200_000):
            self.assertFalse(self.f.envia_copia_correu())
            self.assertTrue(self.f.envia_copia_correu())
            self.espera()
            self.assertFalse([n for n in self.adjunt().namelist() if "/.versions/" in n])
            self.assertEqual((len(preguntes), self.avisos), (2, []))
            (self.projecte / "gros").write_bytes(os.urandom(200_000))
            self.assertFalse(self.f.envia_copia_correu())
        self.assertEqual((len(preguntes), len(self.avisos), len(self.correus)), (2, 1, 1))

    def test_sortir_mentre_s_envia_pregunta(self):
        import threading
        self.configura()
        pas = threading.Event()
        self.addCleanup(pas.set)
        self.f.envia_correu = lambda *a: pas.wait(10)
        respostes = []
        self.f.pregunta_surt_enviant = lambda: respostes.append(1) or False
        self.f.envia_copia_correu()
        self.assertFalse(self.f.a_envia_copia.isEnabled())
        self.assertFalse(self.f.envia_copia_correu())  # només un alhora
        self.assertFalse(self.f.close())
        self.assertEqual(respostes, [1])
        pas.set()
        self.espera()

    def test_preferencies_no_esborra_el_compte(self):
        from noto.ui.preferencies import DialegPreferencies, Preferencies
        self.configura()
        d = DialegPreferencies(self.f.prefs, self.f.editor.font_per_defecte, self.f)
        d._mostra(Preferencies())  # Restaura els valors per defecte
        self.assertEqual(d.valors().compte_correu(), self.compte)

    def test_dialeg(self):
        from PySide6.QtWidgets import QDialogButtonBox
        from noto.ui.correu import DialegCorreu
        d = DialegCorreu(self.cc.Compte("", "", "", 465), False, self.f)
        ok = d.botons.button(QDialogButtonBox.StandardButton.Ok)
        self.assertFalse(ok.isEnabled())
        d.formulari.destinatari.setText("copia@exemple.cat")
        d.formulari.remitent.setText("jo@gmail.com")
        self.assertEqual((d.formulari.servidor.text(), d.formulari.port.value()), ("smtp.gmail.com", 465))
        self.assertIn("apppasswords", d.formulari.nota.text())
        self.assertFalse(ok.isEnabled())  # hi falta la contrasenya
        d.formulari.contrasenya.setText("x")
        self.assertTrue(ok.isEnabled())
        d.formulari.remitent.setText("jo@exemple.cat")
        self.assertEqual(d.formulari.servidor.text(), "")
        d.formulari.servidor.setText("smtp.exemple.cat")
        d.formulari.seguretat.setCurrentIndex(d.formulari.seguretat.findData(self.cc.STARTTLS))
        self.assertEqual(d.formulari.port.value(), 587)
        d.formulari.remitent.setText("jo@gmail.com")  # el que ha escrit l'usuari es queda
        self.assertEqual(d.formulari.servidor.text(), "smtp.exemple.cat")

    def test_dialeg_amb_la_contrasenya_desada(self):
        from PySide6.QtWidgets import QDialogButtonBox
        from noto.ui.correu import DialegCorreu
        d = DialegCorreu(self.compte, True, self.f)
        ok = d.botons.button(QDialogButtonBox.StandardButton.Ok)
        self.assertTrue(ok.isEnabled())
        self.assertEqual(d.valors(), (self.compte, None, True))
        d.formulari.usuari.setText("un-altre")  # la desada és d'un altre compte
        self.assertFalse(ok.isEnabled())

    def preferencies(self, canvia, accepta=True):
        """Edita → Preferències, amb `canvia(dialeg)` abans d'acceptar o cancel·lar."""
        from noto.ui.preferencies import DialegPreferencies

        def exec_(d):
            canvia(d)
            return QDialog.DialogCode.Accepted if accepta else QDialog.DialogCode.Rejected
        with mock.patch.object(DialegPreferencies, "exec", exec_):
            self.f._dialeg_preferencies(pestanya="pestanya_correu")

    def test_l_adreca_es_canvia_a_preferencies(self):
        self.configura()

        def canvia(d):
            self.assertIs(d.pestanyes.currentWidget(), d.pestanya_correu)
            self.assertEqual(d.correu.destinatari.text(), "copia@exemple.cat")
            d.correu.destinatari.setText("nova@exemple.cat")
        self.preferencies(canvia, accepta=False)
        self.assertEqual(self.f.prefs.correu_destinatari, "copia@exemple.cat")
        self.preferencies(canvia)
        self.assertEqual(self.f.clauer.desades, {self.compte.clau: "clau"})  # la contrasenya es queda
        self.f.envia_copia_correu()
        self.espera()
        self.assertEqual((self.correus[0][2]["To"], self.demanats), ("nova@exemple.cat", []))

    def test_contrasenya_nova_a_preferencies(self):
        self.configura()
        self.preferencies(lambda d: d.correu.contrasenya.setText("nova"))
        self.assertEqual(self.f.clauer.desades, {self.compte.clau: "nova"})
        self.preferencies(lambda d: [c.clear() for c in (d.correu.destinatari, d.correu.remitent, d.correu.servidor)])
        self.assertEqual((self.f.clauer.desades, self.f._contrasenyes_correu), ({}, {}))
        self.assertFalse(self.f.prefs.compte_correu().complet())

    def test_preferencies_sense_tocar_el_correu_no_va_al_clauer(self):
        self.f.clauer = None
        self.preferencies(lambda d: None)

    def test_el_boto_de_la_barra_es_facultatiu(self):
        from noto.ui.barra import BARRA_PER_DEFECTE

        def a_la_barra():
            return [b.objectName() for m in self.f._grups_barra for b in m.findChildren(QToolButton)
                    if b.objectName().endswith("envia_copia_correu")]
        self.assertEqual(len(a_la_barra()), 1)

        def amaga(d):
            self.assertTrue(d.boto_correu.isChecked())
            d.boto_correu.setChecked(False)
            ids = d.barra.ids()
            self.assertNotIn(("|", "|"), list(zip(ids, ids[1:])))
        self.preferencies(amaga)
        self.assertEqual(a_la_barra(), [])

        def mostra(d):
            self.assertFalse(d.boto_correu.isChecked())
            d.boto_correu.setChecked(True)
            self.assertEqual(d.barra.ids(), list(BARRA_PER_DEFECTE))
            d.barra.posa("envia_copia_correu", False)  # des de la pestanya Barra, la casella ho segueix
            self.assertFalse(d.boto_correu.isChecked())
            d.barra.fabrica()
            self.assertTrue(d.boto_correu.isChecked())
        self.preferencies(mostra)
        self.assertEqual((len(a_la_barra()), self.f.prefs.barra_accions), (1, ""))

    def test_el_boto_en_una_barra_personalitzada(self):
        from noto.ui.barra import PestanyaBarra
        for abans, amb in (("cerca", "cerca, |, envia_copia_correu"),
                           ("taula, |, cerca, corrector", "taula, |, cerca, |, envia_copia_correu, |, corrector"),
                           ("corrector", "envia_copia_correu, |, corrector")):
            p = PestanyaBarra()
            p.mostra(abans, "icones", "")
            p.posa("envia_copia_correu", True)
            self.assertEqual(p.accions(), amb)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class ModeRecerca(BaseVault):
    """Visualitza → Mode recerca: amaga la part literària, i prou."""

    # Les accions que es veuen sempre. Una de nova va aquí o a `mode_recerca.LITERARIES`.
    COMUNES = set((
        "ajuda amaga_format amaga_titols amplia_lletra aparella_pi arbre barra_eines cancella_pi "
        "canvia_titol carpetes cerca cerca_anterior cerca_projecte cerca_seguent cita_a_la_nota "
        "concentracio consulta consulta_a_sota consulta_costat consulta_dalt_baix consulta_document "
        "consulta_endavant consulta_enrere consulta_lectura corrector cursiva dades_projecte desa "
        "desa_composicio desa_composicio_com desa_projecte_com desplega_tot edita_temes endavant enfocament enllac_a_la_nota "
        "enrere envia_copia_correu envia_pi esquema etiquetes exporta_document fons_grafic idioma_corrector instantania "
        "llegeix_document llista_marques maquina_escriure maquina_mode marca_anterior marca_dubte "
        "marca_nota marca_seguent marca_todo mencions metadades mida_original mode_recerca "
        "mostra_imatges mou_paragraf_amunt mou_paragraf_avall negreta nota_peu nou_projecte nou_vault "
        "nova_fitxa nova_idea numeros_linia obre_consulta_a_editor obre_projecte paleta "
        "personalitza_barra plega_capcalera plega_tot preferencies preferit projectes punt_de_llibre punts_de_llibre quant_a quant_a_qt "
        "recupera_pi redueix_lletra renumera_notes restaura_composicio retalla_zona retira "
        "retira_conflicte salta_nota segueix_enllac sincronitza_consulta substitueix "
        "substitueix_projecte suggeriments surt tanca_document tanca_projecte tasques taula tipografia "
        "tots_els_fitxers treu_vault tria_idioma vault_recerca versions ves_a ves_a_arbre ves_a_consulta "
        "ves_a_pagina ves_al_cedit "
    ).split())

    def visibles(self):
        return [g.text(0) for i in range(self.f.arbre.topLevelItemCount())
                if not (g := self.f.arbre.topLevelItem(i)).isHidden()]

    def submenu(self, menu, titol):
        menus = submenus(self.f.menuBar())
        dins = next(menus[a] for a in self.f.menuBar().actions() if a.text().replace("&", "") == menu)
        return next((a for a in dins.actions() if a.text().replace("&", "") == titol), None)

    def test_totes_les_accions_son_literaries_o_comunes(self):
        from noto.ui.mode_recerca import LITERARIES
        self.assertEqual(LITERARIES & self.COMUNES, set())
        temes = {a.objectName() for a in self.f.accions_tema.values()}
        self.assertEqual(set(self.f.accions) - temes, LITERARIES | self.COMUNES)

    def test_amaga_la_part_literaria_i_la_torna(self):
        self.tria()
        f = self.f
        f.a_outliner.trigger()
        self.assertTrue(f.outliner_visible())
        f.dret.posa("metadades")
        abans, fitxers = self.visibles(), self.bytes_()
        consell = f.arbre.topLevelItemCount()
        f.a_mode_recerca.trigger()
        self.assertFalse(f.outliner_visible())
        self.assertEqual([v for v in self.visibles() if v not in ("Recerca", "Idees")], [])
        self.assertIn("Recerca", self.visibles())
        self.assertEqual(f.arbre.topLevelItemCount(), consell)
        for id_ in ("nou_capitol", "compila", "outliner", "marca_afegit"):
            self.assertFalse(f.accions[id_].isVisible(), id_)
            self.assertFalse(f.accions[id_].isEnabled(), id_)  # tampoc la drecera
        self.assertTrue(f.botons_barra["nou_capitol"].isHidden())
        self.assertFalse(f.botons_barra["taula"].isHidden())
        self.assertFalse(self.submenu("Projecte", "Escenes").isVisible())
        self.assertFalse(self.submenu("Marques", "Revisió").isVisible())
        self.assertTrue(self.submenu("Marques", "Per a mi").isVisible())
        self.assertIsNotNone(self.submenu("Projecte", "Document seleccionat"))
        titols = [e.titol for e in f._entrades_accions()]
        self.assertNotIn("Capítol nou…", titols)
        self.assertIn("Idea nova…", titols)
        self.assertTrue(f.esquerra.botons["aparicions"].isHidden())
        self.assertTrue(f.dret.botons["metadades"].isHidden())
        self.assertEqual(f.dret.actual(), "esquema")
        self.assertFalse(f.b_mode_recerca.isHidden())
        f._refresca_arbre()  # l'arbre es refà sovint: continua amagat
        self.assertNotIn("Manuscrit", self.visibles())
        f.b_mode_recerca.click()  # el botó de la barra d'estat el treu
        self.assertFalse(f.a_mode_recerca.isChecked())
        self.assertEqual(self.visibles(), abans)
        self.assertEqual(f.dret.actual(), "metadades")
        self.assertTrue(f.b_mode_recerca.isHidden())
        self.assertTrue(f.accions["nou_capitol"].isEnabled())
        self.assertFalse(f.botons_barra["nou_capitol"].isHidden())
        self.assertTrue(self.submenu("Projecte", "Escenes").isVisible())
        self.assertIsNotNone(self.submenu("Projecte", "Capítol o fitxa seleccionats"))
        self.assertEqual(self.bytes_(), fitxers)

    def test_es_recorda_per_projecte(self):
        from noto.ui.config import config
        self.tria()
        f = self.f
        f.dret.posa("etiquetes")
        f.dret.posa("metadades")
        f.a_mode_recerca.trigger()
        self.assertEqual(config().value("finestra/panell_dret"), "metadades")  # el canvi és del mode
        self.assertTrue(f.tanca_projecte())
        self.assertFalse(f._mode_recerca)
        self.assertFalse(f.a_mode_recerca.isEnabled())
        self.assertTrue(f.obre_projecte(self.projecte))
        self.assertTrue(f.a_mode_recerca.isChecked())
        self.assertNotIn("Manuscrit", self.visibles())
        from noto.nucli import gestio
        altre = gestio.crea_projecte(self.tmp, "Un altre")
        self.assertTrue(f.obre_projecte(altre))
        self.assertFalse(f.a_mode_recerca.isChecked())
        self.assertIn("Manuscrit", self.visibles())

    def test_no_bloqueja_res(self):
        """Un capítol es pot obrir (un enllaç, Ctrl+O), i es desa com sempre."""
        self.tria()
        self.f.a_mode_recerca.trigger()
        capitol = self.f.projecte.capitols[1]
        self.assertTrue(self.f.obre_element(capitol))
        self.assertIs(self.f.element, capitol)
        self.escriu_al_final(" mes")
        self.assertTrue(self.f.desa())
        self.f._recompta()

    def test_els_menus_contextuals(self):
        self.tria()
        f = self.f
        f.a_mode_recerca.trigger()
        nota = f.nota_del_vault(self.vault / "Idea.md")
        f.obre_element(nota)
        self.assertFalse(f.editor.pot_portar())
        g = self.grup_recerca()
        g.setExpanded(True)
        f.arbre.setCurrentItem(self.fill(g, "Idea.md") if any(
            g.child(i).text(0) == "Idea.md" for i in range(g.childCount())) else self.fill(g, "Idea"))
        textos = [a.text().replace("&", "") for a in f.menu_arbre().actions()]
        self.assertNotIn("Porta al projecte…", textos)
        self.assertIn("Mencions…", textos)
        f.a_mode_recerca.trigger()
        self.assertIn("Porta al projecte…", [a.text().replace("&", "") for a in f.menu_arbre().actions()])
        self.assertTrue(f.editor.pot_portar())

    def test_fitxa_nova_es_una_nota_del_vault(self):
        self.tria()
        f = self.f
        f.a_mode_recerca.trigger()
        f.arbre.setCurrentItem(None)
        f.demana_titol = lambda *a, **k: "Rembrandt"
        self.assertIsNotNone(f.nova_fitxa())
        self.assertTrue((self.vault / "Rembrandt.md").is_file())
        menu = QMenu()
        f.omple_menu_nou(menu)
        self.assertNotIn("Capítol…", [a.text().replace("&", "") for a in menu.actions()])

    def test_la_barra_es_refa_amb_el_mode(self):
        f = self.f
        f.a_mode_recerca.trigger()
        f.prefs.barra_accions = "nou_capitol,|,cerca"
        f._omple_barra()
        self.assertTrue(f.botons_barra["nou_capitol"].isHidden())
        self.assertEqual([a.isVisible() for a in f._accions_grups_barra.values()], [False, True])
        f.a_mode_recerca.trigger()
        self.assertFalse(f.botons_barra["nou_capitol"].isHidden())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class DinsDelProjecte(BaseVault):
    """El que es recorda d'un projecte viu a la seva carpeta (§35)."""

    def llegeix(self, cami):
        return json.loads(Path(cami).read_text(encoding="utf-8"))

    def escriu(self, cami, dades):
        Path(cami).parent.mkdir(parents=True, exist_ok=True)
        Path(cami).write_text(json.dumps(dades), encoding="utf-8", newline="\n")

    def de_nou(self):
        from noto.ui.posicions import Posicions
        from noto.ui.vaults import Vaults
        p = Posicions(self.f.posicions.cami)
        return p, Vaults(self.f.vaults.cami, p)

    def tearDown(self):  # la carpeta de dades és de tota la classe
        self.f.posicions.cami.unlink(missing_ok=True)
        self.f.vaults.cami.unlink(missing_ok=True)
        super().tearDown()

    def test_res_no_queda_a_la_carpeta_de_dades(self):
        self.tria()
        self.f.demana_nom_composicio = lambda *a: "Feina"
        self.f.desa_composicio_com()
        self.f.posicions.recorda_consultes(self.projecte, [{"nom": "x", "consulta": "a"}])
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))
        self.f.tanca_projecte()
        config = self.llegeix(self.projecte / "noto.json")
        estat = self.llegeix(self.projecte / ".noto/estat.json")
        self.assertEqual((config["versio"], config["composicions"][0]["nom"], config["consultes"][0]["nom"]),
                         (1, "Feina", "x"))
        self.assertNotIn("cursors", config)
        self.assertEqual(estat["darrer_vault"], "Fonts/Llibre.md")
        self.assertIn("Fonts/Llibre.md", estat["vaults"][self.vault.name]["cursors"])
        for cami in (self.f.posicions.cami, self.f.vaults.cami):
            if cami.exists():
                self.assertNotIn(self.projecte.name, cami.read_text(encoding="utf-8"))
        self.assertEqual([p for p in self.vault.rglob("*.json") if p.parent.name != ".obsidian"], [])  # al vault, res

    def test_segueix_el_projecte_si_es_mou(self):
        self.tria()
        self.f.posicions.recorda_composicio(self.projecte, "Feina", {"divisor": [1]})
        self.f.tanca_projecte()
        nou = self.tmp / "un" / "altre" / "lloc"
        nou.parent.mkdir(parents=True)
        shutil.move(self.projecte, nou)
        self.assertTrue(self.f.obre_projecte(nou))
        self.assertEqual(self.f.posicions.composicio(nou).nom, "Feina")
        self.assertEqual(self.f.vault, self.vault)  # el vault no s'ha mogut

    def migra(self):
        clau, vault = str(self.projecte), str(self.vault)
        self.escriu(self.f.posicions.cami, {
            "projectes": {"/ja/no/hi/és": {"darrer": "x.md"},
                          clau: {"darrer": "a.md", "cursors": {"a.md": 3}, "composicio": {"divisor": [1]},
                                 "composicions": [{"nom": "Una", "divisor": [2]}],
                                 "coberta_epub": str(self.projecte / "imatges/c.png")},
                          vault: {"cursors": {"Fonts/Llibre.md": 7}}},
            "taules": {clau: [{"nom": "T", "consulta": "x"}], "/ja/no/hi/és": [{"nom": "U", "consulta": "y"}]},
            "pi": {"projecte": "/p", "cami": "/p/x.md", "titol": "X"}})
        self.escriu(self.f.vaults.cami, {"projectes": {clau: vault}, "plantilles": {clau: "Fonts"}})
        p, v = self.de_nou()
        return p, v, p.obre(self.projecte, v)

    def test_hi_passa_el_que_hi_havia(self):
        p, v, be = self.migra()
        self.assertTrue(be)
        self.assertEqual([c.nom for c in p.composicions(self.projecte)], ["Composició", "Una"])
        self.assertEqual((p.cursor(self.projecte, "a.md"), p.cursor(self.vault, "Fonts/Llibre.md")), (3, 7))
        self.assertEqual((v.de(self.projecte), v.plantilles(self.projecte)), (self.vault, "Fonts"))
        self.assertEqual(p.taules(self.projecte)[0]["nom"], "T")
        self.assertEqual(self.llegeix(self.projecte / "noto.json")["coberta_epub"], "imatges/c.png")
        self.assertEqual(p.coberta_epub(self.projecte), self.projecte.absolute() / "imatges/c.png")
        # Fora només queda el d'una carpeta que no hi és, i la Pi.
        fora = self.llegeix(self.f.posicions.cami)
        self.assertEqual((list(fora["projectes"]), list(fora["taules"]), fora["pi"]["titol"]),
                         (["/ja/no/hi/és"], ["/ja/no/hi/és"], "X"))
        self.assertEqual(self.llegeix(self.f.vaults.cami)["projectes"], {})

    def test_el_del_projecte_mana_i_s_hi_afegeix_el_que_falta(self):
        self.escriu(self.projecte / "noto.json", {"versio": 1, "composicions": [{"nom": "una", "divisor": [9]}],  # un altre ordinador
                                                  "clau_del_futur": 1})
        p, _v, _be = self.migra()
        self.assertEqual([(c.nom, c.dades["divisor"]) for c in p.composicions(self.projecte)],
                         [("una", [9]), ("Composició", [1]), ("Una 2", [2])])
        self.migra()  # tornar-hi no en repeteix cap
        self.assertEqual(len(self.llegeix(self.projecte / "noto.json")["composicions"]), 3)
        self.assertEqual(self.llegeix(self.projecte / "noto.json")["clau_del_futur"], 1)

    def test_un_noto_json_que_no_s_enten_no_es_toca(self):
        cami = self.projecte / "noto.json"
        cami.write_text("{ mal escrit", encoding="utf-8", newline="\n")
        p, _v, be = self.migra()
        self.assertFalse(be)
        self.assertIn(str(self.projecte), self.llegeix(self.f.posicions.cami)["projectes"])  # no es perd
        avisos = []
        p.avisa = lambda: avisos.append(1)
        p.recorda_composicio(self.projecte, "Nova", {})
        self.assertTrue(avisos)
        self.assertEqual(cami.read_text(encoding="utf-8"), "{ mal escrit")

    def test_un_canvi_de_fora_no_es_trepitja(self):
        self.f.posicions.recorda_consultes(self.projecte, [{"nom": "x", "consulta": "a"}])
        d = self.llegeix(self.projecte / "noto.json")
        self.escriu(self.projecte / "noto.json", {**d, "composicions": [{"nom": "De fora"}]})
        self.f.posicions.recorda_taules(self.projecte, [{"nom": "t", "consulta": "b"}])
        d = self.llegeix(self.projecte / "noto.json")
        self.assertEqual((d["composicions"], d["consultes"][0]["nom"], d["taules"][0]["nom"]),
                         ([{"nom": "De fora"}], "x", "t"))

    def test_el_vault_d_un_altre_ordinador(self):
        self.escriu(self.projecte / "noto.json", {"versio": 1, "vault": "../no-es-aqui", "plantilles": "P"})
        p, v = self.de_nou()
        p.obre(self.projecte, v)
        self.assertFalse(v.de(self.projecte).exists())
        v.posa(self.projecte, self.vault)
        v.posa_plantilles(self.projecte, "Fonts")
        p, v = self.de_nou()
        p.obre(self.projecte, v)
        self.assertEqual((v.de(self.projecte), v.plantilles(self.projecte)), (self.vault, "Fonts"))
        d = self.llegeix(self.projecte / "noto.json")
        self.assertEqual((d["vault"], d["plantilles"]), ("../no-es-aqui", "P"))


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class VaultNou(BaseVault):
    """Projecte → Nou vault de recerca… (§19 ter)."""

    def test_es_crea_i_es_el_del_projecte(self):
        self.tria()
        self.f.vaults.posa_plantilles(self.projecte, "Fonts")  # les del vault d'abans
        self.f.demana_vault_nou = lambda: (self.tmp / "recerques", "Delft")
        self.assertTrue(self.f.nou_vault())
        nou = self.tmp / "recerques" / "Delft"
        self.assertEqual(self.f.vault, nou)
        self.assertEqual(self.f.vaults.de(self.f.projecte.arrel), nou)
        self.fill(self.grup_recerca(), "Inbox")
        self.fill(self.grup_recerca(), "Plantilles")
        self.fill(self.grup_recerca(), "Manuals")
        self.assertIn("Ctrl+S", (nou / "Manuals/Manual de Noto.md").read_text(encoding="utf-8"))
        self.assertEqual(self.f.carpeta_plantilles_vault(), nou / "Plantilles")
        self.assertTrue((self.vault / "Idea.md").is_file())  # el d'abans no es toca

    def test_cancel_lar_o_fallar_no_canvia_res(self):
        self.tria()
        self.f.demana_vault_nou = lambda: None
        self.assertFalse(self.f.nou_vault())
        self.f.demana_vault_nou = lambda: (self.tmp, "a/b")
        self.assertFalse(self.f.nou_vault())
        self.assertEqual(self.missatges, ["No s'ha pogut crear el vault"])
        self.assertEqual(self.f.vault, self.vault)

    def test_dialeg(self):
        from noto.ui.vault_nou import DialegVaultNou
        d = DialegVaultNou(self.tmp, "vault", self.f)  # ja n'hi ha un que se'n diu
        ok = d.botons.button(d.botons.StandardButton.Ok)
        self.assertTrue(ok.isEnabled())
        self.assertIn("vault-2", d.resultat.text())
        d.nom.setText("a:b")
        self.assertFalse(ok.isEnabled())
        d.nom.setText(" Delft ")
        self.assertEqual(d.valors(), (self.tmp, "Delft"))


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class MarquesAlVault(BaseVault):
    """Al vault, la llista de marques i el menú Marques només tenen les marques per a mi (§17)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Idea.md").write_text(
            "# Idea\n\nUn {++afegit++} i %%per comprovar%%.\n\nTODO buscar la font\n",
            encoding="utf-8", newline="\n")
        self.tria()

    def test_ambit_del_vault(self):
        from noto.ui import revisio as rui
        p = self.f.mostra_marques()
        self.assertGreaterEqual(p.ambit.findData(rui.VAULT), 0)
        p.ambit.setCurrentIndex(p.ambit.findData(rui.VAULT))
        docs = {self.f._nom_a_les_marques(c): [m.tipus for m in ms] for c, ms in p.capitols}
        self.assertEqual(docs, {"Idea": ["nota", "todo"]})
        # Tancar la nota des del panell obre la nota del vault i passa a la següent.
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(0))
        self.assertFalse(p.b_rebutja.isEnabled())
        self.assertEqual(p.b_accepta.text(), "Tanca")
        p.b_accepta.click()
        from noto.nucli.vault import NotaVault
        self.assertIsInstance(self.f.element, NotaVault)
        text = self.f.editor.text_cru()
        self.assertNotIn("%%", text)
        self.assertIn("{++afegit++}", text)  # la revisió no es toca
        self.assertEqual(p.actual()[1].tipus, "todo")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "TODO")
        # Al document obert (la nota), igual.
        p.ambit.setCurrentIndex(p.ambit.findData(rui.OBERT))
        self.assertEqual([m.tipus for _c, ms in p.capitols for m in ms], ["todo"])
        self.assertTrue(self.f.treu_vault())
        self.assertLess(p.ambit.findData(rui.VAULT), 0)

    def test_filtre_todo_o_dubtes(self):
        """Els TODO i els dubtes es poden veure per separat, al manuscrit i al vault (2026-12-23)."""
        from noto.ui import revisio as rui
        (self.vault / "Idea.md").write_text(
            "# Idea\n\nUn %%per comprovar%% del 1657 [?]\n\nTODO buscar la font\n\nTODO llegir-la\n",
            encoding="utf-8", newline="\n")
        cap = self.capitol("20-dolor-sit.md")
        self.f.obre_element(cap)
        self.f.editor.setPlainText("# Dolor\n\n{++Afegit++} i %%nota%% del 1657 [?]\n\nTODO refer\n")
        p = self.f.mostra_marques()

        def tria(combo, clau):
            self.assertGreaterEqual(combo.findData(clau), 0, clau)
            combo.setCurrentIndex(combo.findData(clau))

        def tipus():
            return [m.tipus for _c, ms in p.capitols for m in ms]

        tria(p.ambit, rui.OBERT)
        for clau, esperat in ((rui.PER_A_MI, ["nota", "dubte", "todo"]), (rui.NOTES, ["nota"]),
                              (rui.DUBTES, ["dubte"]), (rui.TODOS, ["todo"])):
            tria(p.filtre, clau)
            self.assertEqual(tipus(), esperat)
        # El filtre triat es conserva en passar al vault.
        tria(p.ambit, rui.VAULT)
        self.assertEqual(p.filtre.currentData(), rui.TODOS)
        self.assertEqual(tipus(), ["todo", "todo"])
        # Tancar-ne un amb el filtre posat treu el que es veu, no una altra marca.
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(1))
        p.b_accepta.click()
        self.assertEqual(self.f.editor.text_cru(),
                         "# Idea\n\nUn %%per comprovar%% del 1657 [?]\n\nTODO buscar la font\n\nllegir-la\n")
        tria(p.filtre, rui.DUBTES)
        self.assertEqual(tipus(), ["dubte"])
        # La revisió no és al vault: totes les marques, i en tornar al manuscrit, la revisió.
        tria(p.ambit, rui.MANUSCRIT)
        self.assertEqual(p.filtre.currentData(), rui.DUBTES)
        tria(p.filtre, rui.REVISIO)
        tria(p.ambit, rui.VAULT)
        self.assertLess(p.filtre.findData(rui.REVISIO), 0)
        self.assertEqual(p.filtre.currentData(), rui.TOTES)
        self.assertEqual(tipus(), ["nota", "dubte", "todo"])
        tria(p.ambit, rui.MANUSCRIT)
        self.assertEqual(p.filtre.currentData(), rui.REVISIO)

    def test_editor_i_menu_a_la_nota(self):
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md"))
        self.f.editor.moveCursor(QTextCursor.MoveOperation.Start)
        self.assertTrue(self.f.salta_marca(1))  # se salta l'afegit
        self.assertEqual(self.f.editor.textCursor().selectedText(), "%%per comprovar%%")
        text = self.f.editor.text_cru()
        self.assertFalse(self.f.marca("afegit"))
        self.assertIn("només hi van les marques per a mi", self.f.statusBar().currentMessage())
        self.assertEqual(self.f.editor.text_cru(), text)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.assertTrue(self.f.marca("dubte"))
        self.assertIn("[?]", self.f.editor.text_cru())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class PreparacioEnSegonPla(BaseVault):
    """Els textos del projecte i del vault es preparen en segon pla (§32)."""

    def espera(self):
        for _i in range(2000):
            if self.f.preparacio_acabada():
                return
            self.app.processEvents()
            QTest.qWait(1)
        self.fail("la preparació no s'acaba")

    def test_es_prepara_en_triar_el_vault_i_es_comparteix(self):
        self.tria()
        self.assertFalse(self.f.preparacio_acabada())
        self.espera()
        nota = self.vault / "Fonts/Llibre.md"
        text = nota.read_text(encoding="utf-8")
        self.assertTrue(self.f._preparats.te(nota, text))
        self.assertTrue(self.f._preparats.te(self.f.projecte.capitols[0], self.f.projecte.capitols[0].document.text()))
        p = self.f._preparats.de(nota, text)
        self.assertIs(self.f._mencions.preparats, self.f._preparats)
        self.assertIs(self.f.cerca_projecte._cerca.preparats, self.f._preparats)
        self.assertIs(self.f._mencions._prepara(nota, text).base, p)  # no es torna a preparar

    def test_el_preparat_no_el_torna_a_mirar_el_recollidor(self):
        """El que s'ha preparat es congela (`gc.freeze`): les recollides completes no l'han de
        recórrer. En tancar el projecte torna al recol·lector."""
        import gc
        self.tria()
        self.espera()
        self.assertGreater(gc.get_freeze_count(), 0)
        self.f.tanca_projecte()
        self.assertEqual(gc.get_freeze_count(), 0)

    def test_treure_el_vault_i_tancar(self):
        self.tria()
        self.espera()
        self.assertTrue(self.f.treu_vault())
        self.assertFalse(self.f._preparats.te(self.vault / "Idea.md", "# Llibre\n\nText de la nota.\n"))
        self.espera()
        self.f.tanca_projecte()
        self.assertTrue(self.f.preparacio_acabada())
        self.assertEqual(len(self.f._preparats), 0)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class RutaDelDocument(BaseVault):
    """La ruta clicable de la barra del document i del panell de consulta."""

    def test_nota_del_vault(self):
        self.tria()
        ruta = self.f.barra_document.titol
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")))
        self.assertEqual(ruta.segments(), ["Recerca", "Fonts", "Llibre"])
        self.assertEqual(ruta.text(), "Llibre")
        # Un clic a «Fonts»: l'arbre, a la carpeta, desplegada i amb el focus.
        self.f.esquerra.setCurrentWidget(self.f.cerca_projecte)
        self.f.a_arbre.trigger()  # amagat
        self.assertFalse(self.f.a_arbre.isChecked())
        ruta.seguit.emit(("vault", self.vault / "Fonts"))
        self.assertTrue(self.f.a_arbre.isChecked())
        self.assertIs(self.f.esquerra.currentWidget(), self.f.arbre)
        item = self.f.arbre.currentItem()
        self.assertEqual(item.text(0), "Fonts")
        self.assertTrue(item.isExpanded())
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")  # el document no canvia
        ruta.seguit.emit(("vault", self.vault))
        self.assertIs(self.f.arbre.currentItem(), self.grup_recerca())

    def test_els_enllacos_de_l_etiqueta(self):
        self.tria()
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")))
        ruta = self.f.barra_document.titol
        destins = []
        ruta.seguit.connect(destins.append)
        ruta.etiqueta.linkActivated.emit("1")  # el segon segment
        self.assertEqual(destins, [("vault", self.vault / "Fonts")])
        self.assertEqual(self.f.arbre.currentItem().text(0), "Fonts")

    def test_capitol_i_fitxa(self):
        from noto.ui.arbre import ROL_ELEMENT
        ruta = self.f.barra_document.titol
        cap = self.capitol("20-dolor-sit.md")
        self.f.obre_element(cap)
        self.assertEqual(ruta.segments()[:1], ["Manuscrit"])
        fitxa = next(iter(self.f.projecte.grups["personatges"]))
        self.f.obre_element(fitxa)
        self.assertEqual(ruta.segments(), ["Personatges", fitxa.titol])
        ruta.seguit.emit(("grup", "personatges"))
        self.assertEqual(self.f.arbre.currentItem().text(0), "Personatges")
        ruta.seguit.emit(("element", fitxa))
        self.assertIs(self.f.arbre.currentItem().data(0, ROL_ELEMENT), fitxa)

    def test_panell_de_consulta(self):
        self.tria()
        self.assertTrue(self.f.consulta.mostra(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")))
        self.assertEqual(self.f.consulta.titol.segments(), ["Recerca", "Fonts", "Llibre"])
        self.f.consulta.titol.seguit.emit(("vault", self.vault / "Fonts"))
        self.assertEqual(self.f.arbre.currentItem().text(0), "Fonts")
        self.f.consulta.buida()
        self.assertEqual(self.f.consulta.titol.segments(), ["(cap document)"])

    def test_s_escurca_si_no_hi_cap(self):
        from noto.ui.ruta import encaixa
        self.assertEqual(encaixa([10, 10, 10], 20, 3, 3, 1000), ([0, 1, 2], False))
        self.assertEqual(encaixa([10, 10, 10], 20, 3, 3, 55), ([0, 2], False))  # … al mig
        self.assertEqual(encaixa([10, 10, 10], 20, 3, 3, 50), ([2], False))
        self.assertEqual(encaixa([10, 10, 10], 20, 3, 3, 30), ([], False))
        self.assertEqual(encaixa([10, 10, 10], 20, 3, 3, 10), ([], True))  # i el títol, escurçat


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class DobleClicAlDivisor(BaseVault):
    """Doble clic a una nansa: l'arbre s'ajusta al text, el panell torna a la seva amplada."""

    def setUp(self):
        super().setUp()
        self.f.resize(1400, 700)
        self.f.show()
        if not self.f.a_arbre.isChecked():
            self.f.a_arbre.trigger()
        if not self.f.a_panell.isChecked():
            self.f.a_panell.trigger()
        self.app.processEvents()

    def amplada(self, giny):
        return self.f.divisor.sizes()[self.f.divisor.indexOf(giny)]

    def doble_clic(self, divisor, giny):
        nansa = divisor.handle(divisor.indexOf(giny))
        QTest.mouseDClick(nansa, Qt.MouseButton.LeftButton, pos=nansa.rect().center())
        self.app.processEvents()

    def test_l_arbre_s_ajusta_al_text_i_torna(self):
        # La pantalla del CI de Windows fa 1024 píxels: una finestra que hi càpiga, sense el
        # panell, i un text que no arribi a la meitat de la finestra (el límit), amb cap lletra.
        self.f.resize(1000, 700)
        self.f.a_panell.trigger()
        self.app.processEvents()
        llarga = self.vault / "Una carpeta amb un nom llarg" / "Nota amb un títol llarg.md"
        llarga.parent.mkdir()
        llarga.write_text("Text.\n", encoding="utf-8", newline="\n")
        self.tria()
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(llarga)))  # desplega les carpetes
        self.f._posa_amplada(self.f.esquerra, 200)
        self.app.processEvents()
        self.assertEqual(self.amplada(self.f.esquerra), 200)
        centre = self.amplada(self.f.centre)
        self.doble_clic(self.f.divisor, self.f.centre)
        justa = self.amplada(self.f.esquerra)
        self.assertGreater(justa, 250)
        # La justa, si el centre la hi pot donar: no es fa més estret que 200 ni que la seva
        # amplada mínima (a Windows, amb la lletra més gran, l'editor en demana més).
        minim = max(200, self.f.centre.minimumWidth(), self.f.centre.minimumSizeHint().width())
        pot = 200 + centre - minim
        self.assertEqual(justa, min(self.f.amplada_justa_arbre(), pot))
        if justa < pot:  # l'element més llarg hi cap sencer
            item = self.f.arbre.currentItem()
            rect = self.f.arbre.visualItemRect(item)
            text = self.f.arbre.fontMetrics().horizontalAdvance(item.text(0))
            self.assertLessEqual(rect.left() + text, self.f.arbre.header().sectionSize(0))
        self.doble_clic(self.f.divisor, self.f.centre)  # un altre: com abans
        self.assertEqual(self.amplada(self.f.esquerra), 200)

    def test_el_panell_torna_a_la_seva_amplada(self):
        from noto.ui.finestra import AMPLADA_PANELL
        self.f._posa_amplada(self.f.dret, 450)
        self.app.processEvents()
        self.doble_clic(self.f.divisor, self.f.dret)
        self.assertEqual(self.amplada(self.f.dret), AMPLADA_PANELL)
        self.assertTrue(self.f.panell.isVisible())  # no es tanca

    def test_editor_i_consulta_a_meitats(self):
        self.f.resize(2000, 700)  # perquè la meitat passi de l'amplada mínima de l'editor
        self.f.obre_element(self.capitol("20-dolor-sit.md"))
        self.f.consulta.mostra(self.capitol("10-lorem-ipsum.md"))
        if not self.f.a_consulta.isChecked():
            self.f.a_consulta.trigger()
        self.app.processEvents()
        total = sum(self.f.centre.sizes())
        self.f.centre.setSizes([total - 150, 150])
        self.doble_clic(self.f.centre, self.f.centre.widget(1))
        a, b = self.f.centre.sizes()
        self.assertLessEqual(abs(a - b), 1, (a, b, [w.minimumSizeHint().width() for w in (self.f.pila, self.f.consulta)]))


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class VaultDeRecerca(BaseVault):
    """El grup Recerca mostra el vault d'Obsidian del projecte (`01 - Format.md`, §19)."""

    def test_sense_escenes_al_menu_d_una_nota(self):
        """Una nota del vault no té escenes: el botó dret de l'editor no les ofereix (2026-12-18)."""
        self.tria()
        nota = self.vault / "Fonts/Escenes.md"
        nota.write_text("# Nota\n\n### No és una escena\n\nText.\n", encoding="utf-8", newline="\n")
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(nota)))
        textos = [a.text() for a in self.f.editor.menu_contextual(self.f.editor.rect().center()).actions()]
        self.assertNotIn("&Escena nova…", textos)
        self.assertNotIn("&Divideix l'escena aquí…", textos)

    def test_boto_nota_nova_amb_vault(self):
        """Amb vault, el botó de l'editor buit ofereix una nota a la recerca, i no una fitxa del grup."""
        menu = self.f.boto_nou.menu()
        menu.aboutToShow.emit()
        self.assertIn("Fitxa: Recerca…", [a.text() for a in menu.actions()])  # encara sense vault
        self.tria()
        self.f.tanca_document()
        menu.aboutToShow.emit()
        textos = [a.text() for a in menu.actions()]
        self.assertNotIn("Fitxa: Recerca…", textos)
        self.assertEqual(textos[-3:], ["A la recerca", "&Nota nova…", "Nota nova des de &plantilla"])
        self.f.demana_titol = lambda *a, **k: "Del botó"
        menu.actions()[-2].trigger()
        self.assertEqual(self.f.element.cami, self.vault / "Del botó.md")

    def test_sense_vault_es_la_carpeta_del_projecte(self):
        g = self.grup_recerca()
        self.assertIsNotNone(g)
        self.assertEqual(g.childCount(), len(self.f.projecte.grups["recerca"]))
        self.assertIsNone(self.f.vault)

    def test_amb_vault_mostra_el_vault(self):
        self.tria()
        g = self.grup_recerca()
        self.assertTrue(g.isExpanded())
        self.assertEqual([g.child(i).text(0) for i in range(g.childCount())], ["Fonts", "Idea"])
        fonts = self.fill(g, "Fonts")
        fonts.setExpanded(True)
        self.assertEqual([fonts.child(i).text(0) for i in range(fonts.childCount())], ["sub", "Article.pdf", "Llibre"])
        # Les fitxes de recerca/ del projecte es continuen resolent.
        fitxa = self.f.projecte.grups["recerca"][0]
        self.assertIs(self.f.projecte.resol(fitxa.titol), fitxa)

    def test_es_recorda_i_es_copia(self):
        self.tria()
        self.f.tanca_projecte()
        self.assertIsNone(self.f.vault)
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertEqual(self.f.vault, self.vault)
        copia = self.tmp / "més" / "avall" / "copia"  # el camí relatiu al vault ja no és el mateix
        shutil.copytree(self.projecte, copia)
        self.f.vaults.copia(self.projecte, copia)
        self.assertEqual(self.f.vaults.de(copia), self.vault)
        self.assertEqual(json.loads((copia / "noto.json").read_text(encoding="utf-8"))["vault"],
                         "../../../" + self.vault.name)
        self.assertTrue(self.f.treu_vault())
        self.assertIsNone(self.f.vaults.de(self.projecte))
        self.assertEqual(self.grup_recerca().childCount(), len(self.f.projecte.grups["recerca"]))

    def test_obrir_fitxers(self):
        self.tria()
        g = self.grup_recerca()
        fonts = self.fill(g, "Fonts")
        fonts.setExpanded(True)
        pdf = self.fill(fonts, "Article.pdf")
        element = self.f.element
        self.f._item_activat(pdf)  # un clic: no s'obre cap programa
        self.assertEqual(self.oberts, [])
        self.f._item_activat(pdf, activat=True)
        self.assertEqual(self.oberts, [self.vault / "Fonts/Article.pdf"])
        self.assertIs(self.f.element, element)  # l'editor no canvia
        nota = self.fill(fonts, "Llibre")
        self.f._item_activat(nota)
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")
        self.assertIn("Text de la nota.", self.f.editor.text_cru())
        self.assertEqual(self.f.element.titol, "Llibre")  # el nom del fitxer, com a Obsidian
        self.assertIn("Llibre", self.f.windowTitle())
        self.f._item_activat(nota)
        self.assertIs(self.f.element, self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))  # el mateix objecte

    def test_un_clic_obre_i_tanca_les_carpetes(self):
        self.tria()
        self.f.show()
        g = self.grup_recerca()
        g.setExpanded(True)
        fonts = self.fill(g, "Fonts")
        self.assertFalse(fonts.isExpanded())
        for expandida in (True, False):
            self.f.arbre.scrollToItem(fonts)
            QTest.mouseClick(self.f.arbre.viewport(), Qt.MouseButton.LeftButton,
                             pos=self.f.arbre.visualItemRect(fonts).center())
            self.assertEqual(fonts.isExpanded(), expandida)
        self.fill(fonts, "Article.pdf")  # s'ha llegit en desplegar-la

    def obre_nota(self, relatiu="Idea.md"):
        self.tria()
        nota = self.f.nota_del_vault(self.vault / relatiu)
        self.assertTrue(self.f.obre_element(nota))
        return nota

    def test_editar_i_desar_una_nota(self):
        nota = self.obre_nota()
        cursor = self.f.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.f.editor.setTextCursor(cursor)
        QTest.keyClicks(self.f.editor, "Afegit.")
        self.assertTrue(self.f.desa())
        self.assertTrue((self.vault / "Idea.md").read_text(encoding="utf-8").endswith("Afegit."))
        # Abans del primer canvi, una instantània al .versions/ del vault (P4), no al projecte.
        instantanies = list((self.vault / ".versions").rglob("Idea.*.md"))
        self.assertEqual(len(instantanies), 1)
        self.assertEqual(instantanies[0].read_text(encoding="utf-8"), "# Llibre\n\nText de la nota.\n")
        self.assertFalse(list((self.projecte / ".versions").rglob("Idea.*.md")) if (self.projecte / ".versions").exists() else [])
        # Es pot llegir com a instantània des de Noto.
        self.assertIsNotNone(self.f.desa_instantania())
        self.assertIs(self.f.element, nota)

    def test_historic_de_versions_d_una_nota_des_de_l_arbre(self):
        from noto.nucli import vault as vlt
        from noto.nucli import versions

        self.tria()
        obert = self.f.element
        entrada = next(e for e in vlt.llista(self.vault) if e.cami.name == "Idea.md")
        original = entrada.cami.read_text(encoding="utf-8")
        versions.desa(self.vault, "Idea.md", original.encode("utf-8"), datetime(2026, 12, 1, 9))
        entrada.cami.write_text(original + "\nMés text.\n", encoding="utf-8", newline="")

        def accio():
            menu = QMenu(self.f)
            self.f._menu_vault(menu, entrada)
            return next(a for a in menu.actions() if a.text() == "Obre l'&històric de versions…")

        self.f.demana_versio = lambda d: None
        accio().trigger()
        self.assertIs(self.f.element, obert)
        self.f.demana_versio = lambda d: d.versions[-1]
        accio().trigger()
        self.assertEqual(self.f.element.cami, entrada.cami)
        self.assertEqual(entrada.cami.read_text(encoding="utf-8"), original)
        self.assertEqual(len(versions.llista(self.vault, "Idea.md")), 2)  # la d'abans de recuperar

    def test_la_nota_no_compta_al_manuscrit(self):
        total = self.f.projecte.paraules
        self.obre_nota()
        QTest.keyClicks(self.f.editor, "una dues tres ")
        self.f._recompta()
        self.assertTrue(self.f.desa())
        self.assertEqual(self.f.projecte.paraules, total)

    def test_es_torna_a_la_posicio_de_la_nota(self):
        self.obre_nota()
        cursor = self.f.editor.textCursor()
        cursor.setPosition(5)
        self.f.editor.setTextCursor(cursor)
        self.assertTrue(self.f.obre_element(self.f.projecte.capitols[0]))
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md")))
        self.assertEqual(self.f.editor.textCursor().position(), 5)

    def test_recuperacio_d_una_nota(self):
        self.obre_nota()
        QTest.keyClicks(self.f.editor, "Sense desar. ")
        self.f.guarda_recuperacio()
        text = self.f.editor.text_cru()
        # Com si Noto s'hagués tancat malament: una altra finestra, amb la còpia encara a dins.
        self.f.editor.document().setModified(False)
        self.f.close()
        self.f = FinestraPrincipal()
        self.f.paperera_del_sistema = lambda cami: False  # mai la de debò
        self.f.obre_fora = lambda cami: True
        self.f.pregunta_recuperacio = lambda pendent, element: True
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.f.ofereix_recuperacio()
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")
        self.assertEqual(self.f.editor.text_cru(), text)

    def test_supr_al_vault_no_retira_el_document_obert(self):
        self.tria()
        obert = self.f.element
        idea = self.fill(self.grup_recerca(), "Idea")
        self.f.arbre.setCurrentItem(idea)
        self.assertIsNone(self.f._element_seleccionat())  # cap element del projecte
        self.assertTrue(self.f.retira_element())  # Supr: la nota, no el capítol obert
        self.assertFalse((self.vault / "Idea.md").exists())
        self.assertTrue((self.vault / ".trash/Idea.md").exists())
        self.assertTrue(obert.cami.exists())
        self.assertIs(self.f.element, obert)

    def test_es_conserva_el_que_era_desplegat(self):
        self.tria()
        fonts = self.fill(self.grup_recerca(), "Fonts")
        fonts.setExpanded(True)
        self.fill(fonts, "sub").setExpanded(True)
        self.f._refresca_arbre()
        fonts = self.fill(self.grup_recerca(), "Fonts")
        self.assertTrue(fonts.isExpanded())
        self.assertTrue(self.fill(fonts, "sub").isExpanded())
        self.fill(self.fill(fonts, "sub"), "foto.png")

    def test_es_posa_al_dia_amb_el_que_canvia_fora(self):
        import shutil
        self.tria()
        g = self.grup_recerca()
        fonts = self.fill(g, "Fonts")
        fonts.setExpanded(True)
        sub = self.fill(fonts, "sub")  # llegida i plegada: també es vigila
        sub.setExpanded(True)
        sub.setExpanded(False)
        llibre = self.fill(fonts, "Llibre")
        self.f.arbre.setCurrentItem(llibre)
        if VIGILA_VAULT:
            self.assertIn(str(self.vault / "Fonts"), self.f._vigilant_vault.directories())
            self.assertNotIn(str(self.vault / "Fonts/sub/x"), self.f._vigilant_vault.directories())
        self.assertFalse(self.f.actualitza_arbre_vault())  # res de nou
        (self.vault / "Fonts/Altre.md").write_text("x", encoding="utf-8", newline="\n")
        (self.vault / "Fonts/Nova").mkdir()
        (self.vault / "Fonts/sub/foto.png").unlink()
        (self.vault / "Idea.md").rename(self.vault / "Idees.md")
        (self.vault / "amagat.md").write_text("x", encoding="utf-8", newline="\n")
        (self.vault / ".amagat.md").write_text("x", encoding="utf-8", newline="\n")
        self.assertTrue(self.f.actualitza_arbre_vault())
        noms = lambda item: [item.child(i).text(0) for i in range(item.childCount())]  # noqa: E731
        self.assertEqual(noms(g), ["Fonts", "amagat", "Idees"])
        self.assertIs(self.fill(g, "Fonts"), fonts)  # el mateix element: desplegat i amb el que tenia
        self.assertTrue(fonts.isExpanded())
        self.assertEqual(noms(fonts), ["Nova", "sub", "Altre", "Article.pdf", "Llibre"])
        self.assertIs(self.f.arbre.currentItem(), llibre)  # la selecció es conserva
        self.assertEqual(noms(sub), ["(buit)"])
        self.assertEqual(self.fill(fonts, "Nova").childCount(), 1)  # es llegirà en desplegar-la
        # Una carpeta llegida que desapareix se'n va amb les de dins.
        shutil.rmtree(self.vault / "Fonts")
        self.assertTrue(self.f.actualitza_arbre_vault())
        self.assertEqual(noms(g), ["amagat", "Idees"])
        if VIGILA_VAULT:
            self.assertEqual(self.f._vigilant_vault.directories(), [str(self.vault)])
        self.f.tanca_projecte()
        self.assertEqual(self.f._vigilant_vault.directories(), [])

    @unittest.skipUnless(VIGILA_VAULT, "a Windows no es vigila: es mira la data")
    def test_el_vigilant_ho_porta_sol(self):
        self.tria()
        fonts = self.fill(self.grup_recerca(), "Fonts")
        fonts.setExpanded(True)
        (self.vault / "Fonts/Altre.md").write_text("x", encoding="utf-8", newline="\n")
        import time
        limit = time.monotonic() + 5
        while time.monotonic() < limit and fonts.childCount() < 4:
            self.app.processEvents()
            time.sleep(0.02)
        self.fill(fonts, "Altre")

    def test_sense_vigilant_es_mira_la_data(self):
        import noto.ui.finestra as fin
        vell = fin.VIGILA_VAULT
        fin.VIGILA_VAULT = False
        try:
            self.tria()
            fonts = self.fill(self.grup_recerca(), "Fonts")
            fonts.setExpanded(True)
            self.assertIn(self.vault / "Fonts", self.f._dates_vault)
            self.assertTrue(self.f._t_sondeig_vault.isActive())
            (self.vault / "Fonts/Altre.md").write_text("x", encoding="utf-8", newline="\n")
            self.f._dates_vault[self.vault / "Fonts"] -= 1  # la data pot no haver canviat prou
            self.f.actualitza_arbre_vault()
            self.fill(fonts, "Altre")
            self.f.tanca_projecte()
            self.assertFalse(self.f._t_sondeig_vault.isActive())
        finally:
            fin.VIGILA_VAULT = vell

    def test_vault_que_no_hi_es(self):
        self.tria()
        self.f.tanca_projecte()
        import shutil
        shutil.rmtree(self.vault)
        self.assertTrue(self.f.obre_projecte(self.projecte))
        g = self.grup_recerca()
        self.assertIn("no es troba", g.text(0))
        self.assertEqual(g.childCount(), 0)
        self.assertEqual(self.f.vault, self.vault)  # l'associació es conserva


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class EnllacArrossegat(BaseVault):
    """Deixar un fitxer del grup Recerca en una nota del vault hi escriu l'enllaç (§19)."""

    def setUp(self):
        super().setUp()
        self.tria()
        self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.f._item_del_vault(self.vault / "Fonts/sub/foto.png")  # desplega les carpetes

    def mime(self, relatiu):
        item = self.f._item_del_vault(self.vault / relatiu)
        self.assertIsNotNone(item, relatiu)
        return self.f.arbre.mimeData([item])

    def deixa(self, relatiu, posicio):
        """Com Qt en arrossegar-hi una fila de l'arbre i deixar-la a `posicio` del text."""
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QDragEnterEvent, QDropEvent, QTextCursor
        e = self.f.editor
        self.app.processEvents()
        cursor = QTextCursor(e.document())
        cursor.setPosition(posicio)
        punt = e.cursorRect(cursor).center()
        mime = self.mime(relatiu)
        accions = Qt.DropAction.CopyAction | Qt.DropAction.MoveAction
        entra = QDragEnterEvent(punt, accions, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(e.viewport(), entra)
        deixa = QDropEvent(QPointF(punt), accions, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(e.viewport(), deixa)
        return deixa.isAccepted()

    def test_escriu_l_enllac_on_es_deixa(self):
        idea = self.f.nota_del_vault(self.vault / "Idea.md")
        self.assertTrue(self.f.obre_element(idea))
        text = self.f.editor.text_cru()
        posicio = text.index("de la nota")
        self.assertTrue(self.deixa("Fonts/Llibre.md", posicio))
        self.assertEqual(self.f.editor.text_cru(), text[:posicio] + "[[Llibre]]" + text[posicio:])
        self.assertTrue(self.deixa("Fonts/sub/foto.png", 0))
        self.assertTrue(self.f.editor.text_cru().startswith("[[foto.png]]# Llibre"))
        self.f.editor.undo()  # cada enllaç, un pas de desfer
        self.assertEqual(self.f.editor.text_cru(), text[:posicio] + "[[Llibre]]" + text[posicio:])
        self.assertEqual(self.mime("Fonts").formats().count("application/x-noto-fitxer-vault"), 0)  # una carpeta, no

    def test_a_una_linia_amagada_va_on_es_veu(self):
        e = self.f.editor
        e.posa_text("---\ntitol: x\nestat: y\n---\n# Llibre\n\nText de la nota.\n")
        e.posa_plega_capcalera(True)
        self.app.processEvents()
        doc = e.document()
        separacio = doc.findBlockByNumber(5)
        self.assertFalse(separacio.isVisible())
        cap = doc.findBlockByNumber(4)
        self.assertEqual(e.posicio_visible(separacio.position()), cap.position() + len("# Llibre"))
        self.assertFalse(doc.findBlockByNumber(2).isVisible())  # dins de la capçalera plegada
        self.assertEqual(e.posicio_visible(doc.findBlockByNumber(2).position()), cap.position())
        self.assertEqual(e.posicio_visible(cap.position() + 2), cap.position() + 2)

    def test_nomes_a_una_nota_del_vault(self):
        text = self.f.editor.text_cru()  # el capítol obert
        from noto.nucli.vault import NotaVault
        self.assertNotIsInstance(self.f.element, NotaVault)
        self.assertFalse(self.deixa("Fonts/Llibre.md", 0))
        self.assertEqual(self.f.editor.text_cru(), text)


def espera_fins(condicio, ms):
    """Deixa córrer els esdeveniments fins que `condicio()` és certa (com `QTest.qWaitFor`,
    que PySide6 no té), o fins a `ms` mil·lisegons. Torna si s'ha complert."""
    import time
    fi = time.monotonic() + ms / 1000
    while not condicio():
        if time.monotonic() > fi:
            return False
        QTest.qWait(10)
    return True


ESPERA_IMATGES = 300  # ms: les imatges de la xarxa es pinten juntes al cap de `ESPERA_IMATGES_MS`


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class ImatgesAlEditor(BaseVault):
    """Les imatges `![[…]]` es veuen sota la línia, dins dels marges (`01 - Format.md`, §6 bis)."""

    TEXT = "# Nota\n\nAbans.\n\n![[ampla.png]]\n\nI ![[petita.png|300]] i ![[Llibre]] i ![[no-hi-es.png]].\n"

    def setUp(self):
        super().setUp()
        from PySide6.QtGui import QColor, QImage
        for nom, w, h in (("ampla.png", 4000, 1000), ("petita.png", 120, 80)):
            im = QImage(w, h, QImage.Format.Format_RGB32)
            im.fill(QColor("#88c"))
            self.assertTrue(im.save(str(self.vault / "Fonts" / nom)))
        (self.vault / "Nota.md").write_text(self.TEXT, encoding="utf-8", newline="\n")
        self.tria()
        self.f._canvia_preferencia("mostra_imatges", True)  # les preferències es desen entre proves
        self.f.resize(1100, 800)
        self.f.show()
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Nota.md")))
        self.app.processEvents()

    def bloc(self, n):
        return self.f.editor.document().findBlockByNumber(n)

    def test_dins_dels_marges(self):
        ed = self.f.editor
        bloc = self.bloc(4)
        amplada = bloc.layout().lineAt(0).width()
        mides = ed.mides_imatges(bloc, amplada)
        self.assertEqual(len(mides), 1)
        w, h = mides[0]
        self.assertLessEqual(w, amplada)
        self.assertEqual(round(w / h), 4)  # la proporció de l'original
        self.assertGreater(ed.blockBoundingRect(bloc).height(), h)

    def test_imatges_de_markdown_locals_i_de_la_xarxa(self):
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QColor, QImage
        from noto.ui.xarxa import ImatgeXarxa
        im = QImage(200, 100, QImage.Format.Format_RGB32)
        im.fill(QColor("#c88"))
        dades = QByteArray()
        buffer = QBuffer(dades)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        im.save(buffer, "PNG")
        buffer.close()
        url = "https://imatges.example/a_(b).png?x=1"
        self.de_la_xarxa[url] = bytes(dades)
        (self.vault / "Fonts" / "la foto.png").write_bytes(bytes(dades))
        text = (f"# Nota\n\nUna [![]({url})](https://pagina.example/) i ![|100](Fonts/la%20foto.png).\n\n"
                "I ![](https://falla.example/a.png).\n")
        (self.vault / "Nota.md").write_text(text, encoding="utf-8", newline="\n")
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Nota.md")))
        ed = self.f.editor
        bloc = self.bloc(2)
        self.assertEqual(ed.mides_imatges(bloc, 470), [(100, 50)])  # la local, de seguida
        self.assertTrue(espera_fins(lambda: not self.f.imatges_xarxa.esperant(), 3000))
        QTest.qWait(ESPERA_IMATGES)
        self.assertEqual(ed.mides_imatges(bloc, 470), [(200, 100), (100, 50)])  # en l'ordre del text
        self.assertEqual(ed.mides_imatges(self.bloc(4), 470), [])  # la que no s'ha pogut llegir
        self.assertEqual(sorted(self.demanades_a_la_xarxa), ["https://falla.example/a.png", url])
        # Al panell, en lectura, també: de la memòria, sense tornar-la a demanar.
        self.f.a_consulta_lectura.trigger()
        self.assertTrue(self.f.consulta_element(self.f.element))
        imatges = self.f.consulta.lectura._lectura.imatges
        self.assertIsInstance(imatges[0][0], ImatgeXarxa)
        # Una sola vegada cada imatge, i la de dins de l'enllaç porta a la pàgina.
        vista = self.f.consulta.lectura
        self.assertEqual(vista.toPlainText().count("\ufffc"), 2)
        cursor = vista.document().find("\ufffc")
        formats = cursor.charFormat()
        self.assertTrue(formats.isImageFormat())
        self.assertEqual(formats.anchorHref(), "https://pagina.example/")
        self.assertEqual(imatges[1], (self.vault / "Fonts" / "la foto.png", "100"))
        self.assertEqual(len(self.demanades_a_la_xarxa), 2)
        # Amb les imatges amagades, res de la xarxa: ni a la lectura ni a l'editor.
        self.f._canvia_preferencia("mostra_imatges", False)
        self.assertEqual([f for f, _m in self.f.consulta.lectura._lectura.imatges],
                         [self.vault / "Fonts" / "la foto.png"])
        self.assertIsNone(self.f.imatge_markdown_de("https://altra.example/b.png", self.f.element))
        self.assertEqual(len(self.demanades_a_la_xarxa), 2)
        # Tornar-les a mostrar torna a provar la que havia fallat.
        self.f._canvia_preferencia("mostra_imatges", True)
        self.assertTrue(espera_fins(lambda: len(self.demanades_a_la_xarxa) == 3, 3000))
        self.assertEqual(self.demanades_a_la_xarxa[-1], "https://falla.example/a.png")
        self.f._posa_mode_lectura(False)

    def test_nomes_imatges_que_es_troben(self):
        ed = self.f.editor
        bloc = self.bloc(6)
        self.assertEqual(ed.mides_imatges(bloc, 470), [(300, 200)])  # ni la nota ni la que falta

    def test_a_la_lectura(self):
        from noto.ui.lectura import MARGE
        self.assertTrue(self.f.llegeix_document())
        vista = self.f.consulta.lectura
        self.app.processEvents()
        self.assertEqual([c.name for c, _m in vista._lectura.imatges], ["ampla.png", "petita.png"])
        self.assertIn("(imatge: no-hi-es.png)", vista.toPlainText())
        mides = []
        bloc = vista.document().firstBlock()
        while bloc.isValid():
            it = bloc.begin()
            while not it.atEnd():
                f = it.fragment().charFormat()
                if f.isImageFormat():
                    mides.append((f.toImageFormat().width(), f.toImageFormat().height()))
                it += 1
            bloc = bloc.next()
        self.assertEqual(len(mides), 2)
        (w, h), petita = mides
        self.assertLessEqual(w, vista.viewport().width() - 2 * MARGE)
        self.assertEqual(round(w / h), 4)
        self.assertEqual(round(petita[0] / petita[1], 1), 1.5)  # |300, si hi cap
        self.assertFalse(self.f.editor.document().isModified())

    def test_facultatiu_i_sense_tocar_el_text(self):
        ed = self.f.editor
        amb = ed.blockBoundingRect(self.bloc(4)).height()
        self.f.a_mostra_imatges.trigger()
        self.assertFalse(self.f.prefs.mostra_imatges)
        sense = ed.blockBoundingRect(self.bloc(4)).height()
        self.assertLess(sense, amb)
        self.assertFalse(ed.document().isModified())
        self.assertEqual(ed.text_cru(), self.TEXT)
        self.f.a_mostra_imatges.trigger()
        self.assertEqual(ed.blockBoundingRect(self.bloc(4)).height(), amb)

    def test_centrada_o_d_un_marge_a_l_altre(self):
        ed = self.f.editor
        self.app.processEvents()
        imatge = ed.viewport().grab().toImage()
        dpr = imatge.devicePixelRatio()
        from noto.ui.editor import ESPAI_IMATGE
        espai = QFontMetricsF(ed.document().defaultFont()).lineSpacing() * ESPAI_IMATGE

        def color(x, y):
            return imatge.pixelColor(round(x * dpr), round(y * dpr)).name()

        for n, amplada_esperada in ((4, None), (6, 300)):
            bloc = self.bloc(n)
            geometria = ed.blockBoundingGeometry(bloc).translated(ed.contentOffset())
            primera = bloc.layout().lineAt(0)
            darrera = bloc.layout().lineAt(bloc.layout().lineCount() - 1)
            (w, h), = ed.mides_imatges(bloc, primera.width())
            y = geometria.top() + darrera.y() + darrera.height() + espai + h / 2
            esquerra, dreta = geometria.left() + primera.x(), geometria.left() + primera.x() + primera.width()
            mig = (esquerra + dreta) / 2
            self.assertEqual(color(mig, y), "#8888cc")
            if amplada_esperada is None:  # la que no hi cabia, d'un marge a l'altre
                self.assertEqual(w, int(primera.width()))
                self.assertEqual(color(esquerra + 3, y), "#8888cc")
                self.assertEqual(color(dreta - 3, y), "#8888cc")
            else:  # la petita, centrada: el mateix espai a cada banda
                self.assertEqual(w, amplada_esperada)
                self.assertNotEqual(color(esquerra + 3, y), "#8888cc")
                self.assertNotEqual(color(dreta - 3, y), "#8888cc")
                self.assertEqual(color(mig - w / 2 + 3, y), "#8888cc")
                self.assertEqual(color(mig + w / 2 - 3, y), "#8888cc")

    def test_es_pot_baixar_fins_al_final(self):
        # La imatge es resol després d'obrir: no canvia el nombre de línies, però l'editor ha de
        # tornar a calcular fins on es baixa (abans calia redimensionar la finestra).
        from PySide6.QtGui import QColor, QImage
        im = QImage(500, 2000, QImage.Format.Format_RGB32)
        im.fill(QColor("#88c"))
        self.assertTrue(im.save(str(self.vault / "Fonts" / "alta.png")))
        ed = self.f.editor
        resol = ed.resol_imatge
        ed.resol_imatge = lambda desti: None
        text = "".join(f"Paràgraf {n}.\n\n" for n in range(25)) + "![[alta.png]]\n\n![[alta.png]]\n\nFinal.\n"
        ed.setPlainText(text)
        self.app.processEvents()
        ed.resol_imatge = resol
        ed.refresca_imatges()
        self.app.processEvents()
        barra = ed.verticalScrollBar()
        barra.setValue(barra.maximum())
        self.app.processEvents()
        final = ed.document().lastBlock().previous()
        self.assertEqual(final.text(), "Final.")
        geometria = ed.blockBoundingGeometry(final).translated(ed.contentOffset())
        self.assertLessEqual(geometria.bottom(), ed.viewport().height())

    def test_es_pinta(self):
        imatge = self.f.editor.viewport().grab().toImage()
        colors = {imatge.pixelColor(x, y).name() for x in range(0, imatge.width(), 7)
                  for y in range(0, imatge.height(), 7)}
        self.assertIn("#8888cc", colors)

    def test_barra_amb_el_nom(self):
        self.assertEqual(self.f.barra_document.titol.text(), "Nota")
        boto = self.f.barra_document.boto(self.f.a_mostra_imatges)
        self.assertIsNotNone(boto)
        # Només la icona; el mode s'ha de veure: premut, i el consell ho diu.
        self.assertEqual(boto.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.assertTrue(boto.isChecked())
        self.assertIn("Clic: amaga-les", self.f.a_mostra_imatges.toolTip())
        boto.click()
        self.assertFalse(boto.isChecked())
        self.assertIn("Clic: mostra-les", self.f.a_mostra_imatges.toolTip())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class MoureAlVault(BaseVault):
    """Arrossegar fitxers i carpetes del vault a una altra carpeta (`01 - Format.md`, §19)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Arxiu").mkdir()
        self.avisos = []
        self.f.avisa_no_es_pot_moure = self.avisos.append
        self.preguntes = []
        self.f.pregunta_mou_amb_enllacos = lambda relatiu, afectats: self.preguntes.append(
            [e.text for e in afectats]) or True
        self.tria()

    def item(self, relatiu):
        item = self.f._item_del_vault(self.vault / relatiu)
        self.assertIsNotNone(item, relatiu)
        return item

    def deixa(self, relatiu, sobre, indicador=None):
        """Com l'arbre en deixar-hi una fila: la carpeta on va i, si n'hi ha, la mou."""
        from PySide6.QtWidgets import QAbstractItemView
        P = QAbstractItemView.DropIndicatorPosition
        arrossegat = self.item(relatiu)
        desti = self.grup_recerca() if sobre == "" else self.item(sobre)
        carpeta = self.f.arbre.carpeta_per_deixar(arrossegat, desti, indicador or P.OnItem)
        if carpeta is None:
            return False
        rebut = []
        self.f.arbre.vault_mogut.connect(lambda e, c: rebut.append((e.cami, c)))
        entrada = self.f._entrada_vault(arrossegat)
        self.f.arbre.vault_mogut.emit(entrada, carpeta)  # com dropEvent: connectat a mou_al_vault
        self.assertEqual(rebut, [(entrada.cami, carpeta)])
        return not entrada.cami.exists()

    def noms(self, item):
        return [item.child(i).text(0) for i in range(item.childCount())]

    def test_l_historic_de_versions_hi_va(self):
        from noto.nucli import versions

        versions.desa(self.vault, "Fonts/Llibre.md", b"abans\n", datetime(2026, 12, 1, 9))
        self.assertTrue(self.deixa("Fonts/Llibre.md", "Arxiu"))
        nou = self.vault / "Arxiu/Llibre.md"
        self.f.demana_nom_vault = lambda *a: "Llibre nou"
        self.assertTrue(self.f.canvia_nom_al_vault(self.f._entrada_vault(self.item("Arxiu/Llibre.md"))))
        self.assertFalse(nou.exists())
        vistos = []
        self.f.demana_versio = lambda d: vistos.append(d.versions) or None
        self.f.mostra_versions(self.f.nota_del_vault(self.vault / "Arxiu/Llibre nou.md"))
        self.assertIn("abans\n", [v.cami.read_text(encoding="utf-8") for v in vistos[0]])

    def test_una_nota_a_una_carpeta_i_a_l_arrel(self):
        from PySide6.QtWidgets import QAbstractItemView
        self.item("Fonts/sub").setExpanded(True)
        self.assertTrue(self.deixa("Idea.md", "Fonts"))
        self.assertTrue((self.vault / "Fonts/Idea.md").is_file())
        self.assertNotIn("Idea", self.noms(self.grup_recerca()))
        fonts = self.fill(self.grup_recerca(), "Fonts")
        self.assertEqual(self.noms(fonts), ["sub", "Article.pdf", "Idea", "Llibre"])
        self.assertTrue(self.fill(fonts, "sub").isExpanded())  # el que era desplegat, ho continua sent
        # La selecció queda en el que s'ha mogut, on s'ha deixat, no al document obert.
        self.assertIs(self.f.arbre.currentItem(), self.fill(fonts, "Idea"))
        # Tampoc si el document obert és una nota del vault d'una altra carpeta: no s'hi torna.
        llibre = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.assertTrue(self.f.obre_element(llibre))
        self.assertTrue(self.deixa("Fonts/Idea.md", "Arxiu"))
        self.assertIs(self.f.arbre.currentItem(), self.item("Arxiu/Idea.md"))
        fonts = self.fill(self.grup_recerca(), "Fonts")
        fonts.setExpanded(False)  # la carpeta del document obert, plegada: no s'hi torna
        self.assertTrue(self.deixa("Arxiu/Idea.md", "Arxiu", QAbstractItemView.DropIndicatorPosition.BelowItem))
        self.assertIs(self.f.arbre.currentItem(), self.fill(self.grup_recerca(), "Idea"))
        self.assertFalse(self.fill(self.grup_recerca(), "Fonts").isExpanded())
        self.assertTrue(self.deixa("Idea.md", "Fonts"))
        # Una carpeta dins d'una altra: el mateix.
        self.assertTrue(self.deixa("Fonts/sub", "Arxiu"))
        self.assertIs(self.f.arbre.currentItem(), self.item("Arxiu/sub"))
        self.assertTrue(self.deixa("Arxiu/sub", "Fonts"))
        # Deixar-la entre dues files de l'arrel (o sobre un fitxer) la porta a la carpeta d'aquelles files.
        self.assertTrue(self.deixa("Fonts/Idea.md", "Arxiu", QAbstractItemView.DropIndicatorPosition.BelowItem))
        self.assertTrue((self.vault / "Idea.md").is_file())
        self.assertTrue(self.deixa("Fonts/Article.pdf", ""))  # sobre el grup: l'arrel
        self.assertTrue((self.vault / "Article.pdf").is_file())

    def test_arrossegant_s_obre_la_carpeta_plegada(self):
        """Parar-se arrossegant sobre una carpeta plegada l'obre (i la llegeix), per poder
        deixar-ho en una subcarpeta; passar-hi de llarg, no."""
        arbre = self.f.arbre
        sub = self.item("Fonts/sub")
        self.assertFalse(sub.isExpanded())
        self.assertEqual(self.noms(sub), ["…"])  # encara no llegida
        arbre._espera_per_obrir(sub)
        self.assertTrue(arbre._t_obre.isActive())
        arbre._espera_per_obrir(self.item("Fonts/Llibre.md"))  # de llarg: un fitxer no s'obre
        self.assertFalse(arbre._t_obre.isActive())
        arbre._espera_per_obrir(sub)
        arbre._t_obre.timeout.emit()
        self.assertTrue(sub.isExpanded())
        self.assertEqual(self.noms(sub), ["foto.png"])
        self.assertTrue(self.deixa("Idea.md", "Fonts/sub"))
        self.assertTrue((self.vault / "Fonts/sub/Idea.md").is_file())
        # Si s'acaba l'arrossegament abans d'hora, no s'obre res.
        arxiu = self.item("Arxiu")
        arxiu.setExpanded(False)
        arbre._espera_per_obrir(arxiu)
        arbre._acaba_arrossegar()
        self.assertFalse(arbre._t_obre.isActive())

    def test_una_carpeta(self):
        self.item("Fonts/sub").setExpanded(True)
        self.assertTrue(self.deixa("Fonts", "Arxiu"))
        self.assertTrue((self.vault / "Arxiu/Fonts/sub/foto.png").is_file())
        arxiu = self.fill(self.grup_recerca(), "Arxiu")
        fonts = self.fill(arxiu, "Fonts")
        self.assertTrue(fonts.isExpanded())
        self.assertTrue(self.fill(fonts, "sub").isExpanded())
        self.assertEqual(self.noms(self.grup_recerca()), ["Arxiu", "Idea"])

    def test_on_no_es_pot_deixar(self):
        self.item("Fonts/sub")
        self.assertFalse(self.deixa("Fonts/Llibre.md", "Fonts"))  # ja hi és
        self.assertFalse(self.deixa("Fonts", "Fonts"))  # dins d'ella mateixa
        self.assertFalse(self.deixa("Fonts", "Fonts/sub"))  # dins d'una descendent
        self.assertFalse(self.deixa("Idea.md", ""))  # ja és a l'arrel
        # Fora del vault: al Manuscrit o entre els grups.
        arrossegat, manuscrit = self.item("Idea.md"), self.f.arbre.manuscrit()
        from PySide6.QtWidgets import QAbstractItemView
        P = QAbstractItemView.DropIndicatorPosition
        self.assertIsNone(self.f.arbre.carpeta_per_deixar(arrossegat, manuscrit, P.OnItem))
        self.assertIsNone(self.f.arbre.carpeta_per_deixar(arrossegat, manuscrit.child(0), P.BelowItem))
        self.assertIsNone(self.f.arbre.carpeta_per_deixar(arrossegat, self.grup_recerca(), P.AboveItem))
        # Un capítol no va al vault.
        self.assertIsNone(self.f.arbre.carpeta_per_deixar(manuscrit.child(0), self.item("Fonts"), P.OnItem))
        self.assertIsNone(self.f.arbre.posicio_per_deixar(arrossegat, manuscrit, P.OnItem))
        self.assertTrue((self.vault / "Idea.md").is_file())
        self.assertEqual(self.avisos, [])

    def test_un_nom_que_ja_hi_es(self):
        (self.vault / "Fonts/IDEA.md").write_text("altra", encoding="utf-8", newline="\n")
        self.assertFalse(self.deixa("Idea.md", "Fonts"))
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("IDEA.md", self.avisos[0])
        self.assertEqual((self.vault / "Fonts/IDEA.md").read_text(encoding="utf-8"), "altra")
        self.assertTrue((self.vault / "Idea.md").is_file())

    def respon(self, resposta):
        """La resposta a la pregunta dels enllaços: True actualitza, False no, None no es mou."""
        self.f.pregunta_mou_amb_enllacos = lambda relatiu, afectats: self.preguntes.append(
            [(e.text, e.nou) for e in afectats]) or resposta

    def test_pregunta_pels_enllacos(self):
        fitxa = self.vault / "Arxiu/Fitxa.md"
        fitxa.write_text("Vegeu [[Fonts/Llibre]] i [[Idea]].", encoding="utf-8", newline="\n")
        self.respon(None)
        self.assertFalse(self.deixa("Fonts/Llibre.md", "Arxiu"))  # s'hi fa enrere: no es mou
        self.assertEqual(self.preguntes, [[("[[Fonts/Llibre]]", "[[Llibre]]")]])  # [[Idea]], pel nom
        self.assertTrue((self.vault / "Fonts/Llibre.md").is_file())
        self.assertTrue(self.deixa("Idea.md", "Fonts"))  # cap enllaç canvia: sense preguntar
        self.assertEqual(len(self.preguntes), 1)
        self.respon(False)  # es mou sense tocar-los
        self.assertTrue(self.deixa("Fonts/Llibre.md", "Arxiu"))
        self.assertEqual(fitxa.read_text(encoding="utf-8"), "Vegeu [[Fonts/Llibre]] i [[Idea]].")
        self.assertIn("no s'han actualitzat", self.f.statusBar().currentMessage())

    def test_actualitza_els_enllacos(self):
        fitxa = self.vault / "Arxiu/Fitxa.md"
        fitxa.write_bytes("Vegeu [[Fonts/Llibre#Cap|el llibre]]\r\ni [foto](../Fonts/sub/foto.png).\r\n".encode())
        self.respon(True)
        self.assertTrue(self.deixa("Fonts", "Arxiu"))
        # [[Fonts/Llibre]] es continua trobant pel final del camí; el Markdown relatiu, no.
        self.assertEqual(self.preguntes, [[("[foto](../Fonts/sub/foto.png)", "[foto](Fonts/sub/foto.png)")]])
        self.assertTrue(self.deixa("Arxiu/Fonts/Llibre.md", ""))
        self.assertEqual(fitxa.read_bytes().decode(),
                         "Vegeu [[Llibre#Cap|el llibre]]\r\ni [foto](Fonts/sub/foto.png).\r\n")
        self.assertIn("S'ha actualitzat 1 enllaç.", self.f.statusBar().currentMessage())
        # Abans de tocar-la, la nota es va desar a .versions/ del vault (P4).
        versions = sorted((self.vault / ".versions").rglob("Fitxa.*.md"))
        self.assertEqual(len(versions), 2)
        self.assertTrue(any(b"[[Fonts/Llibre#Cap|el llibre]]" in v.read_bytes() for v in versions))

    def test_obsidian_actualitza_sempre(self):
        (self.vault / ".obsidian/app.json").write_text(
            '{"alwaysUpdateLinks": true, "newLinkFormat": "absolute"}', encoding="utf-8", newline="\n")
        fitxa = self.vault / "Arxiu/Fitxa.md"
        fitxa.write_text("[[Fonts/Llibre]]", encoding="utf-8", newline="\n")
        self.respon(None)
        self.assertTrue(self.deixa("Fonts/Llibre.md", ""))
        self.assertEqual(self.preguntes, [])  # sense preguntar
        self.assertEqual(fitxa.read_text(encoding="utf-8"), "[[Llibre]]")  # des de l'arrel

    def test_la_nota_oberta_es_canvia_a_l_editor(self):
        llibre = self.vault / "Fonts/Llibre.md"
        llibre.write_text("Vegeu [foto](sub/foto.png).", encoding="utf-8", newline="\n")
        nota = self.f.nota_del_vault(llibre)
        self.assertTrue(self.f.obre_element(nota))
        self.respon(True)
        self.assertTrue(self.deixa("Fonts/Llibre.md", "Arxiu"))
        self.assertEqual(self.f.editor.text_cru(), "Vegeu [foto](../Fonts/sub/foto.png).")
        self.assertEqual((self.vault / "Arxiu/Llibre.md").read_text(encoding="utf-8"),
                         "Vegeu [foto](../Fonts/sub/foto.png).")
        self.assertFalse(self.f.editor.document().isModified())
        self.f.editor.undo()  # un sol pas de desfer
        self.assertEqual(self.f.editor.text_cru(), "Vegeu [foto](sub/foto.png).")

    def test_la_nota_oberta_la_segueix(self):
        nota = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.assertTrue(self.f.obre_element(nota))
        cursor = self.f.editor.textCursor()
        cursor.setPosition(4)
        self.f.editor.setTextCursor(cursor)
        self.escriu_al_final("Sense desar.")
        self.assertTrue(self.deixa("Fonts", "Arxiu"))
        nou = self.vault / "Arxiu/Fonts/Llibre.md"
        self.assertIs(self.f.element, nota)
        self.assertEqual(nota.cami, nou)
        self.assertEqual(nota.relatiu, "Arxiu/Fonts/Llibre.md")
        self.assertTrue(nou.read_text(encoding="utf-8").endswith("Sense desar."))  # desada abans
        self.assertIs(self.f.nota_del_vault(nou), nota)
        self.assertIn(str(nou), self.f._vigilant.files())
        self.assertEqual(self.f.posicions.darrer(self.vault), "Arxiu/Fonts/Llibre.md")
        self.assertEqual(self.f.recuperacio.pendents(self.vault), [])
        # Es continua escrivint i desant al lloc nou.
        self.escriu_al_final(" Més.")
        self.assertTrue(self.f.desa())
        self.assertTrue(nou.read_text(encoding="utf-8").endswith("Més."))
        self.assertFalse((self.vault / "Fonts").exists())
        # El cursor es recorda al lloc nou.
        self.assertTrue(self.f.obre_element(self.f.projecte.capitols[0]))
        self.assertIsNotNone(self.f.posicions.cursor(self.vault, "Arxiu/Fonts/Llibre.md"))
        self.assertTrue(self.f.enrere())
        self.assertIs(self.f.element, nota)

    def test_l_historial_i_el_panell_de_consulta(self):
        nota = self.f.nota_del_vault(self.vault / "Idea.md")
        self.assertTrue(self.f.obre_element(nota))
        self.assertTrue(self.f.obre_element(self.f.projecte.capitols[0]))
        llibre = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.assertTrue(self.f.consulta_element(llibre))
        self.assertTrue(self.deixa("Idea.md", "Arxiu"))
        self.assertTrue(self.deixa("Fonts", "Arxiu"))
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Arxiu/Fonts/Llibre.md")
        self.assertNotIn("ja no és al disc", self.f.consulta.titol.text())
        self.assertTrue(self.f.enrere())  # l'historial porta a la nota, on és ara
        self.assertIs(self.f.element, nota)
        self.assertEqual(nota.cami, self.vault / "Arxiu/Idea.md")


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class MoureDiversesAlVault(BaseVault):
    """Triar diverses entrades del vault i moure-les juntes (`01 - Format.md`, §19)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Arxiu").mkdir()
        self.avisos = []
        self.f.avisa_no_es_pot_moure = self.avisos.append
        self.preguntes = []
        self.f.pregunta_mou_diverses_amb_enllacos = lambda n, afectats: self.preguntes.append(
            (n, [(e.text, e.nou) for e in afectats])) or True
        self.tria()
        self.f.show()

    def item(self, relatiu):
        item = self.f._item_del_vault(self.vault / relatiu)
        self.assertIsNotNone(item, relatiu)
        return item

    def clica(self, item, modificadors=None):
        from PySide6.QtCore import Qt
        arbre = self.f.arbre
        arbre.scrollToItem(item)
        QTest.mouseClick(arbre.viewport(), Qt.MouseButton.LeftButton,
                         modificadors or Qt.KeyboardModifier.NoModifier, arbre.visualItemRect(item).center())

    def tria_files(self, *relatius):
        self.f.arbre.clearSelection()
        self.f.arbre.setCurrentItem(self.item(relatius[0]))
        for r in relatius[1:]:
            self.item(r).setSelected(True)

    def noms(self, entrades):
        return [e.cami.relative_to(self.vault).as_posix() for e in entrades]

    def test_ctrl_i_maj_trien_nomes_al_vault(self):
        from PySide6.QtCore import Qt
        Ctrl, Maj = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier
        self.item("Fonts").setExpanded(True)
        self.clica(self.item("Idea.md"))
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")  # el clic sol obre la nota
        self.clica(self.item("Fonts/Llibre.md"), Ctrl)
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")  # amb Ctrl, només tria
        self.assertEqual(self.noms(self.f.arbre.seleccionades_vault()), ["Fonts/Llibre.md", "Idea.md"])
        self.clica(self.item("Arxiu"), Ctrl)
        self.assertFalse(self.item("Arxiu").isExpanded() and self.item("Arxiu").childCount() > 1)
        self.assertEqual(len(self.f.arbre.seleccionades_vault()), 3)
        # Una carpeta triada inclou el que té a dins.
        self.clica(self.item("Fonts"), Ctrl)
        self.assertEqual(self.noms(self.f.arbre.seleccionades_vault()), ["Arxiu", "Fonts", "Idea.md"])
        # Un capítol amb Ctrl es tria sol: fora del vault, una sola fila.
        capitol = self.f.arbre.manuscrit().child(0)
        self.clica(capitol, Ctrl)
        self.assertEqual(self.f.arbre.selectedItems(), [capitol])
        self.assertEqual(self.f.arbre.seleccionades_vault(), [])
        # Maj des d'un capítol cap al vault, tampoc.
        self.clica(self.item("Idea.md"), Maj)
        self.assertEqual(self.f.arbre.selectedItems(), [self.item("Idea.md")])
        # Maj dins del vault: el tram.
        self.clica(self.item("Fonts/Llibre.md"), Maj)
        self.assertGreater(len(self.f.arbre.seleccionades_vault()), 1)

    def test_el_menu_de_diverses(self):
        self.tria_files("Idea.md", "Fonts/Article.pdf")
        accions = [a.text() for a in self.f.menu_arbre().actions() if not a.isSeparator()]
        self.assertEqual(accions, ["&Mou a…", "Cop&ia a…", "Crea una &subcarpeta amb els elements…", "Mou a la pape&rera…"])
        paperera = self.f.menu_arbre().actions()[-1]
        self.assertFalse(paperera.icon().isNull())
        self.tria_files("Idea.md")  # una sola: el menú de sempre
        self.assertIn("Canvia el &nom…", [a.text().split("\t")[0] for a in self.f.menu_arbre().actions()])

    def test_mou_a_una_sola(self):
        """El menú d'una sola entrada també té *Mou a…*: es mou com arrossegant-la."""
        fitxa = self.vault / "Arxiu/Fitxa.md"
        fitxa.write_text("[[Fonts/Llibre]]", encoding="utf-8", newline="\n")
        self.tria_files("Fonts/Llibre.md")
        accio = next(a for a in self.f.menu_arbre().actions() if a.text() == "&Mou a…")
        preguntes, demanades = [], []
        self.f.pregunta_mou_amb_enllacos = lambda relatiu, afectats: preguntes.append(relatiu) or True
        self.f.demana_carpeta_vault = lambda e: demanades.append(self.noms(e)) or self.vault / "Fonts"
        accio.trigger()  # la mateixa carpeta: no es mou res
        self.assertTrue((self.vault / "Fonts/Llibre.md").is_file())
        self.assertIn("Ja és a", self.f.statusBar().currentMessage())
        self.f.demana_carpeta_vault = lambda e: demanades.append(self.noms(e)) or self.vault / "Arxiu"
        accio.trigger()
        self.assertEqual(demanades, [["Fonts/Llibre.md"]] * 2)
        self.assertTrue((self.vault / "Arxiu/Llibre.md").is_file())
        self.assertEqual(preguntes, ["Fonts/Llibre.md"])
        self.assertEqual(fitxa.read_text(encoding="utf-8"), "[[Llibre]]")
        # Una carpeta també.
        self.tria_files("Fonts")
        self.assertIn("&Mou a…", [a.text() for a in self.f.menu_arbre().actions()])

    def test_el_dialeg_d_una_sola(self):
        from noto.ui.carpeta_vault import DialegCarpetaVault
        dialeg = DialegCarpetaVault(self.vault, "«Idea.md»", parent=self.f, una=True)
        self.assertEqual(dialeg.b_mou.text(), "&Mou")
        dialeg.close()
        dialeg = DialegCarpetaVault(self.vault, "«Idea.md»", parent=self.f, una=True, copia=True)
        self.assertEqual((dialeg.windowTitle(), dialeg.b_mou.text()), ("Copia a…", "&Copia"))
        dialeg.close()

    def copia_a(self, carpeta):
        """Tria *Copia a…* al menú, amb `carpeta` com a resposta (None, es cancel·la)."""
        demanades = []
        self.f.demana_carpeta_vault = lambda e, copia=False: demanades.append((self.noms(e), copia)) or carpeta
        next(a for a in self.f.menu_arbre().actions() if a.text() == "Cop&ia a…").trigger()
        return demanades

    def test_copia_a_una_sola(self):
        original = (self.vault / "Fonts/Llibre.md").read_bytes()
        self.tria_files("Fonts/Llibre.md")
        self.assertEqual(self.copia_a(None), [(["Fonts/Llibre.md"], True)])
        self.assertEqual(list((self.vault / "Arxiu").iterdir()), [])
        obert = self.f.element
        self.copia_a(self.vault / "Arxiu")
        self.assertEqual((self.vault / "Arxiu/Llibre.md").read_bytes(), original)
        self.assertEqual((self.vault / "Fonts/Llibre.md").read_bytes(), original)
        self.assertEqual(self.f.arbre.selectedItems(), [self.item("Arxiu/Llibre.md")])
        self.assertIs(self.f.element, obert)  # la còpia no s'obre
        # A la mateixa carpeta, un altre nom.
        self.copia_a(self.vault / "Arxiu")
        self.assertEqual((self.vault / "Arxiu/Llibre 2.md").read_bytes(), original)
        self.assertIn("Llibre.md → Llibre 2.md", self.f.statusBar().currentMessage())

    def test_copia_a_diverses(self):
        self.item("Fonts/sub")
        self.tria_files("Fonts/Llibre.md", "Fonts/sub", "Fonts/sub/foto.png", "Idea.md")
        self.assertEqual(len(self.copia_a(self.vault / "Arxiu")), 1)
        for r in ("Llibre.md", "sub/foto.png", "Idea.md"):
            self.assertTrue((self.vault / "Arxiu" / r).is_file(), r)
        for r in ("Fonts/Llibre.md", "Fonts/sub/foto.png", "Idea.md"):
            self.assertTrue((self.vault / r).is_file(), r)
        self.assertFalse((self.vault / "Arxiu/foto.png").exists())  # ja va amb la carpeta
        self.assertEqual(sorted(self.noms(self.f.arbre.seleccionades_vault())),
                         ["Arxiu/Idea.md", "Arxiu/Llibre.md", "Arxiu/sub"])
        self.assertIn("S'han copiat 3 elements a Arxiu/.", self.f.statusBar().currentMessage())

    def test_copia_a_amb_canvis_sense_desar(self):
        self.clica(self.item("Idea.md"))
        QTest.keyClicks(self.f.editor, "text acabat de posar ")
        self.tria_files("Idea.md")
        self.copia_a(self.vault / "Arxiu")
        self.assertIn("text acabat de posar", (self.vault / "Arxiu/Idea.md").read_text(encoding="utf-8"))
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")

    def test_mou_a(self):
        fitxa = self.vault / "Arxiu/Fitxa.md"
        fitxa.write_text("[[Fonts/Llibre]] i [foto](../Fonts/sub/foto.png)", encoding="utf-8", newline="\n")
        self.item("Fonts/sub")
        self.tria_files("Fonts/Llibre.md", "Fonts/sub", "Idea.md")
        entrades = self.f.arbre.seleccionades_vault()
        demanades = []
        self.f.demana_carpeta_vault = lambda e: demanades.append(self.noms(e)) or self.vault / "Arxiu"
        self.assertTrue(self.f.mou_seleccio_vault(entrades))
        self.assertEqual(demanades, [["Fonts/sub", "Fonts/Llibre.md", "Idea.md"]])
        for r in ("Arxiu/Llibre.md", "Arxiu/sub/foto.png", "Arxiu/Idea.md"):
            self.assertTrue((self.vault / r).exists(), r)
        # Una sola pregunta, amb els enllaços calculats com si es moguessin tots alhora.
        self.assertEqual(self.preguntes, [(3, [("[[Fonts/Llibre]]", "[[Llibre]]"),
                                               ("[foto](../Fonts/sub/foto.png)", "[foto](sub/foto.png)")])])
        self.assertEqual(fitxa.read_text(encoding="utf-8"), "[[Llibre]] i [foto](sub/foto.png)")
        self.assertIn("S'han mogut 3 elements a Arxiu/.", self.f.statusBar().currentMessage())
        # La selecció queda en el que s'ha mogut.
        self.assertEqual(sorted(self.noms(self.f.arbre.seleccionades_vault())),
                         ["Arxiu/Idea.md", "Arxiu/Llibre.md", "Arxiu/sub"])

    def test_el_que_no_es_pot(self):
        (self.vault / "Arxiu/Idea.md").write_text("altra", encoding="utf-8", newline="\n")
        self.tria_files("Idea.md", "Fonts/Article.pdf")
        self.assertFalse(self.f.mou_diverses_al_vault(self.f.arbre.seleccionades_vault(), self.vault / "Arxiu"))
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("Idea.md", self.avisos[0])
        self.assertTrue((self.vault / "Fonts/Article.pdf").is_file())  # no s'ha mogut res
        self.avisos.clear()
        self.tria_files("Idea.md", "Arxiu")
        self.assertFalse(self.f.mou_diverses_al_vault(self.f.arbre.seleccionades_vault(), self.vault))
        self.assertEqual(self.avisos, [])  # ja hi són
        # El diàleg no ofereix les carpetes que es mouen ni les amagades.
        from noto.ui.carpeta_vault import carpetes
        self.item("Fonts/sub")
        self.assertEqual([c.relative_to(self.vault).as_posix() for c in carpetes(self.vault, [self.vault / "Fonts"])],
                         [".", "Arxiu"])

    def test_la_nota_oberta_la_segueix(self):
        nota = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.assertTrue(self.f.obre_element(nota))
        self.tria_files("Fonts/Llibre.md", "Idea.md")
        self.assertTrue(self.f.mou_diverses_al_vault(self.f.arbre.seleccionades_vault(), self.vault / "Arxiu"))
        self.assertIs(self.f.element, nota)
        self.assertEqual(nota.cami, self.vault / "Arxiu/Llibre.md")

    def test_subcarpeta_amb_els_elements(self):
        self.item("Fonts/sub")
        self.tria_files("Fonts/Llibre.md", "Fonts/Article.pdf")
        llocs = []
        self.f.demana_nom_subcarpeta = lambda carpeta: llocs.append(carpeta) or "Lectures"
        nova = self.f.subcarpeta_amb(self.f.arbre.seleccionades_vault())
        self.assertEqual(llocs, [self.vault / "Fonts"])  # la carpeta que els conté
        self.assertEqual(nova, self.vault / "Fonts/Lectures")
        self.assertTrue((nova / "Llibre.md").is_file())
        self.assertTrue((nova / "Article.pdf").is_file())
        self.assertIsNotNone(self.f._item_del_vault(nova / "Llibre.md"))
        # De carpetes diferents: a la que les conté totes.
        self.tria_files("Idea.md", "Fonts/sub/foto.png")
        self.f.demana_nom_subcarpeta = lambda carpeta: llocs.append(carpeta) or "Junts"
        self.assertEqual(self.f.subcarpeta_amb(self.f.arbre.seleccionades_vault()), self.vault / "Junts")
        self.assertEqual(llocs[-1], self.vault)
        self.assertTrue((self.vault / "Junts/foto.png").is_file())
        # Si no s'hi pot moure res, la carpeta nova no es queda.
        (self.vault / "Doble.md").write_text("x", encoding="utf-8", newline="\n")
        (self.vault / "Arxiu/Doble.md").write_text("x", encoding="utf-8", newline="\n")
        self.f._reomple_carpeta_vault(self.vault)
        self.f._reomple_carpeta_vault(self.vault / "Arxiu")
        self.tria_files("Doble.md", "Arxiu/Doble.md")
        self.f.demana_nom_subcarpeta = lambda carpeta: "Repetits"
        self.assertIsNone(self.f.subcarpeta_amb(self.f.arbre.seleccionades_vault()))
        self.assertFalse((self.vault / "Repetits").exists())
        self.assertEqual(len(self.avisos), 1)

    def test_arrossegant_diverses(self):
        from PySide6.QtWidgets import QAbstractItemView
        P = QAbstractItemView.DropIndicatorPosition
        self.tria_files("Idea.md", "Fonts")
        entrades = self.f.arbre.seleccionades_vault()
        arbre = self.f.arbre
        self.assertIsNone(arbre.carpeta_per_deixar_diverses(entrades, self.item("Fonts/sub"), P.OnItem))
        self.assertIsNone(arbre.carpeta_per_deixar_diverses(entrades, self.grup_recerca(), P.OnItem))  # ja hi són
        carpeta = arbre.carpeta_per_deixar_diverses(entrades, self.item("Arxiu"), P.OnItem)
        self.assertEqual(carpeta, self.vault / "Arxiu")
        arbre.vault_moguts.emit(entrades, carpeta)  # com dropEvent
        self.assertTrue((self.vault / "Arxiu/Idea.md").is_file())
        self.assertTrue((self.vault / "Arxiu/Fonts/Llibre.md").is_file())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class CopiarDeForaAlVault(BaseVault):
    """Arrossegar fitxers des del gestor de fitxers a una carpeta del vault (`01 - Format.md`, §19)."""

    def setUp(self):
        super().setUp()
        self.tria()
        self.f._canvia_preferencia("tots_els_fitxers", False)  # la configuració és de tota la classe
        self.avisos = []
        self.f.avisa_no_s_ha_copiat = self.avisos.append
        self.fora = self.tmp / "baixades"
        self.fora.mkdir()
        for nom in ("Nou.pdf", "Article.pdf", "dades.zip"):
            (self.fora / nom).write_bytes(b"de fora")

    def deixa(self, camins, item, accions=None, mime=None):
        """Els esdeveniments que envia Qt quan ve d'un altre programa. Torna (es pot deixar
        allà, l'acció que se li diu a l'altre programa)."""
        from PySide6.QtCore import QMimeData, QPointF, QUrl
        from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
        arbre = self.f.arbre
        self.app.processEvents()
        arbre.scrollToItem(item)
        punt = arbre.visualItemRect(item).center()
        if mime is None:
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(c)) for c in camins])
        accions = accions or Qt.DropAction.MoveAction | Qt.DropAction.CopyAction
        args = (accions, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        entra = QDragEnterEvent(punt, *args)
        QApplication.sendEvent(arbre.viewport(), entra)
        if not entra.isAccepted():
            return False, None
        mou = QDragMoveEvent(punt, *args)
        QApplication.sendEvent(arbre.viewport(), mou)
        self.marcat = arbre.desti_marcat
        cau = QDropEvent(QPointF(punt), *args)
        QApplication.sendEvent(arbre.viewport(), cau)
        self.assertIsNone(arbre.desti_marcat)
        self.app.processEvents()  # la còpia es fa després de respondre
        return mou.isAccepted() and cau.isAccepted(), cau.dropAction()

    def test_a_una_carpeta_plegada(self):
        fonts = self.fill(self.grup_recerca(), "Fonts")
        self.assertFalse(fonts.isExpanded())
        fet, accio = self.deixa([self.fora / "Nou.pdf", self.fora / "Article.pdf", self.fora / "dades.zip"], fonts)
        self.assertTrue(fet)
        self.assertIs(self.marcat, fonts)
        # Mai «mogut»: el gestor de fitxers n'esborraria l'original.
        self.assertEqual(accio, Qt.DropAction.CopyAction)
        self.assertTrue((self.fora / "Nou.pdf").is_file())
        self.assertEqual((self.vault / "Fonts/Article.pdf").read_bytes(), b"x")
        self.assertEqual((self.vault / "Fonts/Article 2.pdf").read_bytes(), b"de fora")
        self.assertTrue((self.vault / "Fonts/dades.zip").is_file())
        # El `.zip` també es veu: l'arbre passa a mostrar tots els fitxers.
        self.assertEqual({i.text(0) for i in self.f.arbre.selectedItems()}, {"Nou.pdf", "Article 2.pdf", "dades.zip"})
        missatge = self.f.statusBar().currentMessage()
        self.assertIn("Article.pdf → Article 2.pdf", missatge)
        self.assertIn("mostra tots els fitxers", missatge)
        self.assertEqual(self.avisos, [])

    def test_amb_maj_premuda_nomes_es_trien_les_copies(self):
        self.app.processEvents()
        QTest.keyPress(self.f, Qt.Key.Key_Shift, Qt.KeyboardModifier.ShiftModifier)
        self.addCleanup(QTest.keyRelease, self.f, Qt.Key.Key_Shift)
        self.assertEqual(QApplication.keyboardModifiers(), Qt.KeyboardModifier.ShiftModifier)
        self.deixa([self.fora / "Nou.pdf", self.fora / "dades.zip"], self.fill(self.grup_recerca(), "Fonts"))
        self.assertEqual({i.text(0) for i in self.f.arbre.selectedItems()}, {"Nou.pdf", "dades.zip"})

    def test_el_filtre_de_formats(self):
        noms = lambda: [self.grup_recerca().child(i).text(0)  # noqa: E731
                        for i in range(self.grup_recerca().childCount())]
        self.deixa([self.fora / "Nou.pdf"], self.grup_recerca())  # un format conegut no l'obre
        self.assertFalse(self.f.prefs.tots_els_fitxers)
        self.assertNotIn("dades.xyz", noms())
        self.deixa([self.fora / "dades.zip"], self.grup_recerca())
        self.assertTrue(self.f.a_tots_els_fitxers.isChecked())
        self.assertIn("dades.zip", noms())
        self.assertIn("dades.xyz", noms())  # tots, també els que ja hi eren
        self.assertNotIn(".obsidian", noms())
        self.f.a_tots_els_fitxers.trigger()  # i es pot tornar a tancar
        self.assertFalse(self.f.prefs.tots_els_fitxers)
        self.assertNotIn("dades.zip", noms())
        self.assertTrue((self.vault / "dades.zip").is_file())

    def test_un_fitxer_que_comenca_per_punt(self):
        """Es copia, però continua amagat i no obre el filtre; es diu a la barra d'estat."""
        (self.fora / ".amagat.json").write_bytes(b"x")
        self.deixa([self.fora / ".amagat.json"], self.fill(self.grup_recerca(), "Fonts"))
        self.assertTrue((self.vault / "Fonts/.amagat.json").is_file())
        self.assertFalse(self.f.prefs.tots_els_fitxers)
        self.assertIn(".amagat.json", self.f.statusBar().currentMessage())

    def test_obrir_un_format_desconegut(self):
        from noto.nucli import vault as vlt
        mostrats = []
        self.f.mostra_al_gestor = lambda cami: mostrats.append(cami) or True
        for nom in ("dades.zip", "Programa.exe"):
            self.f._obre_del_vault(vlt.Entrada(self.vault / nom, vlt.ALTRE), activat=True)
        self.assertEqual(self.oberts, [self.vault / "dades.zip"])
        self.assertEqual(mostrats, [self.vault / "Programa.exe"])  # no s'executa

    def test_sobre_un_fitxer_i_a_l_arrel(self):
        self.assertTrue(self.deixa([self.fora / "Nou.pdf"], self.f._item_del_vault(self.vault / "Fonts/Llibre.md"))[0])
        self.assertTrue((self.vault / "Fonts/Nou.pdf").is_file())
        self.assertTrue(self.deixa([self.fora / "Nou.pdf"], self.grup_recerca())[0])
        self.assertTrue((self.vault / "Nou.pdf").is_file())

    def test_on_no_es_pot(self):
        abans = sorted(self.vault.rglob("*"))
        manuscrit = self.f.arbre.manuscrit()
        self.assertFalse(self.deixa([self.fora / "Nou.pdf"], manuscrit)[0])
        self.assertFalse(self.deixa([self.fora / "Nou.pdf"], manuscrit.child(0))[0])
        # Un programa que només deixa moure: no s'accepta.
        self.assertFalse(self.deixa([self.fora / "Nou.pdf"], self.grup_recerca(), Qt.DropAction.MoveAction)[0])
        # El que ja és al vault no es duplica.
        self.deixa([self.vault / "Idea.md"], self.fill(self.grup_recerca(), "Fonts"))
        self.assertIn("Idea.md", self.f.statusBar().currentMessage())
        self.assertEqual(sorted(self.vault.rglob("*")), abans)

    def test_del_nautilus_al_flatpak(self):
        """Qt hi dona la clau del portal com si fos l'adreça (vist amb el Nautilus i la 6.12)."""
        from PySide6.QtCore import QMimeData, QUrl
        from noto.ui import fitxers_de_fora as ff
        nou = self.fora / "Nou.pdf"

        def mime(text):
            m = QMimeData()
            m.setUrls([QUrl("18176994654712803954")])
            m.setData(ff.MIME_PORTAL, b"18176994654712803954\0")
            m.setData("text/plain", text.encode())
            return m
        claus = []
        self.assertEqual(ff.camins(mime(""), lambda c: claus.append(c) or [str(nou)]), [nou])
        self.assertEqual(claus, ["18176994654712803954"])  # sense el caràcter nul
        # Sense portal: els camins del text, si existeixen tots.
        self.assertEqual(ff.camins(mime(f"{nou}\n{self.fora}"), lambda c: []), [nou, self.fora])
        self.assertEqual(ff.camins(mime(f"{nou}\n/no/hi/es"), lambda c: []), [])
        self.assertEqual(ff.camins(mime("Nou.pdf"), lambda c: []), [])
        # El portal en dona un que no es pot obrir: el del text o, sense, aquest, perquè es digui.
        self.assertEqual(ff.camins(mime(str(nou)), lambda c: ["/no/hi/es"]), [nou])
        self.assertEqual(ff.camins(mime(""), lambda c: ["/no/hi/es"]), [Path("/no/hi/es")])
        # Sencer, a l'arbre.
        original, ff._del_portal = ff._del_portal, lambda clau: [str(nou)]
        self.addCleanup(setattr, ff, "_del_portal", original)
        self.assertTrue(self.deixa([], self.grup_recerca(), mime=mime(""))[0])
        self.assertTrue((self.vault / "Nou.pdf").is_file())
        ff._del_portal = lambda clau: []
        self.deixa([], self.grup_recerca(), mime=mime(""))
        self.assertEqual(len(self.avisos), 1)  # no es calla

    def test_a_la_vora_es_desplaca(self):
        from PySide6.QtCore import QMimeData, QPoint, QUrl
        from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDragMoveEvent
        arbre = self.f.arbre
        self.app.processEvents()
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.fora / "Nou.pdf"))])
        alt = arbre.viewport().height()
        args = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(arbre.viewport(), QDragEnterEvent(QPoint(20, alt // 2), *args))
        for y, pas in ((alt - 2, 1), (alt // 2, 0), (1, -1)):
            QApplication.sendEvent(arbre.viewport(), QDragMoveEvent(QPoint(20, y), *args))
            self.assertEqual(arbre._pas_desplaca, pas)
            self.assertEqual(arbre._t_desplaca.isActive(), pas != 0)
        QApplication.sendEvent(arbre.viewport(), QDragLeaveEvent())
        self.assertFalse(arbre._t_desplaca.isActive())

    def test_el_que_falla_es_diu(self):
        self.deixa([self.fora / "cap.pdf", self.fora / "Nou.pdf"], self.grup_recerca())
        self.assertTrue((self.vault / "Nou.pdf").is_file())
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("cap.pdf", self.avisos[0])


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class CanviarElNomAlVault(BaseVault):
    """Canviar el nom d'un fitxer o d'una carpeta del vault, amb els enllaços (`01 - Format.md`, §19)."""

    def setUp(self):
        super().setUp()
        self.avisos = []
        self.f.avisa_no_es_pot_moure = self.avisos.append
        self.preguntes = []
        self.respon(True)
        self.noms = []
        self.nom("Obra")
        self.tria()

    def respon(self, resposta):
        self.f.pregunta_canvia_nom_amb_enllacos = lambda relatiu, nom, afectats: self.preguntes.append(
            (relatiu, nom, [(e.text, e.nou) for e in afectats])) or resposta

    def nom(self, nom):
        self.f.demana_nom_vault = lambda relatiu, actual: self.noms.append((relatiu, actual)) or nom

    def item(self, relatiu):
        item = self.f._item_del_vault(self.vault / relatiu)
        self.assertIsNotNone(item, relatiu)
        return item

    def accio_del_menu(self, relatiu):
        self.f.arbre.setCurrentItem(self.item(relatiu))
        menu = self.f.menu_arbre()
        return next(a for a in menu.actions() if a.text().startswith("Canvia el &nom…"))

    def test_des_del_menu_amb_els_enllacos(self):
        fitxa = self.vault / "Fonts/Fitxa.md"
        fitxa.write_bytes("Vegeu [[Llibre#Cap|el llibre]]\r\ni [l](Llibre.md).\r\n".encode())
        accio = self.accio_del_menu("Fonts/Llibre.md")
        self.assertIn("F2", accio.text())  # la drecera de canvia_titol
        accio.trigger()
        self.assertEqual(self.noms, [("Fonts/Llibre.md", "Llibre")])  # sense l'extensió
        self.assertEqual(self.preguntes, [("Fonts/Llibre.md", "Obra.md", [
            ("[[Llibre#Cap|el llibre]]", "[[Obra#Cap|el llibre]]"), ("[l](Llibre.md)", "[l](Obra.md)")])])
        self.assertFalse((self.vault / "Fonts/Llibre.md").exists())
        self.assertTrue((self.vault / "Fonts/Obra.md").is_file())
        self.assertEqual(fitxa.read_bytes().decode(), "Vegeu [[Obra#Cap|el llibre]]\r\ni [l](Obra.md).\r\n")
        from noto.ui.arbre import ROL_VAULT
        self.assertEqual(self.fill(self.item("Fonts"), "Obra").data(0, ROL_VAULT).cami, self.vault / "Fonts/Obra.md")
        missatge = self.f.statusBar().currentMessage()
        self.assertIn("Fonts/Llibre.md ara es diu Obra.md.", missatge)
        self.assertIn("S'han actualitzat 2 enllaços de 1 nota.", missatge)
        self.assertTrue(any((self.vault / ".versions").rglob("Fitxa.*.md")))  # abans de tocar-la (P4)

    def test_sense_actualitzar_els_enllacos_o_fent_s_hi_enrere(self):
        idea = self.vault / "Idea.md"
        idea.write_text("[[Llibre]]", encoding="utf-8", newline="\n")
        self.respon(None)
        self.accio_del_menu("Fonts/Llibre.md").trigger()
        self.assertTrue((self.vault / "Fonts/Llibre.md").is_file())  # no s'hi ha fet res
        self.respon(False)
        self.accio_del_menu("Fonts/Llibre.md").trigger()
        self.assertTrue((self.vault / "Fonts/Obra.md").is_file())
        self.assertEqual(idea.read_text(encoding="utf-8"), "[[Llibre]]")
        self.assertIn("no s'han actualitzat", self.f.statusBar().currentMessage())

    def test_f2_a_la_nota_oberta(self):
        llibre = self.vault / "Fonts/Llibre.md"
        llibre.write_text("Vegeu [foto](sub/foto.png) i [[Llibre#Cap]].", encoding="utf-8", newline="\n")
        nota = self.f.nota_del_vault(llibre)
        self.assertTrue(self.f.obre_element(nota))
        self.escriu_al_final(" Sense desar.")
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))
        self.assertTrue(self.f.canvia_titol())  # F2 amb la selecció al vault
        nou = self.vault / "Fonts/Obra.md"
        self.assertIs(self.f.element, nota)
        self.assertEqual(nota.cami, nou)
        self.assertEqual(self.f.editor.text_cru(), "Vegeu [foto](sub/foto.png) i [[Obra#Cap]]. Sense desar.")
        self.assertEqual(nou.read_text(encoding="utf-8"), self.f.editor.text_cru())
        self.assertFalse(self.f.editor.document().isModified())
        self.assertIn(str(nou), self.f._vigilant.files())
        self.assertEqual(self.f.posicions.darrer(self.vault), "Fonts/Obra.md")
        self.assertIs(self.f.arbre.currentItem(), self.item("Fonts/Obra.md"))
        self.f.editor.undo()  # un sol pas de desfer
        self.assertEqual(self.f.editor.text_cru(), "Vegeu [foto](sub/foto.png) i [[Llibre#Cap]]. Sense desar.")

    def test_una_carpeta_i_un_adjunt(self):
        fitxa = self.vault / "Idea.md"
        fitxa.write_text("![[Fonts/sub/foto.png]] [[Fonts/Llibre]]", encoding="utf-8", newline="\n")
        from PySide6.QtGui import QImage
        imatge = QImage(4, 4, QImage.Format.Format_RGB32)
        imatge.fill(0)
        self.assertTrue(imatge.save(str(self.vault / "Fonts/sub/foto.png"), "PNG"))
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/sub/foto.png"))
        self.item("Fonts/sub").setExpanded(True)
        self.nom("Bibliografia")
        # A Windows, una carpeta vigilada (la de la foto, al panell) no deixa moure les que la
        # contenen: mentre es mou, no s'hi ha de vigilar res.
        from noto.nucli import vault as vlt
        mou, vigilats = vlt.mou, []
        def mou_i_mira(*a):
            vigilats.extend(c for w in (self.f._vigilant, self.f.consulta._vigilant)
                            for c in w.files() + w.directories())
            return mou(*a)
        self.assertIn(str(self.vault / "Fonts/sub"), self.f.consulta._vigilant.directories())
        vlt.mou = mou_i_mira
        try:
            self.accio_del_menu("Fonts").trigger()
        finally:
            vlt.mou = mou
        self.assertFalse([c for c in vigilats if Path(c).is_relative_to(self.vault / "Fonts")], vigilats)
        self.assertIn(str(self.vault / "Bibliografia/sub"), self.f.consulta._vigilant.directories())
        self.assertEqual(self.noms[-1], ("Fonts", "Fonts"))
        self.assertTrue((self.vault / "Bibliografia/sub/foto.png").is_file())
        self.assertEqual(fitxa.read_text(encoding="utf-8"), "![[foto.png]] [[Llibre]]")
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Bibliografia/sub/foto.png")
        self.assertTrue(self.item("Bibliografia/sub").isExpanded())  # el que era desplegat, ho continua sent
        self.nom("retrat.png")  # amb l'extensió: no es repeteix
        self.accio_del_menu("Bibliografia/sub/foto.png").trigger()
        self.assertEqual(self.noms[-1], ("Bibliografia/sub/foto.png", "foto"))
        self.assertTrue((self.vault / "Bibliografia/sub/retrat.png").is_file())
        self.assertEqual(fitxa.read_text(encoding="utf-8"), "![[retrat.png]] [[Llibre]]")

    def test_el_que_no_es_pot(self):
        (self.vault / "Fonts/Obra.md").write_text("altra", encoding="utf-8", newline="\n")
        self.nom("OBRA")
        self.accio_del_menu("Fonts/Llibre.md").trigger()
        self.assertEqual(len(self.avisos), 1)
        self.assertIn("Obra.md", self.avisos[-1])
        for nom in ("a/b", ".amagat", "què?", "a#b"):
            self.nom(nom)
            self.accio_del_menu("Fonts/Llibre.md").trigger()
            self.assertIn("no pot ser el nom", self.avisos[-1])
        self.nom(None)  # s'hi fa enrere
        self.accio_del_menu("Fonts/Llibre.md").trigger()
        self.nom("Llibre")  # el mateix: no fa res ni avisa
        self.accio_del_menu("Fonts/Llibre.md").trigger()
        self.assertEqual(len(self.avisos), 5)
        self.assertTrue((self.vault / "Fonts/Llibre.md").is_file())
        self.assertEqual(self.preguntes, [])
        # El grup Recerca (l'arrel) no en té.
        self.f.arbre.setCurrentItem(self.grup_recerca())
        self.assertFalse(any(a.text().startswith("Canvia el &nom") for a in self.f.menu_arbre().actions()))


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class RecercaEnTornarAObrir(BaseVault):
    """Com es va deixar la recerca: la nota que s'escrivia i el que hi havia al panell."""

    def setUp(self):
        super().setUp()
        self.tria()
        self.llarga = self.vault / "Fonts/Llarga.md"
        self.llarga.write_text("# Llarga\n\n" + "\n\n".join(f"Paràgraf {i} de la nota." for i in range(300)) + "\n",
                               encoding="utf-8", newline="\n")
        self.f.show()

    def reobre(self):
        self.f.close()
        g = FinestraPrincipal(obre_darrer=False)
        self.addCleanup(g.close)
        g.obre_fora = lambda cami: self.oberts.append(cami) or True
        g.show()
        self.assertTrue(g.obre_projecte(self.projecte))
        QTest.qWait(20)
        return g

    def test_la_nota_on_s_escrivia(self):
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.llarga)))
        cursor = self.f.editor.textCursor()
        cursor.setPosition(3000)
        self.f.editor.setTextCursor(cursor)
        g = self.reobre()
        self.assertEqual(g.element.cami, self.llarga)
        self.assertEqual(g.editor.textCursor().position(), 3000)
        self.assertTrue(g.obre_element(g.projecte.capitols[1]))  # torna a escriure al projecte
        self.f = g
        h = self.reobre()
        self.assertEqual(h.element.relatiu, g.projecte.capitols[1].relatiu)

    def test_la_nota_del_panell_i_on_es_llegia(self):
        self.assertTrue(self.f.consulta_element(self.f.nota_del_vault(self.llarga)))
        QTest.qWait(20)
        editor = self.f.consulta.editor
        editor.verticalScrollBar().setValue(editor.verticalScrollBar().maximum() // 2)
        bloc = editor.cursorForPosition(QPoint(0, 0)).blockNumber()
        self.assertGreater(bloc, 10)
        g = self.reobre()
        self.assertEqual(g.consulta.element.cami, self.llarga)
        self.assertTrue(g.consulta.isVisible())
        self.assertEqual(g.consulta.editor.cursorForPosition(QPoint(0, 0)).blockNumber(), bloc)
        self.assertEqual(self.oberts, [])


def escriu_pdf(cami, pagines, amplada=300, alcada=400):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument.new()
    for _i in range(pagines):
        pdf.new_page(amplada, alcada)
    pdf.save(str(cami))
    pdf.close()


def escriu_pdf_amb_etiquetes(cami, pagines, etiquetes):
    """Un PDF fet a mà amb numeració impresa (/PageLabels): `etiquetes` és el que va dins de
    /Nums, p. ex. «0 << /S /r >> 2 << /S /D /St 47 >>» (i, ii, 47, 48…)."""
    objectes = [f"<< /Type /Catalog /Pages 2 0 R /PageLabels << /Nums [{etiquetes}] >> >>",
                "<< /Type /Pages /Kids [{}] /Count {} >>".format(
                    " ".join(f"{3 + i} 0 R" for i in range(pagines)), pagines)]
    objectes += ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] >>"] * pagines
    dades, posicions = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objectes, 1):
        posicions.append(len(dades))
        dades += f"{i} 0 obj\n{o}\nendobj\n".encode("ascii")
    xref = len(dades)
    dades += f"xref\n0 {len(objectes) + 1}\n0000000000 65535 f \n".encode("ascii")
    for pos in posicions:
        dades += f"{pos:010d} 00000 n \n".encode("ascii")
    dades += f"trailer\n<< /Size {len(objectes) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    Path(cami).write_bytes(bytes(dades))


def escriu_pdf_amb_text(cami, linies_per_pagina, amplada=300, alcada=400, anotacions=()):
    """Un PDF fet a mà amb text (Helvetica, cos 12, interlineat 14, començant a (40, 360)):
    una llista de línies per pàgina. `anotacions`: les de la primera pàgina (diccionaris PDF)."""
    n = len(linies_per_pagina)
    objectes = ["<< /Type /Catalog /Pages 2 0 R >>",
                "<< /Type /Pages /Kids [{}] /Count {} >>".format(" ".join(f"{4 + 2 * i} 0 R" for i in range(n)), n),
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, linies in enumerate(linies_per_pagina):
        cos = "BT /F1 12 Tf 14 TL 40 360 Td " + " ".join(f"({l}) Tj T*" for l in linies) + " ET"
        annots = f"/Annots [{' '.join(anotacions)}] " if anotacions and i == 0 else ""
        objectes.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {amplada} {alcada}] {annots}"
                        f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>")
        objectes.append(f"<< /Length {len(cos)} >>\nstream\n{cos}\nendstream")
    dades, posicions = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objectes, 1):
        posicions.append(len(dades))
        dades += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(dades)
    dades += f"xref\n0 {len(objectes) + 1}\n0000000000 65535 f \n".encode("ascii")
    for pos in posicions:
        dades += f"{pos:010d} 00000 n \n".encode("ascii")
    dades += f"trailer\n<< /Size {len(objectes) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    Path(cami).write_bytes(bytes(dades))


def pdf_disponible():
    try:
        import pypdfium2  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class VisorAlPanell(BaseFinestra):
    """Els PDF i les imatges del vault, al panell de consulta (`01 - Format.md`, §19)."""

    def setUp(self):
        super().setUp()
        from PySide6.QtGui import QColor, QImage
        self.vault = self.tmp / "vault"
        (self.vault / "Fonts").mkdir(parents=True)
        (self.vault / "Fonts/Malmes.pdf").write_bytes(b"x")
        imatge = QImage(40, 20, QImage.Format.Format_RGB32)
        imatge.fill(QColor(200, 10, 10))
        imatge.save(str(self.vault / "Fonts/foto.png"))
        (self.vault / "Fonts/Llibre.md").write_text(
            "# Llibre\n\n[[Real.pdf]] i ![[foto.png]]\n", encoding="utf-8", newline="\n")
        if pdf_disponible():
            escriu_pdf(self.vault / "Fonts/Real.pdf", 3)
        self.oberts = []
        self.f.obre_fora = lambda cami: self.oberts.append(cami) or True
        self.f.demana_vault = lambda: self.vault
        self.assertTrue(self.f.tria_vault())
        self.f.show()

    def entrada(self, relatiu):
        from noto.nucli import vault as vlt
        cami = self.vault / relatiu
        return vlt.Entrada(cami, vlt.tipus_de(cami))

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_pdf_al_panell(self):
        element = self.f.element
        self.assertTrue(self.f._obre_del_vault(self.entrada("Fonts/Real.pdf"), activat=True))
        self.assertEqual(self.oberts, [])
        self.assertIs(self.f.element, element)  # l'editor no canvia
        c = self.f.consulta
        self.assertTrue(c.isVisible() and c.es_fitxer())
        self.assertIs(c.pila.currentWidget(), c.visor)
        self.assertEqual(c.visor.font.n, 3)
        self.assertEqual(c.titol.text(), "Real.pdf")
        self.assertEqual(c.titol.toolTip(), "Fonts/Real.pdf")
        QTest.qWait(20)
        self.assertIn(0, c.visor.pagines_pintades())
        self.assertTrue(c.b_fora.isVisible())
        c.b_fora.click()  # i, si es vol, fora
        self.assertEqual(self.oberts, [self.vault / "Fonts/Real.pdf"])
        self.f.consulta_element(element)  # un capítol hi torna a posar l'editor
        self.assertIs(c.pila.currentWidget(), c.editor)
        self.assertFalse(c.b_fora.isVisible())
        self.assertIsNone(c.visor.font)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_idea_d_un_pdf_porta_la_pagina(self):
        proposades = []
        self.f.demana_idea = lambda idea: proposades.append(idea)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        QTest.qWait(20)
        self.f.consulta.visor.ves_a_pagina(1)
        self.f.consulta.dona_focus()
        self.f.nova_idea()
        self.assertEqual((proposades[0].font, proposades[0].cita), ("[[Real.pdf#page=2|Real, p. 2]]", ""))

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_cada_pdf_recorda_la_pagina_i_el_zoom(self):
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 12)
        llarg, real = self.vault / "Fonts/Llarg.pdf", self.vault / "Fonts/Real.pdf"
        v = self.f.consulta.visor
        self.assertTrue(self.f.consulta_fitxer(llarg))
        QTest.qWait(20)
        v.posa_zoom(1.5)
        QTest.qWait(20)
        v.ves_a_pagina(6)
        self.assertEqual(v.pagina_actual(), 6)
        self.assertTrue(self.f.consulta_fitxer(real))  # un altre: comença pel principi
        QTest.qWait(20)
        self.assertEqual((v.pagina_actual(), v.zoom), (0, None))
        self.assertTrue(self.f.consulta_fitxer(llarg))  # i el primer, on era
        QTest.qWait(20)
        self.assertEqual((v.pagina_actual(), v.zoom), (6, 1.5))
        # En tornar a obrir el projecte, el panell hi és amb el PDF a la mateixa pàgina.
        self.f.close()
        g = FinestraPrincipal(obre_darrer=False)
        try:
            g.show()
            self.assertTrue(g.obre_projecte(self.projecte))
            QTest.qWait(50)
            c = g.consulta
            self.assertTrue(c.isVisible() and c.es_fitxer())
            self.assertEqual(c.element.cami, llarg)
            self.assertEqual((c.visor.pagina_actual(), c.visor.zoom), (6, 1.5))
        finally:
            g.close()
        self.assertEqual(self.oberts, [])

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_enllac_a_una_pagina_del_pdf(self):
        from noto.nucli.enllacos import troba
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 12)
        llarg = self.vault / "Fonts/Llarg.pdf"
        nota = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        v, c = self.f.consulta.visor, self.f.consulta

        def segueix(text):
            return self.f.segueix_enllac(troba(text)[0], origen=nota)

        self.assertTrue(segueix("[[Llarg.pdf#page=5|Llarg, p. 5]]"))  # s'obre el panell, a la pàgina
        QTest.qWait(20)
        self.assertTrue(c.isVisible() and c.es_fitxer())
        self.assertEqual(c.element.cami, llarg)
        self.assertEqual(v.posicio()[0], 4)
        font = v.font
        self.assertTrue(segueix("[[Llarg.pdf#page=9]]"))  # el mateix PDF: només canvia la pàgina
        QTest.qWait(20)
        self.assertIs(v.font, font)
        self.assertEqual(v.posicio()[0], 8)
        self.assertTrue(segueix("[[Llarg.pdf]]"))  # sense pàgina: no es mou
        QTest.qWait(20)
        self.assertEqual(v.posicio()[0], 8)
        self.assertTrue(segueix("[[Llarg.pdf#page=99]]"))  # massa enllà: la darrera
        QTest.qWait(20)
        barra = v.desplacament.verticalScrollBar()
        self.assertTrue(v.posicio()[0] == 11 or barra.value() == barra.maximum())
        # Enrere torna a les pàgines d'abans, sense tornar a llegir el PDF; Endavant hi torna.
        self.assertTrue(self.f.consulta_enrere())
        QTest.qWait(20)
        self.assertEqual(v.posicio()[0], 8)
        self.assertTrue(self.f.consulta_enrere())
        QTest.qWait(20)
        self.assertEqual(v.posicio()[0], 4)
        self.assertIs(v.font, font)
        self.assertTrue(self.f.consulta_endavant())
        QTest.qWait(20)
        self.assertEqual(v.posicio()[0], 8)
        self.assertEqual(self.oberts, [])
        # Amb el programa del sistema, el fitxer, sense la pàgina.
        self.f.prefs.visor_intern = False
        self.assertTrue(segueix("[[Real.pdf#page=2]]"))
        self.assertEqual(self.oberts, [self.vault / "Fonts/Real.pdf"])

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_darrera_pagina_amb_la_barra_encara_curta(self):
        """Si la barra encara té el màxim d'abans, no es queda curt: hi arriba quan creix."""
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 12)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llarg.pdf"))
        QTest.qWait(300)  # maquetat
        v = self.f.consulta.visor
        barra = v.desplacament.verticalScrollBar()
        maxim = barra.maximum()

        def curta():
            barra.setMaximum(maxim - 250)
            with mock.patch.object(v.contingut, "adjustSize"):
                v._pendent = (11, 0.0)
                v._aplica_pendent()
            self.assertEqual(barra.value(), maxim - 250)

        curta()
        barra.setMaximum(maxim)
        self.assertEqual(barra.value(), maxim)
        curta()
        v._remaqueta()  # les pàgines es recol·loquen abans que la barra creixi
        barra.setMaximum(maxim)
        self.assertEqual(barra.value(), maxim)
        curta()
        v.ves_a_pagina(3)  # mentrestant s'ha anat a un altre lloc: s'hi queda
        on = barra.value()
        barra.setMaximum(maxim)
        self.assertEqual(barra.value(), on)

    def obre_pdf_amb_text(self):
        escriu_pdf_amb_text(self.vault / "Fonts/Text.pdf",
                            [["Primera linia de text", "segona amb para-", "ula partida"], ["Altra pagina"]])
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Text.pdf"))
        QTest.qWait(20)
        return self.f.consulta.visor

    @staticmethod
    def punt(v, i, x, y):
        """El punt (x, y), en punts del PDF (origen a baix), sobre la pàgina `i` pintada."""
        from PySide6.QtCore import QPoint
        p = v._pagines[i]
        f = p.width() / 300
        return QPoint(round(x * f), round((400 - y) * f))

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_selecciona_i_copia_el_text_d_un_pdf(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        v = self.obre_pdf_amb_text()
        self.assertFalse(v.te_seleccio())
        pagina = v._pagines[0]
        self.assertEqual(pagina.cursor().shape(), Qt.CursorShape.IBeamCursor)
        # Arrossegant: de davant de «Primera» fins al mig de «linia» (Helvetica: «Primera », 46 punts).
        QTest.mousePress(pagina, Qt.MouseButton.LeftButton, pos=self.punt(v, 0, 39, 362))
        QTest.mouseMove(pagina, self.punt(v, 0, 100, 362))
        QTest.mouseRelease(pagina, Qt.MouseButton.LeftButton, pos=self.punt(v, 0, 100, 362))
        self.assertTrue(v.text_seleccionat().startswith("Primera l"), v.text_seleccionat())
        self.assertTrue(v._ressalt(0))
        # Ctrl+C, amb el teclat al visor (no a l'editor).
        QApplication.clipboard().clear()
        v.desplacament.setFocus()
        QTest.keyClick(v.desplacament, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(QApplication.clipboard().text(), v.text_seleccionat())
        # Doble clic: la paraula; la paraula partida a final de línia, sencera i sense guionet.
        QTest.mouseDClick(pagina, Qt.MouseButton.LeftButton, pos=self.punt(v, 0, 50, 362))
        self.assertEqual(v.text_seleccionat(), "Primera")
        v.selecciona_la_pagina()
        self.assertEqual(v.text_seleccionat(), "Primera linia de text\nsegona amb paraula partida")
        # D'una pàgina a l'altra, amb Maj+clic.
        QTest.mouseClick(pagina, Qt.MouseButton.LeftButton, pos=self.punt(v, 0, 40, 348))
        QTest.mouseClick(v._pagines[1], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                         self.punt(v, 1, 66, 362))
        self.assertEqual(v.text_seleccionat(), "segona amb paraula partida\nAltra")
        menu = v.menu()
        self.assertTrue(menu.actions()[0].isEnabled())  # Copia
        menus = submenus(menu)
        cerca = [menus[a] for a in menu.actions() if a in menus]
        self.assertEqual(len(cerca), 1)
        oberts = []
        self.f.obre_url = lambda url: oberts.append(url) or True
        cerca[0].actions()[0].trigger()
        self.assertEqual(oberts, ["https://duckduckgo.com/?q=segona%20amb%20paraula%20partida%20Altra"])
        # Un clic sense arrossegar no selecciona res.
        QTest.mouseClick(pagina, Qt.MouseButton.LeftButton, pos=self.punt(v, 0, 60, 362))
        self.assertFalse(v.te_seleccio())
        self.assertFalse(v.menu().actions()[0].isEnabled())
        menu = v.menu()
        self.assertFalse([a for a in menu.actions() if a in submenus(menu)])  # sense selecció, no es cerca
        self.assertFalse(v._ressalt(0))

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_obre_un_enllac_de_fora_d_un_pdf(self):
        from PySide6.QtWidgets import QApplication
        escriu_pdf_amb_text(self.vault / "Fonts/Enllacos.pdf", [["Vegeu https://exemple.cat/a", "i res mes"]],
                            anotacions=["<< /Type /Annot /Subtype /Link /Rect [40 280 120 300] /Border [0 0 0] "
                                        "/A << /S /URI /URI (https://anotacio.example/) >> >>",
                                        "<< /Type /Annot /Subtype /Link /Rect [40 250 120 270] /Border [0 0 0] "
                                        "/Dest [3 0 R /Fit] >>"])
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Enllacos.pdf"))
        QTest.qWait(20)
        v, oberts = self.f.consulta.visor, []
        self.f.obre_url = lambda url: oberts.append(url) or True
        url = lambda x, y: v.url_a(v._pagines[0], self.punt(v, 0, x, y))  # noqa: E731
        self.assertEqual(url(150, 363), "https://exemple.cat/a")  # l'adreça escrita al text
        self.assertEqual(url(60, 290), "https://anotacio.example/")  # una anotació
        self.assertIsNone(url(60, 260))  # un enllaç a una pàgina: no és de fora
        self.assertIsNone(url(60, 363))  # «Vegeu»
        self.assertIsNone(url(200, 100))
        menu = v.menu(url=url(60, 290))
        textos = [a.text() for a in menu.actions()]
        self.assertEqual(textos[:2], ["&Obre l'enllaç al navegador", "Copia l'&adreça de l'enllaç"])
        menu.actions()[1].trigger()
        self.assertEqual(QApplication.clipboard().text(), "https://anotacio.example/")
        menu.actions()[0].trigger()
        self.assertEqual(oberts, ["https://anotacio.example/"])
        self.assertNotIn("&Obre l'enllaç al navegador", [a.text() for a in v.menu().actions()])

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_cerca_al_pdf(self):
        from noto.ui.visor import text_per_cercar
        self.assertEqual(text_per_cercar("una\r\nlinia para\ufffeula\x02\r\nfi"), (
            "una linia paraulafi", [0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 22, 23]))
        v = self.obre_pdf_amb_text()
        # Ajustades a un panell estret, les dues pàgines hi caben i no cal moure's.
        v.posa_zoom(3.0)
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        v.desplacament.setFocus()
        self.f.accions["cerca"].trigger()  # Ctrl+F amb el teclat al visor
        self.assertTrue(v.barra_cerca.isVisible() and v.c_cerca.hasFocus())
        QTest.keyClicks(v.c_cerca, "PARAULA")  # la partida a final de línia, sencera
        v.refes_cerca(salta=True)
        self.assertEqual(len(v._trobats), 1)
        self.assertEqual(v.text_seleccionat(), "paraula")
        v.c_cerca.setText("a")
        v.refes_cerca(salta=True)
        n = len(v._trobats)
        self.assertGreater(n, 3)
        self.assertEqual(v._trobat, 0)
        QTest.keyClick(v.c_cerca, Qt.Key.Key_Return)
        self.assertEqual(v._trobat, 1)
        QTest.keyClick(v.c_cerca, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClick(v.c_cerca, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(v._trobat, n - 1)  # torna a començar pel final
        self.assertEqual(v._trobats[-1][0], 1)  # «Altra pagina», a la segona
        self.assertEqual(v.pagina_actual(), 1)
        v.c_cerca.setText("Altra")
        v.refes_cerca(salta=False)
        v.x_majuscules.setChecked(True)
        self.assertEqual(len(v._trobats), 1)
        QTest.keyClick(v.c_cerca, Qt.Key.Key_Escape)
        self.assertTrue(v.barra_cerca.isHidden())
        self.assertTrue(v.desplacament.hasFocus())
        # Una imatge no té text: no hi ha cerca.
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        self.assertFalse(v.mostra_cerca())

    def test_idea_d_una_nota_del_vault(self):
        proposades = []
        self.f.demana_idea = lambda idea: proposades.append(idea)
        for nom in ("Delft", "Anna Puig"):  # la segona es diu com una fitxa del projecte
            (self.vault / f"Fonts/{nom}.md").write_text("Abans\n\n## El port\n\nHi ha barques\n",
                                                        encoding="utf-8", newline="\n")
        for nom, font in (("Delft", "[[Delft#El port]]"), ("Anna Puig", "[[Fonts/Anna Puig#El port]]")):
            cami = self.vault / f"Fonts/{nom}.md"
            self.f.obre_element(self.f.nota_del_vault(cami))
            cursor = self.f.editor.textCursor()
            cursor.setPosition(self.f.editor.toPlainText().index("barques"))
            self.f.editor.setTextCursor(cursor)
            self.f.nova_idea(consulta=False)  # una nota es llegeix: la font hi és sense selecció
            self.assertEqual(proposades[-1].font, font)
            self.assertEqual(self.f._destinacio(font[2:].partition("#")[0], None), cami)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_idea_amb_el_text_d_un_pdf(self):
        proposades = []
        self.f.demana_idea = lambda idea: proposades.append(idea)
        v = self.obre_pdf_amb_text()
        self.f.editor.setFocus()  # el botó dret sap d'on ve, no el focus
        entrada = lambda nom: next(a for a in v.menu().actions() if a.text() == nom)  # noqa: E731
        entrada("Crea una &idea…").trigger()
        self.assertEqual((proposades[0].font, proposades[0].cita), ("[[Text.pdf#page=1|Text, p. 1]]", ""))
        v.selecciona_la_pagina()
        QTest.mouseClick(v._pagines[1], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                         self.punt(v, 1, 66, 362))
        entrada("Crea una &idea amb aquest text…").trigger()
        # Les línies, ajuntades; les pàgines, les de la selecció.
        self.assertEqual((proposades[1].font, proposades[1].cita),
                         ("[[Text.pdf#page=1&text=Primera linia de text,amb paraula partida Altra|Text, p. 1-2]]",
                          "Primera linia de text segona amb paraula partida Altra"))
        # De la fitxa, la font torna al lloc exacte, amb el text marcat.
        self.f.demana_idea = lambda idea: idea
        fitxa = self.f.nova_idea(consulta=True)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        self.f.obre_element(fitxa)
        cursor = self.f.editor.textCursor()
        cursor.setPosition(self.f.editor.toPlainText().index("[[Text.pdf") + 5)
        self.f.editor.setTextCursor(cursor)
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Fonts/Text.pdf")
        self.assertEqual(v.text_seleccionat(), "Primera linia de text\nsegona amb paraula partida\nAltra")
        self.assertTrue(self.f.tanca_projecte())
        self.assertFalse([a for a in v.menu().actions() if "&idea" in a.text()])

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_cita_a_la_nota(self):
        v = self.obre_pdf_amb_text()
        # Sense una nota del vault a l'editor, no es cita.
        v.selecciona_la_pagina()
        self.assertFalse(self.f.cita_a_la_nota())
        nota = self.vault / "Fonts/Llibre.md"
        self.f.obre_element(self.f.nota_del_vault(nota))
        cursor = self.f.editor.textCursor()
        cursor.setPosition(3)  # dins del títol: la cita va després
        self.f.editor.setTextCursor(cursor)
        # La primera pàgina i el principi de la segona, amb Maj+clic.
        QTest.mouseClick(v._pagines[1], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                         self.punt(v, 1, 66, 362))
        self.assertIn(self.f.consulta.visor.accio_cita, v.menu().actions())
        self.assertTrue(self.f.cita_a_la_nota())
        self.assertEqual(self.f.editor.text_cru(),
                         "# Llibre\n\n> Primera linia de text segona amb paraula partida Altra\n>\n"
                         "> — [[Text.pdf#page=1&text=Primera linia de text,amb paraula partida Altra|Text, p. 1-2]]"
                         "\n\n[[Real.pdf]] i ![[foto.png]]\n")
        self.f.editor.undo()  # un sol pas
        self.assertEqual(self.f.editor.text_cru(), "# Llibre\n\n[[Real.pdf]] i ![[foto.png]]\n")
        v.selecciona(None, None)
        self.assertNotIn(self.f.consulta.visor.accio_cita, v.menu().actions())
        self.assertFalse(self.f.cita_a_la_nota())

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_enllaca_aqui_a_la_nota(self):
        from noto.nucli.enllacos import troba
        escriu_pdf_amb_text(self.vault / "Fonts/Text.pdf",
                            [["Primera linia de text", "segona amb para-", "ula partida", "Primera linia de text",
                              "final"], ["Altra pagina"]])
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Text.pdf"))
        QTest.qWait(20)
        v = self.f.consulta.visor
        # Sense una nota del vault a l'editor, no s'enllaça.
        self.assertIn(v.accio_enllac, v.menu(lloc=(0, self.punt(v, 0, 60, 350))).actions())
        self.assertFalse(self.f.enllaca_a_la_nota())
        nota = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.f.obre_element(nota)
        cursor = self.f.editor.textCursor()
        cursor.setPosition(8)  # darrere de «# Llibre»
        self.f.editor.setTextCursor(cursor)
        # El botó dret a la segona línia: la línia (pdfium hi ajunta la de la paraula partida), al cursor.
        self.assertIn(v.accio_enllac, v.menu(lloc=(0, self.punt(v, 0, 60, 350))).actions())
        self.assertTrue(self.f.enllaca_a_la_nota())
        self.assertEqual(self.f.editor.text_cru(),
                         "# Llibre [[Text.pdf#page=1&text=segona amb paraula partida|Text, p. 1]]\n\n"
                         "[[Real.pdf]] i ![[foto.png]]\n")
        self.f.editor.undo()  # un sol pas
        self.assertEqual(self.f.editor.text_cru(), "# Llibre\n\n[[Real.pdf]] i ![[foto.png]]\n")
        # Una línia que es repeteix més amunt: les paraules que calen perquè hi porti; i amb text
        # seleccionat a l'editor, aquest és el que es veu.
        cursor.setPosition(2)
        cursor.setPosition(8, cursor.MoveMode.KeepAnchor)
        self.f.editor.setTextCursor(cursor)
        v.menu(lloc=(0, self.punt(v, 0, 60, 322)))
        self.assertTrue(self.f.enllaca_a_la_nota())
        self.assertEqual(self.f.editor.text_cru().splitlines()[0],
                         "# [[Text.pdf#page=1&text=Primera linia de text final|Llibre]]")
        # Seguir-lo selecciona la quarta línia, no la primera.
        self.assertTrue(self.f.segueix_enllac(troba(self.f.editor.text_cru())[0], origen=nota))
        QTest.qWait(20)
        self.assertEqual(" ".join(v.text_seleccionat().split()), "Primera linia de text final")
        self.assertGreater(v._trams()[0][1], 20)
        # Amb text seleccionat al PDF, el botó dret no ho ofereix (hi ha *Cita a la nota*).
        self.assertTrue(v.te_seleccio())
        self.assertNotIn(v.accio_enllac, v.menu(lloc=(0, self.punt(v, 0, 60, 350))).actions())
        # Des del menú Edita, sense botó dret ni selecció: la pàgina que es veu, sense àncora.
        v.selecciona(None, None)
        self.f.editor.selectAll()
        self.f.editor.textCursor().removeSelectedText()
        self.assertTrue(self.f.enllaca_a_la_nota())
        self.assertEqual(self.f.editor.text_cru(), "[[Text.pdf#page=1|Text, p. 1]]")

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_enllac_amb_ancora_al_text_del_pdf(self):
        from noto.nucli.enllacos import troba
        escriu_pdf_amb_text(self.vault / "Fonts/Text.pdf",
                            [["Primera linia de text", "segona amb para-", "ula partida"], ["Altra pagina"],
                             ["Tercera"]])
        nota = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        v = self.f.consulta.visor
        missatges = []
        self.f.statusBar().messageChanged.connect(missatges.append)

        def segueix(text):
            ok = self.f.segueix_enllac(troba(text)[0], origen=nota)
            QTest.qWait(20)
            return ok

        # El principi i el final, d'una pàgina a l'altra i amb la paraula partida: seleccionat.
        self.assertTrue(segueix("[[Text.pdf#page=1&text=linia de,paraula partida Altra|Text, p. 1-2]]"))
        self.assertEqual(" ".join(v.text_seleccionat().split()), "linia de text segona amb paraula partida Altra")
        self.assertEqual(v.pagines_seleccionades(), (0, 1))
        # Només el principi, sense distingir majúscules ni accents.
        self.assertTrue(segueix("[[Text.pdf#page=1&text=SEGONA àmb]]"))
        self.assertEqual(v.text_seleccionat(), "segona amb")
        # A la pàgina del costat (l'enllaç diu la 3, i és a la 2).
        self.assertTrue(segueix("[[Text.pdf#page=3&text=Altra]]"))
        self.assertEqual((v.text_seleccionat(), v.pagines_seleccionades()), ("Altra", (1, 1)))
        # El final no hi és: només el principi.
        self.assertTrue(segueix("[[Text.pdf#page=2&text=Altra,no hi és]]"))
        self.assertEqual(v.text_seleccionat(), "Altra")
        # El principi no hi és: la pàgina, i la barra d'estat ho diu.
        v.selecciona(None, None)
        self.assertTrue(segueix("[[Text.pdf#page=3&text=no hi és]]"))
        self.assertFalse(v.te_seleccio())
        barra = v.desplacament.verticalScrollBar()  # la darrera: a dalt, o tan avall com es pugui
        self.assertTrue(v.posicio()[0] == 2 or barra.value() == barra.maximum())
        self.assertIn("no és a la pàgina 3", missatges[-1])

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_retalla_una_zona_a_la_nota(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage
        v = self.obre_pdf_amb_text()
        rebudes = []
        v.zona_triada.connect(lambda i, zona: rebudes.append((i, zona)))

        def arrossega(pagina, de, a, modificadors=Qt.KeyboardModifier.AltModifier):
            QTest.mousePress(pagina, Qt.MouseButton.LeftButton, modificadors, de)
            QTest.mouseMove(pagina, a)
            QTest.mouseRelease(pagina, Qt.MouseButton.LeftButton, modificadors, a)

        # Sense una nota del vault a l'editor, la zona es tria però no es desa res.
        arrossega(v._pagines[0], self.punt(v, 0, 30, 380), self.punt(v, 0, 200, 330))
        self.assertEqual(len(rebudes), 1)
        self.assertFalse(v.te_seleccio())  # Alt+arrossegar no selecciona text
        self.assertFalse((self.vault / "Imatges").exists())
        nota = self.vault / "Fonts/Llibre.md"
        self.f.obre_element(self.f.nota_del_vault(nota))
        cursor = self.f.editor.textCursor()
        cursor.setPosition(3)
        self.f.editor.setTextCursor(cursor)
        arrossega(v._pagines[1], self.punt(v, 1, 200, 330), self.punt(v, 1, 30, 380))  # de baix a dalt
        desat = self.vault / "Imatges/text_1.png"  # text negre sobre blanc: PNG
        self.assertTrue(desat.is_file())
        imatge = QImage(str(desat))
        # A 200 ppp, sigui quin sigui el zoom: 170 × 50 punts.
        self.assertAlmostEqual(imatge.width(), 170 * 200 / 72, delta=3)
        self.assertAlmostEqual(imatge.height(), 50 * 200 / 72, delta=3)
        self.assertEqual(self.f.editor.text_cru(),
                         "# Llibre\n\n![[text_1.png]]\n— [[Text.pdf#page=2|Text, p. 2]]\n\n"
                         "[[Real.pdf]] i ![[foto.png]]\n")
        self.f.editor.undo()  # un sol pas; la imatge es queda
        self.assertEqual(self.f.editor.text_cru(), "# Llibre\n\n[[Real.pdf]] i ![[foto.png]]\n")
        self.assertTrue(desat.is_file())
        # Amb el botó de la capçalera del panell, sense Alt: un sol retall i el número següent.
        boto = self.f.consulta.botons["retalla_zona"]
        self.assertTrue(boto.isVisibleTo(self.f.consulta))
        boto.click()
        self.assertEqual(v._pagines[0].cursor().shape(), Qt.CursorShape.CrossCursor)
        arrossega(v._pagines[0], self.punt(v, 0, 30, 380), self.punt(v, 0, 200, 330), Qt.KeyboardModifier.NoModifier)
        self.assertTrue((self.vault / "Imatges/text_2.png").is_file())
        self.assertFalse(v.a_zona.isChecked())
        self.assertEqual(v._pagines[0].cursor().shape(), Qt.CursorShape.IBeamCursor)
        # Un clic (una zona massa petita) no retalla res.
        n = len(rebudes)
        QTest.mouseClick(v._pagines[0], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.AltModifier,
                         self.punt(v, 0, 30, 380))
        self.assertEqual(len(rebudes), n)
        # Esc desactiva el botó.
        v.a_zona.setChecked(True)
        v.desplacament.setFocus()
        QTest.keyClick(v.desplacament, Qt.Key.Key_Escape)
        self.assertFalse(v.a_zona.isChecked())
        # D'una imatge: a la mida real, i la referència sense pàgina.
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        QTest.qWait(20)
        foto = QImage(str(self.vault / "Fonts/foto.png"))
        p = v._pagines[0]
        # Fora de la pàgina, fins a la vora (QPoint(0, 0) seria el centre per a QTest).
        arrossega(p, p.rect().bottomRight() + QPoint(50, 50), QPoint(-20, -20))
        retalls = sorted((self.vault / "Imatges").glob("foto_1.*"))
        self.assertEqual(len(retalls), 1)
        self.assertEqual(QImage(str(retalls[0])).size(), foto.size())
        self.assertIn(f"![[{retalls[0].name}]]\n— [[foto.png|foto]]", self.f.editor.text_cru())
        # Amb un document de text al panell, el botó no hi és.
        v.a_zona.setChecked(True)
        self.assertTrue(self.f.consulta_element(self.f.element))
        self.assertFalse(boto.isVisibleTo(self.f.consulta))
        self.assertFalse(v.a_zona.isChecked() or v.a_zona.isEnabled())

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_un_altre_document_o_zoom_no_deixen_ressaltat_vell(self):
        v = self.obre_pdf_amb_text()
        v.selecciona_la_pagina()
        abans = v._ressalt(0)
        v.posa_zoom(2.0)
        self.assertNotEqual(v._ressalt(0), abans)  # tornat a calcular amb el zoom nou
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        self.assertFalse(v.te_seleccio())
        self.assertEqual(v.text_seleccionat(), "")

    def test_a_una_imatge_no_hi_ha_text(self):
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        v = self.f.consulta.visor
        v.selecciona_la_pagina()
        self.assertFalse(v.te_seleccio())
        # Res a copiar ni a seleccionar; una idea sobre la imatge, sí.
        self.assertEqual([a.text() for a in v.menu().actions() if a.isEnabled()], ["Crea una &idea…"])

    def mides_del_centre(self):
        """Quan ja no canvien: després d'obrir un fitxer al panell, la finestra encara es
        maqueta una estona, i abans l'editor pot ser més estret que el seu mínim."""
        mides, iguals = self.f.centre.sizes(), 0
        for _ in range(100):  # 2 s com a molt
            QTest.qWait(20)
            ara = self.f.centre.sizes()
            iguals = iguals + 1 if ara == mides else 0
            mides = ara
            if iguals == 5:
                return mides
        self.fail(f"les mides del centre no s'aturen: {mides}")

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_desa_i_restaura_la_composicio(self):
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 12)
        f = self.f
        f.resize(1300, 800)  # que l'editor no quedi per sota de la seva amplada mínima
        QApplication.processEvents()
        self.assertFalse(f.restaura_composicio())  # encara no n'hi ha cap
        capitol = f.projecte.capitols[1]
        self.assertTrue(f.obre_element(capitol))
        cursor = f.editor.textCursor()
        cursor.setPosition(40)
        f.editor.setTextCursor(cursor)
        self.assertTrue(f.consulta_fitxer(self.vault / "Fonts/Llarg.pdf"))
        QTest.qWait(20)
        f.consulta.visor.posa_zoom(1.5)
        f.consulta.visor.ves_a_pagina(5)
        mides = self.mides_del_centre()
        f.demana_nom_composicio = lambda titol, proposta: "Lectura"
        desada = f.desa_composicio()
        self.assertEqual(desada["document"]["relatiu"], capitol.relatiu)
        self.assertEqual(desada["consulta"]["zoom"], 1.5)
        # Es navega: un altre document, un altre fitxer al panell, el panell a sota i amagat.
        f.obre_element(f.projecte.capitols[0])
        f.consulta_fitxer(self.vault / "Fonts/Real.pdf")
        f.mou_consulta(vertical=True)
        f.a_consulta.trigger()
        self.assertFalse(f.a_consulta.isChecked())
        self.assertTrue(f.restaura_composicio())
        restaurades = self.mides_del_centre()
        self.assertIs(f.element, capitol)
        self.assertEqual(f.editor.textCursor().position(), 40)
        self.assertTrue(f.a_consulta.isChecked() and f.consulta.isVisible())
        self.assertFalse(f.a_consulta_a_sota.isChecked())
        self.assertEqual(f.consulta.element.cami, self.vault / "Fonts/Llarg.pdf")
        self.assertEqual((f.consulta.visor.pagina_actual(), f.consulta.visor.zoom), (5, 1.5))
        for ara, abans in zip(restaurades, mides):  # la maquetació hi pot moure algun píxel
            self.assertAlmostEqual(ara, abans, delta=8)
        # Es guarda amb les posicions: també en tornar a obrir Noto.
        self.assertEqual(f.posicions.composicio(self.projecte).dades["document"]["relatiu"], capitol.relatiu)
        self.assertEqual(self.oberts, [])

    def test_la_composicio_amb_el_que_ja_no_hi_es(self):
        f = self.f
        nota = f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.assertTrue(f.obre_element(nota))
        self.assertTrue(f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        f.demana_nom_composicio = lambda titol, proposta: "Notes"
        f.desa_composicio()
        f.obre_element(f.projecte.capitols[0])
        (self.vault / "Fonts/foto.png").unlink()
        self.assertTrue(f.restaura_composicio())
        self.assertIs(f.element, nota)  # el que hi és, s'hi torna
        self.assertIn("foto.png", f.statusBar().currentMessage())

    def menu_composicions(self):
        """Les entrades del menú, sense els separadors: {text: acció}."""
        self.f.m_composicions.aboutToShow.emit()
        return {a.text().replace("&", ""): a for a in self.f.m_composicions.actions() if not a.isSeparator()}

    def test_diverses_composicions(self):
        f = self.f
        noms = []
        f.demana_nom_composicio = lambda titol, proposta: noms.pop(0)
        entrades = self.menu_composicions()
        self.assertFalse(entrades["Encara no n'hi ha cap"].isEnabled())
        self.assertNotIn("Suprimeix", entrades)
        noms.append(None)  # cancel·lat
        self.assertIsNone(f.desa_composicio())
        self.assertIsNone(f.posicions.composicio(self.projecte))
        # «Tasques»: el primer capítol, amb el panell de tasques i sense l'arbre.
        f.obre_element(f.projecte.capitols[0])
        f.mostra_panell_dret("tasques")
        f.a_arbre.trigger()
        noms.append("Tasques")
        f.desa_composicio()
        # «Tauler d'Encàrrecs»: la taula de resultats, l'arbre i les etiquetes.
        f.a_arbre.trigger()
        f.mostra_panell_dret("etiquetes")
        f.mostra_taula(True)
        f.taula.posa_consulta("tag:feina", "tot", False)
        noms.append("Tauler d'Encàrrecs")
        f.accions["desa_composicio_com"].trigger()
        self.assertEqual(noms, [])
        f.taula.posa_consulta("", "tot", False)

        boto = f.botons_barra["restaura_composicio"]
        self.assertIs(boto.menu(), f.m_composicions)
        self.assertEqual(boto.popupMode(), QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        entrades = self.menu_composicions()
        self.assertEqual([t for t, a in entrades.items() if a.isChecked()], ["Tauler d'Encàrrecs"])
        entrades["Tasques"].trigger()
        self.assertFalse(f.taula_visible() or f.a_arbre.isChecked() or f.esquerra.isVisible())
        self.assertIs(f.element, f.projecte.capitols[0])
        self.assertEqual(f.dret.actual(), "tasques")
        self.assertIn("Tasques", boto.toolTip())
        selector = f.barra_estat.composicio
        self.assertIs(selector.menu(), f.m_composicions)
        self.assertEqual(selector.text(), "Tasques")
        # El botó torna a la darrera utilitzada, i no a la darrera desada.
        f.obre_element(f.projecte.capitols[1])
        f.dret.posa("esquema")
        boto.click()
        self.assertEqual((f.element, f.dret.actual()), (f.projecte.capitols[0], "tasques"))
        # Desar-la pregunta on: cancel·lar no toca res, i una de nova no toca la que hi havia.
        f.obre_element(f.projecte.capitols[1])
        preguntades = []
        tries = [None, "nova", "nova", "actualitza"]
        f.pregunta_desa_composicio = lambda c: preguntades.append(c.nom) or tries.pop(0)
        abans = f.posicions.composicions(self.projecte)
        f.accions["desa_composicio"].trigger()
        noms.append(None)  # una de nova, però sense nom
        f.accions["desa_composicio"].trigger()
        self.assertEqual(f.posicions.composicions(self.projecte), abans)
        noms.append("Tercera")
        f.accions["desa_composicio"].trigger()
        self.assertEqual(f.posicions.composicions(self.projecte)[:2], abans)
        self.assertEqual(f.posicions.composicio(self.projecte).nom, "Tercera")
        f.posicions.suprimeix_composicio(self.projecte, "Tercera")
        f.posicions.tria_composicio(self.projecte, "Tasques")
        f.accions["desa_composicio"].trigger()
        self.assertEqual(preguntades, ["Tasques"] * 4)
        self.assertEqual(f.posicions.composicio(self.projecte, "Tasques").dades["document"]["relatiu"],
                         f.projecte.capitols[1].relatiu)
        self.assertTrue(f.restaura_composicio("Tauler d'Encàrrecs"))
        self.assertTrue(f.taula_visible() and f.a_arbre.isChecked())
        self.assertEqual((f.taula.consulta.text(), f.taula.nom_desada, f.dret.actual()), ("tag:feina", "", "etiquetes"))
        self.assertIn("Composició «Tasques»", [e.titol for e in f._entrades_composicions()])

        # Un nom que ja hi és: pregunta.
        noms.append("tasques")
        f.pregunta_sobreescriu_composicio = lambda nom: False
        self.assertIsNone(f.desa_composicio_com())
        noms.append("Feina/Pendents")
        self.assertTrue(f.canvia_nom_composicio("Tasques"))
        self.assertIn("Feina", self.menu_composicions())  # la secció
        f.pregunta_suprimeix_composicio = lambda nom: True
        self.assertTrue(f.suprimeix_composicio("Tauler d'Encàrrecs"))
        self.assertEqual([c.nom for c in f.posicions.composicions(self.projecte)], ["Feina/Pendents"])
        self.assertTrue(f.tanca_projecte())
        self.assertNotIn("Pendents", boto.toolTip())
        self.assertIn("Encara no n'hi ha cap", self.menu_composicions())

    def test_la_pregunta_en_desar_una_composicio(self):
        from noto.ui.posicions import Composicio
        f = self.f
        c = Composicio("Feina/Tasques", {"document": {"relatiu": "manuscrit/a.md"}})
        vistes = []

        def respon(text):
            def exec_(caixa):
                vistes.append((caixa.text(), caixa.informativeText(), caixa.defaultButton().text()))
                next(b for b in caixa.buttons() if b.text().replace("&", "") == text).click()
            return exec_
        original = QMessageBox.exec
        self.addCleanup(setattr, QMessageBox, "exec", original)
        for text, resposta in (("Actualitza", "actualitza"), ("Fes-ne una de nova", "nova"), ("Cancel·la", None)):
            QMessageBox.exec = respon(text)
            self.assertEqual(f.pregunta_desa_composicio(c), resposta)
        text, informacio, per_defecte = vistes[0]
        self.assertIn("Tasques", text)
        self.assertIn("manuscrit/a.md", informacio)
        self.assertEqual(per_defecte, "Fes-ne una de &nova")  # Retorn no substitueix res

    def test_la_composicio_en_mode_recerca_no_mostra_la_part_literaria(self):
        f = self.f
        f.mostra_panell_dret("metadades")
        f.mostra_outliner(True)
        f.demana_nom_composicio = lambda titol, proposta: "Estructura"
        self.assertEqual(f.desa_composicio()["vista"], "outliner")
        f.mostra_outliner(False)
        self.assertTrue(f.restaura_composicio())
        self.assertTrue(f.outliner_visible())
        f.a_mode_recerca.trigger()
        self.assertTrue(f.restaura_composicio())
        self.assertFalse(f.outliner_visible())
        self.assertNotEqual(f.dret.actual(), "metadades")
        f.a_mode_recerca.trigger()

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_zoom(self):
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        v = self.f.consulta.visor
        self.assertIsNone(v.zoom)  # ajusta a l'amplada
        self.assertTrue(v.b_amplada.isChecked())
        ajustat = v.factor()
        v.amplia()
        self.assertGreater(v.factor(), ajustat)
        self.assertFalse(v.b_amplada.isChecked())
        self.assertIn(f"{round(v.factor() * 100)} %", v.e_zoom.text())
        v.redueix()
        v.redueix()
        self.assertLess(v.factor(), ajustat)
        amplada = v._pagines[0].width()
        v.ajusta()
        self.assertIsNone(v.zoom)
        self.assertNotEqual(v._pagines[0].width(), amplada)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_un_pdf_llarg_no_es_pinta_sencer(self):
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 60)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llarg.pdf"))
        v = self.f.consulta.visor
        QTest.qWait(20)
        self.assertIn(0, v.pagines_pintades())
        self.assertLess(len(v.pagines_pintades()), 10)
        self.assertEqual((v.c_pagina.text(), v.e_pagina.text()), ("1", "de 60"))
        barra = v.desplacament.verticalScrollBar()
        barra.setValue(barra.maximum())
        QTest.qWait(20)
        self.assertIn(59, v.pagines_pintades())
        self.assertNotIn(0, v.pagines_pintades())  # la primera, lluny, ja no
        # Al final, la primera que es veu en un terç: si el panell és estret, en caben unes quantes.
        self.assertEqual(v.e_pagina.text(), "de 60")
        self.assertGreaterEqual(int(v.c_pagina.text()), 57)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_en_obrir_no_es_pinten_totes(self):
        # Abans, el primer pintat arribava quan Qt encara no havia col·locat les pàgines: totes
        # eren a dalt i es pintaven totes (un PDF de 800 pàgines trigava 28 s a obrir-se).
        from noto.ui import visor
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 200)
        pintades = []
        original = visor.FontPdf.pinta
        visor.FontPdf.pinta = lambda font, i, amplada: pintades.append(i) or original(font, i, amplada)
        try:
            self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llarg.pdf"))
            QTest.qWait(50)
        finally:
            visor.FontPdf.pinta = original
        self.assertIn(0, pintades)
        self.assertLess(len(set(pintades)), 10)
        self.assertLess(len(pintades), 30)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_on_comencen_les_pagines(self):
        escriu_pdf(self.vault / "Fonts/Llarg.pdf", 40)
        v = self.f.consulta.visor
        for nom in ("Llarg.pdf", "Real.pdf", "Llarg.pdf"):  # també després d'un altre PDF
            self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts" / nom))
            QTest.qWait(50)
            self.assertEqual([p.y() for p in v._pagines], v._dalts, nom)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_ves_a_la_pagina_impresa(self):
        escriu_pdf_amb_etiquetes(self.vault / "Fonts/Llibre.pdf", 6, "0 << /S /r >> 2 << /S /D /St 47 >>")
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llibre.pdf"))
        v = self.f.consulta.visor
        self.assertEqual(v.font.etiquetes, ["i", "ii", "47", "48", "49", "50"])
        # Pàgines més altes que el panell, sigui com sigui d'ample: la darrera pot quedar a dalt.
        v.posa_zoom(3.0)
        QTest.qWait(20)
        self.assertEqual(v.c_pagina.text(), "i")
        self.assertEqual(v.e_pagina.text(), "(1 de 6)")
        self.assertTrue(self.f.ves_a_pagina())  # Ctrl+Alt+G
        self.assertTrue(v.c_pagina.hasFocus())
        self.assertEqual(v.c_pagina.selectedText(), "i")
        QTest.keyClicks(v.c_pagina, "48")
        QTest.keyClick(v.c_pagina, Qt.Key.Key_Return)  # la impresa
        self.assertEqual(v.pagina_actual(), 3)
        self.assertEqual(v.desplacament.verticalScrollBar().value(), v._dalts[3] - 12)
        self.assertEqual((v.c_pagina.text(), v.e_pagina.text()), ("48", "(4 de 6)"))
        self.assertIn(3, v.pagines_pintades())
        self.assertTrue(v.desplacament.hasFocus())  # el teclat torna al document
        v.enfoca_pagina()
        QTest.keyClicks(v.c_pagina, "#2")  # la posició
        QTest.keyClick(v.c_pagina, Qt.Key.Key_Return)
        self.assertEqual(v.c_pagina.text(), "ii")
        v.enfoca_pagina()
        QTest.keyClicks(v.c_pagina, "999")  # no hi és: no es mou
        QTest.keyClick(v.c_pagina, Qt.Key.Key_Return)
        self.assertEqual(v.c_pagina.text(), "999")
        QTest.keyClick(v.c_pagina, Qt.Key.Key_Escape)  # Esc ho deixa com era
        self.assertEqual(v.c_pagina.text(), "ii")
        v.desplacament.verticalScrollBar().setValue(v._dalts[5])  # desplaçant-se, la caixa segueix
        self.assertEqual(v.c_pagina.text(), "50")
        v.posa_zoom(0.25)  # pàgines baixes: n'hi caben unes quantes al panell
        QTest.qWait(20)
        v.ves_a_pagina(2)
        self.assertEqual(v.pagina_actual(), 2)  # la que s'ha demanat, no la del mig del panell
        self.assertEqual(v.c_pagina.text(), "47")
        v.desplacament.verticalScrollBar().setValue(0)
        self.assertEqual(v.c_pagina.text(), "i")  # la primera, sencera a dalt
        v.ves_a_pagina(5)  # la darrera no pot quedar a dalt: la caixa diu igualment la demanada
        self.assertEqual(v.c_pagina.text(), "50")
        self.assertEqual(v.pagina_actual(), 5)
        v.desplacament.verticalScrollBar().setValue(0)  # en moure's, torna a ser la que es veu
        self.assertEqual(v.c_pagina.text(), "i")

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_ves_a_una_pagina_que_no_pot_quedar_a_dalt(self):
        # A GitHub el panell és més alt i, amb el zoom petit, tot el document hi cap: no es pot
        # desplaçar, i la caixa deia la primera pàgina en lloc de la demanada.
        escriu_pdf(self.vault / "Fonts/Curt.pdf", 3)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Curt.pdf"))
        v = self.f.consulta.visor
        v.posa_zoom(0.25)
        QTest.qWait(20)
        self.assertEqual(v.desplacament.verticalScrollBar().maximum(), 0)  # hi cap sencer
        v.ves_a_pagina(2)
        self.assertEqual((v.c_pagina.text(), v.pagina_actual()), ("3", 2))
        v.ves_a_pagina(1)
        self.assertEqual(v.c_pagina.text(), "2")
        v.posa_zoom(1.0)  # maquetar de nou: torna a ser la que es veu
        self.assertEqual(v.pagina_actual(), 0)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_zoom_amb_el_teclat(self):
        # Les mateixes tecles que la mida de la lletra: amb el teclat al visor, són del visor.
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        v = self.f.consulta.visor
        v.desplacament.setFocus()
        lletra, zoom = self.f.editor.font().pointSizeF(), v.factor()
        QTest.keyClick(v.desplacament, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
        self.assertGreater(v.factor(), zoom)
        QTest.keyClick(v.desplacament, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(v.desplacament, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
        self.assertLess(v.factor(), zoom)
        QTest.keyClick(v.desplacament, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)
        self.assertIsNone(v.zoom)
        self.assertEqual(self.f.editor.font().pointSizeF(), lletra)  # la lletra no canvia
        self.f.editor.setFocus()  # a l'editor, Ctrl++ continua sent la lletra
        QTest.keyClick(self.f.editor, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
        self.assertGreater(self.f.editor.font().pointSizeF(), lletra)
        QTest.keyClick(self.f.editor, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_inici_i_fi_al_visor(self):
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        v = self.f.consulta.visor
        v.posa_zoom(3.0)  # que hi hagi per desplaçar
        barra = v.desplacament.verticalScrollBar()
        self.assertGreater(barra.maximum(), 0)
        for mod in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier):
            QTest.keyClick(v.desplacament, Qt.Key.Key_End, mod)
            self.assertEqual(barra.value(), barra.maximum())
            QTest.keyClick(v.desplacament, Qt.Key.Key_Home, mod)
            self.assertEqual(barra.value(), barra.minimum())

    def test_troba_pagina(self):
        from noto.ui.visor import troba_pagina
        etiquetes = ["Cover", "i", "ii", "1", "2", "3", "XII"]
        self.assertEqual(troba_pagina("2", etiquetes, 7), 4)  # la impresa, abans que la posició
        self.assertEqual(troba_pagina("#2", etiquetes, 7), 1)
        self.assertEqual(troba_pagina(" cover ", etiquetes, 7), 0)
        self.assertEqual(troba_pagina("xii", etiquetes, 7), 6)
        self.assertEqual(troba_pagina("6", etiquetes, 7), 5)  # cap etiqueta 6: la posició
        self.assertIsNone(troba_pagina("8", etiquetes, 7))
        self.assertIsNone(troba_pagina("", etiquetes, 7))
        self.assertIsNone(troba_pagina("iv", etiquetes, 7))
        self.assertEqual(troba_pagina("3", [], 7), 2)  # sense numeració impresa

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_sense_numeracio_impresa(self):
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        v = self.f.consulta.visor
        self.assertEqual(v.font.etiquetes, [])
        self.assertEqual((v.c_pagina.text(), v.e_pagina.text()), ("1", "de 3"))
        v.enfoca_pagina()
        QTest.keyClicks(v.c_pagina, "3")
        QTest.keyClick(v.c_pagina, Qt.Key.Key_Return)
        self.assertEqual(v.c_pagina.text(), "3")

    def test_una_imatge_no_te_caixa(self):
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        self.assertFalse(self.f.consulta.visor.c_pagina.isVisibleTo(self.f.consulta))
        self.assertFalse(self.f.ves_a_pagina())

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_es_refresca_si_canvia(self):
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Real.pdf"))
        escriu_pdf(self.vault / "Fonts/Real.pdf", 5)
        for _ in range(40):
            QTest.qWait(50)
            if self.f.consulta.visor.font.n == 5:
                break
        self.assertEqual(self.f.consulta.visor.font.n, 5)

    def test_imatge_al_panell(self):
        self.assertTrue(self.f._obre_del_vault(self.entrada("Fonts/foto.png"), activat=True))
        v = self.f.consulta.visor
        self.assertEqual(v.font.n, 1)
        self.assertLessEqual(v.factor(), 1.0)  # una imatge petita no s'eixampla
        self.assertEqual(v._pagines[0].width(), 40)
        self.assertEqual(self.oberts, [])

    def test_un_clic_l_obre_al_panell(self):
        g = next(self.f.arbre.topLevelItem(i) for i in range(self.f.arbre.topLevelItemCount())
                 if self.f.arbre.topLevelItem(i).text(0) == "Recerca")
        g.setExpanded(True)
        fonts = next(g.child(i) for i in range(g.childCount()) if g.child(i).text(0) == "Fonts")
        fonts.setExpanded(True)
        foto = next(fonts.child(i) for i in range(fonts.childCount()) if fonts.child(i).text(0) == "foto.png")
        element = self.f.element
        self.f.arbre.scrollToItem(foto)
        QTest.mouseClick(self.f.arbre.viewport(), Qt.MouseButton.LeftButton,
                         pos=self.f.arbre.visualItemRect(foto).center())
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Fonts/foto.png")
        self.assertTrue(self.f.a_consulta.isChecked())
        self.assertIs(self.f.element, element)
        self.assertEqual(self.oberts, [])

    def test_un_clic_no_obre_cap_programa(self):
        self.assertFalse(self.f._obre_del_vault(self.entrada("Fonts/Malmes.pdf"), activat=False))
        self.f.prefs.visor_intern = False
        self.assertFalse(self.f._obre_del_vault(self.entrada("Fonts/foto.png"), activat=False))
        self.assertIsNone(self.f.consulta.element)
        self.assertEqual(self.oberts, [])

    def test_la_imatge_ocupa_el_panell_o_va_al_mig(self):
        from PySide6.QtGui import QImage

        # Amb les lletres del CI de Debian, la barra d'estat canvia d'alçada un moment després de
        # sortir la finestra, i el panell ja no faria el que s'ha mesurat.
        self.f.statusBar().hide()
        self.f.show()
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        QTest.qWait(150)
        v = self.f.consulta.visor
        W, H = v.desplacament.maximumViewportSize().toTuple()
        barra = v.desplacament.verticalScrollBar()

        def mostra(w, h):
            cami = self.vault / f"Fonts/mida-{w}x{h}.png"
            imatge = QImage(w, h, QImage.Format.Format_RGB32)
            imatge.fill(0)
            imatge.save(str(cami))
            self.assertTrue(self.f.consulta_fitxer(cami))
            QTest.qWait(150)  # més que `ESPERA_MAQUETA_MS`: que no es torni a maquetar sola
            p = v._pagines[0]
            r = p.rect().translated(p.mapTo(v.desplacament.viewport(), QPoint(0, 0)))
            self.assertEqual(v.desplacament.horizontalScrollBar().maximum(), 0)
            return r

        r = mostra(W * 2, H)  # gran i apaïsada: tota l'amplada, al mig d'alt a baix
        self.assertEqual((r.x(), r.width(), barra.maximum()), (0, W, 0))
        self.assertAlmostEqual(r.y(), (H - r.height()) / 2, delta=1)
        self.assertEqual(mostra(W, 20).width(), W)  # justa
        r = mostra(W * 2, H * 6)  # alta: l'amplada que deixa la barra
        self.assertEqual((r.x(), r.y(), r.width()), (0, 0, v.desplacament.viewport().width()))
        self.assertGreater(barra.maximum(), 0)
        r = mostra(W * 2, H * 2 + 4)  # no hi cap per poc: sense barra que vagi i vingui
        self.assertEqual((r.height(), barra.maximum()), (H, 0))
        r = mostra(40, 30)  # petita: a la mida real, al mig
        self.assertEqual((r.width(), r.height()), (40, 30))
        self.assertAlmostEqual(r.x(), (W - 40) / 2, delta=1)
        self.assertAlmostEqual(r.y(), (H - 30) / 2, delta=1)

    def test_si_no_es_pot_llegir_s_obre_fora(self):
        self.assertTrue(self.f._obre_del_vault(self.entrada("Fonts/Malmes.pdf"), activat=True))
        self.assertEqual(self.oberts, [self.vault / "Fonts/Malmes.pdf"])
        self.assertIsNone(self.f.consulta.element)

    def test_amb_la_preferencia_apagada_s_obre_fora(self):
        self.f.prefs.visor_intern = False
        self.assertTrue(self.f._obre_del_vault(self.entrada("Fonts/foto.png"), activat=True))
        self.assertEqual(self.oberts, [self.vault / "Fonts/foto.png"])
        self.assertIsNone(self.f.consulta.element)
        self.assertTrue(self.f._consulta_del_vault(self.entrada("Fonts/foto.png")))  # el menú, sí
        self.assertTrue(self.f.consulta.es_fitxer())

    def test_menu_contextual(self):
        menu = QMenu()
        self.f._menu_vault(menu, self.entrada("Fonts/foto.png"))
        textos = [a.text() for a in menu.actions()]
        self.assertIn("&Veure", textos)
        self.assertIn("&Obre amb el programa del sistema", textos)

    @unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
    def test_enllac_al_pdf(self):
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))
        cursor = self.f.editor.textCursor()
        cursor.setPosition(self.f.editor.text_cru().index("[[Real") + 3)
        self.f.editor.setTextCursor(cursor)
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Fonts/Real.pdf")
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")  # l'editor no canvia

    def test_retirar_el_consultat_el_buida(self):
        self.f.paperera_del_sistema = lambda cami: False
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        self.assertTrue(self.f.retira_del_vault(self.entrada("Fonts/foto.png")))
        self.assertIsNone(self.f.consulta.element)
        self.assertIsNone(self.f.consulta.visor.font)

    def test_ves_al_panell_dona_el_focus_al_visor(self):
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/foto.png"))
        self.f.ves_a_consulta()
        self.assertTrue(self.f.consulta.visor.desplacament.hasFocus())


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
@unittest.skipUnless(pdf_disponible(), "cal pypdfium2")
class PuntsDeLlibre(BaseVault):
    """Els punts de llibre dels PDF (`01 - Format.md`, §38)."""

    def setUp(self):
        super().setUp()
        self.pdf = self.vault / "Fonts/Text.pdf"
        escriu_pdf_amb_text(self.pdf, [["Primera linia de text", "segona linia", "tercera"], ["Altra pagina"],
                                       ["La darrera pagina"]])
        self.tria()
        self.f.show()
        self.assertTrue(self.f.consulta_fitxer(self.pdf))
        QTest.qWait(20)
        self.v = self.f.consulta.visor

    def punt_del_text(self, i, x, y):
        """Un punt (en punts del PDF, de baix a dalt) en píxels de la pàgina pintada."""
        from PySide6.QtCore import QPointF
        w, h = self.v.font.mida(i)
        p = self.v._pagines[i]
        return QPointF(x / w * p.width(), (h - y) / h * p.height())

    def posa(self, i=0, x=60, y=350):
        lloc = (i, self.punt_del_text(i, x, y))
        self.assertIn(self.v.accio_punt, self.v.menu(lloc=lloc).actions())
        self.assertTrue(self.f.afegeix_punt())
        self.v._lloc_punt = None
        return lloc

    def desats(self):
        cami = self.projecte / "noto.json"
        return json.loads(cami.read_text(encoding="utf-8")).get("punts", []) if cami.exists() else []

    def textos(self, menu):
        return [a.text().replace("&", "") for a in menu.actions()]

    def files(self):
        ll = self.f.punts.llista
        return [(ll.topLevelItem(i).text(0), [ll.topLevelItem(i).child(j).text(0)
                                             for j in range(ll.topLevelItem(i).childCount())])
                for i in range(ll.topLevelItemCount())]

    def test_afegeix_amb_el_boto_dret_i_esborra(self):
        bytes_ = self.pdf.read_bytes()
        lloc = self.posa()
        d, = self.desats()
        self.assertEqual((d["fitxer"], d["vault"], d["pagina"], d["nom"]), ("Fonts/Text.pdf", True, 0, "segona linia"))
        self.assertAlmostEqual(d["dins"], lloc[1].y() / self.v._pagines[0].height(), delta=0.03)
        # El senyal és a l'alçada del clic, i el botó dret l'hi troba; en un altre lloc, no.
        (punt, r), = self.v.marques_de(0)
        self.assertTrue(r.top() <= lloc[1].y() <= r.bottom())
        self.assertEqual(self.v.marques_de(1), [])
        self.assertIn("Esborra el punt de llibre «segona linia»", self.textos(self.v.menu(lloc=lloc)))
        lluny = self.v.menu(lloc=(0, self.punt_del_text(0, 60, 40)))
        self.assertFalse([t for t in self.textos(lluny) if t.startswith("Esborra")])
        # Al mateix lloc no se'n posa un altre.
        self.v._lloc_punt = lloc
        self.assertFalse(self.f.afegeix_punt())
        self.assertEqual(len(self.desats()), 1)
        next(a for a in self.v.menu(lloc=lloc).actions() if "Es&borra" in a.text()).trigger()
        self.assertEqual((self.desats(), self.v.punts, self.files()), ([], [], []))
        self.assertEqual(self.pdf.read_bytes(), bytes_)

    def test_text_seleccionat_i_sense_boto_dret(self):
        inici = self.v.font._text(0).text.index("linia de")
        self.v.selecciona((0, inici), (0, inici + len("linia de text")))
        self.assertTrue(self.f.afegeix_punt())
        self.assertEqual((self.desats()[0]["nom"], self.desats()[0]["ancora"]), ("linia de text", ["linia de text", ""]))
        # El botó dret fora de la selecció: on s'ha fet clic.
        self.posa(2)
        self.assertEqual((self.desats()[1]["pagina"], self.desats()[1]["nom"]), (2, "La darrera pagina"))
        self.v.selecciona(None, None)
        self.v.ves_a_pagina(1)
        QTest.qWait(20)
        self.assertTrue(self.f.afegeix_punt())  # Ctrl+D: el que es veu a dalt
        self.assertEqual(self.desats()[2]["pagina"], self.v.pagina_actual())
        # A l'alçada de la línia: un clic a sobre és el mateix lloc.
        self.v.menu(lloc=(1, self.punt_del_text(1, 60, 364)))
        self.assertEqual(self.v.font.tram_de(1, *self.punt_del_text(1, 60, 364).toTuple(), self.v._pagines[1].width(),
                                             self.v._pagines[1].height(), linia=True), (0, len("Altra pagina")))
        self.assertFalse(self.f.afegeix_punt())

    def test_el_pdf_sense_text_i_sense_pdf(self):
        escriu_pdf(self.vault / "Fonts/Escaneig.pdf", 2)
        self.f.consulta_fitxer(self.vault / "Fonts/Escaneig.pdf")
        QTest.qWait(20)
        self.posa()
        self.assertEqual({"nom", "ancora"} & set(self.desats()[0]), set())
        self.assertEqual(self.files(), [("Escaneig.pdf  (1)", ["p. 1"])])
        self.f.consulta_fitxer(self.vault / "Fonts/sub/foto.png", fora=False)
        self.f.consulta.buida()
        self.assertEqual(self.v.punts, [])
        self.assertFalse(self.f.afegeix_punt())

    def test_la_llista_hi_porta_i_enrere_torna(self):
        altre = self.vault / "Altre.pdf"
        escriu_pdf_amb_text(altre, [["Un altre llibre"]])
        self.posa(2)
        self.posa(0)
        self.f.consulta_fitxer(altre)
        QTest.qWait(20)
        self.assertEqual(self.v.punts, [])
        self.posa()
        p = self.f.mostra_punts()
        self.assertIs(self.f.esquerra.currentWidget(), p)
        self.assertEqual(self.files(), [("Altre.pdf  (1)", ["p. 1 · Un altre llibre"]),
                                        ("Text.pdf  (2)", ["p. 1 · segona linia", "p. 3 · La darrera pagina"])])
        # Les fletxes no obren res; un clic, sí, i el senyal hi és.
        p.llista.setCurrentItem(p.llista.topLevelItem(1).child(1))
        self.assertEqual(self.f.consulta.element.cami, altre)
        p.llista.itemClicked.emit(p.llista.currentItem(), 0)
        QTest.qWait(50)
        self.assertEqual(self.f.consulta.element.cami, self.pdf)
        self.assertEqual(len(self.v.punts), 2)
        punt = self.v.punts[1]
        dalt = self.v.desplacament.verticalScrollBar().value()
        y = self.v._dalts[2] + punt.dins * self.v._pagines[2].height()
        self.assertTrue(dalt <= y <= dalt + self.v.desplacament.viewport().height())
        self.assertTrue(self.f.consulta_enrere())
        self.assertEqual(self.f.consulta.element.cami, altre)
        # Un clic al document l'obre, i el botó dret del PDF porta als seus punts.
        p.llista.itemClicked.emit(p.llista.topLevelItem(1), 0)
        self.assertEqual(self.f.consulta.element.cami, self.pdf)
        menu = self.v.menu()
        sub = next(m for a, m in submenus(menu).items() if "Ves a un punt" in a.text().replace("&", ""))
        self.assertEqual(self.textos(sub), ["p. 1 · segona linia", "p. 3 · La darrera pagina"])
        sub.actions()[0].trigger()
        QTest.qWait(50)
        self.assertEqual(self.v.pagina_actual(), 0)

    def test_tecles_de_la_llista(self):
        self.posa(0)
        self.posa(2)
        p = self.f.mostra_punts()
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(0))
        self.f.demana_nom_punt = lambda nom: "  El meu   nom "
        self.f.canvia_titol = lambda *a: self.fail("F2 és de la llista")
        QTest.keyClick(p.llista, Qt.Key.Key_F2)
        self.assertEqual(self.desats()[0]["nom"], "El meu nom")
        self.assertEqual(p.punt().nom, "El meu nom")
        QTest.keyClick(p.llista, Qt.Key.Key_Delete)  # un de sol, sense preguntar
        self.assertEqual([d["pagina"] for d in self.desats()], [2])
        self.assertEqual(p.punt().pagina, 2)  # el que n'ocupa el lloc
        self.v._lloc_punt = None
        self.posa(0)
        p.llista.setCurrentItem(p.llista.topLevelItem(0))
        preguntes = []
        self.f.pregunta_esborra_punts = lambda nom, n: preguntes.append((nom, n)) or len(preguntes) > 1
        QTest.keyClick(p.llista, Qt.Key.Key_Delete)
        self.assertEqual(len(self.desats()), 2)
        QTest.keyClick(p.llista, Qt.Key.Key_Delete)
        self.assertEqual((self.desats(), preguntes), ([], [("Text.pdf", 2)] * 2))
        QTest.keyClick(p.llista, Qt.Key.Key_Escape)
        self.assertIs(self.f.esquerra.currentWidget(), self.f.arbre)

    def test_enllaca_a_la_nota(self):
        self.posa()
        p = self.f.mostra_punts()
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(0))
        self.assertFalse(self.f.enllaca_punt(p.punt()))  # a l'editor hi ha un capítol
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md"))
        self.f.consulta.buida()  # no cal que el PDF sigui obert
        self.f.editor.selectAll()
        self.f.editor.textCursor().removeSelectedText()
        p.b_enllaca.click()
        self.assertEqual(self.f.editor.text_cru(), "[[Text.pdf#page=1&text=segona linia|Text, p. 1]]")

    def test_segueixen_el_pdf_i_els_que_no_hi_son(self):
        from noto.nucli import vault as vlt
        self.posa()
        self.assertTrue(self.f.mou_al_vault(vlt.Entrada(self.pdf, vlt.PDF), self.vault))
        self.assertEqual(self.desats()[0]["fitxer"], "Text.pdf")
        self.assertEqual(len(self.v.punts), 1)
        (self.vault / "Text.pdf").unlink()
        p = self.f.mostra_punts()
        self.assertIn("no trobat", self.files()[0][0])
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(0))
        self.assertFalse(p.b_enllaca.isEnabled())
        self.assertFalse(self.f.ves_al_punt(p.punt()))
        self.assertEqual(len(self.desats()), 1)

    def test_es_recorden_amb_el_projecte(self):
        self.posa()
        self.assertTrue(self.f.tanca_projecte())
        self.assertEqual((self.files(), self.v.punts), ([], []))
        self.assertFalse(self.f.a_punts.isEnabled())
        self.assertIsNone(self.f.mostra_punts())
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertEqual(self.files(), [("Text.pdf  (1)", ["p. 1 · segona linia"])])


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class SeguirEnllacos(BaseFinestra):
    """Ctrl+clic, Alt+Retorn i Enrere/Endavant (§19)."""

    def setUp(self):
        super().setUp()
        self.vault = self.tmp / "vault"
        notes = {
            "Fonts/Llibre.md": "# Llibre\n\nVeure [[Idea]] i [[Article.pdf]].\n",
            "Idea.md": "Una idea, de [[Neus Roig]].\n",
            "Fonts/Article.pdf": "x",
        }
        for relatiu, text in notes.items():
            cami = self.vault / relatiu
            cami.parent.mkdir(parents=True, exist_ok=True)
            cami.write_text(text, encoding="utf-8", newline="\n")
        self.oberts = []
        self.f.obre_fora = lambda cami: self.oberts.append(cami) or True
        self.f.demana_vault = lambda: self.vault
        self.assertTrue(self.f.tria_vault())

    def capitol(self, nom):
        return next(c for c in self.f.projecte.capitols if c.cami.name == nom)

    def cursor_a(self, text):
        posicio = self.f.editor.text_cru().index(text)
        cursor = self.f.editor.textCursor()
        cursor.setPosition(posicio + 2)
        self.f.editor.setTextCursor(cursor)
        return posicio + 2

    def test_del_capitol_al_projecte_i_al_vault(self):
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.cursor_a("[[Neus Roig|")
        self.assertTrue(self.f.segueix_enllac())  # al projecte
        self.assertEqual(self.f.element.titol, "Neus Roig")
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        cursor = self.f.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.f.editor.setTextCursor(cursor)
        self.f.editor.insertPlainText("\n[[Llibre]]")
        self.assertTrue(self.f.segueix_enllac())  # no és al projecte: al vault, pel nom
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")

    def test_de_la_nota_del_vault(self):
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))
        self.cursor_a("[[Article.pdf")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.oberts, [self.vault / "Fonts/Article.pdf"])
        self.cursor_a("[[Idea")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")
        self.cursor_a("[[Neus Roig")
        self.assertTrue(self.f.segueix_enllac())  # no és al vault: al projecte
        self.assertEqual(self.f.element.titol, "Neus Roig")

    def test_enllac_trencat_o_sense_enllac(self):
        self.f.obre_element(self.capitol("30-consectetur.md"))
        element = self.f.element
        self.f.pregunta_crea_nota = lambda nom, on: False
        self.cursor_a("[[Inexistent")
        self.assertFalse(self.f.segueix_enllac())
        cursor = self.f.editor.textCursor()
        cursor.setPosition(0)
        self.f.editor.setTextCursor(cursor)
        self.assertFalse(self.f.segueix_enllac())
        self.assertIs(self.f.element, element)

    def test_ctrl_clic_i_ctrl_maj_clic(self):
        self.f.resize(1000, 700)
        self.f.show()
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))
        posicio = self.cursor_a("[[Idea")
        cursor = self.f.editor.textCursor()
        cursor.setPosition(posicio)
        punt = self.f.editor.cursorRect(cursor).center()
        ctrl, maj = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier
        QTest.mouseClick(self.f.editor.viewport(), Qt.MouseButton.LeftButton, ctrl | maj, punt)
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Idea.md")  # al panell
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")  # l'editor no canvia
        # El panell s'ha obert: l'editor és més estret i la columna s'ha mogut. On és ara l'enllaç?
        QApplication.processEvents()
        punt = self.f.editor.cursorRect(cursor).center()
        QTest.mouseClick(self.f.editor.viewport(), Qt.MouseButton.LeftButton, ctrl, punt)
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")

    def test_enrere_i_endavant(self):
        llibre = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.f.obre_element(llibre)
        posicio = self.cursor_a("[[Idea")
        self.assertTrue(self.f.segueix_enllac())
        idea = self.f.element
        self.assertTrue(self.f.enrere())
        self.assertIs(self.f.element, llibre)
        self.assertEqual(self.f.editor.textCursor().position(), posicio)  # al mateix lloc
        self.assertTrue(self.f.endavant())
        self.assertIs(self.f.element, idea)
        self.assertFalse(self.f.endavant())
        # Un document retirat se salta.
        self.assertTrue(self.f.enrere())
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.assertFalse(self.f._endavant)  # obrir-ne un altre buida l'endavant
        self.f.obre_element(self.capitol("20-dolor-sit.md"))
        (self.vault / "Fonts/Llibre.md").unlink()
        self.assertTrue(self.f.enrere())
        self.assertEqual(self.f.element.cami.name, "10-lorem-ipsum.md")
        self.assertTrue(self.f.enrere())
        self.assertEqual(self.f.element.cami.name, "5-proleg.md")  # el primer, en obrir
        self.assertFalse(self.f.enrere())

    def test_la_paleta_troba_les_notes_del_vault(self):
        entrades = {e.titol: e for e in self.f._entrades_documents(consulta=True)}
        self.assertEqual(entrades["Llibre"].detall, "Recerca · Fonts")
        entrades["Llibre"].fes()
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Fonts/Llibre.md")
        self.assertNotIn("Article.pdf", entrades)

    def test_menu_obre_al_panell_de_consulta(self):
        from noto.ui.arbre import ROL_GRUP
        g = next(self.f.arbre.topLevelItem(i) for i in range(self.f.arbre.topLevelItemCount())
                 if self.f.arbre.topLevelItem(i).data(0, ROL_GRUP) == "recerca")
        idea = next(g.child(i) for i in range(g.childCount()) if g.child(i).text(0) == "Idea")
        self.f.arbre.setCurrentItem(idea)
        menu = self.f.menu_arbre()
        accio = next(a for a in menu.actions() if a.text() == "&Veure")
        accio.trigger()
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Idea.md")
        self.assertTrue(self.f.consulta.en_lectura())  # Veure: formatada

    def test_l_arbre_segueix_el_document_obert(self):
        from noto.ui.arbre import ROL_VAULT
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))
        actual = self.f.arbre.currentItem().data(0, ROL_VAULT)
        self.assertEqual(actual.cami, self.vault / "Fonts/Llibre.md")  # s'ha desplegat Fonts
        self.cursor_a("[[Idea")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.f.arbre.currentItem().data(0, ROL_VAULT).cami, self.vault / "Idea.md")
        self.cursor_a("[[Neus Roig")
        self.assertTrue(self.f.segueix_enllac())
        self.assertIs(self.f.arbre.currentItem().data(0, ROL_ELEMENT), self.f.element)

    def test_un_clic_a_l_arbre_hi_deixa_el_focus(self):
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)  # sense finestra activa, el focus no és de ningú
        self.f.ves_a_arbre()
        item = self.f._items[id(self.capitol("20-dolor-sit.md"))]
        self.app.processEvents()
        self.f.arbre.scrollToItem(item)
        rect = self.f.arbre.visualItemRect(item)
        # Dins de la part visible de la fila: a Windows el lateral pot ser més estret que la
        # fila (68 px de visor per 160 de fila) i un clic al centre cauria fora de l'arbre.
        on = QPoint((rect.left() + min(rect.right(), self.f.arbre.viewport().width() - 1)) // 2, rect.center().y())
        self.assertTrue(self.f.arbre.viewport().rect().contains(on))
        self.assertIs(self.f.arbre.itemAt(on), item)
        QTest.mouseClick(self.f.arbre.viewport(), Qt.MouseButton.LeftButton, pos=on)
        self.assertEqual(self.f.element.cami.name, "20-dolor-sit.md")
        self.assertTrue(self.f.arbre.hasFocus())
        QTest.keyClick(self.f.arbre, Qt.Key.Key_Down)  # ↓ continua per l'arbre
        self.f.obre_seleccionat()
        self.assertIsNot(self.f.arbre.currentItem(), item)
        self.f._item_activat(self.f.arbre.currentItem(), activat=True)  # Retorn: a escriure
        self.assertTrue(self.f.editor.hasFocus())

    def test_botons_enrere_i_endavant(self):
        enrere, endavant = self.f.accions["enrere"], self.f.accions["endavant"]
        self.assertFalse(enrere.isEnabled())  # encara no s'ha anat enlloc
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.f.obre_element(self.capitol("20-dolor-sit.md"))
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md"))
        self.assertTrue(enrere.isEnabled())
        self.assertFalse(endavant.isEnabled())
        menu = self.f.botons_barra["enrere"].menu()
        menu.aboutToShow.emit()
        self.assertEqual([a.text() for a in menu.actions()][:3], ["Dolor: sit amet", "Lorem ipsum", "Pròleg"])
        menu.actions()[2].trigger()  # tres passos d'un cop
        self.assertEqual(self.f.element.cami.name, "5-proleg.md")
        self.assertFalse(enrere.isEnabled())
        self.assertTrue(endavant.isEnabled())
        self.assertEqual([e.titol for e, _p in reversed(self.f._endavant)], ["Lorem ipsum", "Dolor: sit amet", "Idea"])
        endavant.trigger()
        self.assertEqual(self.f.element.cami.name, "10-lorem-ipsum.md")

    def test_enrere_i_endavant_a_la_barra_del_document(self):
        barra = self.f.barra_document
        enrere, endavant = self.f.accions["enrere"], self.f.accions["endavant"]
        b_enrere, b_endavant = barra.boto(enrere), barra.boto(endavant)
        capsa = barra._capsa
        # A l'esquerra del nom, en aquest ordre.
        self.assertLess(capsa.indexOf(b_enrere), capsa.indexOf(b_endavant))
        self.assertLess(capsa.indexOf(b_endavant), capsa.indexOf(barra.titol))
        # Prou grans per veure'ls bé: de la mida dels de la barra d'eines.
        self.assertGreaterEqual(b_enrere.iconSize().width(), 20)
        self.assertEqual(barra.boto(self.f.a_mostra_imatges).iconSize(), b_enrere.iconSize())
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.f.obre_element(self.capitol("20-dolor-sit.md"))
        self.assertTrue(b_enrere.isEnabled())
        self.assertFalse(b_endavant.isEnabled())
        b_enrere.menu().aboutToShow.emit()  # també amb la llista de l'historial
        self.assertEqual(b_enrere.menu().actions()[0].text(), "Lorem ipsum")
        b_enrere.click()
        self.assertEqual(self.f.element.cami.name, "10-lorem-ipsum.md")
        b_endavant.click()
        self.assertEqual(self.f.element.cami.name, "20-dolor-sit.md")

    def test_tanca_el_document_des_de_la_barra(self):
        barra = self.f.barra_document
        b_imatges, b_tanca = barra.boto(self.f.a_mostra_imatges), barra.boto(self.f.a_tanca_document)
        # A la dreta, després del d'imatges; només la icona.
        self.assertLess(barra._capsa.indexOf(b_imatges), barra._capsa.indexOf(b_tanca))
        self.assertEqual(b_tanca.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonIconOnly)
        # Només una creu (`tanca.svg`): a la barra d'eines no hi és.
        self.assertEqual(barra._icones[b_tanca], "tanca")
        self.assertEqual(b_tanca.toolTip(), self.f.a_tanca_document.toolTip())
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.assertFalse(b_tanca.isHidden())
        self.assertFalse(b_imatges.isHidden())
        b_tanca.click()
        self.assertIsNone(self.f.element)
        self.assertEqual(barra.titol.text(), "")
        # Sense document, ni tancar ni imatges; enrere i endavant, sí.
        self.assertTrue(b_tanca.isHidden())
        self.assertTrue(b_imatges.isHidden())
        self.assertFalse(barra.boto(self.f.accions["enrere"]).isHidden())
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.assertFalse(b_tanca.isHidden())

    def test_la_barra_espaiadora_obre_i_tanca_un_node(self):
        from noto.ui.arbre import ROL_GRUP
        g = next(self.f.arbre.topLevelItem(i) for i in range(self.f.arbre.topLevelItemCount())
                 if self.f.arbre.topLevelItem(i).data(0, ROL_GRUP) == "recerca")
        g.setExpanded(False)
        self.f.arbre.setCurrentItem(g)
        element = self.f.element
        QTest.keyClick(self.f.arbre, Qt.Key.Key_Space)
        self.assertTrue(g.isExpanded())
        fonts = next(g.child(i) for i in range(g.childCount()) if g.child(i).text(0) == "Fonts")
        self.f.arbre.setCurrentItem(fonts)
        QTest.keyClick(self.f.arbre, Qt.Key.Key_Space)
        self.assertTrue(fonts.isExpanded())  # una carpeta del vault: es llegeix
        self.assertIn("Llibre", [fonts.child(i).text(0) for i in range(fonts.childCount())])
        QTest.keyClick(self.f.arbre, Qt.Key.Key_Space)
        self.assertFalse(fonts.isExpanded())
        self.assertIs(self.f.element, element)  # no obre res


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class SeccionsINotesNoves(BaseFinestra):
    """Fase 4: `[[nota#secció]]`, `[[#secció]]`, `[[nota#^bloc]]` i crear la nota que falta (§19)."""

    def setUp(self):
        super().setUp()
        self.vault = self.tmp / "vault"
        (self.vault / "Fonts").mkdir(parents=True)
        (self.vault / "Fonts/Llibre.md").write_text(
            "# Llibre\n\nVeure [[#Notes]], [[Idea#Detall]], [[Idea#^clau]] i [[Nova]].\n\n"
            "## Notes\n\nAquí.\n", encoding="utf-8", newline="\n")
        (self.vault / "Idea.md").write_text(
            "Inici.\n\n## Detall\n\nUn paràgraf\nimportant ^clau\n", encoding="utf-8", newline="\n")
        self.f.obre_fora = lambda cami: True
        self.f.demana_vault = lambda: self.vault
        self.assertTrue(self.f.tria_vault())
        self.llibre = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.f.obre_element(self.llibre)
        self.preguntes = []
        self.f.pregunta_crea_nota = lambda nom, on: self.preguntes.append((nom, on)) or True

    def cursor_a(self, text, editor=None):
        editor = editor or self.f.editor
        cursor = editor.textCursor()
        cursor.setPosition(editor.text_cru().index(text) + 2)
        editor.setTextCursor(cursor)

    def linia_del_cursor(self, editor=None):
        return (editor or self.f.editor).textCursor().block().text()

    def test_seccio_d_una_altra_nota(self):
        self.cursor_a("[[Idea#Detall")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.f.element.cami.name, "Idea.md")
        self.assertEqual(self.linia_del_cursor(), "## Detall")

    def test_bloc(self):
        self.cursor_a("[[Idea#^clau")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.linia_del_cursor(), "Un paràgraf")

    def test_seccio_del_mateix_document_i_enrere(self):
        self.cursor_a("[[#Notes")
        posicio = self.f.editor.textCursor().position()
        self.assertTrue(self.f.segueix_enllac())
        self.assertIs(self.f.element, self.llibre)
        self.assertEqual(self.linia_del_cursor(), "## Notes")
        self.assertTrue(self.f.enrere())  # torna d'on s'ha saltat
        self.assertEqual(self.f.editor.textCursor().position(), posicio)

    def test_al_panell_de_consulta(self):
        self.cursor_a("[[Idea#Detall")
        enllac = self.f.editor.enllac_al_cursor()
        self.assertTrue(self.f.segueix_enllac(enllac, consulta=True))
        self.assertEqual(self.f.consulta.element.cami.name, "Idea.md")
        self.assertEqual(self.linia_del_cursor(self.f.consulta.editor), "## Detall")
        self.assertIs(self.f.element, self.llibre)
        # Un [[#secció]] del panell es queda al panell.
        self.f.consulta_element(self.llibre)
        self.cursor_a("[[#Notes", self.f.consulta.editor)
        enllac = self.f.consulta.editor.enllac_al_cursor()
        self.assertTrue(self.f.segueix_enllac(enllac, self.f.consulta.element, des_del_panell=True))
        self.assertEqual(self.linia_del_cursor(self.f.consulta.editor), "## Notes")

    def test_seccio_que_no_hi_es(self):
        self.f.editor.insertPlainText("[[Idea#No hi és]]")
        self.assertTrue(self.f.segueix_enllac())  # s'obre la nota igualment
        self.assertEqual(self.f.element.cami.name, "Idea.md")

    def test_crea_la_nota_que_falta_a_l_arrel(self):
        self.cursor_a("[[Nova")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.preguntes, [("Nova", "Nova.md (al vault)")])
        self.assertTrue((self.vault / "Nova.md").is_file())
        self.assertEqual(self.f.element.cami, self.vault / "Nova.md")
        from noto.ui.arbre import ROL_VAULT
        self.assertEqual(self.f.arbre.currentItem().data(0, ROL_VAULT).cami, self.vault / "Nova.md")

    def test_crea_on_diu_obsidian(self):
        (self.vault / ".obsidian").mkdir()
        (self.vault / ".obsidian/app.json").write_text('{"newFileLocation": "current"}', encoding="utf-8", newline="\n")
        self.cursor_a("[[Nova")
        self.assertTrue(self.f.segueix_enllac())
        self.assertTrue((self.vault / "Fonts/Nova.md").is_file())  # a la carpeta de la nota
        (self.vault / ".obsidian/app.json").write_text(
            '{"newFileLocation": "folder", "newFileFolderPath": "Entrada"}', encoding="utf-8", newline="\n")
        self.f.obre_element(self.llibre)
        self.f.editor.insertPlainText("[[Una altra]]")
        self.assertTrue(self.f.segueix_enllac())
        self.assertTrue((self.vault / "Entrada/Una altra.md").is_file())
        self.f.editor.insertPlainText("[[sub/Tercera]]")  # amb camí: des de l'arrel
        self.assertTrue(self.f.segueix_enllac())
        self.assertTrue((self.vault / "sub/Tercera.md").is_file())

    @unittest.skipIf(os.name == "nt", "els enllaços simbòlics a Windows demanen permisos")
    def test_crea_en_un_vault_per_enllac_simbolic(self):
        """El camí del vault no és el resolt (com els noms curts de Windows, RUNNER~1)."""
        enllac = self.tmp / "enllac-al-vault"
        enllac.symlink_to(self.vault, target_is_directory=True)
        self.f.demana_vault = lambda: enllac
        self.assertTrue(self.f.tria_vault())
        (self.vault / ".obsidian").mkdir()
        (self.vault / ".obsidian/app.json").write_text(
            '{"newFileLocation": "folder", "newFileFolderPath": "Entrada"}', encoding="utf-8", newline="\n")
        self.f.obre_element(self.f.nota_del_vault(enllac / "Fonts/Llibre.md"))
        self.f.editor.insertPlainText("[[Una altra]]")
        self.assertTrue(self.f.segueix_enllac())
        self.assertTrue((self.vault / "Entrada/Una altra.md").is_file())
        self.assertEqual(self.preguntes[-1], ("Una altra", "Entrada/Una altra.md (al vault)"))

    def test_no_es_crea(self):
        self.f.pregunta_crea_nota = lambda nom, on: False
        self.cursor_a("[[Nova")
        self.assertFalse(self.f.segueix_enllac())
        self.assertFalse((self.vault / "Nova.md").exists())
        self.f.pregunta_crea_nota = lambda nom, on: self.fail("no s'ha de preguntar")
        for dolent in ("[[a:b]]", "[[foto.png]]", "[[.amagada]]"):
            self.f.editor.insertPlainText(dolent)
            self.assertFalse(self.f.segueix_enllac(), dolent)

    def test_sense_vault_una_fitxa_del_projecte(self):
        self.f.obre_element(self.f.projecte.capitols[1])
        self.assertTrue(self.f.treu_vault())
        self.f.demana_grup = lambda grups, actual: "notes"
        self.f.editor.insertPlainText("[[Fitxa enllaçada]]")
        self.assertTrue(self.f.segueix_enllac())
        self.assertEqual(self.preguntes[-1], ("Fitxa enllaçada", "una fitxa del projecte"))
        self.assertEqual(self.f.element.titol, "Fitxa enllaçada")
        self.assertEqual(self.f.element.grup, "notes")


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class GestioDelVault(BaseFinestra):
    """Crear notes i retirar fitxers del vault des de l'arbre (§19)."""

    def setUp(self):
        super().setUp()
        self.vault = self.tmp / "vault"
        (self.vault / "Fonts").mkdir(parents=True)
        for relatiu in ("Fonts/Llibre.md", "Fonts/Article.pdf", "Idea.md"):
            (self.vault / relatiu).write_text("Text.\n", encoding="utf-8", newline="\n")
        self.f.obre_fora = lambda cami: True
        self.a_la_paperera = []
        self.f.paperera_del_sistema = self.paperera
        self.f.demana_vault = lambda: self.vault
        self.assertTrue(self.f.tria_vault())

    def paperera(self, cami):
        import shutil
        self.a_la_paperera.append(cami)
        shutil.rmtree(cami) if cami.is_dir() else cami.unlink()
        return True

    def item(self, relatiu):
        return self.f._item_del_vault(self.vault / relatiu)

    def accio_del_menu(self, relatiu, text):
        self.f.arbre.setCurrentItem(self.item(relatiu) if relatiu else self.grup())
        menu = self.f.menu_arbre()
        return next(a for a in menu.actions() if a.text().split("\t")[0] == text)

    def grup(self):
        from noto.ui.arbre import ROL_GRUP
        return next(self.f.arbre.topLevelItem(i) for i in range(self.f.arbre.topLevelItemCount())
                    if self.f.arbre.topLevelItem(i).data(0, ROL_GRUP) == "recerca")

    @staticmethod
    def textos(menu):
        """Les entrades del menú, amb «—» als separadors."""
        return ["—" if a.isSeparator() else a.text().split("\t")[0] for a in menu.actions()]

    def test_el_menu_va_per_conceptes(self):
        n = {id_: a.text() for id_, a in self.f.accions.items()}
        sistema = ["Mostra al &gestor de fitxers", "Obre un &terminal aquí"]
        crear = ["&Nota nova…", "Nota nova des de &plantilla", "&Carpeta nova…"]
        vista = [n["plega_tot"], n["desplega_tot"]]
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))
        self.assertEqual(self.textos(self.f.menu_arbre()), [
            "Obre a l'&editor", "&Veure", "—", "Me&ncions…", "Obre l'&històric de versions…", "—",
            *crear, "—", "Canvia el &nom…", "&Mou a…", "Cop&ia a…", "—",
            "&Porta al projecte…", "E&xporta el document…", "Pi (mode esclau)", "—", *sistema, "C&opia el camí", "—",
            "Mou a la pape&rera…"])
        self.f.arbre.setCurrentItem(self.item("Fonts"))
        self.assertEqual(self.textos(self.f.menu_arbre()), [
            *crear, "—", "Canvia el &nom…", "&Mou a…", "Cop&ia a…", "Carpeta de p&lantilles", "—", *sistema, "—",
            "Mou a la pape&rera…", "—", "Pleg&a-ho des d'aquí", "&Desplega-ho des d'aquí"])
        # L'arrel no canvia de nom ni es retira, i és l'única que té el vault del projecte i la vista.
        self.f.arbre.setCurrentItem(self.grup())
        self.assertEqual(self.textos(self.f.menu_arbre()), [
            *crear, "—", *sistema, "—", n["vault_recerca"], n["nou_vault"], n["treu_vault"], "—",
            n["tots_els_fitxers"], *vista])
        # Al projecte, el mateix ordre.
        manuscrit = self.f.arbre.manuscrit()
        self.f.arbre.setCurrentItem(manuscrit.child(0))
        self.assertEqual(self.textos(self.f.menu_arbre()), [  # el capítol obert: també es pot tancar
            "&Veure", n["tanca_document"], "—", "Me&ncions…", "Obre l'&històric de versions…", "—",
            n["nou_capitol"], n["escena_nova"], n["nova_fitxa"], "—",
            n["canvia_titol"], n["mou_amunt"], n["mou_avall"], "&Bloqueja el capítol", "—", "E&xporta el document…",
            "Pi (mode esclau)", "—",
            *sistema, "C&opia el camí", "—", n["retira"]])
        # Un grup no ofereix res del document obert.
        self.assertIsNotNone(self.f.element)
        self.f.arbre.setCurrentItem(manuscrit)
        textos = self.textos(self.f.menu_arbre())
        self.assertTrue(textos[2].startswith("Edita la plantilla"))
        self.assertEqual(textos[:2] + textos[3:], [
            n["nou_capitol"], n["nova_fitxa"], "—", n["compila"], "—", *sistema, "—", *vista])

    def test_plega_i_desplega_des_d_una_carpeta(self):
        for relatiu in ("Fonts/a/b/c", "Altres/x"):
            (self.vault / relatiu).mkdir(parents=True)
            (self.vault / relatiu / "Nota.md").write_text("x", encoding="utf-8", newline="")
        self.f._refresca_arbre()
        fonts, altres = self.item("Fonts"), self.item("Altres")
        fonts.setExpanded(False)
        altres.setExpanded(False)
        self.accio_del_menu("Fonts", "&Desplega-ho des d'aquí").trigger()  # també el que no s'havia llegit
        desplegades = lambda: {c.relative_to(self.vault).as_posix()  # noqa: E731
                               for c in self.f._carpetes_desplegades_vault() if c != self.vault}
        self.assertEqual(desplegades(), {"Fonts", "Fonts/a", "Fonts/a/b", "Fonts/a/b/c"})
        self.accio_del_menu("Fonts/a", "Pleg&a-ho des d'aquí").trigger()
        self.assertEqual(desplegades(), {"Fonts"})
        self.assertTrue(self.grup().isExpanded())
        self.item("Fonts/a").setExpanded(True)  # les de dins també han quedat plegades
        self.assertEqual(desplegades(), {"Fonts", "Fonts/a"})
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))  # una nota no en té
        self.assertNotIn("&Desplega-ho des d'aquí", self.textos(self.f.menu_arbre()))

    @unittest.skipIf(sys.platform == "win32", "els enllaços simbòlics demanen permisos a Windows")
    def test_desplega_amb_un_enllac_que_torna_enrere(self):
        (self.vault / "Fonts/volta").symlink_to(self.vault / "Fonts", target_is_directory=True)
        self.f._refresca_arbre()
        self.f.plega_carpeta_vault(self.vault / "Fonts", False)
        self.assertTrue(self.item("Fonts").isExpanded())
        self.assertFalse(self.item("Fonts/volta").isExpanded())

    def test_el_menu_d_una_escena(self):
        """El títol i la paperera serien del capítol sencer: des d'una escena no hi són."""
        manuscrit = self.f.arbre.manuscrit()
        escena = next(c.child(0) for c in map(manuscrit.child, range(manuscrit.childCount())) if c.childCount())
        self.f.arbre.setCurrentItem(escena)
        textos, n = self.textos(self.f.menu_arbre()), self.f.accions
        self.assertNotIn(n["canvia_titol"].text(), textos)
        self.assertNotIn(n["retira"].text(), textos)
        self.assertIn(n["mou_amunt"].text(), textos)

    def test_icones_del_menu(self):
        def amb_icona(item):
            self.f.arbre.setCurrentItem(item)
            return {a.text().split("\t")[0] for a in self.f.menu_arbre().actions() if not a.icon().isNull()}

        n = self.f.accions
        nota = amb_icona(self.item("Fonts/Llibre.md"))
        self.assertLessEqual({"&Veure", "Me&ncions…", "Obre l'&històric de versions…", "&Nota nova…", "&Carpeta nova…",
                              "Canvia el &nom…", "&Mou a…", "Cop&ia a…", "&Porta al projecte…", "E&xporta el document…",
                              "Mostra al &gestor de fitxers", "Obre un &terminal aquí", "C&opia el camí",
                              "Mou a la pape&rera…"}, nota)
        self.assertNotIn("Obre a l'&editor", nota)
        self.assertIn("&Obre amb el programa del sistema", amb_icona(self.item("Fonts/Article.pdf")))
        capitol = amb_icona(self.f.arbre.manuscrit().child(0))
        self.assertLessEqual({n[a].text() for a in ("tanca_document", "nou_capitol", "nova_fitxa", "canvia_titol",
                                                    "retira")}, capitol)

    def test_el_menu_de_l_arbre_amb_l_outliner(self):
        """Amb l'outliner a la vista, les accions del menú van sobre la fila de l'arbre."""
        capitols = self.f.projecte.capitols
        self.f.mostra_outliner(True)
        self.f.outliner.selecciona(capitols[0], None)
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(1))
        self.assertIs(self.f._element_seleccionat(), capitols[0])
        vistos = []

        class Menu:
            def exec(_, _posicio):
                vistos.append((self.f._element_seleccionat(), self.f._escena_seleccionada()))

            def deleteLater(_):
                pass

        self.f.menu_arbre = Menu
        self.f._menu_arbre(None)
        self.assertEqual(vistos, [(capitols[1], (capitols[1], None))])
        self.assertIs(self.f._element_seleccionat(), capitols[0])

    def test_copia_el_cami(self):
        def copia(text):
            menu = self.f.menu_arbre()
            submenu = submenus(menu)[next(a for a in menu.actions() if a.text() == "C&opia el camí")]
            next(a for a in submenu.actions() if a.text() == text).trigger()
            return QApplication.clipboard().text()

        nota = self.vault / "Fonts/Llibre.md"
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))
        self.assertEqual(copia("Des de la carpeta del &vault"), "Fonts/Llibre.md")
        self.assertEqual(copia("Des de l'arrel del &sistema"), str(nota))
        self.assertIn(str(nota), self.f.statusBar().currentMessage())
        capitol = self.f.projecte.capitols[0]
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(0))
        self.assertEqual(copia("Des de la carpeta del &projecte"),
                         capitol.cami.relative_to(self.f.projecte.arrel).as_posix())
        self.assertEqual(copia("Des de l'arrel del &sistema"), str(capitol.cami))
        for item in (self.item("Fonts"), self.item("Fonts/Article.pdf"), self.grup(), self.f.arbre.manuscrit()):
            self.f.arbre.setCurrentItem(item)  # només els .md
            self.assertNotIn("C&opia el camí", self.textos(self.f.menu_arbre()))

    def test_tanca_al_menu_de_l_arbre(self):
        tanca = self.f.a_tanca_document.text()
        hi_ha = lambda: self.textos(self.f.menu_arbre())  # noqa: E731
        self.f.obre_element(self.f.projecte.capitols[0])
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(1))  # un altre capítol: no
        self.assertNotIn(tanca, hi_ha())
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(0))  # el document obert
        self.assertEqual(hi_ha()[:2], ["&Veure", tanca])
        self.accio_del_menu("Fonts/Llibre.md", "Obre a l'&editor").trigger()  # una nota del vault oberta
        self.assertIn(tanca, hi_ha())
        self.f.arbre.setCurrentItem(self.item("Fonts"))
        self.assertNotIn(tanca, hi_ha())
        self.accio_del_menu("Fonts/Llibre.md", tanca).trigger()
        self.assertIsNone(self.f.element)
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))
        self.assertNotIn(tanca, hi_ha())

    def test_obre_un_terminal_aqui(self):
        oberts = []
        self.f.obre_terminal = oberts.append
        for relatiu, carpeta in (("Fonts/Llibre.md", "Fonts"), ("Fonts", "Fonts"), ("", "")):
            self.accio_del_menu(relatiu, "Obre un &terminal aquí").trigger()
            self.assertEqual(oberts[-1], self.vault / carpeta)
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(0))  # un capítol: la seva carpeta
        next(a for a in self.f.menu_arbre().actions() if a.text() == "Obre un &terminal aquí").trigger()
        self.assertEqual(oberts[-1], self.f.projecte.capitols[0].cami.parent)
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit())  # el grup: la carpeta manuscrit/
        next(a for a in self.f.menu_arbre().actions() if a.text() == "Obre un &terminal aquí").trigger()
        self.assertEqual(oberts[-1], self.f.projecte.arrel / "manuscrit")

    def test_mostra_al_gestor_de_fitxers(self):
        mostrats = []
        self.f.mostra_al_gestor = mostrats.append
        for relatiu in ("Fonts/Llibre.md", "Fonts", ""):  # el fitxer o la carpeta mateixos; el grup, el vault
            self.accio_del_menu(relatiu, "Mostra al &gestor de fitxers").trigger()
            self.assertEqual(mostrats[-1], self.vault / relatiu)
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit().child(0))  # un capítol: el seu fitxer
        next(a for a in self.f.menu_arbre().actions() if a.text() == "Mostra al &gestor de fitxers").trigger()
        self.assertEqual(mostrats[-1], self.f.projecte.capitols[0].cami)
        self.f.arbre.setCurrentItem(self.f.arbre.manuscrit())  # el grup: la carpeta manuscrit/
        next(a for a in self.f.menu_arbre().actions() if a.text() == "Mostra al &gestor de fitxers").trigger()
        self.assertEqual(mostrats[-1], self.f.projecte.arrel / "manuscrit")

    def test_el_gestor_de_fitxers_que_no_s_obre(self):
        from noto.ui import gestor_fitxers
        avisos = []
        from PySide6.QtWidgets import QMessageBox
        original_mostra, original_avis = gestor_fitxers.mostra, QMessageBox.warning
        gestor_fitxers.mostra = lambda cami: False
        QMessageBox.warning = lambda *a: avisos.append(a[2])
        try:
            self.assertFalse(self.f.mostra_al_gestor(self.vault / "Fonts/Llibre.md"))
            self.assertFalse(self.f.mostra_al_gestor(self.vault / "no-hi-es.md"))
        finally:
            gestor_fitxers.mostra, QMessageBox.warning = original_mostra, original_avis
        self.assertEqual(len(avisos), 2)
        self.assertIn("ja no hi és", avisos[1])

    def test_carpeta_nova(self):
        self.f.demana_titol = lambda *a, **k: "Lectures"
        self.accio_del_menu("Fonts/Article.pdf", "&Carpeta nova…").trigger()  # la carpeta del fitxer
        self.assertTrue((self.vault / "Fonts/Lectures").is_dir())
        self.assertEqual(self.f._entrada_vault(self.f.arbre.currentItem()).cami, self.vault / "Fonts/Lectures")
        self.f.demana_titol = lambda *a, **k: "Temes/Història"
        self.accio_del_menu(None, "&Carpeta nova…").trigger()  # el grup: a l'arrel, amb subcarpetes
        self.assertTrue((self.vault / "Temes/Història").is_dir())
        self.assertEqual(self.f._entrada_vault(self.f.arbre.currentItem()).cami, self.vault / "Temes/Història")
        # I es retira com qualsevol carpeta.
        self.accio_del_menu("Temes", "Mou a la pape&rera…").trigger()
        self.assertEqual(self.a_la_paperera, [self.vault / "Temes"])
        self.assertIsNone(self.item("Temes"))

    def test_carpeta_nova_amb_un_nom_que_no_val(self):
        from PySide6.QtWidgets import QMessageBox
        avisos, original = [], QMessageBox.warning
        QMessageBox.warning = lambda *a: avisos.append(a[2])
        try:
            for nom in ("fonts", "a:b", ".amagada", "Idea.md"):  # «fonts» i «Idea.md» ja hi són
                self.f.demana_titol = lambda *a, nom=nom, **k: nom
                self.assertIsNone(self.f.nova_carpeta_vault(self.vault), nom)
        finally:
            QMessageBox.warning = original
        self.assertEqual(len(avisos), 4)
        self.assertEqual(sorted(p.name for p in self.vault.iterdir()), ["Fonts", "Idea.md"])

    def test_el_terminal_que_no_arrenca(self):
        from noto.ui import terminal
        avisos = []
        from PySide6.QtWidgets import QMessageBox
        original_obre, original_avis = terminal.obre, QMessageBox.warning
        terminal.obre = lambda carpeta: False
        QMessageBox.warning = lambda *a: avisos.append(a[2])
        try:
            self.assertFalse(self.f.obre_terminal(self.vault / "Fonts"))
            self.assertFalse(self.f.obre_terminal(self.vault / "no-hi-es"))
        finally:
            terminal.obre, QMessageBox.warning = original_obre, original_avis
        self.assertEqual(len(avisos), 2)
        self.assertIn("ja no hi és", avisos[1])

    def test_retira_a_la_paperera_del_sistema(self):
        self.accio_del_menu("Fonts/Article.pdf", "Mou a la pape&rera…").trigger()
        self.assertEqual(self.a_la_paperera, [self.vault / "Fonts/Article.pdf"])
        self.assertIsNone(self.item("Fonts/Article.pdf"))
        self.assertIsNotNone(self.item("Fonts/Llibre.md"))

    def test_retira_a_trash_si_ho_diu_obsidian(self):
        (self.vault / ".obsidian").mkdir()
        (self.vault / ".obsidian/app.json").write_text('{"trashOption": "local"}', encoding="utf-8", newline="\n")
        (self.vault / ".trash").mkdir()
        (self.vault / ".trash/Idea.md").write_text("vella", encoding="utf-8", newline="\n")
        self.f.arbre.setCurrentItem(self.item("Idea.md"))
        self.assertTrue(self.f.retira_element())  # Supr
        self.assertEqual(self.a_la_paperera, [])
        self.assertFalse((self.vault / "Idea.md").exists())
        self.assertEqual((self.vault / ".trash/Idea-2.md").read_text(encoding="utf-8"), "Text.\n")

    def test_retira_la_nota_oberta(self):
        capitol = self.f.element
        nota = self.f.nota_del_vault(self.vault / "Fonts/Llibre.md")
        self.f.obre_element(nota)
        self.f.consulta_element(nota)
        QTest.keyClicks(self.f.editor, "Canvi. ")
        self.f.arbre.setCurrentItem(self.item("Fonts"))  # tota la carpeta
        self.assertTrue(self.f.retira_del_vault(self.f._entrada_vault(self.item("Fonts"))))
        self.assertEqual(self.a_la_paperera, [self.vault / "Fonts"])
        self.assertIs(self.f.element, capitol)  # torna al document d'abans
        self.assertIsNone(self.f.consulta.element)

    def cami_actual(self):
        return self.f._entrada_vault(self.f.arbre.currentItem()).cami

    def test_en_retirar_l_arbre_es_queda_a_la_carpeta(self):
        for nom in ("A.md", "B.md", "C.md"):
            (self.vault / "Fonts" / nom).write_text("x\n", encoding="utf-8", newline="\n")
        self.f.actualitza_arbre_vault()
        capitol = self.f.element
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/B.md"))
        self.f.arbre.setCurrentItem(self.item("Fonts/B.md"))
        self.f.arbre.setFocus()
        self.assertTrue(self.f.retira_element())
        self.assertIs(self.f.element, capitol)  # l'editor torna al d'abans; l'arbre, no
        self.assertEqual(self.cami_actual(), self.vault / "Fonts/C.md")
        self.assertIs(self.f.focusWidget(), self.f.arbre)
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))  # l'última: l'anterior
        self.assertTrue(self.f.retira_element())
        self.assertEqual(self.cami_actual(), self.vault / "Fonts/C.md")
        self.tria_files("Fonts/A.md", "Fonts/Article.pdf", "Fonts/C.md")  # queda buida: la carpeta
        self.assertTrue(self.f.retira_element())
        self.assertEqual(self.cami_actual(), self.vault / "Fonts")
        self.assertTrue(self.f.retira_element())
        self.assertEqual(self.cami_actual(), self.vault / "Idea.md")

    def test_no_es_retira_si_es_diu_que_no(self):
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
        self.assertFalse(self.f.retira_del_vault(self.f._entrada_vault(self.item("Idea.md"))))
        self.assertTrue((self.vault / "Idea.md").exists())

    def tria_files(self, *relatius):
        self.f.arbre.clearSelection()
        self.f.arbre.setCurrentItem(self.item(relatius[0]))
        for r in relatius[1:]:
            self.item(r).setSelected(True)

    def test_retira_diverses(self):
        capitol = self.f.element
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Fonts/Llibre.md"))
        preguntes = []
        self.f.pregunta_retira_del_vault = lambda text: preguntes.append(text) or len(preguntes) > 1
        self.tria_files("Idea.md", "Fonts", "Fonts/Article.pdf")
        accio = next(a for a in self.f.menu_arbre().actions() if a.text() == "Mou a la pape&rera…")
        accio.trigger()  # es diu que no
        self.assertEqual(self.a_la_paperera, [])
        accio.trigger()
        # La carpeta triada ja porta el que té a dins; una sola pregunta, amb els noms.
        self.assertEqual(self.a_la_paperera, [self.vault / "Fonts", self.vault / "Idea.md"])
        self.assertEqual(len(preguntes), 2)
        self.assertIn("2 elements", preguntes[1])
        self.assertIn("• Fonts/\n• Idea.md", preguntes[1])
        self.assertIsNone(self.item("Idea.md"))
        self.assertIs(self.f.element, capitol)  # la nota oberta hi era: torna al d'abans
        self.assertIn("S'han mogut 2 elements a la paperera del sistema.", self.f.statusBar().currentMessage())

    def test_supr_amb_diverses(self):
        self.tria_files("Idea.md", "Fonts/Article.pdf")
        self.assertTrue(self.f.retira_element())
        self.assertEqual(self.a_la_paperera, [self.vault / "Fonts/Article.pdf", self.vault / "Idea.md"])
        self.assertTrue((self.vault / "Fonts/Llibre.md").is_file())

    def test_retira_diverses_si_una_falla(self):
        def paperera(cami):
            if cami.name == "Article.pdf":
                raise OSError("ocupat")
            return self.paperera(cami)
        self.f.paperera_del_sistema = paperera
        avisos = []
        QMessageBox.warning = staticmethod(lambda *a, **k: avisos.append(a[2]))
        self.tria_files("Idea.md", "Fonts/Article.pdf")
        self.assertTrue(self.f.retira_element())
        self.assertEqual(self.a_la_paperera, [self.vault / "Idea.md"])  # les altres hi van
        self.assertEqual(avisos, ["Fonts/Article.pdf: ocupat"])
        self.assertIsNotNone(self.item("Fonts/Article.pdf"))

    def test_retira_diverses_sense_paperera_del_sistema(self):
        self.f.paperera_del_sistema = lambda cami: False
        self.tria_files("Idea.md", "Fonts/Article.pdf")
        self.assertTrue(self.f.retira_element())
        self.assertTrue((self.vault / ".trash/Idea.md").is_file())
        self.assertTrue((self.vault / ".trash/Article.pdf").is_file())
        self.assertIn(".trash/", self.f.statusBar().currentMessage())

    def test_la_pregunta_no_porta_tots_els_noms(self):
        text = self.f._text_retira_diverses([f"n{i}.md" for i in range(13)], "la paperera del sistema")
        self.assertIn("• n9.md", text)
        self.assertNotIn("n10.md", text)
        self.assertIn("… i 3 més", text)

    def test_nota_nova_a_la_carpeta(self):
        self.f.demana_titol = lambda *a, **k: "Apunts"
        self.accio_del_menu("Fonts/Article.pdf", "&Nota nova…").trigger()  # la carpeta del fitxer
        self.assertTrue((self.vault / "Fonts/Apunts.md").is_file())
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Apunts.md")
        self.assertEqual(self.f._entrada_vault(self.f.arbre.currentItem()).cami, self.vault / "Fonts/Apunts.md")
        self.f.demana_titol = lambda *a, **k: "Arrel.md"
        self.accio_del_menu(None, "&Nota nova…").trigger()  # el grup: a l'arrel; amb .md no se'n posa un altre
        self.assertTrue((self.vault / "Arrel.md").is_file())

    def test_ctrl_maj_n_dins_del_vault(self):
        self.f.demana_titol = lambda *a, **k: "Des de la drecera"
        self.f.arbre.setCurrentItem(self.item("Fonts"))
        self.f.accions["nova_fitxa"].trigger()
        self.assertTrue((self.vault / "Fonts/Des de la drecera.md").is_file())

    def test_nota_nova_amb_un_nom_que_no_val(self):
        for nom in ("idea", "a:b", ".amagada"):  # «idea» ja hi és (Idea.md)
            self.f.demana_titol = lambda *a, nom=nom, **k: nom
            self.assertIsNone(self.f.nova_nota_vault(self.vault), nom)
        self.assertEqual(sorted(p.name for p in self.vault.iterdir()), ["Fonts", "Idea.md"])

    def test_nota_nova_des_de_plantilla(self):
        """§19 bis: la carpeta de plantilles es tria al botó dret, i el submenú en llista les notes."""
        from noto.ui.vaults import Vaults
        plantilles = self.vault / "Plantilles"
        (plantilles / "Llibres").mkdir(parents=True)
        (plantilles / "Persona.md").write_text("---\ntitle: {{title}}\ncreada: {{data}}\n---\n\n# {{title}}\n\n",
                                               encoding="utf-8", newline="\n")
        (plantilles / "Llibres/Article.md").write_text("Article\n", encoding="utf-8", newline="\n")
        self.f._refresca_arbre()
        submenu = self.accio_del_menu("Fonts/Llibre.md", "Nota nova des de &plantilla")
        self.assertFalse(submenu.isEnabled())  # encara no hi ha carpeta de plantilles
        tria = self.accio_del_menu("Plantilles", "Carpeta de p&lantilles")
        self.assertFalse(tria.isChecked())
        tria.trigger()
        self.assertEqual(Vaults(self.f.vaults.cami).plantilles(self.f.projecte.arrel), "Plantilles")  # desat
        self.assertTrue(self.item("Plantilles").font(0).italic())
        self.assertTrue(self.accio_del_menu("Plantilles", "Carpeta de p&lantilles").isChecked())
        # Sense QAction.menu(), que a PySide6 6.8 invalida el submenú (finestra.submenus).
        self.f.arbre.setCurrentItem(self.item("Fonts/Llibre.md"))
        menu = self.f.menu_arbre()
        menus = submenus(menu)
        submenu = menus[next(a for a in menu.actions() if a.text() == "Nota nova des de &plantilla")]
        self.assertEqual(self.textos(submenu), ["Persona…", "Llibres"])
        llibres = menus[next(a for a in submenu.actions() if a.text() == "Llibres")]
        self.assertEqual(self.textos(llibres), ["Article…"])
        self.f.demana_titol = lambda *a, **k: "%Delft"
        next(a for a in submenu.actions() if a.text() == "Persona…").trigger()
        nova = self.vault / "Fonts/%Delft.md"
        from datetime import date
        self.assertEqual(nova.read_text(encoding="utf-8"), '---\ntitle: "%Delft"\ncreada: {}\n---\n\n'
                         "# %Delft\n\n".format(date.today().isoformat()))
        self.assertEqual(self.f.element.cami, nova)
        self.assertEqual(self.f.editor.textCursor().position(), len(self.f.editor.toPlainText()))
        # Tornar-la a triar la treu: cap carpeta de plantilles.
        self.accio_del_menu("Plantilles", "Carpeta de p&lantilles").trigger()
        self.assertEqual(self.f.vaults.plantilles(self.f.projecte.arrel), "")
        self.assertIsNone(self.f.carpeta_plantilles_vault())
        self.assertFalse(self.item("Plantilles").font(0).italic())

    def test_aplica_una_plantilla_a_la_nota_oberta(self):
        """§19 quater: les del vault; la capçalera se substitueix i el cos s'hi fusiona."""
        (self.vault / "Plantilles/Món").mkdir(parents=True)
        (self.vault / "Plantilles/Món/Persona.md").write_text(
            "---\ntipus: persona\ntags: []\n---\n\n# {{title}}\n\n## Fonts\n", encoding="utf-8", newline="\n")
        cami = self.vault / "Fonts/Carel.md"
        cami.write_text("---\ntags: [pintor]\n---\nPintor.\n", encoding="utf-8", newline="\n")
        self.f._refresca_arbre()
        self.f.posa_carpeta_plantilles(self.vault / "Plantilles")
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(cami)))
        menu = self.f.m_aplica_plantilla
        self.assertTrue(menu.isEnabled())
        self.f._omple_menu_aplica_plantilla()
        self.assertEqual(self.textos(menu), ["Món"])
        persona = submenus(menu)[menu.actions()[0]].actions()[0]
        self.assertEqual(persona.text(), "Persona")
        preguntes = []
        self.f.pregunta_aplica_plantilla = lambda nom, perduts: preguntes.append((nom, perduts))
        abans = self.f.editor.text_cru()
        persona.trigger()  # es diu que no
        self.assertEqual(self.f.editor.text_cru(), abans)
        self.assertEqual(preguntes, [("Persona", [("tags", "pintor")])])
        self.f.pregunta_aplica_plantilla = lambda *a: True
        persona.trigger()
        self.assertEqual(self.f.editor.text_cru(),
                         "---\ntipus: persona\ntags: []\n---\n\n# Carel\n\nPintor.\n\n## Fonts\n")
        self.f.editor.undo()  # un sol pas
        self.assertEqual(self.f.editor.text_cru(), abans)
        # Sobre una plantilla no n'hi ha.
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Plantilles/Món/Persona.md"))
        self.assertFalse(menu.isEnabled())

    def test_la_carpeta_de_plantilles_d_obsidian(self):
        (self.vault / ".obsidian").mkdir()
        (self.vault / ".obsidian/templates.json").write_text(
            '{"folder": "Plantilles", "dateFormat": "DD/MM/YYYY"}', encoding="utf-8", newline="\n")
        (self.vault / "Plantilles").mkdir()
        (self.vault / "Plantilles/Dia.md").write_text("{{date}}\n", encoding="utf-8", newline="\n")
        self.assertEqual(self.f.carpeta_plantilles_vault(), self.vault / "Plantilles")
        self.f.demana_titol = lambda *a, **k: "Avui"
        nota = self.f.nova_nota_vault(self.vault, plantilla=self.vault / "Plantilles/Dia.md")
        from datetime import date
        self.assertEqual(nota.cami.read_text(encoding="utf-8"), date.today().strftime("%d/%m/%Y") + "\n")
        # Un altre vault: torna a mirar el d'Obsidian (el que s'havia triat era de l'altre).
        self.f.vaults.posa_plantilles(self.f.projecte.arrel, "")
        self.assertIsNone(self.f.carpeta_plantilles_vault())
        altre = self.tmp / "altre"
        altre.mkdir()
        self.f.demana_vault = lambda: altre
        self.assertTrue(self.f.tria_vault())
        self.assertIsNone(self.f.vaults.plantilles(self.f.projecte.arrel))

    def test_la_nota_diaria_proposa_la_data_d_avui(self):
        from datetime import date
        (self.vault / "Plantilles").mkdir()
        dia, fet = self.vault / "Plantilles/Dia.md", self.vault / "Plantilles/Fet.md"
        dia.write_text("---\ntipus: diari\n---\n\n# {{title}}\n", encoding="utf-8", newline="\n")
        fet.write_text("---\ntipus: fet\n---\n", encoding="utf-8", newline="\n")
        proposats = []
        self.f.demana_titol = lambda _t, _e, valor="": proposats.append(valor) or valor or None
        nota = self.f.nova_nota_vault(self.vault, plantilla=dia)
        avui = date.today().isoformat()
        self.assertEqual(nota.cami, self.vault / f"{avui}.md")
        self.assertIn(f"\n# {avui}\n", nota.cami.read_text(encoding="utf-8"))
        self.assertIsNone(self.f.nova_nota_vault(self.vault, plantilla=fet))
        self.assertIsNone(self.f.nova_nota_vault(self.vault))
        self.assertEqual(proposats, [avui, "", ""])

    def test_les_plantilles_no_surten_a_la_cerca_ni_als_suggeriments(self):
        from noto.nucli import cerca_projecte as cp
        (self.vault / "Plantilles").mkdir()
        (self.vault / "Plantilles/Font.md").write_text("Text. #etiqueta [[Idea]]\n", encoding="utf-8", newline="\n")
        self.f.posa_carpeta_plantilles(self.vault / "Plantilles")
        camins = [c for c, _t in self.f._textos_per_cercar(cp.VAULT)]
        self.assertNotIn(self.vault / "Plantilles/Font.md", camins)
        self.assertIn(self.vault / "Idea.md", camins)
        self.assertIn(self.vault / "Plantilles/Font.md", [c for c, _t in self.f._textos_del_vault(None, plantilles=True)])
        candidats, _recents = self.f.suggeriments_enllac()
        self.assertNotIn("Font", [c.nom for c in candidats])
        self.assertIn("Idea", [c.nom for c in candidats])

    def test_la_cerca_al_vault_espera_la_preparacio(self):
        """Si la preparació no s'ha acabat, la cerca al vault ho diu i es fa quan s'acaba (§32);
        al projecte no cal esperar."""
        from unittest import mock
        from noto.nucli import cerca_projecte as cp
        from noto.ui import finestra as fin
        p = self.f.cerca_projecte
        self.assertFalse(self.f.preparacio_acabada())
        with mock.patch.object(fin, "ESPERA_PREPARACIO_MS", 0):
            self.f.mostra_cerca_projecte("text", ambit=cp.TOT)
            self.assertFalse(p.esperant)
            self.assertIsNotNone(p.resultat)
            self.f.mostra_cerca_projecte("text", ambit=cp.VAULT)
        self.assertTrue(p.esperant)
        self.assertIsNone(p.resultat)
        self.assertIn("preparant", p.resum.text())
        for _i in range(2000):
            if self.f.preparacio_acabada():
                break
            self.app.processEvents()
            QTest.qWait(1)
        self.assertFalse(p.esperant)
        self.assertEqual(sorted(d.clau.name for d in p.resultat.documents), ["Idea.md", "Llibre.md"])

    def test_cerca_al_vault(self):
        from noto.nucli import cerca_projecte as cp
        p = self.f.cerca_projecte
        self.assertGreaterEqual(p.ambit.findData(cp.VAULT), 0)
        nota = self.f.nota_del_vault(self.vault / "Idea.md")
        self.f.obre_element(nota)
        self.f.editor.insertPlainText("Paraulaúnica ")  # sense desar: també es troba
        p.ambit.setCurrentIndex(p.ambit.findData(cp.VAULT))
        p.comenca("paraulaunica")
        self.assertEqual([d.clau for d in p.resultat.documents], [self.vault / "Idea.md"])
        p.comenca("text")
        self.assertEqual(sorted(d.clau.name for d in p.resultat.documents), ["Idea.md", "Llibre.md"])
        # Mentre s'escriu, el vault no es torna a mirar fins al cap de `VIGENCIA_VAULT` segons;
        # tornar a començar la cerca, sí.
        (self.vault / "Nova.md").write_text("un text nou", encoding="utf-8", newline="\n")
        p.cerca.setText("text ")
        p._t_cerca.timeout.emit()
        self.assertNotIn("Nova.md", [d.clau.name for d in p.resultat.documents])
        p.comenca("text")
        self.assertIn("Nova.md", [d.clau.name for d in p.resultat.documents])
        (self.vault / "Nova.md").unlink()
        p.comenca("text")
        self.f.obre_element(self.f.projecte.capitols[0])
        llibre = next(d for d in p.resultat.documents if d.clau.name == "Llibre.md")
        self.assertTrue(self.f._obre_coincidencia(llibre.clau, "text", p.opcions(), 0, True))
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")
        self.assertEqual(self.f.editor.textCursor().selectedText().casefold(), "text")
        self.assertTrue(self.f.treu_vault())
        self.assertLess(p.ambit.findData(cp.VAULT), 0)


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class CarpetesUI(BaseVault):
    """Carpetes dinàmiques al lateral dret (§16 ter)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Fonts/Llibre.md").write_text("---\nany: 1650\nautor: Puig\n---\n# Llibre\n\nText.\n",
                                                    encoding="utf-8", newline="\n")
        (self.vault / "Idea.md").write_text("---\nautor: Roig\n---\nUna idea.\n", encoding="utf-8", newline="\n")
        self.tria()
        self.p = self.f.mostra_carpetes()

    def carpetes(self):
        return [(c.nom, c.total) for c in self.p.carpetes]

    def test_projecte_i_vault(self):
        from noto.nucli import cerca_projecte as cp
        self.assertEqual(self.f.dret.actual(), "carpetes")
        self.assertEqual(self.p.ambit.currentData(), cp.VAULT)  # amb vault, l'àmbit per defecte
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.TOT))
        self.p.posa_camp("estat")
        self.assertEqual([n for n, _t in self.carpetes()], ["corregint", "final", "revisat", "(sense valor)"])
        self.assertIn("3 carpetes", self.p.resum.text())
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.VAULT))
        self.assertFalse(self.p.escenes.isEnabled())
        self.assertIn("autor", [self.p.camp.itemText(i) for i in range(self.p.camp.count())])
        self.p.posa_camp("autor")
        self.assertEqual(self.carpetes(), [("Puig", 1), ("Roig", 1)])
        # Un clic a un document l'obre; un doble clic a la carpeta (Retorn), la cerca.
        puig = self.p.llista.topLevelItem(0)
        self.p._clic(puig.child(0))
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")
        self.p._tria(puig)
        self.assertEqual(self.f.cerca_projecte.cerca.text(), "autor=Puig")
        self.assertEqual([d.clau.name for d in self.f.cerca_projecte.resultat.documents], ["Llibre.md"])

    def test_nomes_els_de_la_cerca(self):
        from noto.nucli import cerca_projecte as cp
        self.assertFalse(self.p.nomes_cerca.isEnabled())
        self.f.mostra_cerca_projecte("Text", ambit=cp.VAULT)
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.VAULT))
        self.p.posa_camp("autor")
        self.assertTrue(self.p.nomes_cerca.isEnabled())
        self.p.nomes_cerca.setChecked(True)
        self.assertEqual(self.carpetes(), [("Puig", 1)])

    def test_escenes(self):
        from noto.nucli import cerca_projecte as cp
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.MANUSCRIT))
        self.p.escenes.setChecked(True)
        self.p.posa_camp("pov")
        self.assertEqual(self.carpetes()[:2], [("Anna", 2), ("Neus", 1)])
        anna = self.p.llista.topLevelItem(0)
        self.assertTrue(anna.child(1).text(0).endswith(" › Quis autem"))
        self.p._clic(anna.child(1))
        self.assertEqual(self.f.element.relatiu, "manuscrit/30-consectetur.md")
        linia = self.f.editor.textCursor().block().text()
        self.assertEqual(linia, "### Quis autem")
        # La carpeta, a la cerca per escenes.
        self.p._tria(anna)
        self.assertTrue(self.f.cerca_projecte.escenes.isChecked())
        self.assertEqual(self.f.cerca_projecte.cerca.text(), "pov=Anna")

    def test_en_tancar_el_projecte(self):
        self.p.posa_camp("estat")
        self.f.tanca_projecte()
        self.assertEqual(self.p.carpetes, [])
        self.assertLess(self.p.ambit.findData("vault"), 0)


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class TaulaUI(BaseVault):
    """La taula de resultats, al lloc de l'editor (§16 quater)."""

    def setUp(self):
        super().setUp()
        for nom, cap in (("Setge", "tipus: fet\ndata: 1625-06\nllocs: \"[[Breda]]\""),
                         ("Motí", "tipus: fet\ndata: 2 de maig de 1574\nllocs: Anvers"),
                         ("Llibre", "tipus: font\nautor: Puig, Joan")):
            (self.vault / f"{nom}.md").write_text(f"---\n{cap}\n---\nText.\n", encoding="utf-8", newline="\n")
        self.tria()
        self.f.show()
        self.f.a_taula.trigger()
        self.t = self.f.taula

    def files(self):
        return [f.titol for f in self.t.model.files]

    def fets(self):
        self.t.consulta.setText("tipus=fet")
        self.t.posa_columnes(["data", "llocs"])

    def test_consulta_columnes_i_ordre(self):
        from noto.nucli import cerca_projecte as cp
        self.assertTrue(self.f.taula_visible())
        self.assertEqual(self.t.ambit.currentData(), cp.VAULT)
        self.assertIn("tipus", self.t.noms_columnes())  # d'entrada, els camps més usats
        self.fets()
        self.assertEqual(sorted(self.files()), ["Motí", "Setge"])
        cap = self.t.vista.header()
        cap.setSortIndicator(1, Qt.SortOrder.AscendingOrder)  # com un clic
        self.assertEqual([f.valors for f in self.t.model.files], [["2 de maig de 1574", "Anvers"], ["1625-06", "Breda"]])
        cap.setSortIndicator(1, Qt.SortOrder.DescendingOrder)
        self.assertEqual(self.files(), ["Setge", "Motí"])
        cap.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.assertIsNone(self.t.ordre)
        self.t.consulta.setText("(tipus=fet")
        self.t.refes()
        self.assertIn("No s'entén", self.t.resum.text())
        self.assertEqual(self.files(), [])

    def test_arrossegar_una_columna(self):
        self.fets()
        self.t.posa_ordre("data")
        cap = self.t.vista.header()
        cap.resizeSection(1, 133)
        cap.moveSection(2, 1)
        self.t._columnes_mogudes()
        self.assertEqual(self.t.noms_columnes(), ["llocs", "data"])
        self.assertEqual([cap.logicalIndex(i) for i in range(3)], [0, 1, 2])
        self.assertEqual(cap.sectionSize(2), 133)  # l'amplada i l'ordre segueixen la columna
        self.assertEqual((cap.sortIndicatorSection(), self.files()), (2, ["Motí", "Setge"]))

    def test_obrir_i_tornar(self):
        self.fets()
        self.t.posa_ordre("data")
        self.t.vista.setCurrentIndex(self.t.model.index(1, 0))
        self.t._activa(self.t.model.index(1, 0))
        self.assertFalse(self.f.taula_visible())
        self.assertFalse(self.f.a_taula.isChecked())
        self.assertEqual(self.f.element.cami, self.vault / "Setge.md")
        # En tornar-hi, tot és on era, i el que s'ha escrit sense desar ja hi surt.
        text = self.f.editor.text_cru()
        self.f.editor.setPlainText(text.replace("1625-06", "1573"))
        self.f.a_taula.trigger()
        self.assertEqual(self.files(), ["Setge", "Motí"])
        self.assertEqual(self.t.fila_actual().titol, "Setge")
        # El mateix document, des de l'arbre: torna a l'editor.
        self.assertTrue(self.f.obre_seleccionat())
        self.assertFalse(self.f.taula_visible())

    def tria_fila(self, i):
        """Un clic a la fila `i`, i el temps d'espera de la vista prèvia."""
        r = self.t.vista.visualRect(self.t.model.index(i, 0))
        QTest.mouseClick(self.t.vista.viewport(), Qt.MouseButton.LeftButton, pos=r.center())
        if self.t._t_previa.isActive():
            self.t._t_previa.stop()
            self.t.previsualitza()

    def previa(self, activa=True):
        self.addCleanup(self.t.b_previa.setChecked, False)
        self.t.b_previa.setChecked(activa)

    def test_vista_previa(self):
        c = self.f.consulta
        self.fets()
        self.t.posa_ordre("data")  # Motí, Setge
        self.tria_fila(0)
        self.assertIsNone(c.element)  # sense el botó, triar no mostra res
        self.previa()
        self.assertEqual(c.element.cami, self.vault / "Motí.md")
        self.assertTrue(c.isVisible() and self.f.taula_visible())
        self.t.vista.setFocus()
        self.tria_fila(1)
        self.assertEqual(c.element.cami, self.vault / "Setge.md")
        self.assertTrue(self.f.taula_visible())
        self.assertFalse(c.isAncestorOf(QApplication.focusWidget()))
        # S'obre: el panell, amagat com era, i en tornar a la taula, la fila torna a ser-hi.
        self.t._activa(self.t.model.index(1, 0))
        self.assertFalse(c.isVisible() or self.f.a_consulta.isChecked())
        self.assertIsNone(c.element)
        self.f.tira_taula.b_torna.click()
        self.assertEqual(c.element.cami, self.vault / "Setge.md")
        self.assertTrue(c.isVisible())
        # Tancar el panell treu la vista prèvia.
        self.f.a_consulta.trigger()
        self.assertFalse(c.isVisible() or self.t.b_previa.isChecked())
        self.assertIsNone(self.f._previa)

    def test_vista_previa_torna_el_que_hi_havia(self):
        c = self.f.consulta
        llibre = self.f.nota_del_vault(self.vault / "Llibre.md")
        self.fets()
        self.t.posa_ordre("data")
        self.f.consulta_element(llibre)
        self.previa()
        self.tria_fila(1)
        self.assertEqual(c.element.cami, self.vault / "Setge.md")
        self.t.b_previa.setChecked(False)
        self.assertIs(c.element, llibre)
        self.assertTrue(c.isVisible())
        # El que es recorda en deixar el projecte és el de l'usuari, no la vista prèvia.
        self.t.b_previa.setChecked(True)
        self.assertIsNot(c.element, llibre)
        self.f._recorda_consulta()
        self.assertEqual(self.f.posicions.consulta(self.f.projecte.arrel)["relatiu"], "Llibre.md")
        # Si al panell s'ha anat a un altre document, s'hi queda.
        self.t.previsualitza()
        self.f.consulta_element(self.f.projecte.capitols[0])
        self.t.b_previa.setChecked(False)
        self.assertIs(c.element, self.f.projecte.capitols[0])
        # Una nota esborrada: es diu, sense cap diàleg.
        self.t.b_previa.setChecked(True)
        (self.vault / "Motí.md").unlink()
        self.tria_fila(0)
        self.assertEqual(c.element.cami, self.vault / "Setge.md")

    def test_vista_previa_un_sol_clic_no_obre(self):
        """Al KDE, un sol clic activa: amb la vista prèvia, només tria la fila."""
        self.fets()
        self.t.posa_ordre("data")
        self.previa()
        with mock.patch.object(self.t, "_clic_activa", return_value=True):
            index = self.t.model.index(1, 0)
            self.t._clicada(index)
            self.t._activada(index)
            self.assertTrue(self.f.taula_visible())
            self.t._activada(index)  # Retorn
            self.assertFalse(self.f.taula_visible())
            self.f.a_taula.trigger()
            self.t._doble_clic(index)
            self.assertFalse(self.f.taula_visible())

    def test_vista_previa_per_escenes(self):
        from noto.nucli import cerca_projecte as cp
        self.t.posa_ambit(cp.MANUSCRIT)
        self.t.escenes.setChecked(True)
        files = self.t.model.files
        i = next(i for i, (a, b) in enumerate(zip(files, files[1:])) if a.entrada.clau is b.entrada.clau)
        self.previa()
        cursors = []
        for k in (i, i + 1):
            self.t.vista.setCurrentIndex(self.t.model.index(k, 0))
            self.t.previsualitza()
            self.assertIs(self.f.consulta.element, files[k].entrada.clau)
            cursors.append(self.f.consulta.editor.textCursor().position())
        self.assertEqual(cursors, [files[k].entrada.posicio for k in (i, i + 1)])

    def test_tira_de_retorn(self):
        tira = self.f.tira_taula
        self.fets()
        self.t.posa_ordre("data")  # Motí, Setge
        self.assertFalse(tira.isVisible())
        self.t._activa(self.t.model.index(0, 0))
        self.assertTrue(tira.isVisible())
        self.assertIn("tipus=fet", tira.b_torna.text())
        self.assertEqual(tira.on.text(), "1 de 2")
        self.assertEqual((tira.b_anterior.isEnabled(), tira.b_seguent.isEnabled()), (False, True))
        tira.b_seguent.click()
        self.assertEqual(self.f.element.cami, self.vault / "Setge.md")
        self.assertEqual(tira.on.text(), "2 de 2")
        self.assertFalse(tira.b_seguent.isEnabled())
        # Un document que no és un resultat: només es pot tornar. Si es torna a un resultat, on és.
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Llibre.md")))
        self.assertTrue(tira.b_torna.isVisible())
        self.assertFalse(tira.on.isVisible() or tira.b_anterior.isVisible() or tira.b_seguent.isVisible())
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Setge.md")))
        self.assertTrue(tira.b_anterior.isVisible())
        # La taula, amb la fila de l'últim que s'ha obert, i sense tira.
        tira.b_torna.click()
        self.assertTrue(self.f.taula_visible())
        self.assertTrue(self.f.a_taula.isChecked())
        self.assertEqual(self.t.fila_actual().titol, "Setge")
        self.assertFalse(tira.activa)
        # La creu la treu i deixa el document.
        self.t._activa(self.t.model.index(0, 0))
        tira.b_treu.click()
        self.assertFalse(tira.isVisible())
        self.assertEqual(self.f.element.cami, self.vault / "Motí.md")

    def test_tira_resultats_que_canvien(self):
        from noto.nucli import vault as vlt
        tira = self.f.tira_taula
        self.fets()
        self.t.posa_ordre("data")
        self.t._activa(self.t.model.index(0, 0))
        # Deixa d'encaixar amb la consulta: continua sent un dels resultats.
        self.f.editor.setPlainText(self.f.editor.text_cru().replace("tipus: fet", "tipus: res"))
        self.assertEqual(tira.on.text(), "1 de 2")
        # Una nota moguda es troba on és ara; una d'esborrada se salta.
        (self.vault / "Sub").mkdir()
        self.assertTrue(self.f.mou_al_vault(vlt.Entrada(self.vault / "Setge.md", vlt.NOTA), self.vault / "Sub"))
        tira.b_seguent.click()
        self.assertEqual(self.f.element.cami, self.vault / "Sub" / "Setge.md")
        (self.vault / "Motí.md").unlink()
        tira.b_anterior.click()
        self.assertEqual(self.f.element.cami, self.vault / "Sub" / "Setge.md")
        self.assertFalse(tira.b_anterior.isEnabled())
        self.f.tanca_projecte()
        self.assertFalse(tira.activa)

    def test_tira_per_escenes(self):
        from noto.nucli import cerca_projecte as cp
        tira = self.f.tira_taula
        self.t.posa_ambit(cp.MANUSCRIT)
        self.t.escenes.setChecked(True)
        files = self.t.model.files
        i = next(i for i, (a, b) in enumerate(zip(files, files[1:])) if a.entrada.clau is b.entrada.clau)
        self.t._activa(self.t.model.index(i, 0))
        self.assertEqual(tira.on.text(), f"{i + 1} de {len(files)}")
        abans = self.f.editor.textCursor().position()
        tira.b_seguent.click()  # l'escena següent del mateix capítol
        self.assertEqual(tira.on.text(), f"{i + 2} de {len(files)}")
        self.assertGreater(self.f.editor.textCursor().position(), abans)
        # La concentració amaga la tira.
        self.f.a_concentracio.trigger()
        self.assertFalse(tira.isVisible())
        self.f.a_concentracio.trigger()
        self.assertTrue(tira.isVisible())

    def test_outliner_i_escapa(self):
        self.f.a_outliner.trigger()
        self.assertTrue(self.f.outliner_visible())
        self.assertFalse(self.f.a_taula.isChecked())
        self.f.a_taula.trigger()
        self.assertTrue(self.f.taula_visible())
        self.assertFalse(self.f.a_outliner.isChecked())
        self.t.consulta.setFocus()
        self.f._escapa()
        self.assertFalse(self.f.taula_visible())

    def test_desades(self):
        self.fets()
        self.t.posa_ordre("data", True)
        self.t.demana_nom_taula = lambda _p: "Fets"
        self.assertTrue(self.t.desa_taula())
        self.t.consulta.setText("")
        self.t.posa_columnes(["autor"])
        [desada] = self.t.desades()
        self.t.aplica_taula(desada)
        self.assertEqual(self.t.noms_columnes(), ["data", "llocs"])
        self.assertEqual(self.files(), ["Setge", "Motí"])
        self.t.pregunta_sobreescriu_taula = lambda _n: False
        self.assertFalse(self.t.desa_taula())
        self.assertEqual(self.f.posicions.consultes(self.f.projecte.arrel), [])  # són a part
        self.t.pregunta_suprimeix_taula = lambda _n: True
        self.assertTrue(self.t.suprimeix_desada("Fets"))
        self.assertEqual(self.t.desades(), [])

    def test_desades_per_seccions(self):
        from PySide6.QtWidgets import QMenu
        nivell = Qt.FindChildOption.FindDirectChildrenOnly
        self.t.pregunta_suprimeix_taula = lambda _n: True

        def menu():
            self.t._omple_desades()
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            return self.t.menu_desades

        def submenu(m, titol):
            [s] = [s for s in m.findChildren(QMenu, options=nivell) if s.title() == titol]
            return s

        def accio(m, text):
            [a] = [a for a in m.actions() if a.text() == text]
            return a
        self.fets()
        for nom in ("Tots", "/Biografies/Fabritius, Carel", "biografies/Carel && Co"):
            self.t.demana_nom_taula = lambda _p, n=nom.replace("&&", "&"): n
            self.assertTrue(self.t.desa_taula())
        self.assertEqual(self.t.nom_desada, "biografies/Carel & Co")
        self.assertEqual([t.nom for t in self.t.desades()][1], "Biografies/Fabritius, Carel")
        m = menu()
        m = menu()  # tornar-lo a omplir no hi deixa els submenús d'abans
        accio(m, "Tots")
        biografies = submenu(m, "Biografies")
        self.assertEqual([a.text() for a in biografies.actions()], ["Fabritius, Carel", "Carel && Co"])
        self.t.consulta.setText("tipus=font")
        accio(biografies, "Fabritius, Carel").trigger()
        self.assertEqual((self.t.consulta.text(), self.t.nom_desada), ("tipus=fet", "Biografies/Fabritius, Carel"))
        accio(submenu(submenu(menu(), "Suprimeix"), "Biografies"), "Fabritius, Carel").trigger()
        self.assertEqual([t.nom for t in self.t.desades()], ["Tots", "biografies/Carel & Co"])

    def test_nom_visible_al_resum(self):
        self.fets()
        self.assertEqual(self.t.resum.text(), "2 documents")
        self.t.demana_nom_taula = lambda _p: "/Fets/A <b> & C"
        self.t.pregunta_suprimeix_taula = lambda _n: True
        self.t.desa_taula()  # de seguida, sense tornar a cercar
        nom = "<b>Fets › A &lt;b&gt; &amp; C</b>"
        self.assertEqual(self.t.resum.text(), f"{nom} · 2 documents")
        self.t.posa_ordre("data")
        self.t.posa_columnes(["data"])  # troba el mateix: no és modificada
        self.assertEqual(self.t.resum.text(), f"{nom} · 2 documents")
        self.t.consulta.setText("tipus=font")
        self.t.refes()
        self.assertEqual(self.t.resum.text(), f"{nom} (modificada) · 1 document")
        [desada] = self.t.desades()
        self.t.aplica_taula(desada)
        self.assertEqual(self.t.resum.text(), f"{nom} · 2 documents")
        self.t.suprimeix_desada(desada.nom)
        self.assertEqual(self.t.resum.text(), "2 documents")
        self.t.aplica_taula(desada)  # el nom només hi és si encara és desada
        self.t.oblida()
        self.assertEqual(self.t.resum.text(), "")

    def test_demana_nom(self):
        from PySide6.QtWidgets import QInputDialog
        from noto.nucli import taula as tl
        from noto.ui import desades
        textos, vistos = iter(["Biografies/", " /Biografies / Carel ", None]), []

        def exec_(d):
            vistos.append(d.textValue())
            text = next(textos)
            if text is None:
                return QInputDialog.DialogCode.Rejected
            d.setTextValue(text)
            return QInputDialog.DialogCode.Accepted
        ja = [tl.TaulaDesada("Biografies/Anna", "", [])]
        with mock.patch.object(QInputDialog, "exec", exec_):
            # Només la secció: es torna a preguntar.
            self.assertEqual(desades.demana_nom(self.t, "Desa", "Nom:", "tipus=fet", ja), "Biografies/Carel")
            self.assertIsNone(desades.demana_nom(self.t, "Desa", "Nom:", "x", ja))
        self.assertEqual(vistos, ["tipus=fet", "Biografies/", "x"])

    def test_desades_amb_ambit(self):
        for carpeta in ("Fonts/sub", "Fets"):
            (self.vault / carpeta).mkdir(parents=True, exist_ok=True)
        self.fets()
        ambits = ["tot", "manuscrit", "fitxes", "vault", "carpeta:Fonts/sub", "carpeta:Fets"]
        for ambit in ambits:
            self.assertTrue(self.t.posa_ambit(ambit))
            self.t.demana_nom_taula = lambda _p, a=ambit: a
            self.assertTrue(self.t.desa_taula())
        for desada in self.t.desades() + self.t.desades()[::-1]:
            self.t.aplica_taula(desada)
            self.assertEqual(self.t.ambit.currentData(), desada.nom)
        self.t.aplica_taula(self.t.desades()[-1])
        self.assertEqual(self.t.ambit.currentText(), "A la carpeta «Fets»")

    def test_proposa_el_nom_de_la_desada(self):
        propostes = []
        self.t.demana_nom_taula = lambda p: propostes.append(p) or "Fets"
        self.t.pregunta_sobreescriu_taula = lambda _n: True
        self.t.pregunta_suprimeix_taula = lambda _n: True
        self.fets()
        self.t.desa_taula()
        self.t.consulta.setText("tipus=fet AND llocs=Breda")  # la mateixa, retocada
        self.t.desa_taula()
        self.assertEqual(propostes, ["tipus=fet", "Fets"])
        self.assertEqual([t.consulta for t in self.t.desades()], ["tipus=fet AND llocs=Breda"])

        def proposta():
            self.t.demana_nom_taula = lambda p: propostes.append(p)
            self.assertFalse(self.t.desa_taula())
            return propostes[-1]
        self.t.consulta.clear()
        self.t.consulta.setText("tipus=font")  # començada de nou
        self.assertEqual(proposta(), "tipus=font")
        [desada] = self.t.desades()
        self.t.aplica_taula(desada)
        self.assertEqual(proposta(), "Fets")
        self.t.posa_consulta("tipus=lloc", "vault", False)  # una altra, de la cerca
        self.assertEqual(proposta(), "tipus=lloc")
        self.t.aplica_taula(desada)
        self.t.suprimeix_desada("fets")
        self.assertEqual(proposta(), desada.consulta)
        self.t.aplica_taula(desada)
        self.t.oblida()
        self.assertEqual(proposta(), "")

    def test_desades_amb_amplades(self):
        self.fets()
        cap = self.t.vista.header()
        for i, amplada in enumerate((222, 133, 144)):
            cap.resizeSection(i, amplada)
        self.t.demana_nom_taula = lambda _p: "Fets"
        self.assertTrue(self.t.desa_taula())
        [desada] = self.t.desades()
        self.assertEqual(desada.amplades, {"": 222, "data": 133, "llocs": 144})
        # Amb la mateixa taula a la vista.
        cap.resizeSection(1, 200)
        self.t.aplica_taula(desada)
        self.assertEqual([cap.sectionSize(i) for i in range(3)], [222, 133, 144])
        # Des d'una altra, amb columnes comunes d'una altra amplada.
        self.t.posa_columnes(["llocs", "autor"])
        cap.resizeSection(0, 111)
        cap.resizeSection(1, 99)
        self.t.aplica_taula(desada)
        self.assertEqual([cap.sectionSize(i) for i in range(3)], [222, 133, 144])
        # Desada sense cap fila a la vista, conserva les que tenia.
        self.t.consulta.setText("tipus=res")
        self.t.refes()
        self.assertEqual(self.files(), [])
        self.assertEqual(self.t.actual().amplades, desada.amplades)
        # En canviar de projecte s'obliden, i la desada les torna a posar.
        self.t.oblida()
        self.assertNotIn("data", self.t._amplades)
        self.t.aplica_taula(desada)
        self.assertEqual([cap.sectionSize(i) for i in range(3)], [222, 133, 144])
        # Una taula d'abans, sense amplades, s'obre igualment.
        self.t.aplica_taula(type(desada)("Vella", "tipus=fet", ["data"]))
        self.assertEqual(cap.sectionSize(1), 133)

    def test_exporta_i_importa(self):
        from noto.nucli import taula as tl
        from noto.ui.taula import DialegExportaTaules
        self.assertFalse(self.t.exporta_taules())  # no n'hi ha cap
        fets, fonts = tl.TaulaDesada("Fets", "tipus=fet", ["data"], "vault"), tl.TaulaDesada("Fonts", "tipus=font", [])
        self.t.escriu_desades([fets.a_dict(), fonts.a_dict()])
        d = DialegExportaTaules(self.t.desades(), self.t)
        self.assertEqual(d.triades(), [fets, fonts])
        d.llista.item(1).setCheckState(Qt.CheckState.Unchecked)
        self.assertEqual(d.triades(), [fets])
        d.llista.item(0).setCheckState(Qt.CheckState.Unchecked)
        self.assertFalse(d.b_exporta.isEnabled())
        cami = self.vault.parent / "taules.json"
        self.t.demana_taules_per_exportar = lambda desades: desades[:1]
        self.t.demana_fitxer_per_exportar = lambda _t: cami
        self.assertTrue(self.t.exporta_taules())
        self.assertTrue(self.t.exporta_taules())  # el diàleg ja ha preguntat si se substitueix
        self.assertIn("taules.json", self.f.statusBar().currentMessage())

        self.t.demana_fitxer_per_importar = lambda: cami
        self.assertTrue(self.t.importa_taules())
        self.assertIn("ja hi eren", self.f.statusBar().currentMessage())
        self.t.escriu_desades([fonts.a_dict()])
        self.assertTrue(self.t.importa_taules())
        self.assertEqual(self.t.desades(), [fonts, fets])
        # Una de diferent amb el mateix nom: es pregunta.
        altra = tl.TaulaDesada("Fets", "tipus=fet AND llocs=Breda", ["data"])
        self.t.escriu_desades([altra.a_dict()])
        for resposta, noms in ((None, [altra]), (True, [fets])):
            self.t.pregunta_taules_repetides = lambda _n, r=resposta: r
            self.assertEqual(self.t.importa_taules(), resposta is not None)
            self.assertEqual(self.t.desades(), noms)
        self.t.escriu_desades([altra.a_dict()])
        self.t.pregunta_taules_repetides = lambda _n: False
        self.assertTrue(self.t.importa_taules())
        self.assertEqual([t.nom for t in self.t.desades()], ["Fets", "Fets (2)"])
        self.t.aplica_taula(self.t.desades()[1])
        self.assertEqual(sorted(self.files()), ["Motí", "Setge"])
        # Sense vault, es diu que n'hi ha que hi cerquen.
        self.t.posa_vault(None)
        self.t.importa_taules()
        self.assertIn("vault", self.f.statusBar().currentMessage())

        errors = []
        self.t.avisa_error = lambda _t, text: errors.append(text)
        for dades in (b"\xff\xfe", b"{}", b"res"):
            cami.write_bytes(dades)
            self.assertFalse(self.t.importa_taules())
        cami.unlink()
        self.assertFalse(self.t.importa_taules())
        self.t.demana_fitxer_per_exportar = lambda _t: cami.parent / "no-hi-es" / "x.json"
        self.assertFalse(self.t.exporta_taules())
        self.assertEqual(len(errors), 5)

    def test_escenes(self):
        from noto.nucli import cerca_projecte as cp
        self.assertFalse(self.t.escenes.isEnabled())
        self.t.ambit.setCurrentIndex(self.t.ambit.findData(cp.MANUSCRIT))
        self.t.escenes.setChecked(True)
        self.t.consulta.setText("pov=Anna")
        self.t.posa_columnes(["pov"])
        i = next(i for i, n in enumerate(self.files()) if n.endswith(" › Quis autem"))
        self.t._activa(self.t.model.index(i, 0))
        self.assertEqual(self.f.editor.textCursor().block().text(), "### Quis autem")

    def test_suggeriments_de_columna_amb_el_camp_buit(self):
        self.fets()
        entrada = self.t.columnes.entrada
        completador = entrada.completer()
        entrada.setFocus()
        QApplication.processEvents()
        self.assertFalse(completador.popup().isVisible())
        QTest.mouseClick(entrada, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        popup = completador.popup()
        self.assertTrue(popup.isVisible())
        noms = [popup.model().index(i, 0).data() for i in range(popup.model().rowCount())]
        self.assertIn("autor", noms)
        self.assertNotIn("data", noms)  # ja és una columna
        # Esc la tanca, i el focus que torna al camp no la torna a obrir; ↓ sí.
        QTest.keyClick(popup, Qt.Key.Key_Escape)
        QApplication.processEvents()
        self.assertFalse(popup.isVisible())
        self.assertTrue(self.f.taula_visible())  # Esc només tanca la llista
        QTest.keyClick(entrada, Qt.Key.Key_Down)
        self.assertTrue(popup.isVisible())
        i = next(i for i in range(popup.model().rowCount()) if popup.model().index(i, 0).data() == "autor")
        QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton,
                         pos=popup.visualRect(popup.model().index(i, 0)).center())
        QApplication.processEvents()
        self.assertEqual(self.t.noms_columnes(), ["data", "llocs", "autor"])
        self.assertEqual(entrada.text(), "")

    def test_de_la_cerca_a_la_taula_i_al_reves(self):
        from noto.nucli import cerca_projecte as cp
        c = self.f.cerca_projecte
        trobats = lambda: sorted(d.clau.stem for d in c.resultat.documents)  # noqa: E731
        self.assertFalse(self.t.b_cerca.isEnabled())
        self.assertFalse(c.b_taula.isEnabled())
        self.assertFalse(self.t.b_cerca.icon().isNull() or c.b_taula.icon().isNull())
        self.fets()
        c.paraula.setChecked(True)  # la taula no ho té: la cerca ha de donar el mateix
        c.dins = set()
        self.t.b_cerca.click()
        self.assertTrue(self.f.taula_visible())
        self.assertIs(self.f.esquerra.currentWidget(), c)
        self.assertEqual((c.cerca.text(), c.ambit.currentData(), c.dins), ("tipus=fet", cp.VAULT, None))
        self.assertFalse(c.paraula.isChecked())
        self.assertEqual(trobats(), sorted(self.files()))
        # I de la cerca a la taula, que conserva les columnes.
        self.f.a_taula.trigger()
        c.cerca.setText("tipus=fet AND llocs=Breda")
        c.b_taula.click()
        self.assertTrue(self.f.taula_visible())
        self.assertEqual((self.files(), self.t.noms_columnes()), (["Setge"], ["data", "llocs"]))
        # La cerca no té l'àmbit d'una carpeta: es diu.
        self.t.posa_ambit("carpeta:Fonts")
        self.t.refes()
        self.t.b_cerca.click()
        self.assertEqual(c.ambit.currentData(), cp.VAULT)
        self.assertIn("«Fonts»", self.f.statusBar().currentMessage())

    def test_a_la_carpeta(self):
        from noto.nucli import cerca_projecte as cp
        text = "---\ntipus: fet\n---\n"
        (self.vault / "Fonts/Dins.md").write_text(text, encoding="utf-8", newline="\n")
        (self.vault / "Fonts/sub/Endins.md").write_text(text, encoding="utf-8", newline="\n")
        self.t.refes(rellegeix=True)
        self.t.consulta.setText("tipus=fet")
        ambit = self.t.ambit
        tria = lambda: ambit.setCurrentIndex(ambit.findData("carpeta:"))  # noqa: E731
        self.t.demana_carpeta = lambda _a: None  # cancel·la: es queda on era
        tria()
        self.assertEqual(ambit.currentData(), cp.VAULT)
        self.t.demana_carpeta = lambda _a: self.vault / "Fonts"
        tria()
        self.assertEqual((ambit.currentData(), ambit.currentText()), ("carpeta:Fonts", "A la carpeta «Fonts»"))
        self.assertEqual(sorted(self.files()), ["Dins", "Endins"])
        self.t.demana_nom_taula = lambda _p: "Dins"
        self.t.desa_taula()
        demanada = []
        self.t.demana_carpeta = lambda a: demanada.append(a) or self.vault / "Fonts/sub"
        tria()
        self.assertEqual(demanada, [self.vault / "Fonts"])  # el diàleg comença a la d'ara
        self.assertEqual(self.files(), ["Endins"])
        self.assertLess(ambit.findData("carpeta:Fonts"), 0)
        # Una carpeta que canvia de nom: la triada i la de la taula desada la segueixen.
        self.f.pregunta_canvia_nom_amb_enllacos = lambda *_a, **_k: False
        (self.vault / "Fonts").rename(self.vault / "Llibres")
        self.f._segueix_al_vault(self.vault / "Fonts", self.vault / "Llibres")
        self.assertEqual(ambit.currentData(), "carpeta:Llibres/sub")
        self.t.aplica_taula(self.t.desades()[0])
        self.assertEqual(ambit.currentData(), "carpeta:Llibres")
        self.assertEqual(sorted(self.files()), ["Dins", "Endins"])
        # L'arrel és tot el vault; i una que ja no hi és, es diu.
        self.t.demana_carpeta = lambda _a: self.vault
        tria()
        self.assertEqual(ambit.currentData(), cp.VAULT)
        self.t.posa_ambit("carpeta:Enlloc")
        self.t.refes()
        self.assertIn("ja no és", self.t.resum.text())

    def test_treure_el_vault_i_tancar(self):
        from noto.nucli import cerca_projecte as cp
        self.fets()
        self.t.posa_ambit("carpeta:Fonts")
        self.f.treu_vault()
        self.assertEqual([self.t.ambit.itemData(i) for i in range(self.t.ambit.count())],
                         [cp.TOT, cp.MANUSCRIT, cp.FITXES])
        self.assertNotIn("Setge", self.files())
        self.f.tanca_projecte()
        self.assertFalse(self.f.taula_visible())
        self.assertFalse(self.f.a_taula.isEnabled())
        self.assertEqual((self.files(), self.t.consulta.text(), self.t.noms_columnes()), ([], "", []))


class ConsultesUI(BaseVault):
    """Consultes al panell de cerca a tot el projecte, sobretot al vault (§16 bis)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Fonts/Llibre.md").write_text("---\nany: 1650\nestat: llegit\n---\n# Llibre\n\nText de la nota.\n",
                                                    encoding="utf-8", newline="\n")
        (self.vault / "Idea.md").write_text("# Idea\n\nUna idea sense capçalera.\n", encoding="utf-8", newline="\n")
        self.tria()
        from noto.nucli import cerca_projecte as cp
        self.p = self.f.cerca_projecte
        self.f.mostra_cerca_projecte(ambit=cp.VAULT)

    def documents(self):
        return [d.clau.name for d in self.p.resultat.documents]

    def test_consulta_al_vault(self):
        self.p.comenca("any<1700 AND text")
        self.assertEqual(self.documents(), ["Llibre.md"])
        self.assertIn("2", self.p.resum.text())
        self.assertFalse(self.p.b_substitueix.isEnabled())
        self.p.primera(ves=True)
        self.assertEqual(self.f.element.cami, self.vault / "Fonts/Llibre.md")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "1650")
        self.assertNotEqual(self.f.barra_cerca.cerca.text(), "any<1700 AND text")  # no l'entén

    def test_document_sense_coincidencies(self):
        self.p.comenca("NOT estat:*")
        self.assertEqual(self.documents(), ["Idea.md"])
        doc = self.p.llista.topLevelItem(0)
        self.assertEqual((doc.text(0), doc.childCount()), ("Idea", 0))
        self.p.primera(ves=True)  # s'obre, sense res per seleccionar
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")
        self.assertFalse(self.f.editor.textCursor().hasSelection())

    def test_error(self):
        self.p.comenca("estat:* AND (")
        self.assertIsNotNone(self.p.resultat.error)
        self.assertIn("parèntesi", self.p.resum.text())
        self.assertEqual(self.p.llista.topLevelItemCount(), 0)

    def test_per_escenes(self):
        from noto.nucli import cerca_projecte as cp
        self.assertFalse(self.p.escenes.isEnabled())  # al vault no hi ha escenes
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.MANUSCRIT))
        self.assertTrue(self.p.escenes.isEnabled())
        self.p.escenes.setChecked(True)
        self.p.comenca("pov:Neus OR pov:Anna")
        capitol = next(self.p.llista.topLevelItem(i) for i in range(self.p.llista.topLevelItemCount())
                       if self.p.llista.topLevelItem(i).text(0).startswith("Lorem ipsum"))
        self.assertEqual([capitol.child(i).text(0) for i in range(capitol.childCount())],
                         ["### Dolor sit amet", "### Consectetur"])
        self.p._activa(capitol.child(1), ves=True)  # l'escena: la seva primera coincidència
        self.assertEqual(self.f.editor.textCursor().selectedText(), "### Consectetur")
        self.p._activa(capitol, ves=True)
        self.assertTrue(self.f.editor.textCursor().selectedText().startswith("<!-- pov: Neus"))

    def test_ordre(self):
        (self.vault / "Idea.md").write_text("---\nany: 1600\n---\nText.\n", encoding="utf-8", newline="\n")
        self.p.comenca("any:*")
        self.assertEqual(self.documents(), ["Llibre.md", "Idea.md"])  # l'ordre de l'arbre
        self.p.demana_camp_ordre = lambda: "any"
        self.p.ordre.setCurrentIndex(self.p.ordre.findData("camp:"))  # «Per un camp…»
        self.assertEqual(self.p.ordre.currentData(), "camp:any")
        self.assertEqual(self.documents(), ["Idea.md", "Llibre.md"])
        self.p.b_descendent.setChecked(True)
        self.assertEqual(self.documents(), ["Llibre.md", "Idea.md"])
        # Si no se'n dona cap, l'ordre no canvia.
        self.p.demana_camp_ordre = lambda: None
        self.p.ordre.setCurrentIndex(self.p.ordre.findData("camp:"))
        self.assertEqual(self.p.ordre.currentData(), "camp:any")
        from noto.nucli import cerca_projecte as cp
        self.p.ordre.setCurrentIndex(self.p.ordre.findData(cp.COINCIDENCIES))
        self.assertTrue(self.p.b_descendent.isChecked())  # de més a menys, d'entrada

    def test_aproximada_i_rellevancia(self):
        from noto.nucli import cerca_projecte as cp
        (self.vault / "Altra.md").write_text("Una nota, una nota i una nota.\n", encoding="utf-8", newline="\n")
        self.p.comenca("nots~")
        self.assertEqual(sorted(self.documents()), ["Altra.md", "Llibre.md"])
        self.assertFalse(self.p.b_substitueix.isEnabled())
        self.p.ordre.setCurrentIndex(self.p.ordre.findData(cp.RELLEVANCIA))
        self.assertTrue(self.p.b_descendent.isChecked())  # de més a menys
        self.assertEqual(self.documents()[0], "Altra.md")
        self.p.b_descendent.setChecked(False)
        self.assertEqual(self.documents()[0], "Llibre.md")

    def test_refina(self):
        self.p.comenca("nota OR idea")
        self.assertEqual(sorted(self.documents()), ["Idea.md", "Llibre.md"])
        self.p.comenca("estat:*")
        self.assertTrue(self.p.b_refina.isEnabled())
        self.p.refina()
        self.assertTrue(self.p._fila_dins.isVisibleTo(self.p))
        self.p.comenca("nota OR idea")
        self.assertEqual(self.documents(), ["Llibre.md"])  # només dins dels d'abans
        self.p.treu_refina()
        self.assertFalse(self.p._fila_dins.isVisibleTo(self.p))
        self.assertEqual(sorted(self.documents()), ["Idea.md", "Llibre.md"])
        self.p.comenca("res de res")
        self.assertFalse(self.p.b_refina.isEnabled())

    def test_proposa_el_nom_de_la_desada(self):
        propostes = []
        self.p.demana_nom_consulta = lambda p: propostes.append(p) or "Antics"
        self.p.pregunta_sobreescriu_consulta = lambda _n: True
        self.p.pregunta_suprimeix_consulta = lambda _n: True
        self.p.comenca("any<1700")
        self.p.desa_consulta()
        self.p.cerca.setText("any<1600")  # la mateixa, retocada
        self.p.desa_consulta()
        self.assertEqual(propostes, ["any<1700", "Antics"])
        self.assertEqual([c.consulta for c in self.p.desades()], ["any<1600"])

        def proposta():
            self.p.demana_nom_consulta = lambda p: propostes.append(p)
            self.assertFalse(self.p.desa_consulta())
            return propostes[-1]
        self.p.comenca("tag:rumor")  # una altra, des d'un altre panell
        self.assertEqual(proposta(), "tag:rumor")
        [desada] = self.p.desades()
        self.p.aplica_consulta(desada)
        self.assertEqual(proposta(), "Antics")
        self.p.cerca.clear()
        self.p.cerca.setText("estat:*")
        self.assertEqual(proposta(), "estat:*")
        self.p.aplica_consulta(desada)
        self.p.suprimeix_desada("antics")
        self.assertEqual(proposta(), "any<1600")

    def test_nom_visible_al_resum(self):
        self.p.comenca("any<1700")
        abans = self.p.resum.text()
        self.p.demana_nom_consulta = lambda _p: "Antics"
        self.p.desa_consulta()
        self.assertEqual(self.p.resum.text(), f"<b>Antics</b> · {abans}")
        self.p.accents.setChecked(True)
        self.assertIn("<b>Antics</b> (modificada) · ", self.p.resum.text())
        self.p.aplica_consulta(self.p.desades()[0])
        self.assertEqual(self.p.resum.text(), f"<b>Antics</b> · {abans}")
        self.p.comenca("res de res")
        self.assertNotIn("Antics", self.p.resum.text())

    def test_consultes_desades(self):
        from noto.nucli import cerca_projecte as cp
        self.p.paraula.setChecked(True)
        self.p.comenca("any<1700")
        self.p.demana_nom_consulta = lambda proposta: "Antics"
        self.assertTrue(self.p.desa_consulta())
        (c,) = self.p.desades()
        self.assertEqual((c.nom, c.consulta, c.ambit, c.paraula), ("Antics", "any<1700", cp.VAULT, True))
        # Es desen a posicions.json, per projecte.
        self.assertEqual(self.f.posicions.consultes(self.f.projecte.arrel)[0]["nom"], "Antics")
        # El mateix nom: pregunta abans de substituir-la.
        self.p.comenca("estat:*")
        preguntes = []
        self.p.pregunta_sobreescriu_consulta = lambda nom: preguntes.append(nom) or False
        self.assertFalse(self.p.desa_consulta())
        self.assertEqual((preguntes, self.p.desades()[0].consulta), (["Antics"], "any<1700"))
        # Tornar-hi: el text, l'àmbit, les opcions, i es torna a cercar.
        self.p.paraula.setChecked(False)
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.TOT))
        self.p.aplica_consulta(self.p.desades()[0])
        self.assertEqual((self.p.cerca.text(), self.p.ambit.currentData()), ("any<1700", cp.VAULT))
        self.assertTrue(self.p.paraula.isChecked())
        self.assertEqual(self.documents(), ["Llibre.md"])
        # El menú: desar, les desades i suprimir-ne.
        self.p._omple_desades()
        textos = [a.text() for a in self.p.menu_desades.actions() if a.text()]
        self.assertIn("Antics", textos)
        self.p.pregunta_suprimeix_consulta = lambda nom: True
        self.assertTrue(self.p.suprimeix_desada("antics"))
        self.assertEqual(self.p.desades(), [])
        self.assertEqual(self.f.posicions.consultes(self.f.projecte.arrel), [])

    def test_al_projecte(self):
        from noto.nucli import cerca_projecte as cp
        self.p.ambit.setCurrentIndex(self.p.ambit.findData(cp.TOT))
        self.p.comenca("estat:* -pov:anna")
        self.assertEqual([d.clau.relatiu for d in self.p.resultat.documents],
                         ["manuscrit/5-proleg.md", "manuscrit/20-dolor-sit.md", "manuscrit/30-consectetur.md"])


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class IdeesUI(BaseFinestra):
    """Idea nova (Ctrl+Alt+I) i el menú contextual amb el text seleccionat (`01 - Format.md`, §20)."""

    def setUp(self):
        super().setUp()
        self.proposades = []
        self.resposta = lambda idea: idea

        def demana(idea):
            self.proposades.append(idea)
            return self.resposta(idea)

        self.f.demana_idea = demana
        self.f.show()

    def selecciona(self, editor, text):
        inici = editor.toPlainText().index(text)
        cursor = editor.textCursor()
        cursor.setPosition(inici)
        cursor.setPosition(inici + len(text), QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)

    def idees(self):
        return sorted((self.projecte / "idees").glob("*.md"))

    def test_idea_amb_la_seleccio_del_capitol(self):
        capitol = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(capitol)
        self.f.editor.setFocus()
        self.selecciona(self.f.editor, "Duis aute irure dolor")
        abans = capitol.cami.read_bytes()

        def escriu(idea):
            idea.text = "Que la Neus ho sàpiga"
            return idea
        self.resposta = escriu
        fitxa = self.f.nova_idea()
        idea = self.proposades[0]
        self.assertEqual((idea.font, idea.cita), ("[[Lorem ipsum#Consectetur]]", "Duis aute irure dolor"))
        self.assertEqual(self.idees(), [fitxa.cami])
        text = fitxa.cami.read_text(encoding="utf-8")
        self.assertIn('font: "[[Lorem ipsum#Consectetur]]"\nutilitzada: no\n', text)
        self.assertIn("\nQue la Neus ho sàpiga\n\n> Duis aute irure dolor\n", text)
        # Es continua al capítol, que no s'ha tocat, i la idea és a l'arbre.
        self.assertIs(self.f.element, capitol)
        self.assertEqual(capitol.cami.read_bytes(), abans)
        self.assertIn(id(fitxa), self.f._items)
        self.assertIn("idees/", self.f.statusBar().currentMessage())

    def test_cerca_a_internet(self):
        from PySide6.QtCore import QPoint
        oberts = []
        self.f.obre_url = lambda url: oberts.append(url) or True
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))

        def submenu(e):
            menu = e.menu_contextual(QPoint(5, 5))
            menus = submenus(menu)
            for a in menu.actions():
                if a in menus and a.text() == "Cerca a &Internet":
                    return {b.text(): b for b in menus[a].actions()}
            return None
        e = self.f.editor
        self.assertIsNone(submenu(e))  # sense selecció, no hi és
        self.selecciona(e, "Duis aute irure")
        accions = submenu(e)
        self.assertEqual(list(accions)[:2], ["DuckDuckGo", "Google"])
        accions["DuckDuckGo"].trigger()
        self.assertEqual(oberts, ["https://duckduckgo.com/?q=Duis%20aute%20irure"])
        # Al panell de consulta, també; amb els cercadors de les preferències.
        self.f.prefs.cercadors = "Meu & cia = https://x.example/?q=%s\nmal = res"
        self.assertTrue(self.f.consulta_element(self.capitol("10-lorem-ipsum.md")))
        self.selecciona(self.f.consulta.editor, "Ut enim")
        accions = submenu(self.f.consulta.editor)
        self.assertEqual(list(accions), ["Meu && cia"])
        accions["Meu && cia"].trigger()
        self.assertEqual(oberts[-1], "https://x.example/?q=Ut%20enim")
        self.f.prefs.cercadors = ""  # cap cercador: no hi ha submenú
        self.assertIsNone(submenu(self.f.consulta.editor))

    def test_enllacos_de_fora_a_l_editor(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        oberts = []
        self.f.obre_url = lambda url: oberts.append(url) or True
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        e = self.f.editor
        cursor = e.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText("\n\nVegeu [la web](https://web.example/) o https://nua.example/x.\n")
        e.setTextCursor(cursor)
        QTest.qWait(20)

        def punt(editor, text, despres=1):
            c = editor.textCursor()
            c.setPosition(editor.toPlainText().index(text) + despres)
            return editor.cursorRect(c).center()

        def textos(editor, text, despres=1):
            return [a.text() for a in editor.menu_contextual(punt(editor, text, despres)).actions()]
        self.assertEqual(textos(e, "la web")[:2], ["&Obre l'enllaç al navegador", "Copia l'&adreça de l'enllaç"])
        self.assertNotIn("&Obre l'enllaç al navegador", textos(e, "Vegeu"))
        self.assertNotIn("&Obre l'enllaç al navegador", textos(e, "/x.", 2))  # el punt final, no
        menu = e.menu_contextual(punt(e, "nua.example"))
        menu.actions()[1].trigger()
        self.assertEqual(QApplication.clipboard().text(), "https://nua.example/x")
        menu.actions()[0].trigger()
        self.assertEqual(oberts, ["https://nua.example/x"])
        # Ctrl+clic, com un `[[…]]`; el cursor no es mou.
        abans = e.textCursor().position()
        QTest.mouseClick(e.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier,
                         punt(e, "la web"))
        self.assertEqual(oberts[-1], "https://web.example/")
        self.assertEqual(e.textCursor().position(), abans)
        # Al panell de consulta, també.
        self.assertTrue(self.f.consulta_element(self.capitol("10-lorem-ipsum.md")))
        c = self.f.consulta.editor
        c.setPlainText("https://panell.example/\n\n" + c.toPlainText())
        self.assertEqual(c.url_a(QTextCursor(c.document())), "https://panell.example/")
        c.url_seguit.emit("https://panell.example/")
        self.assertEqual(oberts[-1], "https://panell.example/")

    def test_cancel_lar_no_escriu_res(self):
        self.resposta = lambda idea: None
        abans = self.bytes_()
        self.assertIsNone(self.f.nova_idea())
        self.assertEqual(self.bytes_(), abans)

    def test_menu_contextual_amb_seleccio(self):
        e = self.f.editor
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))

        def menu():
            return {a.text(): a for a in e.menu_contextual(QPoint(5, 5)).actions()}
        # Sense selecció, també: la idea va sense cita ni font (s'escriu el llibre, no s'hi llegeix).
        self.resposta = lambda idea: setattr(idea, "text", "Una idea") or idea
        cursor = e.textCursor()
        cursor.setPosition(e.toPlainText().index("Duis aute"))
        e.setTextCursor(cursor)
        self.assertNotIn("Crea una &idea amb aquest text…", menu())
        menu()["Crea una &idea…"].trigger()
        self.assertEqual((self.proposades[0].cita, self.proposades[0].font), ("", ""))
        self.selecciona(e, "Ut enim ad minim veniam")
        self.assertNotIn("Crea una &idea…", menu())
        menu()["Crea una &idea amb aquest text…"].trigger()
        self.assertEqual(self.proposades[1].cita, "Ut enim ad minim veniam")
        self.assertEqual(self.proposades[1].font, "[[Lorem ipsum#Dolor sit amet]]")
        self.assertEqual(len(self.idees()), 2)
        # Sense projecte, no hi és.
        self.assertTrue(self.f.tanca_projecte())
        self.assertNotIn("Crea una &idea…", menu())

    def test_al_menu_edita(self):
        menus = submenus(self.f.menuBar())
        edita = next(menus[a] for a in self.f.menuBar().actions() if a.text() == "&Edita")
        textos = [a.text().replace("&", "") for a in edita.actions() if not a.isSeparator()]
        # Al submenú Recerca, amb la cita del PDF, entre els submenús Cerca i Escriptura.
        self.assertEqual(textos[textos.index("Recerca") - 1:textos.index("Recerca") + 2],
                         ["Cerca", "Recerca", "Escriptura"])
        recerca = next(menus[a] for a in edita.actions() if a.text().replace("&", "") == "Recerca")
        self.assertEqual([a.objectName() for a in recerca.actions() if not a.isSeparator()],
                         ["nova_idea", "cita_a_la_nota", "enllac_a_la_nota", "retalla_zona", "punt_de_llibre"])

    def test_des_del_panell_de_consulta(self):
        anna = next(f for f in self.f.projecte.fitxes if f.cami.name == "anna-puig.md")
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.f.consulta_element(anna)
        self.selecciona(self.f.consulta.editor, "Germana de")
        self.f.consulta.editor.idea_demanada.emit()
        idea = self.proposades[0]
        self.assertEqual((idea.font, idea.cita), ("[[Anna Puig]]", "Germana de"))
        # Amb el focus al panell, Ctrl+Alt+I també agafa el que s'hi llegeix.
        self.f.consulta.editor.setFocus()
        self.app.processEvents()
        self.f.accions["nova_idea"].trigger()
        self.assertEqual(self.proposades[1].font, "[[Anna Puig]]")
        self.assertEqual(len(self.idees()), 2)

    def test_des_de_la_lectura(self):
        from noto.nucli import gestio
        lectura = self.f.consulta.lectura
        self.f.consulta.posa_lectura(True)

        def idea_amb(element, text):
            self.f.consulta_element(element)
            lectura.setTextCursor(lectura.document().find(text))
            menu = {a.text(): a for a in lectura.menu_contextual(QPoint(5, 5)).actions()}
            menu["Crea una &idea amb aquest text…"].trigger()
            return self.proposades[-1].font, self.proposades[-1].cita
        # La lectura d'un capítol no té els títols de les escenes (§24).
        self.assertEqual(idea_amb(self.capitol("10-lorem-ipsum.md"), "Duis aute irure dolor"),
                         ("[[Lorem ipsum]]", "Duis aute irure dolor"))
        fitxa = gestio.nova_fitxa(self.f.projecte, "notes", "Delft", cos={"text": "Abans\n\n## El port\n\nHi ha barques"})
        self.assertEqual(idea_amb(fitxa, "Abans"), ("[[Delft]]", "Abans"))
        self.assertEqual(idea_amb(fitxa, "barques"), ("[[Delft#El port]]", "barques"))

    def test_sense_projecte_no_fa_res(self):
        self.assertTrue(self.f.tanca_projecte())
        self.assertFalse(self.f.accions["nova_idea"].isEnabled())
        self.assertIsNone(self.f.nova_idea())
        self.assertEqual(self.proposades, [])

    def test_dialeg(self):
        from noto.nucli.idees import Idea
        from noto.ui.idees import DialegIdea
        d = DialegIdea(Idea(font="[[F.pdf#page=3|F, p. 1]]"))
        self.assertFalse(d.b_desa.isEnabled())  # buida, no es pot desar
        self.assertEqual(d.e_font.text(), "F, p. 1")  # es llegeix; es desa l'enllaç sencer
        d.e_text.setPlainText("Una idea nova")
        self.assertTrue(d.b_desa.isEnabled())
        self.assertEqual(d.e_titol.placeholderText(), "Una idea nova")
        d.e_etiquetes.setText("a, , b ")
        idea = d.idea()
        self.assertEqual((idea.text, idea.font, idea.etiquetes, idea.titol), ("Una idea nova", "[[F.pdf#page=3|F, p. 1]]", ["a", "b"], ""))
        d.e_font.setText("Un altre llibre")
        self.assertEqual(d.idea().font, "Un altre llibre")


@unittest.skipIf(FinestraPrincipal is None, "cal PySide6")
class PortarAlProjecte(BaseVault):
    """Portar una nota del vault al projecte: una còpia, sense enllaços (`01 - Format.md`, §22)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Persones").mkdir()
        (self.vault / "Persones/Roig, Neus.md").write_text(
            "---\naliases: [La Neus]\n---\n# Roig, Neus\n\nFilla de [[Anna Puig|l'Anna]].\n\n![[retrat.jpg]]\n",
            encoding="utf-8", newline="\n")
        self.tria()
        self.demanats = []
        self.resposta = None  # el que es contesta al diàleg

        def demana(relatiu, grups, grup, titol, fragment=False):
            self.demanats.append((relatiu, grup, titol, [g for g, _n in grups]))
            return self.resposta or (grup, titol)

        self.f.demana_portar = demana
        self.preguntes = []
        self.contesta = "nova"
        self.f.pregunta_ja_portada = lambda e, mateixa, pot: self.preguntes.append((e.relatiu, mateixa, pot)) or self.contesta

    def entrada(self, relatiu):
        from noto.nucli import vault as vlt
        cami = self.vault / relatiu
        return vlt.Entrada(cami, vlt.tipus_de(cami))

    def test_una_persona_es_torna_un_personatge(self):
        fitxa = self.f.porta_al_projecte(self.entrada("Persones/Roig, Neus.md"))
        self.assertIsNotNone(fitxa)
        relatiu, grup, titol, grups = self.demanats[0]
        self.assertEqual((relatiu, grup, titol), ("Persones/Roig, Neus.md", "personatges", "Neus Roig"))
        self.assertEqual(grups[0], "manuscrit")
        self.assertNotIn("recerca", grups)
        self.assertIn("llocs", grups)
        self.assertEqual(self.preguntes, [("personatges/neus-roig.md", False, True)])  # el projecte ja en té una
        self.assertEqual(fitxa.relatiu, "personatges/neus-roig-2.md")
        self.assertIs(self.f.element, fitxa)  # s'obre
        text = self.f.editor.text_cru()
        self.assertIn("origen: Persones/Roig, Neus.md\n", text)
        self.assertIn("alies: [La Neus]", text)
        self.assertTrue(text.endswith("Filla de l'Anna.\n\n(imatge: retrat.jpg)\n"))
        self.assertNotIn("[[", text)
        # La nota del vault no canvia.
        self.assertTrue((self.vault / "Persones/Roig, Neus.md").read_text(encoding="utf-8").startswith("---\naliases"))
        # La segona vegada, la mateixa nota: s'hi pot afegir el text, i es pot desfer.
        self.contesta = "afegeix"
        self.f.obre_element(self.f.projecte.capitols[0])
        self.assertIs(self.f.porta_al_projecte(self.entrada("Persones/Roig, Neus.md")), fitxa)
        self.assertEqual(self.preguntes[-1], ("personatges/neus-roig-2.md", True, True))
        self.assertIs(self.f.element, fitxa)
        self.assertEqual(self.f.editor.text_cru(), text + "\nFilla de l'Anna.\n\n(imatge: retrat.jpg)\n")
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), text)

    def test_cancel_lar(self):
        self.f.demana_portar = lambda *a: None
        abans = len(self.f.projecte.grups["personatges"])
        self.assertIsNone(self.f.porta_al_projecte(self.entrada("Persones/Roig, Neus.md")))
        self.contesta = None
        self.f.demana_portar = lambda r, g, grup, t, fragment=False: (grup, t)
        self.assertIsNone(self.f.porta_al_projecte(self.entrada("Persones/Roig, Neus.md")))  # ja n'hi ha una
        self.assertEqual(len(self.f.projecte.grups["personatges"]), abans)

    def test_un_capitol_i_el_grup_es_recorda(self):
        self.resposta = ("manuscrit", "El llibre")
        abans = len(self.f.projecte.capitols)
        capitol = self.f.porta_al_projecte(self.entrada("Fonts/Llibre.md"))
        self.assertEqual(self.demanats[0][1], "notes")  # «Fonts» no és cap grup
        self.assertIs(self.f.projecte.capitols[-1], capitol)
        self.assertEqual(len(self.f.projecte.capitols), abans + 1)
        self.assertTrue(self.f.editor.text_cru().endswith("Text de la nota.\n"))
        self.resposta = None
        self.contesta = None
        self.f.porta_al_projecte(self.entrada("Fonts/Llibre.md"))
        self.assertEqual(self.demanats[1][1], "manuscrit")  # el de l'última vegada per a «Fonts»
        self.assertEqual(self.preguntes[-1], (capitol.relatiu, True, False))  # a un capítol no s'hi afegeix

    def test_menu_i_arrossegar(self):
        menu = QMenu()
        self.f._menu_vault(menu, self.entrada("Persones/Roig, Neus.md"))
        self.assertIn("&Porta al projecte…", [a.text() for a in menu.actions()])
        exporta = next(a for a in menu.actions() if a.text() == "E&xporta el document…")
        from noto.nucli import compilacio as comp
        desti = self.tmp / "neus.md"
        demanat = []
        self.f.demana_exportacio = lambda e: demanat.append(e) or (comp.Opcions(), desti)
        exporta.trigger()
        self.assertEqual([e.cami.name for e in demanat], ["Roig, Neus.md"])
        self.assertTrue(desti.exists())
        menu = QMenu()
        self.f._menu_vault(menu, self.entrada("Fonts/sub/foto.png"))
        self.assertNotIn("&Porta al projecte…", [a.text() for a in menu.actions()])
        self.assertNotIn("E&xporta el document…", [a.text() for a in menu.actions()])
        # Arrossegar la nota sobre un grup del projecte (o una fitxa del grup) la hi porta.
        from noto.ui.arbre import ROL_GRUP
        arbre = self.f.arbre
        persones = self.fill(self.grup_recerca(), "Persones")
        persones.setExpanded(True)
        nota = self.fill(persones, "Roig, Neus")
        llocs = next(arbre.topLevelItem(i) for i in range(arbre.topLevelItemCount())
                     if arbre.topLevelItem(i).data(0, ROL_GRUP) == "llocs")
        self.assertEqual(arbre.grup_per_portar(nota, llocs), "llocs")
        self.assertEqual(arbre.grup_per_portar(nota, llocs.child(0)), "llocs")
        self.assertIsNone(arbre.grup_per_portar(nota, self.grup_recerca()))  # dins del vault, es mou
        self.assertIsNone(arbre.grup_per_portar(persones, llocs))  # una carpeta no
        fonts = self.fill(self.grup_recerca(), "Fonts")
        fonts.setExpanded(True)
        self.assertIsNone(arbre.grup_per_portar(self.fill(fonts, "Article.pdf"), llocs))  # un PDF no
        self.assertEqual(arbre.grup_per_portar(nota, arbre.manuscrit()), "\0manuscrit")
        arbre.vault_portat.emit(self.f._entrada_vault(nota), "\0manuscrit")  # com dropEvent
        self.assertEqual(self.demanats[-1][1], "manuscrit")
        self.assertEqual(self.f.element.grup, "manuscrit")

    def test_dialeg(self):
        from noto.ui.portar import DialegPortar
        d = DialegPortar("Persones/Roig, Neus.md", self.f._grups_per_portar(), "personatges", "Neus Roig", self.f)
        self.assertEqual(d.tria(), ("personatges", "Neus Roig"))
        d.c_grup.setCurrentIndex(0)
        d.e_titol.setEditText("  La   Neus ")
        self.assertEqual(d.tria(), ("manuscrit", "La Neus"))
        d.e_titol.setEditText(" ")
        self.assertFalse(d.b_porta.isEnabled())
        d.deleteLater()

    def test_el_desti_es_marca(self):
        from noto.ui.arbre import ROL_GRUP
        arbre = self.f.arbre
        self.f.resize(1000, 900)
        self.f.show()
        llocs = next(arbre.topLevelItem(i) for i in range(arbre.topLevelItemCount())
                     if arbre.topLevelItem(i).data(0, ROL_GRUP) == "llocs")
        llocs.setExpanded(True)
        self.app.processEvents()
        arbre._marca_desti(llocs)
        rect = arbre.rectangle_desti()
        # El grup sencer: la seva fila i les de les fitxes.
        self.assertEqual(rect.top(), arbre.visualItemRect(llocs).top())
        self.assertEqual(rect.bottom(), arbre.visualItemRect(llocs.child(llocs.childCount() - 1)).bottom())
        imatge = arbre.viewport().grab().toImage()
        color = arbre.palette().color(arbre.palette().ColorRole.Highlight).name()
        dpr = imatge.devicePixelRatio()
        self.assertEqual(imatge.pixelColor(round(rect.center().x() * dpr), round((rect.top() + 1) * dpr)).name(), color)
        llocs.setExpanded(False)
        self.assertEqual(arbre.rectangle_desti().height(), arbre.visualItemRect(llocs).height())
        arbre._acaba_arrossegar()
        self.assertIsNone(arbre.rectangle_desti())
        self.assertTrue(arbre.showDropIndicator())
        # Arrossegant la nota per sobre d'una fitxa del grup, el destí és el grup.
        from PySide6.QtCore import QPointF
        persones = self.fill(self.grup_recerca(), "Persones")
        persones.setExpanded(True)
        llocs.setExpanded(True)
        self.app.processEvents()
        arbre.setCurrentItem(self.fill(persones, "Roig, Neus"))

        class Event:
            def __init__(self, item):
                self.pos = QPointF(arbre.visualItemRect(item).center())

            def source(self):
                return arbre

            def position(self):
                return self.pos

        self.assertIs(arbre._item_desti(Event(llocs.child(0))), llocs)
        self.assertIs(arbre._item_desti(Event(arbre.manuscrit())), arbre.manuscrit())

    def selecciona(self, editor, text):
        cursor = editor.textCursor()
        inici = editor.toPlainText().index(text)
        cursor.setPosition(inici)
        cursor.setPosition(inici + len(text), cursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)

    def test_un_fragment(self):
        nota = self.f.nota_del_vault(self.vault / "Persones/Roig, Neus.md")
        self.assertTrue(self.f.obre_element(nota))
        ed = self.f.editor
        # Sense selecció, o en un document del projecte, el menú no ho ofereix.
        textos = lambda e: [a.text() for a in e.menu_contextual(e.rect().center()).actions()]
        self.assertNotIn("&Porta la selecció al projecte…", textos(ed))
        self.selecciona(ed, "Filla de [[Anna Puig|l'Anna]].")
        self.assertIn("&Porta la selecció al projecte…", textos(ed))
        self.resposta = ("notes", "Família Roig")
        fitxa = self.f.porta_seleccio()
        self.assertEqual(self.demanats[-1][:3], ("Persones/Roig, Neus.md", "personatges", "Neus Roig"))
        self.assertIs(self.f.element, nota)  # no s'obre: es continua on s'era
        text = fitxa.cami.read_text(encoding="utf-8")
        self.assertIn("origen: Persones/Roig, Neus.md\n", text)
        self.assertTrue(text.endswith("# Família Roig\n\nFilla de l'Anna.\n"))
        # Amb el títol d'una fitxa que ja hi és, s'hi afegeix al final (al disc: no és oberta).
        self.selecciona(ed, "![[retrat.jpg]]")
        self.assertIs(self.f.porta_seleccio(), fitxa)
        self.assertEqual(fitxa.cami.read_text(encoding="utf-8"), text + "\n(imatge: retrat.jpg)\n")
        self.assertEqual(self.preguntes, [])  # no es pregunta: el diàleg ja ho diu
        # Des del panell de consulta, amb la fitxa oberta a l'editor: s'hi afegeix allà i es pot desfer.
        self.assertTrue(self.f.consulta_element(nota))
        self.assertTrue(self.f.obre_element(fitxa))
        abans = self.f.editor.text_cru()
        self.selecciona(self.f.consulta.editor, "Filla de")
        self.assertIn("&Porta la selecció al projecte…", textos(self.f.consulta.editor))
        self.assertIs(self.f.porta_seleccio(consulta=True), fitxa)
        self.assertEqual(self.f.editor.text_cru(), abans + "\nFilla de\n")
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), abans)
        self.assertNotIn("&Porta la selecció al projecte…", textos(self.f.editor))  # una fitxa del projecte

    def test_dialeg_d_un_fragment(self):
        from noto.ui.portar import DialegPortar
        d = DialegPortar("Persones/Roig, Neus.md", self.f._grups_per_portar(), "personatges", "neus  roig", self.f,
                         fitxes={"personatges": ["Neus Roig", "Anna Puig"]}, fragment=True)
        self.assertEqual([d.e_titol.itemText(i) for i in range(d.e_titol.count())], ["Neus Roig", "Anna Puig"])
        self.assertEqual(d.avis.text(), "S'afegirà al final de «Neus Roig».")
        d.e_titol.setEditText("Neus Roig i família")
        self.assertEqual(d.avis.text(), "Es farà una fitxa nova.")
        d.c_grup.setCurrentIndex(d.c_grup.findData("llocs"))
        self.assertEqual(d.e_titol.count(), 0)
        self.assertEqual(d.e_titol.currentText(), "Neus Roig i família")  # el títol escrit es queda
        d.c_grup.setCurrentIndex(0)
        self.assertEqual(d.avis.text(), "Es farà un capítol nou.")
        d.deleteLater()


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class DesplacamentSincronitzat(BaseFinestra):
    """El mateix document a l'editor i al panell de consulta es desplacen junts (§24)."""

    def prepara(self):
        cami = self.projecte / "manuscrit" / "10-lorem-ipsum.md"
        paraules = ["lorem", "**ipsum**", "dolor", "[[Anna Puig]]", "sit", "amet"]
        pars = [f"Paràgraf {i}: " + " ".join(paraules[(i * 7 + j) % 6] for j in range(50)) for i in range(120)]
        cami.write_text(cami.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + "\n\n".join(pars) + "\n",
                        encoding="utf-8", newline="\n")

    def setUp(self):
        super().setUp()
        self.f.resize(1300, 800)
        self.f.show()
        self.c = next(c for c in self.f.projecte.capitols if c.cami.name == "10-lorem-ipsum.md")
        self.f.obre_element(self.c)

    def dalt(self, vista):
        """El número del paràgraf que la vista té a dalt de tot."""
        import re
        text = vista.cursorForPosition(QPoint(5, 8)).block().text()
        trobat = re.match(r"Paràgraf (\d+)", text)
        return int(trobat.group(1)) if trobat else None

    def mou(self, vista, proporcio):
        barra = vista.verticalScrollBar()
        barra.setValue(int(barra.maximum() * proporcio))
        self.espera()

    def espera(self):
        """Després d'obrir o d'escriure, el panell segueix l'editor quan s'atura (`_t_sincronia`)."""
        QApplication.processEvents()
        if self.f._t_sincronia.isActive():
            QTest.qWait(self.f._t_sincronia.interval() + 50)

    def comprova(self, lectura):
        self.f._posa_mode_lectura(lectura)
        self.f.consulta_element(self.c)
        QApplication.processEvents()
        panell = self.f.consulta._vista_de_text()
        for proporcio in (0.25, 0.5, 0.8):
            self.mou(self.f.editor, proporcio)
            self.assertIsNotNone(self.dalt(self.f.editor))
            self.assertEqual(self.dalt(panell), self.dalt(self.f.editor))
        # Des del panell, quan l'usuari hi és (el teclat o el ratolí).
        panell.setFocus()
        self.mou(panell, 0.4)
        self.assertEqual(self.dalt(self.f.editor), self.dalt(panell))

    def test_en_mode_text(self):
        self.comprova(lectura=False)

    def test_en_mode_lectura(self):
        self.comprova(lectura=True)

    def test_mentre_s_escriu_quan_s_atura(self):
        """Escriure canvia l'editor: no es refà l'índex a cada desplaçament, sinó en aturar-se."""
        self.f.consulta_element(self.c)
        self.mou(self.f.editor, 0.3)
        self.f.editor.textCursor().insertText("x")
        barra = self.f.editor.verticalScrollBar()
        barra.setValue(int(barra.maximum() * 0.6))
        QApplication.processEvents()
        self.assertTrue(self.f._t_sincronia.isActive())
        self.espera()
        self.assertEqual(self.dalt(self.f.consulta._vista_de_text()), self.dalt(self.f.editor))

    def test_es_pot_desactivar(self):
        boto = self.f.consulta.botons["sincronitza_consulta"]
        self.f.consulta_element(self.c)
        self.assertTrue(boto.isVisibleTo(self.f.consulta))
        self.assertIn("es desplacen junts", self.f.a_sincronia.toolTip())
        self.f.a_sincronia.trigger()
        self.mou(self.f.editor, 0.6)
        self.assertNotEqual(self.dalt(self.f.consulta._vista_de_text()), self.dalt(self.f.editor))
        self.f.a_sincronia.trigger()  # en tornar-la a marcar, el panell va on és l'editor
        self.espera()
        self.assertEqual(self.dalt(self.f.consulta._vista_de_text()), self.dalt(self.f.editor))

    def test_nomes_amb_el_mateix_document(self):
        altre = next(c for c in self.f.projecte.capitols if c is not self.c)
        self.f.consulta_element(altre)
        QApplication.processEvents()
        self.assertFalse(self.f.consulta.botons["sincronitza_consulta"].isVisibleTo(self.f.consulta))
        abans = self.f.consulta.editor.verticalScrollBar().value()
        self.mou(self.f.editor, 0.5)
        self.assertEqual(self.f.consulta.editor.verticalScrollBar().value(), abans)

    def test_el_panell_no_arrossega_l_editor_si_no_hi_es_l_usuari(self):
        self.f.consulta_element(self.c)
        QApplication.processEvents()
        self.f.editor.setFocus()
        abans = self.f.editor.verticalScrollBar().value()
        self.mou(self.f.consulta._vista_de_text(), 0.7)  # com un refresc del fitxer
        self.assertEqual(self.f.editor.verticalScrollBar().value(), abans)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class PosicionsAmbEmojis(BaseFinestra):
    """Qt compta en UTF-16 i Python en caràcters: amb un emoji davant (dues posicions), cada acció ha
    de fer el mateix que amb un signe que n'ocupa una (✅)."""

    UNA = "\u2705"
    EMOJIS = ("\U0001f534", "\U0001f534\U0001f7e0\U0001f534")

    def igual(self, text, accio):
        """`text` té `@` (on va el signe o l'emoji) i `|` (el cursor); `accio` rep l'editor. El
        resultat, amb el cursor marcat i l'emoji altra vegada `@`, no ha de dependre de quin és."""
        resultats = []
        for signe in (self.UNA, *self.EMOJIS):
            e = self.f.editor
            cru = text.replace("@", signe)
            abans, *mig, despres = cru.split("|")
            e.posa_text(abans + "".join(mig) + despres)

            def qt(t):
                return len(t.encode("utf-16-le")) // 2
            c = e.textCursor()
            c.setPosition(qt(abans))
            c.setPosition(qt(abans + "".join(mig)), QTextCursor.MoveMode.KeepAnchor)
            e.setTextCursor(c)
            accio(e)
            c = e.textCursor()
            cru = e.text_cru().encode("utf-16-le")
            a, b = 2 * c.selectionStart(), 2 * c.selectionEnd()
            trams = [t.decode("utf-16-le") for t in (cru[:a], cru[a:b], cru[b:])]
            resultats.append("|".join(trams).replace(signe, "@"))
        for r in resultats[1:]:
            self.assertEqual(r, resultats[0], text)
        return resultats[0].replace("||", "|")

    def tecles(self, text):
        return lambda e: QTest.keyClicks(e, text)

    def tecla(self, tecla, mod=Qt.KeyboardModifier.NoModifier):
        return lambda e: QTest.keyClick(e, tecla, mod)

    def test_negreta_i_cursiva(self):
        self.assertEqual(self.igual("@ |mot| @ fi", lambda e: e.commuta_format("**")), "@ **|mot|** @ fi")
        self.assertEqual(self.igual("@ m|ot fi", lambda e: e.commuta_format("*")), "@ *|mot|* fi")
        self.assertEqual(self.igual("@ **|mot|** fi", lambda e: e.commuta_format("**")), "@ |mot| fi")
        self.assertEqual(self.igual("a |b @ c| d", lambda e: e.commuta_format("**")), "a **|b @ c|** d")

    def test_llistes(self):
        self.assertIn("  - @ un dos", self.igual("- a\n- @ un| dos\n- @ tres", self.tecla(Qt.Key.Key_Tab)).replace("|", ""))
        self.igual("1. @ un| dos\n2. @ tres", self.tecla(Qt.Key.Key_Return))
        self.igual("- @ un|", self.tecla(Qt.Key.Key_Return))
        self.igual("- |@ un", self.tecla(Qt.Key.Key_Backspace))
        self.igual("- a\n  - @ un| dos", self.tecla(Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier))

    def test_retorn_enllac_i_tipografia(self):
        self.igual("@@ u|n", self.tecla(Qt.Key.Key_Return))
        self.igual("@@ |u", self.tecla(Qt.Key.Key_Return))
        self.assertEqual(self.igual("@ | fi", self.tecles("[[No]]z")), "@ [[No]]z| fi")
        self.igual("@ [[|]] fi", self.tecla(Qt.Key.Key_Backspace))
        self.f.editor.tipografia = True
        self.igual("@ fi..|. @", self.tecles("."))
        self.igual("@ | mot", self.tecles('"hola" -- '))

    def test_marques_i_notes_al_peu(self):
        tipus = [i.removeprefix("marca_") for i in self.f.accions if i.startswith("marca_")]
        for t in set(tipus) - {"seguent", "anterior"}:
            self.igual("@ un |mot| final @", lambda e, t=t: self.assertTrue(self.f.marca(t), t))
            self.igual("@|@", lambda e, t=t: self.assertTrue(self.f.marca(t), t))
        self.assertIn("mot[^1] fi", self.igual("@ un mot| fi @\n\nAltre @.", lambda e: self.assertTrue(self.f.nota_peu())))
        text = "@ un[^1]| fi[^2] @\n\n[^1]: @ nota\n[^2]: @ altra\n"
        self.igual(text, lambda e: self.assertTrue(self.f.salta_nota()))
        self.igual("@ un[^2]| fi[^1] @\n\n[^1]: @ nota\n[^2]: @ altra\n", lambda e: self.assertTrue(self.f.renumera_notes()))
        for accepta in (True, False):
            self.igual("@ {++a|fegit++} fi @", lambda e, a=accepta: self.f.resol_marca(a))
            self.igual("@ {~~v|ell~>nou~~} fi @", lambda e, a=accepta: self.f.resol_marca(a))

    def test_cita_text_portat_i_idea(self):
        r = self.igual("@ un\n\n@@ d|os\n\n@ tres\n", lambda e: self.f._insereix_bloc(e.textCursor(), "> Cita"))
        self.assertIn("@@ dos\n\n> Cita", r.replace("|", ""))
        r = self.igual("@@ un\n\n@ dos|\n", lambda e: self.f._afegeix_portat(self.f.element, "Portat.", "N", "N"))
        self.assertIn("@ dos\n\n", r.replace("|", ""))
        seccions = []

        def idea(e):
            seccions.append(self.f._idea_del_que_es_llegeix(False).font)
        self.igual("@@@@@@ inici\n\n## Primera\n\n|text|\n\n## Segona\n\nfi\n", idea)
        self.assertEqual(len(set(seccions)), 1, seccions)
        self.assertIn("#Primera", seccions[0])

    def test_anar_a_una_escena(self):
        capitol = self.f.projecte.capitols[1]
        for signe in (self.UNA, *self.EMOJIS):
            capitol.cami.write_text(
                f"# T\n\n### Una\n\n{signe * 9} a.\n\n### Dues\n\n{signe} b.\n\n### Tres\n\nc.\n", encoding="utf-8", newline="\n")
            self.assertTrue(self.f.obre_element(capitol))
            self.f._ves_a_escena(2)
            self.assertEqual(self.f.editor.textCursor().block().text(), "### Tres")
            self.assertEqual(self.f.editor.textCursor().positionInBlock(), 0)
            self.assertTrue(self.f.consulta_element(capitol))
            self.f.consulta.refresca()
            self.f.consulta.ves_a_escena(1)
            c = self.f.consulta.editor.textCursor()
            self.assertEqual((c.block().text(), c.positionInBlock()), ("### Dues", 0))

    def test_valors_de_la_capcalera(self):
        from noto.nucli.suggeriments import Suggeriment

        def tria(e):
            e.suggeriments_valor = lambda clau, tipus: ([Suggeriment("Delft", "", ("Delft",), valor="Delft")], True)
            self.assertTrue(e.obre_valors(demanats=True))
            QTest.keyClick(e, Qt.Key.Key_Down)
            QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(self.igual("---\nlloc: @@ v|ell\nt: a\n---\n\nfi\n", tria), "---\nlloc: Delft|\nt: a\n---\n\nfi\n")


class ClausDeSincronia(unittest.TestCase):
    def test_clau(self):
        from noto.ui.sincronia import clau
        self.assertEqual(clau("**Lorem** [[Anna Puig]] _dolor_ sit amet, consectetur adipiscing"),
                         "lorem anna puig dolor sit amet")
        self.assertEqual(clau("## Títol"), "títol")
        self.assertEqual(clau("---"), "")


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class FitxaINotaDOrigen(BaseVault):
    """De la fitxa portada a la nota d'on ve, i al revés (`origen:`, `01 - Format.md`, §22)."""

    NOTA = "Persones/Roig, Pau.md"

    def setUp(self):
        super().setUp()
        for relatiu, text in ((self.NOTA, "# Roig, Pau\n\nFill.\n"),
                              ("Fets/Bateig.md", '---\npersones: ["[[Roig, Pau]]"]\n---\n# Bateig\n\nDe [[Roig, Pau|Pau]].\n')):
            (self.vault / relatiu).parent.mkdir(exist_ok=True)
            (self.vault / relatiu).write_text(text, encoding="utf-8", newline="\n")
        (self.vault / "Arxiu").mkdir()
        self.tria()
        self.f.demana_portar = lambda r, g, grup, titol, fragment=False: (grup, titol)
        self.f.pregunta_mou_amb_enllacos = lambda *a: True
        self.f.pregunta_canvia_nom_amb_enllacos = lambda *a: True
        self.fitxa = self.f.porta_al_projecte(self.entrada(self.NOTA))
        self.assertEqual(self.fitxa.titol, "Pau Roig")
        self.f.show()
        self.f.mostra_panell_dret("metadades")
        self.f.actualitza_panell()

    def entrada(self, relatiu):
        from noto.nucli import vault as vlt
        cami = self.vault / relatiu
        return vlt.Entrada(cami, None if cami.is_dir() else vlt.tipus_de(cami))

    def al_disc(self, element):
        return element.cami.read_text(encoding="utf-8")

    def accions(self, menu):
        return {a.text().replace("&", ""): a for a in menu.actions()}

    def test_de_la_fitxa_a_la_nota(self):
        p = self.f.panell
        self.assertTrue(p.origen.isVisible())
        self.assertFalse(p.buit.isVisible())
        self.assertIn(">Roig, Pau</a>", p.origen.text())
        p.origen.linkActivated.emit("veu")
        self.assertEqual(self.f.consulta.element.cami, self.vault / self.NOTA)
        self.assertTrue(self.f.consulta.en_lectura())
        self.assertIs(self.f.element, self.fitxa)  # l'editor no es mou
        self.f.arbre.setCurrentItem(self.f._items[id(self.fitxa)])
        self.assertIn("Veure la nota de la recerca", self.accions(self.f.menu_arbre()))
        # Una fitxa que no ve de cap nota, i un `origen:` que no és cap nota: res de nou.
        altra = next(f for f in self.f.projecte.fitxes if f.titol == "Anna Puig")
        self.f.obre_element(altra)
        self.assertFalse(p.origen.isVisible())
        self.assertTrue(p.buit.isVisible())
        altra.capcalera.posa("origen", "Breda")
        self.f.actualitza_panell()
        self.assertFalse(p.origen.isVisible())

    def test_de_la_nota_a_la_fitxa(self):
        self.f.obre_element(self.f.projecte.capitols[0])
        self.f.arbre.setCurrentItem(self.f._item_del_vault(self.vault / self.NOTA))
        self.accions(self.f.menu_arbre())["Obre «Pau Roig», del projecte"].trigger()
        self.assertIs(self.f.element, self.fitxa)
        self.f.arbre.setCurrentItem(self.f._item_del_vault(self.vault / "Idea.md"))
        self.assertFalse([t for t in self.accions(self.f.menu_arbre()) if t.startswith("Obre «")])

    def test_canviar_el_nom_amb_la_fitxa_oberta(self):
        self.f.demana_nom_vault = lambda *a: "Roig i Mas, Pau"
        self.assertTrue(self.f.canvia_nom_al_vault(self.entrada(self.NOTA)))
        self.assertIn("origen: Persones/Roig i Mas, Pau.md\n", self.al_disc(self.fitxa))
        self.assertIn("origen: Persones/Roig i Mas, Pau.md\n", self.f.editor.text_cru())
        self.assertIn("S'ha posat al dia l'origen de 1 fitxa.", self.f.statusBar().currentMessage())
        self.assertIn("Roig i Mas, Pau</a>", self.f.panell.origen.text())

    def test_moure_la_carpeta_amb_la_fitxa_tancada(self):
        self.f.obre_element(self.f.projecte.capitols[0])
        self.assertTrue(self.f.mou_al_vault(self.entrada("Persones"), self.vault / "Arxiu"))
        self.assertIn("origen: Arxiu/Persones/Roig, Pau.md\n", self.al_disc(self.fitxa))
        self.assertFalse(self.fitxa.modificat)
        # I diverses alhora.
        self.assertTrue(self.f.mou_diverses_al_vault(
            [self.entrada("Arxiu/Persones/Roig, Pau.md"), self.entrada("Idea.md")], self.vault / "Fets"))
        self.assertIn("origen: Fets/Roig, Pau.md\n", self.al_disc(self.fitxa))

    def test_un_capitol_tancat_no_es_toca(self):
        capitol = self.f.projecte.capitols[0]
        self.f.projecte.capitols[0].capcalera.posa("origen", "Idea.md")
        capitol.capcalera.posa("tancat", "si")
        capitol.desa(permet_tancat=True)
        self.assertTrue(self.f.mou_al_vault(self.entrada("Idea.md"), self.vault / "Arxiu"))
        self.assertIn("origen: Idea.md\n", self.al_disc(capitol))
        self.assertIn(f"No s'ha pogut posar al dia l'origen de: {capitol.titol}.", self.f.statusBar().currentMessage())

    def test_moguda_fora_de_noto(self):
        (self.vault / self.NOTA).rename(self.vault / "Arxiu/Roig, Pau.md")
        self.f.actualitza_panell()
        text = self.f.panell.origen.text()
        self.assertIn("ja no hi és", text)
        self.assertIn('<a href="proposta">Arxiu/Roig, Pau.md</a>', text)
        self.assertIsNone(self.f.nota_d_origen(self.fitxa))  # fins que no es confirma, no hi porta
        self.f.panell.origen.linkActivated.emit("proposta")
        self.assertEqual(self.f.consulta.element.cami, self.vault / "Arxiu/Roig, Pau.md")
        self.f.panell.origen.linkActivated.emit("actualitza")
        self.assertIn("origen: Arxiu/Roig, Pau.md\n", self.al_disc(self.fitxa))
        self.assertIn('href="veu"', self.f.panell.origen.text())
        (self.vault / "Arxiu/Roig, Pau.md").unlink()
        self.f.actualitza_panell()
        self.assertIn("ja no hi és", self.f.panell.origen.text())
        self.assertNotIn("href", self.f.panell.origen.text())

    def test_sense_vault(self):
        self.f.treu_vault()
        self.f.obre_element(self.fitxa)
        self.assertFalse(self.f.panell.origen.isVisible())

    def test_mencions_a_traves_de_la_recerca(self):
        p = self.f.mostra_mencions(self.fitxa)
        while p.esperant is not None:
            QApplication.processEvents()
        r = p.resultat
        self.assertEqual([(m.font.name, m.context.trobat) for m in r.recerca],
                         [("Bateig.md", "[[Roig, Pau]]"), ("Bateig.md", "[[Roig, Pau|Pau]]")])
        self.assertEqual(p.llista.topLevelItem(2).text(0), "A través de la recerca: Roig, Pau (2)")
        self.assertIn("2 a través de la recerca", p.resum.text())
        self.assertEqual(p.sense_enllac_de(p.llista.topLevelItem(2)), [])
        self.assertTrue(self.f._obre_mencio(r.recerca[1], ves=False))
        self.assertEqual(self.f.editor.textCursor().selectedText(), "[[Roig, Pau|Pau]]")
        # Un document que no ve de cap nota no té la secció.
        p = self.f.mostra_mencions(next(f for f in self.f.projecte.fitxes if f.titol == "Anna Puig"))
        self.assertEqual(p.llista.topLevelItemCount(), 2)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class EsquemaDelDocument(BaseVault):
    """L'esquema del document obert, al lateral dret (§31)."""

    def files(self, p):
        from PySide6.QtWidgets import QTreeWidgetItemIterator
        resultat, it = [], QTreeWidgetItemIterator(p.llista)
        while it.value():
            item = it.value()
            nivell, pare = 0, item.parent()
            while pare is not None:
                nivell, pare = nivell + 1, pare.parent()
            if not item.isHidden():
                resultat.append(("  " * nivell + item.text(0), item.text(1)))
            it += 1
        return resultat

    def test_capitol_segueix_el_cursor_i_hi_va(self):
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        c = self.capitol("30-consectetur.md")
        self.f.obre_element(c)
        p = self.f.mostra_esquema()
        self.assertEqual(self.f.dret.actual(), "esquema")
        self.assertEqual(p.titol.text(), f"Esquema de «{c.titol}»")
        files = self.files(p)
        # Les escenes `###` també hi són, dins del títol del capítol.
        self.assertEqual([f[0] for f in files], ["Consectetur adipiscing", "  Ut enim", "  Quis autem"])
        # Anar-hi: l'editor va a la línia del títol; el clic no treu el teclat de la llista.
        p.llista.setFocus()
        p._ves(p.item_de(2), focus=False)
        bloc = self.f.editor.textCursor().block()
        self.assertEqual(bloc.text(), "### Quis autem")
        self.assertIs(p.llista.currentItem(), p.item_de(2))  # segueix el cursor
        p._ves(p.item_de(1), focus=True)
        self.assertTrue(self.f.editor.hasFocus())
        self.assertEqual(self.f.editor.textCursor().block().text(), "### Ut enim")
        # Escriure un títol nou: en aturar-se, la llista es refà.
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClick(self.f.editor, Qt.Key.Key_Return)
        QTest.keyClicks(self.f.editor, "## Nou titol")
        self.assertTrue(self.f._t_marques.isActive())
        self.f._t_marques.timeout.emit()
        self.assertIn("Nou titol", [f[0].strip() for f in self.files(p)])
        self.assertEqual(p.llista.currentItem().text(0), "Nou titol")
        # Plegar i filtrar.
        p.plega_tot()
        self.assertFalse(p.llista.topLevelItem(0).isExpanded())
        self.f._t_marques.timeout.emit()  # refer no torna a desplegar el que s'ha plegat
        self.assertFalse(p.llista.topLevelItem(0).isExpanded())
        p.desplega_tot()
        p.filtre.setText("QUIS")
        p.aplica_filtre()
        self.assertEqual([f[0] for f in self.files(p)], ["Consectetur adipiscing", "  Quis autem"])

    def test_alt_fletxes_mouen_la_seccio(self):
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        c = self.capitol("30-consectetur.md")
        self.f.obre_element(c)
        abans = self.f.editor.text_cru()
        p = self.f.mostra_esquema()
        p.llista.setFocus()
        p.llista.setCurrentItem(p.item_de(2))  # «Quis autem»
        QTest.keyClick(p.llista, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
        self.assertEqual([f[0] for f in self.files(p)], ["Consectetur adipiscing", "  Quis autem", "  Ut enim"])
        self.assertEqual(p.llista.currentItem().text(0), "Quis autem")  # la moguda, triada
        self.assertTrue(p.llista.hasFocus())
        self.assertEqual(self.f.editor.textCursor().block().text(), "### Quis autem")
        text = self.f.editor.text_cru()
        self.assertLess(text.index("### Quis autem"), text.index("### Ut enim"))
        self.assertEqual(sorted(text.split("\n")), sorted(abans.split("\n")))  # cap línia perduda
        # Ja és la primera del seu nivell: no es mou. Ctrl+Z ho desfà d'un sol cop.
        QTest.keyClick(p.llista, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
        self.assertLess(self.f.editor.text_cru().index("### Quis autem"), self.f.editor.text_cru().index("### Ut enim"))
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), abans)
        # Un capítol tancat no es toca.
        self.f.editor.setReadOnly(True)
        self.assertFalse(self.f.mou_seccio(1, 1))
        self.assertEqual(self.f.editor.text_cru(), abans)

    def test_moure_i_canviar_de_document_no_peta(self):
        # PySide6 6.12: `QTreeWidget.clear()` en refer la llista després de moure petava (segfault).
        self.f.show()
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        noms = ["30-consectetur.md", "10-lorem-ipsum.md", "20-dolor-sit.md", "5-proleg.md"]
        for n in range(12):
            self.f.obre_element(self.capitol(noms[n % len(noms)]))
            p = self.f.mostra_esquema()
            p.llista.setFocus()
            for k in range(3):
                item = p.item_de((n + k) % max(1, len(p.esquema.titols)))
                if item is not None:
                    p.llista.setCurrentItem(item)
                tecla = Qt.Key.Key_Up if (n + k) % 2 else Qt.Key.Key_Down
                QTest.keyClick(p.llista, tecla, Qt.KeyboardModifier.AltModifier)
                QTest.qWait(20)
        self.assertEqual(len(self.files(p)), len(self.f._esquema_de()[1].titols))

    def test_nota_del_vault_i_sense_document(self):
        self.f.show()
        (self.vault / "Idea.md").write_text("# Idea\n\nU.\n\n## Dues\n\nDos tres.\n", encoding="utf-8", newline="\n")
        self.tria()
        p = self.f.mostra_esquema()
        self.assertEqual(p.llista.topLevelItemCount(), 0)
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md")))
        self.assertEqual(self.files(p), [("Idea", "3"), ("  Dues", "2")])
        self.assertEqual(p.resum.text(), "2 títols · 3 paraules")
        self.f.tanca_document()
        self.assertEqual(p.llista.topLevelItemCount(), 0)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class TasquesDelProjecte(BaseVault):
    """El panell de tasques del lateral dret (§34)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Tasques.md").write_text(
            "---\ntags: [x]\n---\nEmoji 😀 abans.\n\n- [ ] Llegir [[Idea|la idea]] 📅 2026-12-20\n- [x] Feta ✅ 2026-12-01\n"
            "- [ ] Algun dia\n\n```tasks\n- [ ] no compta\n```\n", encoding="utf-8", newline="\n")
        self.tria()
        from datetime import date
        self.f.tasques.avui = lambda: date(2026, 12, 27)

    def files(self):
        """[(grup, [(text, data)])], amb el que es veu."""
        a = self.f.tasques.llista
        return [(g.text(0), [(g.child(j).text(0), g.child(j).text(1)) for j in range(g.childCount())])
                for g in (a.topLevelItem(i) for i in range(a.topLevelItemCount()))]

    def tria_a(self, desplegable, valor):
        desplegable.setCurrentIndex(desplegable.findData(valor))

    def test_panell(self):
        p = self.f.mostra_tasques()
        self.assertEqual(self.f.dret.actual(), "tasques")
        self.assertEqual(p.ambit_actual(), "tots_dos")
        self.assertEqual(self.files(), [("Endarrerides  (1)", [("Llegir la idea", "2026-12-20")]),
                                        ("Sense data  (1)", [("Algun dia", "")])])
        self.assertIn("2 tasques · 1 document", p.resum.text())
        self.tria_a(p.quines, "fetes")
        self.assertEqual(self.files(), [("Sense data  (1)", [("Feta", "2026-12-01")])])
        self.tria_a(p.quines, "totes")
        self.tria_a(p.per, "document")
        self.assertEqual([(g, len(f)) for g, f in self.files()], [("Tasques  (3)", 3)])
        p.filtre.setText("ALGUN")
        p.omple()
        self.assertEqual(self.files(), [("Tasques  (1)", [("Algun dia", "")])])
        p.filtre.setText("res de res")
        p.omple()
        self.assertEqual(p.resum.text(), "Cap tasca amb aquest filtre.")

    def test_boto_de_la_barra(self):
        boto = self.f.botons_barra["tasques"]
        self.assertFalse(boto.icon().isNull())
        self.assertIn("Ctrl+Alt+X", boto.toolTip())
        boto.click()
        self.assertEqual(self.f.dret.actual(), "tasques")
        self.assertEqual(self.f.tasques.llista.topLevelItemCount(), 2)

    def test_comencades(self):
        """`- [/]`: el filtre, el grup per estat i el signe."""
        (self.vault / "Mig.md").write_text("- [/] A mitges ⏫\n- [-] Fora\n", encoding="utf-8", newline="\n")
        p = self.f.mostra_tasques()
        p.refes(rellegeix=True)
        self.tria_a(p.per, "estat")
        self.assertEqual(self.files(), [
            ("Començades  (1)", [("◐ ⏫ A mitges", "")]),
            ("Per fer  (2)", [("Llegir la idea", "2026-12-20"), ("Algun dia", "")])])
        self.tria_a(p.quines, "comencada")
        self.assertEqual([g for g, _f in self.files()], ["Començades  (1)"])
        self.tria_a(p.quines, "per_fer")
        self.assertEqual([g for g, _f in self.files()], ["Per fer  (2)"])
        self.tria_a(p.quines, "totes")
        self.assertEqual([g for g, _f in self.files()],
                         ["Començades  (1)", "Per fer  (2)", "Fetes  (1)", "Cancel·lades  (1)"])

    def test_hi_va_i_no_canvia_cap_fitxer(self):
        abans = (self.vault / "Tasques.md").read_bytes()
        p = self.f.mostra_tasques()
        fila = p.llista.topLevelItem(0).child(0)
        p.llista.itemClicked.emit(fila, 0)
        self.assertEqual(self.f.element.cami, self.vault / "Tasques.md")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "- [ ] Llegir [[Idea|la idea]] 📅 2026-12-20")
        self.f.desa()
        self.assertEqual((self.vault / "Tasques.md").read_bytes(), abans)
        # Si la línia ja no hi és, ho diu.
        entrada = p.llista.topLevelItem(1).child(0).data(0, Qt.ItemDataRole.UserRole)
        self.f.editor.setPlainText("res")
        self.assertFalse(self.f._obre_tasca(entrada, True))

    def test_segueix_l_editor_i_els_grups_plegats(self):
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Tasques.md"))
        self.f.show()
        p = self.f.mostra_tasques()
        p.llista.topLevelItem(0).setExpanded(False)
        p.llista.setCurrentItem(p.llista.topLevelItem(1).child(0))
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(self.f.editor, "- [ ] nova")
        self.assertTrue(self.f._t_marques.isActive())  # en aturar-se d'escriure, es refà sol
        self.f._t_marques.timeout.emit()
        self.assertEqual(self.files()[1], ("Sense data  (2)", [("Algun dia", ""), ("nova", "")]))
        self.assertFalse(p.llista.topLevelItem(0).isExpanded())
        self.assertEqual(p.actual().tasca.descripcio, "Algun dia")

    def test_ambit_i_projecte_tancat(self):
        p = self.f.mostra_tasques()
        self.tria_a(p.ambit, "tot")
        self.assertEqual(self.files(), [])
        self.assertIn("- [ ]", p.resum.text())
        self.tria_a(p.ambit, "vault")
        self.assertEqual(len(self.files()), 2)
        self.assertTrue(self.f.treu_vault())
        self.assertFalse(p.ambit.isEnabled())
        self.assertEqual((p.ambit_actual(), p.ambit.currentData()), ("tot", "tot"))
        self.f._avanca_preparacio(10_000)
        p.refes(rellegeix=True)
        self.assertEqual(self.files(), [])
        self.tria()
        self.f._avanca_preparacio(10_000)
        p.refes(rellegeix=True)
        self.assertEqual(len(self.files()), 2)
        self.f.tanca_projecte()
        self.assertEqual(p.llista.topLevelItemCount(), 0)

    def test_esperen_la_preparacio(self):
        from unittest import mock
        from noto.ui import finestra as fin
        self.assertFalse(self.f.preparacio_acabada())
        with mock.patch.object(fin, "ESPERA_PREPARACIO_MS", 0):
            p = self.f.mostra_tasques()
        self.assertIsNotNone(p.esperant)
        self.assertIn("preparant", p.resum.text())
        for _i in range(2000):
            if self.f.preparacio_acabada():
                break
            self.app.processEvents()
            QTest.qWait(1)
        self.assertIsNone(p.esperant)
        self.assertEqual(len(self.files()), 2)

    def test_suprimir_la_nota_les_treu(self):
        from noto.nucli import vault as vlt
        self.f.mostra_tasques()
        nota = self.vault / "Tasques.md"
        self.assertTrue(self.f.retira_del_vault(vlt.Entrada(nota, vlt.tipus_de(nota))))
        self.assertEqual(self.files(), [])

    def amb_carpeta(self):
        (self.vault / "Fonts/Delft.md").write_text("- [ ] De Delft 📅 2026-12-30\n", encoding="utf-8", newline="\n")
        p = self.f.mostra_tasques()
        p.demana_carpeta = lambda _a: self.vault / "Fonts"
        self.tria_a(p.ambit, "carpeta:")
        return p

    def noms(self):
        return [t for _g, files in self.files() for t, _d in files]

    def test_a_la_carpeta(self):
        p = self.amb_carpeta()
        self.assertEqual(self.noms(), ["De Delft"])
        self.assertEqual(p.ambit.currentText(), "A la carpeta «Fonts»")
        p.demana_carpeta = lambda _a: None  # cancel·la: es queda on era
        self.tria_a(p.ambit, "carpeta:")
        self.assertEqual((p.ambit_actual(), p.ambit.toolTip()), ("carpeta:Fonts", "Fonts"))
        # Si la carpeta canvia de nom, la segueix, i ho recorda.
        (self.vault / "Fonts").rename(self.vault / "Arxius")
        self.f._segueix_al_vault(self.vault / "Fonts", self.vault / "Arxius")
        self.assertEqual(p.ambit_actual(), "carpeta:Arxius")
        self.assertEqual(self.f.posicions.tasques(self.f.projecte.arrel)["ambit"], "carpeta:Arxius")
        p.refes(rellegeix=True)
        self.assertEqual(self.noms(), ["De Delft"])
        import shutil
        shutil.rmtree(self.vault / "Arxius")
        p.refes(rellegeix=True)
        self.assertIn("ja no és al vault", p.resum.text())

    def test_sense_data(self):
        p = self.f.mostra_tasques()
        p.sense_data.setChecked(False)
        self.assertEqual(self.noms(), ["Llegir la idea"])
        self.assertIn("1 sense data, amagada", p.resum.text())
        p.filtre.setText("algun")
        p.omple()
        self.assertEqual(p.resum.text(), "Cap tasca amb data. · 1 sense data, amagada")
        p.sense_data.setChecked(True)
        self.assertEqual(self.noms(), ["Algun dia"])

    def test_les_opcions_es_recorden_per_projecte(self):
        p = self.amb_carpeta()
        p.sense_data.setChecked(False)
        arrel = self.f.projecte.arrel
        self.assertTrue(self.f.tanca_projecte())
        self.assertEqual(p.ambit_actual(), "tot")
        self.assertTrue(self.f.obre_projecte(arrel))
        self.assertEqual((p.ambit_actual(), p.sense_data.isChecked()), ("carpeta:Fonts", False))
        p.refes(rellegeix=True)
        self.f._avanca_preparacio(10_000)
        p.refes(rellegeix=True)
        self.assertEqual(self.noms(), ["De Delft"])
        # Sense el vault, la carpeta no val; en tornar-lo a triar, es comença pels dos.
        self.f.treu_vault()
        self.assertEqual(self.f.posicions.tasques(arrel), {"sense_data": False})
        self.tria()
        self.assertEqual(p.ambit_actual(), "tots_dos")
        self.assertEqual([p.ambit.itemData(i) for i in range(p.ambit.count())],
                         ["tots_dos", "vault", "carpeta:", "tot"])

    # -- el botó dret: canviar la tasca

    def menu(self, text):
        """El menú de la tasca que es veu com a `text` a la llista."""
        a = self.f.tasques.llista
        for i in range(a.topLevelItemCount()):
            for j in range(a.topLevelItem(i).childCount()):
                if a.topLevelItem(i).child(j).text(0) == text:
                    return self.f.tasques.menu_contextual(a.topLevelItem(i).child(j))
        self.fail(self.files())

    def tria_accio(self, menu, *textos):
        for text in textos:
            a = next((a for a in menu.actions() if a.text().replace("&", "").startswith(text)), None)
            self.assertIsNotNone(a, [a.text() for a in menu.actions()])
            menu = submenus(menu).get(a, menu)  # no `a.menu()`: vegeu `menus.submenus`
        a.trigger()

    def nota(self):
        return (self.vault / "Tasques.md").read_text(encoding="utf-8")

    def test_menu_feta_en_una_nota_no_oberta(self):
        abans = self.nota()
        self.f.mostra_tasques()
        self.tria_accio(self.menu("Algun dia"), "Dona-la per feta")
        self.assertEqual(self.nota(), abans.replace("- [ ] Algun dia", "- [x] Algun dia ✅ 2026-12-27"))
        self.assertEqual(self.noms(), ["Llegir la idea"])
        self.assertTrue(list((self.vault / ".versions").rglob("*.md")))  # P4
        self.assertIsNone(self.f.tasques.menu_contextual(self.f.tasques.llista.topLevelItem(0)))  # un grup

    def test_menu_ajorna(self):
        p = self.f.mostra_tasques()
        p.llista.setCurrentItem(p.llista.topLevelItem(0).child(0))
        # Una d'endarrerida s'ajorna a partir d'avui.
        self.tria_accio(self.menu("Llegir la idea"), "Ajorna el venciment", "2 dies  (2026-12-29)")
        self.assertIn("- [ ] Llegir [[Idea|la idea]] 📅 2026-12-29\n", self.nota())
        self.assertEqual(p.actual().tasca.visible, "Llegir la idea")  # continua triada
        self.f.demana_dies = lambda: 10
        self.tria_accio(self.menu("Llegir la idea"), "Ajorna el venciment", "Altres dies")
        self.assertIn("📅 2027-01-08\n", self.nota())
        self.f.demana_dies = lambda: None
        self.tria_accio(self.menu("Llegir la idea"), "Ajorna el venciment", "Altres dies")
        self.assertIn("📅 2027-01-08\n", self.nota())
        self.tria_accio(self.menu("Algun dia"), "Posa-hi venciment", "Avui")
        self.assertIn("- [ ] Algun dia 📅 2026-12-27\n", self.nota())
        self.tria_accio(self.menu("Algun dia"), "Prioritat", "⏫")
        self.assertIn("- [ ] Algun dia 📅 2026-12-27 ⏫\n", self.nota())

    def test_menu_document_obert_es_pot_desfer(self):
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Tasques.md"))
        abans = self.f.editor.text_cru()
        self.f.mostra_tasques()
        self.tria_accio(self.menu("Algun dia"), "Cancel·la-la")
        self.assertIn("- [-] Algun dia ❌ 2026-12-27", self.f.editor.text_cru())
        self.f.editor.undo()
        self.assertEqual(self.f.editor.text_cru(), abans)

    def test_menu_repetida_i_text_canviat(self):
        (self.vault / "Tasques.md").write_text("- [ ] Cada 🔁 every week 📅 2026-12-28\r\n- [ ] Una\r\n",
                                               encoding="utf-8", newline="")
        self.f.mostra_tasques()
        menu = self.menu("Una")
        self.tria_accio(self.menu("Cada"), "Dona-la per feta")
        self.assertIn("Noto no crea la següent", self.f.statusBar().currentMessage())
        cru = (self.vault / "Tasques.md").read_bytes().decode("utf-8")
        self.assertEqual(cru, "- [x] Cada 🔁 every week 📅 2026-12-28 ✅ 2026-12-27\r\n- [ ] Una\r\n")
        (self.vault / "Tasques.md").write_text("res\n", encoding="utf-8", newline="\n")
        self.tria_accio(menu, "Dona-la per feta")
        self.assertIn("el text ha canviat", self.f.statusBar().currentMessage())
        self.assertEqual(self.nota(), "res\n")

    def test_menu_en_un_capitol_bloquejat(self):
        capitol = next(c for c in self.f.projecte.capitols if c.tancat)
        text = capitol.cami.read_text(encoding="utf-8") + "\n- [ ] Al bloquejat\n"
        capitol.cami.write_text(text, encoding="utf-8", newline="\n")
        capitol.recarrega()
        self.f.mostra_tasques()
        self.tria_accio(self.menu("Al bloquejat"), "Dona-la per feta")
        self.assertEqual(capitol.cami.read_text(encoding="utf-8"), text)
        self.assertIn("- [ ] Al bloquejat", capitol.document.text())

    def test_menu_a_la_taula_de_la_lectura(self):
        v = self.llegeix("```tasks\nnot done\n```\n")
        c = v.document().find("Algun dia")
        c.setPosition(c.selectionStart() + 2)
        self.f.show()
        QApplication.processEvents()
        menu = v.menu_contextual(v.cursorRect(c).center())
        self.tria_accio(menu, "Dona-la per feta")
        self.assertIn("- [x] Algun dia ✅ 2026-12-27", self.nota())
        self.assertNotIn("Algun dia", v.text_cru())

    # -- els blocs ```tasks, a la vista de lectura

    def llegeix(self, text, nom="Tauler.md"):
        """Un document del vault amb `text`, en lectura al panell de consulta."""
        cami = self.vault / nom
        cami.write_text(text, encoding="utf-8", newline="\n")
        self.f._avanca_preparacio(10_000)
        self.assertTrue(self.f.consulta_element(self.f.nota_del_vault(cami)))
        self.f.consulta.posa_lectura(True)
        return self.f.consulta.lectura

    def enllac_de_tasca(self, vista, text):
        """El clic sobre la tasca que es llegeix `text`."""
        c = vista.document().find(text)
        self.assertFalse(c.isNull(), vista.text_cru())
        c.setPosition(c.selectionStart() + 1)
        url = c.charFormat().anchorHref()
        self.assertTrue(url.startswith("noto-tasca:"), url)
        vista.anchorClicked.emit(QUrl(url))

    def test_bloc_a_la_lectura(self):
        v = self.llegeix("Pendents:\n\n```tasks\nnot done\nsort by due\n```\n")
        self.assertIn("Llegir la idea", v.text_cru())
        self.assertIn("2 tasques", v.text_cru())
        self.assertNotIn("sort by", v.text_cru())
        self.enllac_de_tasca(v, "Llegir la idea")
        self.assertEqual(self.f.element.cami, self.vault / "Tasques.md")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "- [ ] Llegir [[Idea|la idea]] 📅 2026-12-20")
        # El text del fitxer continua sent el bloc.
        self.f.consulta.posa_lectura(False)
        self.assertIn("```tasks", self.f.consulta.editor.text_cru())

    def test_bloc_segueix_l_editor(self):
        v = self.llegeix("```tasks\nnot done\n```\n")
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Tasques.md"))
        c = self.f.editor.textCursor()
        c.movePosition(QTextCursor.MoveOperation.End)
        c.insertText("\n- [ ] De nova\n")
        self.assertTrue(self.f._t_marques.isActive())
        self.f._t_marques.timeout.emit()
        self.assertIn("De nova", v.text_cru())
        # Si les tasques només canvien de lloc, l'enllaç hi continua portant.
        c.movePosition(QTextCursor.MoveOperation.Start)
        self.f.editor.setTextCursor(c)
        c.movePosition(QTextCursor.MoveOperation.Down, n=3)
        c.insertText("Un paràgraf més.\n\n")
        self.f._t_marques.timeout.emit()
        self.enllac_de_tasca(v, "De nova")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "- [ ] De nova")

    def test_bloc_mentre_es_prepara(self):
        v = self.llegeix("```tasks\nnot done\n```\n")
        self.f._comenca_preparacio()
        self.f.consulta.refresca_tasques()
        self.assertIn("preparant", v.text_cru())
        self.f._avanca_preparacio(10_000)
        QApplication.processEvents()
        self.assertIn("Algun dia", v.text_cru())

    def test_bloc_en_un_capitol_i_al_vault(self):
        """En un document del projecte hi ha les del projecte i les del vault; en una nota, només
        les del vault, com a Obsidian."""
        capitol = self.f.projecte.capitols[0]
        self.f.obre_element(capitol)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.f.editor.textCursor().insertText("\n\n- [ ] Del capítol\n\n```tasks\nnot done\n```\n")
        self.assertTrue(self.f.desa())
        self.f._avanca_preparacio(10_000)
        self.f.consulta_element(capitol)
        self.f.consulta.posa_lectura(True)
        text = self.f.consulta.lectura.text_cru()
        self.assertIn("3 tasques", text)
        self.assertIn("Algun dia", text)
        v = self.llegeix("```tasks\nnot done\n```\n")
        self.assertNotIn("Del capítol", v.text_cru())

    def test_treure_el_vault_refa_el_bloc(self):
        capitol = self.f.projecte.capitols[0]
        capitol.cami.write_text(capitol.original + "\n```tasks\nnot done\n```\n", encoding="utf-8", newline="\n")
        self.f._avanca_preparacio(10_000)
        self.f.consulta_element(capitol)
        self.f.consulta.posa_lectura(True)
        self.assertIn("Algun dia", self.f.consulta.lectura.text_cru())
        self.f.treu_vault()
        self.f._avanca_preparacio(10_000)
        QApplication.processEvents()
        self.assertNotIn("Algun dia", self.f.consulta.lectura.text_cru())

    def test_la_taula_no_s_aparella_amb_el_text(self):
        from noto.ui import sincronia
        v = self.llegeix("```tasks\nnot done\n```\n\n- [ ] Escriure la carta avui mateix\n", "Mateixa.md")
        index = sincronia.Index(v.document())
        self.assertEqual(len(index.blocs["escriure la carta avui mateix"]), 1)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class EtiquetesDelProjecte(BaseVault):
    """El panell d'etiquetes del lateral dret i la cerca `tag:` (§30)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Idea.md").write_text("---\ntags: [vault/sol, Protagonista]\n---\n# Idea\n\nUna #idea.\n",
                                            encoding="utf-8", newline="\n")
        self.tria()

    def noms(self, item):
        return [(item.child(i).text(0), item.child(i).text(1)) for i in range(item.childCount())]

    def posa_ambit(self, p, ambit):
        p.ambit.setCurrentIndex(p.ambit.findData(ambit))

    def arrel(self, p):
        return [(p.llista.topLevelItem(i).text(0), p.llista.topLevelItem(i).text(1))
                for i in range(p.llista.topLevelItemCount())]

    def test_esperen_la_preparacio(self):
        """Com les mencions: si la preparació no s'ha acabat, el panell ho diu i les mostra
        quan s'acaba (§32)."""
        from unittest import mock
        from noto.ui import finestra as fin
        self.assertFalse(self.f.preparacio_acabada())
        with mock.patch.object(fin, "ESPERA_PREPARACIO_MS", 0):
            p = self.f.mostra_etiquetes()
        self.assertEqual(p.ambit_actual(), "vault")
        self.assertIsNotNone(p.esperant)
        self.assertEqual(p.llista.topLevelItemCount(), 0)
        self.assertIn("preparant", p.resum.text())
        for _i in range(2000):
            if self.f.preparacio_acabada():
                break
            self.app.processEvents()
            QTest.qWait(1)
        self.assertIsNone(p.esperant)
        self.assertIn(("idea", "1"), self.arrel(p))

    def test_suprimir_un_document_les_treu(self):
        """Suprimir un document (del vault o del projecte) amb el panell obert el posa al dia."""
        from noto.nucli import vault as vlt
        p = self.f.mostra_etiquetes()
        self.posa_ambit(p, "tots_dos")
        self.assertIn(("idea", "1"), self.arrel(p))
        idea = self.vault / "Idea.md"
        self.assertTrue(self.f.retira_del_vault(vlt.Entrada(idea, vlt.tipus_de(idea))))
        self.assertNotIn("idea", [n for n, _t in self.arrel(p)])
        self.assertIn(("protagonista", "1"), self.arrel(p))
        # Un document del projecte: el que porta #etiqueta/niada.
        element = next(e for e in self.f.projecte.capitols + self.f.projecte.fitxes
                       if id(e) in self.f._items and "#etiqueta/niada" in e.document.text())
        self.f.arbre.setCurrentItem(self.f._items[id(element)])
        self.assertTrue(self.f.retira_element())
        self.assertNotIn("etiqueta", [n for n, _t in self.arrel(p)])

    def test_panell_i_cerca(self):
        p = self.f.mostra_etiquetes()
        self.assertEqual(self.f.dret.actual(), "etiquetes")
        self.assertTrue(p.isVisibleTo(self.f))
        self.posa_ambit(p, "tots_dos")
        arrel = self.arrel(p)
        # Les del projecte (capçalera i cos) i les del vault, en arbre i sense distingir majúscules.
        for fila in [("etiqueta", "1"), ("protagonista", "2"), ("hidrologia", "1"), ("idea", "1"), ("vault", "1")]:
            self.assertIn(fila, arrel)
        etiqueta = next(p.llista.topLevelItem(i) for i in range(p.llista.topLevelItemCount())
                        if p.llista.topLevelItem(i).text(0) == "etiqueta")
        self.assertEqual(self.noms(etiqueta), [("niada", "1")])
        # Per freqüència, la que surt més va primer; el filtre deixa les mares.
        p.ordre.setCurrentIndex(p.ordre.findData("frequencia"))
        self.assertEqual(self.arrel(p)[0], ("protagonista", "2"))
        p.filtre.setText("nia")
        p.omple()
        self.assertEqual(self.arrel(p), [("etiqueta", "1")])
        # Triar-ne una obre la cerca `tag:` a tot el projecte, i anar-hi la selecciona.
        p._tria(p.llista.topLevelItem(0).child(0))
        cerca = self.f.cerca_projecte
        self.assertIs(self.f.esquerra.currentWidget(), cerca)
        self.assertEqual(cerca.cerca.text(), "tag:etiqueta/niada")
        self.assertEqual(cerca.resultat.total, 1)
        self.assertFalse(cerca.b_substitueix.isEnabled())
        cerca.primera(ves=True)
        self.assertEqual(self.f.editor.textCursor().selectedText(), "#etiqueta/niada")
        # Una que només és al vault: s'hi cerca.
        p.filtre.setText("sol")
        p.omple()
        p._tria(p.llista.topLevelItem(0))
        self.assertEqual(cerca.ambit.currentData(), "vault")
        self.assertEqual(cerca.resultat.total, 1)

    def test_segueix_el_que_s_escriu(self):
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        p = self.f.mostra_etiquetes()
        self.posa_ambit(p, "tot")
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.f.show()
        QTest.keyClicks(self.f.editor, " #nova")
        self.assertTrue(self.f._t_marques.isActive())  # en aturar-se d'escriure, es refà sol
        self.f._t_marques.timeout.emit()
        self.assertIn(("nova", "1"), self.arrel(p))
        self.f.tanca_projecte()
        self.assertEqual(p.llista.topLevelItemCount(), 0)

    def test_ambit(self):
        """Les del vault (de partida), les del projecte o totes dues; sense vault, les del projecte."""
        p = self.f.mostra_etiquetes()
        self.assertEqual([p.ambit.itemData(i) for i in range(p.ambit.count())], ["vault", "tot", "tots_dos"])
        self.assertTrue(p.ambit.isEnabled())
        self.assertEqual(p.ambit_actual(), "vault")
        noms = [n for n, _t in self.arrel(p)]
        self.assertIn(("protagonista", "1"), [(n.casefold(), t) for n, t in self.arrel(p)])
        self.assertIn("idea", noms)
        self.assertNotIn("etiqueta", noms)
        self.assertNotIn("projecte", p.llista.topLevelItem(0).toolTip(0))
        cerca = self.f.cerca_projecte

        def tria_protagonista():
            p._tria(next(p.llista.topLevelItem(i) for i in range(p.llista.topLevelItemCount())
                         if p.llista.topLevelItem(i).text(0).casefold() == "protagonista"))
            return cerca.ambit.currentData()

        self.assertEqual(tria_protagonista(), "vault")  # la cerca segueix l'àmbit
        self.posa_ambit(p, "tot")
        self.assertIn(("protagonista", "1"), self.arrel(p))
        self.assertIn(("etiqueta", "1"), self.arrel(p))
        self.assertNotIn("idea", [n for n, _t in self.arrel(p)])
        self.assertEqual(tria_protagonista(), "tot")
        self.posa_ambit(p, "tots_dos")
        self.assertIn(("protagonista", "2"), self.arrel(p))
        self.assertIn(("idea", "1"), self.arrel(p))
        # Sense vault no hi ha res per triar: es veu, desactivat, i el consell diu què cal fer.
        self.posa_ambit(p, "vault")
        self.f.show()
        self.assertTrue(self.f.treu_vault())
        self.assertTrue(p.ambit.isVisibleTo(p))
        self.assertFalse(p.ambit.isEnabled())
        self.assertEqual(p.ambit.currentData(), "tot")
        self.assertIn("Vault de recerca…", p.ambit.toolTip())
        self.assertEqual(p.ambit_actual(), "tot")
        self.f._avanca_preparacio(10_000)
        p.refes(rellegeix=True)
        self.assertIn(("etiqueta", "1"), self.arrel(p))
        self.assertNotIn("idea", [n for n, _t in self.arrel(p)])

    def test_compila_sense_el_signe(self):
        from noto.nucli import compilacio as comp
        from noto.ui.compilacio import DialegCompila
        from noto.ui.config import config
        d = DialegCompila("La casa del pou", self.tmp, config())
        self.assertEqual(d.opcions().etiquetes, "signe")
        d.c_etiquetes.setCurrentIndex(d.c_etiquetes.findData("treu"))
        d.valors()
        d2 = DialegCompila("La casa del pou", self.tmp, config())
        self.assertEqual(d2.opcions().etiquetes, "treu")  # es recorda
        d.close()
        d2.close()
        desti = self.tmp / "llibre.md"
        self.f.demana_compilacio = lambda: (comp.Opcions(), desti)
        self.assertTrue(self.f.compila())
        text = desti.read_text(encoding="utf-8")
        self.assertIn("corporis. etiqueta/niada", text)


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class MencionsDelDocument(BaseVault):
    """Enllaços que porten al document i mencions sense enllaç, al projecte i al vault (§28)."""

    def setUp(self):
        super().setUp()
        (self.vault / "Idea.md").write_text("# Idea\n\nParla de [[Anna Puig]].\nI l'Anna hi torna.\n",
                                            encoding="utf-8", newline="\n")
        self.tria()
        self.anna = next(f for f in self.f.projecte.fitxes if f.titol == "Anna Puig")

    def files(self, p, seccio):
        s = p.llista.topLevelItem(seccio)
        return [(s.child(i).text(0), [s.child(i).child(j).text(0) for j in range(s.child(i).childCount())])
                for i in range(s.childCount())]

    def test_un_enllac_de_la_capcalera(self):
        """`font: "[[Idea]]"` d'una nota del vault: surt a les mencions i s'hi va, també amb la
        capçalera plegada."""
        (self.vault / "Lectura.md").write_text('---\ntipus: lectura\nfont: "[[Idea]]"\n---\n# Lectura\n\nRes.\n',
                                               encoding="utf-8", newline="\n")
        self.f.editor.posa_plega_capcalera(True)
        p = self.f.mostra_mencions(self.vault / "Idea.md")
        while p.esperant is not None:
            QApplication.processEvents()
        p.refes(rellegeix=True)
        (m,) = p.resultat.enllacos
        self.assertEqual((m.font.name, m.context.trobat), ("Lectura.md", "[[Idea]]"))
        self.assertTrue(self.f._obre_mencio(m, ves=False))
        cursor = self.f.editor.textCursor()
        self.assertEqual(cursor.selectedText(), "[[Idea]]")
        self.assertTrue(cursor.block().isVisible())

    def test_esperen_la_preparacio(self):
        """Si la preparació en segon pla no s'ha acabat (amb un vault gran), el panell ho diu i
        les mostra quan s'acaba, en lloc de preparar-ho tot de cop (§32)."""
        from unittest import mock
        from noto.ui import finestra as fin
        self.assertFalse(self.f.preparacio_acabada())
        with mock.patch.object(fin, "ESPERA_PREPARACIO_MS", 0):
            p = self.f.mostra_mencions(self.anna)
        self.assertIsNotNone(p.esperant)
        self.assertEqual(p.llista.topLevelItemCount(), 0)
        self.assertIn("preparant", p.resum.text())
        for _i in range(2000):
            if self.f.preparacio_acabada():
                break
            self.app.processEvents()
            QTest.qWait(1)
        self.assertIsNone(p.esperant)
        self.assertEqual(p.resum.text(), "3 enllaços · 2 mencions sense enllaç")

    def test_un_projecte_petit_no_espera(self):
        self.assertFalse(self.f.preparacio_acabada())
        p = self.f.mostra_mencions(self.anna)  # s'acaba de preparar al moment
        self.assertTrue(self.f.preparacio_acabada())
        self.assertEqual(p.resum.text(), "3 enllaços · 2 mencions sense enllaç")

    def test_llista_salta_i_converteix(self):
        p = self.f.mostra_mencions(self.anna)
        self.assertEqual(self.f.dret.actual(), "mencions")  # al lateral dret
        self.assertTrue(p.isVisibleTo(self.f))
        self.assertEqual(p.titol.text(), "Mencions de «Anna Puig»")
        self.assertEqual(p.resum.text(), "3 enllaços · 2 mencions sense enllaç")
        self.assertEqual(self.files(p, 0), [
            ("Pròleg", ["7: Lorem ipsum dolor sit amet, [[Anna Puig]] consectetur adipiscing elit. Sed do"]),
            ("Lorem ipsum", ["28: Duis aute irure dolor in reprehenderit [[La Puig]] in voluptate velit esse."]),  # un àlies
            ("Idea", ["3: Parla de [[Anna Puig]]."])])
        self.assertEqual(self.files(p, 1), [("consectetur", ["20: nihil molestiae. L'Anna i la Neus, per-què no?"]),
                                            ("Idea", ["4: I l'Anna hi torna."])])
        # Anar-hi obre el document i selecciona la menció; el panell continua amb l'Anna.
        idea = p.llista.topLevelItem(1).child(1).child(0)
        p._ves(idea, ves=False)
        self.assertEqual(self.f.element.cami, self.vault / "Idea.md")
        self.assertEqual(self.f.editor.textCursor().selectedText(), "Anna")
        self.assertIs(p.objectiu, self.anna)
        # Convertir la del document obert: a l'editor, i es pot desfer.
        p.enllaca.emit(p.sense_enllac_de(idea))
        self.assertIn("I l'[[Anna]] hi torna.", self.f.editor.text_cru())
        self.assertEqual(p.resum.text(), "4 enllaços · 1 menció sense enllaç")
        self.f.editor.undo()
        self.assertIn("I l'Anna hi torna.", self.f.editor.text_cru())
        self.f.editor.redo()
        self.f.desa()
        # La d'un capítol que no és obert: al fitxer, amb instantània.
        cons = p.llista.topLevelItem(1).child(0)
        self.assertEqual(self.f.enllaca_mencions(p.sense_enllac_de(cons)), 1)
        cami = self.projecte / "manuscrit" / "30-consectetur.md"
        self.assertIn("L'[[Anna]] i la Neus", cami.read_text(encoding="utf-8"))
        self.assertEqual(p.resum.text(), "5 enllaços · 0 mencions sense enllaç")

    def test_lateral_esquerre_amb_botons(self):
        """La barra del lateral esquerre: l'arbre (de partida), la cerca, les marques i on surt
        una fitxa. Un botó que no pot mostrar res deixa premut el del panell que es veu."""
        e = self.f.esquerra
        self.f.show()
        self.assertEqual(list(e.botons), ["arbre", "cerca", "marques", "punts", "aparicions"])
        self.assertIs(e.currentWidget(), self.f.arbre)
        self.assertTrue(e.botons["arbre"].isChecked())
        e.botons["marques"].click()
        self.assertIs(e.currentWidget(), self.f.marques)
        self.assertTrue(e.botons["marques"].isChecked())
        self.f.obre_element(self.f.projecte.capitols[0])
        self.f.arbre.clearSelection()
        self.f.arbre.setCurrentIndex(self.f.arbre.rootIndex())
        e.botons["aparicions"].click()  # cap fitxa: no canvia
        self.assertIs(e.currentWidget(), self.f.marques)
        self.assertTrue(e.botons["marques"].isChecked())
        self.f.obre_element(self.anna)
        e.botons["aparicions"].click()
        self.assertIs(e.currentWidget(), self.f.aparicions)
        self.assertIs(self.f.aparicions.fitxa, self.anna)
        e.botons["cerca"].click()
        self.assertIs(e.currentWidget(), self.f.cerca_projecte)
        self.f.tanca_cerca_projecte()
        self.assertTrue(e.botons["arbre"].isChecked())
        self.f.mostra_marques()  # pel menú, el botó també es prem
        self.assertTrue(e.botons["marques"].isChecked())
        e.botons["arbre"].click()
        self.assertIs(e.currentWidget(), self.f.arbre)

    def test_lateral_dret_amb_botons(self):
        """La barra del lateral dret tria entre metadades i mencions; F9 l'amaga i el torna a
        mostrar amb el mateix panell, i en tornar a obrir Noto es recorda quin era."""
        from noto.ui.config import config

        d = self.f.dret
        self.f.show()
        self.assertEqual(list(d.botons), ["metadades", "mencions", "etiquetes", "tasques", "esquema", "carpetes", "versions"])
        self.f.mostra_panell_dret("metadades")
        self.assertTrue(self.f.panell.isVisible())
        self.assertIsNone(self.f.mencions.objectiu)
        self.f.obre_element(self.anna)
        d.botons["mencions"].click()  # sense document al panell: el de l'editor
        self.assertTrue(self.f.mencions.isVisible())
        self.assertFalse(self.f.panell.isVisible())
        self.assertIs(self.f.mencions.objectiu, self.anna)
        self.assertEqual(config().value("finestra/panell_dret"), "mencions")
        self.f.a_panell.trigger()  # F9: s'amaga tot el lateral
        self.assertFalse(d.isVisible())
        self.f.a_panell.trigger()
        self.assertTrue(self.f.mencions.isVisible())
        # ↻: les del document obert.
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md"))
        self.f.mencions.b_document.click()
        self.assertEqual(self.f.mencions.objectiu, self.vault / "Idea.md")
        # Les metadades de l'escena hi tornen.
        self.f.obre_element(self.f.projecte.capitols[1])
        self.f.mostra_metadades_escena()
        self.assertEqual(d.actual(), "metadades")
        self.assertTrue(d.botons["metadades"].isChecked())

    def test_segueix_el_document_obert(self):
        """Amb les mencions a la vista, el panell passa al document que s'obre, però no als que
        s'obren des del mateix panell (per recórrer-ne les mencions)."""
        self.f.show()
        p = self.f.mostra_mencions(self.anna)
        neus = next(f for f in self.f.projecte.fitxes if f.titol == "Neus Roig")
        self.f.obre_element(neus)
        self.assertTrue(self.f._t_mencions.isActive())  # un moment després
        self.assertIs(p.objectiu, self.anna)
        self.f._t_mencions.stop()
        self.f._t_mencions.timeout.emit()
        self.assertIs(p.objectiu, neus)
        self.assertEqual(p.titol.text(), "Mencions de «Neus Roig»")
        # Anar a una menció obre un altre document: el panell s'hi queda.
        primer = p.llista.topLevelItem(0).child(0).child(0)
        p._ves(primer, ves=False)
        self.assertIsNot(self.f.element, neus)
        self.assertFalse(self.f._t_mencions.isActive())
        self.assertIs(p.objectiu, neus)
        # Una nota del vault, pel camí; amb el panell amagat, no es fa res.
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md"))
        self.f._t_mencions.stop()
        self.f._t_mencions.timeout.emit()
        self.assertEqual(p.objectiu, self.vault / "Idea.md")
        self.f.mostra_panell_dret("metadades")
        self.f.obre_element(self.anna)
        self.assertFalse(self.f._t_mencions.isActive())

    def test_totes_pregunta_i_nota_del_vault(self):
        preguntes = []
        self.f.pregunta_enllaca_mencions = lambda n, d: preguntes.append((n, d)) or False
        p = self.f.mostra_mencions(self.anna)
        self.assertEqual(self.f.enllaca_mencions(p.sense_enllac_de(p.llista.topLevelItem(1))), 0)
        self.assertEqual(preguntes, [(2, 2)])
        # Una nota del vault com a objectiu: el text que hi enllaça, amb el camí curt.
        (self.vault / "Fonts" / "Llibre.md").write_text("# Llibre\n\nVeg. [[Llibre]] i Llibre.\n",
                                                         encoding="utf-8", newline="\n")
        (self.projecte / "notes" / "sobre.md").write_text("Del [[Llibre]] i el llibre.\n",
                                                          encoding="utf-8", newline="\n")
        self.f.obre_projecte(self.projecte)
        self.f.obre_element(self.f.nota_del_vault(self.vault / "Idea.md"))
        p = self.f.mostra_mencions(self.vault / "Fonts" / "Llibre.md")
        self.assertEqual(p.titol.text(), "Mencions de «Llibre»")
        self.assertEqual([s[0] for s in self.files(p, 0)], ["sobre"])  # el Llibre mateix no compta
        self.f.pregunta_enllaca_mencions = lambda n, d: True
        self.assertEqual(self.f.enllaca_mencions(p.sense_enllac_de(p.llista.topLevelItem(1))), 1)
        self.assertIn("i el [[llibre]].", (self.projecte / "notes" / "sobre.md").read_text(encoding="utf-8"))


@unittest.skipIf(FinestraPrincipal is None or shutil.which("sh") is None or os.name != "posix",
                 "cal PySide6 i una shell POSIX")
class ModeEsclau(BaseFinestra):
    """Fitxer → Pi → Envia a la Pi (§29), amb una carpeta temporal que fa de Pi (`sh -c` en lloc d'ssh)."""

    def setUp(self):
        super().setUp()
        self._pi = tempfile.TemporaryDirectory()
        self.pi = Path(self._pi.name) / "noto"
        self.f.base_pi = [shutil.which("sh"), "-c"]
        self.f.carpeta_pi = str(self.pi)
        self.c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(self.c)

    def tearDown(self):
        self.f._pi_cami = None
        self.f.posicions.recorda_a_la_pi(None)
        super().tearDown()
        self._pi.cleanup()

    def sense_la_pi(self):
        """Com ssh quan no hi arriba; i a la xarxa tampoc no se'n troba cap."""
        self.f.base_pi = [shutil.which("sh"), "-c", "echo 'ssh: connect to host pi1b: No route to host' >&2; exit 255"]
        self.f.cerca_la_pi = lambda: None

    def test_aparella_amb_el_codi_de_la_pi(self):
        from proves.test_pi import PiQueAparella
        servidor = PiQueAparella(codi="482913")
        self.addCleanup(servidor.tanca)
        avisos = []
        self.f.avisa_pi = avisos.append
        self.f.port_aparella = servidor.port
        self.f.prefs.pi_adreca = "127.0.0.1"
        self.f.clau_per_a_la_pi = lambda: "ssh-ed25519 AAAAprova noto@prova"
        self.f.base_pi = [shutil.which("sh"), "-c", "echo 'BYOK Phileas 2.12.1'"]
        self.f.demana_codi_pi = lambda: None
        self.assertFalse(self.f.aparella_amb_la_pi())
        self.f.demana_codi_pi = lambda: "12345"
        self.assertFalse(self.f.aparella_amb_la_pi())
        self.assertIn("6 xifres", avisos.pop())
        self.f.demana_codi_pi = lambda: "000 000"
        self.assertFalse(self.f.aparella_amb_la_pi())
        self.assertIn("no ha acceptat el codi", avisos.pop())
        self.f.demana_codi_pi = lambda: "482 913"
        self.assertTrue(self.f.aparella_amb_la_pi())
        self.assertEqual(servidor.claus, ["ssh-ed25519 AAAAprova noto@prova"])
        self.assertEqual(avisos, [])
        self.assertIn("Aparellat amb la Pi «pi1b»", self.f.statusBar().currentMessage())
        # Aparellat, però l'ssh no hi entra (per exemple, la clau de la Pi ha canviat).
        self.f.base_pi = [shutil.which("sh"), "-c", "echo 'Host key verification failed.' >&2; exit 255"]
        self.assertFalse(self.f.aparella_amb_la_pi())
        self.assertIn("ssh-keygen -R 127.0.0.1", avisos.pop())

    def menu_pi(self, element):
        """Les accions del submenú Pi del botó dret de l'arbre, sobre `element`: envia, recupera i cancel·la."""
        self.f.arbre.setCurrentItem(self.f._items[id(element)])
        self._menu = self.f.menu_arbre()  # si se'n va, també les accions
        accio = next(a for a in self._menu.actions() if a.text() == "Pi (mode esclau)")
        return submenus(self._menu)[accio].actions()

    def test_el_submenu_pi_de_l_arbre(self):
        """Actua sobre el document de la fila, sense obrir-lo ni tocar el que és a l'editor."""
        self.f.avisa_pi = lambda text: self.fail(text)
        actives = lambda e: [a.isEnabled() for a in self.menu_pi(e)]  # noqa: E731
        altre = next(c for c in self.f.projecte.capitols if c is not self.c and not c.tancat)
        self.assertEqual(actives(altre), [True, False, False])
        self.menu_pi(altre)[0].trigger()
        self.assertTrue(self.f.a_la_pi(altre))
        self.assertIs(self.f.element, self.c)
        self.assertFalse(self.f.editor.isReadOnly())
        remot = self.pi / altre.cami.name
        self.assertEqual(remot.read_bytes(), altre.cami.read_bytes())
        self.assertEqual(actives(altre), [False, True, True])
        self.assertEqual(actives(self.c), [False, False, False])  # n'hi ha un altre de cedit
        # En recuperar-lo, el model i l'arbre ja tenen el que s'hi ha escrit.
        abans = altre.recompte()[0]
        remot.write_bytes(remot.read_bytes() + "\nTres paraules més.\n".encode())
        self.menu_pi(altre)[1].trigger()
        self.assertFalse(self.f.a_la_pi(altre))
        self.assertIs(self.f.element, self.c)
        self.assertIn("Tres paraules més.", altre.cami.read_text(encoding="utf-8"))
        self.assertEqual(altre.recompte()[0], abans + 3)
        self.assertEqual(self.f._items[id(altre)].text(1), str(abans + 3))
        # I cancel·lar.
        self.menu_pi(altre)[0].trigger()
        self.f.pregunta_cancella_cessio = lambda titol: titol == altre.titol
        self.menu_pi(altre)[2].trigger()
        self.assertFalse(self.f.a_la_pi(altre))
        self.assertEqual(actives(altre), [True, False, False])

    def test_el_submenu_pi_amb_el_document_bloquejat_i_el_pendent(self):
        altre = next(c for c in self.f.projecte.capitols if c is not self.c and not c.tancat)
        with mock.patch.object(type(altre), "tancat", True):
            self.assertFalse(self.menu_pi(altre)[0].isEnabled())
        self.sense_la_pi()
        self.f.pregunta_deixa_pendent = lambda titol, error: titol == altre.titol
        self.menu_pi(altre)[0].trigger()
        self.assertTrue(self.f.a_la_pi(altre))
        self.assertEqual([a.isEnabled() for a in self.menu_pi(altre)], [False, False, True])
        self.menu_pi(altre)[2].trigger()  # no ha sortit d'aquí: sense preguntar
        self.assertFalse(self.f.a_la_pi(altre))

    def test_ves_al_cedit(self):
        self.f.avisa_pi = lambda text: self.fail(text)
        accio = self.f.a_ves_al_cedit
        self.assertFalse(accio.isEnabled())
        self.assertFalse(self.f.ves_al_cedit())
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertTrue(accio.isEnabled())
        self.assertEqual(accio.text(), f"&Ves a «{self.c.titol}»")
        # Amb un altre document obert, l'arbre plegat i l'outliner a la vista.
        self.f.obre_element(next(c for c in self.f.projecte.capitols if c is not self.c))
        self.f.arbre.manuscrit().setExpanded(False)
        self.f.mostra_outliner(True)
        accio.trigger()
        self.assertIs(self.f.element, self.c)
        self.assertFalse(self.f.outliner_visible())
        self.assertIs(self.f.arbre.currentItem(), self.f._items[id(self.c)])
        self.assertTrue(self.f.arbre.manuscrit().isExpanded())
        # Sense el projecte obert, es pregunta si s'ha d'obrir.
        self.assertTrue(self.f.tanca_projecte())
        preguntes = []
        self.f.pregunta_obre_projecte_cedit = lambda titol, projecte: preguntes.append(projecte)
        self.assertFalse(self.f.ves_al_cedit())
        self.assertEqual(preguntes, [self.projecte])
        self.assertIsNone(self.f.projecte)
        self.f.pregunta_obre_projecte_cedit = lambda titol, projecte: True
        self.assertTrue(self.f.ves_al_cedit())
        self.assertEqual(self.f.element.cami, self.c.cami)
        self.f._deixa_la_pi()
        self.assertFalse(accio.isEnabled())
        self.assertEqual(accio.text(), "&Ves al document cedit")

    def test_el_submenu_pi_d_una_nota_del_vault(self):
        self.f.avisa_pi = lambda text: self.fail(text)
        with tempfile.TemporaryDirectory() as carpeta:
            vault = Path(carpeta).resolve() / "Vault"
            vault.mkdir()
            nota = vault / "Fonts" / "Nota.md"
            nota.parent.mkdir()
            nota.write_text("# Nota\n", encoding="utf-8", newline="")
            self.f.demana_vault = lambda: vault
            self.assertTrue(self.f.tria_vault())
            self.f._refresca_arbre()

            def accions():
                self.f.arbre.setCurrentItem(self.f._item_del_vault(nota))
                self._menu = self.f.menu_arbre()
                accio = next(a for a in self._menu.actions() if a.text() == "Pi (mode esclau)")
                return submenus(self._menu)[accio].actions()

            accions()[0].trigger()
            self.assertEqual(self.f._pi_cami, nota)
            self.assertIs(self.f.element, self.c)
            self.f._refresca_arbre()
            self.f._item_del_vault(nota).parent().setExpanded(False)
            self.assertTrue(self.f.ves_al_cedit())
            self.assertEqual(self.f.element.cami, nota)
            self.assertIs(self.f.arbre.currentItem(), self.f._item_del_vault(nota))
            (self.pi / "Nota.md").write_text("# Nota\n\nDe la Pi.\n", encoding="utf-8", newline="")
            accions()[1].trigger()
            self.assertIsNone(self.f._pi_cami)
            self.assertIn("De la Pi.", nota.read_text(encoding="utf-8"))

    def test_si_la_pi_no_deixa_entrar_ofereix_aparellar(self):
        avisos, preguntes = [], []
        self.f.avisa_pi = avisos.append
        self.f.base_pi = [shutil.which("sh"), "-c", "echo 'root@pi1b: Permission denied (publickey).' >&2; exit 255"]
        self.f.cerca_la_pi = lambda: self.fail("no s'ha de buscar la Pi: hi arriba")
        self.f.pregunta_aparella = lambda error: preguntes.append(error) or False
        self.assertFalse(self.f.envia_a_la_pi())
        self.assertEqual(len(preguntes), 1)
        self.assertIn("Permission denied", preguntes[0])
        self.assertEqual(avisos, [])
        self.assertIsNone(self.f._pi_cami)
        # Si s'aparella, es torna a enviar.
        self.f.pregunta_aparella = lambda error: True
        def aparella():
            self.f.base_pi = [shutil.which("sh"), "-c"]
            return True
        self.f.aparella_amb_la_pi = aparella
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertEqual(self.f._pi_cami, self.c.cami)

    def test_noto_no_parla_amb_la_pi_fins_que_se_li_diu(self):
        """Enviat, el document és captiu: ni escriure ni acabar a la Pi, ni tancar i tornar a
        obrir Noto, no fan cap connexió ni en canvien res aquí."""
        from noto.nucli import cessio, pi
        self.f.avisa_pi = lambda text: self.fail(text)
        self.assertTrue(self.f.envia_a_la_pi())
        remot, disc = self.pi / self.c.cami.name, self.c.cami.read_bytes()
        nova = FinestraPrincipal()
        try:
            with mock.patch.object(pi, "executa", side_effect=AssertionError("cap connexió")) as executa:
                remot.write_bytes(remot.read_bytes() + b"Escrit a la Pi.\n")
                (self.pi / "tancat").touch()  # s'ha sortit de Phileas
                QTest.qWait(1500)
                self.assertTrue(self.f.a_la_pi())
                self.assertTrue(self.f.tanca_projecte())
                self.assertEqual(self.f.posicions.a_la_pi()["cami"], str(self.c.cami))
                self.f.close()

                nova.base_pi, nova.carpeta_pi = self.f.base_pi, self.f.carpeta_pi
                nova.avisa_pi = self.f.avisa_pi
                self.assertTrue(nova.obre_projecte(self.projecte))
                QTest.qWait(1500)
                self.assertTrue(cessio.es_cedit(self.c.cami))
                self.assertEqual(self.c.cami.read_bytes(), disc)
                nova.obre_element(next(c for c in nova.projecte.capitols if c.cami == self.c.cami))
                self.assertTrue(nova.editor.isReadOnly())
                self.assertEqual(nova.l_estat.text(), "Cedit a la Pi")
                self.assertTrue(nova.a_recupera_pi.isEnabled())
                executa.assert_not_called()
            # Quan es demana, torna amb tot el que s'hi ha escrit.
            self.assertTrue(nova.recupera_de_la_pi())
            self.assertIn("Escrit a la Pi.", nova.editor.toPlainText())
            self.assertFalse(nova.editor.isReadOnly())
            self.assertIsNone(nova.posicions.a_la_pi())
            self.assertFalse(cessio.es_cedit(self.c.cami))
        finally:
            nova.close()
            nova.deleteLater()

    def espera(self, condicio, ms=8000):
        for _ in range(ms // 50):
            if condicio():
                return
            QTest.qWait(50)
        self.fail("no ha passat a temps")

    def deixa_pendent(self):
        self.sense_la_pi()
        self.f.avisa_pi = lambda text: self.fail(text)
        self.f.pregunta_deixa_pendent = lambda titol, error: True
        self.assertTrue(self.f.envia_a_la_pi())

    def test_mentre_espera_la_pi_la_finestra_respon(self):
        """ssh triga a dir que la Pi és apagada: la finestra no s'atura (l'escriptori diria que Noto
        no respon), surt un diàleg que no deixa tocar res i, en acabat, es pregunta si es deixa pendent."""
        from noto.ui.pi import DialegEspera
        self.sense_la_pi()
        self.f.base_pi[-1] = "sleep 1; " + self.f.base_pi[-1]
        fil_de_la_cerca, batecs, dialegs, preguntes = [], [], [], []
        self.f.cerca_la_pi = lambda: fil_de_la_cerca.append(threading.current_thread())

        def bateg():
            batecs.append(1)
            d = QApplication.activeModalWidget()
            if isinstance(d, DialegEspera):
                dialegs.append(d)
                d.close()  # ni la creu ni Esc no el tanquen
                QTest.keyClick(d, Qt.Key.Key_Escape)
                self.assertTrue(d.isVisible())
        t = QTimer(self.f, interval=50)
        t.timeout.connect(bateg)
        t.start()

        def pregunta(titol, error):
            t.stop()
            self.assertNotIsInstance(QApplication.activeModalWidget(), DialegEspera)
            preguntes.append(error)
            return True
        self.f.pregunta_deixa_pendent = pregunta
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertGreater(len(batecs), 3)
        self.assertEqual(len(set(map(id, dialegs))), 1)
        self.assertEqual(len(preguntes), 1)
        self.assertIsNot(fil_de_la_cerca[0], threading.main_thread())
        self.assertEqual(self.f.l_estat.text(), "Pendent d'enviar a la Pi")
        self.assertIsNone(QApplication.overrideCursor())

    def test_pendent_d_enviar_i_lliurat_quan_la_pi_respon(self):
        from noto.nucli import cessio
        self.f._t_pi.setInterval(100)
        self.deixa_pendent()
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertEqual(self.f.l_estat.text(), "Pendent d'enviar a la Pi")
        item = self.f._items[id(self.c)]
        self.assertTrue(item.toolTip(0).endswith("\nPendent d'enviar a la Pi"))
        self.assertFalse(self.f.a_recupera_pi.isEnabled())
        self.assertFalse(self.f.recupera_de_la_pi())
        self.assertTrue(self.f.a_cancella_pi.isEnabled())
        with self.assertRaisesRegex(cessio.DocumentCedit, "pendent"):
            cessio.comprova(self.c.cami)
        # Els intents que fallen no diuen res, i un de cada quatre la busca a la xarxa.
        cerques = []
        self.f.cerca_la_pi = lambda: cerques.append(1)
        self.f.statusBar().clearMessage()
        self.espera(lambda: cerques and self.f._pi_intents > 5)
        self.assertEqual(self.f.statusBar().currentMessage(), "")
        self.assertLess(len(cerques), self.f._pi_intents / 2)

        self.f.base_pi = [shutil.which("sh"), "-c"]  # s'engega la Pi
        self.espera(lambda: self.f._pi_pendent is None)
        self.assertEqual((self.pi / self.c.cami.name).read_bytes(), self.c.cami.read_bytes())
        self.assertTrue((self.pi / "obre").exists())
        self.assertEqual(self.f.l_estat.text(), "Cedit a la Pi")
        self.assertTrue(item.toolTip(0).endswith("\nCedit a la Pi"))
        self.assertNotIn("Pendent", item.toolTip(0))
        self.assertTrue(self.f.a_recupera_pi.isEnabled())
        self.assertNotIn("pendent", self.f.posicions.a_la_pi())
        # I aquí Noto torna a callar.
        self.assertFalse(self.f._t_pi.isActive())
        self.assertTrue(self.f.recupera_de_la_pi())

    def test_pendent_es_recorda_en_tancar_noto(self):
        self.deixa_pendent()
        self.f.close()
        self.assertFalse(self.f._t_pi.isActive())
        nova = FinestraPrincipal()
        try:
            nova.base_pi, nova.carpeta_pi = [shutil.which("sh"), "-c"], self.f.carpeta_pi
            self.assertTrue(nova.obre_projecte(self.projecte))
            self.assertIsNotNone(nova._pi_pendent)
            self.espera(lambda: nova._pi_pendent is None)
            self.assertEqual(nova._pi_cami, self.c.cami)
            self.assertTrue((self.pi / "obre").exists())
        finally:
            nova._deixa_la_pi()
            nova.close()
            nova.deleteLater()

    def test_cancella_un_enviament_pendent(self):
        self.deixa_pendent()
        self.f.pregunta_cancella_cessio = lambda titol: self.fail("no cal preguntar-ho")
        # Amb un intent en marxa, que hi arriba quan ja s'ha cancel·lat: el mateix intent el treu.
        self.f.base_pi = [shutil.which("sh"), "-c", 'sleep 0.5; exec sh -c "$0"']
        self.f._prova_de_lliurar()
        self.assertTrue(self.f.cancella_cessio())
        self.assertFalse(self.f.editor.isReadOnly())
        self.assertIsNone(self.f.posicions.a_la_pi())
        # Fins que el fil acaba: entre desar el document i dir-ne el nom a «obre» també hi ha un moment sense.
        self.espera(lambda: not any(t.name == "noto-pi" for t in threading.enumerate()))
        self.assertTrue((self.pi / self.c.cami.name).exists())
        self.assertFalse((self.pi / "obre").exists())
        self.assertFalse(self.f.a_la_pi())
        self.assertFalse(self.f._t_pi.isActive())
        # Es pot tornar a enviar sense cap còpia en conflicte.
        self.f.base_pi = [shutil.which("sh"), "-c"]
        self.escriu_al_final(" més")
        self.assertTrue(self.f.envia_a_la_pi())

    def test_pendent_i_la_pi_en_te_una_versio_que_no_ha_arribat(self):
        self.deixa_pendent()
        self.pi.mkdir(parents=True)
        (self.pi / self.c.cami.name).write_bytes(b"Mai arribat.\n")
        avisos = []
        self.f.avisa_pi = avisos.append
        self.f.base_pi = [shutil.which("sh"), "-c"]
        self.f._prova_de_lliurar()
        self.espera(lambda: avisos)
        self.assertIn("no havia arribat aquí", avisos[0])
        self.assertEqual(len(self.f.projecte.conflictes), 1)
        self.espera(lambda: not self.f.a_la_pi())
        self.assertFalse(self.f.editor.isReadOnly())

    def test_cancella_la_cessio(self):
        avisos, preguntes = [], []
        self.f.avisa_pi = avisos.append
        self.assertFalse(self.f.a_cancella_pi.isEnabled())
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertTrue(self.f.a_cancella_pi.isEnabled())
        self.f.pregunta_cancella_cessio = lambda titol: preguntes.append(titol) or False
        self.assertFalse(self.f.cancella_cessio())
        self.assertTrue(self.f.a_la_pi())
        self.f.pregunta_cancella_cessio = lambda titol: True
        self.assertTrue(self.f.cancella_cessio())
        self.assertEqual(preguntes, [self.c.titol])
        self.assertFalse((self.pi / "obre").exists())  # `esclau` ja no l'obrirà
        self.assertFalse(self.f.editor.isReadOnly())
        self.assertIsNone(self.f.posicions.a_la_pi())
        self.assertFalse(self.f.a_cancella_pi.isEnabled())

        # Es torna a enviar, amb canvis d'aquí i res de nou a la Pi: cap còpia en conflicte.
        self.escriu_al_final(" escrit aquí")
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertEqual(avisos, [])
        self.assertEqual((self.pi / self.c.cami.name).read_bytes(), self.c.cami.read_bytes())

    def test_cancella_sense_la_pi_i_el_que_hi_ha_no_es_trepitja(self):
        avisos = []
        self.f.avisa_pi = avisos.append
        self.f.pregunta_cancella_cessio = lambda titol: True
        self.assertTrue(self.f.envia_a_la_pi())
        self.sense_la_pi()
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertTrue(self.f.cancella_cessio())
        self.assertFalse(self.f.editor.isReadOnly())
        # A la Pi s'hi va escriure, i `.vist` diu que va arribar, però aquí no es va poder desar.
        remot = self.pi / self.c.cami.name
        remot.write_bytes(b"Mai arribat.\n")
        shutil.copy(remot, self.pi / f".{self.c.cami.name}.vist")
        self.f.base_pi = [shutil.which("sh"), "-c"]
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        self.assertFalse(self.f.envia_a_la_pi())
        self.assertIn("no havia arribat", avisos[-1])
        copies = [c for c in self.f.projecte.conflictes if "de la Pi" in c.cami.name]
        self.assertEqual([c.cami.read_bytes() for c in copies], [b"Mai arribat.\n"])
        self.assertTrue(self.f.envia_a_la_pi())

    def test_cedit_no_es_pot_canviar_de_cap_manera(self):
        from noto.nucli import cessio, gestio
        from noto.nucli import cerca_projecte as cp
        from noto.nucli import metadades as md
        avisos = []
        self.f.avisa_pi = avisos.append
        self.f._error_operacio = lambda titol, e: avisos.append(str(e))
        self.f.demana_titol = lambda *a: self.fail("no s'ha de preguntar res")
        self.assertTrue(self.f.envia_a_la_pi())
        altre = next(c for c in self.f.projecte.capitols if c is not self.c and not c.tancat)
        self.f.obre_element(altre)  # que no el salvi l'editor de només lectura
        disc = {p: p.read_bytes() for p in (self.projecte / "manuscrit").glob("*.md")}
        c, p = self.c, self.f.projecte

        for fes in (lambda: gestio.canvia_titol(p, c, "Un altre", permet_tancat=True),
                    lambda: gestio.retira(p, c, permet_tancat=True),
                    lambda: md.aplica(p.arrel, c, None, "estat", "revisat", permet_tancat=True),
                    lambda: cp.substitueix_element(c, "lorem", cp.Opcions(), "x")):
            with self.assertRaises(cessio.DocumentCedit):
                fes()
        self.assertFalse(c.modificat)  # el model tampoc no queda a mitges

        self.f._canvi_outliner(c, None, "estat", "revisat")
        self.assertIn("cedit a la Pi", self.f.statusBar().currentMessage())
        self.assertFalse(self.f.commuta_candau(c))
        self.assertEqual(self.f.estat_a_files([(c, None)], "revisat"), 0)
        self.assertFalse(self.f.mou_capitol(c, len(p.capitols)))
        self.assertIn("cedit a la Pi", avisos.pop())
        self.f._selecciona_a_l_arbre(c, None)
        self.assertFalse(self.f.canvia_titol())
        self.assertIn("cedit a la Pi", avisos.pop())
        self.assertFalse(self.f.retira_element())
        self.assertIn("cedit a la Pi", avisos.pop())
        self.assertFalse(self.f._prepara_escena(c))
        self.assertTrue(self.f._cap_tancat("Mou", c))
        self.assertEqual({q: q.read_bytes() for q in (self.projecte / "manuscrit").glob("*.md")}, disc)

    def test_el_cedit_es_marca_a_l_arbre_i_a_l_outliner(self):
        from noto.ui.arbre import ROL_CEDIT
        from noto.ui.outliner import ROL_CEDIT as ROL_OUTLINER
        self.f.show()
        self.f.mostra_outliner(True)
        item = lambda: self.f._items[id(self.c)]  # noqa: E731
        nom, ample = item().text(0), self.f.arbre.sizeHintForColumn(0)
        self.assertFalse(item().data(0, ROL_CEDIT))
        self.assertFalse(self.f.l_cedit.isVisible())
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertEqual(item().text(0), nom)  # la marca és una icona, no text
        self.assertTrue(item().toolTip(0).endswith("\nCedit a la Pi"))
        self.assertEqual([i for i in self.f._items.values() if i.data(0, ROL_CEDIT)], [item()])
        self.assertGreaterEqual(self.f.arbre.sizeHintForColumn(0), ample)
        self.assertTrue(self.f.l_cedit.isVisible())
        self.assertFalse(self.f.l_cedit.pixmap().isNull())
        fila = self.f.outliner._fila(self.c, None, 0)
        self.assertTrue(fila[0].data(ROL_OUTLINER))
        self.assertIn("Cedit a la Pi", fila[0].toolTip())
        self.assertFalse(fila[0].isEditable())
        self.f.grab()  # que els delegats la pintin
        self.f._refresca_arbre()
        self.assertTrue(item().data(0, ROL_CEDIT))
        self.assertTrue(self.f.recupera_de_la_pi())
        self.assertFalse(item().data(0, ROL_CEDIT))
        self.assertNotIn("Cedit", item().toolTip(0))
        self.assertFalse(self.f.l_cedit.isVisible())
        self.assertTrue(self.f.outliner._fila(self.c, None, 0)[0].isEditable())

    def test_si_no_es_pot_desar_el_que_torna_continua_cedit(self):
        self.assertTrue(self.f.envia_a_la_pi())
        remot = self.pi / self.c.cami.name
        self.f.pregunta_deixa_la_pi = lambda titol, error: False
        remot.write_bytes(remot.read_bytes() + b"El darrer.\n")
        with mock.patch("noto.ui.finestra.fitxer.desa", side_effect=OSError("disc ple")):
            self.assertFalse(self.f.recupera_de_la_pi())
            self.assertTrue(self.f.a_la_pi())
        self.assertTrue(self.f.recupera_de_la_pi())
        self.assertFalse(self.f.a_la_pi())
        self.assertIn(b"El darrer.", self.c.cami.read_bytes())

    def test_no_trepitja_una_versio_de_la_pi_que_no_ha_arribat(self):
        avisos = []
        self.f.avisa_pi = avisos.append
        self.pi.mkdir(parents=True)
        remot = self.pi / self.c.cami.name
        remot.write_bytes(b"Escrit a la Pi i mai recollit.\n")
        local = self.c.cami.read_bytes()
        self.assertFalse(self.f.envia_a_la_pi())
        self.assertFalse(self.f.a_la_pi())
        self.assertEqual(remot.read_bytes(), b"Escrit a la Pi i mai recollit.\n")
        self.assertEqual(self.c.cami.read_bytes(), local)
        copies = [c for c in self.f.projecte.conflictes if "de la Pi" in c.cami.name]
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].cami.read_bytes(), b"Escrit a la Pi i mai recollit.\n")
        self.assertIn(copies[0].cami.name, avisos[-1])
        self.assertIn("era a la Pi", self.f._items[id(copies[0])].toolTip(0))
        # En tornar a obrir el projecte no es torna a avisar: no és de cap eina de sincronització.
        with mock.patch("noto.ui.finestra.QMessageBox.warning") as avis:
            self.assertTrue(self.f.obre_projecte(self.projecte))
        avis.assert_not_called()
        self.c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(self.c)
        # Ja ha arribat aquí: ara sí que s'hi envia.
        self.assertTrue(self.f.envia_a_la_pi())
        self.assertEqual(remot.read_bytes(), self.c.cami.read_bytes())

    def test_un_document_d_un_altre_projecte_a_la_pi(self):
        avisos = []
        self.f.avisa_pi = avisos.append
        self.f.posicions.recorda_a_la_pi({"projecte": "/un/altre", "cami": "/un/altre/x.md", "titol": "Equis"})
        self.assertTrue(self.f.obre_projecte(self.projecte))
        self.assertFalse(self.f.envia_a_la_pi())
        self.assertIn("Equis", avisos[-1])
        self.assertFalse(self.f.a_la_pi())
        self.assertFalse(self.f.editor.isReadOnly())
        # Des d'aquest projecte també es pot cancel·lar (l'altre potser ja no hi és).
        self.f.pregunta_cancella_cessio = lambda titol: True
        self.assertTrue(self.f.cancella_cessio())
        self.assertTrue(self.f.envia_a_la_pi())

    def test_envia_escriu_alla_i_torna(self):
        disc = self.c.cami.read_bytes()
        self.escriu_al_final(" abans")  # el que no s'havia desat també hi va
        self.assertTrue(self.f.envia_a_la_pi())
        remot = self.pi / self.c.cami.name
        self.assertEqual(remot.read_bytes(), self.c.cami.read_bytes())
        self.assertNotEqual(self.c.cami.read_bytes(), disc)
        self.assertEqual((self.pi / "obre").read_text(encoding="utf-8").strip(), self.c.cami.name)
        self.assertTrue(self.f.editor.isReadOnly())
        self.assertTrue(self.f.a_la_pi())
        self.assertFalse(self.f.a_envia_pi.isEnabled())
        self.assertTrue(self.f.a_recupera_pi.isEnabled())
        self.assertEqual(self.f.l_estat.text(), "Cedit a la Pi")

        remot.write_bytes(remot.read_bytes() + "Escrit a la Pi, amb accents.\nFinal.\n".encode("utf-8"))
        self.assertTrue(self.f.recupera_de_la_pi())
        self.assertEqual(self.c.cami.read_bytes(), remot.read_bytes())
        self.assertIn("amb accents", self.f.editor.toPlainText())
        self.assertFalse(self.f.editor.document().isModified())
        self.assertTrue(self.f.editor.toPlainText().rstrip().endswith("Final."))
        self.assertFalse(self.f.editor.isReadOnly())
        self.assertTrue(self.f.a_envia_pi.isEnabled())
        self.assertFalse(self.f.a_recupera_pi.isEnabled())

    def test_un_sol_document_i_els_errors(self):
        avisos = []
        self.f.avisa_pi = avisos.append
        self.assertTrue(self.f.envia_a_la_pi())
        self.f.obre_element(next(c for c in self.f.projecte.capitols if c is not self.c and not c.tancat))
        self.assertFalse(self.f.editor.isReadOnly())  # un altre document: s'hi escriu
        self.assertFalse(self.f.envia_a_la_pi())
        self.assertIn("ja és cedit a la Pi", avisos[-1])

        # La Pi ja no hi és: es pregunta abans de tornar-hi a escriure aquí.
        shutil.rmtree(self.pi)
        preguntes = []
        self.f.pregunta_deixa_la_pi = lambda titol, error: preguntes.append(error) or False
        self.assertFalse(self.f.recupera_de_la_pi())
        self.assertTrue(self.f.a_la_pi(self.c))
        self.f.pregunta_deixa_la_pi = lambda titol, error: True
        self.assertTrue(self.f.recupera_de_la_pi())
        self.assertFalse(self.f.a_la_pi(self.c))

        self.f.base_pi = ["no-existeix-aquesta-ordre"]
        self.f.obre_element(self.c)
        self.assertFalse(self.f.envia_a_la_pi())
        self.assertIn("no-existeix-aquesta-ordre", avisos[-1])
        self.assertFalse(self.f.a_la_pi())

    def test_si_no_la_troba_la_busca_i_en_desa_l_adreca(self):
        sh = shutil.which("sh")
        bona = [sh, "-c"]
        # A «pi1b» no s'hi arriba (com ssh quan el nom no es resol); a la 192.168.1.173, sí.
        self.f._ordre_pi = lambda: bona if self.f.prefs.pi_adreca == "192.168.1.173" else [
            sh, "-c", "echo 'ssh: Could not resolve hostname pi1b' >&2; exit 255"]
        cerques = []
        self.f.cerca_la_pi = lambda: cerques.append(1) or "192.168.1.173"
        self.f.prefs.pi_adreca = "pi1b"
        try:
            self.assertTrue(self.f.envia_a_la_pi())
            self.assertEqual(cerques, [1])
            self.assertEqual(self.f.prefs.pi_adreca, "192.168.1.173")
            from noto.ui.preferencies import Preferencies
            self.assertEqual(Preferencies.llegeix().pi_adreca, "192.168.1.173")
            self.assertIn("192.168.1.173", self.f.statusBar().currentMessage())
            self.assertTrue(self.f.recupera_de_la_pi())
            self.assertEqual(cerques, [1])  # ja la té: no la torna a buscar

            # No hi és enlloc: es diu, i el document no queda bloquejat.
            avisos = []
            self.f.avisa_pi = avisos.append
            self.f.prefs.pi_adreca = "pi1b"
            self.f.cerca_la_pi = lambda: None
            self.f.pregunta_deixa_pendent = lambda titol, error: avisos.append(error) or False
            self.assertFalse(self.f.envia_a_la_pi())
            self.assertIn("Could not resolve", avisos[-1])
            self.assertIn("Tampoc no s'ha trobat", avisos[-1])
            self.assertFalse(self.f.a_la_pi())
            # Un error que no és de connexió (l'ordre remota falla) no fa buscar.
            self.f.cerca_la_pi = lambda: self.fail("no l'havia de buscar")
            self.f._ordre_pi = lambda: [sh, "-c", "echo 'cat: no hi és' >&2; exit 1"]
            self.assertFalse(self.f.envia_a_la_pi())
        finally:
            from noto.ui.preferencies import Preferencies
            self.f.prefs.pi_adreca = Preferencies.pi_adreca
            self.f.prefs.desa()


class EpubAlPanell(BaseFinestra):
    """Els llibres EPUB del vault, al panell de consulta (`01 - Format.md`, §19)."""

    def setUp(self):
        super().setUp()
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QColor, QImage
        self.vault = self.tmp / "vault"
        (self.vault / "Fonts").mkdir(parents=True)
        imatge = QImage(40, 20, QImage.Format.Format_RGB32)
        imatge.fill(QColor(200, 10, 10))
        dades = QByteArray()
        buffer = QBuffer(dades)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        imatge.save(buffer, "PNG")
        paragrafs = "".join(f"<p>Paràgraf {i} del primer capítol, prou llarg per omplir una línia.</p>"
                            for i in range(300))
        escriu_epub(self.vault / "Fonts/Llibre.epub",
                    [f'<h1>Primer</h1><p><img src="img/foto.png"/></p><p>Vegeu la '
                     f'<a href="cap2.xhtml#nota">nota</a> i el <a href="https://exemple.cat/">web</a>.</p>{paragrafs}',
                     f'<h1>Segon</h1><p>La balena blanca, al final.</p><p id="nota">La nota.</p>{paragrafs}'],
                    imatges={"img/foto.png": bytes(dades)})
        escriu_epub(self.vault / "Fonts/Xifrat.epub", ["<p>x</p>"], xifrats=("OEBPS/cap1.xhtml",))
        self.oberts = []
        self.f.obre_fora = lambda cami: self.oberts.append(cami) or True
        self.f.demana_vault = lambda: self.vault
        self.assertTrue(self.f.tria_vault())
        self.f.show()

    def test_al_panell(self):
        from noto.nucli import vault as vlt
        llibre = self.vault / "Fonts/Llibre.epub"
        self.assertEqual(vlt.tipus_de(llibre), vlt.EPUB)
        element = self.f.element
        self.assertTrue(self.f._obre_del_vault(vlt.Entrada(llibre, vlt.EPUB), activat=True))
        self.assertEqual(self.oberts, [])
        self.assertIs(self.f.element, element)  # l'editor no canvia
        c = self.f.consulta
        self.assertTrue(c.isVisible() and c.es_fitxer() and c.es_epub())
        self.assertIs(c.pila.currentWidget(), c.epub)
        self.assertEqual(c.titol.text(), "Llibre.epub")
        self.assertTrue(c.b_fora.isVisible())
        text = c.epub.text_cru()
        self.assertLess(text.index("Primer"), text.index("La balena blanca"))
        QTest.qWait(20)
        self.assertIn("noto-epub:0", c.epub._naturals)  # la imatge, llegida del zip
        self.f.consulta_element(element)  # un capítol hi torna a posar l'editor
        self.assertIs(c.pila.currentWidget(), c.editor)
        self.assertFalse(c.es_epub())

    def test_pagina_html_al_panell(self):
        from noto.nucli import vault as vlt
        pagina = self.vault / "Fonts/Article.html"
        pagina.write_text('<html><head><style>p {color: red}</style></head><body><h1>Article</h1>'
                          '<p>Vegeu la <a href="#nota">nota</a>.</p><h2>Notes</h2><p id="nota">La nota.</p>'
                          '</body></html>', encoding="utf-8", newline="\n")
        self.assertEqual(vlt.tipus_de(pagina), vlt.HTML)
        self.assertTrue(self.f.es_visible_al_panell(pagina))
        self.assertTrue(self.f._obre_del_vault(vlt.Entrada(pagina, vlt.HTML), activat=True))
        self.assertEqual(self.oberts, [])
        c = self.f.consulta
        self.assertTrue(c.es_epub())
        self.assertIs(c.pila.currentWidget(), c.epub)
        self.assertEqual(c.titol.text(), "Article.html")
        self.assertTrue(c.b_index.isVisible())  # els títols
        self.assertIn("La nota.", c.epub.text_cru())
        self.assertNotIn("color", c.epub.text_cru())
        self.assertIsNotNone(c.epub.on_es("d0-nota"))
        self.assertTrue(c.epub.ves_a_titol("Notes"))  # [[Article.html#Notes]]

    def test_pagina_html_amb_imatges_de_la_xarxa(self):
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QColor, QImage
        im = QImage(200, 100, QImage.Format.Format_RGB32)
        im.fill(QColor("#c88"))
        dades = QByteArray()
        buffer = QBuffer(dades)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        im.save(buffer, "PNG")
        buffer.close()
        url = "https://imatges.example/a.png"
        self.de_la_xarxa[url] = bytes(dades)
        pagina = self.vault / "Fonts/Web.html"
        pagina.write_text(f'<html><body><h1>Web</h1><p>Abans</p><img src="{url}"/>'
                          '<p>Text <img src="https://falla.example/b.png"/> enmig.</p></body></html>',
                          encoding="utf-8", newline="\n")
        c = self.f.consulta
        self.f._canvia_preferencia("mostra_imatges", False)
        self.assertTrue(self.f.consulta_fitxer(pagina))
        self.assertEqual(c.epub.toPlainText().count("\ufffc"), 0)  # amagades: res de la xarxa
        self.assertEqual(self.demanades_a_la_xarxa, [])
        self.f._canvia_preferencia("mostra_imatges", True)
        self.assertTrue(espera_fins(lambda: not self.f.imatges_xarxa.esperant(), 3000))
        self.assertTrue(espera_fins(lambda: c.epub.toPlainText().count("\ufffc") == 1, 3000))
        self.assertEqual(sorted(self.demanades_a_la_xarxa), ["https://falla.example/b.png", url])
        QTest.qWait(20)
        self.assertEqual(c.epub._naturals.get("noto-epub:0"), (200, 100))
        self.assertIn("Text enmig.", c.epub.text_cru())  # la que ha fallat, fora
        self.f._canvia_preferencia("mostra_imatges", False)
        self.assertEqual(c.epub.toPlainText().count("\ufffc"), 0)

    def test_amb_drm_s_obre_fora(self):
        xifrat = self.vault / "Fonts/Xifrat.epub"
        self.assertTrue(self.f.consulta_fitxer(xifrat))
        self.assertEqual(self.oberts, [xifrat])
        self.assertFalse(self.f.consulta.es_epub())

    def test_cerca_i_copia(self):
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llibre.epub"))
        c = self.f.consulta
        c.dona_focus()
        self.f.accions["cerca"].trigger()  # Ctrl+F amb el teclat al panell: la del llibre
        self.assertTrue(c.barra_cerca_epub.oberta)
        self.assertFalse(self.f.barra_cerca.oberta)
        QTest.keyClicks(c.barra_cerca_epub.cerca, "balena")
        c.barra_cerca_epub.refes(salta=True)
        self.assertEqual(len(c.barra_cerca_epub.rangs), 1)
        self.assertEqual(c.epub.textCursor().selectedText(), "balena")
        c.epub.copy()
        self.assertEqual(QApplication.clipboard().text(), "balena")
        self.f._escapa()
        self.assertFalse(c.barra_cerca_epub.oberta)

    def test_idea_porta_la_cita(self):
        proposades = []
        self.f.demana_idea = lambda idea: proposades.append(idea)
        self.f.activateWindow()
        QTest.qWaitForWindowActive(self.f)
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llibre.epub"))
        c = self.f.consulta
        cursor = c.epub.document().find("La balena blanca")
        c.epub.setTextCursor(cursor)
        c.dona_focus()
        self.f.nova_idea()
        self.assertEqual((proposades[0].font, proposades[0].cita),
                         ("[[Llibre.epub#Segon|Llibre, «Segon»]]", "La balena blanca"))
        # Pel botó dret, encara que el teclat sigui a l'editor.
        self.f.editor.setFocus()
        menu = {a.text(): a for a in c.epub.menu_contextual(QPoint(0, 0)).actions()}
        menu["Crea una &idea amb aquest text…"].trigger()
        self.assertEqual(proposades[1], proposades[0])

    def test_recorda_on_s_era(self):
        llibre = self.vault / "Fonts/Llibre.epub"
        c = self.f.consulta
        self.assertTrue(self.f.consulta_fitxer(llibre))
        QTest.qWait(20)
        on = c.epub.document().find("Paràgraf 200 ").selectionStart()
        c.epub.situa(on)
        QTest.qWait(20)
        self.assertGreater(c.epub.verticalScrollBar().value(), 0)
        self.assertEqual(c.epub.posicio(), on)
        self.f.consulta_element(self.f.element)  # un altre document i, en tornar-hi, on era
        self.assertTrue(self.f.consulta_fitxer(llibre))
        QTest.qWait(20)
        self.assertEqual(c.epub.posicio(), on)
        # En tornar a obrir el projecte, també.
        self.f.close()
        g = FinestraPrincipal(obre_darrer=False)
        try:
            g.show()
            self.assertTrue(g.obre_projecte(self.projecte))
            QTest.qWait(50)
            self.assertTrue(g.consulta.es_epub())
            self.assertEqual(g.consulta.epub.posicio(), on)
        finally:
            g.close()

    def test_index_del_llibre(self):
        c = self.f.consulta
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llibre.epub"))
        QTest.qWait(20)
        self.assertTrue(c.b_index.isVisible())
        c.menu_index.aboutToShow.emit()
        accions = c.menu_index.actions()
        self.assertEqual([a.text() for a in accions], ["Primer", "Segon"])
        self.assertEqual([a.isChecked() for a in accions], [True, False])
        accions[1].trigger()
        QTest.qWait(20)
        self.assertEqual(c.epub.entrada_actual().titol, "Segon")
        self.assertEqual(len(c.enrere), 1)  # Enrere torna al principi
        self.assertTrue(self.f.consulta_enrere())
        self.assertEqual(c.epub.entrada_actual().titol, "Primer")
        self.f.consulta_element(self.f.element)  # un document de text: sense índex
        self.assertFalse(c.b_index.isVisible())

    def test_enllacos_del_llibre(self):
        from PySide6.QtCore import QUrl
        urls = []
        self.f.obre_url = lambda url: urls.append(url) or True
        c = self.f.consulta
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llibre.epub"))
        QTest.qWait(20)
        c.epub.anchorClicked.emit(QUrl("#d1-nota"))  # la nota, al document següent
        QTest.qWait(20)
        self.assertEqual(c.epub.posicio(), c.epub.document().find("La nota.").selectionStart())
        self.assertTrue(self.f.consulta_enrere())  # i Enrere hi torna
        self.assertEqual(c.epub.posicio(), 0)
        c.epub.anchorClicked.emit(QUrl("https://exemple.cat/"))
        self.assertEqual(urls, ["https://exemple.cat/"])

    def test_cita_i_enllac_al_capitol(self):
        from noto.nucli.enllacos import troba
        nota = self.vault / "Fonts/Notes.md"
        nota.write_text("# Notes\n", encoding="utf-8", newline="\n")
        self.f.obre_element(self.f.nota_del_vault(nota))
        c = self.f.consulta
        self.assertTrue(self.f.consulta_fitxer(self.vault / "Fonts/Llibre.epub"))
        self.assertFalse(self.f.cita_a_la_nota())  # sense selecció
        c.epub.setTextCursor(c.epub.document().find("La balena blanca"))
        self.assertIn(c.epub.accio_cita, c.epub.menu_contextual(QPoint(0, 0)).actions())
        self.assertTrue(self.f.cita_a_la_nota())
        self.assertEqual(self.f.editor.text_cru(),
                         "# Notes\n\n> La balena blanca\n>\n> — [[Llibre.epub#Segon|Llibre, «Segon»]]\n")
        # Ctrl+clic a l'enllaç de la cita: el llibre, en aquell capítol.
        c.epub.situa(0)
        QTest.qWait(20)
        self.assertTrue(self.f.segueix_enllac(troba("[[Llibre.epub#Segon|x]]")[0],
                                              origen=self.f.nota_del_vault(nota)))
        QTest.qWait(20)
        self.assertEqual(c.epub.entrada_actual().titol, "Segon")

    def test_inici_i_fi_a_l_epub(self):
        llibre = escriu_epub(self.vault / "Fonts/Llarg.epub",
                             [f"<h1>Capítol {k}</h1>" + "<p>Paràgraf.</p>" * 200 for k in range(3)])
        c = self.f.consulta
        self.assertTrue(self.f.consulta_fitxer(llibre))
        QTest.qWait(20)
        barra = c.epub.verticalScrollBar()
        self.assertGreater(barra.maximum(), 0)
        for mod in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier):
            barra.setValue(barra.maximum() // 2)
            QTest.keyClick(c.epub, Qt.Key.Key_End, mod)
            self.assertEqual(barra.value(), barra.maximum())
            QTest.keyClick(c.epub, Qt.Key.Key_Home, mod)
            self.assertEqual(barra.value(), barra.minimum())

    def test_llibre_llarg_amb_imatges_es_maqueta_sencer(self):
        """Encaixar les imatges toca el document mentre Qt el maqueta per parts: si es fa amb un
        canvi per imatge, la maqueta es pot donar per acabada amb la resta de blocs buits (el
        llibre, en blanc a partir d'un punt)."""
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QColor, QImage
        imatge = QImage(800, 1200, QImage.Format.Format_RGB32)
        imatge.fill(QColor(10, 10, 200))
        dades = QByteArray()
        buffer = QBuffer(dades)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        imatge.save(buffer, "PNG")
        text = "".join(f"<p>Paràgraf {i}, prou llarg per ocupar més d'una línia en un panell estret com aquest, "
                       "i encara una mica més.</p>" for i in range(400))
        capitols = [f'<h1>Capítol {k}</h1><p><img src="img/i{k}.png"/></p>{text}' for k in range(12)]
        llibre = escriu_epub(self.vault / "Fonts/Llarg.epub", capitols,
                             imatges={f"img/i{k}.png": bytes(dades) for k in range(12)})
        c = self.f.consulta
        c.resize(500, 700)
        self.f.consulta_element(self.f.element)  # la vista de l'EPUB, amagada a la pila
        self.assertTrue(self.f.consulta_fitxer(llibre))
        QTest.qWait(100)
        d = c.epub.document()
        d.documentLayout().blockBoundingRect(d.lastBlock())
        sense_linies = [b for b in (d.findBlockByNumber(i) for i in range(d.blockCount()))
                        if b.text().strip() and b.layout().lineCount() == 0]
        self.assertEqual(sense_linies, [])


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class SuggerimentsEnllac(BaseVault):
    """En escriure `[[`, una llista de documents per enllaçar (§6 ter)."""

    def escriu_al_final(self, element, text):
        f, e = self.f, self.f.editor
        self.assertTrue(f.obre_element(element))
        cursor = e.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        e.setTextCursor(cursor)
        QTest.keyClicks(e, text)
        self.addCleanup(e.document().setModified, False)

    def llista(self):
        l = self.f.editor.llista_suggeriments
        return [] if l.isHidden() else [l.item(i).data(Qt.ItemDataRole.UserRole).nom for i in range(l.count())]

    def final(self):
        text = self.f.editor.text_cru()
        return text[text.rindex("\n") + 1:]

    def test_sense_text_els_darrers_oberts_i_despres_alfabetic(self):
        from noto.nucli.noms import ordre_natural
        f = self.f
        cap = self.capitol("10-lorem-ipsum.md")
        self.assertTrue(f.obre_element(cap))
        f.posicions.recorda(f.projecte.arrel, "llocs/mas-roig.md", 0)
        f.posicions.recorda(f.projecte.arrel, "personatges/neus-roig.md", 0)
        self.escriu_al_final(cap, " [[")
        llista = self.llista()
        self.assertEqual(llista[:3], ["Neus Roig", "Mas Roig", "Pròleg"])  # el Pròleg era l'obert abans
        self.assertNotIn(cap.titol, llista)  # el document obert, no
        self.assertNotIn("Anna", llista)  # els àlies, només en escriure
        resta = llista[3:]
        self.assertEqual(resta, sorted(resta, key=ordre_natural))

    def test_s_ajusta_en_escriure_i_retorn_escriu_l_enllac(self):
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), " [[ann")
        self.assertEqual(self.llista()[:2], ["Anna", "Anna Puig"])
        QTest.keyClick(e, Qt.Key.Key_Down)
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertTrue(self.final().endswith(" [[Anna Puig]]"))
        self.assertEqual(e.textCursor().positionInBlock(), len(self.final()))  # darrere de `]]`
        self.assertEqual(self.llista(), [])
        e.document().undo()  # un sol pas
        self.assertTrue(self.final().endswith(" [[ann]]"))

    def test_tab_l_alies_i_esc_tanca(self):
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), " [[pou v")
        self.assertEqual(self.llista(), ["Pou vell"])
        QTest.keyClick(e, Qt.Key.Key_Tab)
        self.assertTrue(self.final().endswith(" [[Pou vell]]"))  # l'àlies ja hi porta
        QTest.keyClicks(e, " [[neu")
        self.assertTrue(self.llista())
        QTest.keyClick(e, Qt.Key.Key_Escape)
        self.assertEqual(self.llista(), [])
        self.assertTrue(self.final().endswith(" [[neu]]"))

    def test_maj_retorn_deixa_el_que_s_ha_escrit(self):
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), " [[Neus R")
        QTest.keyClick(e, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertTrue(self.final().endswith(" [[Neus R]]"))
        self.assertEqual(e.textCursor().positionInBlock(), len(self.final()))

    def test_un_alies_que_no_hi_porta_va_amb_el_titol(self):
        from noto.nucli import suggeriments as sg
        self.f.obre_element(self.capitol("10-lorem-ipsum.md"))
        s = sg.suggeriment("Inexistent", "", ("p", "personatges/anna-puig.md"), alies_de="Anna Puig")
        self.assertEqual(self.f.enllac_suggerit(s), "Anna Puig|Inexistent")
        self.assertEqual(self.f.enllac_suggerit(s, nomes_desti=True), "Anna Puig")

    def test_els_fitxers_del_vault(self):
        self.tria()
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), " [[llib")
        self.assertEqual(self.llista(), ["Llibre"])
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertTrue(self.final().endswith(" [[Llibre]]"))
        # des d'una nota del vault, com l'escriuria Obsidian
        self.escriu_al_final(self.f.nota_del_vault(self.vault / "Idea.md"), "")
        QTest.keyClick(e, Qt.Key.Key_Return)
        QTest.keyClicks(e, "[[foto")
        self.assertEqual(self.llista(), ["foto.png"])
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(self.final(), "[[foto.png]]")

    def test_titols_del_mateix_document(self):
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), " [[#")
        self.assertEqual(self.llista(), ["Lorem ipsum", "Dolor sit amet", "Consectetur"])  # l'ordre del text
        niv = [e.llista_suggeriments.item(i).data(Qt.ItemDataRole.UserRole).nivell for i in range(3)]
        self.assertEqual(niv, [1, 3, 3])
        QTest.keyClicks(e, "cons")
        self.assertEqual(self.llista(), ["Consectetur"])
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertTrue(self.final().endswith(" [[#Consectetur]]"))

    def test_titols_i_blocs_d_una_altra_nota(self):
        self.tria()
        (self.vault / "Fonts/Llibre.md").write_text(
            "# Llibre\n\nText de la nota. ^cita-1\n\n## Capítol | primer\n\nUn altre paràgraf\n^cita-2\n",
            encoding="utf-8", newline="\n")
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), " [[Llibre")
        self.assertEqual(self.llista(), ["Llibre"])
        QTest.keyClicks(e, "#")  # passa als títols de la nota escrita
        self.assertEqual(self.llista(), ["Llibre", "Capítol | primer"])
        QTest.keyClick(e, Qt.Key.Key_Down)
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertTrue(self.final().endswith(" [[Llibre#Capítol primer]]"))  # sense el `|`
        QTest.keyClicks(e, " [[Llibre#^")
        self.assertEqual(self.llista(), ["Text de la nota.", "Un altre paràgraf"])
        QTest.keyClicks(e, "2")
        self.assertEqual(self.llista(), ["Un altre paràgraf"])  # per l'id
        QTest.keyClick(e, Qt.Key.Key_Tab)
        self.assertTrue(self.final().endswith(" [[Llibre#^cita-2]]"), self.final())
        QTest.keyClicks(e, " [[No hi es#")
        self.assertEqual(self.llista(), [])

    def nota_amb_camp(self, linia, columna):
        """Una nota del vault amb `linia` a la capçalera i el cursor a `columna`."""
        self.tria()
        cami = self.vault / "Idea.md"
        cami.write_text(f"---\n{linia}\n---\n\nText.\n", encoding="utf-8", newline="\n")
        e = self.f.editor
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(cami)))
        self.addCleanup(e.document().setModified, False)
        cursor = e.textCursor()
        cursor.setPosition(4 + columna)
        e.setTextCursor(cursor)
        return e

    def camp(self):
        return self.f.editor.text_cru().split("\n")[1]

    def test_a_la_capcalera_entre_cometes(self):
        """`per_a` d'una nota del vault: un capítol del projecte i un dels seus apartats."""
        e = self.nota_amb_camp('per_a: ""', len('per_a: "'))
        QTest.keyClicks(e, "[[lorem")
        self.assertEqual(self.llista()[0], "Lorem ipsum")
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(self.camp(), 'per_a: "[[Lorem ipsum]]"')
        self.assertEqual(e.textCursor().positionInBlock(), len(self.camp()) - 1)  # abans de la cometa
        cursor = e.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Left, n=2)
        e.setTextCursor(cursor)
        QTest.keyClicks(e, "#dol")
        self.assertEqual(self.llista(), ["Dolor sit amet"])
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(self.camp(), 'per_a: "[[Lorem ipsum#Dolor sit amet]]"')

    def test_a_la_capcalera_sense_cometes(self):
        """Les cometes es posen en sortir de la línia, també si l'enllaç s'ha triat."""
        e = self.nota_amb_camp("per_a: ", len("per_a: "))
        QTest.keyClicks(e, "[[lorem")
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(self.camp(), "per_a: [[Lorem ipsum]]")
        QTest.keyClick(e, Qt.Key.Key_Down)
        e._posa_cometes_enllacos()
        self.assertEqual(self.camp(), 'per_a: "[[Lorem ipsum]]"')

    def test_en_una_llista_de_la_capcalera(self):
        """El `]]` de l'element següent no és el de l'enllaç que s'escriu."""
        e = self.nota_amb_camp('per_a: ["", "[[Llibre]]"]', len('per_a: ["'))
        QTest.keyClicks(e, "[[lorem")
        QTest.keyClick(e, Qt.Key.Key_Return)
        self.assertEqual(self.camp(), 'per_a: ["[[Lorem ipsum]]", "[[Llibre]]"]')

    def test_en_un_bloc_de_codi_no(self):
        e = self.f.editor
        self.escriu_al_final(self.capitol("10-lorem-ipsum.md"), "")
        e.insertPlainText("\n\n```\n")
        QTest.keyClicks(e, "[[lorem")
        self.assertEqual(self.llista(), [])


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class SuggerimentsTasca(BaseVault):
    """Els camps d'una tasca, amb `;` o Ctrl+Espai (§34)."""

    def setUp(self):
        super().setUp()
        self.tria()
        cami = self.vault / "Feina.md"
        cami.write_text("# Feina\n\n- [ ] Trucar", encoding="utf-8", newline="\n")
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(cami)))
        self.addCleanup(self.f.editor.document().setModified, False)
        from datetime import date
        self.f.editor.avui = lambda: date(2026, 12, 27)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.End)

    llista, final = SuggerimentsEnllac.llista, SuggerimentsEnllac.final

    def escriu(self, text):
        QTest.keyClicks(self.f.editor, text)

    def tecla(self, tecla):
        QTest.keyClick(self.f.editor, tecla)

    def test_amb_el_signe_fins_a_la_data(self):
        self.escriu(" a l'inici;")
        self.assertEqual(self.llista(), [])
        self.tecla(Qt.Key.Key_Backspace)
        self.escriu(" ;v")
        self.assertEqual(self.llista(), ["📅 Venciment"])
        self.tecla(Qt.Key.Key_Return)
        self.assertEqual(self.final(), "- [ ] Trucar a l’inici 📅 ")
        self.assertEqual(self.llista()[:2], ["avui", "demà"])  # de seguida, els dies
        self.escriu("dil")
        self.assertEqual(self.llista(), ["dilluns"])
        self.tecla(Qt.Key.Key_Tab)
        self.assertEqual(self.final(), "- [ ] Trucar a l’inici 📅 2026-12-28")
        self.assertEqual(self.llista(), [])
        # Darrere d'un 📅 (dues unitats d'UTF-16) també es compta bé.
        self.escriu(" ;alt")
        self.tecla(Qt.Key.Key_Return)
        self.assertEqual(self.final(), "- [ ] Trucar a l’inici 📅 2026-12-28 ⏫")
        self.assertEqual(self.llista(), [])
        self.f.editor.undo()  # un sol pas
        self.assertEqual(self.final(), "- [ ] Trucar a l’inici 📅 2026-12-28 ;alt")

    def test_retorn_i_esc_fan_el_de_sempre(self):
        self.escriu(" ;")
        self.assertEqual(len(self.llista()), 9)
        self.tecla(Qt.Key.Key_Escape)
        self.assertEqual(self.llista(), [])
        self.assertEqual(self.final(), "- [ ] Trucar ;")
        self.tecla(Qt.Key.Key_Return)
        self.assertTrue(self.f.editor.text_cru().endswith("- [ ] Trucar ;\n- [ ] "))

    def test_amb_la_drecera(self):
        self.f.mostra_suggeriments()
        self.assertEqual(len(self.llista()), 9)
        self.escriu("s")  # s'hi escriu: era text
        self.assertEqual(self.llista(), [])
        self.f.mostra_suggeriments()
        self.tecla(Qt.Key.Key_Return)
        self.tecla(Qt.Key.Key_Down)
        self.tecla(Qt.Key.Key_Return)
        self.assertEqual(self.final(), "- [ ] Trucars 📅 2026-12-28")
        self.f.mostra_suggeriments()  # sobre la data, per canviar-la
        self.assertEqual(self.llista()[0], "avui")
        self.tecla(Qt.Key.Key_Return)
        self.assertEqual(self.final(), "- [ ] Trucars 📅 2026-12-27")
        self.f.mostra_suggeriments()
        self.tecla(Qt.Key.Key_Left)
        self.f.editor.moveCursor(QTextCursor.MoveOperation.Start)
        self.assertEqual(self.llista(), [])  # el cursor ja no hi és

    def test_un_enllac_darrere_d_un_emoji(self):
        self.f.editor.insertPlainText(" 📅 2027-01-15 ")  # QTest no sap teclejar un emoji
        self.escriu("[[Ide")
        self.assertEqual(self.llista()[0], "Idea")
        self.tecla(Qt.Key.Key_Return)
        self.assertEqual(self.final(), "- [ ] Trucar 📅 2027-01-15 [[Idea]]")


class SuggerimentsValors(BaseVault):
    """Els valors dels camps de la capçalera d'una nota del vault (§6 quater)."""

    NOTA = ("---\ntipus: fet\ncertesa: segura\nestat:\ntitol: \"\"\ntags: []\nfont: \"[[Llibre]]\"\n---\n\n# Nota\n")

    def setUp(self):
        super().setUp()
        certeses = ["probable", "segura", "segura", "segura", "dubtosa"]
        for i, c in enumerate(certeses):
            self.nota(f"Fets/f{i}.md", f"---\ntipus: fet\ncertesa: {c}\ntitol: Títol {i}\nestat: obert\n---\n")
            self.nota(f"Fonts/s{i}.md", "---\ntipus: font\nestat: per llegir\n---\n")
        self.obert = self.nota("Fets/nova.md", self.NOTA)
        self.tria()
        self.assertTrue(self.f._avanca_preparacio(5000))
        self.assertTrue(self.f.obre_element(self.f.nota_del_vault(self.obert)))
        self.addCleanup(self.f.editor.document().setModified, False)

    def nota(self, relatiu, text):
        cami = self.vault / relatiu
        cami.parent.mkdir(parents=True, exist_ok=True)
        cami.write_text(text, encoding="utf-8", newline="\n")
        return cami

    def linia(self, clau):
        return next(l for l in self.f.editor.text_cru().split("\n") if l.startswith(clau + ":"))

    def cursor_a(self, clau):
        """El cursor, al final de la línia del camp."""
        e = self.f.editor
        text = e.text_cru()
        i = text.index(f"\n{clau}:") + 1
        cursor = e.textCursor()
        cursor.setPosition(text.index("\n", i))
        e.setTextCursor(cursor)

    def clic(self, clau):
        e = self.f.editor
        self.cursor_a(clau)
        punt = e.cursorRect().center()
        QTest.mouseClick(e.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, punt)

    llista = SuggerimentsEnllac.llista

    def tecla(self, *tecles):
        for t in tecles:
            QTest.keyClick(self.f.editor, t)

    def test_un_clic_els_mostra_tots_i_retorn_escriu_el_triat(self):
        self.clic("certesa")
        self.assertEqual(self.llista(), ["segura", "dubtosa", "probable"])  # els més usats primer
        self.assertIsNone(self.f.editor.llista_suggeriments.triat())
        self.tecla(Qt.Key.Key_Down, Qt.Key.Key_Down, Qt.Key.Key_Return)
        self.assertEqual(self.linia("certesa"), "certesa: dubtosa")
        self.assertEqual(self.llista(), [])
        self.f.editor.document().undo()  # un sol pas
        self.assertEqual(self.linia("certesa"), "certesa: segura")

    def test_un_clic_a_la_llista_l_escriu(self):
        self.clic("certesa")
        l = self.f.editor.llista_suggeriments
        QTest.mouseClick(l.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         l.visualItemRect(l.item(2)).center())
        self.assertEqual(self.linia("certesa"), "certesa: probable")
        self.assertEqual(self.llista(), [])

    def test_amb_les_fletxes_no_s_obre(self):
        self.cursor_a("tipus")
        self.tecla(Qt.Key.Key_Down, Qt.Key.Key_Down)
        self.assertEqual(self.llista(), [])
        self.assertEqual(self.f.editor.textCursor().block().text(), "estat:")

    def test_un_valor_nou_i_retorn(self):
        """Retorn no canvia el que s'ha escrit per un valor que s'hi assembla."""
        self.cursor_a("certesa")
        self.tecla(*[Qt.Key.Key_Backspace] * 1)
        self.assertEqual(self.llista(), ["segura"])
        self.tecla(Qt.Key.Key_Return)
        self.assertEqual(self.linia("certesa"), "certesa: segur")
        self.assertEqual(self.llista(), [])

    def test_en_escriure_nomes_els_del_tipus_i_tab_completa(self):
        self.cursor_a("estat")
        self.tecla(Qt.Key.Key_Space)
        self.assertEqual(self.llista(), ["obert"])  # «per llegir» és de les fonts
        QTest.keyClicks(self.f.editor, "o")
        self.tecla(Qt.Key.Key_Tab)
        self.assertEqual(self.linia("estat"), "estat: obert")

    def test_tab_sense_haver_escrit_no_canvia_res(self):
        self.clic("certesa")
        self.tecla(Qt.Key.Key_Tab)
        self.assertEqual(self.linia("certesa"), "certesa: segura")
        self.assertEqual(self.f.editor.llista_suggeriments.triat().nom, "segura")

    def test_un_camp_obert_nomes_amb_la_drecera(self):
        self.clic("titol")
        self.assertEqual(self.llista(), [])
        self.cursor_a("titol")
        self.f.mostra_suggeriments()
        self.assertEqual(len(self.llista()), 5)
        self.tecla(Qt.Key.Key_Escape)
        self.assertEqual(self.llista(), [])

    def test_ni_llistes_ni_enllacos_ni_el_cos(self):
        for clau in ("tags", "font"):
            self.clic(clau)
            self.assertEqual(self.llista(), [], clau)
        self.f.mostra_suggeriments()
        self.assertEqual(self.llista(), [])

    def test_en_anar_a_un_altre_camp_es_tanca(self):
        self.clic("certesa")
        self.assertTrue(self.llista())
        self.cursor_a("estat")
        self.assertEqual(self.llista(), [])

    def test_a_un_capitol_no_n_hi_ha(self):
        self.assertTrue(self.f.obre_element(self.capitol("10-lorem-ipsum.md")))
        self.assertEqual(self.f.suggeriments_valor("certesa", ""), ([], False))
