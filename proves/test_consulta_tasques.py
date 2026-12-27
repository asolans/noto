"""Les consultes dels blocs ```tasks (`01 - Format.md`, §34)."""

import unittest
from datetime import date

from noto.nucli import consulta_tasques as ct
from noto.nucli import tasques as tq
from noto.nucli import tasques_lectura as tl

AVUI = date(2026, 12, 27)  # diumenge
TEXTOS = {
    "Fonts/Llibre 2.md": "- [ ] tard #font 📅 2026-12-20\n- [x] feta ✅ 2026-12-26\n  - [ ] filla 🛫 2027-01-10\n",
    "Fonts/Llibre 10.md": "- [ ] aviat 📅 2026-12-29 ⏫\n- [/] mig ⏳ 2026-12-27\n- [-] fora ❌ 2026-12-01\n",
    "Inici.md": "- [ ] sola #tema/a #font 🔽\n- [ ] mal 📅 2026-02-30\n- [ ] cada 🔁 every week 📅 2027-02-01 🆔 k1\n",
}
ENTRADES = tq.Index().totes(TEXTOS.items())


def resol(consulta, cami="Inici.md"):
    return ct.executa(ct.analitza(consulta, AVUI, cami), ENTRADES, lambda f: f, AVUI)


def noms(consulta, **k):
    return [e.tasca.visible.split(" ")[0] for _t, es in resol(consulta, **k).grups for e in es]


class Filtres(unittest.TestCase):
    def son(self, consulta, esperat):
        self.assertEqual(sorted(noms(consulta)), sorted(esperat.split()), consulta)

    def test_estat(self):
        self.son("not done", "tard filla aviat mig sola mal cada")
        self.son("done", "feta fora")
        self.son("status.type is IN_PROGRESS", "mig")
        self.son("status.type is not TODO", "feta mig fora")
        self.son("STATUS.TYPE IS cancelled", "fora")

    def test_dates(self):
        self.son("due before today", "tard")
        self.son("due after 2026-12-20", "aviat cada")
        self.son("due on or before 2026-12-29", "tard aviat")
        self.son("due 2026-12-29", "aviat")
        self.son("due next week", "aviat")
        self.son("due after next week", "cada")
        self.son("due 2026-12-20 2026-12-29", "tard aviat")
        self.son("due in 2 days", "aviat")
        self.son("due before in 2 weeks", "tard aviat")
        self.son("done yesterday", "feta")
        self.son("happens today", "mig")
        self.son("has due date", "tard aviat mal cada")
        self.son("due date is invalid", "mal")
        self.son("no due date\nnot done", "filla mig sola")

    def test_sense_inici_es_pot_comencar(self):
        self.son("starts before tomorrow\nnot done", "tard aviat mig sola mal cada")

    def test_prioritat_text_i_etiquetes(self):
        self.son("priority is high", "aviat")
        self.son("priority above none", "aviat")
        self.son("priority below none", "sola")
        self.son("priority is not none", "aviat sola")
        self.son("path includes fonts/llibre 1", "aviat mig fora")
        self.son("folder does not include Fonts", "sola mal cada")
        self.son("description includes AVI", "aviat")
        self.son("tags include #font", "tard sola")
        self.son("tag includes tema", "sola")
        self.son("no tags\nhas due date", "aviat mal cada")
        self.son("is recurring", "cada")
        self.son("id includes k", "cada")
        self.son("exclude sub-items\npath includes Llibre 2", "tard feta")

    def test_booleans(self):
        self.son("(due before today) OR (priority is high)", "tard aviat")
        self.son("NOT (done)\n(tags include font) AND (NOT (has due date))", "sola")
        self.son("((due today) OR (has due date)) AND NOT (is recurring)", "tard aviat mal")
        self.son("(tags include font) XOR (has due date)", "sola aviat mal cada")
        # AND lliga més que OR.
        self.son("(is recurring) OR (tags include font) AND (due before today)", "cada tard")

    def test_el_document_del_bloc(self):
        self.assertEqual(noms("path includes {{query.file.path}}\ndue before today", cami="Fonts/Llibre 2.md"), ["tard"])

    def test_comentaris_i_linies_partides(self):
        self.son("# comentari\n\n(due before today) \\\n   OR (is recurring)\nshort mode", "tard cada")

    def test_errors(self):
        for dolenta in ("due before demà", "filter by function true", "sort by colors", "group by colors", "hide colors",
                        "(done) (not done)", "(done", "(done) AND not done", "due before 2026-02-30", "limit molts",
                        "description regex matches /a/"):
            with self.assertRaises(ct.ErrorTasques, msg=dolenta) as c:
                ct.analitza("not done\n" + dolenta, AVUI)
            self.assertIn("«", str(c.exception))


