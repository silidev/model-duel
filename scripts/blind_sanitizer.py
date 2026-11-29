"""Sanitization and randomized A/B assignment for blind comparison."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import secrets
from typing import Sequence

from transcript_parser import ConversationData

_TAG_BLOCKS: tuple[re.Pattern[str], ...] = (
    re.compile(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", re.DOTALL),
    re.compile(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", re.DOTALL),
    re.compile(r"<!-- MODEL_DUEL_ISOLATION_START -->.*?<!-- MODEL_DUEL_ISOLATION_END -->", re.DOTALL),
)
_USER_REQ_OPEN = re.compile(r"<USER_REQUEST>\s*")
_USER_REQ_CLOSE = re.compile(r"\s*</USER_REQUEST>")
_MODEL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bgemini-\d[\w.-]*", re.IGNORECASE),
    re.compile(r"\bclaude-[\w.-]+", re.IGNORECASE),
    re.compile(r"\bgpt-[\w.-]+", re.IGNORECASE),
    re.compile(r"\bGemini\s+\d+(?:\.\d+)?(?:\s+[A-Za-z]+)+(?:\s*\([^)]+\))?", re.IGNORECASE),
    re.compile(r"\bClaude\s+(?:Opus|Sonnet|Haiku)(?:\s+\d+(?:\.\d+)?)*(?:\s*\([^)]+\))?", re.IGNORECASE),
)


@dataclass(frozen=True)
class BlindSlot:
    """An anonymized candidate slot (A or B)."""

    label: str
    conversation: ConversationData
    directory: Path | None
    target_path: Path | None = None


@dataclass(frozen=True)
class BlindAssignment:
    """Randomized assignment of two conversations to slots A and B."""

    slot_a: BlindSlot
    slot_b: BlindSlot
    swapped: bool


def clean_prompt(raw: str) -> str:
    """Strip internal metadata, settings, and isolation blocks from a prompt."""
    text = raw
    for pattern in _TAG_BLOCKS:
        text = pattern.sub("", text)
    text = _USER_REQ_OPEN.sub("", text)
    text = _USER_REQ_CLOSE.sub("", text)
    return text.strip()


def sanitize_text(text: str, extra_secrets: Sequence[str]) -> str:
    """Redact model names, conversation IDs, and identifying paths."""
    result = clean_prompt(text)
    for secret in sorted({s for s in extra_secrets if s}, key=len, reverse=True):
        result = re.sub(re.escape(secret), "[REDACTED]", result, flags=re.IGNORECASE)
    for pattern in _MODEL_PATTERNS:
        result = pattern.sub("[MODEL-REDACTED]", result)
    return result


def collect_secrets(
    conv1: ConversationData,
    conv2: ConversationData,
    dir1: Path | None,
    dir2: Path | None,
    extra_paths: Sequence[Path] = (),
) -> tuple[str, ...]:
    """Collect all known IDs, model names, and paths to redact."""
    items: list[str] = [conv1.conversation_id, conv2.conversation_id]
    items.extend(conv1.models_used)
    items.extend(conv2.models_used)
    for path in (dir1, dir2, *extra_paths):
        if path is not None:
            resolved = path.resolve()
            items.append(str(path))
            items.append(str(resolved))
            if resolved.name:
                items.append(resolved.name)
    return tuple(dict.fromkeys(i for i in items if i))


def assign_blind_slots(
    conv1: ConversationData,
    conv2: ConversationData,
    dir1: Path | None,
    dir2: Path | None,
    swap: bool | None = None,
    path1: Path | None = None,
    path2: Path | None = None,
) -> BlindAssignment:
    """Assign both conversations to A/B randomly (or deterministically in tests)."""
    do_swap = secrets.choice((False, True)) if swap is None else swap
    if do_swap:
        return BlindAssignment(
            slot_a=BlindSlot("A", conv2, dir2, path2),
            slot_b=BlindSlot("B", conv1, dir1, path1),
            swapped=True,
        )
    return BlindAssignment(
        slot_a=BlindSlot("A", conv1, dir1, path1),
        slot_b=BlindSlot("B", conv2, dir2, path2),
        swapped=False,
    )
