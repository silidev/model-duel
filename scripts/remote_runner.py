"""Remote execution for isolated task dispatch and remote judge evaluation."""

from __future__ import annotations

from pathlib import Path

from conversation_api import archive_conversation, create_conversation, wait_until_idle
from duel_runner import run_prepare
from transcript_parser import parse_conversation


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
) -> dict[str, object]:
    """Run the same prompt separately on two explicitly chosen models."""
    m1 = (model1 or "").strip()
    m2 = (model2 or "").strip()
    if not m1 or not m2:
        raise ValueError("Both comparison models (--model1 and --model2) must be explicitly specified.")
    if m1 == m2:
        raise ValueError(f"Both comparison models are identical ({m1}). Choose two different models.")
    p1 = prompt.strip()
    if not p1:
        raise ValueError("The task prompt (--prompt) must not be empty.")
    p2 = p1
    if dir1 is not None and dir2 is not None:
        dir1.mkdir(parents=True, exist_ok=True)
        dir2.mkdir(parents=True, exist_ok=True)
        p1 = f"{p1}\n\nWorking directory for your file outputs: {dir1.resolve()}"
        p2 = f"{p2}\n\nWorking directory for your file outputs: {dir2.resolve()}"

    c1 = create_conversation(m1, p1, f"Model Duel: {m1}", ("model-duel",))
    c2 = create_conversation(m2, p2, f"Model Duel: {m2}", ("model-duel",))
    wait_until_idle((c1, c2), poll_interval, timeout)
    summary = run_prepare(c1, c2, dir1, dir2, judge_model, out_dir, False, brain_root)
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
