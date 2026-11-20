"""Proves de la interfície sense pantalla (`offscreen`). Se salten sense PySide6."""

import os
import tempfile
import unittest

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMessageBox

    from noto.nucli import corrector
    from noto.ui.finestra import FinestraPrincipal
except ImportError:  # pragma: no cover
    FinestraPrincipal = None

from .base import AmbCopia


@unittest.skipIf(FinestraPrincipal is None, "PySide6 no hi és")
class Finestra(AmbCopia):
    @classmethod
    def setUpClass(cls):
        cls._config = tempfile.TemporaryDirectory()
        os.environ["XDG_CONFIG_HOME"] = cls._config.name
        cls.app = QApplication.instance() or QApplication([])

    @classmethod
    def tearDownClass(cls):
        cls._config.cleanup()

    def setUp(self):
        super().setUp()
        self.missatges = []
        self._originals = (QMessageBox.question, QMessageBox.warning)
        QMessageBox.question = staticmethod(
            lambda *a, **k: self.missatges.append(a[1]) or QMessageBox.StandardButton.Yes
        )
        QMessageBox.warning = staticmethod(lambda *a, **k: self.missatges.append(a[1]))
        self.f = FinestraPrincipal()
        self.assertTrue(self.f.obre_projecte(self.projecte))

    def tearDown(self):
        # Primer es tanca (pot fer preguntes) i després es restauren els diàlegs.
        self.f.editor.document().setModified(False)
        self.f.close()
        QMessageBox.question, QMessageBox.warning = self._originals
        super().tearDown()

    def capitol(self, nom):
        return next(c for c in self.f.projecte.capitols if c.cami.name == nom)

    def bytes_(self):
        return {p: p.read_bytes() for p in self.projecte.rglob("*") if p.is_file()}

    def escriu_al_final(self, text):
        cursor = self.f.editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.f.editor.setTextCursor(cursor)
        if text.isascii() and text.isprintable():
            QTest.keyClicks(self.f.editor, text)  # com si s'escrivís
        else:
            cursor.insertText(text)  # QTest no sap teclejar salts de línia ni fora de l'ASCII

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
        self.assertEqual(self.missatges, ["Capítol tancat"])
        self.assertFalse(self.f.editor.isReadOnly())
        self.escriu_al_final("amb espai")
        self.assertTrue(self.f.desa())
        dades = c.cami.read_bytes()
        self.assertNotIn(b"\n", dades.replace(b"\r\n", b""))
        self.assertIn("amb espai".encode(), dades)
        self.assertIn(b"id: 7e4d2b90\r\n", dades)

    def test_conflicte_no_sobreescriu(self):
        c = self.capitol("10-lorem-ipsum.md")
        self.f.obre_element(c)
        c.cami.write_text("Un altre programa.\n", encoding="utf-8")
        self.escriu_al_final("z")
        self.assertFalse(self.f.desa())
        self.assertEqual(c.cami.read_text(encoding="utf-8"), "Un altre programa.\n")
        self.assertEqual(self.missatges, ["El fitxer ha canviat al disc"])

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
        self.f.a_corrector.setChecked(True)
        self.f._commuta_corrector(True)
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

    def test_tipografia(self):
        self.f.a_tipografia.setChecked(True)
        self.f._commuta("tipografia")(True, desa=False)
        c = self.capitol("5-proleg.md")
        self.f.obre_element(c)
        self.escriu_al_final("\n")
        self.escriu_al_final('--Va dir "hola" a l\'Anna...')
        self.assertTrue(self.f.editor.text_cru().endswith("\n—Va dir «hola» a l’Anna…"))
        # dins de la capçalera YAML no es toca res
        cursor = self.f.editor.textCursor()
        cursor.setPosition(len("---\nid: 0a1b2c3d"))
        self.f.editor.setTextCursor(cursor)
        QTest.keyClicks(self.f.editor, ' "x"')
        self.assertIn('id: 0a1b2c3d "x"\n', self.f.editor.text_cru())


if __name__ == "__main__":
    unittest.main()
