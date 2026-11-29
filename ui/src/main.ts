import { App, applyDocumentTheme, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps";
import { renderForm, type FormState } from "./render_form.js";
import { renderBrowseModal, renderJobsAndResult } from "./render_result.js";
import type { BootstrapData, BrowseResult, DuelJob, DuelMode } from "./types.js";

const app = new App({ name: "Model Duel", version: "1.0.0" }, {});
const root = document.getElementById("app") as HTMLElement;

let boot: BootstrapData = { models: [], defaultJudgeModel: "gemini-4-neon-high", lsConnected: false, recentConversations: [], jobs: [] };
let activeJob: DuelJob | null = null;
let browseState: BrowseResult | null = null;
let artifactView: { title: string; text: string } | null = null;
let formError: string | null = null;
let copiedCmd: { cmd: string; note: string } | null = null;
let pollTimer: number | null = null;

const state: FormState = {
  mode: "live_copy", model1: "", model1Custom: "", model2: "", model2Custom: "",
  targetPath: "", prompt: "", conv1: "", conv2: "", dir1: "", dir2: "",
  baselinePath: "", path1: "", path2: "", judgeModel: "gemini-4-neon-high",
  archive: false, timeout: 600, allowSameModel: false,
};

function resolvedModel(choice: string, custom: string): string {
  return choice === "__custom__" ? custom.trim() : choice.trim();
}

function readInputs(): void {
  const val = (id: string): string => (document.getElementById(id) as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement | null)?.value ?? "";
  if (document.getElementById("f-m1")) {
    state.model1 = val("f-m1"); state.model1Custom = val("f-m1-custom") || state.model1Custom;
    state.model2 = val("f-m2"); state.model2Custom = val("f-m2-custom") || state.model2Custom;
    state.prompt = val("f-prompt");
    if (document.getElementById("f-target")) state.targetPath = val("f-target");
  } else {
    state.conv1 = val("f-c1"); state.conv2 = val("f-c2");
    state.dir1 = val("f-d1"); state.dir2 = val("f-d2");
    state.baselinePath = val("f-base"); state.path1 = val("f-p1"); state.path2 = val("f-p2");
  }
  if (document.getElementById("f-judge")) state.judgeModel = val("f-judge");
  const rawTimeout = val("f-timeout").trim();
  if (rawTimeout !== "") {
    const tOut = Number(rawTimeout);
    if (Number.isFinite(tOut) && tOut >= 0) state.timeout = Math.floor(tOut);
  }
  const arch = document.getElementById("f-archive") as HTMLInputElement | null;
  if (arch) state.archive = arch.checked;
}

function validateForm(m1: string, m2: string): string | null {
  if (state.mode !== "post_hoc") {
    if (!m1 || !m2) return "Please select both comparison models (no defaults are used).";
    if (m1 === m2) return "Both models must be different.";
    if (!state.prompt.trim()) return "Please enter a task prompt.";
    if (state.mode === "live_copy" && !state.targetPath.trim()) return "Please specify a target file or directory path.";
  } else if (!state.conv1 || !state.conv2 || state.conv1 === state.conv2) {
    return "Please select two distinct conversations.";
  }
  return null;
}

function buildChatCommand(s: FormState, m1: string, m2: string): string {
  const opts: string[] = [];
  if (s.dir1.trim()) opts.push(`--dir1 "${s.dir1.trim()}"`);
  if (s.dir2.trim()) opts.push(`--dir2 "${s.dir2.trim()}"`);
  if (s.mode === "post_hoc") {
    if (s.baselinePath.trim()) opts.push(`--baseline-path "${s.baselinePath.trim()}"`);
    if (s.path1.trim()) opts.push(`--path1 "${s.path1.trim()}"`);
    if (s.path2.trim()) opts.push(`--path2 "${s.path2.trim()}"`);
  }
  if (s.timeout !== 600) opts.push(`--timeout ${s.timeout}`);
  if (s.archive) opts.push("--archive");
  const optStr = opts.length ? ` (${opts.join(" ")})` : "";
  if (s.mode === "live_copy") {
    return `/model_duel Run with ${m1} (live) vs ${m2} (copy) on path "${s.targetPath.trim()}" using judge ${s.judgeModel}${optStr}: ${s.prompt.trim()}`;
  }
  if (s.mode === "dispatch") {
    return `/model_duel Run with ${m1} vs ${m2} using judge ${s.judgeModel}${optStr}: ${s.prompt.trim()}`;
  }
  return `/model_duel Compare ${s.conv1} and ${s.conv2} using judge ${s.judgeModel}${optStr}`;
}

async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch { /* fall back to execCommand */ }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch {
    ok = false;
  } finally {
    document.body.removeChild(ta);
  }
  return ok;
}

