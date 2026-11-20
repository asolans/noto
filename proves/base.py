"""Utilitats comunes de les proves."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

DADES = Path(__file__).parent / "dades"
FABULA_LOREM = DADES / "fabula-lorem"


class AmbCopia(unittest.TestCase):
    """Cada prova treballa sobre una còpia del projecte de prova."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.projecte = self.tmp / "fabula-lorem"
        shutil.copytree(FABULA_LOREM, self.projecte, symlinks=True)

    def tearDown(self):
        self._tmp.cleanup()
