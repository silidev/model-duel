# AGENTS.md — `model-duell`

Nicht-offensichtliche technische Erkenntnisse für Wartung und Weiterentwicklung dieses Plugins:

1. **Transkript-Schema & Kürzungen (`transcript.jsonl` vs. `transcript_full.jsonl`):**
   - Antigravity protokolliert pro `PLANNER_RESPONSE`-Schritt `model`, `input_tokens`, `cache_read_tokens`, `output_tokens`, `tool_calls` und `created_at`.
   - Bei Plan+Execute-Läufen enthält eine Konversation mehrere `PLANNER_RESPONSE`-Modelle (z. B. Planungsmodell + Ausführungsmodell); `models_used` erfasst alle in Reihenfolge ihres Auftretens.
   - Sobald `truncated_fields` bei einem `USER_INPUT`- oder `PLANNER_RESPONSE`-Schritt `"content"` enthält, muss derselbe `step_index` aus `transcript_full.jsonl` nachgeladen werden.

2. **`ConversationService` (Smoke-Test bestätigt):**
   - `POST http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/<Method>` benötigt zwingend die Header `Content-Type: application/json`, `Connect-Protocol-Version: 1` und `x-antigravity-csrf-token: $ANTIGRAVITY_CSRF_TOKEN`.
   - `CreateConversation` akzeptiert exakte Modell-IDs (z. B. `gemini-4-hydrogen-low`), schreibt diese sauber ins Transkript und läuft bis `RUN_STATE_IDLE`.

3. **Plug-in-Registrierung & Designgrenzen:**
   - Eingebunden über `C:\Users\helge\.gemini\config\plugins.json` (`include_only: [..., "model-duell"]`).
   - Keine Standard-Vergleichsmodelle einführen; `DEFAULT_JUDGE_MODEL` steht ganz oben in `scripts/model_duell.py`.
   - Alle Python-Module unter `scripts/` strikt unter 5 KB halten; Unit-Tests in `tests/` nutzen `DuelTestCase` (mit Pfad-/Funktions-Logging bei Fehlschlägen) und mocken HTTP/Dateisystem.
