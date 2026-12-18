"""Local discovery of Antigravity models, recent conversations, and filesystem paths."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import string

from blind_sanitizer import clean_prompt
from transcript_parser import parse_conversation

KNOWN_MODELS: tuple[dict[str, str], ...] = (
    {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    {"id": "claude-opus-5-5-medium", "label": "Claude Opus 5.5 (Medium)"},
    {"id": "claude-sonnet-5-5-high", "label": "Claude Sonnet 5.5 (High)"},
    {"id": "claude-sonnet-5-5-medium", "label": "Claude Sonnet 5.5 (Medium)"},
    {"id": "gemini-4-neon-xhigh", "label": "Gemini 4 Neon (XHigh)"},
    {"id": "gemini-4-neon-high", "label": "Gemini 4 Neon (High)"},
    {"id": "gemini-4-neon-medium", "label": "Gemini 4 Neon (Medium)"},
    {"id": "gemini-4-argon-high", "label": "Gemini 4 Argon (High)"},
    {"id": "gemini-4-carbon-high", "label": "Gemini 4 Carbon (High)"},
    {"id": "gemini-helium-xhigh", "label": "Gemini Helium (XHigh)"},
    {"id": "gemini-helium-high", "label": "Gemini Helium (High)"},
    {"id": "gemini-helium-medium", "label": "Gemini Helium (Medium)"},
    {"id": "gemini-helium-low", "label": "Gemini Helium (Low)"},
    {"id": "gemini-4-hydrogen-xhigh", "label": "Gemini 4 Hydrogen (XHigh)"},
    {"id": "gemini-4-hydrogen-high", "label": "Gemini 4 Hydrogen (High)"},
    {"id": "gemini-4-hydrogen-medium", "label": "Gemini 4 Hydrogen (Medium)"},
    {"id": "gemini-4-hydrogen-low", "label": "Gemini 4 Hydrogen (Low)"},
    {"id": "gemini-3.8-flash-high", "label": "Gemini 3.8 Flash (High)"},
    {"id": "gemini-3.8-flash-medium", "label": "Gemini 3.8 Flash (Medium)"},
    {"id": "gpt-oss-120b-medium", "label": "GPT-OSS 120B (Medium)"},
)


def list_recent_conversations(
    limit: int = 30,
    brain_root: Path | None = None,
) -> list[dict[str, object]]:
    """Scan local transcripts sorted by most recent modification time."""
    root = brain_root if brain_root is not None else Path.home() / ".gemini/antigravity/brain"
    if not root.is_dir():
        return []

    candidates: list[tuple[float, str]] = []
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        t_path = entry / ".system_generated" / "logs" / "transcript.jsonl"
        if t_path.is_file():
            try:
                candidates.append((t_path.stat().st_mtime, entry.name))
            except OSError:
                continue

    candidates.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, object]] = []
    for mtime, cid in candidates:
        if len(results) >= limit:
            break
        try:
            data = parse_conversation(cid, root)
        except (ValueError, OSError):
            continue
        raw_prompt = clean_prompt(data.prompts[0]) if data.prompts else ""
        preview = raw_prompt.replace("\n", " ").strip()[:100]
        updated = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
        results.append({
            "id": cid,
            "primary_model": data.primary_model,
            "models_used": list(data.models_used),
            "updated_at": updated,
            "prompt_preview": preview or "(no prompt)",
        })
    return results


def _windows_drives() -> dict[str, object]:
    entries: list[dict[str, str]] = []
    for letter in string.ascii_uppercase:
        drive = Path(f"{letter}:\\")
        if drive.exists():
            entries.append({"name": f"{letter}:\\", "path": str(drive), "kind": "dir"})
    return {"current": "", "parent": None, "entries": entries}


def browse_filesystem(raw_path: str | None = None) -> dict[str, object]:
    """List directories and files at raw_path for the UI path picker."""
    cleaned = (raw_path or "").strip() if raw_path is not None else None
    if os.name == "nt" and cleaned in ("", "__DRIVES__"):
        return _windows_drives()

    target = Path(cleaned).expanduser() if cleaned else Path.home()
    resolved = target.resolve()
    if resolved.is_file():
        resolved = resolved.parent
    if not resolved.is_dir():
        raise ValueError(f"Directory does not exist: {target}")

    dirs: list[dict[str, str]] = []
    files: list[dict[str, str]] = []
    try:
        children = sorted(resolved.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError as exc:
        raise ValueError(f"Cannot read directory {resolved}: {exc}") from exc

    for child in children:
        if len(dirs) + len(files) >= 200:
            break
        try:
            kind = "dir" if child.is_dir() else "file"
        except OSError:
            continue
        item = {"name": child.name, "path": str(child), "kind": kind}
        (dirs if kind == "dir" else files).append(item)

    parent_path = resolved.parent
    if parent_path == resolved:
        parent: str | None = "__DRIVES__" if os.name == "nt" else None
    else:
        parent = str(parent_path)
    return {"current": str(resolved), "parent": parent, "entries": dirs + files}
