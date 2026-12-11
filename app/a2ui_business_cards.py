# Copyright 2026 Google LLC

"""New Coffee-as-a-Service business cards for Cymbal Coffee Roasters (A2UI v0.9).

All 5 cards read live from SQLite via ``app.a2ui_data``, adapt cleanly to Light
and Dark color modes, include the shared ``⋮`` quick-switch MaterialMenu and
standby banner, cross-reference Equipment SOPs (CSOP-3010, CSOP-3030, CSOP-3120,
CSOP-3549, CGMP-2135), and avoid ``xOffset`` inside Vega-Lite ``layer`` specs.
"""

from __future__ import annotations

from typing import Any

from app.a2ui_data import (
    build_snapshot,
    find_region,
    get_daily_consumption_history,
    get_equipment_maintenance,
    get_monthly_spend_history,
    get_store_onboarding,
    get_subscription_accounts,
    get_supplier_metrics,
    get_theme_mode,
    money0,
)
from app.a2ui_generator import (
    COLOR_CRIT,
    COLOR_OK,
    COLOR_TRACK,
    COLOR_WARN,
    SCHEMA_VEGA,
    _add_fleet_menu,
    _add_sim_standby_banner,
    _header_style,
    _short,
    _Surface,
)


def _kpi_strip(s: _Surface, items: list[tuple[str, str, str]]) -> str:
    ids = []
    for key, val, label in items:
        s.text(f"kpi_{key}_v", str(val), "h3")
        s.text(f"kpi_{key}_l", str(label), "caption")
        s.col(f"kpi_{key}", [f"kpi_{key}_v", f"kpi_{key}_l"], "center")
        ids.append(f"kpi_{key}")
    return s.row("kpi_row", ids, "spaceAround")


