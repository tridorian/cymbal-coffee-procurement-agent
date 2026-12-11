// Copyright 2026 Google LLC
// SPDX-License-Identifier: Apache-2.0
// Zero-dependency Live Agent Flow Visualizer for Cymbal Coffee Roasters.

(() => {
  let SERVICE_NODES = [
    { id: "gemini", title: "Gemini 3.8 Flash", sub: "Vertex AI Reasoning" },
    { id: "sqlite_ops", title: "SQLite / Cloud SQL", sub: "12 Hubs · POs · Clauses" },
    { id: "procurement", title: "Procurement Engine", sub: "Burn Rate & PO Ledger" },
    { id: "compliance_mcp", title: "Compliance & SOPs", sub: "CSOP-3510 · CSOP-3010" },
    { id: "ge_skills", title: "GE Skills Catalog", sub: "4 Playbooks + skill://" },
    { id: "notifications", title: "Manager Alerts", sub: "Store & Ops Dispatch" },
    { id: "bigquery_finance", title: "BigQuery Finance", sub: "cymbal_finance + stg_*" },
  ];

  const COUNTER_LABELS = {
    ge: "Gemini Enterprise",
    runtime: "Cloud Run",
    gemini: "Gemini",
    sqlite_ops: "SQLite/SQL",
    procurement: "Procurement",
    compliance_mcp: "MCP / SOPs",
    ge_skills: "GE Skills",
    notifications: "Alerts",
    bigquery_finance: "BigQuery",
  };

  let fixtures = null;
  let currentAgent = "procurement";
  let currentTurn = null;
  let subView = null;
  let simMode = false;
  let pollHandle = null;
  let replayTimers = [];
  let activeNodePulse = new Set();
  let stepStates = new Map(); // seq -> "idle" | "running" | "done" | "error"
  let nodeCounts = {};
  let resizeObs = null;

  function clearReplayTimers() {
    for (const id of replayTimers) clearTimeout(id);
    replayTimers = [];
  }

  function isFlowTabActive() {
    const panel = document.getElementById("panel-flow");
    return Boolean(panel && panel.classList.contains("active"));
  }

  async function loadFixtures() {
    if (fixtures) return fixtures;
    try {
      const res = await fetch("/static/fixtures/cymbal_flow_fixtures.json");
      if (res.ok) fixtures = await res.json();
    } catch {
      fixtures = { agents: {} };
    }
    return fixtures;
  }

  function activeTurnOrSub() {
    if (subView) {
      return {
        ...currentTurn,
        id: subView.context_id,
        prompt: `${subView.title} (sub-turn)`,
        steps: subView.steps || [],
      };
    }
    return currentTurn;
  }

  function startStep(st) {
    stepStates.set(st.seq, "running");
    for (const n of st.nodes || []) {
      nodeCounts[n] = (nodeCounts[n] || 0) + 1;
    }
  }

  function endStep(st) {
    stepStates.set(st.seq, st.status === "error" ? "error" : "done");
  }

  function resetAllToDone(turn) {
    stepStates.clear();
    nodeCounts = { ge: 1, runtime: 1 };
    for (const st of (turn && turn.steps) || []) {
      startStep(st);
      if (st.status !== "running") endStep(st);
    }
  }

  function waves(steps) {
    const sorted = [...(steps || [])].sort((a, b) => (a.start_ms || 0) - (b.start_ms || 0));
    const out = [];
    for (const st of sorted) {
      const last = out[out.length - 1];
      if (last && Math.abs((st.start_ms || 0) - last.start) <= 80) {
        last.items.push(st);
      } else {
        out.push({ start: st.start_ms || 0, items: [st] });
      }
    }
    return out;
  }

  function replayTurn() {
    const turn = activeTurnOrSub();
    if (!turn || !turn.steps || turn.steps.length === 0) return;
    clearReplayTimers();
    stepStates.clear();
    nodeCounts = { ge: 1, runtime: 1 };
    renderFlow();

    const groups = waves(turn.steps);
    const totalWeight = groups.reduce(
      (acc, g) => acc + (g.items.some((s) => s.kind === "agent") ? 3.2 : 1.0),
      0,
    );
    const totalMs = 4600;
    let cursor = 120;

    for (const g of groups) {
      const w = g.items.some((s) => s.kind === "agent") ? 3.2 : 1.0;
      const slice = Math.max(380, Math.round((w / Math.max(1, totalWeight)) * totalMs));
      const startAt = cursor;
      const endAt = cursor + Math.round(slice * 0.78);
      replayTimers.push(
        setTimeout(() => {
          for (const st of g.items) startStep(st);
          renderFlow();
        }, startAt),
      );
      replayTimers.push(
        setTimeout(() => {
          for (const st of g.items) endStep(st);
          renderFlow();
        }, endAt),
      );
      cursor += slice;
    }
  }

  function getNodeState(nodeId) {
    const turn = activeTurnOrSub();
    const steps = (turn && turn.steps) || [];
    let hasRunning = false;
    let hasDone = false;
    let hasErr = false;
    const chips = [];

    for (const st of steps) {
      if (!(st.nodes || []).includes(nodeId)) continue;
      const sState = stepStates.get(st.seq) || "idle";
      if (sState === "running") hasRunning = true;
      else if (sState === "error") hasErr = true;
      else if (sState === "done") hasDone = true;
      chips.push({ name: st.name, state: sState, dur: st.dur_ms || 0, sub: st.sub || null });
    }

    const overall = hasErr ? "error" : hasRunning ? "running" : hasDone ? "done" : "idle";
    return { overall, chips };
  }

  function renderCounterStrip(turn) {
    const strip = document.getElementById("flowCounterStrip");
    if (!strip) return;
    const total = Object.values(nodeCounts).reduce((a, b) => a + b, 0);
    const chips = Object.entries(COUNTER_LABELS)
      .filter(([k]) => (nodeCounts[k] || 0) > 0)
      .map(
        ([k, label]) =>
          `<span class="flow-gcp-chip is-lit"><span>${label}</span><strong>${nodeCounts[k]}</strong></span>`,
      )
      .join("");
    strip.innerHTML = `<span class="flow-gcp-label">Google Cloud this turn (${total} calls):</span>${chips || '<span class="muted-note">Waiting for turn...</span>'}`;
  }

  function drawConnectors() {
    const canvas = document.getElementById("flowDiagramCanvas");
    const svg = document.getElementById("flowEdgesSvg");
    if (!canvas || !svg) return;
    const cr = canvas.getBoundingClientRect();
    if (cr.width <= 0 || cr.height <= 0) return;

    svg.setAttribute("viewBox", `0 0 ${Math.round(cr.width)} ${Math.round(cr.height)}`);
    svg.innerHTML = "";

    function box(id) {
      const el = document.getElementById(id);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return {
        left: r.left - cr.left,
        right: r.right - cr.left,
        top: r.top - cr.top,
        bottom: r.bottom - cr.top,
        cx: (r.left + r.right) / 2 - cr.left,
        cy: (r.top + r.bottom) / 2 - cr.top,
      };
    }

    function addCurve(x1, y1, x2, y2, state) {
      const mx = (x1 + x2) / 2;
      const d = `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`;
      if (state === "running") {
        const halo = document.createElementNS("http://www.w3.org/2000/svg", "path");
        halo.setAttribute("d", d);
        halo.setAttribute("class", "flow-edge-halo");
        svg.appendChild(halo);
      }
      const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
      p.setAttribute("d", d);
      p.setAttribute("class", `flow-edge is-${state}`);
      svg.appendChild(p);
    }

    const persona = box("flowNodePersona");
    const ge = box("flowNodeGe");
    const runtime = box("flowNodeRuntime");
    if (persona && ge) addCurve(persona.right + 2, persona.cy, ge.left - 2, ge.cy, "done");
    if (ge && runtime) addCurve(ge.right + 2, ge.cy, runtime.left - 2, runtime.cy, "done");

    for (const svc of SERVICE_NODES) {
      const nodeBox = box(`flowNodeSvc-${svc.id}`);
      if (!nodeBox || !runtime) continue;
      const st = getNodeState(svc.id).overall;
      addCurve(runtime.right + 2, runtime.cy, nodeBox.left - 2, nodeBox.cy, st);
    }
  }

  function renderFlow() {
    const turn = activeTurnOrSub();
    const meta = (fixtures && fixtures.agents && fixtures.agents[currentAgent]) || {};
    const persona = (turn && turn.persona) || meta.persona || { initials: "OM", name: "Ops Lead", title: "Cymbal Coffee" };

    const badgeEl = document.getElementById("flowSourceBadge");
    if (badgeEl) {
      badgeEl.textContent = simMode ? "Sim Mode (?sim=1)" : currentTurn && currentTurn._fromFixture ? "Demo Fixture" : "Live Trace";
    }

    const crumbEl = document.getElementById("flowSubCrumb");
    if (crumbEl) {
      crumbEl.style.display = subView ? "inline-flex" : "none";
    }

    renderCounterStrip(turn);

    const personaEl = document.getElementById("flowNodePersona");
    if (personaEl) {
      personaEl.innerHTML = `
        <div class="flow-persona-head">
          <span class="flow-avatar">${persona.initials || "OM"}</span>
          <div>
            <div class="flow-node-title">${persona.name}</div>
            <div class="flow-node-sub">${persona.title}</div>
          </div>
        </div>
        <div class="flow-prompt-preview">"${(turn && turn.prompt) || "Waiting for prompt..."}"</div>
      `;
    }

    const runtimeEl = document.getElementById("flowNodeRuntime");
    if (runtimeEl) {
      runtimeEl.innerHTML = `
        <div class="flow-node-title">${meta.label || currentAgent}</div>
        <div class="flow-node-sub">${meta.service || "cymbal-agent"} · us-central1</div>
        <div class="flow-chip-list">
          <span class="flow-chip is-done">ADK / A2A · MCP</span>
        </div>
      `;
    }

    const svcGrid = document.getElementById("flowSvcGrid");
    if (svcGrid) {
      svcGrid.innerHTML = "";
      for (const svc of SERVICE_NODES) {
        const { overall, chips } = getNodeState(svc.id);
        const card = document.createElement("div");
        card.id = `flowNodeSvc-${svc.id}`;
        card.className = `flow-node flow-svc-node is-${overall}${activeNodePulse.has(svc.id) ? " is-pulse" : ""}`;
        const chipHtml = chips
          .map((c) => {
            const clickable = c.sub ? ' data-has-sub="1" title="Click to drill into sub-agent turn"' : "";
            return `<span class="flow-chip is-${c.state}"${clickable}>${c.name}${c.dur ? ` · ${c.dur}ms` : ""}</span>`;
          })
          .join("");
        card.innerHTML = `
          <div class="flow-svc-top">
            <span class="flow-node-title">${svc.title}</span>
            <span class="flow-node-sub">${svc.sub}</span>
          </div>
          <div class="flow-chip-list">${chipHtml || '<span class="flow-chip is-idle">idle</span>'}</div>
        `;
        const subStep = ((turn && turn.steps) || []).find(
          (s) => (s.nodes || []).includes(svc.id) && s.sub,
        );
        if (subStep) {
          card.style.cursor = "pointer";
          card.onclick = () => {
            subView = subStep.sub;
            resetAllToDone(activeTurnOrSub());
            renderFlow();
          };
        }
        svcGrid.appendChild(card);
      }
    }

    const railAnswer = document.getElementById("flowRailAnswer");
    if (railAnswer) {
      railAnswer.textContent = (turn && turn.answer) || "Send a prompt in Gemini Enterprise or click Replay to inspect tool execution.";
    }

    const railSteps = document.getElementById("flowRailSteps");
    if (railSteps) {
      railSteps.innerHTML = "";
      for (const st of (turn && turn.steps) || []) {
        const state = stepStates.get(st.seq) || "idle";
        const row = document.createElement("button");
        row.type = "button";
        row.className = `flow-activity-row is-${state}`;
        row.innerHTML = `
          <span class="flow-activity-name">${st.seq}. ${st.name}</span>
          <span class="flow-activity-meta">${st.kind} · ${st.dur_ms || 0}ms</span>
        `;
        row.onclick = () => {
          activeNodePulse = new Set(st.nodes || []);
          renderFlow();
          setTimeout(() => {
            activeNodePulse.clear();
            renderFlow();
          }, 1000);
        };
        railSteps.appendChild(row);
      }
    }

    requestAnimationFrame(drawConnectors);
  }

  async function refreshFlow() {
    await loadFixtures();
    let payload = null;
    if (!simMode) {
      try {
        const res = await fetch(`/api/flow?agent=${encodeURIComponent(currentAgent)}`);
        if (res.ok) payload = await res.json();
      } catch {}
    }

    if (payload && Array.isArray(payload.service_nodes) && payload.service_nodes.length > 0) {
      SERVICE_NODES = payload.service_nodes;
    }

    if (payload && payload.turn && payload.source === "live") {
      currentTurn = payload.turn;
    } else {
      const fTurns = (fixtures && fixtures.agents && fixtures.agents[currentAgent] && fixtures.agents[currentAgent].turns) || [];
      currentTurn = fTurns[0] ? { ...fTurns[0], _fromFixture: true } : null;
    }
    resetAllToDone(activeTurnOrSub());
    renderFlow();
  }

  function bindUi() {
    document.querySelectorAll("[data-flow-agent]").forEach((btn) => {
      btn.addEventListener("click", () => {
        currentAgent = btn.getAttribute("data-flow-agent") || "procurement";
        subView = null;
        document.querySelectorAll("[data-flow-agent]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        void refreshFlow();
      });
    });

    const replayBtn = document.getElementById("flowReplayBtn");
    if (replayBtn) replayBtn.onclick = () => replayTurn();

    const simBtn = document.getElementById("flowSimBtn");
    if (simBtn) {
      simBtn.onclick = () => {
        simMode = true;
        subView = null;
        void refreshFlow().then(() => replayTurn());
      };
    }

    const backBtn = document.getElementById("flowSubCrumb");
    if (backBtn) {
      backBtn.onclick = () => {
        subView = null;
        resetAllToDone(activeTurnOrSub());
        renderFlow();
      };
    }

    const canvas = document.getElementById("flowDiagramCanvas");
    if (canvas && typeof ResizeObserver !== "undefined") {
      resizeObs = new ResizeObserver(() => drawConnectors());
      resizeObs.observe(canvas);
    }
    if (document.fonts && document.fonts.ready) {
      void document.fonts.ready.then(() => drawConnectors());
    }
  }

  window.__cymbalFlowAudit = () => {
    const canvas = document.getElementById("flowDiagramCanvas");
    const nodes = Array.from(document.querySelectorAll("#panel-flow .flow-node"));
    const rects = nodes.map((n) => ({ id: n.id || n.className, r: n.getBoundingClientRect() }));
    let overlaps = 0;
    for (let i = 0; i < rects.length; i++) {
      for (let j = i + 1; j < rects.length; j++) {
        const a = rects[i].r;
        const b = rects[j].r;
        if (a.width === 0 || b.width === 0) continue;
        const hit = !(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1);
        if (hit) overlaps += 1;
      }
    }
    const overflow = canvas ? canvas.scrollWidth > canvas.clientWidth + 2 : false;
    return { nodeCount: rects.length, overlaps, overflow };
  };

  window.initCymbalFlow = () => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("sim") === "1") simMode = true;
    bindUi();
    void refreshFlow().then(() => {
      if (simMode) replayTurn();
    });
    if (!pollHandle) {
      pollHandle = setInterval(() => {
        if (!document.hidden && isFlowTabActive() && !simMode) {
          void refreshFlow();
        }
      }, 2500);
    }
  };
})();
