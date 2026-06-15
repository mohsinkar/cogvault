// cogvault dashboard — vanilla JS, polls every 3s.

const REFRESH_MS = 3000;
const START_TS = Date.now();

const $ = (id) => document.getElementById(id);

// ---- shared state ---------------------------------------------------------

const state = {
  selectedVault: null,
  activeTab: "entities",  // entities | graph | query
  // entities tab
  entKind: "",
  entSearch: "",
  entLimit: 50,
  entOffset: 0,
  entTotal: 0,
  // graph tab
  graphLayout: "cose",
  graphCap: 200,
  graphDisabledKinds: new Set(),
  graphLoaded: false,
  cy: null,
  // query tab
  queryLast: null,
};

// Fixed palette for entity kinds in graph viz + chips.
const KIND_COLORS = {
  person:     "#62fa8c",
  org:        "#ffaa00",
  project:    "#a78bfa",
  system:     "#22d3ee",
  technology: "#f87171",
  date:       "#94a3b8",
  concept:    "#fbbf24",
  location:   "#10b981",
  document:   "#6366f1",
  event:      "#ec4899",
  product:    "#fb923c",
};

function kindColor(kind) {
  return KIND_COLORS[(kind || "").toLowerCase()] || "#9aa3b4";
}

function debounce(fn, ms) {
  let h = null;
  return function(...args) {
    if (h !== null) clearTimeout(h);
    h = setTimeout(() => { h = null; fn.apply(this, args); }, ms);
  };
}

function fmt(n) {
  if (n === null || n === undefined) return "--";
  if (typeof n !== "number") return String(n);
  return n.toLocaleString();
}

function escapeHTML(s) {
  if (s === null || s === undefined) return "";
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function relTime(iso) {
  if (!iso) return "never";
  const then = Date.parse(iso);
  if (isNaN(then)) return iso;
  const sec = Math.max(0, Math.floor((Date.now() - then) / 1000));
  if (sec < 5)    return "just now";
  if (sec < 60)   return `${sec}s ago`;
  const min = Math.floor(sec / 60);
  if (min < 60)   return `${min}m ago`;
  const hr = Math.floor(min / 60);
  if (hr < 24)    return `${hr}h ago`;
  const d = Math.floor(hr / 24);
  return `${d}d ago`;
}

function uptimeText() {
  const sec = Math.floor((Date.now() - START_TS) / 1000);
  if (sec < 60) return `uptime ${sec}s`;
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  if (m < 60) return `uptime ${m}m${s.toString().padStart(2,"0")}s`;
  const h = Math.floor(m / 60);
  return `uptime ${h}h${(m % 60).toString().padStart(2,"0")}m`;
}

async function fetchJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url} -> ${r.status}`);
  return r.json();
}

// ---- render ----------------------------------------------------------------

function renderVersion(v) {
  $("version-badge").textContent = `v${v.version} · schema v${v.schema}`;
  $("footer-version").textContent = `cogvault v${v.version} · ${v.brain_home}`;
}

function renderVaults(vaults) {
  $("vaults-count").textContent = `${vaults.length} vault${vaults.length === 1 ? "" : "s"}`;
  const grid = $("vault-grid");
  if (!vaults.length) {
    grid.innerHTML = `<div class="empty">no vaults yet — run \`cogvault vault create &lt;name&gt;\`</div>`;
    return;
  }
  grid.innerHTML = vaults.map(v => `
    <div class="vault-card ${state.selectedVault === v.name ? "active" : ""}" data-vault="${escapeHTML(v.name)}">
      <div class="vault-card-head">
        <div class="vault-name">${escapeHTML(v.name)}</div>
        <div class="archetype-badge">${escapeHTML(v.archetype || "general")}</div>
      </div>
      <div class="counter-grid">
        <div class="counter"><span class="label">chunks</span><span class="value">${fmt(v.chunk_count)}</span></div>
        <div class="counter"><span class="label">entities</span><span class="value">${fmt(v.entity_count)}</span></div>
        <div class="counter"><span class="label">edges</span><span class="value">${fmt(v.edge_count)}</span></div>
        <div class="counter muted"><span class="label">sources</span><span class="value">${fmt(v.source_count)}</span></div>
      </div>
      <div class="vault-foot">
        <span>last ingest ${relTime(v.last_ingest_at)}</span>
        <span>g: ${fmt(v.graph_node_count)} / ${fmt(v.graph_edge_count)}</span>
      </div>
    </div>
  `).join("");
  // Wire click handlers.
  for (const card of grid.querySelectorAll(".vault-card")) {
    card.addEventListener("click", () => selectVault(card.dataset.vault));
  }
}

