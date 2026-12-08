# Copyright 2026 Google LLC

"""Deterministic A2UI v0.9 Material + VegaChart Card Generator.

Builds schema-valid Gemini Enterprise Composite Catalog v0.9 surfaces
(MaterialCard, MaterialProgressBar, MaterialTable, Stepper, VegaChart,
MaterialExpansionPanel, MaterialBadge, MaterialButton) with seamless v0.8
fallback compatibility via app.a2ui_config.convert_v09_messages_to_v08.

Demo flow (linear, no circular PO loops):
  Card 1 (Fleet Alert) -> Card 2 (PO Confirmed) -> Card 5 (Delivery Tracking)
                       \\-> Card 3 (Consumption)  -> Card 2 (PO Confirmed)
                                                         \\-> Card 4 (Manager Notified)
  Card 6 (Equipment) -> Card 4 (Manager Notified) -> Card 1 (Fleet Alert)
"""

import json
import logging
import re
from typing import Any

from app.a2ui_config import GE_COMPOSITE_CATALOG_ID, normalize_a2ui_messages
from app.database import get_all_stores_telemetry

logger = logging.getLogger(__name__)


def _surface(surface_id: str, components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Wrap components in canonical A2UI v0.9 createSurface + updateComponents."""
    return normalize_a2ui_messages(
        [
            {
                "version": "v0.9",
                "createSurface": {
                    "surfaceId": surface_id,
                    "catalogId": GE_COMPOSITE_CATALOG_ID,
                },
            },
            {
                "version": "v0.9",
                "updateComponents": {
                    "surfaceId": surface_id,
                    "components": components,
                },
            },
        ]
    )


def _live_critical_bins() -> list[tuple[str, float, str]]:
    """Read live critical/low bins from database with deterministic fallback."""
    fallback = [
        ("Downtown: Barista Oat Milk", 6.2, "CRITICAL"),
        ("Downtown: Signature Espresso", 14.7, "CRITICAL"),
        ("SFO Terminal 2: Organic Dark Roast", 14.1, "CRITICAL"),
    ]
    try:
        stores = get_all_stores_telemetry()
        rows: list[tuple[str, float, str]] = []
        for store in stores:
            sname = store.get("store_name", store.get("store_id", "Store"))
            short_store = "Downtown" if "Downtown" in sname else sname.replace(" Store", "")
            for bin_info in store.get("bins", []):
                pct = float(bin_info.get("level_percent", 100.0))
                status = str(bin_info.get("status", "OK")).upper()
                if pct < 25.0 or status in ("CRITICAL", "WARNING"):
                    rows.append(
                        (
                            f"{short_store}: {bin_info.get('item_name', 'Bin')}",
                            pct,
                            "CRITICAL" if pct < 15.0 else "WARNING",
                        )
                    )
        if rows:
            rows.sort(key=lambda r: r[1])
            return rows[:3]
    except Exception as exc:
        logger.debug("Using fallback telemetry bins: %s", exc)
    return fallback


def build_fleet_inventory_card() -> list[dict[str, Any]]:
    """Build Fleet Critical Stock Alert Card (Card 1 — Demo Entry Point)."""
    bins = _live_critical_bins()
    critical_count = sum(1 for _, pct, _ in bins if pct < 15.0) or len(bins)

    components: list[dict[str, Any]] = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": [
                "header_row",
                "sub_txt",
                "div_1",
                "bins_col",
                "div_2",
                "actions_row",
            ],
        },
        {
            "id": "header_row",
            "component": "MaterialRow",
            "justify": "spaceBetween",
            "align": "center",
            "children": ["title_group", "alert_badge"],
        },
        {
            "id": "title_group",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "warning",
            "color": "warn",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": "Fleet Critical Stock Alert",
            "usageHint": "h2",
        },
        {
            "id": "alert_badge",
            "component": "MaterialBadge",
            "text": str(critical_count),
            "color": "warn",
            "children": ["badge_icon"],
        },
        {
            "id": "badge_icon",
            "component": "MaterialIcon",
            "icon": "notifications_active",
            "color": "warn",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": f"{len(bins)} Low-Capacity Bins Detected Across Cymbal Stores",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "bins_col",
            "component": "MaterialColumn",
            "align": "stretch",
            "children": [f"bin_block_{idx}" for idx in range(len(bins))],
        },
    ]

    for idx, (label, pct, status) in enumerate(bins):
        color = "warn" if pct < 15.0 else "accent"
        components.extend(
            [
                {
                    "id": f"bin_block_{idx}",
                    "component": "MaterialColumn",
                    "align": "stretch",
                    "children": [f"bin_row_{idx}", f"bin_bar_{idx}"],
                },
                {
                    "id": f"bin_row_{idx}",
                    "component": "MaterialRow",
                    "justify": "spaceBetween",
                    "align": "center",
                    "children": [f"bin_lbl_{idx}", f"bin_val_{idx}"],
                },
                {
                    "id": f"bin_lbl_{idx}",
                    "component": "MaterialText",
                    "text": label,
                    "usageHint": "body",
                },
                {
                    "id": f"bin_val_{idx}",
                    "component": "MaterialText",
                    "text": f"{pct:.1f}% {status}",
                    "usageHint": "caption",
                },
                {
                    "id": f"bin_bar_{idx}",
                    "component": "MaterialProgressBar",
                    "mode": "determinate",
                    "value": round(pct, 1),
                    "color": color,
                    "ariaLabel": f"{label} at {pct:.1f}%",
                },
            ]
        )

    components.extend(
        [
            {"id": "div_2", "component": "MaterialDivider"},
            {
                "id": "actions_row",
                "component": "MaterialRow",
                "justify": "start",
                "align": "center",
                "children": ["btn_reorder", "btn_analysis"],
            },
            {
                "id": "btn_reorder",
                "component": "MaterialButton",
                "label": "Emergency Reorder: Oat Milk",
                "leadingIcon": "shopping_cart",
                "appearance": "filled",
                "color": "primary",
                "action": {
                    "event": {
                        "name": "reorder_oat_milk",
                        "context": {
                            "message": (
                                "Execute expedited PO for 18.8 kg Barista Edition Oat Milk "
                                "at Downtown Flagship -- PO confirmed"
                            )
                        },
                    }
                },
            },
            {
                "id": "btn_analysis",
                "component": "MaterialButton",
                "label": "View Consumption Analysis",
                "leadingIcon": "analytics",
                "appearance": "outlined",
                "color": "primary",
                "action": {
                    "event": {
                        "name": "view_consumption",
                        "context": {
                            "message": "Analyze consumption velocity and stockout forecast for Downtown Flagship"
                        },
                    }
                },
            },
        ]
    )

    return _surface("fleet_inventory", components)


def build_po_confirmation_card(
    po_num: str = "PO-CYMBAL-8297",
    item: str = "Barista Edition Oat Milk",
    qty: str = "18.8 kg",
    cost: str = "$347.80",
    store: str = "Downtown Flagship",
    supplier: str = "Pacific Dairy Co.",
) -> list[dict[str, Any]]:
    """Build Purchase Order Confirmed Card (Card 2)."""
    components = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": ["hdr_row", "sub_txt", "div_1", "po_table", "div_2", "actions_row"],
        },
        {
            "id": "hdr_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "check_circle",
            "color": "primary",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": "Purchase Order Confirmed",
            "usageHint": "h2",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": f"Order {po_num} · Submitted via Expedited Courier",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "po_table",
            "component": "MaterialTable",
            "caption": "Purchase Order Summary",
            "columns": [
                {"header": "Detail", "field": "detail"},
                {"header": "Value", "field": "val"},
            ],
            "rows": [
                {"detail": "Item", "val": f"{item} ({qty})"},
                {"detail": "Total Cost", "val": cost},
                {"detail": "Destination", "val": store},
                {"detail": "Supplier", "val": supplier},
                {"detail": "ETA", "val": "2 Hours (Expedited Courier)"},
            ],
        },
        {"id": "div_2", "component": "MaterialDivider"},
        {
            "id": "actions_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["btn_track", "btn_notify"],
        },
        {
            "id": "btn_track",
            "component": "MaterialButton",
            "label": f"Track Delivery ({po_num})",
            "leadingIcon": "local_shipping",
            "appearance": "filled",
            "color": "primary",
            "action": {
                "event": {
                    "name": "track_delivery",
                    "context": {"message": f"Track delivery for {po_num}"},
                }
            },
        },
        {
            "id": "btn_notify",
            "component": "MaterialButton",
            "label": "Notify Store Manager",
            "leadingIcon": "notifications",
            "appearance": "outlined",
            "color": "primary",
            "action": {
                "event": {
                    "name": "notify_manager",
                    "context": {
                        "message": f"Notify store manager Sarah Chen that {po_num} delivery is confirmed"
                    },
                }
            },
        },
    ]
    return _surface("po_confirmation", components)


def build_consumption_analysis_card(
    store: str = "Downtown Flagship",
    item: str = "Barista Edition Oat Milk",
) -> list[dict[str, Any]]:
    """Build Consumption Velocity & Stockout Forecast Card (Card 3) with VegaChart."""
    vega_spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": f"{store} — Hours Until Stockout",
        "data": {
            "values": [
                {"item": "Barista Oat Milk", "hours": 1.1, "tier": "Critical"},
                {"item": "Signature Espresso", "hours": 1.8, "tier": "Critical"},
                {"item": "Organic Dark Roast", "hours": 3.4, "tier": "Warning"},
            ]
        },
        "mark": {"type": "bar", "cornerRadiusEnd": 4},
        "encoding": {
            "y": {"field": "item", "type": "nominal", "sort": "x", "title": None},
            "x": {"field": "hours", "type": "quantitative", "title": "Hours Remaining"},
            "color": {
                "field": "tier",
                "type": "nominal",
                "scale": {
                    "domain": ["Critical", "Warning"],
                    "range": ["#d93025", "#f9ab00"],
                },
                "legend": None,
            },
        },
    }

    components = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": [
                "hdr_row",
                "sub_txt",
                "div_1",
                "velocity_chart",
                "metrics_table",
                "div_2",
                "btn_po",
            ],
        },
        {
            "id": "hdr_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "trending_down",
            "color": "warn",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": "Consumption Velocity Analysis",
            "usageHint": "h2",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": f"{store} — Peak Demand Burn-Rate Alert",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "velocity_chart",
            "component": "VegaChart",
            "spec": json.dumps(vega_spec),
            "height": 190,
        },
        {
            "id": "metrics_table",
            "component": "MaterialTable",
            "columns": [
                {"header": "Item", "field": "item"},
                {"header": "Burn Rate", "field": "rate"},
                {"header": "Stockout ETA", "field": "eta"},
            ],
            "rows": [
                {"item": item, "rate": "4.2 L/hr", "eta": "1.1 hrs CRITICAL"},
                {"item": "Signature Espresso", "rate": "3.1 kg/hr", "eta": "1.8 hrs CRITICAL"},
                {"item": "Organic Dark Roast", "rate": "2.4 kg/hr", "eta": "3.4 hrs WARNING"},
            ],
        },
        {"id": "div_2", "component": "MaterialDivider"},
        {
            "id": "btn_po",
            "component": "MaterialButton",
            "label": "Execute Expedited Reorder (18.8 kg)",
            "leadingIcon": "bolt",
            "appearance": "filled",
            "color": "primary",
            "action": {
                "event": {
                    "name": "execute_po",
                    "context": {
                        "message": f"Execute expedited PO for 18.8 kg {item} at {store} -- PO confirmed"
                    },
                }
            },
        },
    ]
    return _surface("consumption_analysis", components)


def build_notification_confirmed_card(
    store: str = "Downtown Flagship",
    manager: str = "Sarah Chen",
    po_num: str = "PO-CYMBAL-8297",
    items_flagged: str = "Barista Oat Milk (6.2%), Espresso Blend (14.7%)",
    eta: str = "2 hours",
) -> list[dict[str, Any]]:
    """Build Store Manager Notified Confirmation Card (Card 4)."""
    components = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": ["hdr_row", "sub_txt", "div_1", "notif_table", "div_2", "btn_fleet"],
        },
        {
            "id": "hdr_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "mark_email_read",
            "color": "primary",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": "Store Manager Notified",
            "usageHint": "h2",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": f"High-Priority Dispatch Alert Sent to {manager}",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "notif_table",
            "component": "MaterialTable",
            "columns": [
                {"header": "Field", "field": "k"},
                {"header": "Details", "field": "v"},
            ],
            "rows": [
                {"k": "Recipient", "v": f"{manager} ({store})"},
                {"k": "Channel", "v": "SMS + Mobile Push + Store Dashboard"},
                {"k": "Purchase Order", "v": po_num},
                {"k": "Flagged Items", "v": items_flagged},
                {"k": "Delivery ETA", "v": eta},
            ],
        },
        {"id": "div_2", "component": "MaterialDivider"},
        {
            "id": "btn_fleet",
            "component": "MaterialButton",
            "label": "Back to Fleet Status",
            "leadingIcon": "dashboard",
            "appearance": "outlined",
            "color": "primary",
            "action": {
                "event": {
                    "name": "back_to_fleet",
                    "context": {"message": "Check current fleet inventory telemetry across all stores"},
                }
            },
        },
    ]
    return _surface("notification_confirmed", components)


def build_delivery_tracking_card(
    po_num: str = "PO-CYMBAL-8297",
    store: str = "Downtown Flagship",
    item: str = "Barista Edition Oat Milk",
    eta: str = "15 min away",
    carrier: str = "Pacific Express Courier",
    driver: str = "Marcus V.",
) -> list[dict[str, Any]]:
    """Build Live Delivery Tracking Card (Card 5) using Material Stepper."""
    components = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": [
                "hdr_row",
                "sub_txt",
                "div_1",
                "delivery_stepper",
                "delivery_table",
                "div_2",
                "btn_notify",
            ],
        },
        {
            "id": "hdr_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "local_shipping",
            "color": "primary",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": f"Delivery Tracking: {po_num}",
            "usageHint": "h2",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": f"{carrier} · In Transit ({eta})",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "delivery_stepper",
            "component": "Stepper",
            "activeStep": 2,
            "steps": [
                {"title": "PO Submitted", "helpText": "Confirmed with supplier", "status": "completed"},
                {"title": "Warehouse Packed", "helpText": "Cold-chain verified", "status": "completed"},
                {"title": "Courier En Route", "helpText": f"{carrier} ({eta})", "status": "in_progress"},
                {"title": f"Delivered to {store}", "helpText": "Awaiting receiving sign-off", "status": "pending"},
            ],
        },
        {
            "id": "delivery_table",
            "component": "MaterialTable",
            "columns": [
                {"header": "Shipment Info", "field": "k"},
                {"header": "Status", "field": "v"},
            ],
            "rows": [
                {"k": "Cargo", "v": f"{item} (Expedited)"},
                {"k": "Carrier & Driver", "v": f"{carrier} ({driver})"},
                {"k": "Destination", "v": store},
                {"k": "Estimated Arrival", "v": eta},
            ],
        },
        {"id": "div_2", "component": "MaterialDivider"},
        {
            "id": "btn_notify",
            "component": "MaterialButton",
            "label": "Notify Store Manager",
            "leadingIcon": "notifications",
            "appearance": "filled",
            "color": "primary",
            "action": {
                "event": {
                    "name": "notify_manager",
                    "context": {
                        "message": f"Notify store manager Sarah Chen that {po_num} is 15 minutes away"
                    },
                }
            },
        },
    ]
    return _surface("delivery_tracking", components)


def build_equipment_diagnostic_card(
    store: str = "Downtown Flagship",
) -> list[dict[str, Any]]:
    """Build Equipment Diagnostic & Anomaly Card (Card 6) with ExpansionPanel."""
    components = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": [
                "hdr_row",
                "sub_txt",
                "div_1",
                "health_row",
                "health_bar",
                "diag_panel",
                "div_2",
                "btn_dispatch",
            ],
        },
        {
            "id": "hdr_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "build_circle",
            "color": "warn",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": "Equipment Health & Anomaly Scan",
            "usageHint": "h2",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": f"{store} — 2 Equipment Warnings Requiring Inspection",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "health_row",
            "component": "MaterialRow",
            "justify": "spaceBetween",
            "align": "center",
            "children": ["health_lbl", "health_pct"],
        },
        {
            "id": "health_lbl",
            "component": "MaterialText",
            "text": "Overall Store Equipment Health",
            "usageHint": "body",
        },
        {
            "id": "health_pct",
            "component": "MaterialText",
            "text": "64% WARNING",
            "usageHint": "caption",
        },
        {
            "id": "health_bar",
            "component": "MaterialProgressBar",
            "mode": "determinate",
            "value": 64,
            "color": "warn",
            "ariaLabel": "Equipment health 64 percent",
        },
        {
            "id": "diag_panel",
            "component": "MaterialExpansionPanel",
            "title": "Flagged Sensor Readings",
            "description": "Espresso Grinder #1 & Milk Chiller #2",
            "expanded": True,
            "children": ["diag_table"],
        },
        {
            "id": "diag_table",
            "component": "MaterialTable",
            "columns": [
                {"header": "Unit", "field": "unit"},
                {"header": "Reading", "field": "reading"},
                {"header": "Severity", "field": "sev"},
            ],
            "rows": [
                {"unit": "Espresso Grinder #1", "reading": "Hopper flow drop (42% rpm)", "sev": "WARNING"},
                {"unit": "Milk Chiller #2", "reading": "Temp drift 5.8 C (limit 4.0 C)", "sev": "CRITICAL"},
                {"unit": "Main Boiler #1", "reading": "Pressure 9.0 bar nominal", "sev": "HEALTHY"},
            ],
        },
        {"id": "div_2", "component": "MaterialDivider"},
        {
            "id": "btn_dispatch",
            "component": "MaterialButton",
            "label": "Dispatch Technician & Notify Manager",
            "leadingIcon": "engineering",
            "appearance": "filled",
            "color": "warn",
            "action": {
                "event": {
                    "name": "dispatch_tech",
                    "context": {
                        "message": f"Notify store manager at {store} about grinder and chiller equipment anomalies"
                    },
                }
            },
        },
    ]
    return _surface("equipment_diagnostic", components)


def build_visual_chart_card(
    store: str = "Downtown Flagship",
) -> list[dict[str, Any]]:
    """Build Interactive VegaChart Telemetry Visualization Card."""
    bins = _live_critical_bins()
    chart_values = [
        {"bin": label.split(": ")[-1], "percent": round(pct, 1), "status": status}
        for label, pct, status in bins
    ]
    if len(chart_values) < 4:
        chart_values.append({"bin": "Whole Milk", "percent": 88.5, "status": "HEALTHY"})

    vega_spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": f"{store} — Live Bin Capacity (%)",
        "data": {"values": chart_values},
        "mark": {"type": "bar", "cornerRadiusEnd": 4},
        "encoding": {
            "y": {"field": "bin", "type": "nominal", "sort": "x", "title": None},
            "x": {
                "field": "percent",
                "type": "quantitative",
                "scale": {"domain": [0, 100]},
                "title": "Fill Level (%)",
            },
            "color": {
                "field": "status",
                "type": "nominal",
                "scale": {
                    "domain": ["CRITICAL", "WARNING", "HEALTHY"],
                    "range": ["#d93025", "#f9ab00", "#188038"],
                },
                "legend": None,
            },
        },
    }

    components = [
        {
            "id": "root",
            "component": "MaterialCard",
            "appearance": "outlined",
            "align": "stretch",
            "children": ["hdr_row", "sub_txt", "div_1", "telemetry_chart", "div_2", "btn_reorder"],
        },
        {
            "id": "hdr_row",
            "component": "MaterialRow",
            "justify": "start",
            "align": "center",
            "children": ["hdr_icon", "title"],
        },
        {
            "id": "hdr_icon",
            "component": "MaterialIcon",
            "icon": "bar_chart",
            "color": "primary",
        },
        {
            "id": "title",
            "component": "MaterialText",
            "text": f"Inventory Level Chart - {store}",
            "usageHint": "h2",
        },
        {
            "id": "sub_txt",
            "component": "MaterialText",
            "text": "Live Bin Telemetry Visualization (Critical threshold < 15%)",
            "usageHint": "caption",
        },
        {"id": "div_1", "component": "MaterialDivider"},
        {
            "id": "telemetry_chart",
            "component": "VegaChart",
            "spec": json.dumps(vega_spec),
            "height": 220,
        },
        {"id": "div_2", "component": "MaterialDivider"},
        {
            "id": "btn_reorder",
            "component": "MaterialButton",
            "label": "Reorder Critical Items",
            "leadingIcon": "shopping_cart",
            "appearance": "filled",
            "color": "primary",
            "action": {
                "event": {
                    "name": "reorder_critical",
                    "context": {
                        "message": f"Execute expedited purchase order for Barista Oat Milk (6.2%) at {store} -- PO confirmed"
                    },
                }
            },
        },
    ]
    return _surface("visual_chart", components)


def get_scenario_card(query: str, text: str = "") -> list[dict[str, Any]]:
    """Match query intent to demo scenario card.

    Demo flow:
      Fleet Alert (Card 1) -> PO Confirmed (Card 2) -> Delivery Tracking (Card 5)
                           -> Consumption (Card 3)   -> PO Confirmed (Card 2)
                                                              -> Manager Notified (Card 4)
      Equipment (Card 6)  -> Manager Notified (Card 4) -> Fleet Alert (Card 1)
    """
    q = (query + " " + text).lower()

    # Card 5: Delivery Tracking — match before PO confirmed to catch "track delivery"
    if any(
        k in q
        for k in [
            "track delivery",
            "tracking",
            "in transit",
            "driver",
            "carrier",
            "pacific express",
            "15 min away",
        ]
    ):
        store = "SFO Terminal 2" if "sfo" in q or "airport" in q else "Downtown Flagship"
        po_match = re.search(r"PO-[A-Z0-9-]+", text)
        po_num = po_match.group(0) if po_match else "PO-CYMBAL-8297"
        item = "Organic Dark Roast Beans" if "dark roast" in q else "Barista Edition Oat Milk"
        return build_delivery_tracking_card(po_num=po_num, store=store, item=item)

    # Card 4: Notification Confirmed — match after delivery tracking
    if any(
        k in q
        for k in [
            "notify store manager",
            "manager notified",
            "alert sent",
            "notification confirmed",
            "sarah chen",
            "next steps",
        ]
    ):
        store = "SFO Terminal 2" if "sfo" in q or "airport" in q else "Downtown Flagship"
        po_match = re.search(r"PO-[A-Z0-9-]+", text)
        po_num = po_match.group(0) if po_match else "PO-CYMBAL-8297"
        items = (
            "Organic Dark Roast Beans (14.1%)"
            if "dark roast" in q or "sfo" in q
            else "Barista Oat Milk (6.2%), Espresso Blend (14.7%)"
        )
        return build_notification_confirmed_card(
            store=store, po_num=po_num, items_flagged=items
        )

    # Card 2: PO Confirmed
    if any(
        k in q
        for k in [
            "purchase order",
            "po-",
            "po confirmed",
            "order confirmed",
            "order created",
            "submitted",
            "expedited po",
            "18.8 kg",
            "40.0 kg",
        ]
    ):
        po_match = re.search(r"PO-[A-Z0-9-]+", text)
        po_num = po_match.group(0) if po_match else "PO-CYMBAL-8297"
        is_dark_roast = "dark roast" in q or "40" in q
        item = "Organic Dark Roast Beans" if is_dark_roast else "Barista Edition Oat Milk"
        qty = "40.0 kg" if is_dark_roast else "18.8 kg"
        cost = "$740.00" if is_dark_roast else "$347.80"
        store = "SFO Terminal 2" if "sfo" in q or "airport" in q else "Downtown Flagship"
        supplier = (
            "Pacific Coffee Distributors" if is_dark_roast else "Pacific Dairy Co."
        )
        return build_po_confirmation_card(
            po_num=po_num,
            item=item,
            qty=qty,
            cost=cost,
            store=store,
            supplier=supplier,
        )

    # Card 3: Consumption Analysis
    if any(
        k in q for k in ["consumption", "velocity", "stockout", "burn rate", "analyze"]
    ):
        store = "SFO Terminal 2" if "sfo" in q or "airport" in q else "Downtown Flagship"
        item = "Barista Edition Oat Milk" if "oat" in q else "Organic Dark Roast Beans"
        return build_consumption_analysis_card(store=store, item=item)

    # Card 6: Equipment Diagnostic
    if any(
        k in q
        for k in [
            "diagnostic",
            "anomaly",
            "anomalies",
            "temperature",
            "spike",
            "equipment",
            "health",
            "grinder",
            "chiller",
            "pump",
        ]
    ):
        store = "SFO Terminal 2" if "sfo" in q or "airport" in q else "Downtown Flagship"
        return build_equipment_diagnostic_card(store=store)

    # Visual Chart (bonus card for chart/graph requests)
    if any(k in q for k in ["chart", "graph", "bar chart", "visual"]):
        store = "SFO Terminal 2" if "sfo" in q or "airport" in q else "Downtown Flagship"
        return build_visual_chart_card(store=store)

    # Card 1: Default — Fleet Inventory Telemetry
    return build_fleet_inventory_card()
