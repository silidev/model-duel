# Model Duel (`/model_duel`)

An Antigravity plugin for **isolated, blind A/B model comparison** with a two-stage judge verdict on whether the stronger model is worth the cost.

## Features

- **Native Antigravity MCP App UI (`open_model_duel`):** Open directly from Antigravity's side pane (`+` → **Model Duel**), the left sidebar (**Model Duel**), or by asking the agent to open Model Duel. Features an interactive 3-mode form (Live-vs-Copy Path, Text/No Path, Post-Hoc Compare), path browser modal, configurable Judge Model, live progress polling, rendered metrics/verdicts, and a **Copy Command** button in Global View (and when LS env is unavailable) to generate a ready-to-paste `/model_duel` command.
- **Post-Hoc Comparison (`prepare`):** Compares two already completed conversations using their local transcripts (`transcript.jsonl` / `transcript_full.jsonl`).
- **Optional Directory Diff (`--dir1`, `--dir2`):** Compares file outputs across two separate target directories as an anonymized unified diff (no `git worktree` needed).
- **Live-vs.-Copy Path Mode (`--target-path`, `--live-model`):** Snapshots a baseline and working copy for either a **single file** or an **entire directory tree** (skipping `.git`, `node_modules`, `__pycache__`, etc.) before dispatch so the stronger (`live`) model edits the real path while the weaker (`copy`) model works only on an isolated copy; audits transcript tool calls for violations and sends symmetric baseline diffs to the blind judge. Also available post-hoc via `--baseline-path`, `--path1`, and `--path2`.
- **Direct Dispatch (`dispatch`):** Optionally starts the same prompt in two separate conversations on two **explicitly chosen** models via `ConversationService/CreateConversation`.
- **Two-Stage Blind Judging:**
  1. **Stage 1 (Strictly Blind):** Evaluates `blind_packet.md` (randomized A/B assignment, redacted model names/IDs/paths) and writes `blind_verdict.md`.
  2. **Stage 2 (Unblinding):** Reads `reveal_key.json` only afterward (model mapping, tokens, runtime, tool errors, isolation violations, conversation links, and a clear cost/benefit verdict).

## Configuration

- **Comparison Models:** Intentionally **no default models**. Missing or identical models fail fast with a clear error message.
- **Judge Model:** Configurable via `DEFAULT_JUDGE_MODEL` at the top of `scripts/model_duel.py` (default: `"gemini-4-neon-high"`, overridable via `--judge-model`).
- **Timeout:** Defaults to `600` seconds (`DIRECT_RUN_TIMEOUT_SECONDS`); set `--timeout 0` (or `0` in the UI) for unlimited wait.

## Installation

Install directly from GitHub via the Antigravity CLI:

```bash
agy plugin install https://github.com/silidev/model-duel
```

Or register a local checkout in `~/.gemini/config/plugins.json`:

```json
{
  "entries": [
    {
      "path": "<parent-dir-of-plugin>",
      "include_only": ["model-duel"]
    }
  ]
}
```

## Chat Usage Examples

Post-hoc comparison of two conversations:
```text
/model_duel Compare @[conversation:Run-1] and @[conversation:Run-2]
```

With two separate output directories:
```text
/model_duel Compare @[conversation:Run-1] (dir D:\test\v1) with @[conversation:Run-2] (dir D:\test\v2)
```

Direct dispatch on two explicitly chosen models:
```text
/model_duel Run with gemini-helium-medium vs gemini-4-neon-high: Write a robust CSV parser in Python
```

Live-vs.-Copy comparison on a file or directory tree:
```text
/model_duel Run with gemini-4-neon-high (live) vs gemini-helium-medium (copy) on path "path/to/file_or_dir": <Task>
```

## More Antigravity Tools

This project is part of [agyTools](https://github.com/silidev/agyTools) — a collection of tools and plugins for Google Antigravity. Check out the full list there for more utilities.
- Searchable web catalog: [silidev.github.io](https://silidev.github.io/#antigravity)
