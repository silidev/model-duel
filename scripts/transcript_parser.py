"""Parser for local Antigravity conversation transcripts (transcript.jsonl)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path


@dataclass(frozen=True)
class TranscriptStats:
    """Aggregated execution metrics for a single conversation."""

    input_tokens: int
    cache_read_tokens: int
    output_tokens: int
    duration_seconds: float
    planner_turns: int
    tool_calls: int
    tool_errors: int


@dataclass(frozen=True)
class ConversationData:
    """Extracted prompts, final answer, models, and metrics of a conversation."""

    conversation_id: str
    models_used: tuple[str, ...]
    primary_model: str
    prompts: tuple[str, ...]
    final_answer: str
    stats: TranscriptStats


def resolve_logs_dir(conv_id: str, brain_root: Path | None = None) -> Path:
    """Return the logs directory for a conversation ID."""
    base = brain_root if brain_root is not None else Path.home() / ".gemini/antigravity/brain"
    return base / conv_id / ".system_generated/logs"


def _int_val(val: object) -> int:
    return val if isinstance(val, int) and not isinstance(val, bool) else 0


def _str_val(val: object) -> str:
    return val if isinstance(val, str) else ""


def _parse_ts(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
    except ValueError:
        return None


def _load_jsonl(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                obj: object = json.loads(line)
                if isinstance(obj, dict):
                    rows.append({str(k): v for k, v in obj.items()})
    return rows


def _content_for(row: dict[str, object], full_map: dict[int, str]) -> str:
    trunc = row.get("truncated_fields")
    idx = row.get("step_index")
    if isinstance(trunc, list) and "content" in trunc and isinstance(idx, int) and idx in full_map:
        return full_map[idx]
    return _str_val(row.get("content"))


def parse_conversation(conv_id: str, brain_root: Path | None = None) -> ConversationData:
    """Parse transcript.jsonl (falling back to transcript_full.jsonl for truncated fields)."""
    logs_dir = resolve_logs_dir(conv_id, brain_root)
    t_path = logs_dir / "transcript.jsonl"
    if not t_path.is_file():
        raise ValueError(f"Transcript not found: {t_path}")

    rows = _load_jsonl(t_path)
    need_full = any(
        isinstance(r.get("truncated_fields"), list) and "content" in r["truncated_fields"]
        and r.get("type") in ("USER_INPUT", "PLANNER_RESPONSE")
        for r in rows
    )
    full_path = logs_dir / "transcript_full.jsonl"
    full_map: dict[int, str] = {}
    if need_full and full_path.is_file():
        for r in _load_jsonl(full_path):
            idx = r.get("step_index")
            if isinstance(idx, int) and not isinstance(idx, bool):
                full_map[idx] = _str_val(r.get("content"))

    models: list[str] = []
    prompts: list[str] = []
    answer = ""
    in_t = cache_t = out_t = turns = calls = errs = 0
    times: list[datetime] = []

    for r in rows:
        ts = _parse_ts(_str_val(r.get("created_at")))
        if ts is not None:
            times.append(ts)
        kind = _str_val(r.get("type"))
        if kind == "USER_INPUT":
            txt = _content_for(r, full_map).strip()
            if txt:
                prompts.append(txt)
        elif kind == "PLANNER_RESPONSE":
            turns += 1
            m = _str_val(r.get("model")).strip()
            if m and m not in models:
                models.append(m)
            in_t += _int_val(r.get("input_tokens"))
            cache_t += _int_val(r.get("cache_read_tokens"))
            out_t += _int_val(r.get("output_tokens"))
            tc = r.get("tool_calls")
            if isinstance(tc, list):
                calls += len(tc)
            txt = _content_for(r, full_map).strip()
            if txt:
                answer = txt
        elif kind == "GENERIC" and _str_val(r.get("status")) == "ERROR":
            errs += 1

    if not answer:
        raise ValueError(f"No assistant response found in transcript: {conv_id}")
    dur = max(0.0, (times[-1] - times[0]).total_seconds()) if len(times) >= 2 else 0.0
    stats = TranscriptStats(in_t, cache_t, out_t, dur, turns, calls, errs)
    return ConversationData(conv_id, tuple(models), models[0] if models else "unknown", tuple(prompts), answer, stats)


def detect_active_model(conv_id: str, brain_root: Path | None = None) -> str | None:
    """Return the most recently logged model in a conversation."""
    t_path = resolve_logs_dir(conv_id, brain_root) / "transcript.jsonl"
    if not t_path.is_file():
        return None
    latest: str | None = None
    for row in _load_jsonl(t_path):
        if _str_val(row.get("type")) == "PLANNER_RESPONSE":
            m = _str_val(row.get("model")).strip()
            if m:
                latest = m
    return latest