function progressFromEvent(ev) {
  if (!ev) return null;
  // Common patterns observed in cogvault progress.jsonl emitters.
  const done = ev.done ?? ev.processed ?? ev.completed ?? ev.i ?? null;
  const total = ev.total ?? ev.n ?? ev.count ?? null;
  if (done !== null && total && Number(total) > 0) {
    const pct = Math.min(100, Math.max(0, (Number(done) / Number(total)) * 100));
    return { pct, label: `${fmt(Number(done))} / ${fmt(Number(total))}` };
  }
  if (ev.pct !== undefined) {
    return { pct: Number(ev.pct), label: `${Number(ev.pct).toFixed(0)}%` };
  }
  return null;
}

function summarizeEvent(ev) {
  if (!ev) return "(no events)";
  // Strip the timestamp from compact display.
  const { t, ...rest } = ev;
  const stage = rest.stage || rest.phase || rest.step || rest.event || rest.msg || "";
  const extras = [];
  for (const k of ["done", "total", "ok", "error", "vault", "source", "chunk"]) {
    if (rest[k] !== undefined) extras.push(`${k}=${rest[k]}`);
  }
  const tail = extras.length ? ` (${extras.join(", ")})` : "";
  if (stage) return `${stage}${tail}`;
  // Fallback: stringified, truncated.
  const s = JSON.stringify(rest);
  return s.length > 120 ? s.slice(0, 117) + "..." : s;
}

function renderJobs(jobs) {
  $("jobs-count").textContent = `${jobs.length} job${jobs.length === 1 ? "" : "s"}`;
  const tbody = $("jobs-tbody");
  if (!jobs.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty">no jobs found</td></tr>`;
    return;
  }
  // Sort: running first, then by updated_at desc (server already sorts but make it stable).
  const order = { running: 0, queued: 1, failed: 2, cancelled: 3, done: 4 };
  jobs.sort((a, b) => {
    const oa = order[a.state] ?? 9;
    const ob = order[b.state] ?? 9;
    if (oa !== ob) return oa - ob;
    return (b.updated_at || "").localeCompare(a.updated_at || "");
  });

  tbody.innerHTML = jobs.map(j => {
    const state = j.state || "?";
    const ev = j.last_progress_event;
    const prog = progressFromEvent(ev);
    let progressCell = `<span class="job-last-event">--</span>`;
    if (state === "running" && prog) {
      progressCell = `
        <div class="progress-bar"><div class="progress-bar-fill" style="width:${prog.pct.toFixed(1)}%"></div></div>
        <span class="progress-bar-text">${escapeHTML(prog.label)}</span>
      `;
    } else if (state === "running") {
      progressCell = `<span class="job-last-event">running...</span>`;
    } else if (state === "done") {
      progressCell = `<span class="job-last-event" style="color:var(--accent)">complete</span>`;
    } else if (state === "failed") {
      progressCell = `<span class="job-last-event" style="color:var(--fail)">failed</span>`;
    } else if (state === "cancelled") {
      progressCell = `<span class="job-last-event">cancelled</span>`;
    }
    return `
      <tr>
        <td><span class="job-state ${escapeHTML(state)}">${escapeHTML(state)}</span></td>
        <td>${escapeHTML(j.kind || "?")}</td>
        <td><span class="job-id">${escapeHTML(j.id || "?")}</span></td>
        <td>${progressCell}</td>
        <td>${escapeHTML(relTime(j.updated_at))}</td>
        <td><span class="job-last-event">${escapeHTML(summarizeEvent(ev))}</span></td>
      </tr>
    `;
  }).join("");
}

