/* SPDX-License-Identifier: Apache-2.0
 * A2UI Studio UI glue: surface picker, DB-state injector, theme/viewport switchers,
 * JSON / data-model / validation / action inspectors, hot reload, URL-param state. */
(function () {
  const $ = (s, r) => (r || document).querySelector(s);
  const params = new URLSearchParams(location.search);
  const S = {
    surface: params.get("surface") || "fleet_inventory",
    state: params.get("state") || "healthy",
    theme: params.get("theme") === "light" ? "light" : "dark",
    vw: parseInt(params.get("vw") || "560", 10) || 560,
    chrome: params.get("chrome") !== "0",
    vega: params.get("vega") === "cdn" ? "cdn" : "offline",
    canvas: params.get("canvas") || undefined,
    tab: params.get("tab") || "json",
    live: params.get("live") === "1",
  };
  const studio = (window.__studio = { errors: [], warnings: [], validation: null, surface: null, actions: [], ready: false, params: S });
  window.addEventListener("error", (e) => studio.errors.push(String(e.message)));
  window.addEventListener("unhandledrejection", (e) => studio.errors.push("unhandledrejection: " + e.reason));

  let manifest = null, current = null, lastJson = "", surfaceObj = null, lastResp = null;
  const VIEWPORTS = [390, 560, 760, 1280];

  function syncUrl() {
    const p = new URLSearchParams();
    p.set("surface", S.surface); p.set("state", S.state); p.set("theme", S.theme); p.set("vw", S.vw);
    if (!S.chrome) p.set("chrome", "0");
    if (S.vega !== "offline") p.set("vega", S.vega);
    if (S.canvas) p.set("canvas", S.canvas);
    if (S.tab !== "json") p.set("tab", S.tab);
    history.replaceState(null, "", "?" + p.toString());
  }

  function applyChrome() {
    document.documentElement.dataset.theme = S.theme;
    document.body.classList.toggle("no-chrome", !S.chrome);
    const rr = $("#render-root");
    rr.style.width = S.vw + "px";
    rr.dataset.vw = S.vw;
    rr.classList.toggle("wide", S.vw >= 900);
    document.querySelectorAll("[data-vw-btn]").forEach((b) => b.classList.toggle("on", +b.dataset.vwBtn === S.vw));
    document.querySelectorAll("[data-state-btn]").forEach((b) => b.classList.toggle("on", b.dataset.stateBtn === S.state));
    document.querySelectorAll("[data-theme-btn]").forEach((b) => b.classList.toggle("on", b.dataset.themeBtn === S.theme));
    document.querySelectorAll("[data-vega-btn]").forEach((b) => b.classList.toggle("on", b.dataset.vegaBtn === S.vega));
    document.querySelectorAll("[data-surface-btn]").forEach((b) => b.classList.toggle("on", b.dataset.surfaceBtn === S.surface));
    document.querySelectorAll("[data-tab-btn]").forEach((b) => b.classList.toggle("on", b.dataset.tabBtn === S.tab));
    document.querySelectorAll("[data-pane]").forEach((p) => (p.hidden = p.dataset.pane !== S.tab));
    syncUrl();
  }

  // ------------------------------------------------------------------ sidebar
  function buildSidebar() {
    const list = $("#surface-list");
    list.innerHTML = "";
    const group = (title, items) => {
      const g = document.createElement("div"); g.className = "grp";
      g.innerHTML = `<div class="grp-title">${title}</div>`;
      items.forEach((it) => {
        const b = document.createElement("button");
        b.type = "button"; b.className = "srf"; b.dataset.surfaceBtn = it.id; b.dataset.status = "";
        b.innerHTML = `<span class="dot" data-dot></span><span class="nm">${it.label}</span><code>${it.id}</code>`;
        b.addEventListener("click", () => { S.surface = it.id; S.canvas = undefined; load(); });
        g.appendChild(b);
      });
      list.appendChild(g);
    };
    group("Cards (generator)", manifest.cards);
    group("Component lab (atoms)", manifest.lab);
    group("Official examples", manifest.examples);
    if (manifest.import_errors && Object.keys(manifest.import_errors).length) {
      const d = document.createElement("div"); d.className = "grp warnbox";
      d.textContent = "Import issues: " + Object.entries(manifest.import_errors).map(([k, v]) => k + " → " + v).join(" | ");
      list.appendChild(d);
    }
  }

  async function validateAll() {
    try {
      const r = await (await fetch("/api/validate_all?state=" + S.state)).json();
      document.querySelectorAll("[data-surface-btn]").forEach((b) => {
        const v = r[b.dataset.surfaceBtn];
        const dot = $("[data-dot]", b);
        if (!v) { dot.className = "dot"; return; }
        dot.className = "dot " + (v.ok ? "pass" : "fail");
        b.title = v.ok ? "schema valid" : (v.error || (v.schema_errors && v.schema_errors[0]) || (v.lint && v.lint[0]) || "invalid");
      });
    } catch (e) { /* offline */ }
  }

  // ------------------------------------------------------------------ rendering
  function mount(messages) {
    const rr = $("#render-root");
    const pane = $("#chat-pane");
    const prevScroll = { win: window.scrollY, drawer: ($(".a2-drawer-body", rr) || {}).scrollTop || 0 };
    const surf = new window.A2UISurface(messages, {
      vegaMode: S.vega, canvasDefault: S.canvas, ui: surfaceObj && surfaceObj.surfaceId === (messages.find((m) => m.createSurface) || {}).createSurface?.surfaceId ? surfaceObj.ui : {},
      onAction: onAction,
    });
    const paint = async (keepKey) => {
      let oldKept = null;
      if (keepKey) { const o = pane.querySelector(`[data-key="${keepKey}"]`); if (o) oldKept = o; }
      const el = surf.renderAll();
      if (oldKept) { const n = el.querySelector(`[data-key="${keepKey}"]`); if (n) n.replaceWith(oldKept); }
      const wrap = document.createElement("div");
      wrap.className = "a2-surface";
      wrap.dataset.surface = surf.surfaceId || "";
      wrap.appendChild(el);
      pane.replaceChildren(wrap);
      rr.querySelectorAll(":scope > .a2-drawer").forEach((d) => d.remove());
      if (surf.drawerEl) {
        rr.appendChild(surf.drawerEl);
        rr.classList.toggle("has-drawer", surf.canvas && surf.canvas.open);
      } else rr.classList.remove("has-drawer");
      await surf.paintCharts();
      rr.querySelectorAll(".a2-tile[data-rh]").forEach((t) => {
        if (t.getBoundingClientRect().height > parseFloat(t.dataset.rh) + 1.5) surf.warn("MaterialGridList tile '" + (t.firstElementChild ? t.firstElementChild.dataset.cid : "?") + "' content (" + Math.round(t.getBoundingClientRect().height) + "px) exceeds rowHeight " + t.dataset.rh + "px - GE Angular grid-list clips it; raise rowHeight or trim content");
      });
      renderInspectorData(surf);
      studio.warnings = [...surf.warnings];
      renderWarnings();
    };
    surf.rerenderHook = (k) => paint(k);
    surfaceObj = surf;
    studio.surface = surf;
    return paint().then(() => { window.scrollTo(0, prevScroll.win); });
  }

  async function load(showMsgs, label) {
    applyChrome();
    studio.ready = false; document.body.dataset.ready = "0";
    const rr = $("#render-root");
    const isLab = S.surface.startsWith("lab:");
    rr.dataset.componentLab = isLab ? S.surface.slice(4) : "";
    if (!isLab) rr.removeAttribute("data-component-lab");
    rr.dataset.surfaceRequested = S.surface;
    let resp = lastResp;
    if (!showMsgs) {
      try { resp = await (await fetch(`/api/render?surface=${encodeURIComponent(S.surface)}&state=${S.state}`)).json(); }
      catch (e) { resp = { ok: false, error: "fetch failed: " + e, messages: [] }; }
      lastResp = resp;
    } else resp = { ok: true, messages: showMsgs, validation: null, surface_id: label, meta: { source: "action follow-up" } };
    current = resp;
    lastJson = JSON.stringify(resp.messages);
    studio.validation = resp.validation;
    renderStatus(resp);
    $("#json-view").textContent = JSON.stringify(resp.messages, null, 2);
    if (!resp.ok) {
      $("#chat-pane").innerHTML = `<div class="a2-error">Render error: ${String(resp.error).replace(/</g, "&lt;")}<pre>${String(resp.trace || "").replace(/</g, "&lt;")}</pre></div>`;
      studio.ready = true; document.body.dataset.ready = "1"; return;
    }
    await ensureVega();
    await mount(resp.messages);
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    requestAnimationFrame(() => requestAnimationFrame(() => { studio.ready = true; document.body.dataset.ready = "1"; }));
    validateAll();
  }

  let vegaTried = false;
  async function ensureVega() {
    if (S.vega !== "cdn" || vegaTried || window.vegaEmbed) return;
    vegaTried = true;
    if (!navigator.onLine) { studio.warnings.push("offline: vega CDN skipped, using offline SVG renderer"); return; }
    const load1 = (src) => new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("failed " + src)); document.head.appendChild(s); });
    try {
      await load1("https://cdn.jsdelivr.net/npm/vega@5");
      await load1("https://cdn.jsdelivr.net/npm/vega-lite@5");
      await load1("https://cdn.jsdelivr.net/npm/vega-embed@6");
    } catch (e) { studio.warnings.push(String(e.message) + " - falling back to offline SVG renderer"); }
  }

  // ------------------------------------------------------------------ inspectors
  function renderStatus(resp) {
    const v = resp.validation;
    const el = $("#val-pill");
    const body = $("#val-body");
    if (!v) { el.className = "pill"; el.textContent = "no validation (follow-up)"; body.textContent = ""; return; }
    el.className = "pill " + (v.ok ? "pass" : "fail");
    const n = (v.schema_errors || []).length + (v.lint || []).length;
    el.textContent = v.ok ? "✓ schema valid" : `✗ ${n} issue${n === 1 ? "" : "s"}`;
    const rows = [];
    rows.push(`<div class="kv"><b>Surface</b> ${resp.surface_id || ""} <span class="mut">(${(resp.meta && resp.meta.source) || ""})</span></div>`);
    rows.push(`<div class="kv"><b>Catalog schema</b> <span class="pill ${v.schema === "pass" ? "pass" : "fail"}">${v.schema}</span> <span class="mut">${v.engine || ""}</span></div>`);
    if (v.app_validator) rows.push(`<div class="kv"><b>app.a2ui_config</b> <span class="pill ${v.app_validator === "pass" ? "pass" : "fail"}">${v.app_validator}</span></div>`);
    rows.push(`<div class="kv"><b>Structural lint</b> <span class="pill ${v.lint.length ? "fail" : "pass"}">${v.lint.length ? v.lint.length + " issues" : "clean"}</span></div>`);
    (v.schema_errors || []).forEach((e) => rows.push(`<pre class="err">${e.replace(/</g, "&lt;")}</pre>`));
    (v.lint || []).forEach((e) => rows.push(`<pre class="err">${e.replace(/</g, "&lt;")}</pre>`));
    body.innerHTML = rows.join("");
  }
  function renderInspectorData(surf) { $("#data-view").textContent = JSON.stringify(surf.data, null, 2); }
  function renderWarnings() {
    const w = [...(studio.warnings || []), ...(window.StudioIcons ? window.StudioIcons.unknown().map((n) => "icon '" + n + "' unmapped → fallback glyph") : []), ...studio.errors.map((e) => "JS error: " + e)];
    $("#warn-view").innerHTML = w.length ? w.map((x) => `<pre class="err">${String(x).replace(/</g, "&lt;")}</pre>`).join("") : '<div class="mut">No renderer warnings.</div>';
    const badge = $("#warn-count"); badge.textContent = w.length ? w.length : ""; badge.hidden = !w.length;
  }

  async function onAction(env, meta) {
    const entry = { t: new Date().toLocaleTimeString(), env, meta, response: null };
    studio.actions.push(entry);
    renderActions();
    toast(`action → ${env.action.name}`);
    try {
      const r = await (await fetch("/api/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ envelope: env, state: S.state }) })).json();
      entry.response = r;
    } catch (e) { entry.response = { error: String(e) }; }
    renderActions();
  }
  function renderActions() {
    const el = $("#actions-view");
    if (!studio.actions.length) { el.innerHTML = '<div class="mut">Click a button / chip / menu item in the rendered card to see the v0.9 client envelope.</div>'; return; }
    el.innerHTML = "";
    [...studio.actions].reverse().forEach((a) => {
      const d = document.createElement("div"); d.className = "act";
      const r = a.response;
      const follow = r && r.follow_messages ? `<button class="btn sm" data-follow>Open follow-up card: ${r.follow_surface_id}</button>` : "";
      d.innerHTML = `<div class="mut">${a.t} · ${a.meta.component} #${a.meta.componentId} · surface ${a.meta.surfaceId}</div><pre>${JSON.stringify(a.env, null, 2).replace(/</g, "&lt;")}</pre>` +
        `<div class="mut">${r ? (r.valid_envelope ? "✓ valid v0.9 client envelope" : "✗ invalid envelope") : "…"}${r && r.follow_error ? " · router: " + r.follow_error : ""}</div>${follow}`;
      const fb = $("[data-follow]", d);
      if (fb) fb.addEventListener("click", () => { S.tab = "json"; load(r.follow_messages, r.follow_surface_id); });
      el.appendChild(d);
    });
  }
  let toastT;
  function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("show"), 1800); }

  window.addEventListener("message", (ev) => { if (surfaceObj) surfaceObj.handleIframeMessage(ev); });

  // ------------------------------------------------------------------ boot
  function wire() {
    document.querySelectorAll("[data-state-btn]").forEach((b) => b.addEventListener("click", () => { S.state = b.dataset.stateBtn; load(); }));
    document.querySelectorAll("[data-theme-btn]").forEach((b) => b.addEventListener("click", () => { S.theme = b.dataset.themeBtn; applyChrome(); if (surfaceObj) surfaceObj.paintCharts(); }));
    document.querySelectorAll("[data-vw-btn]").forEach((b) => b.addEventListener("click", () => { S.vw = +b.dataset.vwBtn; applyChrome(); surfaceObj && surfaceObj.rerender(); }));
    document.querySelectorAll("[data-vega-btn]").forEach((b) => b.addEventListener("click", () => { S.vega = b.dataset.vegaBtn; load(); }));
    document.querySelectorAll("[data-tab-btn]").forEach((b) => b.addEventListener("click", () => { S.tab = b.dataset.tabBtn; applyChrome(); }));
    $("#vw-custom").addEventListener("change", (e) => { S.vw = Math.max(280, Math.min(2000, +e.target.value || 560)); applyChrome(); surfaceObj && surfaceObj.rerender(); });
    $("#btn-reload").addEventListener("click", async () => { await fetch("/api/surfaces").then((r) => r.json()).then((m) => { manifest = m; buildSidebar(); }); load(); });
    $("#btn-copy").addEventListener("click", () => { navigator.clipboard && navigator.clipboard.writeText($("#json-view").textContent); toast("JSON copied"); });
    $("#live").checked = S.live;
    $("#live").addEventListener("change", (e) => { S.live = e.target.checked; });
    setInterval(async () => {
      if (!S.live || document.hidden) return;
      try {
        const r = await (await fetch(`/api/render?surface=${encodeURIComponent(S.surface)}&state=${S.state}`)).json();
        if (JSON.stringify(r.messages) !== lastJson) load();
      } catch (e) { /* ignore */ }
    }, 2000);
    let rt; window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => surfaceObj && surfaceObj.paintCharts(), 150); });
  }

  async function boot() {
    wire();
    applyChrome();
    renderActions();
    try { manifest = await (await fetch("/api/surfaces")).json(); } catch (e) { manifest = { cards: [], lab: [], examples: [] }; }
    buildSidebar();
    const all = [...manifest.cards, ...manifest.lab, ...manifest.examples].map((x) => x.id);
    if (!all.includes(S.surface) && manifest.cards.length) S.surface = manifest.cards[0].id;
    await load();
  }
  boot();
})();
