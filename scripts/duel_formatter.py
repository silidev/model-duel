"""Formatierung von blind_packet.md und reveal_key.json."""

from __future__ import annotations

import json
from pathlib import Path

from blind_sanitizer import BlindAssignment, BlindSlot, clean_prompt, collect_secrets, sanitize_text


def _format_prompts(prompts: tuple[str, ...], secrets_list: tuple[str, ...]) -> str:
    cleaned = [sanitize_text(clean_prompt(p), secrets_list) for p in prompts]
    cleaned = [p for p in cleaned if p]
    if not cleaned:
        return "(Kein Aufgaben-Prompt protokolliert)"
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


def build_blind_packet(assignment: BlindAssignment, diff_text: str | None) -> str:
    """Erstellt das vollständig anonymisierte Bewertungs-Paket für Stufe 1."""
    slot_a = assignment.slot_a
    slot_b = assignment.slot_b
    secrets_list = collect_secrets(slot_a.conversation, slot_b.conversation, slot_a.directory, slot_b.directory)

    prompt_a = _format_prompts(slot_a.conversation.prompts, secrets_list)
    prompt_b = _format_prompts(slot_b.conversation.prompts, secrets_list)
    ans_a = sanitize_text(slot_a.conversation.final_answer, secrets_list)
    ans_b = sanitize_text(slot_b.conversation.final_answer, secrets_list)

    lines: list[str] = [
        "# Blindes Vergleichspaket (Stufe 1)",
        "",
        "WICHTIG: Dieses Dokument enthält absichtlich keine Modellnamen, Konversations-IDs oder Token-Zahlen.",
        "",
        "## Aufgabe",
        "",
    ]
    if prompt_a == prompt_b:
        lines.extend([prompt_a, ""])
    else:
        lines.extend([
            "Hinweis: Die Prompts beider Läufe weichen leicht voneinander ab (bitte beim Vergleich berücksichtigen).",
            "",
            "### Prompt A",
            prompt_a,
            "",
            "### Prompt B",
            prompt_b,
            "",
        ])

    sa = slot_a.conversation.stats
    sb = slot_b.conversation.stats
    lines.extend([
        "## Neutrale Ablauf-Kennzahlen",
        "",
        "| Kandidat | Laufzeit (s) | Planner-Turns | Tool-Aufrufe | Tool-Fehler |",
        "| :--- | ---: | ---: | ---: | ---: |",
        f"| Kandidat A | {sa.duration_seconds:.1f} | {sa.planner_turns} | {sa.tool_calls} | {sa.tool_errors} |",
        f"| Kandidat B | {sb.duration_seconds:.1f} | {sb.planner_turns} | {sb.tool_calls} | {sb.tool_errors} |",
        "",
        "## Ergebnis Kandidat A",
        "",
        ans_a,
        "",
        "## Ergebnis Kandidat B",
        "",
        ans_b,
        "",
    ])
    if diff_text is not None:
        lines.extend(["## Verzeichnis-Vergleich (Verzeichnis A vs. Verzeichnis B)", "", diff_text, ""])
    return "\n".join(lines)


def build_reveal_key(assignment: BlindAssignment, judge_model: str, caller_model: str | None) -> dict[str, object]:
    """Erstellt die Auflösungsdatei (erst nach blindem Urteil lesen!)."""
    return {
        "judge_model": judge_model,
        "caller_model": caller_model,
        "caller_matches_judge": caller_model == judge_model if caller_model is not None else False,
        "swapped": assignment.swapped,
        "A": _slot_reveal_dict(assignment.slot_a),
        "B": _slot_reveal_dict(assignment.slot_b),
    }


def write_duel_artifacts(out_dir: Path, packet: str, reveal: dict[str, object]) -> tuple[Path, Path]:
    """Schreibt blind_packet.md und reveal_key.json in das Zielverzeichnis."""
    out_dir.mkdir(parents=True, exist_ok=True)
    packet_path = out_dir / "blind_packet.md"
    reveal_path = out_dir / "reveal_key.json"
    packet_path.write_text(packet, encoding="utf-8")
    reveal_path.write_text(json.dumps(reveal, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return packet_path, reveal_path
