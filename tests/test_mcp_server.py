"""Unit tests for mcp_registry.py, mcp_handlers.py, and mcp_server.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from mcp_handlers import McpHandlers
from mcp_registry import APP_MIME, APP_URI
from mcp_server import handle_rpc, resolve_data_dir
from test_base import DuelTestCase


class TestMcpServer(DuelTestCase):
    """Verify MCP JSON-RPC protocol, UI metadata, and app-only tool visibility."""

    def test_initialize_tools_resources_and_open_tool(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html = root / "app.html"
            html.write_text("<!doctype html><html><body>OK</body></html>", encoding="utf-8")
            handlers = McpHandlers(root / "data", html, root / "brain")

            init_resp = handle_rpc(
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
                handlers,
            )
            assert init_resp is not None
            init_result = init_resp["result"]
            assert isinstance(init_result, dict)
            self.assertEqual(init_result["protocolVersion"], "2025-03-26")

            tools_resp = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, handlers)
            assert tools_resp is not None
            tools = tools_resp["result"]["tools"]  # type: ignore[index]
            by_name = {t["name"]: t for t in tools}

            open_tool = by_name["open_model_duel"]
            self.assertEqual(open_tool["_meta"]["ui"]["resourceUri"], APP_URI)
            entrypoints = open_tool["_meta"]["com.google.antigravity/ui"]["entrypoints"]
            self.assertEqual([e["type"] for e in entrypoints], ["aux_pane", "global"])
            self.assertEqual(by_name["duel_start"]["_meta"]["ui"]["visibility"], ["app"])

            res_resp = handle_rpc(
                {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": APP_URI}},
                handlers,
            )
            assert res_resp is not None
            contents = res_resp["result"]["contents"]  # type: ignore[index]
            self.assertEqual(contents[0]["mimeType"], APP_MIME)
            self.assertIn("<body>OK</body>", contents[0]["text"])

            call_resp = handle_rpc(
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "open_model_duel", "arguments": {}}},
                handlers,
            )
            assert call_resp is not None
            sc = call_resp["result"]["structuredContent"]  # type: ignore[index]
            self.assertEqual(sc["defaultJudgeModel"], "gemini-4-neon-high")
            self.assertEqual(isinstance(sc["models"], list), True)

    def test_empty_data_dir_falls_back_to_default(self) -> None:
        self.assertEqual(resolve_data_dir(""), Path.home() / ".gemini" / "config" / "model-duel-data")
        self.assertEqual(resolve_data_dir("C:/tmp/custom"), Path("C:/tmp/custom"))


if __name__ == "__main__":
    unittest.main()
