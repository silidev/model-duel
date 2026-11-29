"""End-to-end unit tests for model_duel.py (CLI, validation, and judge default)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
from unittest import mock
import unittest

import model_duel
import remote_runner
from test_base import DuelTestCase


class TestModelDuelCli(DuelTestCase):
    """Verify CLI validation, missing-model errors, and blind preparation."""

    def _seed_conv(
        self,
        brain: Path,
        cid: str,
        model: str,
        answer: str,
        prompt: str = "Solve X",
        tool_calls: list[dict[str, object]] | None = None,
    ) -> None:
        logs = brain / cid / ".system_generated" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        resp: dict[str, object] = {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-11-29T10:00:04Z",
            "model": model,
            "input_tokens": 120,
            "cache_read_tokens": 30,
            "output_tokens": 45,
            "content": answer,
        }
        if tool_calls is not None:
            resp["tool_calls"] = tool_calls
        rows = [
            {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-11-29T10:00:00Z", "content": prompt},
            resp,
        ]
        (logs / "transcript.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def test_default_judge_model_is_neon_high(self) -> None:
        self.assertEqual(model_duel.DEFAULT_JUDGE_MODEL, "gemini-4-neon-high")

    def test_prepare_hides_mapping_and_blocks_same_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain, out = root / "brain", root / "out"
            self._seed_conv(brain, "cid-1", "gemini-4-hydrogen-medium", "Solution by gemini-4-hydrogen-medium")
            self._seed_conv(brain, "cid-2", "claude-opus-5-5-high", "Solution by claude-opus-5-5-high")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = model_duel.main([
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

            self._seed_conv(brain, "cid-3", "gemini-4-hydrogen-medium", "Another answer")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                fail_code = model_duel.main([
                    "prepare", "--conv1", "cid-1", "--conv2", "cid-3",
                    "--out-dir", str(out), "--brain-root", str(brain),
                ])
            self.assertEqual(fail_code, 2)
            self.assertIn("same model", stderr.getvalue())

    def test_dispatch_requires_explicit_distinct_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = model_duel.main([
                    "dispatch", "--model1", "gemini-4-hydrogen-medium",
                    "--prompt", "Task", "--out-dir", tmp,
                ])
            self.assertEqual(code, 2)
            self.assertIn("explicitly specified", stderr.getvalue())

            stderr2 = io.StringIO()
            with contextlib.redirect_stderr(stderr2):
                code2 = model_duel.main([
                    "dispatch", "--model1", "gemini-4-neon-high", "--model2", "gemini-4-neon-high",
                    "--prompt", "Task", "--out-dir", tmp,
                ])
            self.assertEqual(code2, 2)
            self.assertIn("identical", stderr2.getvalue())

    def test_dispatch_mocked_flow_with_two_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain, d1, d2, out = root / "brain", root / "d1", root / "d2", root / "out"
            self._seed_conv(brain, "run-1", "gemini-4-hydrogen-low", "Result 1")
            self._seed_conv(brain, "run-2", "gemini-4-neon-high", "Result 2")

            with mock.patch.object(remote_runner, "create_conversation", side_effect=["run-1", "run-2"]):
                with mock.patch.object(remote_runner, "wait_until_idle"):
                    stdout = io.StringIO()
                    with contextlib.redirect_stdout(stdout):
                        code = model_duel.main([
                            "dispatch", "--model1", "gemini-4-hydrogen-low", "--model2", "gemini-4-neon-high",
                            "--prompt", "Test", "--dir1", str(d1), "--dir2", str(d2),
                            "--out-dir", str(out), "--brain-root", str(brain),
                        ])
            self.assertEqual(code, 0)
            self.assertEqual((out / "blind_packet.md").is_file(), True)
            self.assertEqual((out / "reveal_key.json").is_file(), True)

    def test_dispatch_target_path_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "rules.md"
            target.write_text("base\n", encoding="utf-8")

            cases = [
                (["--target-path", str(target)], "--live-model is required"),
                (["--target-path", str(target), "--live-model", "other-model"], "must match"),
                (["--target-path", str(target), "--live-model", "m2", "--dir1", str(root / "a"), "--dir2", str(root / "b")], "Cannot combine"),
            ]
            for extra, expected in cases:
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = model_duel.main([
                        "dispatch", "--model1", "m1", "--model2", "m2",
                        "--prompt", "Edit", "--out-dir", str(root / "out"), *extra,
                    ])
                self.assertEqual(code, 2)
                self.assertIn(expected, stderr.getvalue())

    def test_dispatch_live_vs_copy_directory_tree_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain, out = root / "brain", root / "out"
            target_dir = root / "my_secret_pkg"
            (target_dir / "nested").mkdir(parents=True)
            (target_dir / "nested" / "app.py").write_text("val = 1\n", encoding="utf-8")
            captured_prompts: list[str] = []

            def fake_create(model: str, prompt: str, title: str, tags: tuple[str, ...]) -> str:
                captured_prompts.append(prompt)
                if model == "gemini-4-neon-high":
                    (target_dir / "nested" / "app.py").write_text("val = 2\n", encoding="utf-8")
                    self._seed_conv(brain, "live-1", model, "Updated live tree", prompt)
                    return "live-1"
                copy_app = out / "path_sandbox" / "copy_my_secret_pkg" / "nested" / "app.py"
                copy_app.write_text("val = 3\n", encoding="utf-8")
                self._seed_conv(
                    brain, "copy-1", model, "Updated copy tree", prompt,
                    tool_calls=[{"name": "edit_file", "args": {"Path": str(target_dir / "nested" / "app.py")}}],
                )
                return "copy-1"

            with mock.patch.object(remote_runner, "create_conversation", side_effect=fake_create):
                with mock.patch.object(remote_runner, "wait_until_idle"):
                    stdout = io.StringIO()
                    with contextlib.redirect_stdout(stdout):
                        code = model_duel.main([
                            "dispatch", "--model1", "gemini-4-neon-high", "--model2", "gemini-4-hydrogen-medium",
                            "--live-model", "gemini-4-neon-high", "--target-path", str(target_dir),
                            "--prompt", "Update val", "--out-dir", str(out), "--brain-root", str(brain),
                        ])
            self.assertEqual(code, 0)
            self.assertEqual(len(captured_prompts), 2)
            self.assertNotIn("ISOLATION RULE", captured_prompts[0])
            self.assertIn("isolated directory copy", captured_prompts[1])

            packet = (out / "blind_packet.md").read_text(encoding="utf-8")
            self.assertIn("Path Diff Comparison", packet)
            self.assertIn("nested/app.py", packet)
            self.assertNotIn("ISOLATION RULE", packet)
            self.assertNotIn("my_secret_pkg", packet)
            self.assertNotIn("copy_isolation_violations", packet)

            reveal = json.loads((out / "reveal_key.json").read_text(encoding="utf-8"))
            self.assertEqual(len(reveal["copy_isolation_violations"]), 1)

    def test_prepare_post_hoc_path_triple_dir_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain, out = root / "brain", root / "out"
            self._seed_conv(brain, "c1", "m1", "ans1")
            self._seed_conv(brain, "c2", "m2", "ans2")
            base, p1, p2 = root / "base_d", root / "d1", root / "d2"
            for d in (base, p1, p2):
                d.mkdir()
                (d / "f.txt").write_text("a\n", encoding="utf-8")
            (p1 / "f.txt").write_text("a\nb\n", encoding="utf-8")
            (p2 / "f.txt").write_text("a\nc\n", encoding="utf-8")

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                bad = model_duel.main([
                    "prepare", "--conv1", "c1", "--conv2", "c2",
                    "--baseline-path", str(base), "--out-dir", str(out), "--brain-root", str(brain),
                ])
            self.assertEqual(bad, 2)
            self.assertIn("all three", stderr.getvalue())

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                ok = model_duel.main([
                    "prepare", "--conv1", "c1", "--conv2", "c2",
                    "--baseline-path", str(base), "--path1", str(p1), "--path2", str(p2),
                    "--out-dir", str(out), "--brain-root", str(brain),
                ])
            self.assertEqual(ok, 0)
            self.assertIn("Path Diff Comparison", (out / "blind_packet.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
