"""Lokale Vorbereitung des blinden A/B-Duells."""

from __future__ import annotations

import os
from pathlib import Path

from blind_sanitizer import assign_blind_slots
from dir_diff import compare_directories
from duel_formatter import build_blind_packet, build_reveal_key, write_duel_artifacts
from transcript_parser import detect_active_model, parse_conversation


def validate_dirs(dir1: str | None, dir2: str | None) -> tuple[Path | None, Path | None]:
    """Prüft, dass entweder beide Verzeichnisse unterschiedlich sind oder keines gesetzt ist."""
    if (dir1 is None) != (dir2 is None):
        raise ValueError("Bitte entweder beide Verzeichnisse (--dir1 und --dir2) oder keines angeben.")
    if dir1 is None or dir2 is None:
        return None, None
    p1, p2 = Path(dir1), Path(dir2)
    if p1.resolve() == p2.resolve():
        raise ValueError("Die beiden Verzeichnisse müssen unterschiedlich sein.")
    return p1, p2


def run_prepare(
    conv1_id: str,
    conv2_id: str,
    dir1: Path | None,
    dir2: Path | None,
    judge_model: str,
    out_dir: Path,
    allow_same_model: bool,
    brain_root: Path | None,
) -> dict[str, object]:
    """Bereitet zwei bestehende Konversationen als blind_packet.md + reveal_key.json auf."""
    if conv1_id == conv2_id:
        raise ValueError("Die beiden Konversations-IDs müssen unterschiedlich sein.")
    conv1 = parse_conversation(conv1_id, brain_root)
    conv2 = parse_conversation(conv2_id, brain_root)
    if not allow_same_model and conv1.primary_model == conv2.primary_model:
        raise ValueError(
            f"Beide Konversationen liefen mit demselben Modell ({conv1.primary_model}). "
            "Nutze --allow-same-model, falls das absichtlich ist."
        )
    assignment = assign_blind_slots(conv1, conv2, dir1, dir2)
    diff_text: str | None = None
    if assignment.slot_a.directory is not None and assignment.slot_b.directory is not None:
        diff_text = compare_directories(assignment.slot_a.directory, assignment.slot_b.directory)

    caller_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    caller_model = detect_active_model(caller_id, brain_root) if caller_id else None
    packet = build_blind_packet(assignment, diff_text)
    reveal = build_reveal_key(assignment, judge_model, caller_model)
    packet_path, reveal_path = write_duel_artifacts(out_dir, packet, reveal)
    return {
        "blind_packet": str(packet_path),
        "reveal_key": str(reveal_path),
        "judge_model": judge_model,
        "caller_model": caller_model,
        "caller_matches_judge": reveal["caller_matches_judge"],
    }
