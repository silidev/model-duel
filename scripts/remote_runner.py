"""Remote execution for isolated task dispatch and remote judge evaluation."""

from __future__ import annotations

from pathlib import Path

from conversation_api import archive_conversation, create_conversation, wait_until_idle
from duel_runner import run_prepare
from isolation_audit import audit_copy_isolation
from path_duel import build_copy_prompt, prepare_path_sandbox
from transcript_parser import parse_conversation


def _resolve_path_mode(
    m1: str,
    m2: str,
    base_prompt: str,
    target_path: Path | None,
    live_model: str | None,
    out_dir: Path,
) -> tuple[str, str, tuple[Path, Path, Path] | None, int | None]:
    if live_model is not None and target_path is None:
        raise ValueError("--live-model requires --target-path.")
    if target_path is None:
        return base_prompt, base_prompt, None, None
    live = (live_model or "").strip()
    if not live or live not in (m1, m2):
        raise ValueError("--live-model is required with --target-path and must match --model1 or --model2.")

    baseline, copy_path = prepare_path_sandbox(target_path, out_dir)
    if live == m1:
        return base_prompt, build_copy_prompt(base_prompt, target_path, copy_path), (baseline, target_path, copy_path), 1
    return build_copy_prompt(base_prompt, target_path, copy_path), base_prompt, (baseline, copy_path, target_path), 0


def run_dispatch(
    model1: str | None,
    model2: str | None,
    prompt: str,
    dir1: Path | None,
    dir2: Path | None,
    judge_model: str,
    out_dir: Path,
    poll_interval: float,
    timeout: int,
    archive: bool,
    brain_root: Path | None,
    target_path: Path | None = None,
    live_model: str | None = None,
) -> dict[str, object]:
    """Run the same prompt separately on two explicitly chosen models."""
    m1 = (model1 or "").strip()
    m2 = (model2 or "").strip()
    if not m1 or not m2:
        raise ValueError("Both comparison models (--model1 and --model2) must be explicitly specified.")
    if m1 == m2:
        raise ValueError(f"Both comparison models are identical ({m1}). Choose two different models.")
    base_prompt = prompt.strip()
    if not base_prompt:
        raise ValueError("The task prompt (--prompt) must not be empty.")
    if target_path is not None and (dir1 is not None or dir2 is not None):
        raise ValueError("Cannot combine --target-path with --dir1/--dir2.")

    p1, p2, path_triple, copy_idx = _resolve_path_mode(
        m1, m2, base_prompt, target_path, live_model, out_dir
    )
    if dir1 is not None and dir2 is not None:
        dir1.mkdir(parents=True, exist_ok=True)
        dir2.mkdir(parents=True, exist_ok=True)
        p1 = f"{p1}\n\nWorking directory for your file outputs: {dir1.resolve()}"
        p2 = f"{p2}\n\nWorking directory for your file outputs: {dir2.resolve()}"

    c1 = create_conversation(m1, p1, f"Model Duel: {m1}", ("model-duel",))
    c2 = create_conversation(m2, p2, f"Model Duel: {m2}", ("model-duel",))
    wait_until_idle((c1, c2), poll_interval, timeout)

    violations: tuple[str, ...] = ()
    if target_path is not None and copy_idx is not None:
        violations = audit_copy_isolation((c1, c2)[copy_idx], target_path, brain_root)

    summary = run_prepare(
        c1, c2, dir1, dir2, judge_model, out_dir, False, brain_root, path_triple, violations
    )
    if archive:
        archive_conversation(c1)
        archive_conversation(c2)
    return summary


def run_judge(
    blind_packet: Path,
    reveal_key: Path,
    judge_model: str,
    poll_interval: float,
    timeout: int,
    brain_root: Path | None,
) -> dict[str, object]:
    """Have the configured judge model evaluate blindly first, then unblind."""
    packet_path = blind_packet.resolve()
    reveal_path = reveal_key.resolve()
    if not packet_path.is_file() or not reveal_path.is_file():
        raise ValueError("blind_packet.md or reveal_key.json was not found.")
    verdict_path = packet_path.parent / "blind_verdict.md"
    prompt = (
        f"Stage 1 (strictly blind): Read only {packet_path}. Do NOT read {reveal_path} yet. "
        "Score Candidate A and B (1-5) on correctness, completeness/edge cases, "
        "rule adherence (AGENTS.md), and structure/actionability. List only relevant differences "
        f"and save your blind verdict to {verdict_path}.\n"
        f"Stage 2 (unblinding): Only after {verdict_path} is written, read {reveal_path}. "
        "Map A/B to the real models, compare tokens and duration, link both conversations, "
        "and deliver a clear verdict on whether the stronger model is worth using."
    )
    j_id = create_conversation(judge_model, prompt, "Model Duel Judge", ("model-duel-judge",))
    wait_until_idle((j_id,), poll_interval, timeout)
    parsed = parse_conversation(j_id, brain_root)
    return {"judge_conversation_id": j_id, "report": parsed.final_answer}
