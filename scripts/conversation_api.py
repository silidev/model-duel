"""Minimal HTTP client for Antigravity ConversationService."""

from __future__ import annotations

import json
import os
import time
from typing import Sequence
from urllib import error, request


def _get_env_config() -> tuple[str, str, str | None]:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr or not token:
        raise RuntimeError(
            "Environment variables ANTIGRAVITY_LS_ADDRESS or ANTIGRAVITY_CSRF_TOKEN are missing."
        )
    project_id = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip() or None
    return addr, token, project_id


def _post_rpc(method: str, payload: dict[str, object]) -> dict[str, object]:
    addr, token, _ = _get_env_config()
    url = f"http://{addr}/product.v1.ConversationService/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": token,
        },
    )
    try:
        with request.urlopen(req, timeout=30) as resp:
            raw: object = json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ConversationService.{method} HTTP {exc.code}: {detail}") from exc
    except error.URLError as exc:
        raise RuntimeError(f"ConversationService.{method} connection error: {exc.reason}") from exc

    if not isinstance(raw, dict):
        raise RuntimeError(f"Unexpected response from ConversationService.{method}")
    return {str(k): v for k, v in raw.items()}


def create_conversation(
    model: str,
    prompt: str,
    title: str,
    tags: Sequence[str],
    project_id: str | None = None,
) -> str:
    """Create a new conversation targeting an exact model ID."""
    _, _, env_project = _get_env_config()
    effective_project = project_id if project_id is not None else env_project
    payload: dict[str, object] = {
        "title": title,
        "model": model,
        "tags": list(tags),
        "prompt": [{"text": prompt}],
    }
    if effective_project:
        payload["projectId"] = effective_project
    resp = _post_rpc("CreateConversation", payload)
    conv = resp.get("conversation")
    if not isinstance(conv, dict) or not isinstance(conv.get("id"), str):
        raise RuntimeError("CreateConversation did not return a conversation.id.")
    return conv["id"]


def get_run_state(conv_id: str) -> str:
    """Return the current RunState of a conversation."""
    resp = _post_rpc("GetConversation", {"conversationId": conv_id})
    state = resp.get("state")
    if isinstance(state, dict) and isinstance(state.get("runState"), str):
        return state["runState"]
    return "UNKNOWN"


def archive_conversation(conv_id: str) -> None:
    """Archive a conversation via UpdateConversation."""
    _post_rpc("UpdateConversation", {"conversationId": conv_id, "annotations": {"archived": True}})


def wait_until_idle(conv_ids: Sequence[str], poll_interval: float, timeout_seconds: int) -> None:
    """Poll until all given conversations reach RUN_STATE_IDLE."""
    if timeout_seconds < 0:
        raise ValueError("timeout_seconds must be >= 0 (0 = unlimited).")
    deadline = time.monotonic() + timeout_seconds if timeout_seconds > 0 else None
    pending = list(conv_ids)
    while pending:
        still_running: list[str] = []
        for cid in pending:
            if get_run_state(cid) != "RUN_STATE_IDLE":
                still_running.append(cid)
        if not still_running:
            return
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out waiting for conversations: {', '.join(still_running)}")
        pending = still_running
        time.sleep(poll_interval)
