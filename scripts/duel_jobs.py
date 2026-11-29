"""Background runner orchestrating isolated runs and blind judging."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import uuid

from duel_runner import run_prepare, validate_dirs, validate_path_triple
from job_store import JobStore, read_text_opt, str_opt, validate_job_params
from model_duel import POLL_INTERVAL_SECONDS
from remote_runner import run_dispatch, run_judge


class JobManager:
    """Starts, tracks, and persists Model Duel jobs."""

    def __init__(self, data_dir: Path, brain_root: Path | None = None) -> None:
        self._store = JobStore(data_dir)
        self._brain_root = brain_root

    def list_jobs(self, limit: int = 15) -> list[dict[str, object]]:
        return self._store.list_jobs(limit)

    def get_job(self, job_id: str) -> dict[str, object]:
        return self._store.get_job(job_id)

    def start_job(self, params: dict[str, object]) -> dict[str, object]:
        """Validate inputs and spawn background worker thread."""
        mode, models, target_label, judge_model, timeout, archive = validate_job_params(params)
        job_id = uuid.uuid4().hex[:10]
        out_dir = self._store.data_dir / "runs" / job_id

        job: dict[str, object] = {
            "job_id": job_id,
            "mode": mode,
            "status": "running",
            "stage_detail": "Running isolated models..." if mode != "post_hoc" else "Preparing blind packet...",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "models": models,
            "judge_model": judge_model,
            "target_path": target_label,
        }
        self._store.update(job_id, job)
        worker = threading.Thread(
            target=self._run_worker,
            args=(job_id, mode, params, out_dir, judge_model, timeout, archive),
            daemon=True,
        )
        worker.start()
        return job

    def _run_worker(
        self, job_id: str, mode: str, params: dict[str, object],
        out_dir: Path, judge_model: str, timeout: int, archive: bool,
    ) -> None:
        try:
            summary = self._execute_stage_one(mode, params, out_dir, judge_model, timeout, archive)
            packet_path = str(summary["blind_packet"])
            reveal_path = str(summary["reveal_key"])
            self._store.update(job_id, {
                "status": "judging",
                "stage_detail": f"Evaluating blindly with {judge_model}...",
                "blind_packet": packet_path,
                "reveal_key": reveal_path,
                "copy_isolation_violations": summary.get("copy_isolation_violations", []),
            })
            judge_res = run_judge(
                Path(packet_path), Path(reveal_path), judge_model, POLL_INTERVAL_SECONDS, timeout, self._brain_root
            )
            reveal_raw = read_text_opt(reveal_path)
            verdict_path = Path(packet_path).parent / "blind_verdict.md"
            self._store.update(job_id, {
                "status": "done",
                "stage_detail": "Completed",
                "blind_verdict": str(verdict_path) if verdict_path.is_file() else None,
                "judge_conversation_id": judge_res["judge_conversation_id"],
                "report": judge_res["report"],
                "reveal_data": json.loads(reveal_raw) if reveal_raw else None,
            })
        except Exception as exc:  # noqa: BLE001 - persist any background failure cleanly
            self._store.update(job_id, {"status": "error", "stage_detail": "Failed", "error": str(exc)})

    def _execute_stage_one(
        self, mode: str, params: dict[str, object],
        out_dir: Path, judge_model: str, timeout: int, archive: bool,
    ) -> dict[str, object]:
        d1, d2 = validate_dirs(str_opt(params.get("dir1")), str_opt(params.get("dir2")))
        if mode in ("live_copy", "dispatch"):
            m1 = str_opt(params.get("model1")) or ""
            m2 = str_opt(params.get("model2")) or ""
            prompt = str_opt(params.get("prompt")) or ""
            target_str = str_opt(params.get("targetPath"))
            target = Path(target_str) if target_str else None
            live = (str_opt(params.get("liveModel")) or m1) if mode == "live_copy" else None
            return run_dispatch(
                m1, m2, prompt, d1, d2, judge_model, out_dir, POLL_INTERVAL_SECONDS,
                timeout, archive, self._brain_root, target, live,
            )
        triple = validate_path_triple(
            str_opt(params.get("baselinePath")), str_opt(params.get("path1")), str_opt(params.get("path2"))
        )
        return run_prepare(
            str_opt(params.get("conv1")) or "", str_opt(params.get("conv2")) or "",
            d1, d2, judge_model, out_dir, bool(params.get("allowSameModel", False)),
            self._brain_root, triple,
        )
