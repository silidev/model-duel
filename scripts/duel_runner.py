"""Local preparation logic for blind A/B model comparison."""

from __future__ import annotations

import os
from pathlib import Path

from blind_sanitizer import assign_blind_slots
from dir_diff import compare_directories
from duel_formatter import build_blind_packet, build_reveal_key, write_duel_artifacts
from file_duel import diff_files_against_baseline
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


def validate_file_triple(
    baseline: str | None,
    file1: str | None,
    file2: str | None,
) -> tuple[Path, Path, Path] | None:
    """Validate baseline/file1/file2 arguments for single-file comparison."""
    values = (baseline, file1, file2)
    if all(v is None for v in values):
        return None
    if any(v is None for v in values):
        raise ValueError("Provide all three of --baseline-file, --file1, and --file2, or none.")
    assert baseline is not None and file1 is not None and file2 is not None
    p1, p2 = Path(file1), Path(file2)
    if p1.resolve() == p2.resolve():
        raise ValueError("--file1 and --file2 must be distinct files.")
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
    file_triple: tuple[Path, Path, Path] | None = None,
    isolation_violations: tuple[str, ...] = (),
) -> dict[str, object]:
    """Prepare blind_packet.md and reveal_key.json from two existing conversations."""
    if conv1_id == conv2_id:
        raise ValueError("Both conversation IDs must be distinct.")
    if (dir1 is not None or dir2 is not None) and file_triple is not None:
        raise ValueError("Cannot combine --dir1/--dir2 with single-file comparison.")

    conv1 = parse_conversation(conv1_id, brain_root)
    conv2 = parse_conversation(conv2_id, brain_root)
    if not allow_same_model and conv1.primary_model == conv2.primary_model:
        raise ValueError(
            f"Both conversations used the same model ({conv1.primary_model}). "
            "Pass --allow-same-model if this was intentional."
        )

    f1 = file_triple[1] if file_triple is not None else None
    f2 = file_triple[2] if file_triple is not None else None
    assignment = assign_blind_slots(conv1, conv2, dir1, dir2, file1=f1, file2=f2)

    diff_text: str | None = None
    diff_heading = "Directory Comparison (Directory A vs. Directory B)"
    extra_paths: tuple[Path, ...] = ()
    extra_reveal: dict[str, object] | None = None

    if assignment.slot_a.directory is not None and assignment.slot_b.directory is not None:
        diff_text = compare_directories(assignment.slot_a.directory, assignment.slot_b.directory)
    elif file_triple is not None:
        base_file = file_triple[0]
        sa_file, sb_file = assignment.slot_a.file_path, assignment.slot_b.file_path
        assert sa_file is not None and sb_file is not None
        diff_text = diff_files_against_baseline(base_file, sa_file, sb_file)
        diff_heading = "File Diff Comparison (Candidate A vs. Candidate B against Baseline)"
        extra_paths = file_triple
        extra_reveal = {
            "baseline_file": str(base_file.resolve()),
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
