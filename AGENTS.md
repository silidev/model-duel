# AGENTS.md — `model-duel`

## Plugin & MCP Runtime Quirks
- Registered via `~/.gemini/config/plugins.json` (`include_only: ["model-duel"]`); plugin `name`: `model-duel`, skill & slash command: `skills/model_duel/SKILL.md` (`/model_duel`, `disable-model-invocation: true`).
- Namespaced MCP server name: `model-duel_model-duel`. Reload via `POST http://$ANTIGRAVITY_LS_ADDRESS/exa.language_server_pb.LanguageServerService/RefreshMcpServers` with header `x-codeium-csrf-token: $ANTIGRAVITY_CSRF_TOKEN` and body `{"serverName":"model-duel_model-duel"}`.
- `GetAllPlugins` inlines full `SKILL.md` text (always filter); MCP entries use `.serverName`, not `.name`.
- `${PLUGIN_DATA}` in `mcp_config.json` can expand to empty (`--data-dir=`); `mcp_server.py:resolve_data_dir()` falls back to `~/.gemini/config/model-duel-data` to avoid writing runtime state into the repo.
- Antigravity does not inject `ANTIGRAVITY_LS_ADDRESS` / `ANTIGRAVITY_CSRF_TOKEN` into stdio MCP subprocesses (`lsConnected` is `false`); UI falls back to `app.sendMessage()` (Side Pane) and Copy Command (Global View).
- Python `mcp` package is not installed; `scripts/mcp_server.py` is intentionally stdlib-only JSON-RPC 2.0 over stdio.

## Transcripts & `ConversationService`
- Transcripts live at `~/.gemini/antigravity/brain/<conv-id>/.system_generated/logs/transcript.jsonl` (+ `transcript_full.jsonl`).
- `PLANNER_RESPONSE` records `model`, `input_tokens`, `cache_read_tokens`, `output_tokens`, `tool_calls`, `created_at`. Plan+Execute conversations log multiple models (`models_used` preserves order).
- When `truncated_fields` includes `"content"`, load the matching `step_index` from `transcript_full.jsonl`.
- `ConversationService` (`POST http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/<Method>`) requires `Content-Type: application/json`, `Connect-Protocol-Version: 1`, `x-antigravity-csrf-token: $ANTIGRAVITY_CSRF_TOKEN`. `CreateConversation` honors exact model IDs (e.g. `gemini-4-hydrogen-low`, `gemini-4-neon-high`) and runs to `RUN_STATE_IDLE`.
- Timeout: `DIRECT_RUN_TIMEOUT_SECONDS = 600` (default); `0` = unlimited, `< 0` raises `ValueError`.

## MCP App UI (`ui/`)
- Build with CWD inside `ui/` (`npm install`, `npm run build` → `ui/dist/app.html`); `npm --prefix` from another CWD fails on Windows. `ui/dist/app.html` is committed (self-contained, CSP `default-src 'none'`); `ui/node_modules/` is gitignored.
- `ui/build.mjs` outputs `format: "iife"` → no top-level `await` in `ui/src/main.ts`.
- Fast UI iteration without restart: set `MODEL_DUEL_APP_HTML` to point to a rebuilt `app.html`.
- Dark Mode CSS token quirk: `--color-background-info` is dark-tinted and `--color-text-inverse` is dark/black — never pair them; use `--color-background-info` + `--color-text-primary` + `1px solid --color-border-info` for primary buttons.

## Isolation & Repo Constraints
- `prepare_path_sandbox()` copies a file or directory tree (excluding `IGNORED_DIRS`) into `<out_dir>/path_sandbox/` and rejects `--out-dir` inside `--target-path`.
- Copy-run prompt wraps isolation rules in `<!-- MODEL_DUEL_ISOLATION_START --> ... <!-- MODEL_DUEL_ISOLATION_END -->` (stripped by `blind_sanitizer.clean_prompt()`); `copy_isolation_violations` stays strictly out of `blind_packet.md`.
- No default comparison models (missing/identical models must error); `DEFAULT_JUDGE_MODEL = "gemini-4-neon-high"` at top of `scripts/model_duel.py`.
- Keep every `scripts/*.py` strictly `< 5120` bytes; tests inherit `DuelTestCase` (`assertEqual`, mocked HTTP/FS).
- Public repo: all tracked files in English, zero personal paths.
