"""Els camps d'una tasca mentre s'escriu (`01 - Format.md`, §34)."""

import unittest
from datetime import date

from noto.nucli import suggeriments_tasca as sgt

AVUI = date(2026, 12, 27)  # un diumenge


def noms(linia, demanat=False):
    """Què es proposa, amb el cursor a `|`; None si no hi ha res a triar."""
    col = linia.index("|")
    linia = linia.replace("|", "")
    ctx = sgt.context(linia, col, demanat)
    return None if ctx is None else [s.nom for s in sgt.proposa(linia, ctx, AVUI)]


def tria(linia, n=0, demanat=False):
    col = linia.index("|")
    linia = linia.replace("|", "")
    ctx = sgt.context(linia, col, demanat)
    nova, c = sgt.tria(linia, ctx, sgt.proposa(linia, ctx, AVUI)[n])
    return nova[:c] + "|" + nova[c:]


class Quan(unittest.TestCase):
    def test_nomes_amb_el_signe_darrere_d_un_espai(self):
        self.assertEqual(len(noms("- [ ] Trucar ;|")), 9)
        self.assertEqual(len(noms("- [ ] ;|")), 9)
        for linia in ("- [ ] Trucar|", "- [ ] Escriure l'inici|", "- [ ] pa;|", "- [ ] pa; vi|", "- [ ] pa ; |",
                      "Text ;|", "- pa ;|", "- [?] dubte ;|"):
            self.assertIsNone(noms(linia), linia)

    def test_filtra(self):
        self.assertEqual(noms("- [ ] Trucar ;v|"), ["📅 Venciment"])
        self.assertEqual(noms("- [ ] Trucar ;in|"), ["🛫 Dia d'inici"])
        self.assertEqual(noms("- [ ] Trucar ;prioritat al|"), ["⏫ Prioritat alta"])
        self.assertEqual(noms("- [ ] Trucar ;xyz|"), [])

    def test_no_els_que_ja_te(self):
        self.assertEqual(noms("- [ ] Trucar ⏫ 📅 2027-01-15 ;|"), ["⏳ Dia programat", "🛫 Dia d'inici", "🔁 Repetició"])
        self.assertNotIn("📅 Venciment", noms("- [ ] Trucar ;| 📅 2026-02-30"))

    def test_amb_la_drecera(self):
        self.assertEqual(len(noms("- [ ] Trucar|", demanat=True)), 9)
        self.assertEqual(noms("- [ ] Trucar 📅 2027-0|1-15", demanat=True)[0], "avui")
        self.assertIsNone(noms("Text|", demanat=True))
        self.assertIsNone(noms("- [| ] Trucar", demanat=True))


class Dies(unittest.TestCase):
    def valors(self, text):
        linia = f"- [ ] a 📅 {text}"
        ctx = sgt.context(linia, len(linia))
        return None if ctx is None else [s.valor for s in sgt.proposa(linia, ctx, AVUI)]

    def test_sense_text(self):
        n = noms("- [ ] a 📅 |")
        self.assertEqual(n[:5], ["avui", "demà", "demà passat", "dilluns", "dimarts"])
        self.assertEqual(n[-3:], ["d'aquí a 1 setmana", "d'aquí a 2 setmanes", "d'aquí a 1 mes"])

    def test_escrits(self):
        for text, esperat in (
                ("av", ["2026-12-27"]), ("dema", ["2026-12-28", "2026-12-29"]), ("dij", ["2026-12-31"]),
                ("diumenge", ["2027-01-03"]), ("3", ["2026-12-30", "2027-01-17", "2027-03-27"]),
                ("3 d", ["2026-12-30"]), ("2 setm", ["2027-01-10"]), ("15/1", ["2027-01-15"]), ("28/12", ["2026-12-28"]),
                ("15/1/2028", ["2028-01-15"]), ("15 de gener de 2027", ["2027-01-15"]),
                ("30/2", []), ("2027-0", []), ("xyz", [])):
            self.assertEqual(self.valors(text), esperat, text)
        self.assertIsNone(self.valors("2027-01-15"))
        self.assertIsNone(self.valors("2027-01-15 i més"))

    def test_repeticio(self):
        self.assertEqual(noms("- [ ] a 🔁 |")[:2], ["cada dia", "cada dia feiner"])
        self.assertEqual(noms("- [ ] a 🔁 cada set|"), ["cada setmana"])
        self.assertEqual(noms("- [ ] a 🔁 every week|"), [])


class Tria(unittest.TestCase):
    def test_un_camp(self):
        self.assertEqual(tria("- [ ] Trucar ;v|"), "- [ ] Trucar 📅 |")
        self.assertEqual(tria("- [ ] Trucar| ^b1", demanat=True), "- [ ] Trucar 📅 | ^b1")
        # Enmig de la descripció: el camp va al final, que és on es llegeix.
        self.assertEqual(tria("- [ ] Trucar ;v| a l'arxiu"), "- [ ] Trucar a l'arxiu 📅 |")
        self.assertEqual(tria("- [ ] Trucar 🔼 ;v|"), "- [ ] Trucar 🔼 📅 |")

    def test_la_prioritat(self):
        self.assertEqual(tria("- [ ] Trucar ;alta|"), "- [ ] Trucar ⏫|")
        self.assertEqual(tria("- [ ] Trucar ;alta| a l'arxiu 📅 2027-01-15"), "- [ ] Trucar |a l'arxiu 📅 2027-01-15 ⏫")

    def test_un_dia(self):
        self.assertEqual(tria("- [ ] Trucar 📅 dem|"), "- [ ] Trucar 📅 2026-12-28|")
        self.assertEqual(tria("- [ ] Trucar 📅| ^b1"), "- [ ] Trucar 📅 2026-12-27| ^b1")
        self.assertEqual(tria("- [ ] Trucar 📅 2027-01-|15 ⏫", 1, demanat=True), "- [ ] Trucar 📅 2026-12-28| ⏫")
        self.assertEqual(tria("- [ ] Regar 🔁 |", 2), "- [ ] Regar 🔁 every week|")


if __name__ == "__main__":
    unittest.main()
