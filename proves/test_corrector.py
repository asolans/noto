import tempfile
import unittest
from unittest import mock
from pathlib import Path

from noto.nucli import corrector
from noto.nucli.corrector import DiccionariPersonal, paraules, paraules_de_noms

CATALA = corrector.troba_diccionari("ca") if corrector.biblioteca() else None
CASTELLA = corrector.troba_diccionari("es") if corrector.biblioteca() else None


class Paraules(unittest.TestCase):
    def test_talla_les_paraules(self):
        text = "L'Anna, la col·lecció d’aigua i el per-què 1936 digues-m'ho"
        self.assertEqual(
            [p for _, _, p in paraules(text)],
            ["L'Anna", "la", "col·lecció", "d’aigua", "i", "el", "per-què", "digues-m'ho"],
        )

    def test_noms(self):
        self.assertEqual(paraules_de_noms(["Anna Puig", "Mas Roig"]), {"Anna", "Puig", "Mas", "Roig"})


class Personal(unittest.TestCase):
    def test_afegeix_sense_tocar_la_resta(self):
        with tempfile.TemporaryDirectory() as d:
            p = DiccionariPersonal(Path(d))
            self.assertEqual(p.paraules(), [])
            p.afegeix("Puig")
            p.afegeix("Puig")
            self.assertEqual(p.cami.read_bytes(), b"Puig\n")
            p.cami.write_bytes(b"# noms\r\nNeus")
            p.afegeix("Roig")
            self.assertEqual(p.cami.read_bytes(), b"# noms\r\nNeus\r\nRoig\r\n")
            self.assertEqual(p.paraules(), ["Neus", "Roig"])


class DiccionarisPropis(unittest.TestCase):
    """Noto porta el català i el castellà (Windows, o el Flatpak sense l'idioma)."""

    def test_hi_son(self):
        for nom in ("ca", "es_ES"):
            for ext in (".aff", ".dic"):
                self.assertTrue((corrector.DICCIONARIS_PROPIS / f"{nom}{ext}").is_file(), nom + ext)

    def test_els_del_sistema_tenen_prioritat(self):
        self.assertEqual(corrector.carpetes_diccionaris()[-1], corrector.DICCIONARIS_PROPIS)

    @unittest.skipIf(corrector.biblioteca() is None, "no hi ha Hunspell")
    def test_es_poden_carregar(self):
        for nom, bona, dolenta in (("ca", "col·lecció", "colleccio"), ("es_ES", "acción", "accion")):
            d = corrector.Diccionari(corrector.DICCIONARIS_PROPIS / f"{nom}.aff",
                                     corrector.DICCIONARIS_PROPIS / f"{nom}.dic")
            self.assertTrue(d.es_correcta(bona), nom)
            self.assertFalse(d.es_correcta(dolenta), nom)


class Disponibles(unittest.TestCase):
    """Els idiomes que es poden triar a la barra d'estat: un per llengua."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        for nom in ("ca", "es_ES", "en_US"):
            for ext in (".aff", ".dic"):
                (d / f"{nom}{ext}").write_text("", encoding="utf-8", newline="\n")
        for nom, real in (("ca_ES", "ca"), ("es_MX", "es_ES"), ("es_AR", "es_ES")):
            for ext in (".aff", ".dic"):
                try:
                    (d / f"{nom}{ext}").symlink_to(d / f"{real}{ext}")
                except OSError:
                    self.skipTest("sense enllaços simbòlics")
        (d / "fr.aff").write_text("", encoding="utf-8", newline="\n")  # sense .dic: no compta
        self.carpetes = mock.patch.object(corrector, "carpetes_diccionaris", lambda: [d])
        self.carpetes.start()
        self.addCleanup(self.carpetes.stop)

    def test_una_per_llengua(self):
        self.assertEqual(corrector.idiomes_disponibles(), ["ca", "en", "es"])
        self.assertEqual(corrector.troba_diccionari("en")[0].name, "en_US.aff")
        self.assertEqual(corrector.troba_diccionari("es")[0].name, "es_ES.aff")

    def test_variants_en_fitxers_propis(self):
        """Com al Flatpak: cada variant del castellà és un fitxer, no un enllaç. Surt una sola llengua,
        i el seu diccionari és el d'Espanya."""
        d = corrector.carpetes_diccionaris()[0]
        for nom in ("es_CO", "es_PE", "ca_AD", "en_GB"):
            for ext in (".aff", ".dic"):
                (d / f"{nom}{ext}").write_text("", encoding="utf-8", newline="\n")
        self.assertEqual(corrector.idiomes_disponibles(), ["ca", "en", "es"])
        self.assertEqual(corrector.troba_diccionari("es")[0].name, "es_ES.aff")
        self.assertEqual(corrector.troba_diccionari("ca")[0].name, "ca.aff")

    def test_seguent(self):
        disp = corrector.idiomes_disponibles()
        self.assertEqual(corrector.idioma_seguent("ca", disp), "en")
        self.assertEqual(corrector.idioma_seguent("ca_ES", disp), "en")  # la mateixa llengua
        self.assertEqual(corrector.idioma_seguent("es_MX", disp), "ca")  # `es`, la darrera
        self.assertEqual(corrector.idioma_seguent("eo", disp), "ca")  # no n'hi ha: la primera
        self.assertIsNone(corrector.idioma_seguent("ca", []))

    def test_nom_amb_guionet(self):
        d = corrector.carpetes_diccionaris()[0]
        for ext in (".aff", ".dic"):
            (d / f"ca_ES-valencia{ext}").write_text("", encoding="utf-8", newline="\n")
        self.assertEqual(corrector.troba_diccionari("ca_ES-valencia")[0].name, "ca_ES-valencia.aff")
        self.assertNotIn("ca_ES-valencia", corrector.idiomes_disponibles())  # una variant: s'escriu a mà


@unittest.skipIf(CATALA is None, "no hi ha Hunspell o el diccionari català")
class Catala(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = corrector.Diccionari(*CATALA)

    def test_correctes(self):
        for p in ["col·lecció", "l'Anna", "l’aigua", "pingüí", "per-què", "d'aigua", "Perquè"]:
            self.assertTrue(self.d.es_correcta(p), p)

    def test_incorrectes_i_suggeriments(self):
        self.assertFalse(self.d.es_correcta("canço"))
        self.assertIn("cançó", self.d.suggeriments("canço"))

    def test_afegeix(self):
        self.assertFalse(self.d.es_correcta("Xqzwy"))
        self.d.afegeix("Xqzwy")
        self.assertTrue(self.d.es_correcta("Xqzwy"))


@unittest.skipIf(CASTELLA is None, "no hi ha Hunspell o el diccionari castellà")
class Castella(unittest.TestCase):
    def test_basic(self):
        d = corrector.Diccionari(*CASTELLA)
        self.assertTrue(d.es_correcta("camión"))
        self.assertIn("canción", d.suggeriments("cancion"))


class SenseDiccionari(unittest.TestCase):
    def test_idioma_inexistent(self):
        if corrector.biblioteca() is None:
            self.skipTest("no hi ha Hunspell")
        with self.assertRaises(corrector.CorrectorNoDisponible):
            corrector.Diccionari.per_idioma("xx_ZZ")


if __name__ == "__main__":
    unittest.main()
