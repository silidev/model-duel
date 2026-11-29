"""Remote-Start für getrennte Testläufe (dispatch) und Remote-Judge (judge)."""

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
    """Startet dieselbe Aufgabe getrennt auf zwei explizit gewählten Modellen."""
    m1 = (model1 or "").strip()
    m2 = (model2 or "").strip()
    if not m1 or not m2:
        raise ValueError("Beide Vergleichsmodelle (--model1 und --model2) müssen explizit gewählt werden.")
    if m1 == m2:
        raise ValueError(f"Beide Vergleichsmodelle sind identisch ({m1}). Bitte zwei verschiedene Modelle wählen.")
    p1 = prompt.strip()
    if not p1:
        raise ValueError("Die Aufgabe (--prompt) darf nicht leer sein.")
    p2 = p1
    if dir1 is not None and dir2 is not None:
        dir1.mkdir(parents=True, exist_ok=True)
        dir2.mkdir(parents=True, exist_ok=True)
        p1 = f"{p1}\n\nArbeitsverzeichnis für deine Datei-Ausgaben: {dir1.resolve()}"
        p2 = f"{p2}\n\nArbeitsverzeichnis für deine Datei-Ausgaben: {dir2.resolve()}"

    c1 = create_conversation(m1, p1, f"Model-Duell: {m1}", ("model-duell",))
    c2 = create_conversation(m2, p2, f"Model-Duell: {m2}", ("model-duell",))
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
    """Lässt das konfigurierte Judge-Modell in 2 Stufen blind bewerten und entblinden."""
    packet_path = blind_packet.resolve()
    reveal_path = reveal_key.resolve()
    if not packet_path.is_file() or not reveal_path.is_file():
        raise ValueError("blind_packet.md oder reveal_key.json wurde nicht gefunden.")
    verdict_path = packet_path.parent / "blind_verdict.md"
    prompt = (
        f"Stufe 1 (strikt blind): Lies ausschließlich {packet_path}. Lies {reveal_path} NOCH NICHT. "
        "Bewerte Kandidat A und B (1-5) nach Korrektheit, Vollständigkeit/Edge-Cases, "
        "Regelkonformität (AGENTS.md) und Struktur/Umsetzbarkeit. Nenne nur relevante Unterschiede "
        f"und speichere dein blindes Urteil in {verdict_path}.\n"
        f"Stufe 2 (Entblindung): Erst nachdem {verdict_path} geschrieben ist, lies {reveal_path}. "
        "Ordne A/B den echten Modellen zu, vergleiche Tokens und Laufzeit, verlinke beide "
        "Konversationen und gib ein klares Urteil ab, ob sich das bessere Modell lohnt."
    )
    j_id = create_conversation(judge_model, prompt, "Model-Duell Judge", ("model-duell-judge",))
    wait_until_idle((j_id,), poll_interval, timeout)
    parsed = parse_conversation(j_id, brain_root)
    return {"judge_conversation_id": j_id, "report": parsed.final_answer}
