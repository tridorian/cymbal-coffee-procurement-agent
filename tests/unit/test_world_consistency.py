# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Tests for world/bible.json consistency, Peanuts roster, and unified Flow manifest."""

from __future__ import annotations

import re
from pathlib import Path

from app.trace import SERVICE_NODES, TOOL_NODES, get_flow_payload
from scripts.verify_world_data import verify_all

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_world_bible_financials_and_roster_match_database_and_fixtures():
    summary = verify_all()
    assert summary["hubs"] == 12
    assert summary["mtd_spend_usd"] == 144435.5
    assert summary["monthly_budget_usd"] == 231500.0
    assert summary["org_roster"] == 9


def test_all_21_mcp_tools_are_mapped_in_trace_tool_nodes():
    mcp_server_src = (
        REPO_ROOT / "mcp_compliance_app" / "src" / "server" / "mcpServer.ts"
    ).read_text(encoding="utf-8")
    types_src = (
        REPO_ROOT / "mcp_compliance_app" / "src" / "data" / "types.ts"
    ).read_text(encoding="utf-8")
    const_map = dict(re.findall(r"([A-Z0-9_]+):\s*\"([a-z0-9_]+)\"", types_src))
    registered = re.findall(r"registerAppTool\(\s*server,\s*([A-Z0-9_.]+|\"[a-z0-9_]+\")", mcp_server_src)
    tool_names: list[str] = []
    for ref in registered:
        if ref.startswith('"'):
            tool_names.append(ref.strip('"'))
        else:
            key = ref.split(".")[-1]
            tool_names.append(const_map[key])

    assert len(tool_names) == 21
    missing = [name for name in tool_names if name not in TOOL_NODES]
    assert missing == [], f"MCP tools missing from TOOL_NODES: {missing}"


def test_flow_payload_exposes_canonical_service_nodes():
    payload = get_flow_payload(agent="procurement")
    assert payload["service_nodes"] == SERVICE_NODES
    assert len(payload["service_nodes"]) == 7
