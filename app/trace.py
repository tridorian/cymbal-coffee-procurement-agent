# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Non-blocking Agent Flow trace buffer and explicit TOOL_NODES mapper."""

from __future__ import annotations

import contextvars
import datetime
import json
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

SERVICE_NODES: list[dict[str, str]] = [
    {"id": "gemini", "title": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), "sub": "Vertex AI Reasoning"},
    {"id": "sqlite_ops", "title": "SQLite / Cloud SQL", "sub": "12 Hubs · POs · Clauses"},
    {"id": "procurement", "title": "Procurement Engine", "sub": "Burn Rate & PO Ledger"},
    {"id": "compliance_mcp", "title": "Compliance & SOPs", "sub": "CSOP-3510 · CSOP-3010"},
    {"id": "ge_skills", "title": "GE Skills Catalog", "sub": "4 Playbooks + skill://"},
    {"id": "notifications", "title": "Manager Alerts", "sub": "Store & Ops Dispatch"},
    {"id": "bigquery_finance", "title": "BigQuery Finance", "sub": "cymbal_finance + stg_*"},
]

# Explicit mapping from ADK / A2UI / MCP / Finance tool names to visualizer node IDs.
# The UI never guesses nodes from tool names.
TOOL_NODES: dict[str, list[str]] = {
    # Act 1: 14 ADK tools (app/agent.py)
    "get_bin_telemetry": ["sqlite_ops"],
    "generate_telemetry_chart": ["sqlite_ops", "gemini"],
    "simulate_sensor_event": ["sqlite_ops"],
    "detect_equipment_anomalies": ["sqlite_ops", "compliance_mcp"],
    "analyze_consumption_patterns": ["sqlite_ops", "procurement"],
    "create_purchase_order": ["sqlite_ops", "procurement"],
    "send_customer_notification": ["notifications"],
    "notify_store_manager": ["notifications"],
    "get_executive_morning_brief": ["sqlite_ops", "procurement"],
    "get_store_onboarding_pipeline": ["sqlite_ops", "compliance_mcp"],
    "get_supplier_sla_metrics": ["sqlite_ops", "procurement"],
    "get_preventive_maintenance_queue": ["sqlite_ops", "compliance_mcp"],
    "get_subscription_churn_risk": ["sqlite_ops", "bigquery_finance"],
    "lookup_equipment_sop_mapping": ["compliance_mcp", "ge_skills"],
    # Act 1 deterministic A2UI surface routes
    "fleet_inventory": ["sqlite_ops"],
    "fleet_cockpit": ["sqlite_ops", "procurement", "notifications"],
    "exec_morning_brief": ["sqlite_ops", "procurement"],
    "store_onboarding": ["sqlite_ops", "compliance_mcp"],
    "supplier_sla": ["sqlite_ops", "procurement"],
    "preventive_maintenance": ["sqlite_ops", "compliance_mcp"],
    "subscription_churn": ["sqlite_ops", "bigquery_finance"],
    "spend_vs_budget": ["sqlite_ops", "procurement"],
    "equipment_scan": ["sqlite_ops", "compliance_mcp"],
    "order_confirmation": ["sqlite_ops", "procurement", "notifications"],
    # Act 2 MCP tools (all 21 registered tools)
    "open_compliance_workbench": ["compliance_mcp"],
    "list_review_queue": ["compliance_mcp"],
    "open_sop_document": ["compliance_mcp"],
    "analyze_regulatory_impact": ["compliance_mcp", "gemini"],
    "search_requirements_register": ["compliance_mcp"],
    "propose_clause_edit": ["compliance_mcp"],
    "commit_clause_revision": ["compliance_mcp", "sqlite_ops"],
    "export_recompiled_docx": ["compliance_mcp"],
    "get_app_state": ["compliance_mcp"],
    "reset_demo_data": ["compliance_mcp", "sqlite_ops"],
    "list_cymbal_stores": ["sqlite_ops"],
    "get_store_inventory_status": ["sqlite_ops", "compliance_mcp"],
    "lookup_supplier_catalog": ["procurement", "compliance_mcp"],
    "submit_store_purchase_order": ["sqlite_ops", "procurement"],
    "lookup_equipment_sop": ["compliance_mcp", "ge_skills"],
    "get_fleet_operations_brief": ["sqlite_ops", "procurement"],
    "check_onboarding_equipment_compliance": ["compliance_mcp", "sqlite_ops"],
    "list_cymbal_skills": ["ge_skills"],
    "get_cymbal_skill": ["ge_skills"],
    "update_cymbal_skill": ["ge_skills", "compliance_mcp"],
    "render_a2ui_surface": ["compliance_mcp"],
    # Act 3 Finance AgentTool sub-agents
    "ar_collections": ["bigquery_finance"],
    "invoice_audit": ["bigquery_finance", "sqlite_ops"],
    "finance_reporting": ["bigquery_finance"],
}

