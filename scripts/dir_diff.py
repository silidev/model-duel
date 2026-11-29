"""Anonymisierter Verzeichnisvergleich ohne git worktree."""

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


def _collect_files(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in IGNORED_DIRS for part in rel.parts[:-1]):
            continue
        files[rel.as_posix()] = path
    return files


def _read_text_lines(path: Path) -> list[str] | None:
    raw = path.read_bytes()
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:
        return None


def _file_diff(rel: str, path_a: Path | None, path_b: Path | None) -> str:
    lines_a = _read_text_lines(path_a) if path_a is not None else []
    lines_b = _read_text_lines(path_b) if path_b is not None else []
    if lines_a is None or lines_b is None:
        return f"[Binärdatei übersprungen: {rel}]\n"
    diff = difflib.unified_diff(
        lines_a,
        lines_b,
        fromfile=f"Verzeichnis A/{rel}",
        tofile=f"Verzeichnis B/{rel}",
        n=3,
    )
    return "".join(diff)


def compare_directories(dir_a: Path, dir_b: Path, max_diff_chars: int = 24000) -> str:
    """Vergleicht zwei Verzeichnisse und gibt einen anonymisierten Diff zurück."""
    res_a = dir_a.resolve()
    res_b = dir_b.resolve()
    if not res_a.is_dir():
        raise ValueError(f"Verzeichnis A existiert nicht: {dir_a}")
    if not res_b.is_dir():
        raise ValueError(f"Verzeichnis B existiert nicht: {dir_b}")
    if res_a == res_b:
        raise ValueError("Beide Verzeichnisse dürfen nicht identisch sein.")

    files_a = _collect_files(res_a)
    files_b = _collect_files(res_b)
    all_keys = sorted(set(files_a) | set(files_b))

    only_a: list[str] = []
    only_b: list[str] = []
    changed: list[str] = []
    identical = 0
    chunks: list[str] = []

    for rel in all_keys:
        pa = files_a.get(rel)
        pb = files_b.get(rel)
        if pa is None and pb is not None:
            only_b.append(rel)
            chunks.append(_file_diff(rel, None, pb))
        elif pb is None and pa is not None:
            only_a.append(rel)
            chunks.append(_file_diff(rel, pa, None))
        elif pa is not None and pb is not None:
            if pa.read_bytes() == pb.read_bytes():
                identical += 1
            else:
                changed.append(rel)
                chunks.append(_file_diff(rel, pa, pb))

    summary = [
        f"- Identische Dateien: {identical}",
        f"- Nur in Verzeichnis A ({len(only_a)}): {', '.join(only_a) or 'keine'}",
        f"- Nur in Verzeichnis B ({len(only_b)}): {', '.join(only_b) or 'keine'}",
        f"- Geänderte Dateien ({len(changed)}): {', '.join(changed) or 'keine'}",
    ]
    diff_body = "".join(chunks).strip()
    if len(diff_body) > max_diff_chars:
        diff_body = diff_body[:max_diff_chars] + "\n... [Diff gekürzt wegen Längenlimit]"
    if not diff_body:
        diff_body = "(Keine inhaltlichen Datei-Unterschiede.)"
    return "\n".join(summary) + "\n\n```diff\n" + diff_body + "\n```"
