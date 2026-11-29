import { renderMarkdown } from "./markdown.js";
import type { BrowseResult, DuelJob, RevealSlot } from "./types.js";

function esc(text: string): string {
  return text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

function slotRow(label: string, slot: RevealSlot): string {
  const s = slot.stats;
  return `<tr>
    <td><strong>${esc(label)}: ${esc(slot.primary_model)}</strong><div class="muted mono">${esc(slot.conversation_id)}</div></td>
    <td>${s.input_tokens.toLocaleString()} / ${s.cache_read_tokens.toLocaleString()} / ${s.output_tokens.toLocaleString()}</td>
    <td>${s.duration_seconds.toFixed(1)}s</td>
    <td>${s.planner_turns} / ${s.tool_calls} (${s.tool_errors} err)</td>
  </tr>`;
}

export function renderJobsAndResult(
  jobs: DuelJob[],
  activeJob: DuelJob | null,
  artifactView: { title: string; text: string } | null,
): string {
  if (!jobs.length && !activeJob) return "";
  const jobOpts = jobs.map((j) => {
    const sel = activeJob?.job_id === j.job_id ? " selected" : "";
    return `<option value="${esc(j.job_id)}"${sel}>${esc(j.job_id)} · ${esc(j.mode)} · ${esc(j.status)} (${esc(j.models.join(" vs "))})</option>`;
  }).join("");

  let body = "";
  if (activeJob) {
    const violations = activeJob.copy_isolation_violations ?? activeJob.reveal_data?.copy_isolation_violations ?? [];
    const violHtml = violations.length
      ? `<div class="alert error"><strong>Isolation Violation Detected:</strong><ul>${violations.map((v) => `<li>${esc(v)}</li>`).join("")}</ul></div>`
      : "";
    const errHtml = activeJob.error ? `<div class="alert error">${esc(activeJob.error)}</div>` : "";
    const reportHtml = activeJob.report ? renderMarkdown(activeJob.report) : "";
    const rev = activeJob.reveal_data;
    const metricsHtml = rev
      ? `<table><thead><tr><th>Candidate / Model</th><th>Tokens (In / Cache / Out)</th><th>Time</th><th>Turns / Tools</th></tr></thead>
         <tbody>${slotRow("A", rev.A)}${slotRow("B", rev.B)}</tbody></table>`
      : "";
    const artBtns = activeJob.blind_packet
      ? `<div class="row" style="margin-top:6px">
          <button type="button" data-art="blind_packet">View Blind Packet</button>
          ${activeJob.blind_verdict ? `<button type="button" data-art="blind_verdict">View Stage 1 Verdict</button>` : ""}
        </div>`
      : "";
    const artBox = artifactView
      ? `<div class="card" style="margin-top:6px"><div class="header"><strong>${esc(artifactView.title)}</strong><button type="button" id="btn-close-art">Close</button></div>${renderMarkdown(artifactView.text)}</div>`
      : "";

    body = `<div class="header" style="margin-top:6px">
        <span class="badge ${esc(activeJob.status)}">${esc(activeJob.status.toUpperCase())}</span>
        <span class="muted">${esc(activeJob.stage_detail)} · Judge: ${esc(activeJob.judge_model)}</span>
      </div>
      ${violHtml}${errHtml}${metricsHtml}${reportHtml}${artBtns}${artBox}`;
  }

  return `<section class="card stack">
    <div class="header">
      <strong>Results & History</strong>
      <select id="sel-job" style="width:auto;max-width:360px">${jobOpts}</select>
    </div>
    ${body}
  </section>`;
}

export function renderBrowseModal(browse: BrowseResult | null): string {
  if (!browse) return "";
  const upBtn = browse.parent !== null
    ? `<button type="button" class="entry-btn" data-browse="${esc(browse.parent)}"><span>.. (Parent)</span><span class="muted">DIR</span></button>`
    : "";
  const items = browse.entries.map((e) => {
    const action = e.kind === "dir" ? `data-browse="${esc(e.path)}"` : `data-pick="${esc(e.path)}"`;
    return `<button type="button" class="entry-btn" ${action}><span>${esc(e.name)}</span><span class="muted">${e.kind.toUpperCase()}</span></button>`;
  }).join("");

  return `<div class="modal-backdrop">
    <div class="modal">
      <div class="header">
        <strong>Select File or Directory Tree</strong>
        <button type="button" id="btn-browse-close">Cancel</button>
      </div>
      <div class="mono muted">${esc(browse.current || "Drives")}</div>
      <div class="modal-list">${upBtn}${items}</div>
      <div class="row" style="justify-content:flex-end">
        ${browse.current ? `<button type="button" id="btn-pick-dir" class="primary">Use Current Directory</button>` : ""}
      </div>
    </div>
  </div>`;
}
