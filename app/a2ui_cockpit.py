# Copyright 2026 Google LLC

"""Live Fleet Command Center (native Material 3 + VegaChart inside Canvas).

``build_fleet_canvas_cockpit_card`` renders a Gemini Enterprise ``Canvas`` side
panel composed strictly of native Material 3 and ``VegaChart`` components
(avoiding ``IFrameSrcdoc``, which is not rendered inside Canvas, and avoiding
``xOffset`` inside ``layer``, which Gemini Enterprise's Vega-Lite renderer drops).
"""

from __future__ import annotations

from typing import Any

from app.a2ui_config import _ascii_text, apply_vega_theme, assemble_surface
from app.a2ui_data import build_snapshot, get_theme_mode, money0

COCKPIT_SURFACE_ID = "fleet_command_center"


def _store_short(name: str) -> str:
    return (
        name.replace(" District Roastery", "")
        .replace(" Flagship", "")
        .replace(" Cafe", "")
    )


def _fleet_bars_spec(snap: dict[str, Any], theme_mode: str, limit: int = 8) -> dict[str, Any]:
    """Horizontal bar chart (no xOffset inside layer) compatible with GE Vega-Lite."""
    rows: list[dict[str, Any]] = []
    lowest_stores = sorted(
        [(st, min(st["bins"], key=lambda x: x["level"])) for st in snap["stores"]],
        key=lambda pair: pair[1]["level"],
    )[:limit]
    for st, b in lowest_stores:
        lvl = round(float(b["level"]), 1)
        rows.append(
            {
                "store": _store_short(st["name"]),
                "level": lvl,
                "track": 100,
                "label": f"{lvl:.0f}%",
                "status": str(b["status"]),
                "item": _ascii_text(b["item_name"]),
            }
        )
    status_present = {r["status"] for r in rows}
    domain = [s for s in ("CRITICAL", "WARNING", "OPTIMAL") if s in status_present]
    range_map = {"CRITICAL": "#D93025", "WARNING": "#F9AB00", "OPTIMAL": "#00897B"}
    label_color = "#374151" if theme_mode == "light" else "#CBD5E1"
    return apply_vega_theme(
        {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "width": "container",
            "height": max(190, 26 * len(rows)),
            "data": {"values": rows},
            "layer": [
                {
                    "mark": {"type": "bar", "color": "#9AA0A6", "opacity": 0.2, "cornerRadiusEnd": 4},
                    "encoding": {
                        "y": {"field": "store", "type": "nominal", "sort": {"field": "level"}, "title": None},
                        "x": {"field": "track", "type": "quantitative"},
                    },
                },
                {
                    "mark": {"type": "bar", "cornerRadiusEnd": 4, "tooltip": True},
                    "encoding": {
                        "y": {"field": "store", "type": "nominal", "sort": {"field": "level"}, "title": None},
                        "x": {"field": "level", "type": "quantitative", "title": "Lowest bin %", "scale": {"domain": [0, 100]}},
                        "color": {
                            "field": "status",
                            "type": "nominal",
                            "legend": {"orient": "bottom", "title": None},
                            "scale": {"domain": domain, "range": [range_map[s] for s in domain]},
                        },
                    },
                },
                {
                    "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 11, "fontWeight": "bold"},
                    "encoding": {
                        "y": {"field": "store", "type": "nominal", "sort": {"field": "level"}},
                        "x": {"field": "level", "type": "quantitative"},
                        "text": {"field": "label"},
                        "color": {"value": label_color},
                    },
                },
                {"mark": {"type": "rule", "color": "#D93025", "strokeDash": [4, 4], "strokeWidth": 1.5}, "encoding": {"x": {"datum": 15}}},
                {"mark": {"type": "rule", "color": "#F9AB00", "strokeDash": [2, 3], "strokeWidth": 1.2}, "encoding": {"x": {"datum": 30}}},
            ],
        },
        theme_mode,
    )


