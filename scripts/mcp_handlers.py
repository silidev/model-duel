"""Tool execution handlers for the Model Duel MCP server."""

from __future__ import annotations

import os
from pathlib import Path

from duel_jobs import JobManager
from local_discovery import KNOWN_MODELS, browse_filesystem, list_recent_conversations
from model_duel import DEFAULT_JUDGE_MODEL


class McpHandlers:
    """Executes MCP tool calls and serves the bundled HTML resource."""

    def __init__(self, data_dir: Path, html_path: Path, brain_root: Path | None = None) -> None:
        self._html_path = html_path
        self._brain_root = brain_root
        self._jobs = JobManager(data_dir, brain_root)

    def ls_connected(self) -> bool:
        addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
        token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
        return bool(addr and token)

    def read_app_html(self) -> str:
        override = os.environ.get("MODEL_DUEL_APP_HTML", "").strip()
        path = Path(override) if override else self._html_path
        if not path.is_file():
            raise FileNotFoundError(f"MCP App HTML bundle not found: {path}")
        return path.read_text(encoding="utf-8")

    def bootstrap_payload(self, initial_args: dict[str, object] | None = None) -> dict[str, object]:
        return {
            "models": list(KNOWN_MODELS),
            "defaultJudgeModel": DEFAULT_JUDGE_MODEL,
            "lsConnected": self.ls_connected(),
            "recentConversations": list_recent_conversations(30, self._brain_root),
            "jobs": self._jobs.list_jobs(15),
            "initial": initial_args or {},
        }

    def call_tool(self, name: str, args: dict[str, object]) -> dict[str, object]:
        try:
            if name == "open_model_duel":
                payload = self.bootstrap_payload(args)
                return {
                    "content": [{"type": "text", "text": "Model Duel UI opened."}],
                    "structuredContent": payload,
                }
            if name == "duel_bootstrap":
                return self._ok("Bootstrap loaded.", self.bootstrap_payload())
            if name == "duel_browse_path":
                raw_path = args.get("path")
                res = browse_filesystem(raw_path if isinstance(raw_path, str) else None)
                return self._ok("Directory listed.", res)
            if name == "duel_start":
                job = self._jobs.start_job(args)
                return self._ok(f"Job {job['job_id']} started.", {"job": job})
            if name == "duel_job_status":
                job_id = str(args.get("jobId", ""))
                job = self._jobs.get_job(job_id)
                return self._ok(f"Job {job_id}: {job.get('status')}", {"job": job})
            if name == "duel_read_artifact":
                job_id = str(args.get("jobId", ""))
                kind = str(args.get("kind", ""))
                if kind not in ("blind_packet", "blind_verdict"):
                    raise ValueError(f"Invalid artifact kind: {kind}")
                job = self._jobs.get_job(job_id)
                path_val = job.get(kind)
                if not isinstance(path_val, str) or not Path(path_val).is_file():
                    raise ValueError(f"Artifact {kind} is not available for job {job_id}.")
                text = Path(path_val).read_text(encoding="utf-8", errors="replace")
                return self._ok(text, {"kind": kind, "text": text})
            return self._err(f"Unknown tool: {name}")
        except (ValueError, RuntimeError, OSError) as exc:
            return self._err(str(exc))

    @staticmethod
    def _ok(text: str, structured: dict[str, object]) -> dict[str, object]:
        return {"content": [{"type": "text", "text": text}], "structuredContent": structured}

    @staticmethod
    def _err(message: str) -> dict[str, object]:
        return {
            "content": [{"type": "text", "text": message}],
            "structuredContent": {"error": message},
            "isError": True,
        }
