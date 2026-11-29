"""Unit tests for file_duel.py."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from blind_sanitizer import clean_prompt
from file_duel import (
    audit_copy_isolation,
    build_copy_prompt,
    diff_files_against_baseline,
    prepare_file_sandbox,
)
from test_base import DuelTestCase


class TestFileDuel(DuelTestCase):
    """Verify Live-vs-Copy sandbox, baseline diffing, and isolation audit."""

    def test_prepare_file_sandbox_creates_identical_baseline_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "rules.md"
            target.write_text("# Rules\n- Rule 1\n", encoding="utf-8")

            baseline, copy_path = prepare_file_sandbox(target, root / "out")
            self.assertEqual(baseline.is_file(), True)
            self.assertEqual(copy_path.is_file(), True)
            self.assertEqual(baseline.read_text(encoding="utf-8"), target.read_text(encoding="utf-8"))
            self.assertEqual(copy_path.read_text(encoding="utf-8"), target.read_text(encoding="utf-8"))

    def test_diff_files_against_baseline_is_symmetric_and_blind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "baseline_secret.md"
            fa = root / "copy_secret.md"
            fb = root / "live_secret.md"
            base.write_text("line1\n", encoding="utf-8")
            fa.write_text("line1\nlineA\n", encoding="utf-8")
            fb.write_text("line1\nlineB\n", encoding="utf-8")

            diff = diff_files_against_baseline(base, fa, fb)
            self.assertIn("### Candidate A vs. Baseline", diff)
            self.assertIn("### Candidate B vs. Baseline", diff)
            self.assertIn("+lineA", diff)
            self.assertIn("+lineB", diff)
            self.assertNotIn("secret", diff)

    def test_build_copy_prompt_stripped_by_clean_prompt(self) -> None:
        prompt = build_copy_prompt("Add rule 28", Path("C:/repo/AGENTS.md"), Path("C:/tmp/copy_AGENTS.md"))
        self.assertIn("ISOLATION RULE FOR THIS RUN", prompt)
        self.assertEqual(clean_prompt(prompt), "Add rule 28")

    def test_audit_copy_isolation_clean_and_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            target = root / "repo" / "GMD.md"
            target.parent.mkdir(parents=True)
            target.write_text("base\n", encoding="utf-8")
            copy_file = root / "sandbox" / "copy_GMD.md"

            def write_transcript(cid: str, calls: list[dict[str, object]]) -> None:
                logs = brain / cid / ".system_generated" / "logs"
                logs.mkdir(parents=True, exist_ok=True)
                row = {"step_index": 1, "type": "PLANNER_RESPONSE", "tool_calls": calls}
                (logs / "transcript.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")

            write_transcript("clean", [{"name": "edit_file", "args": {"Path": str(copy_file)}}])
            self.assertEqual(audit_copy_isolation("clean", target, brain), ())

            write_transcript(
                "dirty",
                [
                    {"name": "edit_file", "args": {"Path": str(target)}},
                    {"name": "run_command", "args": {"CommandLine": f'git -C "{target.parent}" commit -m "bad"'}},
                ],
            )
            violations = audit_copy_isolation("dirty", target, brain)
            self.assertEqual(len(violations), 2)
            self.assertIn("edit_file", violations[0])
            self.assertIn("restricted git command", violations[1])


if __name__ == "__main__":
    unittest.main()
