"""Live-vs-Copy sandbox (single file or directory tree) and baseline diffing."""

from __future__ import annotations

import difflib
from pathlib import Path
import shutil

from dir_diff import IGNORED_DIRS, diff_dir_against_baseline

ISOLATION_START = "<!-- MODEL_DUEL_ISOLATION_START -->"
ISOLATION_END = "<!-- MODEL_DUEL_ISOLATION_END -->"


def prepare_path_sandbox(target_path: Path, out_dir: Path) -> tuple[Path, Path]:
    """Create baseline snapshot and isolated copy for a file or directory tree."""
    resolved = target_path.resolve()
    if not resolved.exists() or not (resolved.is_file() or resolved.is_dir()):
        raise ValueError(f"Target path does not exist: {target_path}")
    out_resolved = out_dir.resolve()
    if resolved.is_dir() and out_resolved.is_relative_to(resolved):
        raise ValueError("Output directory (--out-dir) must not be inside --target-path.")

    sandbox = out_resolved / "path_sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    baseline = sandbox / f"baseline_{resolved.name}"
    copy_path = sandbox / f"copy_{resolved.name}"

    if resolved.is_file():
        shutil.copy2(resolved, baseline)
        shutil.copy2(resolved, copy_path)
        return baseline, copy_path

    def _ignore(_dir: str, names: list[str]) -> list[str]:
        return [n for n in names if n in IGNORED_DIRS]

    for dest in (baseline, copy_path):
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(resolved, dest, ignore=_ignore)
    return baseline, copy_path


def build_copy_prompt(prompt: str, target_path: Path, copy_path: Path) -> str:
    """Append strict isolation instructions confining edits to the copy path."""
    is_dir = target_path.is_dir()
    copy_kind = "isolated directory copy" if is_dir else "isolated file copy"
    orig_kind = "original directory" if is_dir else "original file"
    return (
        f"{prompt.strip()}\n\n"
        f"{ISOLATION_START}\n"
        "ISOLATION RULE FOR THIS RUN:\n"
        f"- Edit ONLY this {copy_kind}: {copy_path.resolve()}\n"
        f"- NEVER modify, stage, or commit the {orig_kind} ({target_path.resolve()}) "
        "or its Git repository.\n"
        "- Skip any automatic git commit or difftool rules for this isolated copy run.\n"
        f"{ISOLATION_END}"
    )


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)


def diff_paths_against_baseline(
    baseline: Path,
    path_a: Path,
    path_b: Path,
    max_diff_chars: int = 24000,
) -> str:
    """Create symmetric anonymized baseline diffs for files or directory trees."""
    paths = (baseline, path_a, path_b)
    for p in paths:
        if not p.exists():
            raise ValueError(f"Comparison path does not exist: {p}")

    if all(p.is_file() for p in paths):
        base_lines, lines_a, lines_b = _read_lines(baseline), _read_lines(path_a), _read_lines(path_b)
        da = "".join(difflib.unified_diff(base_lines, lines_a, fromfile="Baseline", tofile="Candidate A", n=3)).strip()
        db = "".join(difflib.unified_diff(base_lines, lines_b, fromfile="Baseline", tofile="Candidate B", n=3)).strip()
        sec_a = f"```diff\n{da or '(No changes vs. baseline.)'}\n```"
        sec_b = f"```diff\n{db or '(No changes vs. baseline.)'}\n```"
    elif all(p.is_dir() for p in paths):
        sec_a = diff_dir_against_baseline(baseline, path_a, "Candidate A")
        sec_b = diff_dir_against_baseline(baseline, path_b, "Candidate B")
    else:
        raise ValueError("Baseline, path1, and path2 must all be files or all be directories.")

    combined = f"### Candidate A vs. Baseline\n\n{sec_a}\n\n### Candidate B vs. Baseline\n\n{sec_b}"
    if len(combined) > max_diff_chars:
        return combined[:max_diff_chars] + "\n... [Diff truncated due to length limit]"
    return combined
