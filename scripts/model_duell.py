"""CLI-Einstiegspunkt für das Antigravity-Plugin /model_duell."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from duel_runner import run_prepare, validate_dirs
from remote_runner import run_dispatch, run_judge

# ==============================================================================
# KONFIGURATION (Standardwerte - hier bei Bedarf anpassen)
# ==============================================================================
DEFAULT_JUDGE_MODEL: str = "gemini-4-neon-high"  # Überschreibbar via --judge-model
POLL_INTERVAL_SECONDS: float = 3.0
DIRECT_RUN_TIMEOUT_SECONDS: int = 600
AUTO_ARCHIVE_DIRECT_RUNS: bool = False
# Hinweis: Für die zwei Vergleichsmodelle gibt es bewusst KEINE Defaults!
# ==============================================================================


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Blindes A/B-Modell-Duell für Antigravity")
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="Bereitet zwei bestehende Konversationen blind vor")
    prep.add_argument("--conv1", required=True)
    prep.add_argument("--conv2", required=True)
    prep.add_argument("--dir1", default=None)
    prep.add_argument("--dir2", default=None)
    prep.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    prep.add_argument("--out-dir", required=True)
    prep.add_argument("--allow-same-model", action="store_true")
    prep.add_argument("--brain-root", default=None)

    disp = sub.add_parser("dispatch", help="Startet Aufgabe getrennt auf 2 explizit gewählten Modellen")
    disp.add_argument("--model1", default=None)
    disp.add_argument("--model2", default=None)
    disp.add_argument("--prompt", required=True)
    disp.add_argument("--dir1", default=None)
    disp.add_argument("--dir2", default=None)
    disp.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    disp.add_argument("--out-dir", required=True)
    disp.add_argument("--timeout", type=int, default=DIRECT_RUN_TIMEOUT_SECONDS)
    disp.add_argument("--archive", action="store_true", default=AUTO_ARCHIVE_DIRECT_RUNS)
    disp.add_argument("--brain-root", default=None)

    jdg = sub.add_parser("judge", help="Lässt das konfigurierte Judge-Modell blind bewerten")
    jdg.add_argument("--blind-packet", required=True)
    jdg.add_argument("--reveal-key", required=True)
    jdg.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    jdg.add_argument("--timeout", type=int, default=DIRECT_RUN_TIMEOUT_SECONDS)
    jdg.add_argument("--brain-root", default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Führt den gewählten Subcommand aus."""
    args = _build_parser().parse_args(argv)
    brain = Path(args.brain_root) if args.brain_root else None
    try:
        if args.command == "prepare":
            d1, d2 = validate_dirs(args.dir1, args.dir2)
            out = run_prepare(
                args.conv1, args.conv2, d1, d2, args.judge_model,
                Path(args.out_dir), bool(args.allow_same_model), brain,
            )
        elif args.command == "dispatch":
            d1, d2 = validate_dirs(args.dir1, args.dir2)
            out = run_dispatch(
                args.model1, args.model2, args.prompt, d1, d2, args.judge_model,
                Path(args.out_dir), POLL_INTERVAL_SECONDS, int(args.timeout), bool(args.archive), brain,
            )
        else:
            out = run_judge(
                Path(args.blind_packet), Path(args.reveal_key), args.judge_model,
                POLL_INTERVAL_SECONDS, int(args.timeout), brain,
            )
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, RuntimeError, TimeoutError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
