"""MCP tool and resource definitions for the Model Duel App UI."""

from __future__ import annotations

APP_URI = "ui://model-duel/app.html"
APP_MIME = "text/html;profile=mcp-app"

_APP_ONLY_META: dict[str, object] = {"ui": {"visibility": ["app"]}}
_PANE_META: dict[str, object] = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Model Duel"},
            {"type": "global", "title": "Model Duel"},
        ]
    },
}

TOOLS: list[dict[str, object]] = [
    {
        "name": "open_model_duel",
        "title": "Model Duel",
        "description": (
            "Open the interactive Model Duel UI to run or inspect isolated blind A/B model "
            "comparisons (Live-vs-Copy file/directory mode, text dispatch, or post-hoc compare)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["live_copy", "dispatch", "post_hoc"]},
                "targetPath": {"type": "string"},
                "prompt": {"type": "string"},
            },
        },
        "_meta": _PANE_META,
    },
    {
        "name": "duel_bootstrap",
        "description": "Load available models, defaults, recent conversations, and job history.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "duel_browse_path",
        "description": "List local directories and files for selecting a target path.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "duel_start",
        "description": "Start a blind A/B model duel job in the background.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string"},
                "model1": {"type": "string"},
                "model2": {"type": "string"},
                "liveModel": {"type": "string"},
                "targetPath": {"type": "string"},
                "prompt": {"type": "string"},
                "conv1": {"type": "string"},
                "conv2": {"type": "string"},
                "dir1": {"type": "string"},
                "dir2": {"type": "string"},
                "baselinePath": {"type": "string"},
                "path1": {"type": "string"},
                "path2": {"type": "string"},
                "judgeModel": {"type": "string"},
                "archive": {"type": "boolean"},
                "timeout": {"type": "integer"},
                "allowSameModel": {"type": "boolean"},
            },
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "duel_job_status",
        "description": "Read the current status and results of a duel job.",
        "inputSchema": {
            "type": "object",
            "properties": {"jobId": {"type": "string"}},
            "required": ["jobId"],
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "duel_read_artifact",
        "description": "Read blind_packet.md or blind_verdict.md for a finished job.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "jobId": {"type": "string"},
                "kind": {"type": "string", "enum": ["blind_packet", "blind_verdict"]},
            },
            "required": ["jobId", "kind"],
        },
        "_meta": _APP_ONLY_META,
    },
]

RESOURCES: list[dict[str, object]] = [
    {
        "uri": APP_URI,
        "name": "Model Duel UI",
        "description": "Self-contained interactive MCP App UI for Model Duel.",
        "mimeType": APP_MIME,
    }
]
