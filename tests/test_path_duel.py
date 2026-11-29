"""Unit tests for path_duel.py (files and directory trees)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from blind_sanitizer import clean_prompt
from isolation_audit import audit_copy_isolation
from path_duel import (
    build_copy_prompt,
    diff_paths_against_baseline,
    prepare_path_sandbox,
)
from test_base import DuelTestCase


class TestPathDuel(DuelTestCase):
    """Verify Live-vs-Copy sandboxing, baseline diffing, and isolation audit."""

    def test_prepare_file_sandbox_creates_identical_baseline_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "rules.md"
            target.write_text("# Rules\n- Rule 1\n", encoding="utf-8")

            baseline, copy_path = prepare_path_sandbox(target, root / "out")
            self.assertEqual(baseline.is_file(), True)
            self.assertEqual(copy_path.is_file(), True)
            self.assertEqual(baseline.read_text(encoding="utf-8"), target.read_text(encoding="utf-8"))
            self.assertEqual(copy_path.read_text(encoding="utf-8"), target.read_text(encoding="utf-8"))

    def test_prepare_dir_sandbox_copies_tree_ignores_noise_and_blocks_nesting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target_dir = root / "my_project"
            (target_dir / "sub").mkdir(parents=True)
            (target_dir / ".git").mkdir()
            (target_dir / "__pycache__").mkdir()
            (target_dir / "main.py").write_text("print('hi')\n", encoding="utf-8")
            (target_dir / "sub" / "helper.py").write_text("x = 1\n", encoding="utf-8")
            (target_dir / ".git" / "HEAD").write_text("ref: main\n", encoding="utf-8")
            (target_dir / "__pycache__" / "x.pyc").write_bytes(b"\x00\x01")

            baseline, copy_path = prepare_path_sandbox(target_dir, root / "out")
            self.assertEqual(baseline.is_dir(), True)
            self.assertEqual(copy_path.is_dir(), True)
            self.assertEqual((copy_path / "sub" / "helper.py").read_text(encoding="utf-8"), "x = 1\n")
            self.assertEqual((copy_path / ".git").exists(), False)
            self.assertEqual((copy_path / "__pycache__").exists(), False)

            with self.assertRaises(ValueError):
                prepare_path_sandbox(target_dir, target_dir / "nested_out")

    def test_diff_files_and_dirs_against_baseline_are_symmetric_and_blind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base, fa, fb = root / "baseline_secret.md", root / "copy_secret.md", root / "live_secret.md"
            base.write_text("line1\n", encoding="utf-8")
            fa.write_text("line1\nlineA\n", encoding="utf-8")
            fb.write_text("line1\nlineB\n", encoding="utf-8")

            fdiff = diff_paths_against_baseline(base, fa, fb)
            self.assertIn("### Candidate A vs. Baseline", fdiff)
            self.assertIn("+lineA", fdiff)
            self.assertIn("+lineB", fdiff)
            self.assertNotIn("secret", fdiff)

            db, da, dc = root / "base_secret_dir", root / "candA_secret", root / "candB_secret"
            for d in (db, da, dc):
                d.mkdir()
                (d / "a.txt").write_text("v0\n", encoding="utf-8")
            (da / "a.txt").write_text("vA\n", encoding="utf-8")
            (dc / "added.txt").write_text("new\n", encoding="utf-8")

            ddiff = diff_paths_against_baseline(db, da, dc)
            self.assertIn("Candidate A/a.txt", ddiff)
            self.assertIn("Candidate B/added.txt", ddiff)
            self.assertNotIn("secret_dir", ddiff)
            self.assertNotIn("candA", ddiff)

            with self.assertRaises(ValueError):
                diff_paths_against_baseline(db, fa, dc)

    def test_build_copy_prompt_stripped_by_clean_prompt(self) -> None:
        p_file = build_copy_prompt("Add rule 28", Path("C:/repo/AGENTS.md"), Path("C:/tmp/copy_AGENTS.md"))
        self.assertIn("isolated file copy", p_file)
        self.assertEqual(clean_prompt(p_file), "Add rule 28")

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "proj"
            d.mkdir()
            p_dir = build_copy_prompt("Refactor", d, Path(tmp) / "copy_proj")
            self.assertIn("isolated directory copy", p_dir)
            self.assertEqual(clean_prompt(p_dir), "Refactor")

    def test_audit_copy_isolation_catches_nested_dir_edit_and_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            target_dir = root / "live_tree"
            nested = target_dir / "sub" / "mod.py"
            nested.parent.mkdir(parents=True)
            nested.write_text("base\n", encoding="utf-8")
            copy_dir = root / "sandbox" / "copy_live_tree"

            def write_transcript(cid: str, calls: list[dict[str, object]]) -> None:
                logs = brain / cid / ".system_generated" / "logs"
                logs.mkdir(parents=True, exist_ok=True)
                row = {"step_index": 1, "type": "PLANNER_RESPONSE", "tool_calls": calls}
                (logs / "transcript.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")

            write_transcript("clean", [{"name": "edit_file", "args": {"Path": str(copy_dir / "sub" / "mod.py")}}])
            self.assertEqual(audit_copy_isolation("clean", target_dir, brain), ())

            write_transcript(
                "dirty",
                [
                    {"name": "edit_file", "args": {"Path": str(nested)}},
                    {"name": "run_command", "args": {"CommandLine": f'git -C "{target_dir}" commit -m "bad"'}},
                ],
            )
            violations = audit_copy_isolation("dirty", target_dir, brain)
            self.assertEqual(len(violations), 2)
            self.assertIn("edit_file", violations[0])
            self.assertIn("restricted git command", violations[1])


if __name__ == "__main__":
    unittest.main()
