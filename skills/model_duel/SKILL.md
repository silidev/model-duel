---
name: model_duel
description: >-
  Compares the results of two different models in strict isolation and blind
  judging (post-hoc across two conversations with optional directories or
  baseline/path diffs, or via direct dispatch including live-vs-copy
  file or directory-tree editing) and evaluates whether the stronger model is
  worth using.
disable-model-invocation: true
---

# `/model_duel` — Blind A/B Model Comparison with Judge Verdict

This skill compares two model runs **strictly blind** in two separate stages
to eliminate prestige and position bias, then evaluates whether the stronger
or more expensive model is worth using for this type of task.

Locate the CLI runner relative to this skill file (`../../scripts/model_duel.py`,
i.e. `<plugin-dir>/scripts/model_duel.py`). If the user wants the interactive
GUI instead of a chat run, call the `open_model_duel` MCP tool.

---

## 1. Strict Input Validation (NO Default Comparison Models)

First determine which mode the user requested:

### Mode A: Post-Hoc Comparison (Default, Recommended)
The user references **two completed conversations** (via `@[conversation:...]`
with conversation IDs in metadata, or directly as IDs), plus optionally either:
- **two separate output directories**, or
- **a path triple** (`--baseline-path`, `--path1`, `--path2` — either all three
  are files or all three are directory trees).

- Missing one or both conversation IDs → **abort immediately with a clear
  error message** explaining what is missing.
- Only *one* directory specified, or incomplete path-triple flags → **abort
  immediately with an error**.

### Mode B: Direct Dispatch to Two Models
The user asks the command to run the task directly on two separate models.

- **No default comparison models:** The user **must** explicitly specify both
  models (e.g. `gemini-4-hydrogen-medium` vs. `gemini-4-neon-high`).
- Missing either model, identical models, or missing task prompt → **abort
  immediately with a clear error message** and never silently fall back to
  default models.
- If the task produces directory outputs, two distinct target directories may
  optionally be provided.

### Mode C: Live-vs.-Copy Path Comparison (File or Directory Tree)
The user wants to test a task that edits **an existing file or an entire
directory tree** where the stronger model edits the **live** path directly and
the weaker model works on an isolated **copy**.

- **Direct dispatch:** The user **must** explicitly specify `--target-path`
  (file or directory tree) and `--live-model` (matching either `--model1` or
  `--model2`), in addition to both models and the task prompt. Missing
  `--live-model` or combining with `--dir1`/`--dir2` → **abort immediately with
  an error**.
- Before starting either conversation, `model_duel.py` creates a baseline
  snapshot and a working copy under `<out_dir>/path_sandbox/` (for directory
  trees, noisy directories like `.git`, `node_modules`, and `__pycache__` are
  excluded), injects an isolation directive into the copy model's prompt, audits
  the copy run's transcript tool calls afterward, and builds symmetric baseline
  diffs for Candidate A and Candidate B.
- **Post-hoc:** Also supported via `prepare --baseline-path <base> --path1 <p1> --path2 <p2>`.

### Judge Model
- Default is `DEFAULT_JUDGE_MODEL` at the top of `scripts/model_duel.py`
  (currently `gemini-4-neon-high`).
- If the user specifies a different judge model, pass `--judge-model <id>`.

---

## 2. Run the Python Orchestrator

Create a unique scratch directory:
`<Artifact Directory Path>/scratch/duel-<YYYYMMDD-HHMMSS>`

- **Mode A (`prepare`):**
  ```powershell
  python "<plugin-dir>/scripts/model_duel.py" prepare `
    --conv1 "<id1>" --conv2 "<id2>" `
    --out-dir "<out_dir>"
  ```
  *(Pass `--dir1 "<path1>" --dir2 "<path2>"` for separate directories, or
  `--baseline-path "<base>" --path1 "<p1>" --path2 "<p2>"` for a file or
  directory-tree triple. Only pass `--allow-same-model` if explicitly requested.)*

- **Mode B / C (`dispatch`):**
  ```powershell
  python "<plugin-dir>/scripts/model_duel.py" dispatch `
    --model1 "<model1>" --model2 "<model2>" `
    --prompt "<task>" `
    --out-dir "<out_dir>"
  ```
  *(Pass `--dir1` + `--dir2` for separate directories, OR `--target-path "<path>" --live-model "<live_model>"` for Live-vs.-Copy mode; optionally `--archive`.)*

The script validates inputs, redacts model names/IDs/paths (and strips any
copy-isolation tags), randomly assigns Candidate A / B, and outputs **only**
safe paths (`blind_packet`, `reveal_key`) plus `judge_model` and
`caller_matches_judge`.

---

## 3. Judge Check (`caller_matches_judge`)

Inspect the JSON output from the script:

- **If `caller_matches_judge == false`:**
  Delegate the entire 2-stage evaluation to the configured judge model via the
  `judge` subcommand:
  ```powershell
  python "<plugin-dir>/scripts/model_duel.py" judge `
    --blind-packet "<blind_packet>" `
    --reveal-key "<reveal_key>"
  ```
  *(Pass `--judge-model` here as well if overridden.)*
  Present the returned `report` plus a link to the judge conversation and
  **stop** (do not read `reveal_key.json` in this conversation).

- **If `caller_matches_judge == true`:**
  You *are* the configured judge model. Execute Stage 1 and Stage 2 strictly
  in order yourself.

---

## 4. Stage 1 — Strictly Blind Evaluation (Bias-Free)

> [!CAUTION]
> In Stage 1, read **only** `blind_packet.md`! Do **NOT** read `reveal_key.json`
> until Stage 1 is completely finished and saved.

1. Read `<out_dir>/blind_packet.md` with `read_file`.
2. Score Candidate A and Candidate B independently (scale 1–5) on fixed rubric
   dimensions:
   - **Correctness & Code/Factual Quality** (bugs, logic flaws, hallucinations)
   - **Completeness & Edge Cases** (was everything relevant addressed?)
   - **Rule Adherence** (e.g. `AGENTS.md` / explicit constraints in the prompt)
   - **Structure & Actionability** (clarity, practical value, signal-to-noise)
3. Highlight **only relevant substantive differences** (skip minor phrasing nitpicks).
4. Pick a blind winner (**Candidate A / Candidate B / Tie**) and rate the
   practical gap (negligible / noticeable / decisive).
5. Save this blind verdict to `<out_dir>/blind_verdict.md` via `write_file`.

---

## 5. Stage 2 — Unblinding & "Is the Stronger Model Worth It?"

Only **after** `blind_verdict.md` has been written:

1. Read `<out_dir>/reveal_key.json` with `read_file`.
2. Map Candidate A and Candidate B to the real models **without** revising the
   blind verdict from Stage 1.
3. If `copy_isolation_violations` is present and non-empty in `reveal_key.json`,
   report those violations prominently in the final output.
4. Present a concise report:
   - **Traffic-Light Verdict:**
     - `✅ Stronger model clearly worth it`
     - `🟡 Marginal gain – cheaper model is usually enough`
     - `🟢 Equivalent (or cheaper model better) – prefer the cheaper model`
   - **Relevant Differences (from Stage 1):** Mapped to the revealed models.
   - **Metrics Table:** Model, conversation link (`[Model](conversation://<id>)`),
     input/cache/output tokens, duration (s), planner turns, tool calls, errors.
   - **Task Takeaway:** Clear cost/quota vs. quality recommendation for this
     class of task.
