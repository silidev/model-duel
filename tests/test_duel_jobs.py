"""Unit tests for local_discovery.py, job_store.py, and duel_jobs.py."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import time
from unittest import mock
import unittest

import duel_jobs
from job_store import validate_job_params
from local_discovery import browse_filesystem, list_recent_conversations
from test_base import DuelTestCase


class TestDuelJobs(DuelTestCase):
    """Verify conversation discovery, path browsing, and persistent job execution."""

    def _seed_conv(self, brain: Path, cid: str, model: str, prompt: str, answer: str) -> None:
        logs = brain / cid / ".system_generated" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        rows = [
            {"step_index": 0, "type": "USER_INPUT", "created_at": "2026-11-29T10:00:00Z", "content": prompt},
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-11-29T10:00:05Z",
                "model": model,
                "input_tokens": 50,
                "cache_read_tokens": 10,
                "output_tokens": 20,
                "content": answer,
            },
        ]
        (logs / "transcript.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def test_list_recent_conversations_and_browse_filesystem(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            brain = root / "brain"
            self._seed_conv(brain, "c1", "gemini-4-neon-high", "<USER_REQUEST>\nHello\n</USER_REQUEST>", "Hi")
            convs = list_recent_conversations(10, brain)
            self.assertEqual(len(convs), 1)
            self.assertEqual(convs[0]["id"], "c1")
            self.assertEqual(convs[0]["prompt_preview"], "Hello")

            (root / "sub").mkdir()
            (root / "a.txt").write_text("x", encoding="utf-8")
            listing = browse_filesystem(str(root))
            entries = listing["entries"]
            self.assertEqual(isinstance(entries, list), True)
            assert isinstance(entries, list)
            names = [e["name"] for e in entries]
            self.assertEqual(names[:2], ["brain", "sub"])
            self.assertIn("a.txt", names)

    def test_job_manager_validation_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, brain = root / "data", root / "brain"
            mgr = duel_jobs.JobManager(data_dir, brain)

            with self.assertRaises(ValueError):
                mgr.start_job({"mode": "dispatch", "model1": "m1", "prompt": "Test"})
            with self.assertRaises(ValueError):
                mgr.start_job({"mode": "dispatch", "model1": "m1", "model2": "m1", "prompt": "Test"})
            with self.assertRaises(ValueError):
                mgr.start_job({"mode": "live_copy", "model1": "m1", "model2": "m2", "prompt": "Test"})

            run_out = data_dir / "runs"
            def fake_dispatch(*args: object, **kwargs: object) -> dict[str, object]:
                out_dir = args[6]
                assert isinstance(out_dir, Path)
                out_dir.mkdir(parents=True, exist_ok=True)
                pkt = out_dir / "blind_packet.md"
                rev = out_dir / "reveal_key.json"
                ver = out_dir / "blind_verdict.md"
                pkt.write_text("# Packet", encoding="utf-8")
                ver.write_text("# Blind Verdict", encoding="utf-8")
                rev.write_text(json.dumps({"judge_model": "gemini-4-neon-high"}), encoding="utf-8")
                return {
                    "blind_packet": str(pkt),
                    "reveal_key": str(rev),
                    "copy_isolation_violations": [],
                }

            def fake_judge(*args: object, **kwargs: object) -> dict[str, object]:
                return {"judge_conversation_id": "j-1", "report": "Final Judge Report"}

            with mock.patch.object(duel_jobs, "run_dispatch", side_effect=fake_dispatch):
                with mock.patch.object(duel_jobs, "run_judge", side_effect=fake_judge):
                    job = mgr.start_job({
                        "mode": "dispatch",
                        "model1": "gemini-4-neon-high",
                        "model2": "gemini-4-hydrogen-medium",
                        "prompt": "Compare outputs",
                    })
                    for _ in range(40):
                        cur = mgr.get_job(str(job["job_id"]))
                        if cur["status"] in ("done", "error"):
                            break
                        time.sleep(0.05)

            reloaded = duel_jobs.JobManager(data_dir, brain).get_job(str(job["job_id"]))
            self.assertEqual(reloaded["status"], "done")
            self.assertEqual(reloaded["report"], "Final Judge Report")
            self.assertEqual(reloaded["judge_conversation_id"], "j-1")
            self.assertEqual(run_out.is_dir(), True)

    def test_validate_job_params_timeout(self) -> None:
        base: dict[str, object] = {
            "mode": "dispatch",
            "model1": "gemini-4-neon-high",
            "model2": "gemini-4-hydrogen-medium",
            "prompt": "Compare outputs",
        }
        res_default = validate_job_params(dict(base))
        self.assertEqual(res_default[4], 600)

        res_zero = validate_job_params({**base, "timeout": 0})
        self.assertEqual(res_zero[4], 0)

        with self.assertRaises(ValueError):
            validate_job_params({**base, "timeout": -5})


if __name__ == "__main__":
    unittest.main()
