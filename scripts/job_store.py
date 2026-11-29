"""Persistent JSON job store and synchronous validation for duel jobs."""

from __future__ import annotations

import json
from pathlib import Path
import threading

from duel_runner import validate_dirs, validate_path_triple
from model_duel import DEFAULT_JUDGE_MODEL, DIRECT_RUN_TIMEOUT_SECONDS


def str_opt(val: object) -> str | None:
    """Return stripped non-empty string or None."""
    return val.strip() if isinstance(val, str) and val.strip() else None


def int_val(val: object, default: int) -> int:
    """Return non-negative int or default; raise on negative."""
    if isinstance(val, int) and not isinstance(val, bool):
        if val < 0:
            raise ValueError("timeout must be >= 0.")
        return val
    return default


def read_text_opt(path_str: str | None) -> str | None:
    """Read optional UTF-8 text file if it exists."""
    if not path_str:
        return None
    p = Path(path_str)
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None


def validate_job_params(params: dict[str, object]) -> tuple[str, list[str], str | None, str, int, bool]:
    """Validate job parameters before spawning a background worker."""
    mode = str_opt(params.get("mode")) or "live_copy"
    judge_model = str_opt(params.get("judgeModel")) or DEFAULT_JUDGE_MODEL
    timeout = int_val(params.get("timeout"), DIRECT_RUN_TIMEOUT_SECONDS)
    archive = bool(params.get("archive", False))

    if mode in ("live_copy", "dispatch"):
        m1, m2 = str_opt(params.get("model1")), str_opt(params.get("model2"))
        prompt = str_opt(params.get("prompt")) or ""
        if not m1 or not m2:
            raise ValueError("Both comparison models must be explicitly selected.")
        if m1 == m2:
            raise ValueError(f"Comparison models must be different ({m1}).")
        if not prompt:
            raise ValueError("Task prompt must not be empty.")
        target_str = str_opt(params.get("targetPath"))
        live_str = str_opt(params.get("liveModel")) or (m1 if mode == "live_copy" else None)
        if mode == "live_copy" and (not target_str or live_str not in (m1, m2)):
            raise ValueError("Live-vs-Copy requires targetPath and liveModel matching model1 or model2.")
        validate_dirs(str_opt(params.get("dir1")), str_opt(params.get("dir2")))
        return mode, [m1, m2], target_str, judge_model, timeout, archive

    if mode == "post_hoc":
        c1, c2 = str_opt(params.get("conv1")), str_opt(params.get("conv2"))
        if not c1 or not c2 or c1 == c2:
            raise ValueError("Two distinct conversations must be selected for post-hoc comparison.")
        d1, d2 = validate_dirs(str_opt(params.get("dir1")), str_opt(params.get("dir2")))
        triple = validate_path_triple(
            str_opt(params.get("baselinePath")), str_opt(params.get("path1")), str_opt(params.get("path2"))
        )
        if (d1 is not None or d2 is not None) and triple is not None:
            raise ValueError("Cannot combine directories with baseline/path triple.")
        return mode, [c1, c2], str_opt(params.get("baselinePath")), judge_model, timeout, archive

    raise ValueError(f"Unsupported mode: {mode}")


class JobStore:
    """Thread-safe JSON file backing store for duel jobs."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir.resolve()
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._jobs_file = self._data_dir / "jobs.json"
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, object]] = self._load()

    @property
    def data_dir(self) -> Path:
        return self._data_dir

    def _load(self) -> dict[str, dict[str, object]]:
        if not self._jobs_file.is_file():
            return {}
        try:
            raw: object = json.loads(self._jobs_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        return {str(k): {str(ik): iv for ik, iv in v.items()} for k, v in raw.items() if isinstance(v, dict)}

    def update(self, job_id: str, updates: dict[str, object]) -> dict[str, object]:
        with self._lock:
            job = dict(self._jobs.get(job_id, {}))
            job.update(updates)
            self._jobs[job_id] = job
            tmp = self._jobs_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._jobs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(self._jobs_file)
            return dict(job)

    def list_jobs(self, limit: int = 15) -> list[dict[str, object]]:
        with self._lock:
            items = sorted(self._jobs.values(), key=lambda j: str(j.get("created_at", "")), reverse=True)
            return [dict(item) for item in items[:limit]]

    def get_job(self, job_id: str) -> dict[str, object]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise ValueError(f"Unknown job ID: {job_id}")
            return dict(job)
