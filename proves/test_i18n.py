"""Idioma de la interfície (P12): triar-lo, els catàlegs i el que segueix l'idioma del projecte."""

from __future__ import annotations

import collections
import re
import unittest

from noto import i18n
from noto.i18n import _, ngettext
from noto.nucli import gestio
from proves.eines import catalegs

# Els forats que el codi omple: si una traducció en perd o n'afegeix un, el text es trenca.
FORATS = re.compile(r"\{[^{}]*\}|%\(\w+\)s|%[a-zA-Z%]|\t|\n")
COM_ES_FA = "Per posar-los al dia: python3 proves/eines/catalegs.py actualitza"


class Tria(unittest.TestCase):
    def test_la_preferencia_mana(self):
        self.assertEqual(i18n.tria("es", ["ca-ES"]), "es")
        self.assertEqual(i18n.tria("ca", ["es_ES.UTF-8"]), "ca")

    def test_del_sistema_el_primer_que_te_traduccio(self):
        self.assertEqual(i18n.tria(i18n.SISTEMA, ["de-DE", "es-ES", "ca"]), "es")
        self.assertEqual(i18n.tria(i18n.SISTEMA, ["es_ES.UTF-8"]), "es")
        self.assertEqual(i18n.tria(i18n.SISTEMA, ["ca@valencia"]), "ca")

    def test_sense_cap_traduccio_es_el_catala(self):
        self.assertEqual(i18n.tria(i18n.SISTEMA, ["de-DE", "en-GB"]), "ca")
        self.assertEqual(i18n.tria(i18n.SISTEMA, []), "ca")
        self.assertEqual(i18n.tria("klingon", ["fr"]), "ca")


class Traduccio(unittest.TestCase):
    def tearDown(self):
        i18n.posa_idioma(i18n.ORIGINAL)

    def test_castella_i_tornar_al_catala(self):
        self.assertEqual(i18n.posa_idioma("es"), "es")
        self.assertEqual(i18n.idioma(), "es")
        self.assertEqual(_("&Fitxer"), "&Archivo")
        self.assertEqual(ngettext("{} paraula", "{} paraules", 1), "{} palabra")
        self.assertEqual(ngettext("{} paraula", "{} paraules", 5), "{} palabras")
        self.assertEqual(i18n.posa_idioma("ca"), "ca")
        self.assertEqual(_("&Fitxer"), "&Fitxer")

    def test_un_idioma_desconegut_es_el_catala(self):
        self.assertEqual(i18n.posa_idioma("xx"), "ca")
        self.assertEqual(_("&Fitxer"), "&Fitxer")

    def test_els_missatges_del_nucli_tambe(self):
        i18n.posa_idioma("es")
        with self.assertRaisesRegex(ValueError, "hace falta un título"):
            gestio.crea_projecte(".", "  ")


class Catalegs(unittest.TestCase):
    def test_cap_text_es_tradueix_en_importar(self):
        trobats = catalegs.textos_en_importar()
        self.assertEqual(trobats, [], "fora d'una funció, marca'ls amb N_() i tradueix-los on es fan servir")

    def test_tots_els_textos_es_poden_extreure(self):
        _entrades, avisos = catalegs.extreu()
        self.assertEqual(avisos, [])

    def test_hi_ha_els_idiomes_de_la_interficie(self):
        self.assertEqual(sorted([i18n.ORIGINAL, *catalegs.idiomes()]), sorted(i18n.IDIOMES))

    def test_els_catalegs_son_al_dia(self):
        codi = {e.clau for e in catalegs.extreu()[0]}
        for idioma in catalegs.idiomes():
            with self.subTest(idioma=idioma):
                capcalera, entrades = catalegs.llegeix_po(catalegs.cami_po(idioma))
                self.assertEqual({e.clau for e in entrades}, codi, COM_ES_FA)
                mo = catalegs.cami_po(idioma).with_suffix(".mo")
                self.assertEqual(mo.read_bytes(), catalegs.compila_mo(capcalera, entrades), COM_ES_FA)

    def test_les_traduccions_conserven_els_forats(self):
        for idioma in catalegs.idiomes():
            _cap, entrades = catalegs.llegeix_po(catalegs.cami_po(idioma))
            for e in entrades:
                originals = [e.msgid] + ([e.plural] if e.plural is not None else [])
                for n, traduccio in enumerate(e.msgstr):
                    if not traduccio:
                        continue
                    original = originals[min(n, len(originals) - 1)]
                    with self.subTest(idioma=idioma, text=original):
                        self.assertEqual(collections.Counter(FORATS.findall(traduccio)),
                                         collections.Counter(FORATS.findall(original)))
                        self.assertEqual(traduccio.count("&"), original.count("&"))
                        self.assertEqual(traduccio[:1] == " ", original[:1] == " ")
                        self.assertEqual(traduccio[-1:] == " ", original[-1:] == " ")

    def test_llegir_i_escriure_un_po_no_canvia_res(self):
        for idioma in catalegs.idiomes():
            cami = catalegs.cami_po(idioma)
            capcalera, entrades = catalegs.llegeix_po(cami)
            import tempfile
            from pathlib import Path

            with tempfile.TemporaryDirectory() as tmp:
                copia = Path(tmp) / "noto.po"
                catalegs.escriu_po(copia, capcalera, entrades)
                self.assertEqual(copia.read_bytes(), cami.read_bytes())


class Contingut(unittest.TestCase):
    """El contingut segueix l'idioma del projecte, no el de la interfície."""

    def test_plantilla_de_fabrica_en_l_idioma_del_projecte(self):
        catala = gestio.plantilla_de_fabrica("personatges")
        self.assertIn("## Caràcter", catala)
        self.assertIn("## Carácter", gestio.plantilla_de_fabrica("personatges", "es"))
        self.assertIn("## Carácter", gestio.plantilla_de_fabrica("personatges", "es-ES"))
        # les claus i el tipus no canvien
        self.assertIn("tipus: personatge", gestio.plantilla_de_fabrica("personatges", "es"))
        # sense la d'aquest idioma, la catalana
        self.assertEqual(gestio.plantilla_de_fabrica("personatges", "de"), catala)
        self.assertEqual(gestio.plantilla_de_fabrica("idees", "es"), gestio.plantilla_de_fabrica("idees"))
        self.assertEqual(gestio.plantilla_de_fabrica("personatges", "../es"), catala)

    def test_la_interficie_no_canvia_la_plantilla(self):
        try:
            i18n.posa_idioma("es")
            self.assertIn("## Caràcter", gestio.plantilla_de_fabrica("personatges", "ca"))
        finally:
            i18n.posa_idioma(i18n.ORIGINAL)


if __name__ == "__main__":
    unittest.main()
