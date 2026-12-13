import unittest

from noto.nucli import esquema as es

TEXT = """---
titol: x
---
Pròleg de tres paraules.

# Capítol u #
Un dos.

## Secció
Tres quatre cinc.
### Escena
<!-- pov: Anna -->
Sis.
```
# no és un títol
```
Setext
======
Set.

Dos
---
- una llista
---
#etiqueta no és un títol
<!--
# tampoc
-->
"""


class Troba(unittest.TestCase):
    """L'esquema d'un document, com el de Phileas (§31)."""

    def test_titols(self):
        e = es.troba(TEXT)
        linies = TEXT.split("\n")
        self.assertEqual([(t.nivell, t.text) for t in e.titols],
                         [(1, "Capítol u"), (2, "Secció"), (3, "Escena"), (1, "Setext"), (2, "Dos")])
        self.assertEqual([linies[t.linia] for t in e.titols],
                         ["# Capítol u #", "## Secció", "### Escena", "Setext", "Dos"])
        for t in e.titols:
            self.assertEqual(TEXT[t.inici:].split("\n")[0], linies[t.linia])

    def test_paraules(self):
        e = es.troba(TEXT)
        # La secció i les subseccions; la capçalera YAML, els títols i els comentaris no compten
        # (el text d'un bloc de codi sí, com al recompte de sempre).
        self.assertEqual([t.paraules for t in e.titols], [10, 8, 5, 8, 7])
        self.assertEqual(e.abans, 4)
        self.assertEqual(e.total, 4 + 2 + 3 + 5 + 1 + 7)

    def test_on_es(self):
        e = es.troba(TEXT)
        self.assertIsNone(e.on_es(3))
        self.assertEqual(e.on_es(5), 0)
        self.assertEqual(e.on_es(13), 2)
        self.assertEqual(e.on_es(1000), 4)

    def test_sense_titols(self):
        e = es.troba("Només text.\n")
        self.assertEqual((e.titols, e.abans, e.total), ([], 2, 2))


class Mou(unittest.TestCase):
    """Moure una secció amb les subseccions, com Alt+↑/↓ a l'esquema de Phileas."""

    TEXT = "---\nid: x\n---\nAbans.\n# A\na\n## A1\nx\n### A1a\nz\n## A2\ny\n# B\nb\n\n\n"

    def mou(self, text, k, direccio):
        m = es.mou(text, es.troba(text), k, direccio)
        if m is None:
            return None
        nou = text[:m.inici] + m.nou + text[m.fi:]
        return nou, nou[m.titol:].split("\n")[0]

    def test_amunt_dins_del_pare(self):
        nou, titol = self.mou(self.TEXT, 3, -1)  # A2 per sobre d'A1 (amb A1a)
        self.assertEqual(nou, "---\nid: x\n---\nAbans.\n# A\na\n## A2\ny\n## A1\nx\n### A1a\nz\n# B\nb\n\n\n")
        self.assertEqual(titol, "## A2")

    def test_avall_amb_les_subseccions(self):
        nou, titol = self.mou(self.TEXT, 0, 1)  # A sencera per sota de B; les línies buides, al final
        self.assertEqual(nou, "---\nid: x\n---\nAbans.\n# B\nb\n# A\na\n## A1\nx\n### A1a\nz\n## A2\ny\n\n\n")
        self.assertEqual(titol, "# A")

    def test_als_extrems_no_es_mou(self):
        self.assertIsNone(self.mou(self.TEXT, 1, -1))  # A1 és la primera dins d'A
        self.assertIsNone(self.mou(self.TEXT, 3, 1))  # A2 és la darrera dins d'A
        self.assertIsNone(self.mou(self.TEXT, 2, 1))  # A1a no té germanes
        self.assertIsNone(self.mou(self.TEXT, 4, 1))

    def test_final_sense_salt_i_crlf(self):
        self.assertEqual(self.mou("# A\na\n# B\nb", 1, -1)[0], "# B\nb\n# A\na")
        self.assertEqual(self.mou("# A\r\na\r\n# B\r\nb", 0, 1)[0], "# B\r\nb\r\n# A\r\na")


if __name__ == "__main__":
    unittest.main()
