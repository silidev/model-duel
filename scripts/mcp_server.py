"""Stdio JSON-RPC 2.0 MCP server for the Model Duel App UI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from mcp_handlers import McpHandlers
from mcp_registry import APP_MIME, APP_URI, RESOURCES, TOOLS


def handle_rpc(msg: dict[str, object], handlers: McpHandlers) -> dict[str, object] | None:
    """Process one JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = msg.get("method")
    msg_id = msg.get("id")
    params_raw = msg.get("params")
    params: dict[str, object] = (
        {str(k): v for k, v in params_raw.items()} if isinstance(params_raw, dict) else {}
    )

    if not isinstance(method, str):
        return _rpc_error(msg_id, -32600, "Invalid Request")
    if method.startswith("notifications/"):
        return None
    if msg_id is None:
        return None

    if method == "initialize":
        proto = params.get("protocolVersion")
        version = proto if isinstance(proto, str) and proto else "2025-03-26"
        return _rpc_ok(msg_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "model-duel", "version": "1.0.0"},
        })
    if method == "ping":
        return _rpc_ok(msg_id, {})
    if method == "tools/list":
        return _rpc_ok(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str):
            return _rpc_error(msg_id, -32602, "Missing tool name")
        args_raw = params.get("arguments")
        args = {str(k): v for k, v in args_raw.items()} if isinstance(args_raw, dict) else {}
        return _rpc_ok(msg_id, handlers.call_tool(name, args))
    if method == "resources/list":
        return _rpc_ok(msg_id, {"resources": RESOURCES})
    if method == "resources/read":
        uri = params.get("uri")
        if uri != APP_URI:
            return _rpc_error(msg_id, -32602, f"Unknown resource URI: {uri}")
        try:
            html = handlers.read_app_html()
        except OSError as exc:
            return _rpc_error(msg_id, -32603, str(exc))
        return _rpc_ok(msg_id, {
            "contents": [{
                "uri": APP_URI,
                "mimeType": APP_MIME,
                "text": html,
                "_meta": {"ui": {"prefersBorder": False}},
            }]
        })
    return _rpc_error(msg_id, -32601, f"Method not found: {method}")


def _rpc_ok(msg_id: object, result: dict[str, object]) -> dict[str, object]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _rpc_error(msg_id: object, code: int, message: str) -> dict[str, object]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def resolve_data_dir(raw_arg: str) -> Path:
    """Resolve --data-dir, falling back when ${PLUGIN_DATA} expands to empty."""
    cleaned = raw_arg.strip()
    return Path(cleaned) if cleaned else Path.home() / ".gemini" / "config" / "model-duel-data"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the stdio MCP loop."""
    default_html = Path(__file__).resolve().parent.parent / "ui" / "dist" / "app.html"
    parser = argparse.ArgumentParser(description="Model Duel MCP server")
    parser.add_argument("--data-dir", default="")
    parser.add_argument("--html-path", default=str(default_html))
    args = parser.parse_args(argv)

    handlers = McpHandlers(resolve_data_dir(str(args.data_dir)), Path(args.html_path))
    for line in sys.stdin:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            parsed: object = json.loads(stripped)
            if not isinstance(parsed, dict):
                resp: dict[str, object] | None = _rpc_error(None, -32600, "Invalid Request")
            else:
                resp = handle_rpc({str(k): v for k, v in parsed.items()}, handlers)
        except json.JSONDecodeError:
            resp = _rpc_error(None, -32700, "Parse error")
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
