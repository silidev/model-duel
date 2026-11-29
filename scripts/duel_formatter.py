"""Formatting for blind_packet.md and reveal_key.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

from blind_sanitizer import BlindAssignment, BlindSlot, clean_prompt, collect_secrets, sanitize_text


def _format_prompts(prompts: tuple[str, ...], secrets_list: tuple[str, ...]) -> str:
    cleaned = [sanitize_text(clean_prompt(p), secrets_list) for p in prompts]
    cleaned = [p for p in cleaned if p]
    if not cleaned:
        return "(No task prompt recorded)"
    if len(cleaned) == 1:
        return cleaned[0]
    return "\n\n---\n\n".join(f"**Turn {idx + 1}:**\n{p}" for idx, p in enumerate(cleaned))


def _slot_reveal_dict(slot: BlindSlot) -> dict[str, object]:
    conv = slot.conversation
    stats = conv.stats
    return {
        "conversation_id": conv.conversation_id,
        "conversation_link": f"conversation://{conv.conversation_id}",
        "primary_model": conv.primary_model,
        "models_used": list(conv.models_used),
        "directory": str(slot.directory.resolve()) if slot.directory is not None else None,
        "target_path": str(slot.target_path.resolve()) if slot.target_path is not None else None,
        "stats": {
            "input_tokens": stats.input_tokens,
            "cache_read_tokens": stats.cache_read_tokens,
            "output_tokens": stats.output_tokens,
            "total_tokens": stats.input_tokens + stats.cache_read_tokens + stats.output_tokens,
            "duration_seconds": round(stats.duration_seconds, 2),
            "planner_turns": stats.planner_turns,
            "tool_calls": stats.tool_calls,
            "tool_errors": stats.tool_errors,
        },
    }


def build_blind_packet(
    assignment: BlindAssignment,
    diff_text: str | None,
    diff_heading: str = "Directory Comparison (Directory A vs. Directory B)",
    extra_paths: Sequence[Path] = (),
) -> str:
    """Build the fully anonymized evaluation packet for Stage 1."""
    sa_slot, sb_slot = assignment.slot_a, assignment.slot_b
    secrets_list = collect_secrets(
        sa_slot.conversation, sb_slot.conversation, sa_slot.directory, sb_slot.directory, extra_paths
    )
    prompt_a = _format_prompts(sa_slot.conversation.prompts, secrets_list)
    prompt_b = _format_prompts(sb_slot.conversation.prompts, secrets_list)
    ans_a = sanitize_text(sa_slot.conversation.final_answer, secrets_list)
    ans_b = sanitize_text(sb_slot.conversation.final_answer, secrets_list)

    lines: list[str] = [
        "# Blind Comparison Packet (Stage 1)", "",
        "IMPORTANT: Model names, conversation IDs, and token counts are intentionally omitted.", "",
        "## Task", "",
    ]
    if prompt_a == prompt_b:
        lines.extend([prompt_a, ""])
    else:
        lines.extend([
            "Note: Prompts across the two runs differ slightly (account for this when judging).", "",
            "### Prompt A", prompt_a, "", "### Prompt B", prompt_b, "",
        ])

    sa, sb = sa_slot.conversation.stats, sb_slot.conversation.stats
    lines.extend([
        "## Neutral Execution Metrics", "",
        "| Candidate | Duration (s) | Planner Turns | Tool Calls | Tool Errors |",
        "| :--- | ---: | ---: | ---: | ---: |",
        f"| Candidate A | {sa.duration_seconds:.1f} | {sa.planner_turns} | {sa.tool_calls} | {sa.tool_errors} |",
        f"| Candidate B | {sb.duration_seconds:.1f} | {sb.planner_turns} | {sb.tool_calls} | {sb.tool_errors} |",
        "", "## Output Candidate A", "", ans_a, "", "## Output Candidate B", "", ans_b, "",
    ])
    if diff_text is not None:
        lines.extend([f"## {diff_heading}", "", diff_text, ""])
    return "\n".join(lines)


def build_reveal_key(
    assignment: BlindAssignment,
    judge_model: str,
    caller_model: str | None,
    extra: dict[str, object] | None = None,
) -> dict[str, object]:
    """Build the unblinding key file (read ONLY after Stage 1 blind verdict!)."""
    data: dict[str, object] = {
        "judge_model": judge_model,
        "caller_model": caller_model,
        "caller_matches_judge": caller_model == judge_model if caller_model is not None else False,
        "swapped": assignment.swapped,
        "A": _slot_reveal_dict(assignment.slot_a),
        "B": _slot_reveal_dict(assignment.slot_b),
    }
    if extra:
        data.update(extra)
    return data


def write_duel_artifacts(out_dir: Path, packet: str, reveal: dict[str, object]) -> tuple[Path, Path]:
    """Write blind_packet.md and reveal_key.json to the target directory."""
    out_dir.mkdir(parents=True, exist_ok=True)
    packet_path = out_dir / "blind_packet.md"
    reveal_path = out_dir / "reveal_key.json"
    packet_path.write_text(packet, encoding="utf-8")
    reveal_path.write_text(json.dumps(reveal, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return packet_path, reveal_path
