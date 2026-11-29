"""CLI entry point for the Antigravity plugin /model_duel."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from duel_runner import run_prepare, validate_dirs, validate_path_triple
from remote_runner import run_dispatch, run_judge

# ==============================================================================
# CONFIGURATION (Default values - adjust here as needed)
# ==============================================================================
DEFAULT_JUDGE_MODEL: str = "gemini-4-neon-high"  # Overridable via --judge-model
POLL_INTERVAL_SECONDS: float = 3.0
DIRECT_RUN_TIMEOUT_SECONDS: int = 600
AUTO_ARCHIVE_DIRECT_RUNS: bool = False
# Note: Comparison models intentionally have NO defaults!
# ==============================================================================


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Blind A/B model duel for Antigravity")
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="Prepare two completed conversations for blind judging")
    prep.add_argument("--conv1", required=True)
    prep.add_argument("--conv2", required=True)
    prep.add_argument("--dir1", default=None)
    prep.add_argument("--dir2", default=None)
    prep.add_argument("--baseline-path", default=None)
    prep.add_argument("--path1", default=None)
    prep.add_argument("--path2", default=None)
    prep.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    prep.add_argument("--out-dir", required=True)
    prep.add_argument("--allow-same-model", action="store_true")
    prep.add_argument("--brain-root", default=None)

    disp = sub.add_parser("dispatch", help="Run a prompt separately on 2 explicitly chosen models")
    disp.add_argument("--model1", default=None)
    disp.add_argument("--model2", default=None)
    disp.add_argument("--prompt", required=True)
    disp.add_argument("--dir1", default=None)
    disp.add_argument("--dir2", default=None)
    disp.add_argument("--target-path", default=None)
    disp.add_argument("--live-model", default=None)
    disp.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    disp.add_argument("--out-dir", required=True)
    disp.add_argument(
        "--timeout", type=int, default=DIRECT_RUN_TIMEOUT_SECONDS, help="Timeout (seconds, 0 = unlimited)"
    )
    disp.add_argument("--archive", action="store_true", default=AUTO_ARCHIVE_DIRECT_RUNS)
    disp.add_argument("--brain-root", default=None)

    jdg = sub.add_parser("judge", help="Run two-stage blind evaluation on the judge model")
    jdg.add_argument("--blind-packet", required=True)
    jdg.add_argument("--reveal-key", required=True)
    jdg.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    jdg.add_argument(
        "--timeout", type=int, default=DIRECT_RUN_TIMEOUT_SECONDS, help="Timeout (seconds, 0 = unlimited)"
    )
    jdg.add_argument("--brain-root", default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the selected subcommand."""
    args = _build_parser().parse_args(argv)
    brain = Path(args.brain_root) if args.brain_root else None
    try:
        if args.command == "prepare":
            d1, d2 = validate_dirs(args.dir1, args.dir2)
            triple = validate_path_triple(args.baseline_path, args.path1, args.path2)
            out = run_prepare(
                args.conv1, args.conv2, d1, d2, args.judge_model,
                Path(args.out_dir), bool(args.allow_same_model), brain, triple,
            )
        elif args.command == "dispatch":
            d1, d2 = validate_dirs(args.dir1, args.dir2)
            target = Path(args.target_path) if args.target_path else None
            out = run_dispatch(
                args.model1, args.model2, args.prompt, d1, d2, args.judge_model,
                Path(args.out_dir), POLL_INTERVAL_SECONDS, int(args.timeout),
                bool(args.archive), brain, target, args.live_model,
            )
        else:
            out = run_judge(
                Path(args.blind_packet), Path(args.reveal_key), args.judge_model,
                POLL_INTERVAL_SECONDS, int(args.timeout), brain,
            )
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, RuntimeError, TimeoutError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