function renderDoctor(checks) {
  $("doctor-count").textContent = `${checks.length} check${checks.length === 1 ? "" : "s"}`;
  const counts = { ok: 0, warn: 0, fail: 0 };
  for (const c of checks) {
    if (counts[c.status] !== undefined) counts[c.status]++;
  }
  const pill = $("doctor-pill");
  pill.textContent = `${counts.ok} OK · ${counts.warn} WARN · ${counts.fail} FAIL`;
  pill.className = "doctor-pill " + (counts.fail ? "fail" : counts.warn ? "warn" : "ok");

  const grid = $("doctor-grid");
  if (!checks.length) {
    grid.innerHTML = `<div class="empty">no doctor checks registered</div>`;
    return;
  }
  grid.innerHTML = checks.map(c => `
    <div class="doctor-cell ${escapeHTML(c.status)}">
      <div class="doctor-name">
        <span>${escapeHTML(c.name)}</span>
        <span class="doctor-status-tag ${escapeHTML(c.status)}">${escapeHTML(c.status)}</span>
      </div>
      <div class="doctor-detail">${escapeHTML(c.detail || "")}</div>
      ${c.fix_hint ? `<div class="doctor-hint">hint: ${escapeHTML(c.fix_hint)}</div>` : ""}
    </div>
  `).join("");
}

// ---- vault drawer ---------------------------------------------------------

function selectVault(name) {
  state.selectedVault = name;
  state.entOffset = 0;
  state.entKind = "";
  state.entSearch = "";
  state.graphLoaded = false;
  state.graphDisabledKinds = new Set();
  $("ent-kind").value = "";
  $("ent-search").value = "";
  $("drawer-name").textContent = name;
  $("vault-drawer").classList.remove("hidden");
  // Re-render vault cards to mark active.
  for (const card of document.querySelectorAll(".vault-card")) {
    card.classList.toggle("active", card.dataset.vault === name);
  }
  // Force activeTab content load.
  showTab(state.activeTab);
}

function closeDrawer() {
  state.selectedVault = null;
  $("vault-drawer").classList.add("hidden");
  for (const card of document.querySelectorAll(".vault-card")) {
    card.classList.remove("active");
  }
  closeSidePanel();
}

function showTab(tab) {
  state.activeTab = tab;
  for (const t of document.querySelectorAll(".drawer-tabs .tab")) {
    t.classList.toggle("active", t.dataset.tab === tab);
  }
  for (const p of document.querySelectorAll(".tab-pane")) {
    p.classList.toggle("active", p.id === `pane-${tab}`);
  }
  if (!state.selectedVault) return;
  if (tab === "entities") loadEntities();
  else if (tab === "graph") loadGraph();
  // query tab stays interactive; doesn't auto-fetch.
}

// ---- entities tab ---------------------------------------------------------