_ACTIVE_TURN_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "cymbal_active_turn_id", default=None
)


def set_active_turn_id(turn_id: str | None) -> contextvars.Token[str | None]:
    return _ACTIVE_TURN_ID.set(turn_id)


def get_active_turn_id() -> str | None:
    return _ACTIVE_TURN_ID.get()


def reset_active_turn_id(token: contextvars.Token[str | None]) -> None:
    _ACTIVE_TURN_ID.reset(token)


def derive_subagent_context_id(session_id: str, target_agent: str) -> str:
    """Return a deterministic A2A contextId linking parent and child turns."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"cymbal:{session_id}:{target_agent}"))


def _now_iso() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat()


def _db_path() -> str:
    return os.getenv("DATABASE_PATH", "/tmp/cymbal_coffee.db")


class TraceStore:
    """Thread-safe in-memory trace buffer with 600ms background persistence."""

    def __init__(self, flush_interval_s: float = 0.6) -> None:
        self._lock = threading.RLock()
        self._turns: dict[str, dict[str, Any]] = {}
        self._dirty: set[str] = set()
        self._flush_interval_s = flush_interval_s
        self._flusher_started = False
        self._schema_ready_for: str | None = None

    def _ensure_flusher(self) -> None:
        if self._flusher_started:
            return
        self._flusher_started = True
        t = threading.Thread(
            target=self._flush_loop,
            name="cymbal-trace-flusher",
            daemon=True,
        )
        t.start()

    def _flush_loop(self) -> None:
        while True:
            time.sleep(self._flush_interval_s)
            try:
                self.flush_now()
            except Exception:
                pass

    def _ensure_sqlite_table(self, conn: sqlite3.Connection, path: str) -> None:
        if self._schema_ready_for == path:
            return
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_turns (
                id TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                session_id TEXT NOT NULL,
                started_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        conn.commit()
        self._schema_ready_for = path

    def flush_now(self) -> int:
        with self._lock:
            if not self._dirty:
                return 0
            dirty_ids = list(self._dirty)
            snapshots = [json.loads(json.dumps(self._turns[tid])) for tid in dirty_ids if tid in self._turns]
            self._dirty.clear()

        sink = os.getenv("TRACE_SINK", "sqlite").strip().lower()
        if sink == "jsonl":
            out_dir = Path(os.getenv("TRACE_JSONL_DIR", "/tmp/cymbal_traces"))
            out_dir.mkdir(parents=True, exist_ok=True)
            by_agent: dict[str, list[dict[str, Any]]] = {}
            for snap in snapshots:
                by_agent.setdefault(snap["agent"], []).append(snap)
            for agent_key, items in by_agent.items():
                path = out_dir / f"{agent_key}.jsonl"
                with path.open("a", encoding="utf-8") as fh:
                    for item in items:
                        fh.write(json.dumps(item) + "\n")
            return len(snapshots)

        path = _db_path()
        conn = sqlite3.connect(path)
        try:
            self._ensure_sqlite_table(conn, path)
            for snap in snapshots:
                conn.execute(
                    """
                    INSERT INTO agent_turns (id, agent, session_id, started_at, updated_at, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        updated_at = excluded.updated_at,
                        payload_json = excluded.payload_json
                    """,
                    (
                        snap["id"],
                        snap["agent"],
                        snap["session_id"],
                        snap["started_at"],
                        snap["updated_at"],
                        json.dumps(snap),
                    ),
                )
            conn.commit()
        finally:
            conn.close()
        return len(snapshots)

    def start_turn(
        self,
        agent: str,
        session_id: str,
        prompt: str,
        persona: dict[str, Any] | None = None,
    ) -> str:
        now_ms = int(time.monotonic() * 1000)
        now_iso = _now_iso()
        clean_prompt = (prompt or "").strip()[:600]
        with self._lock:
            self._ensure_flusher()
            # Merge duplicate GE prompt on the same session within 120 seconds
            for tid, turn in list(self._turns.items()):
                if (
                    turn["agent"] == agent
                    and turn["session_id"] == session_id
                    and turn["prompt"] == clean_prompt
                    and (now_ms - turn.get("_start_ms", now_ms)) <= 120_000
                    and turn["status"] == "running"
                ):
                    turn["updated_at"] = now_iso
                    self._dirty.add(tid)
                    return tid

            stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")
            turn_id = f"t_{stamp}_{uuid.uuid4().hex[:6]}"
            self._turns[turn_id] = {
                "id": turn_id,
                "agent": agent,
                "session_id": session_id,
                "prompt": clean_prompt,
                "persona": persona or {
                    "initials": "OM",
                    "name": "Ops Manager",
                    "title": "Regional Fleet Lead",
                },
                "started_at": now_iso,
                "updated_at": now_iso,
                "ended_at": None,
                "status": "running",
                "answer": "",
                "error": "",
                "steps": [],
                "summary": {
                    "duration_ms": 0,
                    "tool_calls": 0,
                    "model_calls": 0,
                    "tokens_in_peak": 0,
                    "tokens_out_sum": 0,
                },
                "_start_ms": now_ms,
            }
            # Keep memory bounded to most recent 40 turns
            if len(self._turns) > 40:
                oldest = sorted(
                    self._turns.items(),
                    key=lambda kv: kv[1].get("started_at", ""),
                )[0][0]
                if oldest != turn_id:
                    self._turns.pop(oldest, None)
            self._dirty.add(turn_id)
            return turn_id

    def start_step(
        self,
        turn_id: str,
        kind: str,
        name: str,
        nodes: list[str] | None = None,
        detail: str = "",
        sub: dict[str, Any] | None = None,
    ) -> int:
        with self._lock:
            turn = self._turns.get(turn_id)
            if not turn:
                return 0
            now_ms = int(time.monotonic() * 1000)
            seq = len(turn["steps"]) + 1
            resolved_nodes = list(nodes) if nodes is not None else list(TOOL_NODES.get(name, ["gemini"]))
            step: dict[str, Any] = {
                "seq": seq,
                "kind": kind,
                "name": name,
                "nodes": resolved_nodes,
                "status": "running",
                "start_ms": max(0, now_ms - turn.get("_start_ms", now_ms)),
                "dur_ms": 0,
                "detail": detail[:220] if detail else "",
                "tokens_in": 0,
                "tokens_out": 0,
            }
            if sub:
                step["sub"] = sub
            turn["steps"].append(step)
            if kind == "tool":
                turn["summary"]["tool_calls"] += 1
            elif kind == "model":
                turn["summary"]["model_calls"] += 1
            turn["updated_at"] = _now_iso()
            self._dirty.add(turn_id)
            return seq

    def end_step(
        self,
        turn_id: str,
        seq: int,
        status: str = "done",
        detail: str | None = None,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> None:
        with self._lock:
            turn = self._turns.get(turn_id)
            if not turn or seq <= 0 or seq > len(turn["steps"]):
                return
            step = turn["steps"][seq - 1]
            now_ms = int(time.monotonic() * 1000)
            elapsed_since_turn = max(0, now_ms - turn.get("_start_ms", now_ms))
            step["dur_ms"] = max(1, elapsed_since_turn - step["start_ms"])
            step["status"] = status
            if detail is not None:
                step["detail"] = detail[:220]
            if tokens_in:
                step["tokens_in"] = tokens_in
                turn["summary"]["tokens_in_peak"] = max(
                    turn["summary"]["tokens_in_peak"], tokens_in
                )
            if tokens_out:
                step["tokens_out"] = tokens_out
                turn["summary"]["tokens_out_sum"] += tokens_out
            turn["updated_at"] = _now_iso()
            self._dirty.add(turn_id)

    def finish_turn(
        self,
        turn_id: str,
        status: str = "ok",
        answer: str = "",
        error: str = "",
    ) -> None:
        with self._lock:
            turn = self._turns.get(turn_id)
            if not turn:
                return
            now_ms = int(time.monotonic() * 1000)
            turn["status"] = status
            turn["ended_at"] = _now_iso()
            turn["updated_at"] = turn["ended_at"]
            turn["answer"] = (answer or "")[:4000]
            turn["error"] = (error or "")[:800]
            turn["summary"]["duration_ms"] = max(1, now_ms - turn.get("_start_ms", now_ms))
            for step in turn["steps"]:
                if step["status"] == "running":
                    step["status"] = "error" if status == "error" else "done"
                    if step["dur_ms"] == 0:
                        step["dur_ms"] = 1
            self._dirty.add(turn_id)

    def record_external_event(
        self,
        agent: str,
        prompt: str,
        steps: list[dict[str, Any]],
        answer: str = "",
        status: str = "ok",
        session_id: str = "external",
    ) -> dict[str, Any]:
        tid = self.start_turn(agent=agent, session_id=session_id, prompt=prompt)
        for item in steps:
            name = str(item.get("name") or "tool")
            seq = self.start_step(
                tid,
                kind=str(item.get("kind") or "tool"),
                name=name,
                nodes=item.get("nodes"),
                detail=str(item.get("detail") or ""),
                sub=item.get("sub"),
            )
            self.end_step(
                tid,
                seq,
                status=str(item.get("status") or "done"),
                tokens_in=int(item.get("tokens_in") or 0),
                tokens_out=int(item.get("tokens_out") or 0),
            )
        self.finish_turn(tid, status=status, answer=answer)
        self.flush_now()
        with self._lock:
            return self._public_turn(self._turns[tid])

    @staticmethod
    def _public_turn(raw: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in raw.items() if not k.startswith("_")}

    def get_flow_payload(
        self,
        agent: str = "procurement",
        turn_id: str | None = None,
    ) -> dict[str, Any]:
        turns_by_id: dict[str, dict[str, Any]] = {}
        path = _db_path()
        if os.path.exists(path):
            try:
                conn = sqlite3.connect(path)
                try:
                    self._ensure_sqlite_table(conn, path)
                    rows = conn.execute(
                        """
                        SELECT payload_json FROM agent_turns
                        WHERE agent = ?
                        ORDER BY started_at DESC
                        LIMIT 15
                        """,
                        (agent,),
                    ).fetchall()
                    for (payload_json,) in rows:
                        parsed = json.loads(payload_json)
                        turns_by_id[parsed["id"]] = self._public_turn(parsed)
                finally:
                    conn.close()
            except Exception:
                pass

        with self._lock:
            for tid, raw in self._turns.items():
                if raw["agent"] == agent:
                    turns_by_id[tid] = self._public_turn(raw)

        turns = sorted(
            turns_by_id.values(),
            key=lambda item: item.get("started_at", ""),
            reverse=True,
        )[:15]
        selected = None
        if turn_id:
            selected = next((t for t in turns if t["id"] == turn_id), None)
        if selected is None and turns:
            selected = turns[0]

        live = any(t.get("status") == "running" for t in turns[:3])
        return {
            "agent": agent,
            "now": _now_iso(),
            "source": "live" if turns else "empty",
            "live": live,
            "service_nodes": SERVICE_NODES,
            "turn": selected,
            "turns": [
                {
                    "id": t["id"],
                    "prompt": t["prompt"],
                    "status": t["status"],
                    "started_at": t["started_at"],
                    "duration_ms": t.get("summary", {}).get("duration_ms", 0),
                }
                for t in turns
            ],
        }


trace_store = TraceStore()


def start_turn(
    agent: str,
    session_id: str,
    prompt: str,
    persona: dict[str, Any] | None = None,
) -> str:
    try:
        return trace_store.start_turn(agent=agent, session_id=session_id, prompt=prompt, persona=persona)
    except Exception:
        return ""


def start_step(
    turn_id: str,
    kind: str,
    name: str,
    nodes: list[str] | None = None,
    detail: str = "",
    sub: dict[str, Any] | None = None,
) -> int:
    try:
        return trace_store.start_step(
            turn_id=turn_id, kind=kind, name=name, nodes=nodes, detail=detail, sub=sub
        )
    except Exception:
        return 0


def end_step(
    turn_id: str,
    seq: int,
    status: str = "done",
    detail: str | None = None,
    tokens_in: int = 0,
    tokens_out: int = 0,
) -> None:
    try:
        trace_store.end_step(
            turn_id=turn_id,
            seq=seq,
            status=status,
            detail=detail,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
    except Exception:
        pass


def finish_turn(
    turn_id: str,
    status: str = "ok",
    answer: str = "",
    error: str = "",
) -> None:
    try:
        trace_store.finish_turn(turn_id=turn_id, status=status, answer=answer, error=error)
    except Exception:
        pass


def record_external_event(
    agent: str,
    prompt: str,
    steps: list[dict[str, Any]],
    answer: str = "",
    status: str = "ok",
    session_id: str = "external",
) -> dict[str, Any]:
    return trace_store.record_external_event(
        agent=agent,
        prompt=prompt,
        steps=steps,
        answer=answer,
        status=status,
        session_id=session_id,
    )


def get_flow_payload(agent: str = "procurement", turn_id: str | None = None) -> dict[str, Any]:
    return trace_store.get_flow_payload(agent=agent, turn_id=turn_id)
