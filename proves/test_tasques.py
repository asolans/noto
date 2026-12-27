"""Tasques `- [ ]` amb el format del connector Tasks d'Obsidian (`01 - Format.md`, §34)."""

import unittest
from datetime import date

from noto.nucli import tasques as tq


def una(linia):
    t, = tq.troba(linia)
    return t


class QueEsUnaTasca(unittest.TestCase):
    def test_marques_i_sagnats(self):
        for linia in ("- [ ] a", "* [ ] a", "+ [ ] a", "1. [ ] a", "2) [ ] a", "  - [ ] a", "\t- [ ] a",
                      "> - [ ] a", "- [ ]   a"):
            self.assertEqual([t.descripcio for t in tq.troba(linia)], ["a"], linia)

    def test_no_ho_son(self):
        for linia in ("- a", "[ ] a", "-[ ] a", "- [] a", "- [ab] a", "text - [ ] a", "- [enllaç](x) a", "- [?] dubte"):
            self.assertEqual(tq.troba(linia), [], linia)

    def test_capcalera_codi_i_notes(self):
        text = ("---\nx: |\n  - [ ] capçalera\n---\n- [ ] bona\n\n```tasks\n- [ ] codi\n```\n\n"
                "%%\n- [ ] nota\n%%\n\n<!--\n- [ ] comentari\n-->\n- [x] última")
        tasques = tq.troba(text)
        self.assertEqual([t.descripcio for t in tasques], ["bona", "última"])
        for t in tasques:  # les posicions són del text sencer
            self.assertEqual(text[t.inici:t.fi], t.linia)

    def test_buida(self):
        self.assertEqual(una("- [ ]").descripcio, "")
        self.assertEqual(una("- [ ] ").descripcio, "")

    def test_estats(self):
        for casella, estat, oberta in ((" ", tq.PER_FER, True), ("x", tq.FETA, False), ("X", tq.FETA, False),
                                       ("/", tq.COMENCADA, True), ("-", tq.CANCELADA, False), ("!", tq.PER_FER, True)):
            t = una(f"- [{casella}] a")
            self.assertEqual((t.estat, t.oberta), (estat, oberta), casella)


class Camps(unittest.TestCase):
    def test_tots(self):
        t = una("- [ ] Llegir [[Parker 1972|Parker]] #font 🆔 abc ⛔ d1, e-2 ⏫ 🔁 every 2 weeks 🏁 delete ➕ 2026-12-01 "
                "🛫 2026-12-02 ⏳ 2026-12-03 📅 2026-12-04 ❌ 2026-12-05 ✅ 2026-12-06 ^bloc-1")
        self.assertEqual(t.descripcio, "Llegir [[Parker 1972|Parker]] #font")
        self.assertEqual(t.visible, "Llegir Parker #font")
        self.assertEqual(t.etiquetes, ("font",))
        self.assertEqual((t.id, t.depen_de, t.prioritat), ("abc", ("d1", "e-2"), tq.ALTA))
        self.assertEqual((t.repeticio, t.en_acabar), ("every 2 weeks", "delete"))
        self.assertEqual([d.day for d in (t.creada, t.inici_previst, t.programada, t.venciment, t.cancelada, t.feta)],
                         [1, 2, 3, 4, 5, 6])

    def test_qualsevol_ordre_i_etiquetes_barrejades(self):
        t = una("- [ ] Fer-ho #a 📅 2026-12-04 #b 🔺 #c")
        self.assertEqual(t.descripcio, "Fer-ho #a #b #c")
        self.assertEqual((t.venciment, t.prioritat), (date(2026, 12, 4), tq.MAXIMA))

    def test_variants_dels_signes(self):
        for signe in ("📅", "📆", "🗓", "🗓\ufe0f"):
            self.assertEqual(una(f"- [ ] a {signe}2026-12-04").venciment, date(2026, 12, 4), signe)
        self.assertEqual(una("- [ ] a ⌛ 2026-12-04").programada, date(2026, 12, 4))

    def test_un_camp_enmig_del_text_es_text(self):
        """Com a Tasks: després d'un text que no és cap camp, no se'n busquen més."""
        t = una("- [ ] Era per al 📅 2026-12-04 però ja no")
        self.assertIsNone(t.venciment)
        self.assertEqual(t.descripcio, "Era per al 📅 2026-12-04 però ja no")

    def test_repetit_compta_el_de_l_esquerra(self):
        self.assertEqual(una("- [ ] a 📅 2026-12-01 📅 2026-12-09").venciment, date(2026, 12, 1))

    def test_data_que_no_existeix(self):
        t = una("- [ ] a 📅 2026-02-30")
        self.assertIsNone(t.venciment)
        self.assertEqual((t.descripcio, t.dates_dolentes), ("a", ("📅 2026-02-30",)))

    def test_quan(self):
        self.assertEqual(una("- [ ] a ⏳ 2026-12-01 📅 2026-12-04").quan, date(2026, 12, 4))
        self.assertEqual(una("- [ ] a ⏳ 2026-12-01").quan, date(2026, 12, 1))
        self.assertIsNone(una("- [ ] a 🛫 2026-12-01").quan)


