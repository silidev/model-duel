"""Unit-Tests für conversation_api.py (vollständig gemockt)."""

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
    """Prüft Header, Request-Payload und Polling gegen gemocktes HTTP."""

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
                        "gemini-4-hydrogen-low", "Teste", "Titel", ("tag",)
                    )
                    conversation_api.wait_until_idle((cid,), poll_interval=0.01, timeout_seconds=10)

        self.assertEqual(cid, "conv-abc")
        self.assertEqual(len(captured_urls), 3)
        self.assertIn("CreateConversation", captured_urls[0])
        self.assertEqual(captured_headers[0].get("Connect-protocol-version"), "1")
        self.assertEqual(captured_headers[0].get("X-antigravity-csrf-token"), "tok-123")


if __name__ == "__main__":
    unittest.main()
