---
name: Agent Flow Dashboard
description: Build a zero-dependency live Agent Flow trace and replay visualizer for ADK, A2A, and MCP agents behind an IAP portal.
---

# Agent Flow Dashboard Skill

Use this skill when adding or extending a live **Agent Flow** execution visualizer alongside a Gemini Enterprise demo portal.

## Core Architecture

1. **Non-Blocking Trace Buffer (`trace.py`):**
   - Attach ADK callbacks (`before/after_model`, `before/after_tool`, error handlers) that mutate an in-memory turn dictionary under `threading.RLock()` with zero I/O on the request path.
   - Flush dirty turns at most every `600 ms` on a background daemon thread to SQLite (`agent_turns`), Firestore (`<prefix>_<agent>_turns`), or local JSONL (`TRACE_SINK=sqlite|firestore|jsonl`).
   - Merge duplicate prompts resent on the same Gemini Enterprise session within `120 s`.

2. **Explicit `TOOL_NODES` Mapping (Never Guess in the UI):**
   - Declare `TOOL_NODES[agent_key][tool_name] -> list[str]` in backend agent/tool code and emit `nodes[]` directly on each step record:
     ```json
     {
       "seq": 3,
       "kind": "tool",
       "name": "create_purchase_order",
       "nodes": ["sqlite_ops", "procurement"],
       "status": "done",
       "start_ms": 420,
       "dur_ms": 85,
       "detail": "PO-CYMBAL-1042 queued"
     }
     ```
   - For multi-agent `AgentTool` / A2A orchestrators, derive a deterministic `uuid5` `contextId` per `(session_id, target_agent)` and attach `sub: {agent, collection, context_id, task_id}` so the UI supports click-to-drill-down.

3. **Zero-Dependency UI + Unified State Machine:**
   - Render HTML `.node` cards inside a CSS grid/flex layout with a single `<svg class="edges">` overlay computing rounded orthogonal `<path>` segments via `ResizeObserver` + `document.fonts.ready`.
   - Use **inline SVGs only** (avoid icon fonts that can fail mid-demo).
   - Drive **Live Polling** (`GET /api/flow?agent=<key>&turn=<id>` at `0.9 s` active / `2.5 s` idle), **5-Second Wave-Compressed Replay** (`waves()`), and **Offline Fixtures (`?sim=1`)** through the exact same `startStep(st)` / `endStep(st)` state machine.
   - Include a `?audit=1` self-check mode for Playwright CI to assert zero node overlaps and zero clipped labels across desktop and mobile widths.
