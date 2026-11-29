import type { BootstrapData, ConversationSummary, DuelMode, ModelOption } from "./types.js";

export interface FormState {
  mode: DuelMode;
  model1: string;
  model1Custom: string;
  model2: string;
  model2Custom: string;
  targetPath: string;
  prompt: string;
  conv1: string;
  conv2: string;
  dir1: string;
  dir2: string;
  baselinePath: string;
  path1: string;
  path2: string;
  judgeModel: string;
  archive: boolean;
  timeout: number;
  allowSameModel: boolean;
}

function escAttr(val: string): string {
  return val.replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function renderModelSelect(id: string, selected: string, customVal: string, models: ModelOption[], label: string): string {
  const opts = [
    `<option value="">-- Select model (required) --</option>`,
    ...models.map((m) => `<option value="${escAttr(m.id)}"${selected === m.id ? " selected" : ""}>${escAttr(m.label)}</option>`),
    `<option value="__custom__"${selected === "__custom__" ? " selected" : ""}>Custom model ID...</option>`,
  ].join("");
  const customBox = selected === "__custom__"
    ? `<input id="${id}-custom" type="text" placeholder="e.g. gemini-4-neon-high" value="${escAttr(customVal)}" />`
    : "";
  return `<label>${escAttr(label)}<select id="${id}">${opts}</select>${customBox}</label>`;
}

function renderConvSelect(id: string, selected: string, convs: ConversationSummary[], label: string): string {
  const opts = [
    `<option value="">-- Select conversation --</option>`,
    ...convs.map((c) => {
      const txt = `${c.prompt_preview} · ${c.primary_model} · ${c.updated_at.slice(0, 10)}`;
      return `<option value="${escAttr(c.id)}"${selected === c.id ? " selected" : ""}>${escAttr(txt)}</option>`;
    }),
  ].join("");
  return `<label>${escAttr(label)}<select id="${id}">${opts}</select></label>`;
}

export function renderForm(
  boot: BootstrapData,
  state: FormState,
  formError: string | null,
  canMessage: boolean,
  copiedCmd: { cmd: string; note: string } | null = null,
): string {
  const judgeOpts = [
    ...boot.models.map((m) => `<option value="${escAttr(m.id)}"${state.judgeModel === m.id ? " selected" : ""}>${escAttr(m.label)}</option>`),
  ].join("");

  let modeFields = "";
  if (state.mode === "live_copy" || state.mode === "dispatch") {
    const m1Label = state.mode === "live_copy" ? "Live Model (edits real path)" : "Model 1 (isolated)";
    const m2Label = state.mode === "live_copy" ? "Copy Model (edits isolated copy)" : "Model 2 (isolated)";
    modeFields += `<div class="grid-2">
      ${renderModelSelect("f-m1", state.model1, state.model1Custom, boot.models, m1Label)}
      ${renderModelSelect("f-m2", state.model2, state.model2Custom, boot.models, m2Label)}
    </div>`;
    if (state.mode === "live_copy") {
      modeFields += `<label>Target Path (file or directory tree)
        <div class="row">
          <input id="f-target" type="text" placeholder="Path to file or folder..." value="${escAttr(state.targetPath)}" />
          <button type="button" id="btn-browse">Browse...</button>
        </div>
      </label>`;
    }
    modeFields += `<label>Task Prompt<textarea id="f-prompt" placeholder="Describe the task both models should perform independently...">${escAttr(state.prompt)}</textarea></label>`;
  } else {
    modeFields += `<div class="grid-2">
      ${renderConvSelect("f-c1", state.conv1, boot.recentConversations, "Conversation 1")}
      ${renderConvSelect("f-c2", state.conv2, boot.recentConversations, "Conversation 2")}
    </div>
    <details><summary>Optional path or directory comparison</summary>
      <div class="stack" style="margin-top:6px">
        <div class="grid-2">
          <label>Output Directory 1<input id="f-d1" type="text" value="${escAttr(state.dir1)}" /></label>
          <label>Output Directory 2<input id="f-d2" type="text" value="${escAttr(state.dir2)}" /></label>
        </div>
        <label>Baseline Path (for single file or directory tree)<input id="f-base" type="text" value="${escAttr(state.baselinePath)}" /></label>
        <div class="grid-2">
          <label>Path 1<input id="f-p1" type="text" value="${escAttr(state.path1)}" /></label>
          <label>Path 2<input id="f-p2" type="text" value="${escAttr(state.path2)}" /></label>
        </div>
      </div>
    </details>`;
  }

  const adv = `<details><summary>Advanced (Judge: ${escAttr(state.judgeModel)})</summary>
    <div class="grid-2" style="margin-top:6px">
      <label>Judge Model<select id="f-judge">${judgeOpts}</select></label>
      <label>Timeout (seconds, 0 = unlimited)<input id="f-timeout" type="number" min="0" value="${state.timeout}" /></label>
    </div>
    <div class="row" style="margin-top:6px">
      <label style="flex-direction:row;align-items:center;gap:6px"><input id="f-archive" type="checkbox" style="width:auto"${state.archive ? " checked" : ""} /> Auto-archive worker runs</label>
    </div>
  </details>`;

  const warn = !boot.lsConnected
    ? canMessage
      ? `<div class="alert warn">Local Antigravity server env is unavailable in this MCP process. Clicking Send via Chat will send the duel command to the chat.</div>`
      : `<div class="alert info">Global View cannot send chat messages directly. Fill out the form and click <strong>Copy Command</strong> to generate a ready-to-paste <code>/model_duel</code> command.</div>`
    : "";
  const errBox = formError ? `<div class="alert error">${escAttr(formError)}</div>` : "";
  const actions = !boot.lsConnected && !canMessage
    ? `<button type="button" id="btn-copy" class="primary">Copy Command</button>`
    : !boot.lsConnected && canMessage
      ? `<button type="button" id="btn-copy">Copy Command</button><button type="button" id="btn-start" class="primary">Send via Chat</button>`
      : `<button type="button" id="btn-start" class="primary">Start Model Duel</button>`;
  const copiedBox = copiedCmd
    ? `<div class="stack" style="gap:4px">
        <div class="muted">${escAttr(copiedCmd.note)}</div>
        <textarea id="copied-cmd-box" class="mono" readonly rows="3">${escAttr(copiedCmd.cmd)}</textarea>
      </div>`
    : "";

  return `<section class="card stack">
    <div class="tabs">
      <button type="button" class="tab-btn ${state.mode === "live_copy" ? "active" : ""}" data-mode="live_copy">Live vs. Copy Path</button>
      <button type="button" class="tab-btn ${state.mode === "dispatch" ? "active" : ""}" data-mode="dispatch">Text / No Path</button>
      <button type="button" class="tab-btn ${state.mode === "post_hoc" ? "active" : ""}" data-mode="post_hoc">Post-Hoc Compare</button>
    </div>
    ${warn}${modeFields}${adv}${errBox}
    <div class="row" style="justify-content:flex-end">
      ${actions}
    </div>
    ${copiedBox}
  </section>`;
}
