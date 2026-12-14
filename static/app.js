const SAMPLE = [
  "Analyze competitor pricing and security compliance across top 3 European fintech APIs",
  "Summarise how DORA and GDPR apply to an open banking payments API vendor in the EU",
  "Compare TrueLayer, Tink, and Yapily on public pricing pages and security claims",
];

const goalEl = document.getElementById("goal");
const chips = document.getElementById("chips");
const form = document.getElementById("composer");
const runBtn = document.getElementById("run");
const planCard = document.getElementById("plan-card");
const planRationale = document.getElementById("plan-rationale");
const stepsEl = document.getElementById("steps");
const trace = document.getElementById("trace");
const archive = document.getElementById("archive");
const dossierEl = document.getElementById("dossier");
const dossierEmpty = document.getElementById("dossier-empty");
const stageTitle = document.getElementById("stage-title");
const stageLede = document.getElementById("stage-lede");
const healthLine = document.getElementById("health-line");

let sessionId = null;
let summaryBuf = "";

SAMPLE.forEach((text) => {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.textContent = text.length > 54 ? text.slice(0, 51) + "…" : text;
  btn.addEventListener("click", () => { goalEl.value = text; goalEl.focus(); });
  chips.appendChild(btn);
});

document.getElementById("new-brief").addEventListener("click", () => {
  sessionId = null;
  goalEl.value = "";
  trace.innerHTML = "";
  planCard.hidden = true;
  dossierEl.hidden = true;
  dossierEmpty.hidden = false;
  stageTitle.textContent = "What should the desk look into?";
  stageLede.textContent = "Give a research goal. Meridian will draft a plan, query the library, the ledger, and the open web, then file a cited dossier.";
  loadArchive();
});

async function loadHealth() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    healthLine.textContent = `${data.library} library passages · ${data.embedder} · ${data.index}`;
  } catch {
    healthLine.textContent = "Desk unreachable";
  }
}

async function loadArchive() {
  const res = await fetch("/api/sessions");
  const rows = await res.json();
  archive.innerHTML = "";
  rows.forEach((row) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = row.id === sessionId ? "active" : "";
    btn.innerHTML = `<span>${escapeHtml(row.title)}</span><span class="meta">${row.status} · ${row.created_at.slice(0, 10)}</span>`;
    btn.addEventListener("click", () => openSession(row.id));
    archive.appendChild(btn);
  });
}

async function openSession(id) {
  const res = await fetch(`/api/sessions/${id}`);
  const data = await res.json();
  sessionId = id;
  goalEl.value = data.goal;
  stageTitle.textContent = data.title;
  replay(data.events || []);
  if (data.dossier) renderDossier(data.dossier);
  loadArchive();
}

function replay(events) {
  trace.innerHTML = "";
  planCard.hidden = true;
  events.forEach(handleEvent);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const goal = goalEl.value.trim();
  if (goal.length < 12) return;
  runBtn.disabled = true;
  trace.innerHTML = "";
  planCard.hidden = true;
  dossierEl.hidden = true;
  dossierEmpty.hidden = false;
  summaryBuf = "";
  stageTitle.textContent = goal.length > 88 ? goal.slice(0, 85) + "…" : goal;
  stageLede.textContent = "Investigating. Tool traces stream below.";
  try {
    const res = await fetch("/api/investigate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ goal, session_id: sessionId }),
    });
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const block of parts) parseSse(block);
    }
  } finally {
    runBtn.disabled = false;
    loadArchive();
  }
});

function parseSse(block) {
  let eventName = "message";
  const dataLines = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) eventName = line.slice(6).trim();
    if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return;
  let payload = {};
  try { payload = JSON.parse(dataLines.join("\n")); } catch { payload = { text: dataLines.join("\n") }; }
  payload.type = payload.type || eventName;
  handleEvent(payload);
}