def _budget_chart_spec(snap: dict[str, Any], theme_mode: str) -> dict[str, Any]:
    rows = []
    for reg in snap.get("regions", []):
        pct = round(100 * reg["mtd"] / reg["budget"]) if reg["budget"] else 0
        rows.append(
            {
                "region": _ascii_text(reg["region"]),
                "mtd": round(reg["mtd"], 0),
                "budget": round(reg["budget"], 0),
                "label": f"{pct}%",
                "tone": "over" if pct > 100 else ("warn" if pct >= 80 else "ok"),
            }
        )
    label_color = "#374151" if theme_mode == "light" else "#CBD5E1"
    return apply_vega_theme(
        {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "width": "container",
            "height": max(170, 36 * len(rows)),
            "data": {"values": rows},
            "layer": [
                {"mark": {"type": "bar", "color": "#9AA0A6", "opacity": 0.35, "cornerRadiusEnd": 4}, "encoding": {"y": {"field": "region", "type": "nominal", "sort": "-x", "title": None}, "x": {"field": "budget", "type": "quantitative", "title": "USD"}}},
                {"mark": {"type": "bar", "cornerRadiusEnd": 4, "tooltip": True}, "encoding": {"y": {"field": "region", "type": "nominal", "sort": "-x", "title": None}, "x": {"field": "mtd", "type": "quantitative"}, "color": {"field": "tone", "type": "nominal", "legend": None, "scale": {"domain": ["ok", "warn", "over"], "range": ["#00897B", "#F9AB00", "#D93025"]}}}},
                {"mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 11, "fontWeight": "bold"}, "encoding": {"y": {"field": "region", "type": "nominal", "sort": "-x"}, "x": {"field": "mtd", "type": "quantitative"}, "text": {"field": "label"}, "color": {"value": label_color}}},
            ],
        },
        theme_mode,
    )


def _kpi_card(cid: str, label: str, val_id: str, value: str, lbl_id: str) -> list[dict[str, Any]]:
    return [
        {"id": cid, "component": "MaterialCard", "appearance": "outlined", "weight": 1, "children": [val_id, lbl_id]},
        {"id": val_id, "component": "MaterialText", "text": _ascii_text(value), "usageHint": "h3"},
        {"id": lbl_id, "component": "MaterialText", "text": _ascii_text(label), "usageHint": "caption"},
    ]


def _btn(cid: str, label: str, action: str, prompt: str, *, filled: bool = False, icon: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": cid,
        "component": "MaterialButton",
        "label": _ascii_text(label),
        "appearance": "filled" if filled else "outlined",
        "action": {"event": {"name": action, "context": {"prompt": _ascii_text(prompt)}}},
    }
    if icon:
        out["leadingIcon"] = icon
    return out


def _cockpit_menu(theme_mode: str, sim_paused: bool) -> dict[str, Any]:
    return {
        "id": "fleet_menu",
        "component": "MaterialMenu",
        "icon": "more_vert",
        "ariaLabel": "Switch view or toggle Light/Dark theme",
        "value": {"path": "/menuChoice"},
        "options": [
            {"label": "Switch to Dark mode" if theme_mode == "light" else "Switch to Light mode", "value": "toggle_theme"},
            {"label": "Executive Morning Brief", "value": "morning_brief"},
            {"label": "Fleet Inventory", "value": "fleet"},
            {"label": "Spend vs Budget", "value": "budget"},
            {"label": "Store Onboarding", "value": "onboarding"},
            {"label": "Supplier SLA & Margin", "value": "supplier_sla"},
            {"label": "Preventive Maintenance", "value": "maintenance"},
            {"label": "Subscription Churn Risk", "value": "churn"},
            {"label": "Equipment SOPs (Compliance)", "value": "compliance_sops"},
            {"label": "Resume Live Sim" if sim_paused else "Pause Live Sim", "value": "toggle_sim"},
            {"label": "What can you do?", "value": "help"},
        ],
        "action": {"event": {"name": "fleet_menu", "context": {"prompt": "Open another fleet view", "choice": {"path": "/menuChoice"}}}},
    }


def build_fleet_canvas_cockpit_card(
    store_id: str | None = None,
    *,
    theme: str | None = None,
) -> list[dict[str, Any]]:
    """Canvas (autoOpen) with native 4-tab Material 3 + VegaChart Fleet Command Center."""
    snap = build_snapshot()
    theme_mode = "light" if (theme or get_theme_mode()).lower() == "light" else "dark"
    crit = len(snap["critical"])
    low = len(snap["warning"])
    anomalies = len(snap["anomalies"])
    total_bins = len(snap["bins"])
    healthy = max(0, total_bins - crit - low)
    used_pct = round(100 * snap["mtd_total"] / snap["budget_total"]) if snap["budget_total"] else 0
    sim = snap.get("simulation") or {}
    sim_label = "Sim: Paused" if sim.get("manually_paused") else ("Sim: Live" if sim.get("is_active") else "Sim: Standby (auto-wakes)")

    if crit or low or anomalies:
        desc = f"{crit} critical, {low} low bins, {anomalies} equipment anomalies. MTD spend {money0(snap['mtd_total'])} of {money0(snap['budget_total'])}."
    else:
        desc = f"All {total_bins} bins healthy across {len(snap['stores'])} regional hubs (4 regions). MTD spend {money0(snap['mtd_total'])} of {money0(snap['budget_total'])}."

    subtitle = (
        f"{len(snap['stores'])} regional hubs across {len(snap.get('regions', []))} regions (650+ shop network) | "
        f"{total_bins} bins | {crit} urgent | {low} low | {sim_label}"
    )

    lowest_bins = sorted(
        [(st, min(st["bins"], key=lambda x: x["level"])) for st in snap["stores"]],
        key=lambda pair: pair[1]["level"],
    )
    gauge_pairs = lowest_bins[:6]
    gauges: list[float] = []
    gauge_tiles: list[dict[str, Any]] = []
    for idx, (st, b) in enumerate(gauge_pairs):
        lvl = round(float(b["level"]), 1)
        gauges.append(lvl)
        short_st = _store_short(st["name"])
        short_item = (
            b["item_name"]
            .replace("Barista Edition ", "")
            .replace("Organic ", "")
            .replace("Signature ", "")
        )
        tile_id = f"ov_tile_{idx}"
        col_id = f"ov_tile_col_{idx}"
        st_id = f"ov_tile_st_{idx}"
        sp_id = f"ov_tile_sp_{idx}"
        lbl_id = f"ov_tile_lbl_{idx}"
        gauge_tiles.extend(
            [
                {"id": tile_id, "component": "MaterialCard", "appearance": "outlined", "children": [col_id]},
                {"id": col_id, "component": "MaterialColumn", "align": "center", "children": [st_id, sp_id, lbl_id]},
                {"id": st_id, "component": "MaterialText", "text": _ascii_text(f"{short_st} ({round(lvl)}%)"), "usageHint": "caption"},
                {
                    "id": sp_id,
                    "component": "MaterialProgressSpinner",
                    "mode": "determinate",
                    "value": {"path": f"/gauges/{idx}"},
                    "diameter": 44,
                    "color": "warn" if b["level"] <= 15 else ("accent" if b["level"] <= 30 else "primary"),
                    "ariaLabel": _ascii_text(f"{short_st} {round(lvl)}% {short_item}"),
                },
                {"id": lbl_id, "component": "MaterialText", "text": _ascii_text(short_item), "usageHint": "caption"},
            ]
        )

    lowest_rows = []
    for st, b in lowest_bins[:8]:
        runway = "99+ h" if b["hours_left"] >= 99 else f"{b['hours_left']:.1f} h"
        lowest_rows.append({"store": _store_short(st["name"]), "region": st.get("region", "US West"), "bin": _ascii_text(b["item_name"]), "level": f"{b['level']:.1f}%", "runway": runway, "status": str(b["status"])})

    cold = sorted([b for b in snap["bins"] if b["category"] in ("milk", "concentrate")], key=lambda b: b["temp_c"], reverse=True)[:6]
    spend_rows = [
        {"region": reg["region"], "hubs": str(reg["hub_count"]), "mtd": money0(reg["mtd"]), "budget": money0(reg["budget"]), "used": f"{reg['pct_used']:.0f}%"}
        for reg in snap.get("regions", [])
    ]
    spend_rows.append({"region": "Fleet total", "hubs": str(len(snap["stores"])), "mtd": money0(snap["mtd_total"]), "budget": money0(snap["budget_total"]), "used": f"{used_pct}%"})

    po_rows = [
        {"po": str(p["po_number"]), "store": str(p["store_id"]), "item": _ascii_text(p["item_name"]), "qty": f"{p['quantity_kg']:.0f}", "status": str(p["status"]).replace("_", " ").title(), "eta": str(p["eta_delivery"])}
        for p in snap["pos"][:10]
    ]
    anom_rows = [
        {"store": str(a["store_id"]), "bin": str(a["bin_id"]), "severity": str(a["severity"]), "detail": _ascii_text(a["detail"])}
        for a in snap["anomalies"][:10]
    ]

    lowest_bin = min(snap["bins"], key=lambda x: x["level"])
    components: list[dict[str, Any]] = [
        {"id": "root", "component": "Canvas", "cardTitle": "Live Fleet Command Center", "cardDescription": _ascii_text(desc), "cardIcon": "space_dashboard", "autoOpen": True, "children": ["panel"]},
        {"id": "panel", "component": "MaterialColumn", "align": "stretch", "style": {"gap": "12px"}, "children": ["hdr", "kpis", "tabs", "div", "actions"]},
        {"id": "hdr", "component": "MaterialRow", "align": "center", "justify": "spaceBetween", "style": {"gap": "10px"}, "children": ["hdr_left", "fleet_menu"]},
        {"id": "hdr_left", "component": "MaterialRow", "align": "center", "style": {"gap": "10px"}, "children": ["hdr_icon", "hdr_col"]},
        {"id": "hdr_icon", "component": "MaterialIcon", "icon": "space_dashboard", "color": "warn" if crit else "primary"},
        {"id": "hdr_col", "component": "MaterialColumn", "children": ["hdr_title", "hdr_sub"]},
        {"id": "hdr_title", "component": "MaterialText", "text": "Live Fleet Command Center", "usageHint": "h2"},
        {"id": "hdr_sub", "component": "MaterialText", "text": _ascii_text(subtitle), "usageHint": "caption"},
        _cockpit_menu(theme_mode, bool(sim.get("manually_paused"))),
        {"id": "kpis", "component": "MaterialRow", "style": {"gap": "10px"}, "children": ["kpi_crit", "kpi_low", "kpi_ok", "kpi_spend"]},
        *_kpi_card("kpi_crit", "Reorder now (<=15%)", "kpi_crit_v", str(crit), "kpi_crit_l"),
        *_kpi_card("kpi_low", "Low (<=30%)", "kpi_low_v", str(low), "kpi_low_l"),
        *_kpi_card("kpi_ok", "Healthy bins", "kpi_ok_v", f"{healthy}/{total_bins}", "kpi_ok_l"),
        *_kpi_card("kpi_spend", "MTD spend", "kpi_spend_v", f"{money0(snap['mtd_total'])} ({used_pct}%)", "kpi_spend_l"),
        {"id": "tabs", "component": "MaterialTabs", "activeTab": {"path": "/activeTab"}, "tabs": [{"label": "Overview", "content": "tab_overview"}, {"label": "Cold Chain", "content": "tab_cold"}, {"label": "Spend", "content": "tab_spend"}, {"label": f"PO Log ({len(po_rows)})", "content": "tab_pos"}]},
        {"id": "tab_overview", "component": "MaterialColumn", "style": {"gap": "12px"}, "children": ["ov_gauges", "ov_chart", "ov_tbl"]},
        {"id": "ov_gauges", "component": "MaterialGridList", "cols": 3, "rowHeight": "138px", "gutterSize": "8px", "children": [f"ov_tile_{i}" for i in range(len(gauge_pairs))]},
        *gauge_tiles,
        {"id": "ov_chart", "component": "VegaChart", "height": 220, "spec": {"path": "/charts/fleet_bars"}},
        {"id": "ov_tbl", "component": "MaterialTable", "caption": "Lowest bin per hub (top 8)", "columns": [{"header": "Hub", "field": "store"}, {"header": "Region", "field": "region"}, {"header": "Lowest Bin", "field": "bin"}, {"header": "Level", "field": "level"}, {"header": "Runway", "field": "runway"}, {"header": "Status", "field": "status"}], "rows": {"path": "/lowest_rows"}},
        {"id": "tab_cold", "component": "MaterialColumn", "style": {"gap": "10px"}, "children": ["cold_hdr", *[f"cold_row_{i}" for i in range(len(cold))], "anom_hdr", "anom_body"]},
        {"id": "cold_hdr", "component": "MaterialText", "text": "Warmest refrigerated bins (5.0 C cap)", "usageHint": "subtitle1"},
        {"id": "anom_hdr", "component": "MaterialText", "text": "Equipment anomalies", "usageHint": "subtitle1"},
        {"id": "tab_spend", "component": "MaterialColumn", "style": {"gap": "12px"}, "children": ["sp_chart", "sp_tbl"]},
        {"id": "sp_chart", "component": "VegaChart", "height": 190, "spec": {"path": "/charts/budget_chart"}},
        {"id": "sp_tbl", "component": "MaterialTable", "caption": "Month-to-date spend by region", "columns": [{"header": "Region", "field": "region"}, {"header": "Hubs", "field": "hubs"}, {"header": "MTD", "field": "mtd"}, {"header": "Budget", "field": "budget"}, {"header": "Used", "field": "used"}], "rows": {"path": "/spend_rows"}},
        {"id": "tab_pos", "component": "MaterialColumn", "style": {"gap": "10px"}, "children": ["po_body"]},
        {"id": "div", "component": "MaterialDivider"},
        {"id": "actions", "component": "MaterialRow", "style": {"gap": "8px"}, "children": ["act_reorder", "act_theme", "act_brief", "act_maint"]},
        _btn("act_reorder", f"Reorder {lowest_bin['item_name']}", f"reorder_form_{lowest_bin['store_id']}_{lowest_bin['item_key']}", f"Reorder {lowest_bin['item_name']} for {lowest_bin['store']}", filled=True, icon="shopping_cart"),
        _btn("act_theme", "Dark Mode" if theme_mode == "light" else "Light Mode", "toggle_theme", "Toggle Light or Dark color mode", icon="dark_mode" if theme_mode == "light" else "light_mode"),
        _btn("act_brief", "Morning Brief", "view_morning_brief", "Show executive morning brief", icon="summarize"),
        _btn("act_maint", "Maintenance & SOPs", "view_maintenance", "Show preventive maintenance and equipment SOPs", icon="build_circle"),
    ]
    for i, b in enumerate(cold):
        components.append({"id": f"cold_row_{i}", "component": "MaterialColumn", "children": [f"cold_lbl_{i}", f"cold_bar_{i}"]})
        components.append({"id": f"cold_lbl_{i}", "component": "MaterialText", "text": _ascii_text(f"{_store_short(b['store'])}: {b['item_name']} - {b['temp_c']:.1f} C (max 5.0 C)"), "usageHint": "body2"})
        components.append({"id": f"cold_bar_{i}", "component": "MaterialProgressBar", "mode": "determinate", "value": min(100, round(b["temp_c"] * 10)), "color": "warn" if b["temp_c"] > 5.0 else "primary", "ariaLabel": _ascii_text(b["item_name"])})
    if anom_rows:
        components.append({"id": "anom_body", "component": "MaterialTable", "columns": [{"header": "Store", "field": "store"}, {"header": "Bin", "field": "bin"}, {"header": "Severity", "field": "severity"}, {"header": "Detail", "field": "detail"}], "rows": {"path": "/anom_rows"}})
    else:
        components.append({"id": "anom_body", "component": "MaterialText", "text": "No equipment anomalies - all sensors nominal.", "usageHint": "body2"})
    if po_rows:
        components.append({"id": "po_body", "component": "MaterialTable", "columns": [{"header": "PO #", "field": "po"}, {"header": "Store", "field": "store"}, {"header": "Item", "field": "item"}, {"header": "Qty", "field": "qty"}, {"header": "Status", "field": "status"}, {"header": "ETA", "field": "eta"}], "rows": {"path": "/po_rows"}})
    else:
        components.append({"id": "po_body", "component": "MaterialText", "text": "No purchase orders placed yet.", "usageHint": "body2"})

    data = {
        "activeTab": 0,
        "menuChoice": "",
        "gauges": gauges,
        "charts": {"fleet_bars": _fleet_bars_spec(snap, theme_mode), "budget_chart": _budget_chart_spec(snap, theme_mode)},
        "lowest_rows": lowest_rows,
        "spend_rows": spend_rows,
        "po_rows": po_rows,
        "anom_rows": anom_rows,
    }
    return assemble_surface(COCKPIT_SURFACE_ID, components, data, theme_mode=theme_mode)
