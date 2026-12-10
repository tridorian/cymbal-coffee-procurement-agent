# Live Agent Flow Visualizer Implementation Plan

**Target:** Add an interactive **Tab 5 — Live Agent Flow** visualizer to the Cymbal Coffee Roasters Showcase Portal (`app/static/dashboard.html`) with `$0` additional always-on infrastructure cost.

---

## Architecture Summary

```text
Gemini Enterprise / Portal Prompt
   │ (A2A / REST / MCP)
   ▼
ADK / MCP Execution ──(callbacks under RLock, 0 blocking)──▶ Background 600ms Flusher
                                                                   │
                                                TRACE_SINK=sqlite|firestore|jsonl
                                                                   ▼
Showcase Portal (IAP) ──(0.9s active / 2.5s idle HTTP poll)──▶ GET /api/flow
   ├── Live Execution Highlighting + "Google Cloud this turn" Strip
   ├── 5s Wave-Compressed Replay + Last-15 Runs Drawer
   └── Offline Fixtures (?sim=1) & Playwright Layout Audit (?audit=1)
```

---

## Phased Delivery

### Phase A: Non-Blocking Trace Capture & `TOOL_NODES` Map (`app/trace.py`)
1. Add `app/trace.py` with `threading.RLock()` in-memory turn state (`id`, `agent`, `session_id`, `prompt`, `started_at`, `updated_at`, `ended_at`, `status`, `steps[]`, `summary{duration_ms, tool_calls, model_calls, tokens_in_peak, tokens_out_sum}`) and a `600 ms` background daemon flusher.
2. Persist turns in SQLite (`agent_turns` table in `app/database.py`) by default (`TRACE_SINK=sqlite`), with optional `firestore` and `jsonl` backends. Merge duplicate GE prompts within `120 s`.
3. Define explicit `TOOL_NODES` mapping in `app/trace.py` covering:
   - **Act 1 (`14` ADK tools):** telemetry bins, Vega charts, simulation, anomaly detection, PO creation, notifications, business ops (`brief`, `onboarding`, `supplier_sla`, `maintenance`, `churn`, `equipment_sops`).
   - **Act 2 (`21` MCP tools):** optional lightweight trace webhook or shared SQLite/Firestore hook from `mcp_compliance_app` for Clause DB, `.docx` export, Equipment SOPs, and `skill://cymbal/*` live patches.
   - **Act 3 (`12` Finance tools, PR #17):** `Executive Insights` `AgentTool` orchestrator + `AR & Collections`, `Invoice & Billing Audit` (`ar.approver` guarded `stg_credit_memos`), `Finance Reporting`.
4. Hook `before_model` / `after_model` / `before_tool` / `after_tool` / error callbacks in `app/agent.py` (also stripping `Part.part_metadata` if present).

### Phase B: Flow API & Offline Fixtures (`app/fast_api_app.py`, `app/static/fixtures/`)
1. Add `GET /api/flow?agent=<key>&turn=<id>` in `app/fast_api_app.py` returning `{agent, now, source, live, turn, turns[15]}` (automatically proxied from the IAP Portal to the IAM-only A2A backend via existing `/api/*` middleware).
2. Add `app/static/fixtures/cymbal_flow_fixtures.json` containing realistic turns across Act 1, Act 2, Live Skills, and Act 3 Finance so `?sim=1` works offline in rehearsals and Playwright CI checks.

### Phase C: Zero-Dependency Visualizer UI (`app/static/dashboard.html` Tab 5 + `app/static/flow.js`)
1. Add **Tab 5 (`5. Live Agent Flow`)** to `app/static/dashboard.html` and modular `app/static/flow.js` (zero external JS dependencies, inline SVGs only, full Dark & Light mode support).
2. Render Persona -> Gemini Enterprise -> Cloud Run Frame (`Act 1`, `Act 2`, `Act 3`) -> Backend Nodes (`SQLite / Cloud SQL`, `BigQuery`, `SOP Clause DB`, `GE Skills`, `Notifications`) with an `<svg>` orthogonal rounded-corner overlay recomputed via `ResizeObserver`.
3. Implement unified `startStep` / `endStep` state machine driving:
   - Live `/api/flow` polling (`0.9 s` active / `2.5 s` idle, paused when `document.hidden`),
   - **Replay** button (~5 s wave-compressed animation with `3.2x` parallel-agent emphasis),
   - **Runs** drawer (last 15 turns) + `"Google Cloud this turn"` call counter strip,
   - **Timeline & Markdown Answer Rail** (clicking any activity row pulses the matching diagram node(s)),
   - `?audit=1` bounding-box overlap checker verified in Playwright CI.

### Phase D: Two-Level Act 3 Finance Drill-Down (Wired in PR #17)
1. Pass deterministic `uuid5` `contextId` from `Executive Insights` (`AgentTool`) to downstream finance specialists (`AR & Collections`, `Invoice & Billing Audit`, `Finance Reporting`).
2. Clicking a sub-agent node opens its correlated downstream turn (`sub.context_id`) inside Tab 5 with a one-click back breadcrumb.

---

## Verification Plan
- **Unit tests (`tests/unit/test_trace.py`):** Thread-safe RLock buffering, 120 s duplicate-prompt merge, `TOOL_NODES` coverage check across all `app/agent.py` tools, and `/api/flow` response schema.
- **Playwright CI (`scripts/preflight_local.py`):** Launch Tab 5 with `?sim=1&audit=1` in both Dark and Light themes, assert `0` console errors, `0` overlapping node bounding boxes, and clean `Replay` completion.