async function loadEntities() {
  if (!state.selectedVault) return;
  const tbody = $("ent-tbody");
  tbody.innerHTML = `<tr><td colspan="5" class="empty">loading...</td></tr>`;
  const params = new URLSearchParams({
    limit: String(state.entLimit),
    offset: String(state.entOffset),
  });
  if (state.entKind) params.set("kind", state.entKind);
  if (state.entSearch) params.set("search", state.entSearch);
  let out;
  try {
    out = await fetchJSON(`/api/vaults/${encodeURIComponent(state.selectedVault)}/entities?${params}`);
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty">load failed: ${escapeHTML(err.message || String(err))}</td></tr>`;
    return;
  }
  state.entTotal = out.total || 0;
  // Populate kind dropdown (preserve current).
  const kindSel = $("ent-kind");
  const currentVal = kindSel.value;
  const kinds = out.kinds || [];
  const opts = ['<option value="">all kinds</option>'];
  for (const k of kinds) {
    opts.push(`<option value="${escapeHTML(k.kind)}">${escapeHTML(k.kind)} (${fmt(k.count)})</option>`);
  }
  kindSel.innerHTML = opts.join("");
  kindSel.value = currentVal;

  // Meta + pager.
  const pageNum = Math.floor(state.entOffset / state.entLimit) + 1;
  const pageMax = Math.max(1, Math.ceil(state.entTotal / state.entLimit));
  $("ent-meta").textContent = `${fmt(state.entTotal)} entit${state.entTotal === 1 ? "y" : "ies"}`;
  $("ent-page").textContent = `page ${pageNum} of ${pageMax}`;
  $("ent-prev").disabled = state.entOffset <= 0;
  $("ent-next").disabled = state.entOffset + state.entLimit >= state.entTotal;

  const rows = out.entities || [];
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty">no entities match</td></tr>`;
    return;
  }
  tbody.innerHTML = rows.map(e => {
    const aliases = (e.aliases || []).slice(0, 2).map(escapeHTML).join(", ");
    const more = (e.aliases || []).length > 2 ? ` <span class="entity-aliases">+${(e.aliases.length - 2)} more</span>` : "";
    return `
      <tr data-eid="${e.id}">
        <td class="entity-id">${e.id}</td>
        <td><span class="entity-kind" style="color:${kindColor(e.kind)};border-color:${kindColor(e.kind)}66">${escapeHTML(e.kind || "?")}</span></td>
        <td class="entity-canonical">${escapeHTML(e.canonical)}</td>
        <td class="entity-aliases">${aliases || "<span class=\"entity-aliases\">--</span>"}${more}</td>
        <td class="entity-degree">${fmt(e.degree)}</td>
      </tr>
    `;
  }).join("");
  for (const tr of tbody.querySelectorAll("tr[data-eid]")) {
    tr.addEventListener("click", () => openEntityEvidence(parseInt(tr.dataset.eid, 10)));
  }
}

// ---- side panel (entity evidence) -----------------------------------------

async function openEntityEvidence(entityId) {
  if (!state.selectedVault) return;
  const sp = $("side-panel");
  sp.classList.remove("hidden");
  $("sp-canonical").textContent = "loading...";
  $("sp-kind").textContent = "";
  $("sp-aliases").textContent = "";
  $("sp-edges").innerHTML = "";
  $("sp-chunks").innerHTML = "";
  $("sp-edges-count").textContent = "0";
  $("sp-chunks-count").textContent = "0";
  let out;
  try {
    out = await fetchJSON(`/api/vaults/${encodeURIComponent(state.selectedVault)}/entities/${entityId}`);
  } catch (err) {
    $("sp-canonical").textContent = `load failed: ${err.message || err}`;
    return;
  }
  if (!out.entity) {
    $("sp-canonical").textContent = "(entity not found)";
    return;
  }
  $("sp-canonical").textContent = out.entity.canonical;
  $("sp-kind").textContent = out.entity.kind || "?";
  $("sp-kind").style.color = kindColor(out.entity.kind);
  $("sp-aliases").textContent = (out.entity.aliases || []).join(", ") || "--";
  const edges = out.edges || [];
  $("sp-edges-count").textContent = String(edges.length);
  $("sp-edges").innerHTML = edges.map(e => {
    const arrowL = e.src_entity_id === out.entity.id ? "" : "←";
    const arrowR = e.dst_entity_id === out.entity.id ? "" : "→";
    const otherCanon = e.src_entity_id === out.entity.id ? e.dst_canonical : e.src_canonical;
    const otherKind = e.src_entity_id === out.entity.id ? e.dst_kind : e.src_kind;
    return `
      <div class="edge-row">
        <span class="edge-arrow">${arrowL}</span>
        <span class="edge-kind">${escapeHTML(e.kind)}</span>
        <span class="edge-arrow">${arrowR}</span>
        <span class="entity-kind" style="color:${kindColor(otherKind)};border-color:${kindColor(otherKind)}66">${escapeHTML(otherKind || "?")}</span>
        <span class="entity-canonical">${escapeHTML(otherCanon || "?")}</span>
      </div>
    `;
  }).join("") || `<div class="empty">no edges</div>`;
  const chunks = out.chunks || [];
  $("sp-chunks-count").textContent = String(chunks.length);
  $("sp-chunks").innerHTML = chunks.map(c => `
    <div class="chunk-block">
      <div class="chunk-source">${escapeHTML(c.source_path || "(unknown source)")}${c.line_start ? ` :${c.line_start}-${c.line_end || c.line_start}` : ""}</div>
      <div class="chunk-text">${escapeHTML(c.text || "")}</div>
    </div>
  `).join("") || `<div class="empty">no chunks reference this entity</div>`;
}

