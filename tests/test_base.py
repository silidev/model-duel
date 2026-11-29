"""Gemeinsame Test-Basisklasse mit Pfad- und Funktions-Logging bei Fehlern."""

from __future__ import annotations

import inspect
from pathlib import Path
import sys
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


class DuelTestCase(unittest.TestCase):
    """Basisklasse, die bei jedem Fehlschlag Funktion, Datei und vollen Pfad meldet."""

    def fail(self, msg: object = None) -> None:
        full_path = Path(inspect.getfile(type(self))).resolve()
        detail = (
            f"[TEST-FEHLER] test={self._testMethodName} | "
            f"file={full_path.name} | path={full_path} | {msg}"
        )
        super().fail(detail)
