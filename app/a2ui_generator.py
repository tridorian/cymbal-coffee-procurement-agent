# Copyright 2026 Google LLC

"""Deterministic A2UI v0.9 card generator for the Cymbal Coffee agent.

Every card is built from the LIVE database snapshot (see ``app.a2ui_data``):
a healthy fleet renders nominal green cards, a stockout or warm chiller renders
warnings. Cards use the Gemini Enterprise composite catalog (Material
components, VegaChart, Stepper, Canvas) and the canonical 3-message v0.9 wire
format: ``createSurface`` (+theme), ``updateComponents``, ``updateDataModel``.

Public builders (surfaceId): ``build_fleet_inventory_card`` (fleet_inventory),
``build_visual_chart_card`` (visual_chart), ``build_consumption_analysis_card``
(consumption_analysis), ``build_budget_spend_card`` (budget_spend),
``build_reorder_form_card`` (reorder_form), ``build_po_confirmation_card``
(po_confirmation), ``build_delivery_tracking_card`` (delivery_tracking),
``build_equipment_diagnostic_card`` (equipment_diagnostic),
``build_notification_confirmed_card`` (notification_confirmed),
``build_capabilities_card`` (capabilities), ``build_store_not_found_card``
(store_not_found) and ``build_fleet_canvas_cockpit_card`` (fleet_command_center).
``route_action`` maps button clicks (action names) to cards and
``get_scenario_card`` maps free text to cards.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

from app.a2ui_cockpit import build_fleet_canvas_cockpit_card
from app.a2ui_config import _ascii_text, apply_vega_theme, assemble_surface
from app.a2ui_data import (
    CATEGORY_LABELS,
    build_snapshot,
    find_bin,
    find_region,
    find_store,
    get_monthly_spend_history,
    get_theme_mode,
    lowest_bin,
    money,
    money0,
    po_total,
    set_theme_mode,
)

logger = logging.getLogger(__name__)

SCHEMA_VEGA = "https://vega.github.io/schema/vega-lite/v5.json"
COLOR_OK = "#00897B"
COLOR_WARN = "#F9AB00"
COLOR_CRIT = "#D93025"
COLOR_TRACK = "#9AA0A6"
STATUS_COLOR = {"OPTIMAL": COLOR_OK, "WARNING": COLOR_WARN, "CRITICAL": COLOR_CRIT}
STATUS_UI_COLOR = {"OPTIMAL": "primary", "WARNING": "accent", "CRITICAL": "warn"}
STATUS_WORD = {"OPTIMAL": "OK", "WARNING": "LOW", "CRITICAL": "CRITICAL"}
EXPEDITED_LEAD_HOURS = 2.0
DEFAULT_CARRIER = "Pacific Express Courier"
DEFAULT_DRIVER = "Marcus V."

_TAB_INDEX = {"critical": 0, "beans": 1, "milk": 2, "stores": 3}


# ---------------------------------------------------------------------------
# Surface DSL
# ---------------------------------------------------------------------------
def _short(value: Any, limit: int = 40) -> str:
    text = str(_ascii_text(str(value)))
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _compact_item(name: str) -> str:
    """'Barista Edition Oat Milk' -> 'Oat Milk' for short button labels."""
    for prefix in ("Barista Edition ", "Organic ", "Artisanal ", "Signature ", "Single-Origin "):
        if name.startswith(prefix):
            name = name[len(prefix):]
    return _short(name, 20)


class _Surface:
    """Tiny flat-component builder for one A2UI v0.9 surface."""

    def __init__(self, surface_id: str) -> None:
        self.surface_id = surface_id
        self.components: list[dict[str, Any]] = []
        self.data: dict[str, Any] = {}

    def add(self, cid: str, component: str, **props: Any) -> str:
        self.components.append({"id": cid, "component": component, **props})
        return cid

    def text(self, cid: str, text: str, hint: str = "body", **kw: Any) -> str:
        return self.add(cid, "MaterialText", text=text, usageHint=hint, **kw)

    def icon(self, cid: str, icon: str, color: str = "primary") -> str:
        return self.add(cid, "MaterialIcon", icon=icon, color=color)

    def divider(self, cid: str) -> str:
        return self.add(cid, "MaterialDivider")

    def row(self, cid: str, children: list[str], justify: str = "start", **kw: Any) -> str:
        kw.setdefault("align", "center")
        return self.add(cid, "MaterialRow", children=children, justify=justify, **kw)

    def col(self, cid: str, children: list[str], align: str = "stretch", **kw: Any) -> str:
        return self.add(cid, "MaterialColumn", children=children, align=align, **kw)

    def badge(self, cid: str, text: str, color: str, icon: str = "notifications") -> str:
        self.icon(f"{cid}_icon", icon, color)
        return self.add(
            cid, "MaterialBadge", text=text, color=color, children=[f"{cid}_icon"],
            overlap=False, size="medium", position="above after",
        )

    def button(
        self,
        cid: str,
        label: str,
        name: str,
        prompt: str,
        *,
        icon: str | None = None,
        appearance: str = "filled",
        color: str = "primary",
        **context: Any,
    ) -> str:
        props: dict[str, Any] = {
            "label": label,
            "appearance": appearance,
            "color": color,
            "action": _event(name, prompt, **context),
        }
        if icon:
            props["leadingIcon"] = icon
        return self.add(cid, "MaterialButton", **props)

    def header(self, icon: str, icon_color: str, title: str, subtitle: str, badge: str | None = None,
               badge_color: str = "primary", extra: list[str] | None = None) -> list[str]:
        """Add title row + subtitle; return the ids (title row, subtitle)."""
        self.icon("hdr_icon", icon, icon_color)
        self.text("title", title, "h3")
        group = ["hdr_icon", "title"]
        self.row("title_group", group, "start")
        if badge is not None:
            self.badge("hdr_badge", badge, badge_color, "notifications_active" if badge_color == "warn" else "check_circle")
            self.row("hdr_row", ["title_group", "hdr_badge", *(extra or [])], "spaceBetween")
        else:
            self.row("hdr_row", ["title_group", *(extra or [])], "spaceBetween" if extra else "start")
        self.text("sub_txt", subtitle, "caption")
        return ["hdr_row", "sub_txt"]

    def card(self, children: list[str], appearance: str = "outlined") -> None:
        """Define the root MaterialCard (inserted first)."""
        self.components.insert(
            0,
            {"id": "root", "component": "MaterialCard", "appearance": appearance,
             "align": "stretch", "children": children},
        )

    def vega(self, cid: str, spec: dict[str, Any], height: int = 240) -> str:
        key = f"/charts/{cid}"
        self.data.setdefault("charts", {})[cid] = apply_vega_theme(spec, get_theme_mode())
        return self.add(cid, "VegaChart", height=height, spec={"path": key})

    def messages(self) -> list[dict[str, Any]]:
        return assemble_surface(self.surface_id, self.components, self.data)


def _event(name: str, prompt: str, **context: Any) -> dict[str, Any]:
    ctx: dict[str, Any] = {"prompt": prompt}
    ctx.update(context)
    return {"event": {"name": name, "context": ctx}}


def _status_overall(snap: dict[str, Any]) -> str:
    if snap["critical"]:
        return "CRITICAL"
    if snap["warning"]:
        return "WARNING"
    return "OPTIMAL"


def _header_style(status: str) -> tuple[str, str]:
    if status == "CRITICAL":
        return "warning", "warn"
    if status == "WARNING":
        return "info", "accent"
    return "check_circle", "primary"


def _attention_label(n_crit: int, n_low: int) -> str:
    """One definition for badge/tab: critical <= 15%, low <= 30%."""
    return f"Alerts ({n_low})"


def _fleet_counts(snap: dict[str, Any]) -> str:
    return (
        f"{len(snap['stores'])} stores, {len(snap['bins'])} bins - "
        f"{len(snap['critical'])} critical, {len(snap['warning'])} low"
    )


# ---------------------------------------------------------------------------
# Vega-Lite helpers (real objects in the data model)
# ---------------------------------------------------------------------------
def _status_scale(present: set[str] | None = None) -> dict[str, Any]:
    order = [("CRITICAL", COLOR_CRIT), ("WARNING", COLOR_WARN), ("OPTIMAL", COLOR_OK)]
    chosen = [(n, c) for n, c in order if present is None or n in present]
    return {"domain": [n for n, _ in chosen], "range": [c for _, c in chosen]}


def _level_bar_spec(title: str, rows: list[dict[str, Any]], height: int) -> dict[str, Any]:
    """Layered horizontal bars (level %) with dashed 15% critical + 30% low rules."""
    return {
        "$schema": SCHEMA_VEGA,
        "title": title,
        "height": height,
        "data": {"values": rows},
        "layer": [
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 3, "tooltip": True},
                "encoding": {
                    "y": {"field": "bin", "type": "nominal", "sort": {"field": "percent"}, "title": None},
                    "x": {
                        "field": "percent",
                        "type": "quantitative",
                        "scale": {"domain": [0, 100]},
                        "title": "Fill level (%)",
                    },
                    "color": {
                        "field": "status",
                        "type": "nominal",
                        "scale": _status_scale({r["status"] for r in rows}),
                        "legend": {"orient": "bottom", "title": None},
                    },
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 11},
                "encoding": {
                    "y": {"field": "bin", "type": "nominal", "sort": {"field": "percent"}},
                    "x": {"field": "percent", "type": "quantitative"},
                    "text": {"field": "percent", "type": "quantitative", "format": ".0f"},
                },
            },
            {
                "mark": {"type": "rule", "strokeDash": [6, 4], "color": COLOR_CRIT, "strokeWidth": 2},
                "encoding": {"x": {"datum": 15}},
            },
            {
                "mark": {"type": "rule", "strokeDash": [2, 3], "color": COLOR_WARN, "strokeWidth": 1.5},
                "encoding": {"x": {"datum": 30}},
            },
        ],
    }


# ---------------------------------------------------------------------------
# Card: fleet inventory
# ---------------------------------------------------------------------------
def _store_word(name: str) -> str:
    """'Downtown Flagship' -> 'Downtown' (short store tag for tight tiles)."""
    return name.split(" ")[0]


def _bin_tile(s: _Surface, idx: int, b: dict[str, Any]) -> str:
    sid = f"tile_{idx}"
    s.data.setdefault("gauges", {})[str(idx)] = b["level"]
    s.text(f"{sid}_name", f"{_compact_item(b['item_name'])} - {_store_word(b['store'])}", "caption")
    s.add(
        f"{sid}_gauge",
        "MaterialProgressSpinner",
        mode="determinate",
        value={"path": f"/gauges/{idx}"},
        diameter=56,
        color=STATUS_UI_COLOR[b["status"]],
        ariaLabel=f"{b['item_name']} at {b['level']:.1f} percent",
    )
    s.text(f"{sid}_pct", f"{b['level']:.1f}% {STATUS_WORD[b['status']]}", "subtitle2")
    s.button(
        f"{sid}_btn", "Reorder", f"reorder_form_{b['store_id']}_{b['item_key']}",
        f"Open the reorder form for {b['item_name']} at {b['store']}", appearance="outlined",
    )
    s.col(f"{sid}_col", [f"{sid}_name", f"{sid}_gauge", f"{sid}_pct", f"{sid}_btn"], "center")
    s.add(f"{sid}", "MaterialCard", appearance="outlined", children=[f"{sid}_col"])
    return sid


def _item_rows(snap: dict[str, Any], store: dict[str, Any] | None, categories: set[str]) -> list[dict[str, Any]]:
    """Rows for the Beans / Milk tabs: per item (fleet) or per bin (single store)."""
    rows: list[dict[str, Any]] = []
    if store:
        for b in store["bins"]:
            if b["category"] in categories:
                rows.append(
                    {
                        "name": b["item_name"],
                        "level": b["level"],
                        "status": b["status"],
                        "caption": f"{b['kg']:.1f} of {b['max_kg']:.0f} kg - about {min(b['hours_left'], 99):.1f} h left",
                        "store_id": b["store_id"],
                        "item_key": b["item_key"],
                    }
                )
        return sorted(rows, key=lambda r: r["level"])
    keys: dict[str, list[dict[str, Any]]] = {}
    for b in snap["bins"]:
        if b["category"] in categories:
            keys.setdefault(b["item_key"], []).append(b)
    for item_key, group in keys.items():
        low = min(group, key=lambda b: b["level"])
        round(sum(b["level"] for b in group) / len(group), 1)
        rows.append(
            {
                "name": low["item_name"],
                "level": low["level"],
                "status": low["status"],
                "caption": f"Lowest of {len(group)} stores: {low['store']}",
                "store_id": low["store_id"],
                "item_key": item_key,
            }
        )
    return sorted(rows, key=lambda r: r["level"])


def _rows_tab(s: _Surface, prefix: str, rows: list[dict[str, Any]], empty: str) -> str:
    ids: list[str] = []
    if not rows:
        s.text(f"{prefix}_empty", empty, "body")
        ids.append(f"{prefix}_empty")
    for i, r in enumerate(rows):
        pid = f"{prefix}_{i}"
        s.text(f"{pid}_name", _short(r["name"], 30), "body")
        s.text(f"{pid}_pct", f"{r['level']:.1f}%", "subtitle2")
        s.row(f"{pid}_head", [f"{pid}_name", f"{pid}_pct"], "spaceBetween")
        s.add(
            f"{pid}_bar",
            "MaterialProgressBar",
            mode="determinate",
            value=r["level"],
            color=STATUS_UI_COLOR[r["status"]],
            ariaLabel=f"{r['name']} {r['level']:.1f} percent",
        )
        s.text(f"{pid}_cap", r["caption"], "caption")
        s.col(f"{pid}", [f"{pid}_head", f"{pid}_bar", f"{pid}_cap"])
        ids.append(pid)
    return s.col(prefix, ids)


def _add_fleet_menu(
    s: _Surface,
    snap: dict[str, Any],
    *,
    theme_mode: str = "dark",
    include_stores: bool = False,
) -> str:
    """Attach the shared quick-switch MaterialMenu (including Light/Dark & Sim toggle)."""
    s.data["menuChoice"] = ""
    sim = snap.get("simulation") or {}
    sim_paused = bool(sim.get("manually_paused"))
    options: list[dict[str, str]] = [
        {"label": "Switch to Dark mode" if theme_mode == "light" else "Switch to Light mode", "value": "toggle_theme"},
        {"label": "Executive Morning Brief", "value": "morning_brief"},
        {"label": "Fleet Inventory", "value": "fleet"},
        {"label": "Command Center", "value": "cockpit"},
        {"label": "Spend vs Budget", "value": "budget"},
        {"label": "Store Onboarding", "value": "onboarding"},
        {"label": "Supplier SLA & Margin", "value": "supplier_sla"},
        {"label": "Preventive Maintenance", "value": "maintenance"},
        {"label": "Subscription Churn Risk", "value": "churn"},
        {"label": "Equipment SOPs (Compliance)", "value": "compliance_sops"},
        {"label": "Resume Live Sim" if sim_paused else "Pause Live Sim", "value": "toggle_sim"},
        {"label": "What can you do?", "value": "help"},
    ]
    if include_stores:
        options = [
            options[0],
            {"label": "All stores", "value": "store:all"},
            *[{"label": _short(st["name"], 26), "value": f"store:{st['store_id']}"} for st in snap["stores"][:6]],
            *options[1:],
        ]
    return s.add(
        "fleet_menu",
        "MaterialMenu",
        icon="more_vert",
        ariaLabel="Switch view, toggle Light/Dark mode, or control simulation",
        value={"path": "/menuChoice"},
        options=options,
        action=_event("fleet_menu", "Open another fleet view", choice={"path": "/menuChoice"}),
    )


def _add_sim_standby_banner(s: _Surface, snap: dict[str, Any]) -> list[str]:
    """Show a compact warning + Resume button only when the presenter paused live sim."""
    sim = snap.get("simulation") or {}
    if not sim.get("manually_paused"):
        return []
    dash_url = str(sim.get("dashboard_url") or "").strip()
    msg = "Live coffee-sales simulation is paused."
    if dash_url:
        msg += f" Control panel: {dash_url}"
    s.icon("sim_warn_icon", "pause_circle", "accent")
    s.text("sim_warn_txt", msg, "caption")
    s.button(
        "sim_resume_btn",
        "Resume Live Sim",
        "resume_sim",
        "Resume live coffee-sales simulation",
        appearance="outlined",
        color="accent",
    )
    s.row("sim_banner", ["sim_warn_icon", "sim_warn_txt", "sim_resume_btn"], "spaceBetween")
    return ["sim_banner"]


def build_fleet_inventory_card(
    store: str | None = None,
    tab: str = "critical",
    region: str | None = None,
) -> list[dict[str, Any]]:
    """Fleet inventory: KPIs, circular gauges, tabs (Critical/Beans/Milk/By Store)."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    scope = find_store(snap, store) if store and store != "all" else None
    reg_scope = find_region(region) if region and not scope else None
    if scope:
        bins = scope["bins"]
    elif reg_scope:
        bins = [b for b in snap["bins"] if b.get("region") == reg_scope]
    else:
        bins = snap["bins"]
    low = sorted((b for b in bins if b["status"] != "OPTIMAL"), key=lambda b: b["level"])
    crit = [b for b in low if b["status"] == "CRITICAL"]
    status = "CRITICAL" if crit else ("WARNING" if low else "OPTIMAL")
    icon, icon_color = _header_style(status)
    scope_name = scope["label"] if scope else (reg_scope or "Fleet")
    s = _Surface("fleet_inventory")
    if status == "OPTIMAL":
        subtitle = f"All {len(bins)} bins above 30% across {len(snap['stores'])} hubs (4 regions) - nothing needs action."
    else:
        subtitle = (
            f"{len(crit)} critical, {len(low) - len(crit)} low of "
            f"{len(bins)} bins. Lowest: {low[0]['item_name']} at {low[0]['store']} "
            f"({low[0]['level']:.1f}%)."
        )
    _add_fleet_menu(s, snap, theme_mode=theme_mode, include_stores=True)
    s.header(
        icon, icon_color, f"{scope_name} Inventory",
        subtitle,
        badge=str(len(low)) if low else "OK",
        badge_color="warn" if crit else ("accent" if low else "primary"),
        extra=["fleet_menu"],
    )
    banner_ids = _add_sim_standby_banner(s, snap)

    # KPI strip
    healthy = len(bins) - len(low)
    kpis = [
        ("crit", str(len(crit)), "Critical" if crit else "Urgent"),
        ("low", str(len(low) - len(crit)), "Low"),
        ("ok", f"{healthy}/{len(bins)}", "Healthy bins"),
    ]
    kpi_ids = []
    for key, val, label in kpis:
        s.text(f"kpi_{key}_v", val, "h3")
        s.text(f"kpi_{key}_l", label, "caption")
        s.col(f"kpi_{key}", [f"kpi_{key}_v", f"kpi_{key}_l"], "center")
        kpi_ids.append(f"kpi_{key}")
    s.row("kpi_row", kpi_ids, "spaceAround")

    target = low[0] if low else None
    s.data["storeFilter"] = scope["store_id"] if scope else "all"

    # Tabs
    s.data["activeTab"] = _TAB_INDEX.get(tab, 0)
    if low:
        tiles = [_bin_tile(s, i, b) for i, b in enumerate(low[:4])]
        s.add("low_grid", "MaterialGridList", cols=2, rowHeight="236px", children=tiles)
        tab_low = "low_grid"
    else:
        s.icon("ok_icon", "check_circle", "primary")
        s.text("ok_txt", f"All {len(bins)} bins are above 30%. Nothing is running low right now.", "body")
        s.row("ok_row", ["ok_icon", "ok_txt"], "start")
        tab_low = "ok_row"
    s.data.setdefault("gauges", {})
    beans = _rows_tab(s, "beans", _item_rows(snap, scope, {"beans"})[:8], "No bean bins reported.")
    milk = _rows_tab(s, "milk", _item_rows(snap, scope, {"milk"})[:8], "No milk bins reported.")
    if scope:
        store_rows = [
            {
                "name": b["item_name"], "level": b["level"], "status": b["status"],
                "caption": f"{CATEGORY_LABELS.get(b['category'], b['category'])} - {b['temp_c']:.1f} C",
            }
            for b in sorted(scope["bins"], key=lambda b: b["level"])
        ]
    else:
        store_rows = [
            {
                "name": st["name"], "level": st["min_level"], "status": st["status"],
                "caption": (
                    f"{st.get('region', 'US West')} - Lowest {lowest_bin(st)['item_name']} - MTD "
                    f"{money0(st['mtd'])}/{money0(st['budget'])}"
                ),
            }
            for st in snap["stores"]
        ]
    by_store = _rows_tab(s, "stores", store_rows, "No stores reported.")
    n_low = len(low)
    s.add(
        "tabs",
        "MaterialTabs",
        ariaLabel="Inventory views",
        activeTab={"path": "/activeTab"},
        tabs=[
            {"label": _attention_label(len(crit), n_low), "content": tab_low},
            {"label": "Beans", "content": beans},
            {"label": "Milk", "content": milk},
            {"label": f"Hubs ({len(snap['stores'])})", "content": by_store},
        ],
    )

    # Actions (max two; everything else lives in the header menu)
    s.divider("div_actions")
    if target:
        s.button(
            "btn_primary", f"Reorder {_compact_item(target['item_name'])}",
            f"reorder_form_{target['store_id']}_{target['item_key']}",
            f"Open the reorder form for {target['item_name']} at {target['store']}",
            icon="shopping_cart",
        )
        s.button(
            "btn_analyze", "Burn rate",
            f"analyze_{target['store_id']}_{target['item_key']}",
            f"Analyze consumption for {target['item_name']} at {target['store']}",
            icon="trending_down", appearance="outlined",
        )
        s.row("actions_a", ["btn_primary", "btn_analyze"], "start")
    else:
        s.button("btn_primary", "Open Command Center", "open_canvas_fleet",
                 "Open the full fleet command center", icon="space_dashboard")
        s.row("actions_a", ["btn_primary"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "kpi_row", "tabs", "div_actions", "actions_a"])
    return s.messages()


