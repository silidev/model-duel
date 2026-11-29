"""Unit-Tests für dir_diff.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from dir_diff import compare_directories
from test_base import DuelTestCase


class TestDirDiff(DuelTestCase):
    """Prüft den anonymisierten Verzeichnisvergleich."""

    def test_diff_masks_paths_and_ignores_noise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            da = root / "secret_model_alpha"
            db = root / "secret_model_beta"
            (da / ".git").mkdir(parents=True)
            (da / ".git" / "HEAD").write_text("ref: main\n", encoding="utf-8")
            db.mkdir(parents=True)

            (da / "same.txt").write_text("ok\n", encoding="utf-8")
            (db / "same.txt").write_text("ok\n", encoding="utf-8")
            (da / "app.py").write_text("x = 1\n", encoding="utf-8")
            (db / "app.py").write_text("x = 2\n", encoding="utf-8")
            (db / "extra.txt").write_text("neu\n", encoding="utf-8")
            (da / "bin.dat").write_bytes(b"\x00\x01\x02")
            (db / "bin.dat").write_bytes(b"\x00\x03")

            diff = compare_directories(da, db)
            self.assertIn("Identische Dateien: 1", diff)
            self.assertIn("Nur in Verzeichnis B (1): extra.txt", diff)
            self.assertIn("Geänderte Dateien (2): app.py, bin.dat", diff)
            self.assertIn("Verzeichnis A/app.py", diff)
            self.assertIn("Verzeichnis B/app.py", diff)
            self.assertIn("[Binärdatei übersprungen: bin.dat]", diff)
            self.assertNotIn("secret_model_alpha", diff)
            self.assertNotIn("secret_model_beta", diff)
            self.assertNotIn(".git/HEAD", diff)

    def test_identical_directories_raise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "same"
            d.mkdir()
            with self.assertRaises(ValueError):
                compare_directories(d, d)


if __name__ == "__main__":
    unittest.main()
