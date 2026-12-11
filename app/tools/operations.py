# Copyright 2026 Google LLC

"""Composable Cymbal Coffee Roasters operations & Equipment SOP tools.

These tools are designed to be reused across:
1. The A2A / ADK Procurement & Operations Agent (``app/agent.py``).
2. Gemini Enterprise Workflow Builder HTTP/MCP steps (``/api/operations/*``).
3. Future Finance & Operations sub-agents.
"""

from __future__ import annotations

from typing import Any

from app.database import (
    advance_store_onboarding,
    dispatch_maintenance_tech,
    get_all_stores_telemetry,
    get_daily_consumption_history,
    get_equipment_maintenance,
    get_monthly_spend_history,
    get_store_onboarding,
    get_subscription_accounts,
    get_supplier_metrics,
    update_subscription_csm_status,
)

EQUIPMENT_SOP_MAP: dict[str, dict[str, str]] = {
    "CSOP-3010-4.3": {
        "sop_id": "CSOP-3010",
        "clause_id": "CSOP-3010-4.3",
        "title": "Bean Hopper Finger Guard Over Grinder Burrs",
        "asset_type": "Commercial Grinder / Hopper Sensor",
        "check_summary": "Lock out grinder power, verify hopper finger guard & thermal cutoff before clearing burr jam.",
    },
    "CSOP-3010-4.4": {
        "sop_id": "CSOP-3010",
        "clause_id": "CSOP-3010-4.4",
        "title": "Steam-Wand Articulation & Hand Clearance Envelope",
        "asset_type": "Steam Wand Assembly",
        "check_summary": "Verify 25 mm clearance envelope, inspect articulation O-ring, and run pressure purge test.",
    },
    "CSOP-3030-3.4": {
        "sop_id": "CSOP-3030",
        "clause_id": "CSOP-3030-3.4",
        "title": "Countertop Brewer Drip-Tray & Steam Bezel Edges",
        "asset_type": "Countertop Brewer / First Roast QA",
        "check_summary": "Inspect drip-tray edges and steam bezel tolerances before store barista QA sign-off.",
    },
    "CSOP-3120-5.2": {
        "sop_id": "CSOP-3120",
        "clause_id": "CSOP-3120-5.2",
        "title": "Countertop Brewer 10-Degree Tilt & Tip-Over Stability",
        "asset_type": "Commercial Espresso & Brewer Install",
        "check_summary": "Verify 10-degree tilt stability and counter anchoring during store equipment installation.",
    },
    "CSOP-3549-4.3": {
        "sop_id": "CSOP-3549",
        "clause_id": "CSOP-3549-4.3",
        "title": "Pressurized Steam-Wand Purge Warning & Auto-Shutoff",
        "asset_type": "Espresso Boiler Line",
        "check_summary": "Confirm boiler relief valve <= 1.15 bar and pressurized purge auto-shutoff warning label.",
    },
    "CGMP-2135-6.1": {
        "sop_id": "CGMP-2135",
        "clause_id": "CGMP-2135-6.1",
        "title": "Aseptic Factory Qualification & Water Filtration Baseline",
        "asset_type": "Cold-Chain Chiller & RO Water Filtration",
        "check_summary": "Maintain refrigerated milk/concentrate <= 5.0 C and RO water TDS within food-safety baseline.",
    },
    "CGMP-2135-6.2": {
        "sop_id": "CGMP-2135",
        "clause_id": "CGMP-2135-6.2",
        "title": "RTD pH, Microbial Hold Release & Allergen Line Changeover",
        "asset_type": "Dairy & Oat Milk Cold-Chain Supply",
        "check_summary": "Verify cold-chain hold release documentation and oat/dairy allergen changeover logs.",
    },
}


def get_executive_morning_brief(region: str = "all") -> dict[str, Any]:
    """Return a cross-region executive morning digest with 6-month historical spend rollup."""
    stores = get_all_stores_telemetry()
    scope_stores = [
        (sid, st)
        for sid, st in stores.items()
        if region.lower() in ("", "all") or st.get("region", "").lower() == region.lower()
    ]
    regions: dict[str, dict[str, Any]] = {}
    for _, st in scope_stores:
        reg = st.get("region", "US West")
        bucket = regions.setdefault(
            reg,
            {"region": reg, "hubs": 0, "mtd_usd": 0.0, "budget_usd": 0.0, "critical_bins": 0, "low_bins": 0},
        )
        bucket["hubs"] += 1
        bucket["mtd_usd"] += float(st.get("month_to_date_spend_usd") or 0.0)
        bucket["budget_usd"] += float(st.get("monthly_budget_usd") or 0.0)
        for b in st.get("bins", {}).values():
            if b.get("status") == "CRITICAL":
                bucket["critical_bins"] += 1
            elif b.get("status") == "WARNING":
                bucket["low_bins"] += 1

    history = get_monthly_spend_history(None if region.lower() in ("", "all") else region)
    maint = get_equipment_maintenance(None if region.lower() in ("", "all") else region)
    churn = get_subscription_accounts(None if region.lower() in ("", "all") else region)
    region_list = list(regions.values())
    total_mtd = round(sum(r["mtd_usd"] for r in region_list), 2)
    total_budget = round(sum(r["budget_usd"] for r in region_list), 2)
    return {
        "company": "Cymbal Coffee Roasters",
        "network_scope": "650+ Coffee-as-a-Service shops (12 monitored regional hubs, 4 regions)",
        "region_filter": region,
        "region_count": len(region_list),
        "hub_count": sum(r["hubs"] for r in region_list),
        "mtd_spend_usd": total_mtd,
        "budget_usd": total_budget,
        "regions": region_list,
        "monthly_history_rows": len(history),
        "monthly_history": history,
        "open_maintenance_tickets": sum(1 for t in maint if t.get("status") == "OPEN"),
        "at_risk_subscription_accounts": sum(1 for a in churn if a.get("risk_tier") in ("HIGH", "WATCH")),
    }


