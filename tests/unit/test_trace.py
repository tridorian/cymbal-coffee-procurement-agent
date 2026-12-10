# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for non-blocking Agent Flow tracing and TOOL_NODES coverage."""

from __future__ import annotations

import ast
from pathlib import Path

from app.trace import (
    TOOL_NODES,
    TraceStore,
    derive_subagent_context_id,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_trace_store_lifecycle_and_sqlite_persistence(tmp_path, monkeypatch):
    db_file = tmp_path / "trace_test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("TRACE_SINK", "sqlite")

    store = TraceStore(flush_interval_s=10.0)
    tid = store.start_turn("procurement", "sess-1", "Show morning brief")
    assert tid.startswith("t_")

    # Duplicate prompt on same session within 120s must merge into same turn ID
    tid_dup = store.start_turn("procurement", "sess-1", "Show morning brief")
    assert tid_dup == tid

    seq1 = store.start_step(tid, kind="model", name="gemini-3.8-flash", nodes=["gemini"])
    store.end_step(tid, seq1, status="done", tokens_in=1200, tokens_out=150)

    seq2 = store.start_step(tid, kind="tool", name="get_executive_morning_brief")
    store.end_step(tid, seq2, status="done")

    store.finish_turn(tid, status="ok", answer="Morning brief ready.")
    flushed = store.flush_now()
    assert flushed == 1

    payload = store.get_flow_payload(agent="procurement", turn_id=tid)
    assert payload["source"] == "live"
    assert payload["live"] is False
    assert payload["turn"]["id"] == tid
    assert payload["turn"]["summary"]["tool_calls"] == 1
    assert payload["turn"]["summary"]["model_calls"] == 1
    assert payload["turn"]["steps"][1]["nodes"] == TOOL_NODES["get_executive_morning_brief"]


def test_derive_subagent_context_id_is_deterministic():
    c1 = derive_subagent_context_id("sess-abc", "ar_collections")
    c2 = derive_subagent_context_id("sess-abc", "ar_collections")
    c3 = derive_subagent_context_id("sess-abc", "invoice_audit")
    assert c1 == c2
    assert c1 != c3


def test_all_registered_adk_tools_have_explicit_tool_nodes():
    agent_src = (REPO_ROOT / "app" / "agent.py").read_text(encoding="utf-8")
    tree = ast.parse(agent_src)
    tool_names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "root_agent" and isinstance(node.value, ast.Call):
                    for kw in node.value.keywords:
                        if kw.arg == "tools" and isinstance(kw.value, ast.List):
                            for elt in kw.value.elts:
                                if isinstance(elt, ast.Name):
                                    tool_names.append(elt.id)
    assert len(tool_names) >= 14
    missing = [name for name in tool_names if name not in TOOL_NODES]
    assert missing == [], f"Tools missing explicit TOOL_NODES mapping: {missing}"