class Llista(unittest.TestCase):
    AVUI = date(2026, 12, 27)

    def entrades(self, *textos):
        return tq.Index().totes(list(enumerate(textos)))

    def noms(self, grups):
        return [(clau, [e.tasca.descripcio for e in es]) for clau, es in grups]

    def test_per_data(self):
        es = self.entrades("- [ ] sense\n- [ ] lluny 📅 2027-01-04\n- [ ] set 📅 2027-01-03\n- [ ] avui ⏳ 2026-12-27\n",
                           "- [ ] tard 📅 2026-12-26\n- [ ] mal 📅 2026-02-30\n- [ ] avui alta 📅 2026-12-27 ⏫")
        self.assertEqual(self.noms(tq.agrupa(es, tq.PER_DATA, self.AVUI)), [
            (tq.DATA_DOLENTA, ["mal"]), (tq.ENDARRERIDES, ["tard"]), (tq.AVUI, ["avui alta", "avui"]),
            (tq.SETMANA, ["set"]), (tq.MES_ENDAVANT, ["lluny"]), (tq.SENSE_DATA, ["sense"])])

    def test_per_prioritat_i_per_document(self):
        es = self.entrades("- [ ] b\n- [ ] a 🔽", "- [ ] c 🔺")
        self.assertEqual(self.noms(tq.agrupa(es, tq.PER_PRIORITAT, self.AVUI)),
                         [(tq.MAXIMA, ["c"]), (tq.NORMAL, ["b"]), (tq.BAIXA, ["a"])])
        self.assertEqual(self.noms(tq.agrupa(es, tq.PER_DOCUMENT, self.AVUI)), [(0, ["b", "a"]), (1, ["c"])])

    def test_per_estat(self):
        es = self.entrades("- [-] fora\n- [x] fet\n- [ ] sense\n- [ ] aviat 📅 2026-12-29\n- [/] mig")
        self.assertEqual(self.noms(tq.agrupa(es, tq.PER_ESTAT, self.AVUI)), [
            (tq.COMENCADA, ["mig"]), (tq.PER_FER, ["aviat", "sense"]), (tq.FETA, ["fet"]), (tq.CANCELADA, ["fora"])])

    def test_filtra(self):
        es = self.entrades("- [ ] Càrrega #x\n- [/] mig\n- [x] fet\n- [-] fora")

        def noms(*a):
            return [e.tasca.descripcio for e in tq.filtra(es, *a)]
        self.assertEqual(noms(tq.PENDENTS), ["Càrrega #x", "mig"])
        self.assertEqual(noms(tq.COMENCADA), ["mig"])
        self.assertEqual(noms(tq.PER_FER), ["Càrrega #x"])
        self.assertEqual(noms(tq.FETES), ["fet"])
        self.assertEqual(len(noms(tq.TOTES)), 4)
        self.assertEqual(noms(tq.TOTES, "#X carrega"), ["Càrrega #x"])

    def test_index_recorda_mentre_no_canvia(self):
        i = tq.Index()
        a = i.de("f", "- [ ] a")
        self.assertIs(i.de("f", "- [ ] a"), a)
        self.assertEqual(i.de("f", "- [x] a")[0].estat, tq.FETA)

    def test_localitza(self):
        t = una("- [ ] a")
        self.assertEqual(tq.localitza("- [ ] a\n", t), (0, 7))
        self.assertEqual(tq.localitza("text\n\n- [ ] a\n", t), (6, 13))
        self.assertIsNone(tq.localitza("- [x] a\n", t))



class SenseData(unittest.TestCase):
    def test_filtre(self):
        """Les que surten a «Sense data»; una data que no existeix no s'amaga: s'ha d'arreglar."""
        entrades = tq.Index().totes([("a", "- [ ] res\n- [ ] inici 🛫 2027-01-01\n- [ ] venc 📅 2027-01-01\n"
                                           "- [ ] prog ⏳ 2027-01-01\n- [ ] mal 📅 2026-02-30\n")])
        self.assertEqual(len(tq.filtra(entrades)), 5)
        self.assertEqual([e.tasca.visible for e in tq.filtra(entrades, sense_data=False)], ["venc", "prog", "mal"])


if __name__ == "__main__":
    unittest.main()
