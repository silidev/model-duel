"""Unit-Tests für transcript_parser.py."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from test_base import DuelTestCase
from transcript_parser import detect_active_model, parse_conversation, resolve_logs_dir


class TestTranscriptParser(DuelTestCase):
    """Prüft das Parsen lokaler Transkripte inkl. gekürzter Felder."""

    def _write_logs(
        self,
        root: Path,
        conv_id: str,
        rows: list[dict[str, object]],
        full_rows: list[dict[str, object]] | None = None,
    ) -> None:
        logs_dir = resolve_logs_dir(conv_id, root)
        logs_dir.mkdir(parents=True, exist_ok=True)
        (logs_dir / "transcript.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n",
            encoding="utf-8",
        )
        if full_rows is not None:
            (logs_dir / "transcript_full.jsonl").write_text(
                "\n".join(json.dumps(r) for r in full_rows) + "\n",
                encoding="utf-8",
            )

    def test_parses_multi_model_and_full_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows: list[dict[str, object]] = [
                {
                    "step_index": 0,
                    "type": "USER_INPUT",
                    "created_at": "2026-11-29T10:00:00Z",
                    "content": "Erstelle Foo",
                },
                {
                    "step_index": 1,
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-11-29T10:00:05Z",
                    "model": "gemini-4-neon-high",
                    "input_tokens": 100,
                    "cache_read_tokens": 20,
                    "output_tokens": 30,
                    "tool_calls": [{"name": "read_file"}],
                },
                {
                    "step_index": 2,
                    "type": "GENERIC",
                    "status": "ERROR",
                    "created_at": "2026-11-29T10:00:06Z",
                },
                {
                    "step_index": 3,
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-11-29T10:00:15Z",
                    "model": "gemini-4-hydrogen-high",
                    "input_tokens": 50,
                    "cache_read_tokens": 80,
                    "output_tokens": 40,
                    "content": "GEKÜRZT",
                    "truncated_fields": ["content"],
                },
            ]
            full_rows: list[dict[str, object]] = [
                {"step_index": 3, "content": "Vollständige Endantwort"}
            ]
            self._write_logs(root, "c-1", rows, full_rows)
            data = parse_conversation("c-1", root)

            self.assertEqual(data.primary_model, "gemini-4-neon-high")
            self.assertEqual(data.models_used, ("gemini-4-neon-high", "gemini-4-hydrogen-high"))
            self.assertEqual(data.prompts, ("Erstelle Foo",))
            self.assertEqual(data.final_answer, "Vollständige Endantwort")
            self.assertEqual(data.stats.input_tokens, 150)
            self.assertEqual(data.stats.cache_read_tokens, 100)
            self.assertEqual(data.stats.output_tokens, 70)
            self.assertEqual(data.stats.planner_turns, 2)
            self.assertEqual(data.stats.tool_calls, 1)
            self.assertEqual(data.stats.tool_errors, 1)
            self.assertEqual(data.stats.duration_seconds, 15.0)
            self.assertEqual(detect_active_model("c-1", root), "gemini-4-hydrogen-high")

    def test_missing_transcript_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                parse_conversation("missing-id", Path(tmp))


if __name__ == "__main__":
    unittest.main()