# ---------------------------------------------------------------------------
# Card: visual chart
# ---------------------------------------------------------------------------
def build_visual_chart_card(store: str | None = "Downtown Flagship") -> list[dict[str, Any]]:
    """Layered horizontal bar chart of fill levels (GE-compatible, zero xOffset inside layer)."""
    snap = build_snapshot()
    scope = find_store(snap, store) if store and store != "all" else None
    s = _Surface("visual_chart")
    if scope is None:
        rows = []
        for st in sorted(snap["stores"], key=lambda x: x["min_level"])[:12]:
            low_bin = lowest_bin(st)
            if low_bin:
                rows.append({
                    "bin": _short(f"{st['name']} ({_compact_item(low_bin['item_name'])})", 32),
                    "percent": low_bin["level"],
                    "status": low_bin["status"],
                })
        title = "Lowest bin fill level across regional hubs (%)"
        bins = snap["bins"]
    else:
        rows = [
            {"bin": _short(b["item_name"], 28), "percent": b["level"], "status": b["status"]}
            for b in scope["bins"]
        ]
        title = f"{scope['name']} - fill levels"
        bins = scope["bins"]
    low = sorted((b for b in bins if b["status"] != "OPTIMAL"), key=lambda b: b["level"])
    status = "CRITICAL" if any(b["status"] == "CRITICAL" for b in low) else ("WARNING" if low else "OPTIMAL")
    icon, color = _header_style(status)
    sub = (
        f"{len(low)} of {len(bins)} bins at or below 30%. Lowest: {low[0]['item_name']} "
        f"at {low[0]['store']} ({low[0]['level']:.1f}%)."
        if low
        else f"All {len(bins)} bins are above 30%. Nothing is near the 15% reorder line."
    )
    _add_fleet_menu(s, snap, theme_mode=get_theme_mode())
    s.header(icon, color, "Stock Level Chart", sub, extra=["fleet_menu"])
    s.vega("level_chart", _level_bar_spec(title, rows, max(200, 28 * len(rows))), height=max(220, 30 * len(rows)))
    s.text("legend_txt", "Red dashed line = 15% (reorder now), dotted amber line = 30% (running low).", "caption")
    s.divider("div_actions")
    if low:
        t = low[0]
        s.button("btn_primary", f"Reorder {_compact_item(t['item_name'])}",
                 f"reorder_form_{t['store_id']}_{t['item_key']}",
                 f"Open the reorder form for {t['item_name']} at {t['store']}", icon="shopping_cart")
    else:
        s.button("btn_primary", "Open Command Center", "open_canvas_fleet",
                 "Open the full fleet command center", icon="space_dashboard")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", icon="inventory_2",
             appearance="outlined")
    s.row("actions_row", ["btn_primary", "btn_fleet"], "start")
    s.card(["hdr_row", "sub_txt", "level_chart", "legend_txt", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# Card: consumption analysis (depletion forecast)
# ---------------------------------------------------------------------------
def build_consumption_analysis_card(
    store: str = "Downtown Flagship",
    item: str = "Barista Edition Oat Milk",
) -> list[dict[str, Any]]:
    """Depletion forecast (24h) VegaChart + burn-rate table from live bin data."""
    snap = build_snapshot()
    fleet_mode = (store or "").lower() in ("all", "fleet", "")
    st = None if fleet_mode else (find_store(snap, store) or snap["stores"][0])
    pool = snap["bins"] if fleet_mode else st["bins"]
    focus = None
    if item and not _is_generic(item):
        scope_stores = snap["stores"] if fleet_mode else [st]
        matches = [b for x in scope_stores for b in [find_bin(x, item)] if b]
        focus = min(matches, key=lambda b: b["level"]) if matches else None
    if focus is None:
        focus = min(pool, key=lambda b: b["hours_left"])
    ranked = sorted(pool, key=lambda b: b["hours_left"])
    chosen = [focus, *[b for b in ranked if b is not focus][:2]]
    horizon = 24
    series = []

    def _label(b: dict[str, Any]) -> str:
        base = _compact_item(b["item_name"])
        return f"{base} - {_store_word(b['store'])}" if fleet_mode else base

    for b in chosen:
        for h in range(0, horizon + 1, 1):
            pct = max(0.0, (b["kg"] - b["rate_kg_h"] * h) / b["max_kg"] * 100.0)
            series.append({"hour": h, "percent": round(pct, 1), "item": _label(b)})
    spec = {
        "$schema": SCHEMA_VEGA,
        "title": "Fleet - 24h forecast" if fleet_mode else f"{_short(st['name'], 22)} - 24h forecast",
        "data": {"values": series},
        "layer": [
            {
                "mark": {"type": "line", "strokeWidth": 3, "tooltip": True},
                "encoding": {
                    "x": {"field": "hour", "type": "quantitative", "title": "Hours from now",
                          "scale": {"domain": [0, horizon]}},
                    "y": {"field": "percent", "type": "quantitative", "title": "Level (%)",
                          "scale": {"domain": [0, 100]}},
                    "color": {"field": "item", "type": "nominal", "legend": {"orient": "bottom", "title": None}},
                },
            },
            {
                "mark": {"type": "rule", "strokeDash": [6, 4], "color": COLOR_CRIT, "strokeWidth": 2},
                "encoding": {"y": {"datum": 15}},
            },
        ],
    }
    hours = focus["hours_left"]
    status = focus["status"]
    icon, color = _header_style(status)
    low_line_h = max(0.0, (focus["kg"] - 0.3 * focus["max_kg"]) / focus["rate_kg_h"]) if focus["rate_kg_h"] > 0 else 999.0
    reorder_by = low_line_h - EXPEDITED_LEAD_HOURS
    s = _Surface("consumption_analysis")
    scope_label = st["label"] if st else focus["store"]
    sub = (
        f"{focus['item_name']} at {scope_label}: {focus['level']:.1f}% ({focus['kg']:.1f} kg), burning "
        f"{focus['rate_kg_h']:.1f} kg/h - about {min(hours, 99):.1f} h until empty."
    )
    s.header(icon, color, "Consumption Analysis", sub)
    s.vega("depletion_chart", spec, height=240)
    s.text("chart_note", "Red dashed line = 15% reorder line.", "caption")
    rows = [
        {
            "item": _label(b),
            "level": f"{b['level']:.1f}%",
            "burn": f"{b['rate_kg_h']:.1f} kg/h",
            "left": f"{b['hours_left']:.1f} h" if b["hours_left"] < 99 else ">99 h",
        }
        for b in ranked[:3]
    ]
    s.add(
        "burn_table",
        "MaterialTable",
        caption=f"Burn rates - {st['name'] if st else 'fleet'} (shortest runway first)",
        columns=[
            {"header": "Item", "field": "item"}, {"header": "Level", "field": "level"},
            {"header": "Runway", "field": "left"},
        ],
        rows=rows,
    )
    need = max(1.0, round(focus["max_kg"] - focus["kg"], 1))
    if focus["status"] != "OPTIMAL":
        rec = f"Recommendation: reorder about {need:.1f} kg now (expedited lead time {EXPEDITED_LEAD_HOURS:.0f} h)."
    elif reorder_by <= 8:
        rec = (
            f"Recommendation: place an expedited order within about {max(reorder_by, 0.0):.1f} h "
            f"to stay above the low-stock line (lead time {EXPEDITED_LEAD_HOURS:.0f} h)."
        )
    else:
        rec = "Recommendation: no action needed now - stock covers the next shift."
    s.text("rec_txt", rec, "body")
    s.divider("div_actions")
    if focus["status"] != "OPTIMAL" or reorder_by <= 8:
        s.button("btn_primary", f"Reorder {_compact_item(focus['item_name'])}", f"reorder_form_{focus['store_id']}_{focus['item_key']}",
                 f"Open the reorder form for {focus['item_name']} at {focus['store']}", icon="shopping_cart")
    else:
        s.button("btn_primary", "Open Command Center", "open_canvas_fleet",
                 "Open the full fleet command center", icon="space_dashboard")
    s.button("btn_chart", "Stock chart", f"chart_{st['store_id'] if st else 'all'}", f"Show stock chart for {st['name'] if st else 'the fleet'}",
             icon="bar_chart", appearance="outlined")
    s.row("actions_row", ["btn_primary", "btn_chart"], "start")
    s.card(["hdr_row", "sub_txt", "depletion_chart", "chart_note", "burn_table", "rec_txt", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# Card: budget vs spend
# ---------------------------------------------------------------------------
def build_budget_spend_card(
    region: str | None = None,
) -> list[dict[str, Any]]:
    """MTD spend vs monthly budget by region, 6-month historical trend, and all 12 hubs."""
    snap = build_snapshot()
    theme_mode = get_theme_mode()
    reg_scope = find_region(region) if region else None
    stores = [s for s in snap["stores"] if not reg_scope or s["region"] == reg_scope]
    total_b = round(sum(st["budget"] for st in stores), 2)
    total_m = round(sum(st["mtd"] for st in stores), 2)
    pct = round(100.0 * total_m / total_b, 1) if total_b else 0.0
    over = sorted([st for st in stores if st["pct_used"] >= 80.0], key=lambda x: x["pct_used"], reverse=True)
    status = "WARNING" if over else "OPTIMAL"
    icon, color = _header_style(status)
    s = _Surface("budget_spend")
    if over:
        sub = (
            f"Fleet MTD {money0(total_m)} of {money0(total_b)} ({pct:.0f}%). "
            f"{over[0]['name']} is at {over[0]['pct_used']:.0f}% of budget."
        )
    else:
        sub = f"Fleet MTD {money0(total_m)} of {money0(total_b)} budget ({pct:.0f}%). All hubs within budget."
    _add_fleet_menu(s, snap, theme_mode=theme_mode)
    s.header(icon, color, "Spend vs Budget", sub, extra=["fleet_menu"])
    banner_ids = _add_sim_standby_banner(s, snap)

    reg_values = [
        {
            "region": r["region"],
            "budget": r["budget"],
            "mtd": r["mtd"],
            "label": f"{r['pct_used']:.0f}%",
            "state": "over" if r["pct_used"] > 100 else ("near" if r["pct_used"] >= 80 else "ok"),
        }
        for r in snap.get("regions", [])
    ]
    reg_spec = {
        "$schema": SCHEMA_VEGA,
        "title": "MTD spend vs budget by region (USD)",
        "data": {"values": reg_values},
        "encoding": {"y": {"field": "region", "type": "nominal", "title": None, "sort": "-x"}},
        "layer": [
            {
                "mark": {"type": "bar", "color": COLOR_TRACK, "opacity": 0.35, "cornerRadiusEnd": 3},
                "encoding": {"x": {"field": "budget", "type": "quantitative", "title": "USD"}},
            },
            {
                "mark": {"type": "bar", "cornerRadiusEnd": 3, "size": 16, "tooltip": True},
                "encoding": {
                    "x": {"field": "mtd", "type": "quantitative"},
                    "color": {"field": "state", "type": "nominal", "legend": None,
                              "scale": {"domain": ["over", "near", "ok"], "range": [COLOR_CRIT, COLOR_WARN, COLOR_OK]}},
                },
            },
            {
                "mark": {"type": "text", "align": "left", "dx": 4, "fontSize": 11},
                "encoding": {
                    "x": {"field": "mtd", "type": "quantitative"},
                    "text": {"field": "label", "type": "nominal"},
                },
            },
        ],
    }
    s.vega("spend_chart", reg_spec, height=190)
    s.text("legend_txt", "Grey = monthly budget, colored bar = spend to date (amber from 80%, red over 100%).", "caption")

    reg_rows = [
        {
            "region": r["region"],
            "hubs": str(r["hub_count"]),
            "mtd": money0(r["mtd"]),
            "budget": money0(r["budget"]),
            "used": f"{r['pct_used']:.0f}%",
        }
        for r in snap.get("regions", [])
    ]
    reg_rows.append({
        "region": "Fleet total",
        "hubs": str(len(snap["stores"])),
        "mtd": money0(total_m),
        "budget": money0(total_b),
        "used": f"{pct:.0f}%",
    })
    s.add(
        "reg_table",
        "MaterialTable",
        caption="Spend by region",
        columns=[
            {"header": "Region", "field": "region"}, {"header": "Hubs", "field": "hubs"},
            {"header": "MTD", "field": "mtd"}, {"header": "Budget", "field": "budget"},
            {"header": "Used", "field": "used"},
        ],
        rows=reg_rows,
    )
    s.col("tab_region", ["spend_chart", "legend_txt", "reg_table"])

    hist = get_monthly_spend_history(reg_scope)
    hist_values = [
        {
            "month": h["month"][:3],
            "region": h["region"],
            "spend": h["spend_usd"],
            "order": h["month_order"],
        }
        for h in hist
    ]
    hist_spec = {
        "$schema": SCHEMA_VEGA,
        "title": "6-Month regional procurement spend (USD)",
        "data": {"values": hist_values},
        "mark": {"type": "line", "point": True, "tooltip": True},
        "encoding": {
            "x": {"field": "month", "type": "nominal", "sort": {"field": "order"}, "title": None},
            "y": {"field": "spend", "type": "quantitative", "title": "Spend (USD)"},
            "color": {"field": "region", "type": "nominal", "legend": {"orient": "bottom", "title": None}},
        },
    }
    s.vega("hist_chart", hist_spec, height=220)
    s.col("tab_history", ["hist_chart"])

    rows = [
        {
            "store": st["name"], "region": st["region"], "mtd": money0(st["mtd"]),
            "budget": money0(st["budget"]), "used": f"{st['pct_used']:.0f}%",
        }
        for st in stores
    ]
    s.add(
        "spend_table",
        "MaterialTable",
        caption=f"All {len(stores)} regional hubs",
        columns=[
            {"header": "Hub", "field": "store"}, {"header": "Region", "field": "region"},
            {"header": "MTD", "field": "mtd"}, {"header": "Budget", "field": "budget"},
            {"header": "Used", "field": "used"},
        ],
        rows=rows,
    )
    s.col("tab_hubs", ["spend_table"])

    s.data["activeTab"] = 0
    s.add(
        "spend_tabs",
        "MaterialTabs",
        activeTab={"path": "/activeTab"},
        tabs=[
            {"label": "By Region (4)", "content": "tab_region"},
            {"label": "6-Month Trend", "content": "tab_history"},
            {"label": f"All {len(stores)} Hubs", "content": "tab_hubs"},
        ],
    )
    s.divider("div_actions")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", icon="inventory_2")
    s.button("btn_cockpit", "Command Center", "open_canvas_fleet", "Open the full fleet command center",
             icon="space_dashboard", appearance="outlined")
    s.row("actions_row", ["btn_fleet", "btn_cockpit"], "start")
    s.card(["hdr_row", "sub_txt", *banner_ids, "spend_tabs", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# Card: reorder form
# ---------------------------------------------------------------------------
def build_reorder_form_card(
    store: str | None = None,
    item: str | None = None,
    qty: float | None = None,
    expedited: bool | None = None,
) -> list[dict[str, Any]]:
    """Interactive PO form (MaterialSelect + Slider + SlideToggle + submit)."""
    snap = build_snapshot()
    st = find_store(snap, store) if store else None
    if st is None:
        if store and store != "all" and not _is_generic(store):
            return build_store_not_found_card(store)
        low = snap["low"][0] if snap["low"] else None
        st = next((x for x in snap["stores"] if low and x["store_id"] == low["store_id"]), snap["stores"][0])
    b = find_bin(st, item) if item else None
    if b is None:
        b = lowest_bin(st)
    default_qty = qty if qty and qty > 0 else max(1.0, round((b["max_kg"] - b["kg"]) * 2) / 2)
    default_qty = round(min(default_qty, b["max_kg"]) * 2) / 2 or 1.0
    default_exp = bool(expedited) if expedited is not None else b["status"] != "OPTIMAL"
    s = _Surface("reorder_form")
    s.data["form"] = {"item": b["item_key"], "qty": default_qty, "expedited": default_exp}
    status = b["status"]
    icon, color = _header_style(status)
    s.header(
        icon if status != "OPTIMAL" else "shopping_cart",
        color,
        f"Reorder - {st['label']}",
        f"{b['item_name']} is at {b['level']:.1f}% ({b['kg']:.1f} of {b['max_kg']:.0f} kg). "
        f"Runs out in about {min(b['hours_left'], 99):.1f} h.",
    )
    s.add(
        "item_select", "MaterialSelect", label="Item", ariaLabel="Item to reorder",
        value={"path": "/form/item"},
        options=[
            {"label": f"{_short(x['item_name'], 30)} ({x['level']:.1f}%)", "value": x["item_key"]}
            for x in sorted(st["bins"], key=lambda x: x["level"])
        ],
    )
    s.text("qty_label", f"Quantity (kg) - suggested {default_qty:.1f} kg to refill", "body")
    s.add("qty_slider", "MaterialSlider", min=1, max=b["max_kg"], step=0.5,
          value={"path": "/form/qty"}, color="primary", ariaLabel="Quantity in kilograms")
    s.add("exp_toggle", "MaterialSlideToggle", label="Expedited delivery (about 2 hours)",
          checked={"path": "/form/expedited"}, color="primary")
    est = round(default_qty * b["price"], 2)
    s.text("est_txt", f"Estimated total at the suggested quantity: {money(est)} ({money(b['price'])} per kg, {_short(b['supplier'], 34)})", "body")
    s.divider("div_actions")
    s.button(
        "btn_submit", "Place order", f"submit_po_{st['store_id']}_{b['item_key']}",
        f"Place purchase order for {b['item_name']} at {st['name']}", icon="shopping_cart",
        store=st["store_id"], item={"path": "/form/item"}, qty={"path": "/form/qty"},
        expedited={"path": "/form/expedited"},
    )
    s.button("btn_cancel", "Cancel", "view_fleet", "Show fleet inventory", appearance="outlined")
    s.row("actions_row", ["btn_submit", "btn_cancel"], "start")
    s.card(["hdr_row", "sub_txt", "item_select", "qty_label", "qty_slider", "exp_toggle", "est_txt",
            "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# Cards backed by purchase orders
# ---------------------------------------------------------------------------
def _find_po(snap: dict[str, Any], po_num: str | None) -> dict[str, Any] | None:
    pos = snap["pos"]
    if po_num:
        for po in pos:
            if po["po_number"] == po_num:
                return po
        return None
    return pos[0] if pos else None


def _store_name_for(snap: dict[str, Any], store_id: str) -> str:
    st = find_store(snap, store_id)
    return st["name"] if st else store_id


def _no_po_card(surface_id: str, title: str, snap: dict[str, Any], po_num: str | None) -> list[dict[str, Any]]:
    s = _Surface(surface_id)
    sub = (
        f"No purchase order {po_num} exists in the system."
        if po_num
        else (
            "No open deliveries right now - no purchase orders have been placed yet."
            if surface_id == "delivery_tracking"
            else "No purchase orders have been placed yet."
        )
    )
    s.header("info", "accent", title, _short(sub, 120))
    s.text("hint_txt", "Open the reorder form to place one for any low bin.", "body")
    s.divider("div_actions")
    target = snap["low"][0] if snap["low"] else lowest_bin(snap["stores"][0])
    s.button("btn_primary", "Reorder form", f"reorder_form_{target['store_id']}_{target['item_key']}",
             f"Open the reorder form for {target['item_name']} at {target['store']}", icon="shopping_cart")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", appearance="outlined")
    s.row("actions_row", ["btn_primary", "btn_fleet"], "start")
    s.card(["hdr_row", "sub_txt", "hint_txt", "div_actions", "actions_row"])
    return s.messages()


def build_po_confirmation_card(
    po_num: str | None = None,
    item: str | None = None,
    qty: str | None = None,
    cost: str | None = None,
    store: str | None = None,
    supplier: str | None = None,
) -> list[dict[str, Any]]:
    """Purchase order confirmation read from the persisted PO (latest by default).

    Explicit ``item``/``qty``/``cost``/``store``/``supplier`` override the DB row.
    """
    snap = build_snapshot()
    po = _find_po(snap, po_num)
    if po is None and not (po_num and item):
        return _no_po_card("po_confirmation", "Purchase Order", snap, po_num)
    po = po or {}
    number = po.get("po_number") or po_num
    store_name = store or _store_name_for(snap, po.get("store_id", ""))
    item_name = item or po.get("item_name", "Item")
    qty_txt = qty or f"{float(po.get('quantity_kg', 0)):.1f} kg"
    total = cost or money(po_total(po))
    s = _Surface("po_confirmation")
    s.header("check_circle", "primary", "Purchase Order Confirmed",
             f"Order {number} - {str(po.get('urgency', 'EXPEDITED')).title()} - {str(po.get('status', 'CONFIRMED')).replace('_', ' ').title()}")
    s.add(
        "po_table", "MaterialTable", caption="Purchase Order Summary",
        columns=[{"header": "Detail", "field": "detail"}, {"header": "Value", "field": "val"}],
        rows=[
            {"detail": "Item", "val": f"{item_name} ({qty_txt})"},
            {"detail": "Total Cost", "val": total},
            {"detail": "Destination", "val": store_name},
            {"detail": "Supplier", "val": supplier or po.get("supplier", "Supplier")},
            {"detail": "ETA", "val": str(po.get("eta_delivery", "Pending"))},
        ],
    )
    s.divider("div_actions")
    s.button("btn_track", "Track delivery", f"track_po_{number}", f"Track delivery for {number}", icon="local_shipping")
    st = find_store(snap, po.get("store_id") or store_name)
    s.button("btn_notify", "Notify manager", f"notify_{st['store_id'] if st else 'all'}_{number}",
             f"Notify the store manager about {number}", icon="mark_email_read", appearance="outlined")
    s.row("actions_row", ["btn_track", "btn_notify"], "start")
    s.card(["hdr_row", "sub_txt", "po_table", "div_actions", "actions_row"])
    return s.messages()


def build_delivery_tracking_card(
    po_num: str | None = None,
    store: str | None = None,
    item: str | None = None,
    eta: str | None = None,
    carrier: str = DEFAULT_CARRIER,
    driver: str = DEFAULT_DRIVER,
) -> list[dict[str, Any]]:
    """Delivery tracking Stepper for a persisted PO (latest by default)."""
    snap = build_snapshot()
    po = _find_po(snap, po_num)
    if po is None and not (po_num and (item or store)):
        return _no_po_card("delivery_tracking", "Delivery Tracking", snap, po_num)
    po = po or {}
    number = po.get("po_number") or po_num
    store_name = store or _store_name_for(snap, po.get("store_id", ""))
    item_name = item or po.get("item_name", "Item")
    eta_txt = eta or str(po.get("eta_delivery", "Pending"))
    status = str(po.get("status", "")).upper()
    delivered = "DELIVER" in status
    steps = [
        {"title": "Order placed", "helpText": str(po.get("created_at", "Recorded")), "status": "completed"},
        {"title": "Supplier confirmed", "helpText": str(po.get("supplier", carrier)), "status": "completed"},
        {"title": "In transit", "helpText": f"{carrier} - driver {driver}",
         "status": "completed" if delivered else "in_progress"},
        {"title": "Delivered", "helpText": f"ETA {eta_txt}", "status": "completed" if delivered else "pending"},
    ]
    s = _Surface("delivery_tracking")
    s.header("local_shipping", "primary", "Delivery Tracking",
             f"{number} to {store_name} - {'Delivered' if delivered else 'In transit'} - ETA {eta_txt}")
    s.add("delivery_stepper", "Stepper", activeStep=3 if delivered else 2, steps=steps)
    s.add(
        "delivery_table", "MaterialTable", caption="Shipment details",
        columns=[{"header": "Detail", "field": "detail"}, {"header": "Value", "field": "val"}],
        rows=[
            {"detail": "PO", "val": str(number)},
            {"detail": "Item", "val": item_name},
            {"detail": "Carrier", "val": carrier},
            {"detail": "Driver", "val": driver},
            {"detail": "ETA", "val": eta_txt},
        ],
    )
    s.divider("div_actions")
    st = find_store(snap, po.get("store_id") or store_name)
    s.button("btn_notify", "Notify manager", f"notify_{st['store_id'] if st else 'all'}_{number}",
             f"Notify the store manager about {number}", icon="mark_email_read")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", appearance="outlined")
    s.row("actions_row", ["btn_notify", "btn_fleet"], "start")
    s.card(["hdr_row", "sub_txt", "delivery_stepper", "delivery_table", "div_actions", "actions_row"])
    return s.messages()


def build_notification_confirmed_card(
    store: str | None = None,
    manager: str | None = None,
    po_num: str | None = None,
    items_flagged: str | None = None,
    eta: str | None = None,
) -> list[dict[str, Any]]:
    """Manager-notified confirmation; unspecified fields come from the live DB."""
    snap = build_snapshot()
    st = find_store(snap, store) if store else None
    if st is None:
        st = snap["stores"][0]
    po = _find_po(snap, po_num) if po_num else next(
        (p for p in snap["pos"] if p["store_id"] == st["store_id"]), None
    )
    low = [b for b in st["bins"] if b["status"] != "OPTIMAL"]
    flagged = items_flagged or (
        ", ".join(f"{b['item_name']} ({b['level']:.1f}%)" for b in sorted(low, key=lambda b: b["level"])[:3])
        or "None - all bins above 30%"
    )
    s = _Surface("notification_confirmed")
    s.header("mark_email_read", "primary", "Store Manager Notified",
             f"{manager or st['manager']} was alerted for {store or st['label']}.")
    s.add(
        "notify_table", "MaterialTable", caption="Notification details",
        columns=[{"header": "Detail", "field": "detail"}, {"header": "Value", "field": "val"}],
        rows=[
            {"detail": "Manager", "val": manager or st["manager"]},
            {"detail": "Store", "val": store or st["name"]},
            {"detail": "Purchase order", "val": po_num or (po["po_number"] if po else "None yet")},
            {"detail": "Items flagged", "val": flagged},
            {"detail": "Delivery ETA", "val": eta or (str(po["eta_delivery"]) if po else "n/a")},
            {"detail": "Channel", "val": "Manager app alert (high priority)"},
        ],
    )
    s.divider("div_actions")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", icon="inventory_2")
    s.button("btn_cockpit", "Command Center", "open_canvas_fleet", "Open the full fleet command center",
             icon="space_dashboard", appearance="outlined")
    s.row("actions_row", ["btn_fleet", "btn_cockpit"], "start")
    s.card(["hdr_row", "sub_txt", "notify_table", "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# Card: equipment diagnostic
# ---------------------------------------------------------------------------
def build_equipment_diagnostic_card(store: str | None = "Downtown Flagship") -> list[dict[str, Any]]:
    """Equipment scan from live temperature/pressure readings (nominal vs anomaly)."""
    snap = build_snapshot()
    scope = find_store(snap, store) if store and store != "all" else None
    if store and store != "all" and scope is None and not _is_generic(store):
        return build_store_not_found_card(store)
    bins = scope["bins"] if scope else snap["bins"]
    anomalies = [a for a in snap["anomalies"] if not scope or a["store_id"] == scope["store_id"]]
    crit = [a for a in anomalies if a["severity"] == "CRITICAL"]
    status = "CRITICAL" if crit else ("WARNING" if anomalies else "OPTIMAL")
    icon, color = _header_style(status)
    scope_name = scope["label"] if scope else "All stores"
    s = _Surface("equipment_diagnostic")
    if anomalies:
        sub = f"{scope_name}: {len(anomalies)} anomal{'y' if len(anomalies) == 1 else 'ies'} across {len(bins)} sensors."
    else:
        sub = f"{scope_name}: all {len(bins)} sensors nominal - temperatures and line pressures are in range."
    s.header(icon, color, "Equipment Diagnostics", sub,
             badge=str(len(anomalies)) if anomalies else "OK",
             badge_color="warn" if crit else ("accent" if anomalies else "primary"))
    body: list[str] = []
    if anomalies:
        for i, a in enumerate(anomalies[:5]):
            pid = f"anom_{i}"
            sop_id = "CGMP-2135-6.1" if a.get("equipment") == "Chiller" else (
                "CSOP-3549-4.3" if a.get("kind") == "pressure" else "CSOP-3010-4.3"
            )
            s.text(f"{pid}_detail", a["detail"], "body")
            s.text(f"{pid}_where", f"{a['store']} - {a['equipment']} - {a['bin_id']} | Governing SOP: {sop_id}", "caption")
            s.text(f"{pid}_action", f"Suggested: {a['action']}", "body")
            s.col(f"{pid}_col", [f"{pid}_detail", f"{pid}_where", f"{pid}_action"])
            s.add(pid, "MaterialExpansionPanel", title=f"{a['severity'].title()}: {a['equipment']} at {a['store']}",
                  description=_short(f"{a['item']} ({sop_id})", 38), expanded=i == 0, children=[f"{pid}_col"])
            body.append(pid)
    else:
        s.icon("ok_icon", "check_circle", "primary")
        s.text("ok_txt", "No anomalies detected. Chillers, hoppers and pressure lines are within limits.", "body")
        s.row("ok_row", ["ok_icon", "ok_txt"], "start")
        body.append("ok_row")
    rows = [
        {
            "bin": _short(f"{b['store']}: {b['item_name']}" if not scope else b["item_name"], 40),
            "temp": f"{b['temp_c']:.1f} C",
            "pressure": f"{b['pressure_bar']:.2f} bar",
            "state": "Check" if any(a["bin_id"] == b["bin_id"] for a in anomalies) else "OK",
        }
        for b in bins[:12]
    ]
    s.add(
        "readings_table", "MaterialTable", caption="Sensor readings",
        columns=[{"header": "Bin", "field": "bin"}, {"header": "Temp", "field": "temp"},
                 {"header": "Pressure", "field": "pressure"}, {"header": "State", "field": "state"}],
        rows=rows,
    )
    s.add("readings_panel", "MaterialExpansionPanel", title=f"Sensor readings ({len(bins)} bins)",
          description="Live temperature and pressure", expanded=False, children=["readings_table"])
    body.append("readings_panel")
    s.divider("div_actions")
    if anomalies:
        s.button("btn_notify", "Notify manager", f"notify_{anomalies[0]['store_id']}_none",
                 f"Notify the store manager at {anomalies[0]['store']} about equipment anomalies",
                 icon="mark_email_read", color="warn")
    else:
        s.button("btn_notify", "Run fleet scan", "diag_all", "Run equipment diagnostics for all stores",
                 icon="build_circle")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", appearance="outlined")
    s.row("actions_row", ["btn_notify", "btn_fleet"], "start")
    s.card(["hdr_row", "sub_txt", *body, "div_actions", "actions_row"])
    return s.messages()


# ---------------------------------------------------------------------------
# Card: capabilities menu, store not found, error
# ---------------------------------------------------------------------------
def build_exec_summary_card() -> list[dict[str, Any]]:
    """Board-level summary: spend vs budget, stores at risk, open POs, anomalies."""
    snap = build_snapshot()
    total_b, total_m = snap["budget_total"], snap["mtd_total"]
    pct = round(100.0 * total_m / total_b, 1) if total_b else 0.0
    at_risk = [st for st in snap["stores"] if st["status"] != "OPTIMAL"]
    status = _status_overall(snap)
    if snap["anomalies"] and status == "OPTIMAL":
        status = "WARNING"
    icon, color = _header_style(status)
    s = _Surface("exec_summary")
    if status == "OPTIMAL":
        sub = f"All {len(snap['stores'])} stores healthy. MTD spend {money0(total_m)} of {money0(total_b)} ({pct:.0f}%)."
    else:
        sub = (
            f"{len(at_risk)} of {len(snap['stores'])} stores need attention. "
            f"MTD spend {money0(total_m)} of {money0(total_b)} ({pct:.0f}%)."
        )
    s.header(icon, color, "Executive Summary", sub)
    kpis = [
        ("spend", money0(total_m), f"MTD of {money0(total_b)}"),
        ("risk", f"{len(at_risk)}/{len(snap['stores'])}", "Stores needing attention"),
        ("pos", str(len(snap["pos"])), "Purchase orders"),
        ("anom", str(len(snap["anomalies"])), "Equipment anomalies"),
    ]
    ids = []
    for key, value, caption in kpis:
        s.text(f"kpi_{key}_v", value, "h3")
        s.text(f"kpi_{key}_l", caption, "caption")
        s.col(f"kpi_{key}", [f"kpi_{key}_v", f"kpi_{key}_l"], "center")
        ids.append(f"kpi_{key}")
    s.add("kpi_grid", "MaterialGridList", cols=2, rowHeight="84px", children=ids)
    bullets = []
    if snap["critical"] or snap["warning"]:
        low = snap["low"][0]
        bullets.append(
            f"Stock: {len(snap['critical'])} critical and {len(snap['warning'])} low bins; "
            f"lowest is {low['item_name']} at {low['store']} ({low['level']:.1f}%)."
        )
    else:
        bullets.append(f"Stock: all {len(snap['bins'])} bins are above 30%.")
    top = max(snap["stores"], key=lambda x: x["pct_used"])
    bullets.append(f"Spend: {top['name']} is highest at {top['pct_used']:.0f}% of its {money0(top['budget'])} budget.")
    bullets.append(
        f"Equipment: {len(snap['anomalies'])} anomal{'y' if len(snap['anomalies']) == 1 else 'ies'} detected."
        if snap["anomalies"]
        else "Equipment: all sensors nominal."
    )
    bullet_ids = []
    for i, text in enumerate(bullets):
        s.text(f"bullet_{i}", text, "body")
        bullet_ids.append(f"bullet_{i}")
    s.divider("div_actions")
    s.button("btn_cockpit", "Command Center", "open_canvas_fleet", "Open the full fleet command center",
             icon="space_dashboard")
    s.button("btn_budget", "Spend vs budget", "view_budget", "Compare MTD spend with budget",
             icon="payments", appearance="outlined")
    s.row("actions_row", ["btn_cockpit", "btn_budget"], "start")
    s.card(["hdr_row", "sub_txt", "kpi_grid", *bullet_ids, "div_actions", "actions_row"])
    return s.messages()


def build_po_log_card() -> list[dict[str, Any]]:
    """Purchase order log from the purchase_orders table (latest 10)."""
    snap = build_snapshot()
    pos = snap["pos"][:10]
    s = _Surface("po_log")
    if not pos:
        s.header("info", "accent", "Purchase Order Log", "No purchase orders have been placed yet.")
        s.card(["hdr_row", "sub_txt"])
        return s.messages()
    s.header("receipt_long", "primary", "Purchase Order Log",
             f"{len(snap['pos'])} purchase order{'s' if len(snap['pos']) != 1 else ''} on record; latest {pos[0]['po_number']}.")
    rows = [
        {
            "po": p["po_number"], "store": _store_name_for(snap, p["store_id"]),
            "item": _compact_item(p["item_name"]), "qty": f"{float(p['quantity_kg']):.1f} kg",
            "total": money(po_total(p)), "status": str(p["status"]).replace("_", " ").title(),
        }
        for p in pos
    ]
    s.add(
        "po_table", "MaterialTable", caption="Latest purchase orders",
        columns=[{"header": "PO", "field": "po"}, {"header": "Store", "field": "store"},
                 {"header": "Item", "field": "item"}, {"header": "Qty", "field": "qty"},
                 {"header": "Total", "field": "total"}],
        rows=rows,
    )
    s.divider("div_actions")
    s.button("btn_track", "Track latest", f"track_po_{pos[0]['po_number']}", f"Track delivery for {pos[0]['po_number']}",
             icon="local_shipping")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", appearance="outlined")
    s.row("actions_row", ["btn_track", "btn_fleet"], "start")
    s.card(["hdr_row", "sub_txt", "po_table", "div_actions", "actions_row"])
    return s.messages()


def build_capabilities_card(compliance_ref: str | None = None) -> list[dict[str, Any]]:
    """Hybrid 'what can you do' menu: one button per surface + MCP App pointer."""
    snap = build_snapshot()
    status = _status_overall(snap)
    icon, color = _header_style(status)
    s = _Surface("capabilities")
    _add_fleet_menu(s, snap, theme_mode=get_theme_mode())
    s.header(icon, color, "Cymbal Coffee Procurement", f"Live status: {_fleet_counts(snap)}.", extra=["fleet_menu"])
    menu = [
        ("brief", "Morning brief", "view_morning_brief", "Show executive morning brief", "summarize"),
        ("fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", "inventory_2"),
        ("chart", "Stock chart", "chart_all", "Show fleet inventory chart", "bar_chart"),
        ("budget", "Spend vs budget", "view_budget", "Compare MTD spend with budget", "payments"),
        ("onboard", "Store onboarding", "view_onboarding", "Show store onboarding pipeline", "storefront"),
        ("sla", "Supplier SLA", "view_supplier_sla", "Show supplier SLA and margin impact", "local_shipping"),
        ("maint", "Maintenance & SOPs", "view_maintenance", "Show preventive maintenance and equipment SOPs", "build_circle"),
        ("churn", "Churn risk", "view_churn", "Show subscription renewal and churn risk", "trending_down"),
        ("burn", "Burn rate forecast", "analyze_all_all", "Analyze consumption and runway", "trending_down"),
        ("track", "Delivery tracking", "track_po_latest", "Track my latest delivery", "local_shipping"),
        ("diag", "Equipment scan", "diag_all", "Run equipment diagnostics", "build_circle"),
        ("reorder", "Reorder form", "reorder_form_all_all", "Open the reorder form", "shopping_cart"),
        ("canvas", "Command Center", "open_canvas_fleet", "Open the full fleet command center", "space_dashboard"),
    ]
    tiles = []
    for key, label, name, prompt, icon_name in menu:
        s.button(f"btn_{key}", label, name, prompt, icon=icon_name,
                 appearance="filled" if key in ("fleet", "canvas") else "outlined")
        tiles.append(f"btn_{key}")
    s.add("menu_grid", "MaterialGridList", cols=2, rowHeight="56px", children=tiles)
    s.text("mcp_txt",
           "Compliance & Equipment SOPs (CSOP-3510, CSOP-3010, CSOP-3549, CGMP-2135, Skills over MCP) live in the "
           "companion MCP App 'Compliance Workbench' (ui://) in Default Assistant.", "caption")
    body = ["hdr_row", "sub_txt"]
    if compliance_ref:
        s.text(
            "compliance_txt",
            f"Compliance request noticed: {_short(compliance_ref, 24)}. Open it in the companion MCP App "
            "'Compliance Workbench' (ui://) in Default Assistant; I can check stock and equipment here.",
            "body",
        )
        body.append("compliance_txt")
    s.card([*body, "menu_grid", "mcp_txt"])
    return s.messages()


def build_compliance_handoff_card(compliance_ref: str | None = None) -> list[dict[str, Any]]:
    """Point compliance & equipment SOP asks (CSOP, CGMP, compostable pods) at the paired MCP App."""
    s = _Surface("compliance_handoff")
    ref = f" {_short(compliance_ref, 24)}" if compliance_ref else ""
    s.header("fact_check", "primary", "Compliance Workbench & Equipment SOPs",
             f"Compliance & SOP request{ref} belongs in the companion MCP App 'Compliance Workbench' (ui://) in Default Assistant.")
    s.text(
        "hint_txt",
        "Key Equipment & Cold-Chain SOPs: CSOP-3010-4.3 (Grinder Hopper Guard), CSOP-3010-4.4 "
        "(Steam-Wand Clearance), CSOP-3549-4.3 (Pressurized Boiler Auto-Shutoff), CSOP-3120-5.2 "
        "(Brewer Tilt Stability), CGMP-2135-6.1 (Cold-Chain & Water Filtration).",
        "body",
    )
    s.divider("div_actions")
    s.button("btn_maint", "Maintenance & SOPs", "view_maintenance", "Show preventive maintenance and equipment SOPs", icon="build_circle")
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory", icon="inventory_2", appearance="outlined")
    s.button("btn_help", "What can you do?", "view_help", "What can you do?", appearance="outlined")
    s.row("actions_row", ["btn_maint", "btn_fleet", "btn_help"], "start")
    s.card(["hdr_row", "sub_txt", "hint_txt", "div_actions", "actions_row"])
    return s.messages()


def build_store_not_found_card(ref: str = "") -> list[dict[str, Any]]:
    """No data is invented for an unknown store: list the real ones instead.

    Only a bare store number is echoed; free text is never reflected back.
    """
    snap = build_snapshot()
    s = _Surface("store_not_found")
    which = f"Store {ref}" if str(ref).strip().isdigit() and len(str(ref).strip()) <= 4 else "That store"
    s.header("info", "accent", "Store not found",
             f"{which} is not one of our {len(snap['stores'])} stores. Pick one below.")
    ids = []
    for st in snap["stores"]:
        s.button(f"btn_{st['store_id']}", f"{st['name']} #{st['number']}", "fleet_filter",
                 f"Show inventory for {st['name']}", appearance="outlined", store=st["store_id"])
        ids.append(f"btn_{st['store_id']}")
    s.col("store_list", ids)
    s.card(["hdr_row", "sub_txt", "store_list"])
    return s.messages()


def build_error_card(title: str, message: str) -> list[dict[str, Any]]:
    s = _Surface("action_error")
    s.header("warning", "warn", _short(title, 50), _short(message, 160))
    s.button("btn_fleet", "Fleet inventory", "view_fleet", "Show fleet inventory")
    s.card(["hdr_row", "sub_txt", "btn_fleet"])
    return s.messages()


# ---------------------------------------------------------------------------
# Summaries (text that always agrees with the card)
# ---------------------------------------------------------------------------
def card_summary(messages: list[dict[str, Any]]) -> str:
    """Return one ASCII sentence derived from the card itself (title + subtitle)."""
    texts: dict[str, str] = {}
    for message in messages:
        update = message.get("updateComponents")
        if isinstance(update, dict):
            for comp in update.get("components", []):
                if comp.get("component") == "MaterialText" and isinstance(comp.get("text"), str):
                    texts[comp["id"]] = comp["text"]
                elif comp.get("component") == "Canvas":
                    texts.setdefault("title", str(comp.get("cardTitle", "")))
                    texts.setdefault("sub_txt", str(comp.get("cardDescription", "")))
    title = texts.get("title", "")
    sub = texts.get("sub_txt", "")
    if title and sub:
        return f"{title}: {sub}"
    return title or sub or "Here is the latest information."


# ---------------------------------------------------------------------------
# Action routing (button clicks)
# ---------------------------------------------------------------------------
_RECENT_SUBMITS: dict[tuple, tuple[float, str]] = {}
_DEDUPE_SECONDS = 120.0


def _is_generic(ref: str | None) -> bool:
    return (ref or "").lower() in ("", "all", "none", "latest", "any", "fleet")


def _num(value: Any, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _truthy(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _split2(rest: str) -> tuple[str, str]:
    head, _, tail = rest.partition("_")
    return head, tail


def _submit_po(context: dict[str, Any], store_id: str, item_key: str) -> list[dict[str, Any]]:
    """Persist a purchase order (idempotent for repeated clicks) and confirm it."""
    from app.tools.procurement import create_purchase_order

    snap = build_snapshot()
    st = find_store(snap, store_id)
    if st is None:
        return build_store_not_found_card(store_id)
    item_ref = context.get("item") if isinstance(context.get("item"), str) else item_key
    b = find_bin(st, item_ref) or find_bin(st, item_key)
    if b is None:
        return build_error_card("Item not found", f"{_short(item_ref, 40)} is not stocked at {st['name']}.")
    qty = _num(context.get("qty"), None)
    if qty is None or qty <= 0:
        qty = max(1.0, round((b["max_kg"] - b["kg"]) * 2) / 2)
    qty = round(min(qty, b["max_kg"]) * 2) / 2 or 1.0
    expedited = _truthy(context.get("expedited"), b["status"] != "OPTIMAL")
    key = (st["store_id"], b["item_key"], qty, expedited)
    now = time.monotonic()
    cached = _RECENT_SUBMITS.get(key)
    if cached and now - cached[0] < _DEDUPE_SECONDS:
        existing = _find_po(snap, cached[1])
        if existing:
            return build_po_confirmation_card(po_num=cached[1])
    result = create_purchase_order(
        store_id=st["store_id"], item_key=b["item_key"], quantity_kg=qty,
        urgency="EXPEDITED" if expedited else "STANDARD",
    )
    po = result.get("purchase_order", {})
    number = po.get("po_number")
    _RECENT_SUBMITS[key] = (now, number)
    return build_po_confirmation_card(po_num=number)


def _notify(store_id: str, po_num: str) -> list[dict[str, Any]]:
    from app.tools.notifications import notify_store_manager

    snap = build_snapshot()
    st = find_store(snap, store_id) if not _is_generic(store_id) else None
    po = _find_po(snap, po_num) if not _is_generic(po_num) else None
    if st is None and po:
        st = find_store(snap, po["store_id"])
    if st is None:
        st = snap["stores"][0]
    notify_store_manager(
        store_id=st["store_id"],
        priority="HIGH",
        title="Procurement alert",
        details=f"Purchase order {po['po_number']} dispatched." if po else "Please review store telemetry.",
    )
    return build_notification_confirmed_card(store=st["name"], po_num=po["po_number"] if po else None)


def route_action(name: str, context: dict[str, Any] | None = None) -> list[dict[str, Any]] | None:
    """Map an A2UI action name (+context) to a card. Returns None when unknown."""
    context = context or {}
    name = (name or "").strip()
    if not name:
        return None
    store_ctx = context.get("store") if isinstance(context.get("store"), str) else None

    def _tab(tab: str) -> list[dict[str, Any]]:
        return build_fleet_inventory_card(store=store_ctx, tab=tab)

    if name == "open_canvas_fleet":
        return build_fleet_canvas_cockpit_card()
    if name == "toggle_theme":
        next_mode = "light" if get_theme_mode() == "dark" else "dark"
        set_theme_mode(next_mode)
        return build_fleet_inventory_card(store=store_ctx)
    if name == "set_theme_light":
        set_theme_mode("light")
        return build_fleet_inventory_card(store=store_ctx)
    if name == "set_theme_dark":
        set_theme_mode("dark")
        return build_fleet_inventory_card(store=store_ctx)
    if name in ("toggle_sim", "pause_sim", "resume_sim", "reset_sim"):
        from app.tools.telemetry import (
            get_simulation_status,
            pause_simulation,
            reset_demo_session,
            resume_simulation,
        )

        if name == "reset_sim":
            reset_demo_session()
        elif name == "pause_sim":
            pause_simulation()
        elif name == "resume_sim":
            resume_simulation()
        else:
            st_sim = get_simulation_status()
            if st_sim.get("manually_paused") or not st_sim.get("is_active"):
                resume_simulation()
            else:
                pause_simulation()
        return build_fleet_inventory_card(store=store_ctx)
    if name in ("view_morning_brief", "morning_brief"):
        return build_exec_morning_brief_card()
    if name in ("view_onboarding", "onboarding"):
        return build_store_onboarding_card()
    if name.startswith("advance_onboarding_"):
        rollout_id = name[len("advance_onboarding_"):]
        from app.a2ui_data import advance_store_onboarding

        advance_store_onboarding(rollout_id)
        return build_store_onboarding_card()
    if name in ("view_supplier_sla", "supplier_sla"):
        return build_supplier_sla_card()
    if name in ("view_maintenance", "maintenance"):
        return build_preventive_maintenance_card()
    if name.startswith("dispatch_tech_"):
        ticket_id = name[len("dispatch_tech_"):]
        from app.a2ui_data import dispatch_maintenance_tech

        dispatch_maintenance_tech(ticket_id)
        return build_preventive_maintenance_card()
    if name in ("view_churn", "churn"):
        return build_subscription_churn_card()
    if name.startswith("csm_outreach_"):
        acct_id = name[len("csm_outreach_"):]
        from app.a2ui_data import update_subscription_csm_status

        update_subscription_csm_status(acct_id, "OUTREACH_SCHEDULED")
        return build_subscription_churn_card()
    if name == "compliance_sops":
        return build_compliance_handoff_card("CSOP-3010 / CSOP-3549 / CGMP-2135")
    if name in ("view_budget", "budget"):
        return build_budget_spend_card()
    if name in ("view_fleet", "view_inventory"):
        return build_fleet_inventory_card(store=store_ctx)
    if name in ("view_help", "capabilities", "help"):
        return build_capabilities_card()
    if name in ("view_summary", "exec_summary"):
        return build_exec_summary_card()
    if name in ("view_pos", "po_log"):
        return build_po_log_card()
    if name.startswith("tab_"):
        return _tab(name[4:])
    if name == "fleet_filter":
        return build_fleet_inventory_card(store=store_ctx)
    if name.startswith("reorder_form_"):
        store_id, item_key = _split2(name[len("reorder_form_"):])
        return build_reorder_form_card(
            None if _is_generic(store_id) else store_id,
            None if _is_generic(item_key) else item_key,
        )
    if name.startswith("submit_po_"):
        store_id, item_key = _split2(name[len("submit_po_"):])
        return _submit_po(context, store_id, item_key)
    if name.startswith("track_po_"):
        po_num = name[len("track_po_"):]
        return build_delivery_tracking_card(po_num=None if _is_generic(po_num) else po_num)
    if name.startswith("notify_"):
        store_id, po_num = _split2(name[len("notify_"):])
        return _notify(store_id, po_num)
    if name.startswith("diag_"):
        store_id = name[len("diag_"):]
        return build_equipment_diagnostic_card("all" if _is_generic(store_id) else store_id)
    if name.startswith("analyze_"):
        store_id, item_key = _split2(name[len("analyze_"):])
        return _analysis_for(store_id, item_key)
    if name.startswith("chart_"):
        store_id = name[len("chart_"):]
        return build_visual_chart_card("all" if _is_generic(store_id) else store_id)
    if name == "fleet_menu":
        choice = str(context.get("choice") or "").lower()
        if choice.startswith("store:"):
            ref = choice.split(":", 1)[1]
            return build_fleet_inventory_card(store=None if _is_generic(ref) else ref)
        target = {
            "toggle_theme": "toggle_theme",
            "toggle_sim": "toggle_sim",
            "morning_brief": "view_morning_brief",
            "onboarding": "view_onboarding",
            "supplier_sla": "view_supplier_sla",
            "maintenance": "view_maintenance",
            "churn": "view_churn",
            "compliance_sops": "compliance_sops",
            "cockpit": "open_canvas_fleet",
            "budget": "view_budget",
            "diagnostics": "diag_all",
            "chart": "chart_all",
            "help": "view_help",
        }.get(choice, "view_fleet")
        return route_action(target, context)
    if name == "bin_menu":
        choice = str(context.get("choice") or "reorder").lower()
        store_id = str(context.get("store") or "")
        item_key = str(context.get("item") or "")
        if "analy" in choice:
            return _analysis_for(store_id, item_key)
        if "diag" in choice:
            return build_equipment_diagnostic_card(store_id or "all")
        return build_reorder_form_card(store_id or None, item_key or None)
    # Legacy v0.8-era action names (cached cards in older chat transcripts).
    legacy_po = _po_from_context(context)
    legacy = {
        "reorder_critical": lambda: build_reorder_form_card(),
        "reorder_oat_milk": lambda: build_reorder_form_card("downtown-flagship", "oat-milk"),
        "reorder": lambda: build_reorder_form_card(store_ctx, context.get("item") if isinstance(context.get("item"), str) else None),
        "reorder_all_critical": lambda: build_reorder_form_card(),
        "view_consumption": lambda: build_consumption_analysis_card(),
        "track_delivery": lambda: build_delivery_tracking_card(po_num=legacy_po),
        "track_order": lambda: build_delivery_tracking_card(po_num=legacy_po),
        "notify_manager": lambda: _notify(store_ctx or "all", legacy_po or "latest"),
        "confirm_order": lambda: build_po_confirmation_card(po_num=legacy_po),
        "run_diagnostics": lambda: build_equipment_diagnostic_card("all"),
    }
    if name in legacy:
        return legacy[name]()
    return None


def _po_from_context(context: dict[str, Any]) -> str | None:
    """Find a PO number mentioned in an action context (message/prompt/po)."""
    for key in ("po", "po_num", "po_number", "message", "prompt", "query"):
        value = context.get(key)
        if isinstance(value, str):
            match = re.search(r"PO-[A-Za-z0-9-]+", value)
            if match:
                return match.group(0)
    return None


def _analysis_for(store_id: str, item_key: str) -> list[dict[str, Any]]:
    snap = build_snapshot()
    st = find_store(snap, store_id) if not _is_generic(store_id) else None
    if st is None:
        if not _is_generic(store_id):
            return build_store_not_found_card(store_id)
        item_name = None
        if not _is_generic(item_key):
            for x in snap["stores"]:
                hit = find_bin(x, item_key)
                if hit:
                    item_name = hit["item_name"]
                    break
        return build_consumption_analysis_card(store="all", item=item_name)
    b = find_bin(st, item_key) if not _is_generic(item_key) else None
    return build_consumption_analysis_card(store=st["name"], item=(b or lowest_bin(st))["item_name"])


# ---------------------------------------------------------------------------
# Free-text routing
# ---------------------------------------------------------------------------
_STOP_WORDS = frozenset(
    "the a an my our your each every all any this that which whole entire per by one other these those same "
    "local nearest closest retail coffee cymbal new next another first last busy of for in at to on each "
    "which what whose some many most both few several no every single individual particular physical "
    "flagship downtown airport notify check show open see view alert call ping visit update tell give get "
    "send email text page manager managers store stores please pls now then and or if is are was my's".split()
)
_STORE_REF_RE = re.compile(r"([a-z0-9#']+)\s+(?:cafe|store|location|shop|branch|roastery)\b", re.IGNORECASE)
_STORE_NUM_RE = re.compile(r"(?:#|store\s+|location\s+|branch\s+)(\d{2,4})\b")


def _unknown_store_ref(query: str, snap: dict[str, Any]) -> str | None:
    """Return the unresolvable store reference in a query (original casing), if any."""
    q = query.lower()
    for num in _STORE_NUM_RE.findall(q):
        if not any(st["number"] == num for st in snap["stores"]):
            return num
    for match in _STORE_REF_RE.finditer(query):
        word = match.group(1)
        lowered = word.lower()
        if lowered in _STOP_WORDS or lowered.isdigit():
            continue
        if find_store(snap, lowered):
            continue
        return word
    return None


def _quantity_hint(q: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|l|ltr|liters?|litres?)\b", q)
    return float(m.group(1)) if m else None


def _match_intent(q: str, query: str, text: str, snap: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Return the matching card for lowercase text ``q`` or None if no intent."""
    st = find_store(snap, q)
    reg = find_region(q)
    item_hint = find_bin(st, q) if st else None
    po_match = re.search(r"PO-[A-Z0-9-]+", query + " " + text)
    po_num = po_match.group(0) if po_match else None

    def has(*keys: str) -> bool:
        return any(k in q for k in keys)

    if has("light mode", "light theme", "day mode"):
        set_theme_mode("light")
        return build_fleet_inventory_card(store=st["store_id"] if st else None, region=reg)
    if has("dark mode", "dark theme", "night mode"):
        set_theme_mode("dark")
        return build_fleet_inventory_card(store=st["store_id"] if st else None, region=reg)
    if has("toggle theme", "switch theme", "switch color"):
        next_mode = "light" if get_theme_mode() == "dark" else "dark"
        set_theme_mode(next_mode)
        return build_fleet_inventory_card(store=st["store_id"] if st else None, region=reg)
    if has("pause sim", "pause simulation", "stop sim"):
        from app.tools.telemetry import pause_simulation

        pause_simulation()
        return build_fleet_inventory_card(store=st["store_id"] if st else None, region=reg)
    if has("resume sim", "start sim", "wake sim"):
        from app.tools.telemetry import resume_simulation

        resume_simulation()
        return build_fleet_inventory_card(store=st["store_id"] if st else None, region=reg)
    if has("csop", "cgmp", "compliance", "redline", "compostable", "workbench", "mcp app", "equipment sop"):
        ref = re.search(r"\b(?:CSOP|CGMP)-\d{2,5}(?:-\d+\.\d+)?\b", query, re.IGNORECASE)
        return build_compliance_handoff_card(ref.group(0).upper() if ref else None)
    if has("morning brief", "morning digest", "vp brief", "daily brief"):
        return build_exec_morning_brief_card(region=reg)
    if has("onboarding", "provisioning", "new store", "new shop", "go-live", "go live", "rollout"):
        return build_store_onboarding_card()
    if has("supplier sla", "sla", "expedite surcharge", "expedite fee", "margin impact", "vendor performance"):
        return build_supplier_sla_card()
    if has("preventive maintenance", "maintenance", "lost cup", "revenue at risk", "dispatch tech", "uptime"):
        return build_preventive_maintenance_card(region=reg)
    if has("churn", "renewal", "subscription", "at-risk account", "csm outreach", "overdue ar"):
        return build_subscription_churn_card(region=reg)
    if has("what can you do", "capabilities", "help me", "main menu", "what do you do", "get started") or q.strip() in (
        "help", "menu", "hi", "hello", "hey",
    ):
        return build_capabilities_card()
    if has("command center", "cockpit", "canvas", "control room", "full dashboard", "live dashboard", "side panel"):
        return build_fleet_canvas_cockpit_card()
    if has("executive summary", "exec summary", "board summary", "for the board", "board update", "ceo"):
        return build_exec_summary_card()
    if has("po log", "order log", "order history", "open orders", "all purchase orders", "list of orders",
           "purchase orders list", "recent orders", "my orders"):
        return build_po_log_card()
    if has("beans vs milk", "milk vs beans", "beans and milk", "beans versus milk"):
        return build_visual_chart_card("all")
    if has("track delivery", "tracking", "in transit", "driver", "carrier", "pacific express", "where is my delivery",
           "where's my delivery", "my delivery", "delivery status"):
        return build_delivery_tracking_card(po_num=po_num)
    if has("notify store manager", "notify the store manager", "manager notified", "alert sent",
           "notification confirmed", "next steps", "notify manager"):
        return build_notification_confirmed_card(store=st["name"] if st else None, po_num=po_num)
    if has("purchase order", "po-", "po confirmed", "order confirmed", "order created", "submitted", "expedited po"):
        return build_po_confirmation_card(po_num=po_num)
    if has("budget", "spend", "mtd", "month to date", "month-to-date", "financial"):
        return build_budget_spend_card()
    if has("reorder", "re-order", "restock", "order more", "custom order", "place an order", "new order", "buy more"):
        return build_reorder_form_card(
            st["store_id"] if st else None,
            item_hint["item_key"] if item_hint else _item_from_text(snap, q),
            qty=_quantity_hint(q),
            expedited=True if has("rush", "urgent", "asap", "expedite") else None,
        )
    if has("consumption", "velocity", "stockout", "burn rate", "burn", "analyze", "analyse", "forecast", "depletion",
           "run out", "runway"):
        return build_consumption_analysis_card(
            store=st["name"] if st else "all",
            item=(item_hint["item_name"] if item_hint else _item_ref_from_text(snap, q)),
        )
    if has("diagnostic", "anomaly", "anomalies", "temperature", "temp ", "spike", "equipment", "health", "grinder",
           "chiller", "pump", "broken", "machine", "fridge", "cooler"):
        if has("all stores", "fleet", "every store", "all locations") or not st:
            return build_equipment_diagnostic_card("all")
        return build_equipment_diagnostic_card(st["name"])
    if has("chart", "graph", "visual", "plot"):
        return build_visual_chart_card(st["name"] if st else "all")
    return None


_INVENTORY_KEYS = (
    "inventory", "stock", "level", "bean", "milk", "oat", "dairy", "almond", "roast", "espresso", "status",
    "telemetry", "bins", "fleet", "attention", "low", "overview", "summary", "syrup", "cold brew",
)


def _fleet_card_for(q: str, snap: dict[str, Any]) -> list[dict[str, Any]]:
    st = find_store(snap, q)
    has_bean = any(k in q for k in ("bean", "roast", "espresso"))
    has_milk = any(k in q for k in ("milk", "oat", "dairy", "almond"))
    if "by store" in q or "per store" in q:
        tab = "stores"
    elif has_bean and not has_milk:
        tab = "beans"
    elif has_milk and not has_bean:
        tab = "milk"
    else:
        tab = "critical"
    return build_fleet_inventory_card(store=st["name"] if st else None, tab=tab)


def match_scenario_card(query: str, text: str = "") -> list[dict[str, Any]] | None:
    """Return the live-data card for a recognized intent, else None.

    The user query is matched first; ``text`` (model prose) is only consulted
    when the query alone has no recognizable intent.
    """
    snap = build_snapshot()
    q = (query or "").lower()
    bad_ref = _unknown_store_ref(query or "", snap)
    if bad_ref and find_store(snap, q) is None:
        return build_store_not_found_card(bad_ref)
    card = _match_intent(q, query or "", text or "", snap)
    if card is None and any(k in q for k in _INVENTORY_KEYS):
        card = _fleet_card_for(q, snap)
    if card is None and text:
        combined = (query + " " + text).lower()
        card = _match_intent(combined, query or "", text, snap)
    return card


def get_scenario_card(query: str, text: str = "") -> list[dict[str, Any]]:
    """Match query intent to the deterministic live-data card (fleet by default)."""
    card = match_scenario_card(query, text)
    if card is not None:
        return card
    snap = build_snapshot()
    return _fleet_card_for((query or "").lower(), snap)


def _default_store_name(snap: dict[str, Any]) -> str:
    low = snap["low"][0] if snap["low"] else None
    if low:
        return low["store"]
    return snap["stores"][0]["name"]


def _item_from_text(snap: dict[str, Any], q: str) -> str | None:
    for st in snap["stores"]:
        b = find_bin(st, q)
        if b:
            return b["item_key"]
    return None


def _item_ref_from_text(snap: dict[str, Any], q: str) -> str | None:
    """Item display name mentioned in the text (any store), else None (use shortest runway)."""
    for st in snap["stores"]:
        b = find_bin(st, q)
        if b:
            return b["item_name"]
    return None


def _item_name_from_text(snap: dict[str, Any], q: str, st: dict[str, Any] | None) -> str:
    scope = st or next((x for x in snap["stores"] if x["name"] == _default_store_name(snap)), snap["stores"][0])
    b = find_bin(scope, q)
    if b:
        return b["item_name"]
    low = [x for x in scope["bins"] if x["status"] != "OPTIMAL"]
    return (min(low, key=lambda x: x["level"]) if low else lowest_bin(scope))["item_name"]


# Re-export the 5 Coffee-as-a-Service business cards so callers and Studio discover them cleanly.
from app.a2ui_business_cards import (  # noqa: E402
    build_exec_morning_brief_card,
    build_preventive_maintenance_card,
    build_store_onboarding_card,
    build_subscription_churn_card,
    build_supplier_sla_card,
)
