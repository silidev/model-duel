"""Unit tests for conversation_api.py (fully mocked)."""

from __future__ import annotations

import json
import os
from unittest import mock
import unittest

import conversation_api
from test_base import DuelTestCase


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestConversationApi(DuelTestCase):
    """Verify headers, request payload, and polling against mocked HTTP."""

    def test_create_and_wait_until_idle(self) -> None:
        env = {
            "ANTIGRAVITY_LS_ADDRESS": "localhost:59999",
            "ANTIGRAVITY_CSRF_TOKEN": "tok-123",
            "ANTIGRAVITY_PROJECT_ID": "proj-1",
        }
        responses = [
            _FakeResponse({"conversation": {"id": "conv-abc"}}),
            _FakeResponse({"state": {"runState": "RUN_STATE_RUNNING"}}),
            _FakeResponse({"state": {"runState": "RUN_STATE_IDLE"}}),
        ]
        captured_urls: list[str] = []
        captured_headers: list[dict[str, str]] = []

        def fake_urlopen(req: object, timeout: int = 30) -> _FakeResponse:
            captured_urls.append(getattr(req, "full_url"))
            captured_headers.append(dict(getattr(req, "headers")))
            return responses.pop(0)

        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch.object(conversation_api.request, "urlopen", side_effect=fake_urlopen):
                with mock.patch.object(conversation_api.time, "sleep"):
                    cid = conversation_api.create_conversation(
                        "gemini-4-hydrogen-low", "Test", "Title", ("tag",)
                    )
                    conversation_api.wait_until_idle((cid,), poll_interval=0.01, timeout_seconds=10)

        self.assertEqual(cid, "conv-abc")
        self.assertEqual(len(captured_urls), 3)
        self.assertIn("CreateConversation", captured_urls[0])
        self.assertEqual(captured_headers[0].get("Connect-protocol-version"), "1")
        self.assertEqual(captured_headers[0].get("X-antigravity-csrf-token"), "tok-123")

    def test_wait_until_idle_unlimited_and_negative_timeout(self) -> None:
        with self.assertRaises(ValueError):
            conversation_api.wait_until_idle(("c1",), poll_interval=0.01, timeout_seconds=-1)

        states = ["RUN_STATE_RUNNING", "RUN_STATE_RUNNING", "RUN_STATE_IDLE"]
        monotonic_values = iter([100.0, 10100.0, 20100.0])

        with mock.patch.object(conversation_api, "get_run_state", side_effect=lambda _cid: states.pop(0)):
            with mock.patch.object(conversation_api.time, "monotonic", side_effect=lambda: next(monotonic_values)):
                with mock.patch.object(conversation_api.time, "sleep"):
                    conversation_api.wait_until_idle(("c1",), poll_interval=0.01, timeout_seconds=0)

        self.assertEqual(states, [])


if __name__ == "__main__":
    unittest.main()
