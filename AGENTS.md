# AGENTS.md — `model-duel`

Non-obvious technical notes for maintaining and extending this plugin:

1. **Transcript Schema & Truncation (`transcript.jsonl` vs. `transcript_full.jsonl`):**
   - Antigravity records `model`, `input_tokens`, `cache_read_tokens`, `output_tokens`, `tool_calls`, and `created_at` per `PLANNER_RESPONSE` step.
   - Plan+Execute runs contain multiple `PLANNER_RESPONSE` models in one conversation (planner + execution model); `models_used` preserves all distinct models in order of appearance.
   - Whenever `truncated_fields` on a `USER_INPUT` or `PLANNER_RESPONSE` step contains `"content"`, the full text must be loaded by `step_index` from `transcript_full.jsonl`.

2. **`ConversationService` RPC:**
   - `POST http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/<Method>` requires `Content-Type: application/json`, `Connect-Protocol-Version: 1`, and `x-antigravity-csrf-token: $ANTIGRAVITY_CSRF_TOKEN`.
   - `CreateConversation` honors exact model IDs (verified with `gemini-4-hydrogen-low`), logs them in `transcript.jsonl`, and runs autonomously to `RUN_STATE_IDLE`.

3. **Design Boundaries:**
   - Never add default comparison models; both comparison models must be explicitly provided.
   - `DEFAULT_JUDGE_MODEL` lives at the very top of `scripts/model_duel.py`.
   - Keep all Python modules under `scripts/` under 5 KB; unit tests in `tests/` inherit from `DuelTestCase` (logging test function, file name, and full path on failure) and mock HTTP/filesystem calls.