def get_store_onboarding_pipeline(
    rollout_id: str = "all",
    advance: bool = False,
    region: str = "all",
) -> dict[str, Any]:
    """Read or advance Coffee-as-a-Service store onboarding & equipment provisioning rollouts."""
    updated = None
    if advance and rollout_id and rollout_id.lower() != "all":
        updated = advance_store_onboarding(rollout_id)
    rollouts = get_store_onboarding()
    if region and region.lower() not in ("", "all"):
        rollouts = [r for r in rollouts if r.get("region", "").lower() == region.lower()]
    if rollout_id and rollout_id.lower() != "all" and not advance:
        rollouts = [r for r in rollouts if r["rollout_id"].lower() == rollout_id.lower()]
    return {
        "rollouts": rollouts,
        "region_filter": region,
        "total_rollouts": len(rollouts),
        "updated_rollout": updated,
    }


def get_supplier_sla_metrics(region: str = "all") -> dict[str, Any]:
    """Return supplier on-time SLA %, unit-cost variance, expedite spend, and SOP compliance refs."""
    rows = get_supplier_metrics()
    if region and region.lower() not in ("", "all"):
        reg_l = region.lower()
        rows = [
            r for r in rows
            if "all 4" in str(r.get("region_coverage", "")).lower()
            or reg_l in str(r.get("region_coverage", "")).lower()
            or (reg_l == "canada & northeast" and "canada" in str(r.get("region_coverage", "")).lower())
        ]
    avg_sla = round(sum(float(r["on_time_sla_pct"]) for r in rows) / len(rows), 1) if rows else 0.0
    total_exp = round(sum(float(r["monthly_expedite_usd"]) for r in rows), 2)
    return {
        "suppliers": rows,
        "region_filter": region,
        "average_sla_pct": avg_sla,
        "total_monthly_expedite_usd": total_exp,
        "below_target_count": sum(1 for r in rows if float(r["on_time_sla_pct"]) < 95.0),
    }


def get_preventive_maintenance_queue(
    region: str = "all",
    dispatch_ticket_id: str = "",
) -> dict[str, Any]:
    """Return equipment maintenance queue with lost-cup revenue & SOP refs; optionally dispatch tech."""
    dispatched = dispatch_maintenance_tech(dispatch_ticket_id) if dispatch_ticket_id else None
    tickets = get_equipment_maintenance(None if region.lower() in ("", "all") else region)
    open_tickets = [t for t in tickets if t.get("status") == "OPEN"]
    return {
        "tickets": tickets,
        "open_count": len(open_tickets),
        "lost_cups_per_day": sum(int(t["lost_cups_per_day"]) for t in open_tickets),
        "lost_revenue_usd_day": round(sum(float(t["lost_rev_usd_day"]) for t in open_tickets), 2),
        "dispatched_ticket": dispatched,
    }


def get_subscription_churn_risk(
    region: str = "all",
    outreach_account_id: str = "",
) -> dict[str, Any]:
    """Correlate 30d IoT consumption drops & overdue AR across franchise accounts; optionally log CSM outreach."""
    updated = (
        update_subscription_csm_status(outreach_account_id, "OUTREACH_SCHEDULED")
        if outreach_account_id
        else None
    )
    accounts = get_subscription_accounts(None if region.lower() in ("", "all") else region)
    at_risk = [a for a in accounts if a.get("risk_tier") in ("HIGH", "WATCH")]
    trend = get_daily_consumption_history(None if region.lower() in ("", "all") else region)
    return {
        "accounts": accounts,
        "at_risk_count": len(at_risk),
        "at_risk_mrr_usd": round(sum(float(a["mrr_usd"]) for a in at_risk), 2),
        "daily_consumption_points": len(trend),
        "updated_account": updated,
    }


def lookup_equipment_sop_mapping(asset_or_issue: str = "all") -> dict[str, Any]:
    """Map an equipment asset or anomaly to governing Compliance Workbench SOP clauses."""
    q = (asset_or_issue or "all").lower().strip()
    items = list(EQUIPMENT_SOP_MAP.values())
    if q not in ("", "all"):
        matched = [
            item
            for item in items
            if q in item["clause_id"].lower()
            or q in item["sop_id"].lower()
            or q in item["title"].lower()
            or q in item["asset_type"].lower()
            or q in item["check_summary"].lower()
        ]
        items = matched or items
    return {
        "query": asset_or_issue,
        "matched_sops": items,
        "mcp_companion_tool": "lookup_equipment_sop",
    }