function closeSidePanel() {
  $("side-panel").classList.add("hidden");
}

// ---- query tab ------------------------------------------------------------

async function runQuery() {
  if (!state.selectedVault) return;
  const q = ($("q-input").value || "").trim();
  const mode = $("q-mode").value || "hybrid";
  const k = parseInt($("q-k").value, 10) || 10;
  if (!q) {
    $("q-meta").innerHTML = `<span class="warn">enter a question first</span>`;
    return;
  }
  $("q-meta").textContent = "running...";
  $("q-results").innerHTML = `<div class="empty">running...</div>`;
  const params = new URLSearchParams({ q, mode, k: String(k) });
  let out;
  try {
    out = await fetchJSON(`/api/vaults/${encodeURIComponent(state.selectedVault)}/query?${params}`);
  } catch (err) {
    $("q-meta").innerHTML = `<span class="fail">query failed: ${escapeHTML(err.message || String(err))}</span>`;
    $("q-results").innerHTML = "";
    return;
  }
  state.queryLast = out;
  const bits = [];
  bits.push(`<span class="ok">mode: ${escapeHTML(out.mode)}</span>`);
  if (out.requested_mode && out.requested_mode !== out.mode) {
    bits.push(`<span class="warn">requested: ${escapeHTML(out.requested_mode)}</span>`);
  }
  bits.push(`<span>${out.results ? out.results.length : 0} results</span>`);
  bits.push(`<span>${fmt(out.elapsed_ms || 0)}ms</span>`);
  if (out.fallback) bits.push(`<span class="warn">${escapeHTML(out.fallback)}</span>`);
  if (out.error)    bits.push(`<span class="fail">${escapeHTML(out.error)}</span>`);
  $("q-meta").innerHTML = bits.join(" · ");

  const results = out.results || [];
  if (!results.length) {
    $("q-results").innerHTML = `<div class="empty">no results</div>`;
    return;
  }
  $("q-results").innerHTML = results.map((r, i) => {
    const fullText = r.text || "";
    const preview = fullText.length > 220 ? fullText.slice(0, 217) + "..." : fullText;
    const collapsedAttr = fullText.length > 220 ? "data-collapsed=\"1\"" : "";
    return `
      <div class="result-row" data-idx="${i}">
        <div class="result-head">
          <span class="result-score">score ${(r.score || 0).toFixed(4)}</span>
          <span class="result-source">${escapeHTML(r.source_path || `chunk #${r.chunk_id}`)}</span>
        </div>
        <div class="result-text" ${collapsedAttr}>${escapeHTML(preview)}</div>
        ${fullText.length > 220
          ? `<button class="result-expand" data-full="${escapeHTML(fullText)}">expand</button>`
          : ""}
      </div>
    `;
  }).join("");
  for (const btn of $("q-results").querySelectorAll(".result-expand")) {
    btn.addEventListener("click", () => {
      const row = btn.closest(".result-row");
      const textEl = row.querySelector(".result-text");
      if (btn.textContent === "expand") {
        textEl.textContent = btn.dataset.full;
        btn.textContent = "collapse";
      } else {
        const full = btn.dataset.full;
        textEl.textContent = full.length > 220 ? full.slice(0, 217) + "..." : full;
        btn.textContent = "expand";
      }
    });
  }
}

// ---- graph tab ------------------------------------------------------------

async function loadGraph() {
  if (!state.selectedVault) return;
  const cyDiv = $("cy");
  cyDiv.innerHTML = `<div class="cy-empty">loading graph...</div>`;
  let g;
  try {
    g = await fetchJSON(`/api/vaults/${encodeURIComponent(state.selectedVault)}/graph`);
  } catch (err) {
    cyDiv.innerHTML = `<div class="cy-empty">graph load failed: ${escapeHTML(err.message || String(err))}</div>`;
    return;
  }
  state.graphLoaded = true;
  const nodes = g.nodes || [];
  const edges = g.edges || [];
  $("graph-stats").textContent = `${fmt(nodes.length)} nodes · ${fmt(edges.length)} edges`;

  if (!nodes.length) {
    cyDiv.innerHTML = `<div class="cy-empty">no graph yet — run \`cogvault reindex --graph ${escapeHTML(state.selectedVault)}\`</div>`;
    return;
  }
  if (typeof window.cytoscape === "undefined") {
    cyDiv.innerHTML = `<div class="cy-empty">graph renderer unavailable — vendored asset static/cytoscape.min.js failed to load</div>`;
    return;
  }
  cyDiv.innerHTML = "";

  // Compute degree for sizing + node cap.
  const degree = new Map();
  for (const e of edges) {
    const s = String(e.src ?? e.source ?? "");
    const t = String(e.dst ?? e.target ?? "");
    if (s) degree.set(s, (degree.get(s) || 0) + 1);
    if (t) degree.set(t, (degree.get(t) || 0) + 1);
  }
  // Determine kinds present + render chips.
  const presentKinds = new Set();
  for (const n of nodes) presentKinds.add((n.kind || "unknown").toLowerCase());
  renderKindChips(Array.from(presentKinds).sort());

  // Filter by disabled kinds.
  const kept = nodes
    .filter(n => !state.graphDisabledKinds.has((n.kind || "unknown").toLowerCase()))
    .map(n => ({
      id: String(n.id),
      kind: (n.kind || "unknown").toLowerCase(),
      canonical: n.canonical || n.label || `#${n.id}`,
      deg: degree.get(String(n.id)) || 0,
    }));
  // Sort by degree desc, cap.
  kept.sort((a, b) => b.deg - a.deg);
  const cap = Math.max(20, Math.min(parseInt($("graph-cap").value, 10) || 200, 1000));
  let capped = kept.slice(0, cap);
  const capWarn = $("graph-warning");
  if (kept.length > cap) {
    capWarn.classList.remove("hidden");
    capWarn.textContent = `Showing top ${cap} of ${kept.length} nodes by degree. Use the entity browser for the full list.`;
  } else {
    capWarn.classList.add("hidden");
  }
  const idSet = new Set(capped.map(n => n.id));

  const cyNodes = capped.map(n => ({
    data: { id: n.id, label: n.canonical, kind: n.kind, degree: n.deg, size: Math.max(20, Math.min(60, 20 + n.deg * 3)) },
  }));
  const cyEdges = edges
    .map(e => ({
      src: String(e.src ?? e.source ?? ""),
      dst: String(e.dst ?? e.target ?? ""),
      kind: e.kind || "",
    }))
    .filter(e => idSet.has(e.src) && idSet.has(e.dst))
    .map((e, i) => ({ data: { id: `e${i}`, source: e.src, target: e.dst, kind: e.kind } }));

  if (state.cy) { try { state.cy.destroy(); } catch (_) { /* ignore */ } state.cy = null; }
  state.cy = window.cytoscape({
    container: cyDiv,
    elements: { nodes: cyNodes, edges: cyEdges },
    minZoom: 0.1,
    maxZoom: 4,
    style: [
      { selector: "node", style: {
        "background-color": (ele) => kindColor(ele.data("kind")),
        "label": "data(label)",
        "color": "#d6dae3",
        "font-size": 9,
        "font-family": "Berkeley Mono, JetBrains Mono, Consolas, monospace",
        "text-outline-color": "#0c0e12",
        "text-outline-width": 2,
        "text-valign": "bottom",
        "text-margin-y": 4,
        "width": "data(size)",
        "height": "data(size)",
        "border-width": 1,
        "border-color": "#0c0e12",
      }},
      { selector: "node:selected", style: {
        "border-width": 3,
        "border-color": "#62fa8c",
        "box-shadow": "0 0 12px #62fa8c",
      }},
      { selector: "edge", style: {
        "line-color": "#2a2f3a",
        "target-arrow-color": "#2a2f3a",
        "target-arrow-shape": "triangle",
        "curve-style": "bezier",
        "width": 1,
        "label": "data(kind)",
        "font-size": 7,
        "color": "#5d6273",
        "text-rotation": "autorotate",
        "text-background-color": "#0c0e12",
        "text-background-opacity": 0.7,
        "text-background-padding": 2,
      }},
      { selector: "edge:selected", style: {
        "line-color": "#62fa8c",
        "target-arrow-color": "#62fa8c",
        "width": 2,
      }},
    ],
    layout: { name: state.graphLayout, animate: false, nodeDimensionsIncludeLabels: true },
  });
  state.cy.on("tap", "node", (evt) => {
    const id = evt.target.id();
    const eid = parseInt(id, 10);
    if (!isNaN(eid)) openEntityEvidence(eid);
  });
}

function renderKindChips(kinds) {
  const wrap = $("graph-kinds-chips");
  wrap.innerHTML = kinds.map(k => {
    const active = !state.graphDisabledKinds.has(k);
    return `
      <span class="kind-chip ${active ? "active" : ""}" data-kind="${escapeHTML(k)}">
        <span class="swatch" style="background:${kindColor(k)}"></span>${escapeHTML(k)}
      </span>
    `;
  }).join("");
  for (const chip of wrap.querySelectorAll(".kind-chip")) {
    chip.addEventListener("click", () => {
      const k = chip.dataset.kind;
      if (state.graphDisabledKinds.has(k)) state.graphDisabledKinds.delete(k);
      else state.graphDisabledKinds.add(k);
      loadGraph();
    });
  }
}

// ---- wire UI --------------------------------------------------------------

function wireDrawer() {
  for (const t of document.querySelectorAll(".drawer-tabs .tab")) {
    t.addEventListener("click", () => showTab(t.dataset.tab));
  }
  $("drawer-close").addEventListener("click", closeDrawer);
  $("sp-close").addEventListener("click", closeSidePanel);

  // Entities tab controls.
  $("ent-kind").addEventListener("change", () => {
    state.entKind = $("ent-kind").value;
    state.entOffset = 0;
    loadEntities();
  });
  const debouncedSearch = debounce(() => {
    state.entSearch = $("ent-search").value;
    state.entOffset = 0;
    loadEntities();
  }, 300);
  $("ent-search").addEventListener("input", debouncedSearch);
  $("ent-prev").addEventListener("click", () => {
    state.entOffset = Math.max(0, state.entOffset - state.entLimit);
    loadEntities();
  });
  $("ent-next").addEventListener("click", () => {
    if (state.entOffset + state.entLimit < state.entTotal) {
      state.entOffset += state.entLimit;
      loadEntities();
    }
  });

  // Query tab.
  $("q-submit").addEventListener("click", runQuery);
  $("q-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") runQuery();
  });

  // Graph tab.
  $("graph-layout").addEventListener("change", () => {
    state.graphLayout = $("graph-layout").value;
    if (state.activeTab === "graph") loadGraph();
  });
  $("graph-cap").addEventListener("change", () => {
    state.graphCap = parseInt($("graph-cap").value, 10) || 200;
    if (state.activeTab === "graph") loadGraph();
  });
}

// ---- main loop -------------------------------------------------------------

async function fetchAll() {
  try {
    const [v, vaults, jobs, doctor] = await Promise.all([
      fetchJSON("/api/version"),
      fetchJSON("/api/vaults"),
      fetchJSON("/api/jobs"),
      fetchJSON("/api/doctor"),
    ]);
    renderVersion(v);
    renderVaults(vaults);
    renderJobs(jobs);
    renderDoctor(doctor);
    const now = new Date();
    $("refreshed").textContent = `refreshed ${now.toLocaleTimeString()}`;
  } catch (err) {
    $("refreshed").textContent = `refresh failed: ${err.message || err}`;
  }
  $("uptime").textContent = uptimeText();
}

wireDrawer();
fetchAll();
setInterval(fetchAll, REFRESH_MS);
setInterval(() => { $("uptime").textContent = uptimeText(); }, 1000);