# ---------------------------------------------------------------------------
# 1. Executive Morning Brief
# ---------------------------------------------------------------------------
def build_exec_morning_brief_card(region: str | None = None) -> list[dict[str, Any]]:
    """VP daily morning digest across 4 regions, 12 hubs (650+ shop network) & 6-mo history."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    reg_scope = find_region(region) if region else None
    regions = [r for r in snap.get("regions", []) if not reg_scope or r["region"] == reg_scope]
    maint = get_equipment_maintenance(reg_scope)
    open_maint = [t for t in maint if t.get("status") == "OPEN"]
    churn = get_subscription_accounts(reg_scope)
    at_risk_mrr = sum(float(a["mrr_usd"]) for a in churn if a.get("risk_tier") in ("HIGH", "WATCH"))
    used_pct = round(100.0 * snap["mtd_total"] / snap["budget_total"], 1) if snap["budget_total"] else 0.0

    s = _Surface("exec_morning_brief")
    _add_fleet_menu(s, snap, theme_mode=theme_mode)
    sub = (
        f"650+ Coffee-as-a-Service shops ({len(snap['stores'])} regional hubs, {len(regions)} regions) | "
        f"{len(open_maint)} open equipment tickets | {money0(at_risk_mrr)} MRR at risk."
    )
    s.header(
        "summarize",
        "warn" if snap["critical"] or open_maint else "primary",
        "Executive Morning Brief",
        sub,
        badge="LIVE",
        badge_color="primary",
        extra=["fleet_menu"],
    )
    banner_ids = _add_sim_standby_banner(s, snap)
    _kpi_strip(
        s,
        [
            ("hubs", f"{len(snap['stores'])} / 4", "Hubs / Regions"),
            ("mtd", f"{money0(snap['mtd_total'])} ({used_pct:.0f}%)", "Fleet MTD Spend"),
            ("maint", str(len(open_maint)), "Open Equip Tickets"),
            ("mrr", money0(at_risk_mrr), "At-Risk MRR"),
        ],
    )

    reg_rows = [
        {
            "region": r["region"],
            "hubs": str(r["hub_count"]),
            "alerts": f"{r['critical']} crit / {r['low']} low",
            "mtd": money0(r["mtd"]),
            "used": f"{r['pct_used']:.0f}%",
        }
        for r in regions
    ]
    s.add(
        "region_table",
        "MaterialTable",
        caption="4-Region Morning Rollup",
        columns=[
            {"header": "Region", "field": "region"},
            {"header": "Hubs", "field": "hubs"},
            {"header": "Stock Alerts", "field": "alerts"},
            {"header": "MTD", "field": "mtd"},
            {"header": "Budget %", "field": "used"},
        ],
        rows=reg_rows,
    )

    hist = get_monthly_spend_history(reg_scope)
    chart_vals = [
        {
            "month": h["month"][:3],
            "region": h["region"],
            "spend": float(h["spend_usd"]),
            "order": int(h["month_order"]),
        }
        for h in hist
    ]
    spec = {
        "$schema": SCHEMA_VEGA,
        "title": "6-Month Regional Spend Trend (Jul - Dec 2026)",
        "data": {"values": chart_vals},
        "mark": {"type": "line", "point": True, "tooltip": True},
        "encoding": {
            "x": {"field": "month", "type": "nominal", "sort": {"field": "order"}, "title": None},
            "y": {"field": "spend", "type": "quantitative", "title": "Spend (USD)"},
            "color": {"field": "region", "type": "nominal", "legend": {"orient": "bottom", "title": None}},
        },
    }
    s.vega("brief_chart", spec, height=210)

    s.divider("div_actions")
    s.button("btn_cockpit", "Command Center", "open_canvas_fleet", "Open the full fleet command center", icon="space_dashboard")
    s.button("btn_maint", "Maintenance & SOPs", "view_maintenance", "Show preventive maintenance and equipment SOPs",
             icon="build_circle", appearance="outlined")
    s.button("btn_churn", "Churn Risk", "view_churn", "Show subscription renewal and churn risk",
             icon="trending_down", appearance="outlined")
    s.row("actions_row", ["btn_cockpit", "btn_maint", "btn_churn"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "kpi_row", "brief_chart", "region_table", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# 2. Store Onboarding & Equipment Provisioning
# ---------------------------------------------------------------------------
def build_store_onboarding_card(region: str = "all") -> list[dict[str, Any]]:
    """Track new Coffee-as-a-Service shop rollouts, equipment install & SOP QA gates."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    rollouts = get_store_onboarding()
    if region and region.lower() not in ("", "all"):
        filtered = [r for r in rollouts if r.get("region", "").lower() == region.lower()]
        if filtered:
            rollouts = filtered
    lead = next((r for r in rollouts if int(r["stage_index"]) < 4), rollouts[0])
    active_count = sum(1 for r in rollouts if r["status"] == "ACTIVE")
    ready_count = sum(1 for r in rollouts if r["status"] == "READY_FOR_GO_LIVE")

    s = _Surface("store_onboarding")
    _add_fleet_menu(s, snap, theme_mode=theme_mode)
    sub = (
        f"Lead rollout: {lead['store_name']} ({lead['pct_complete']}% - {lead['stage']}, SOP {lead['sop_ref']})."
    )
    s.header(
        "storefront",
        "primary",
        "Store Onboarding & Provisioning",
        sub,
        badge=f"{len(rollouts)} ROLLOUTS",
        badge_color="primary",
        extra=["fleet_menu"],
    )
    banner_ids = _add_sim_standby_banner(s, snap)
    _kpi_strip(
        s,
        [
            ("pipe", str(len(rollouts)), "Active Rollouts"),
            ("ready", str(ready_count), "Ready Go-Live"),
            ("live", str(active_count), "Approved Live"),
            ("pct", f"{lead['pct_complete']}%", "Lead Readiness"),
        ],
    )

    s.text("lead_lbl", f"{lead['store_name']} ({lead['region']}) - Target Go-Live {lead['target_go_live']}", "subtitle1")
    s.add(
        "lead_bar",
        "MaterialProgressBar",
        mode="determinate",
        value=int(lead["pct_complete"]),
        color="primary" if int(lead["pct_complete"]) >= 75 else "accent",
        ariaLabel=f"{lead['store_name']} readiness",
    )
    idx = min(3, int(lead["stage_index"]))

    def _step_status(step_i: int, done_flag: Any) -> str:
        if done_flag and step_i < idx:
            return "completed"
        if step_i == idx:
            return "in_progress"
        return "completed" if done_flag else "pending"

    steps = [
        {"title": "IoT Bin Kit", "helpText": "CGMP-2135-6.1", "status": _step_status(0, lead["iot_kit_ready"])},
        {"title": "Espresso Install", "helpText": "CSOP-3120-5.2", "status": _step_status(1, lead["espresso_installed"])},
        {"title": "First Roast Ship", "helpText": "CSOP-3030-3.4", "status": _step_status(2, lead["first_roast_shipped"])},
        {"title": "Barista & SOP QA", "helpText": "CSOP-3010-4.4", "status": _step_status(3, lead["barista_qa_passed"])},
    ]
    s.data["stepIdx"] = idx
    s.add(
        "onboard_stepper",
        "Stepper",
        activeStep={"path": "/stepIdx"},
        steps=steps,
    )

    rows = [
        {
            "store": r["store_name"],
            "region": r["region"],
            "stage": r["stage"],
            "pct": f"{r['pct_complete']}%",
            "sop": r["sop_ref"],
            "status": str(r["status"]).replace("_", " ").title(),
        }
        for r in rollouts
    ]
    s.add(
        "onboard_table",
        "MaterialTable",
        caption="Franchise Store Onboarding Pipeline",
        columns=[
            {"header": "Store", "field": "store"},
            {"header": "Region", "field": "region"},
            {"header": "Stage", "field": "stage"},
            {"header": "Ready", "field": "pct"},
            {"header": "SOP Gate", "field": "sop"},
            {"header": "Status", "field": "status"},
        ],
        rows=rows,
    )

    s.divider("div_actions")
    s.button(
        "btn_advance",
        f"Advance {lead['rollout_id']}",
        f"advance_onboarding_{lead['rollout_id']}",
        f"Advance onboarding stage for {lead['store_name']}",
        icon="check_circle",
    )
    s.button(
        "btn_sop",
        "Check Equipment SOPs",
        "compliance_sops",
        "Check CSOP-3120-5.2 and CSOP-3030-3.4 onboarding compliance",
        icon="fact_check",
        appearance="outlined",
    )
    s.row("actions_row", ["btn_advance", "btn_sop"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "kpi_row", "lead_lbl", "lead_bar", "onboard_stepper", "onboard_table", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# 3. Supplier SLA & Margin Impact
# ---------------------------------------------------------------------------
def build_supplier_sla_card(region: str = "all") -> list[dict[str, Any]]:
    """Supplier on-time SLA %, expedite surcharge impact, and unit-cost variance."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    suppliers = get_supplier_metrics()
    if region and region.lower() not in ("", "all"):
        reg_l = region.lower()
        filtered = [
            x for x in suppliers
            if "all 4" in str(x.get("region_coverage", "")).lower()
            or reg_l in str(x.get("region_coverage", "")).lower()
            or (reg_l == "canada & northeast" and "canada" in str(x.get("region_coverage", "")).lower())
        ]
        if filtered:
            suppliers = filtered
    avg_sla = round(sum(float(x["on_time_sla_pct"]) for x in suppliers) / len(suppliers), 1) if suppliers else 0.0
    total_exp = sum(float(x["monthly_expedite_usd"]) for x in suppliers)
    below = [x for x in suppliers if float(x["on_time_sla_pct"]) < 95.0]
    icon, color = _header_style("WARNING" if below else "OPTIMAL")

    s = _Surface("supplier_sla")
    _add_fleet_menu(s, snap, theme_mode=theme_mode)
    sub = (
        f"Fleet supplier SLA avg {avg_sla:.1f}% (95% target) | "
        f"{money0(total_exp)}/mo expedite surcharges across {len(below)} below-SLA vendors."
    )
    s.header(
        icon,
        color,
        "Supplier SLA & Margin Impact",
        sub,
        badge=f"{len(below)} WATCH",
        badge_color="accent" if below else "primary",
        extra=["fleet_menu"],
    )
    banner_ids = _add_sim_standby_banner(s, snap)
    _kpi_strip(
        s,
        [
            ("sla", f"{avg_sla:.1f}%", "Avg On-Time SLA"),
            ("exp", money0(total_exp), "Monthly Expedite $"),
            ("watch", str(len(below)), "Below 95% Target"),
        ],
    )

    chart_vals = [
        {
            "supplier": _short(x["supplier_name"], 26),
            "sla": float(x["on_time_sla_pct"]),
            "track": 100,
            "label": f"{float(x['on_time_sla_pct']):.1f}%",
            "tier": "HIGH" if float(x["on_time_sla_pct"]) < 88.0 else ("WATCH" if float(x["on_time_sla_pct"]) < 95.0 else "OK"),
        }
        for x in suppliers
    ]
    spec = {
        "$schema": SCHEMA_VEGA,
        "title": "Supplier On-Time SLA % (95% target dashed)",
        "data": {"values": chart_vals},
        "layer": [
            {
                "mark": {"type": "bar", "color": COLOR_TRACK, "opacity": 0.2, "cornerRadiusEnd": 3},
                "encoding": {"y": {"field": "supplier", "type": "nominal", "sort": {"field": "sla"}, "title": None}, "x": {"field": "track", "type": "quantitative"}},
            },
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 3, "tooltip": True},
                "encoding": {
                    "y": {"field": "supplier", "type": "nominal", "sort": {"field": "sla"}, "title": None},
                    "x": {"field": "sla", "type": "quantitative", "scale": {"domain": [0, 105]}, "title": "On-Time SLA (%)"},
                    "color": {"field": "tier", "type": "nominal", "legend": None,
                              "scale": {"domain": ["HIGH", "WATCH", "OK"], "range": [COLOR_CRIT, COLOR_WARN, COLOR_OK]}},
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 11},
                "encoding": {"y": {"field": "supplier", "type": "nominal", "sort": {"field": "sla"}}, "x": {"field": "sla", "type": "quantitative"}, "text": {"field": "label"}},
            },
            {"mark": {"type": "rule", "strokeDash": [5, 4], "color": COLOR_CRIT, "strokeWidth": 1.5}, "encoding": {"x": {"datum": 95}}},
        ],
    }
    s.vega("sla_chart", spec, height=220)

    rows = [
        {
            "supplier": _short(x["supplier_name"], 28),
            "sla": f"{float(x['on_time_sla_pct']):.1f}%",
            "lead": f"{float(x['avg_lead_hours']):.0f}h",
            "var": f"{float(x['unit_cost_var_pct']):+.1f}%",
            "expedite": money0(float(x["monthly_expedite_usd"])),
            "sop": x["sop_ref"],
        }
        for x in suppliers
    ]
    s.add(
        "sla_table",
        "MaterialTable",
        caption="Supplier SLA & Expedite Margin Table",
        columns=[
            {"header": "Supplier", "field": "supplier"},
            {"header": "SLA %", "field": "sla"},
            {"header": "Lead", "field": "lead"},
            {"header": "Cost Var", "field": "var"},
            {"header": "Expedite", "field": "expedite"},
            {"header": "SOP", "field": "sop"},
        ],
        rows=rows,
    )

    s.divider("div_actions")
    s.button("btn_budget", "Spend vs Budget", "view_budget", "Compare MTD spend with budget", icon="payments")
    s.button("btn_brief", "Morning Brief", "view_morning_brief", "Show executive morning brief",
             icon="summarize", appearance="outlined")
    s.row("actions_row", ["btn_budget", "btn_brief"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "kpi_row", "sla_chart", "sla_table", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# 4. Preventive Maintenance & Uptime (tied to Equipment SOPs)
# ---------------------------------------------------------------------------
def build_preventive_maintenance_card(region: str | None = None) -> list[dict[str, Any]]:
    """Equipment drift + lost-cup revenue/day + Equipment SOP cross-refs + tech dispatch."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    reg_scope = find_region(region) if region else None
    tickets = get_equipment_maintenance(reg_scope)
    open_tickets = [t for t in tickets if t.get("status") == "OPEN"]
    lost_cups = sum(int(t["lost_cups_per_day"]) for t in open_tickets)
    lost_rev = sum(float(t["lost_rev_usd_day"]) for t in open_tickets)
    lead = open_tickets[0] if open_tickets else tickets[0]

    s = _Surface("preventive_maintenance")
    _add_fleet_menu(s, snap, theme_mode=theme_mode)
    sub = (
        f"{len(open_tickets)} open equipment tickets risking {lost_cups} cups/day ({money0(lost_rev)}/day). "
        f"Top priority: {lead['asset_name']} at {lead['store_name']} ({lead['sop_ref']})."
    )
    s.header(
        "build_circle",
        "warn" if open_tickets else "primary",
        "Preventive Maintenance & Equipment SOPs",
        sub,
        badge=f"{len(open_tickets)} OPEN" if open_tickets else "OK",
        badge_color="warn" if open_tickets else "primary",
        extra=["fleet_menu"],
    )
    banner_ids = _add_sim_standby_banner(s, snap)
    _kpi_strip(
        s,
        [
            ("open", str(len(open_tickets)), "Open Tickets"),
            ("cups", str(lost_cups), "Lost Cups / Day"),
            ("rev", money0(lost_rev), "Revenue Risk / Day"),
        ],
    )

    chart_vals = [
        {
            "hub": _short(f"{t['store_name']} ({t['ticket_id']})", 28),
            "rev": float(t["lost_rev_usd_day"]),
            "label": money0(float(t["lost_rev_usd_day"])),
            "sev": t["severity"],
        }
        for t in tickets
    ]
    spec = {
        "$schema": SCHEMA_VEGA,
        "title": "Daily Revenue at Risk by Equipment Ticket (USD/day)",
        "data": {"values": chart_vals},
        "layer": [
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 3, "tooltip": True},
                "encoding": {
                    "y": {"field": "hub", "type": "nominal", "sort": "-x", "title": None},
                    "x": {"field": "rev", "type": "quantitative", "title": "Revenue at risk (USD/day)"},
                    "color": {"field": "sev", "type": "nominal", "legend": None,
                              "scale": {"domain": ["CRITICAL", "HIGH", "MEDIUM", "LOW"],
                                        "range": [COLOR_CRIT, COLOR_WARN, "#4285F4", COLOR_OK]}},
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 11},
                "encoding": {"y": {"field": "hub", "type": "nominal", "sort": "-x"}, "x": {"field": "rev", "type": "quantitative"}, "text": {"field": "label"}},
            },
        ],
    }
    s.vega("maint_chart", spec, height=205)

    rows = [
        {
            "id": t["ticket_id"],
            "hub": _short(t["store_name"], 22),
            "asset": _short(t["asset_name"], 22),
            "reading": t["metric_reading"],
            "risk": f"{money0(float(t['lost_rev_usd_day']))}/d",
            "sop": t["sop_ref"],
            "status": t["status"],
        }
        for t in tickets
    ]
    s.add(
        "maint_table",
        "MaterialTable",
        caption="Maintenance Queue & Governing Equipment SOPs",
        columns=[
            {"header": "Ticket", "field": "id"},
            {"header": "Hub", "field": "hub"},
            {"header": "Asset", "field": "asset"},
            {"header": "Reading", "field": "reading"},
            {"header": "Rev Risk", "field": "risk"},
            {"header": "SOP", "field": "sop"},
            {"header": "Status", "field": "status"},
        ],
        rows=rows,
    )

    s.divider("div_actions")
    s.button(
        "btn_dispatch",
        f"Dispatch Tech ({lead['ticket_id']})",
        f"dispatch_tech_{lead['ticket_id']}",
        f"Dispatch field technician for {lead['ticket_id']} ({lead['sop_ref']})",
        icon="engineering",
        color="warn" if open_tickets else "primary",
    )
    s.button(
        "btn_sop",
        "Inspect Equipment SOP",
        "compliance_sops",
        f"Check equipment safety SOP {lead['sop_ref']} in Compliance Workbench",
        icon="fact_check",
        appearance="outlined",
    )
    s.row("actions_row", ["btn_dispatch", "btn_sop"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "kpi_row", "maint_chart", "maint_table", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# 5. Subscription Renewal & Churn Risk
# ---------------------------------------------------------------------------
def build_subscription_churn_card(region: str | None = None) -> list[dict[str, Any]]:
    """Correlate 30d IoT consumption drops & overdue AR across Coffee-as-a-Service accounts."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    reg_scope = find_region(region) if region else None
    accounts = get_subscription_accounts(reg_scope)
    at_risk = [a for a in accounts if a.get("risk_tier") in ("HIGH", "WATCH")]
    at_risk_mrr = sum(float(a["mrr_usd"]) for a in at_risk)
    avg_drop = round(sum(float(a["consumption_delta_30d_pct"]) for a in at_risk) / len(at_risk), 1) if at_risk else 0.0
    lead = at_risk[0] if at_risk else accounts[0]

    s = _Surface("subscription_churn")
    _add_fleet_menu(s, snap, theme_mode=theme_mode)
    sub = (
        f"{len(at_risk)} franchise accounts flagged ({money0(at_risk_mrr)} MRR). "
        f"Top risk: {lead['account_name']} ({lead['consumption_delta_30d_pct']:+.1f}% 30d vol, {lead['overdue_ar_days']}d AR)."
    )
    s.header(
        "trending_down",
        "warn" if any(a["risk_tier"] == "HIGH" for a in at_risk) else "primary",
        "Subscription Renewal & Churn Risk",
        sub,
        badge=f"{len(at_risk)} AT RISK",
        badge_color="warn" if at_risk else "primary",
        extra=["fleet_menu"],
    )
    banner_ids = _add_sim_standby_banner(s, snap)
    _kpi_strip(
        s,
        [
            ("mrr", money0(at_risk_mrr), "At-Risk MRR"),
            ("accts", str(len(at_risk)), "Flagged Accounts"),
            ("drop", f"{avg_drop:+.1f}%", "Avg 30d Vol Delta"),
        ],
    )

    daily = get_daily_consumption_history(reg_scope)
    chart_vals = [
        {
            "date": d["date_label"],
            "region": d["region"],
            "beans_kg": float(d["beans_kg"]),
            "day_offset": int(d["day_offset"]),
        }
        for d in daily
    ]
    spec = {
        "$schema": SCHEMA_VEGA,
        "title": "14-Day Regional Bean Consumption Trend (kg/day)",
        "data": {"values": chart_vals},
        "mark": {"type": "line", "point": True, "tooltip": True},
        "encoding": {
            "x": {"field": "date", "type": "nominal", "sort": {"field": "day_offset"}, "title": None},
            "y": {"field": "beans_kg", "type": "quantitative", "title": "Beans (kg/day)"},
            "color": {"field": "region", "type": "nominal", "legend": {"orient": "bottom", "title": None}},
        },
    }
    s.vega("churn_chart", spec, height=205)

    rows = [
        {
            "account": _short(a["account_name"], 24),
            "region": a["region"],
            "mrr": money0(float(a["mrr_usd"])),
            "vol": f"{float(a['consumption_delta_30d_pct']):+.1f}%",
            "ar": f"{int(a['overdue_ar_days'])}d",
            "risk": a["risk_tier"],
            "csm": a["csm_status"],
        }
        for a in accounts
    ]
    s.add(
        "churn_table",
        "MaterialTable",
        caption="Coffee-as-a-Service Renewal & AR Health",
        columns=[
            {"header": "Account", "field": "account"},
            {"header": "Region", "field": "region"},
            {"header": "MRR", "field": "mrr"},
            {"header": "30d Vol", "field": "vol"},
            {"header": "AR", "field": "ar"},
            {"header": "Risk", "field": "risk"},
            {"header": "CSM", "field": "csm"},
        ],
        rows=rows,
    )

    s.divider("div_actions")
    s.button(
        "btn_csm",
        f"Schedule CSM ({lead['account_id']})",
        f"csm_outreach_{lead['account_id']}",
        f"Schedule CSM outreach for {lead['account_name']}",
        icon="support_agent",
    )
    s.button(
        "btn_brief",
        "Morning Brief",
        "view_morning_brief",
        "Show executive morning brief",
        icon="summarize",
        appearance="outlined",
    )
    s.row("actions_row", ["btn_csm", "btn_brief"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "kpi_row", "churn_chart", "churn_table", "div_actions", "actions_row"])
    return s.messages()
