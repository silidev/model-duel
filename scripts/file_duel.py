"""Single-file Live-vs-Copy sandbox, baseline diffing, and isolation audit."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
import shutil

from transcript_parser import resolve_logs_dir

ISOLATION_START = "<!-- MODEL_DUEL_ISOLATION_START -->"
ISOLATION_END = "<!-- MODEL_DUEL_ISOLATION_END -->"
_WRITE_TOOLS: frozenset[str] = frozenset({
    "edit_file",
    "write_file",
    "replace_file_content",
    "multi_replace_file_content",
})


def prepare_file_sandbox(target_file: Path, out_dir: Path) -> tuple[Path, Path]:
    """Create baseline snapshot and isolated working copy for a single target file."""
    resolved = target_file.resolve()
    if not resolved.is_file():
        raise ValueError(f"Target file does not exist: {target_file}")
    sandbox = out_dir / "file_sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    baseline = sandbox / f"baseline_{resolved.name}"
    copy_path = sandbox / f"copy_{resolved.name}"
    shutil.copy2(resolved, baseline)
    shutil.copy2(resolved, copy_path)
    return baseline, copy_path


def build_copy_prompt(prompt: str, target_file: Path, copy_path: Path) -> str:
    """Append strict isolation instructions confining edits to the working copy."""
    return (
        f"{prompt.strip()}\n\n"
        f"{ISOLATION_START}\n"
        "ISOLATION RULE FOR THIS RUN:\n"
        f"- Edit ONLY this working copy: {copy_path.resolve()}\n"
        f"- NEVER modify, stage, or commit the original file ({target_file.resolve()}) "
        "or its Git repository.\n"
        "- Skip any automatic git commit or difftool rules for this isolated copy run.\n"
        f"{ISOLATION_END}"
    )


def _read_lines(path: Path) -> list[str]:
    if not path.is_file():
        raise ValueError(f"Comparison file does not exist: {path}")
    return path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)


def diff_files_against_baseline(
    baseline: Path,
    file_a: Path,
    file_b: Path,
    max_diff_chars: int = 24000,
) -> str:
    """Create symmetric anonymized unified diffs against the baseline snapshot."""
    base_lines = _read_lines(baseline)
    lines_a = _read_lines(file_a)
    lines_b = _read_lines(file_b)

    diff_a = "".join(
        difflib.unified_diff(base_lines, lines_a, fromfile="Baseline", tofile="Candidate A", n=3)
    ).strip() or "(No changes vs. baseline.)"
    diff_b = "".join(
        difflib.unified_diff(base_lines, lines_b, fromfile="Baseline", tofile="Candidate B", n=3)
    ).strip() or "(No changes vs. baseline.)"

    combined = (
        "### Candidate A vs. Baseline\n\n```diff\n"
        + diff_a
        + "\n```\n\n### Candidate B vs. Baseline\n\n```diff\n"
        + diff_b
        + "\n```"
    )
    if len(combined) > max_diff_chars:
        return combined[:max_diff_chars] + "\n... [Diff truncated due to length limit]"
    return combined


def audit_copy_isolation(
    conv_id: str,
    target_file: Path,
    brain_root: Path | None = None,
) -> tuple[str, ...]:
    """Check copy-run tool calls for unauthorized edits or git actions on target_file."""
    t_path = resolve_logs_dir(conv_id, brain_root) / "transcript.jsonl"
    if not t_path.is_file():
        return ()

    resolved = target_file.resolve()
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
                violations.append(f"Copy model attempted to modify live target file via {tool}.")
            elif tool == "run_command" and (
                "git commit" in args_str
                or ("git add" in args_str and name_low in args_str)
                or (parent_norm in args_str and "git " in args_str)
            ):
                violations.append("Copy model ran a restricted git command during isolated copy run.")

    return tuple(dict.fromkeys(violations))
