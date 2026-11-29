"""Unit tests for blind_sanitizer.py."""

from __future__ import annotations

from pathlib import Path
import unittest

from blind_sanitizer import assign_blind_slots, clean_prompt, collect_secrets, sanitize_text
from test_base import DuelTestCase
from transcript_parser import ConversationData, TranscriptStats


def _make_conv(cid: str, model: str, answer: str) -> ConversationData:
    stats = TranscriptStats(10, 0, 5, 1.0, 1, 0, 0)
    return ConversationData(cid, (model,), model, ("Task",), answer, stats)


class TestBlindSanitizer(DuelTestCase):
    """Verify tag cleanup, model redaction, and A/B slot assignment."""

    def test_clean_prompt_strips_metadata_and_settings(self) -> None:
        raw = (
            "<USER_REQUEST>\nBuild X\n</USER_REQUEST>\n"
            "<ADDITIONAL_METADATA>time</ADDITIONAL_METADATA>\n"
            "<USER_SETTINGS_CHANGE>Model Selection Gemini 4 Neon (High)</USER_SETTINGS_CHANGE>"
        )
        self.assertEqual(clean_prompt(raw), "Build X")

    def test_sanitize_redacts_ids_models_and_dirs(self) -> None:
        c1 = _make_conv("id-111", "gemini-4-hydrogen-medium", "I am Gemini 4 Hydrogen (Medium).")
        c2 = _make_conv("id-222", "claude-opus-5-5-high", "Output from claude-opus-5-5-high in id-222.")
        secrets_list = collect_secrets(c1, c2, Path("C:/tmp/dir_hydrogen"), Path("C:/tmp/dir_opus"))

        s1 = sanitize_text(c1.final_answer, secrets_list)
        s2 = sanitize_text(c2.final_answer, secrets_list)
        self.assertNotIn("Hydrogen", s1)
        self.assertNotIn("claude-opus", s2)
        self.assertNotIn("id-222", s2)

    def test_assign_blind_slots_deterministic_swap(self) -> None:
        c1 = _make_conv("c1", "m1", "a1")
        c2 = _make_conv("c2", "m2", "a2")
        direct = assign_blind_slots(c1, c2, None, None, swap=False)
        swapped = assign_blind_slots(c1, c2, None, None, swap=True)
        self.assertEqual(direct.slot_a.conversation.conversation_id, "c1")
        self.assertEqual(swapped.slot_a.conversation.conversation_id, "c2")
        self.assertEqual(swapped.swapped, True)


if __name__ == "__main__":
    unittest.main()
