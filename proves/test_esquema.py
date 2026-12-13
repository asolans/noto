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


if __name__ == "__main__":
    unittest.main()
