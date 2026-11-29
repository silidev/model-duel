"""Shared test base class logging function, file name, and full path on failure."""

from __future__ import annotations

import inspect
from pathlib import Path
import sys
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


class DuelTestCase(unittest.TestCase):
    """Base test case reporting function name, file name, and full path on failure."""

    def fail(self, msg: object = None) -> None:
        full_path = Path(inspect.getfile(type(self))).resolve()
        detail = (
            f"[TEST-FAIL] test={self._testMethodName} | "
            f"file={full_path.name} | path={full_path} | {msg}"
        )
        super().fail(detail)
