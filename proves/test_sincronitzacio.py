from datetime import datetime

from noto.nucli import paperera, sincronitzacio
from noto.nucli.projecte import CopiaEnConflicte, Projecte

from .base import AmbCopia

import unittest


class Noms(unittest.TestCase):
    def test_copies_reconegudes(self):
        casos = {
            "10-x.sync-conflict-20261120-135948-ABCDEF7.md": "10-x.md",
            "a.b.sync-conflict-20261120-135948-Z9Z9Z9Z.md": "a.b.md",
            "10-x_conflict-20261120-135948.md": "10-x.md",
            "10-x (conflicted copy 2026-11-20 135948).md": "10-x.md",
            "10-x (conflicted copy Anna 2026-11-20 135948).md": "10-x.md",
            "10-x (Anna's conflicted copy 2026-11-20).md": "10-x.md",
            "10-x (Anna's conflicted copy 2026-11-20) (1).md": "10-x.md",
            "10-x (còpia en conflicte de Anna 2026-11-20).md": "10-x.md",
            "10-x (copia en conflicto de Anna 2026-11-20).md": "10-x.md",
            "projecte.sync-conflict-20261120-135948-ABCDEF7.md": "projecte.md",
        }
        for nom, original in casos.items():
            self.assertEqual(sincronitzacio.original_de(nom), original, nom)

    def test_noms_normals(self):
        for nom in [
            "10-x.md",
            "La guerra (el conflicte).md",
            "conflicte.md",
            "10-sync-conflict.md",
            "10-x (2026-11-20).md",
            "nota (1).md",
        ]:
            self.assertIsNone(sincronitzacio.original_de(nom), nom)

    def test_marques_de_git(self):
        self.assertTrue(sincronitzacio.te_marques_de_git(
            "a\n<<<<<<< HEAD\nmeu\n=======\nseu\n>>>>>>> origin/main\nb\n"
        ))
        self.assertTrue(sincronitzacio.te_marques_de_git("<<<<<<< HEAD\r\nx\r\n=======\r\ny\r\n>>>>>>> b\r\n"))
        self.assertFalse(sincronitzacio.te_marques_de_git("«<<<<<<<» és una marca de git.\n"))
        self.assertFalse(sincronitzacio.te_marques_de_git("=======\n>>>>>>> x\n<<<<<<< y\n"))


class AlProjecte(AmbCopia):
    def setUp(self):
        super().setUp()
        self.capitol = self.projecte / "manuscrit" / "10-lorem-ipsum.md"
        self.copia = self.projecte / "manuscrit" / "10-lorem-ipsum.sync-conflict-20261120-135948-ABCDEF7.md"
        self.copia.write_bytes(self.capitol.read_bytes() + "Escrit a l'altra màquina.\n".encode())

    def test_no_es_un_capitol(self):
        p = Projecte.obre(self.projecte)
        self.assertNotIn(self.copia, [c.cami for c in p.capitols])
        self.assertEqual([c.cami for c in p.conflictes], [self.copia])
        c = p.conflictes[0]
        self.assertIsInstance(c, CopiaEnConflicte)
        self.assertEqual(c.relatiu_original, "manuscrit/10-lorem-ipsum.md")
        self.assertEqual(len(p.ids()), len({e.id for e in p.elements() if e.id}))
        self.assertEqual(p.resol("10-lorem-ipsum").cami, self.capitol)

    def test_no_s_hi_escriu(self):
        c = Projecte.obre(self.projecte).conflictes[0]
        c.capcalera.posa("estat", "un-de-nou")
        self.assertTrue(c.modificat)
        with self.assertRaises(PermissionError):
            c.desa()

    def test_copia_de_projecte_md(self):
        (self.projecte / "projecte (conflicted copy 2026-11-20 135948).md").write_text("---\n---\n", encoding="utf-8", newline="\n")
        (self.projecte / "altres (conflicted copy 2026-11-20 135948).md").write_text("x\n", encoding="utf-8", newline="\n")
        p = Projecte.obre(self.projecte)
        self.assertEqual(
            sorted(c.relatiu for c in p.conflictes),
            ["manuscrit/" + self.copia.name, "projecte (conflicted copy 2026-11-20 135948).md"],
        )

    def test_retira_a_la_paperera(self):
        p = Projecte.obre(self.projecte)
        dades = self.copia.read_bytes()
        desti = p.retira_conflicte(p.conflictes[0])
        self.assertFalse(self.copia.exists())
        self.assertEqual(desti.parent, self.projecte / ".paperera")  # com Fàbula: sense subcarpetes
        self.assertRegex(desti.name, r"^\d{8}-\d{6}-10-lorem-ipsum\.sync-conflict-.*\.md$")
        self.assertEqual(desti.read_bytes(), dades)
        self.assertEqual(p.conflictes, [])

    def test_paperera_no_sobreescriu(self):
        moment = datetime(2026, 11, 20, 12, 0, 0)
        (self.projecte / "notes" / "a.md").write_text("u", encoding="utf-8", newline="\n")
        a = paperera.retira(self.projecte, "notes/a.md", moment)
        (self.projecte / "notes" / "a.md").write_text("dos", encoding="utf-8", newline="\n")
        b = paperera.retira(self.projecte, "notes/a.md", moment)
        self.assertEqual((a.name, b.name), ("20261120-120000-a.md", "20261120-120000-1-a.md"))
        self.assertEqual((a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8")), ("u", "dos"))

    def test_marques_de_git_al_projecte(self):
        nota = self.projecte / "notes" / "idees.md"
        nota.write_text(nota.read_text(encoding="utf-8") + "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> x\n", encoding="utf-8", newline="\n")
        p = Projecte.obre(self.projecte)
        self.assertEqual([e.relatiu for e in p.amb_marques_de_git()], ["notes/idees.md"])
