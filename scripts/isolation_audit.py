"""Transcript tool-call audit for isolated copy-mode runs."""

from __future__ import annotations

import json
from pathlib import Path

from transcript_parser import resolve_logs_dir

_WRITE_TOOLS: frozenset[str] = frozenset({
    "edit_file",
    "write_file",
    "replace_file_content",
    "multi_replace_file_content",
})


def audit_copy_isolation(
    conv_id: str,
    target_path: Path,
    brain_root: Path | None = None,
) -> tuple[str, ...]:
    """Check copy-run tool calls for unauthorized edits or git actions on target_path."""
    t_path = resolve_logs_dir(conv_id, brain_root) / "transcript.jsonl"
    if not t_path.is_file():
        return ()

    resolved = target_path.resolve()
    target_norm = str(resolved).replace("\\", "/").lower()
    parent_norm = str(resolved.parent).replace("\\", "/").lower()
    name_low = resolved.name.lower()
    violations: list[str] = []

    for line in t_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row: object = json.loads(line)
        if not isinstance(row, dict) or row.get("type") != "PLANNER_RESPONSE":
            continue
        calls = row.get("tool_calls")
        if not isinstance(calls, list):
            continue
        for call in calls:
            if not isinstance(call, dict):
                continue
            tool = str(call.get("name", ""))
            args_str = json.dumps(call.get("args", {})).replace("\\\\", "/").replace("\\", "/").lower()
            if tool in _WRITE_TOOLS and target_norm in args_str:
                violations.append(f"Copy model attempted to modify live target path via {tool}.")
            elif tool == "run_command" and (
                "git commit" in args_str
                or ("git add" in args_str and name_low in args_str)
                or ("git " in args_str and (target_norm in args_str or (resolved.is_file() and parent_norm in args_str)))
            ):
                violations.append("Copy model ran a restricted git command during isolated copy run.")

    return tuple(dict.fromkeys(violations))
