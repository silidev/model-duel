"""End-to-End-Unit-Tests für model_duell.py (CLI, Validierung & Judge-Default)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
from unittest import mock
import unittest

import model_duell
import remote_runner
from test_base import DuelTestCase


class TestModelDuellCli(DuelTestCase):
    """Prüft CLI-Validierung, fehlende Modelle und blinde Aufbereitung."""

    def _seed_conv(self, brain: Path, cid: str, model: str, answer: str) -> None:
        logs = brain / cid / ".system_generated" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        rows = [
            {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-11-29T10:00:00Z", "content": "Löse X"},
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-11-29T10:00:04Z",
                "model": model,
                "input_tokens": 120,
                "cache_read_tokens": 30,
                "output_tokens": 45,
                "content": answer,
            },
        ]
        (logs / "transcript.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def test_default_judge_model_is_neon_high(self) -> None:
        self.assertEqual(model_duell.DEFAULT_JUDGE_MODEL, "gemini-4-neon-high")

    def test_prepare_hides_mapping_and_blocks_same_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            out = root / "out"
            self._seed_conv(brain, "cid-1", "gemini-4-hydrogen-medium", "Lösung von gemini-4-hydrogen-medium")
            self._seed_conv(brain, "cid-2", "claude-opus-5-5-high", "Lösung von claude-opus-5-5-high")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = model_duell.main([
                    "prepare", "--conv1", "cid-1", "--conv2", "cid-2",
                    "--out-dir", str(out), "--brain-root", str(brain),
                ])
            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["judge_model"], "gemini-4-neon-high")
            self.assertNotIn("A", payload)

            packet = (out / "blind_packet.md").read_text(encoding="utf-8")
            self.assertNotIn("gemini-4-hydrogen-medium", packet)
            self.assertNotIn("claude-opus-5-5-high", packet)
            self.assertNotIn("cid-1", packet)

            self._seed_conv(brain, "cid-3", "gemini-4-hydrogen-medium", "Andere Antwort")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                fail_code = model_duell.main([
                    "prepare", "--conv1", "cid-1", "--conv2", "cid-3",
                    "--out-dir", str(out), "--brain-root", str(brain),
                ])
            self.assertEqual(fail_code, 2)
            self.assertIn("demselben Modell", stderr.getvalue())

    def test_dispatch_requires_explicit_distinct_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = model_duell.main([
                    "dispatch", "--model1", "gemini-4-hydrogen-medium",
                    "--prompt", "Aufgabe", "--out-dir", tmp,
                ])
            self.assertEqual(code, 2)
            self.assertIn("explizit gewählt", stderr.getvalue())

            stderr2 = io.StringIO()
            with contextlib.redirect_stderr(stderr2):
                code2 = model_duell.main([
                    "dispatch", "--model1", "gemini-4-neon-high", "--model2", "gemini-4-neon-high",
                    "--prompt", "Aufgabe", "--out-dir", tmp,
                ])
            self.assertEqual(code2, 2)
            self.assertIn("identisch", stderr2.getvalue())

    def test_dispatch_mocked_flow_with_two_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            d1, d2, out = root / "d1", root / "d2", root / "out"
            self._seed_conv(brain, "run-1", "gemini-4-hydrogen-low", "Ergebnis 1")
            self._seed_conv(brain, "run-2", "gemini-4-neon-high", "Ergebnis 2")

            with mock.patch.object(remote_runner, "create_conversation", side_effect=["run-1", "run-2"]):
                with mock.patch.object(remote_runner, "wait_until_idle"):
                    stdout = io.StringIO()
                    with contextlib.redirect_stdout(stdout):
                        code = model_duell.main([
                            "dispatch", "--model1", "gemini-4-hydrogen-low", "--model2", "gemini-4-neon-high",
                            "--prompt", "Teste", "--dir1", str(d1), "--dir2", str(d2),
                            "--out-dir", str(out), "--brain-root", str(brain),
                        ])
            self.assertEqual(code, 0)
            self.assertEqual((out / "blind_packet.md").is_file(), True)
            self.assertEqual((out / "reveal_key.json").is_file(), True)


if __name__ == "__main__":
    unittest.main()