async function handleCopyCommand(): Promise<void> {
  readInputs();
  formError = null;
  const m1 = resolvedModel(state.model1, state.model1Custom);
  const m2 = resolvedModel(state.model2, state.model2Custom);
  const err = validateForm(m1, m2);
  if (err) { formError = err; copiedCmd = null; render(); return; }
  const cmd = buildChatCommand(state, m1, m2);
  const copied = await copyText(cmd);
  copiedCmd = {
    cmd,
    note: copied ? "Copied to clipboard!" : "Clipboard blocked — copy the command below:",
  };
  render();
}

function syncPolling(): void {
  const running = activeJob && (activeJob.status === "running" || activeJob.status === "judging");
  if (running && pollTimer === null) {
    pollTimer = window.setInterval(async () => {
      if (!activeJob) return;
      try {
        const res = await app.callServerTool({ name: "duel_job_status", arguments: { jobId: activeJob.job_id } });
        const job = (res.structuredContent as { job?: DuelJob } | undefined)?.job;
        if (job) {
          activeJob = job;
          const idx = boot.jobs.findIndex((j) => j.job_id === job.job_id);
          if (idx >= 0) boot.jobs[idx] = job;
          if (job.status === "done" || job.status === "error") syncPolling();
          render();
        }
      } catch { /* ignore transient poll errors */ }
    }, 2500);
  } else if (!running && pollTimer !== null) {
    window.clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function handleStart(): Promise<void> {
  readInputs();
  formError = null;
  const m1 = resolvedModel(state.model1, state.model1Custom);
  const m2 = resolvedModel(state.model2, state.model2Custom);
  const err = validateForm(m1, m2);
  if (err) { formError = err; render(); return; }

  const canMsg = Boolean(app.getHostCapabilities()?.message);
  if (!boot.lsConnected && canMsg) {
    const cmd = buildChatCommand(state, m1, m2);
    await app.sendMessage({ role: "user", content: [{ type: "text", text: cmd }] });
    return;
  }

  const args: Record<string, unknown> = {
    mode: state.mode, model1: m1, model2: m2, liveModel: state.mode === "live_copy" ? m1 : undefined,
    targetPath: state.targetPath, prompt: state.prompt, conv1: state.conv1, conv2: state.conv2,
    dir1: state.dir1 || undefined, dir2: state.dir2 || undefined,
    baselinePath: state.baselinePath || undefined, path1: state.path1 || undefined, path2: state.path2 || undefined,
    judgeModel: state.judgeModel, archive: state.archive, timeout: state.timeout,
  };
  const res = await app.callServerTool({ name: "duel_start", arguments: args });
  const sc = res.structuredContent as { job?: DuelJob; error?: string } | undefined;
  if (res.isError || !sc?.job) { formError = sc?.error ?? "Failed to start job."; render(); return; }
  activeJob = sc.job;
  boot.jobs = [sc.job, ...boot.jobs];
  artifactView = null;
  syncPolling();
  render();
}

function wireEvents(): void {
  root.querySelectorAll<HTMLButtonElement>("[data-mode]").forEach((b) => {
    b.onclick = () => { readInputs(); state.mode = b.dataset.mode as DuelMode; formError = null; render(); };
  });
  const m1 = document.getElementById("f-m1") as HTMLSelectElement | null;
  const m2 = document.getElementById("f-m2") as HTMLSelectElement | null;
  if (m1) m1.onchange = () => { readInputs(); render(); };
  if (m2) m2.onchange = () => { readInputs(); render(); };

  const startBtn = document.getElementById("btn-start");
  if (startBtn) startBtn.onclick = () => { void handleStart(); };
  const copyBtn = document.getElementById("btn-copy");
  if (copyBtn) copyBtn.onclick = () => { void handleCopyCommand(); };
  const copiedBox = document.getElementById("copied-cmd-box") as HTMLTextAreaElement | null;
  if (copiedBox) copiedBox.onclick = () => { copiedBox.select(); };

  const browseBtn = document.getElementById("btn-browse");
  if (browseBtn) browseBtn.onclick = async () => {
    readInputs();
    const res = await app.callServerTool({ name: "duel_browse_path", arguments: { path: state.targetPath || undefined } });
    browseState = res.structuredContent as unknown as BrowseResult;
    render();
  };
  const closeBrowse = document.getElementById("btn-browse-close");
  if (closeBrowse) closeBrowse.onclick = () => { browseState = null; render(); };
  const pickDir = document.getElementById("btn-pick-dir");
  if (pickDir) pickDir.onclick = () => { if (browseState) { state.targetPath = browseState.current; browseState = null; render(); } };
  root.querySelectorAll<HTMLButtonElement>("[data-browse]").forEach((b) => {
    b.onclick = async () => {
      const res = await app.callServerTool({ name: "duel_browse_path", arguments: { path: b.dataset.browse ?? "" } });
      browseState = res.structuredContent as unknown as BrowseResult;
      render();
    };
  });
  root.querySelectorAll<HTMLButtonElement>("[data-pick]").forEach((b) => {
    b.onclick = () => { state.targetPath = b.dataset.pick ?? ""; browseState = null; render(); };
  });

  const jobSel = document.getElementById("sel-job") as HTMLSelectElement | null;
  if (jobSel) jobSel.onchange = () => {
    activeJob = boot.jobs.find((j) => j.job_id === jobSel.value) ?? null;
    artifactView = null;
    syncPolling();
    render();
  };
  root.querySelectorAll<HTMLButtonElement>("[data-art]").forEach((b) => {
    b.onclick = async () => {
      if (!activeJob) return;
      const kind = b.dataset.art as "blind_packet" | "blind_verdict";
      const res = await app.callServerTool({ name: "duel_read_artifact", arguments: { jobId: activeJob.job_id, kind } });
      const text = (res.structuredContent as { text?: string } | undefined)?.text ?? "";
      artifactView = { title: kind === "blind_packet" ? "Blind Packet" : "Stage 1 Blind Verdict", text };
      render();
    };
  });
  const closeArt = document.getElementById("btn-close-art");
  if (closeArt) closeArt.onclick = () => { artifactView = null; render(); };
}

function render(): void {
  const canMsg = Boolean(app.getHostCapabilities()?.message);
  root.innerHTML = `<div class="stack">
    <div class="card">
      <div class="header">
        <h1 class="title">Model Duel</h1>
        <div class="steps-bar">
          <span class="step-pill">1. Isolated Run</span><span>→</span>
          <span class="step-pill">2. Blind Judge</span><span>→</span>
          <span class="step-pill">3. Verdict & Cost Check</span>
        </div>
      </div>
      <details style="margin-top:6px"><summary>How does Model Duel work?</summary>
        <p class="muted" style="margin:6px 0 0">
          Both models run strictly isolated without seeing each other. In <strong>Live vs. Copy</strong> mode,
          the stronger model edits the real path while the weaker model edits a snapshot copy. Outputs and baseline
          diffs are randomized and anonymized (Candidate A/B) for a blind judge before revealing models, tokens, and
          whether the stronger model was worth it.
        </p>
      </details>
    </div>
    ${renderForm(boot, state, formError, canMsg, copiedCmd)}
    ${renderJobsAndResult(boot.jobs, activeJob, artifactView)}
  </div>${renderBrowseModal(browseState)}`;
  wireEvents();
}

function applyBootstrap(data: BootstrapData): void {
  boot = data;
  state.judgeModel = data.defaultJudgeModel || state.judgeModel;
  if (data.initial?.mode) state.mode = data.initial.mode;
  if (data.initial?.targetPath) state.targetPath = data.initial.targetPath;
  if (data.initial?.prompt) state.prompt = data.initial.prompt;
  if (!activeJob && data.jobs.length) activeJob = data.jobs[0];
  syncPolling();
  render();
}

app.ontoolinput = () => { render(); };
app.ontoolresult = (result) => {
  const sc = result.structuredContent as unknown as BootstrapData | undefined;
  if (sc && Array.isArray(sc.models)) applyBootstrap(sc);
};
app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function init(): Promise<void> {
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  const initRes = await app.callServerTool({ name: "duel_bootstrap", arguments: {} });
  const sc = initRes.structuredContent as unknown as BootstrapData | undefined;
  if (sc && Array.isArray(sc.models)) applyBootstrap(sc);
  render();
}

void init();