class Rangs(unittest.TestCase):
    def test_rangs(self):
        for text, a, b in (("this week", (12, 21), (12, 27)), ("this month", (12, 1), (12, 31)),
                           ("2026-W52", (12, 21), (12, 27)), ("2026-Q4", (10, 1), (12, 31)), ("2026-11", (11, 1), (11, 30)),
                           ("last month", (11, 1), (11, 30)), ("2026", (1, 1), (12, 31)), ("last quarter", (7, 1), (9, 30)),
                           ("3 days ago", (12, 24), (12, 24)), ("a week ago", (12, 20), (12, 20))):
            self.assertEqual(ct.rang(text, AVUI), (date(2026, *a), date(2026, *b)), text)
        self.assertEqual(ct.rang("in 2 months", AVUI), (date(2027, 2, 27),) * 2)
        self.assertEqual(ct.rang("in 1 month", date(2027, 1, 31)), (date(2027, 2, 28),) * 2)
        self.assertEqual(ct.rang("next year", AVUI), (date(2027, 1, 1), date(2027, 12, 31)))
        for text in ("2026-W60", "2026-13", "monday", "", "9999 years"):
            self.assertIsNone(ct.rang(text, AVUI), text)


class OrdreIGrups(unittest.TestCase):
    def test_ordre_de_sempre(self):
        # La començada primer; després, per urgència.
        self.assertEqual(noms("not done"), ["mig", "tard", "aviat", "cada", "mal", "sola", "filla"])

    def test_ordena(self):
        self.assertEqual(noms("has due date\nsort by due"), ["mal", "tard", "aviat", "cada"])
        self.assertEqual(noms("has due date\nsort by due reverse"), ["cada", "aviat", "tard", "mal"])
        self.assertEqual(noms("not done\npath includes Fonts\nsort by filename\nsort by description reverse"),
                         ["tard", "filla", "mig", "aviat"])  # «Llibre 2» abans de «Llibre 10»

    def test_limits(self):
        r = resol("not done\nlimit 2")
        self.assertEqual((r.total, r.mostrades), (7, 2))
        r = resol("not done\ngroup by root\nlimit groups to 1 task")
        self.assertEqual([len(es) for _t, es in r.grups], [1, 1])

    def test_agrupa(self):
        def titols(c):
            return [(t, len(es)) for t, es in resol(c).grups]
        self.assertEqual(titols("not done\ngroup by filename"),
                         [(("Inici",), 3), (("Llibre 2",), 2), (("Llibre 10",), 2)])
        self.assertEqual(titols("not done\ngroup by due\npath includes Fonts"),
                         [(("2026-12-20",), 1), (("2026-12-29",), 1), (("Sense venciment",), 2)])
        self.assertEqual(titols("tags include font\ngroup by tags reverse"),
                         [(("#tema/a",), 1), (("#font",), 2)])
        self.assertEqual(titols("not done\npath includes Fonts\ngroup by status.type\ngroup by priority"),
                         [(("Començades", "Sense prioritat"), 1), (("Per fer", "Prioritat alta"), 1),
                          (("Per fer", "Sense prioritat"), 2)])
        self.assertEqual(resol("tags include font\ngroup by tags").mostrades, 2)

    def test_urgencia(self):
        def u(linia):
            return round(ct.urgencia(tq.troba(linia)[0], AVUI), 2)
        self.assertEqual(u("- [ ] a"), 1.95)
        self.assertEqual(u("- [ ] a 📅 2026-12-20 🔺"), 21.0)
        self.assertEqual(u("- [ ] a 📅 2027-03-01 🔽"), 2.4)
        self.assertEqual(u("- [ ] a ⏳ 2026-12-27 🛫 2026-12-28 ⏬"), 0.2)



