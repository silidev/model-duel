function esc(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function inlineMd(line: string): string {
  let out = esc(line);
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  return out;
}

export function renderMarkdown(md: string): string {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const out: string[] = [];
  let inCode = false;
  let inList = false;

  const closeList = (): void => {
    if (inList) {
      out.push("</ul>");
      inList = false;
    }
  };

  for (const raw of lines) {
    if (raw.trim().startsWith("```")) {
      closeList();
      if (!inCode) {
        inCode = true;
        out.push("<pre><code>");
      } else {
        inCode = false;
        out.push("</code></pre>");
      }
      continue;
    }
    if (inCode) {
      out.push(esc(raw) + "\n");
      continue;
    }
    const trim = raw.trim();
    if (!trim) {
      closeList();
      continue;
    }
    if (trim.startsWith("### ")) {
      closeList();
      out.push(`<h4>${inlineMd(trim.slice(4))}</h4>`);
    } else if (trim.startsWith("## ")) {
      closeList();
      out.push(`<h3>${inlineMd(trim.slice(3))}</h3>`);
    } else if (trim.startsWith("# ")) {
      closeList();
      out.push(`<h2>${inlineMd(trim.slice(2))}</h2>`);
    } else if (trim.startsWith("- ") || trim.startsWith("* ")) {
      if (!inList) {
        inList = true;
        out.push("<ul>");
      }
      out.push(`<li>${inlineMd(trim.slice(2))}</li>`);
    } else {
      closeList();
      out.push(`<p>${inlineMd(trim)}</p>`);
    }
  }
  closeList();
  if (inCode) out.push("</code></pre>");
  return `<div class="md">${out.join("")}</div>`;
}
