"""Anonymized directory diff comparison without git worktree."""

from __future__ import annotations

import difflib
from pathlib import Path

IGNORED_DIRS: frozenset[str] = frozenset({
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
})


def collect_files(root: Path) -> dict[str, Path]:
    """Collect relative POSIX file paths under root, skipping noisy directories."""
    files: dict[str, Path] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in IGNORED_DIRS for part in rel.parts[:-1]):
            continue
        files[rel.as_posix()] = path
    return files


def read_text_lines(path: Path) -> list[str] | None:
    """Read UTF-8 text lines or return None for binary/non-UTF-8 files."""
    raw = path.read_bytes()
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:
        return None


def _file_diff(rel: str, path_a: Path | None, path_b: Path | None, label_a: str, label_b: str) -> str:
    lines_a = read_text_lines(path_a) if path_a is not None else []
    lines_b = read_text_lines(path_b) if path_b is not None else []
    if lines_a is None or lines_b is None:
        return f"[Binary file skipped: {rel}]\n"
    diff = difflib.unified_diff(lines_a, lines_b, fromfile=f"{label_a}/{rel}", tofile=f"{label_b}/{rel}", n=3)
    return "".join(diff)


def _diff_file_maps(
    files_a: dict[str, Path],
    files_b: dict[str, Path],
    label_a: str,
    label_b: str,
) -> tuple[list[str], list[str], list[str], int, str]:
    only_a: list[str] = []
    only_b: list[str] = []
    changed: list[str] = []
    identical = 0
    chunks: list[str] = []

    for rel in sorted(set(files_a) | set(files_b)):
        pa, pb = files_a.get(rel), files_b.get(rel)
        if pa is None and pb is not None:
            only_b.append(rel)
            chunks.append(_file_diff(rel, None, pb, label_a, label_b))
        elif pb is None and pa is not None:
            only_a.append(rel)
            chunks.append(_file_diff(rel, pa, None, label_a, label_b))
        elif pa is not None and pb is not None:
            if pa.read_bytes() == pb.read_bytes():
                identical += 1
            else:
                changed.append(rel)
                chunks.append(_file_diff(rel, pa, pb, label_a, label_b))
    return only_a, only_b, changed, identical, "".join(chunks).strip()


def compare_directories(dir_a: Path, dir_b: Path, max_diff_chars: int = 24000) -> str:
    """Compare two directories and return an anonymized unified diff report."""
    res_a, res_b = dir_a.resolve(), dir_b.resolve()
    if not res_a.is_dir():
        raise ValueError(f"Directory A does not exist: {dir_a}")
    if not res_b.is_dir():
        raise ValueError(f"Directory B does not exist: {dir_b}")
    if res_a == res_b:
        raise ValueError("Both directories must be distinct.")

    only_a, only_b, changed, identical, diff_body = _diff_file_maps(
        collect_files(res_a), collect_files(res_b), "Directory A", "Directory B"
    )
    summary = [
        f"- Identical files: {identical}",
        f"- Only in Directory A ({len(only_a)}): {', '.join(only_a) or 'none'}",
        f"- Only in Directory B ({len(only_b)}): {', '.join(only_b) or 'none'}",
        f"- Modified files ({len(changed)}): {', '.join(changed) or 'none'}",
    ]
    if len(diff_body) > max_diff_chars:
        diff_body = diff_body[:max_diff_chars] + "\n... [Diff truncated due to length limit]"
    if not diff_body:
        diff_body = "(No file content differences.)"
    return "\n".join(summary) + "\n\n```diff\n" + diff_body + "\n```"


def diff_dir_against_baseline(baseline_dir: Path, target_dir: Path, label: str) -> str:
    """Compare a directory tree against a baseline directory under an anonymized label."""
    only_b, only_t, changed, identical, diff_body = _diff_file_maps(
        collect_files(baseline_dir.resolve()), collect_files(target_dir.resolve()), "Baseline", label
    )
    if not diff_body:
        return "(No changes vs. baseline.)"
    summary = (
        f"- Unchanged: {identical} | Added ({len(only_t)}): {', '.join(only_t) or 'none'} | "
        f"Removed ({len(only_b)}): {', '.join(only_b) or 'none'} | "
        f"Modified ({len(changed)}): {', '.join(changed) or 'none'}"
    )
    return f"{summary}\n\n```diff\n{diff_body}\n```"