function handleEvent(ev) {
  if (ev.session_id) sessionId = ev.session_id;
  if (ev.type === "plan" && ev.plan) renderPlan(ev.plan, ev.text);
  if (ev.type === "thought") addCard("Thought", ev.text);
  if (ev.type === "warning") addCard("Correction", ev.text, "warn");
  if (ev.type === "error") addCard("Refused", ev.text, "err");
  if (ev.type === "tool_start") markStep(ev.step_id, "run");
  if (ev.type === "tool_end") {
    markStep(ev.step_id, ev.result && ev.result.ok ? "ok" : "bad");
    addTool(ev);
  }
  if (ev.type === "token" && ev.text) {
    summaryBuf += ev.text;
    dossierEmpty.hidden = true;
    dossierEl.hidden = false;
    dossierEl.innerHTML = `<p class="kicker">Draft</p><p class="summary">${escapeHtml(summaryBuf)}</p>`;
  }
  if (ev.type === "dossier" && ev.dossier) renderDossier(ev.dossier);
}

function renderPlan(plan, rationale) {
  planCard.hidden = false;
  planRationale.textContent = rationale || plan.rationale || "";
  stepsEl.innerHTML = "";
  (plan.steps || []).forEach((step) => {
    const li = document.createElement("li");
    li.dataset.step = step.id;
    li.innerHTML = `<span class="dot"></span><span>${escapeHtml(step.title)}</span><span class="tool-tag">${escapeHtml(step.tool)}</span>`;
    stepsEl.appendChild(li);
  });
}

function markStep(id, state) {
  const li = stepsEl.querySelector(`[data-step="${CSS.escape(id || "")}"]`);
  if (!li) return;
  const dot = li.querySelector(".dot");
  dot.className = `dot ${state}`;
}

function addCard(who, text, kind) {
  if (!text) return;
  const div = document.createElement("div");
  div.className = `card ${kind || ""}`;
  div.innerHTML = `<p class="who">${who}</p><p>${escapeHtml(text)}</p>`;
  trace.appendChild(div);
}

function addTool(ev) {
  const result = ev.result || {};
  const div = document.createElement("div");
  div.className = "card";
  const bits = (result.snippets || []).slice(0, 3).map((s) => {
    const loc = s.url
      ? `<a href="${escapeAttr(s.url)}" target="_blank" rel="noreferrer">${escapeHtml(s.title)}</a>`
      : escapeHtml(s.title || s.chunk_id || "source");
    return `<div class="snippet">${loc}<br>${escapeHtml((s.text || "").slice(0, 220))}</div>`;
  }).join("");
  div.innerHTML = `<p class="who">${escapeHtml(ev.tool || "tool")}</p><p>${escapeHtml(result.summary || result.error || "")}</p>${bits}`;
  trace.appendChild(div);
}

function renderDossier(d) {
  dossierEmpty.hidden = true;
  dossierEl.hidden = false;
  const findings = (d.findings || []).map((f) => {
    const cites = (f.citation_ids || []).map((id) => {
      const c = (d.citations || []).find((x) => x.id === id);
      if (c && /^https?:/.test(c.locator)) {
        return `<a href="${escapeAttr(c.locator)}" target="_blank" rel="noreferrer">${id}</a>`;
      }
      return `<span title="${escapeAttr(c ? c.locator : "")}">${id}</span>`;
    }).join("");
    return `<p class="finding">${escapeHtml(f.statement)} <span class="cites">${cites}</span></p>`;
  }).join("");
  const cites = (d.citations || []).map((c) => {
    const loc = /^https?:/.test(c.locator)
      ? `<a href="${escapeAttr(c.locator)}" target="_blank" rel="noreferrer">${escapeHtml(c.locator)}</a>`
      : escapeHtml(c.locator);
    return `<li><strong>[${c.id}]</strong> ${escapeHtml(c.title)} · ${loc}<br>${escapeHtml(c.excerpt)}</li>`;
  }).join("");
  const gaps = (d.gaps || []).map((g) => `<li>${escapeHtml(g)}</li>`).join("");
  dossierEl.innerHTML = `
    <h2>${escapeHtml(d.title)}</h2>
    <p class="when">${escapeHtml(d.generated_at || "")} · ${escapeHtml(d.engine || "")}</p>
    <p class="summary">${escapeHtml(d.summary)}</p>
    <h3>Findings</h3>
    ${findings || "<p>No sourced findings.</p>"}
    <h3>Open questions</h3>
    <ul class="gaps">${gaps}</ul>
    <h3>Sources</h3>
    <ol class="cite-list">${cites}</ol>
  `;
}

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function escapeAttr(value) {
  return escapeHtml(value).replaceAll("'", "&#39;");
}

loadHealth();
loadArchive();
