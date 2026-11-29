"""Local preparation logic for blind A/B model comparison."""

from __future__ import annotations

import os
from pathlib import Path

from blind_sanitizer import assign_blind_slots
from dir_diff import compare_directories
from duel_formatter import build_blind_packet, build_reveal_key, write_duel_artifacts
from path_duel import diff_paths_against_baseline
from transcript_parser import detect_active_model, parse_conversation


def validate_dirs(dir1: str | None, dir2: str | None) -> tuple[Path | None, Path | None]:
    """Validate that either both directories are distinct or neither is set."""
    if (dir1 is None) != (dir2 is None):
        raise ValueError("Provide either both directories (--dir1 and --dir2) or neither.")
    if dir1 is None or dir2 is None:
        return None, None
    p1, p2 = Path(dir1), Path(dir2)
    if p1.resolve() == p2.resolve():
        raise ValueError("Both directories must be distinct.")
    return p1, p2


def validate_path_triple(
    baseline: str | None,
    path1: str | None,
    path2: str | None,
) -> tuple[Path, Path, Path] | None:
    """Validate baseline/path1/path2 arguments for Live-vs-Copy path comparison."""
    values = (baseline, path1, path2)
    if all(v is None for v in values):
        return None
    if any(v is None for v in values):
        raise ValueError("Provide all three of --baseline-path, --path1, and --path2, or none.")
    assert baseline is not None and path1 is not None and path2 is not None
    p1, p2 = Path(path1), Path(path2)
    if p1.resolve() == p2.resolve():
        raise ValueError("--path1 and --path2 must be distinct paths.")
    return Path(baseline), p1, p2


def run_prepare(
    conv1_id: str,
    conv2_id: str,
    dir1: Path | None,
    dir2: Path | None,
    judge_model: str,
    out_dir: Path,
    allow_same_model: bool,
    brain_root: Path | None,
    path_triple: tuple[Path, Path, Path] | None = None,
    isolation_violations: tuple[str, ...] = (),
) -> dict[str, object]:
    """Prepare blind_packet.md and reveal_key.json from two existing conversations."""
    if conv1_id == conv2_id:
        raise ValueError("Both conversation IDs must be distinct.")
    if (dir1 is not None or dir2 is not None) and path_triple is not None:
        raise ValueError("Cannot combine --dir1/--dir2 with --baseline-path/--path1/--path2.")

    conv1 = parse_conversation(conv1_id, brain_root)
    conv2 = parse_conversation(conv2_id, brain_root)
    if not allow_same_model and conv1.primary_model == conv2.primary_model:
        raise ValueError(
            f"Both conversations used the same model ({conv1.primary_model}). "
            "Pass --allow-same-model if this was intentional."
        )

    p1 = path_triple[1] if path_triple is not None else None
    p2 = path_triple[2] if path_triple is not None else None
    assignment = assign_blind_slots(conv1, conv2, dir1, dir2, path1=p1, path2=p2)

    diff_text: str | None = None
    diff_heading = "Directory Comparison (Directory A vs. Directory B)"
    extra_paths: tuple[Path, ...] = ()
    extra_reveal: dict[str, object] | None = None

    if assignment.slot_a.directory is not None and assignment.slot_b.directory is not None:
        diff_text = compare_directories(assignment.slot_a.directory, assignment.slot_b.directory)
    elif path_triple is not None:
        base_path = path_triple[0]
        sa_path, sb_path = assignment.slot_a.target_path, assignment.slot_b.target_path
        assert sa_path is not None and sb_path is not None
        diff_text = diff_paths_against_baseline(base_path, sa_path, sb_path)
        diff_heading = "Path Diff Comparison (Candidate A vs. Candidate B against Baseline)"
        extra_paths = path_triple
        extra_reveal = {
            "baseline_path": str(base_path.resolve()),
            "copy_isolation_violations": list(isolation_violations),
        }

    caller_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    caller_model = detect_active_model(caller_id, brain_root) if caller_id else None
    packet = build_blind_packet(assignment, diff_text, diff_heading, extra_paths)
    reveal = build_reveal_key(assignment, judge_model, caller_model, extra_reveal)
    packet_path, reveal_path = write_duel_artifacts(out_dir, packet, reveal)

    summary: dict[str, object] = {
        "blind_packet": str(packet_path),
        "reveal_key": str(reveal_path),
        "judge_model": judge_model,
        "caller_model": caller_model,
        "caller_matches_judge": reveal["caller_matches_judge"],
    }
    if isolation_violations:
        summary["copy_isolation_violations"] = list(isolation_violations)
    return summary