class ALaLectura(unittest.TestCase):
    def posa(self, text, entrades=ENTRADES):
        tasques = []
        font = tl.FontTasques(lambda: entrades, lambda f: f, lambda f: f.removesuffix(".md"), lambda: AVUI, "Inici.md")
        return tl.posa(text, font, tasques), tasques

    def test_taula(self):
        text, tasques = self.posa("Abans\n\n```tasks\nnot done\nhas due date\ndue before 2027\n```\nDesprés")
        self.assertEqual(text.split("\n"), [
            "Abans", "", "", "| Tasca | Venciment | Document |", "| --- | --- | --- |",
            "| [tard \\#font](noto-tasca:0) | 2026-12-20 | Fonts\\/Llibre 2 |",
            "| [⏫ aviat](noto-tasca:1) | 2026-12-29 | Fonts\\/Llibre 10 |", "", "*2 tasques*", "", "Després"])
        self.assertEqual([t.tasca.venciment.day for t in tasques], [20, 29])

    def test_grups_i_opcions(self):
        text, _t = self.posa("```tasks\npath includes Llibre\ngroup by root\nhide backlink\nhide priority\nhide due date\n"
                             "hide tags\nlimit 3\n```\n")
        self.assertIn("**Fonts\\/** \\(3\\)", text)
        self.assertIn("*3 de 6 tasques*", text)
        self.assertNotIn("Document", text)
        self.assertNotIn("Venciment", text)
        self.assertNotIn("⏫", text)
        self.assertNotIn("font", text)
        self.assertIn("| Començada |", text)

    def test_les_fetes_ratllades(self):
        text, _t = self.posa("~~~ Tasks\ndone yesterday\n~~~")
        self.assertIn("| ~~[feta](noto-tasca:0)~~ | Feta | 2026-12-26 |", text)

    def test_cap_cella_buida_i_dates_en_una_columna(self):
        # Qt ajunta una cel·la buida amb la del costat: la data sortiria sota una altra columna.
        text, _t = self.posa("```tasks\nnot done\npath includes Llibre\nhide start date\n```")
        self.assertIn("| Tasca | Estat | Venciment | Programada | Document |", text)
        self.assertIn("| [mig](noto-tasca:0) | Començada | &nbsp; | 2026-12-27 |", text)
        text, _t = self.posa("```tasks\nnot done\n```", tq.Index().totes([
            ("a.md", "- [ ] x 📅 2026-02-30 ⏳ 2026-12-28\n- [ ] y 🔁 every week 🛫 2026-12-29\n- [ ] z")]))
        self.assertIn("| Tasca | Dates | Document |", text)
        self.assertIn(r"| 📅 2026-02-30 \(no existeix\)<br>⏳ 2026-12-28 |", text)
        self.assertIn("| 🛫 2026-12-29<br>🔁 every week |", text)
        self.assertIn("| &nbsp; |", text)

    def test_signes_que_trencarien_la_taula(self):
        text, _t = self.posa("```tasks\n```", tq.Index().totes([("a|b.md", "- [ ] x | *y* [[N|z]] https://a.cat")]))
        self.assertIn(r"[x \| \*y\* z https\:\/\/a\.cat](noto-tasca:0) | a\|b |", text)

    def test_error_buida_i_esperant(self):
        text, tasques = self.posa("```tasks\nnot done\nfilter by function 1\n```\nfi")
        self.assertIn("filter by function 1»", text)
        self.assertIn("```tasks\nnot done\nfilter by function 1\n```", text)
        self.assertTrue(text.endswith("fi"))
        self.assertEqual(tasques, [])
        self.assertIn("Cap tasca compleix", self.posa("```tasks\npath includes zzz\n```")[0])
        self.assertIn("preparant", self.posa("```tasks\ndone\n```", None)[0])

    def test_el_que_no_es_un_bloc_no_es_toca(self):
        for text in ("res", "```\ntasks\n```", "```tasks2\ndone\n```", "````md\n```tasks\ndone\n```\n````\n"):
            self.assertEqual(self.posa(text)[0], text)


if __name__ == "__main__":
    unittest.main()
