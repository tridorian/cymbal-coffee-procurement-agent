# Copyright 2026 Google LLC

"""Live data snapshot used by every A2UI card.

All A2UI cards (and the Fleet Command Center canvas) read from this module so
that what a card shows always matches the database that the agent tools read.
Nothing here is hardcoded demo data: a healthy database yields nominal
(green) cards and a database with a low bin or a warm chiller yields warnings.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.database import (
    advance_store_onboarding,
    dispatch_maintenance_tech,
    get_all_stores_telemetry,
    get_daily_consumption_history,
    get_equipment_maintenance,
    get_monthly_spend_history,
    get_purchase_orders,
    get_store_onboarding,
    get_subscription_accounts,
    get_supplier_metrics,
    get_ui_pref,
    set_ui_pref,
    update_subscription_csm_status,
)

logger = logging.getLogger(__name__)

CRITICAL_PCT = 15.0
WARNING_PCT = 30.0

# Equipment thresholds (degrees C / bar) used for the equipment scan.
COLD_CHAIN_CATEGORIES = frozenset({"milk", "concentrate"})
COLD_WARN_C = 5.0
COLD_CRIT_C = 8.0
AMBIENT_WARN_C = 24.0
AMBIENT_CRIT_C = 28.0
PRESSURE_MIN_BAR = 0.95
PRESSURE_MAX_BAR = 1.15

CATEGORY_LABELS = {
    "beans": "Beans",
    "milk": "Milk",
    "concentrate": "Cold Brew",
    "syrup": "Syrup",
}

REGION_ORDER: tuple[str, ...] = (
    "US West",
    "Canada & Northeast",
    "US Central",
    "LATAM",
)

_REGION_ALIASES: dict[str, tuple[str, ...]] = {
    "US West": ("us west", "west", "san francisco", "sf", "bay area", "california"),
    "Canada & Northeast": ("canada", "northeast", "toronto", "montreal", "nyc", "new york", "soho"),
    "US Central": ("us central", "central", "chicago", "austin", "texas", "midwest"),
    "LATAM": ("latam", "latin america", "mexico", "bogota", "sao paulo", "colombia"),
}

_STORE_ALIASES = {
    "downtown-flagship": ("downtown", "flagship", "101"),
    "airport-express": ("airport", "sfo", "terminal", "102"),
    "financial-district": ("financial", "fidi", "california", "103"),
    "mission-roastery": ("mission", "roastery", "104"),
    "union-square": ("union", "powell", "105"),
    "toronto-king-west": ("toronto", "king west", "201", "ontario"),
    "montreal-old-port": ("montreal", "old port", "202", "quebec"),
    "nyc-soho-flagship": ("nyc", "soho", "new york", "203"),
    "chicago-loop": ("chicago", "loop", "301"),
    "austin-domain": ("austin", "domain", "302"),
    "mexico-city-roma": ("mexico", "roma", "cdmx", "401"),
    "bogota-zona-t": ("bogota", "zona", "402"),
}


def level_status(pct: float) -> str:
    """Return CRITICAL / WARNING / OPTIMAL for a fill level percentage."""
    if pct <= CRITICAL_PCT:
        return "CRITICAL"
    if pct <= WARNING_PCT:
        return "WARNING"
    return "OPTIMAL"


def short_store_name(store_name: str) -> str:
    """'Downtown Flagship (#101)' -> 'Downtown Flagship'."""
    return re.sub(r"\s*\(#\d+\)\s*$", "", store_name or "").strip() or "Store"


def store_number(store_name: str) -> str:
    match = re.search(r"#(\d+)", store_name or "")
    return match.group(1) if match else ""


def _equipment_findings(store_id: str, store_name: str, bin_info: dict[str, Any]) -> list[dict[str, Any]]:
    """Return anomaly findings for a single bin (temperature / pressure)."""
    findings: list[dict[str, Any]] = []
    category = bin_info["category"]
    temp = float(bin_info["temp_celsius"])
    pressure = float(bin_info["pressure_bar"])
    name = bin_info["item_name"]
    cold = category in COLD_CHAIN_CATEGORIES
    warn_c, crit_c = (COLD_WARN_C, COLD_CRIT_C) if cold else (AMBIENT_WARN_C, AMBIENT_CRIT_C)
    equipment = "Chiller" if cold else "Hopper"
    if temp >= crit_c:
        severity = "CRITICAL"
    elif temp > warn_c:
        severity = "WARNING"
    else:
        severity = ""
    if severity:
        findings.append(
            {
                "store_id": store_id,
                "store": short_store_name(store_name),
                "item": name,
                "bin_id": bin_info["bin_id"],
                "equipment": equipment,
                "kind": "temperature",
                "severity": severity,
                "detail": f"{name} at {temp:.1f} C (limit {warn_c:.1f} C)",
                "action": (
                    "Inspect chiller compressor and door seal"
                    if cold
                    else "Check hopper heater and ventilation"
                ),
            }
        )
    if pressure < PRESSURE_MIN_BAR or pressure > PRESSURE_MAX_BAR:
        findings.append(
            {
                "store_id": store_id,
                "store": short_store_name(store_name),
                "item": name,
                "bin_id": bin_info["bin_id"],
                "equipment": "Pressure line",
                "kind": "pressure",
                "severity": "WARNING",
                "detail": (
                    f"{name} line pressure {pressure:.2f} bar "
                    f"(normal {PRESSURE_MIN_BAR:.2f}-{PRESSURE_MAX_BAR:.2f})"
                ),
                "action": "Inspect regulator and fittings",
            }
        )
    return findings


def build_snapshot() -> dict[str, Any]:
    """Read the live database and return a normalized fleet snapshot."""
    raw = get_all_stores_telemetry()
    stores: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    for store_id, store in raw.items():
        name = store.get("store_name", store_id)
        region = store.get("region", "US West")
        bins: list[dict[str, Any]] = []
        for item_key, b in store.get("bins", {}).items():
            level = round(float(b["level_percent"]), 1)
            rate = float(b.get("hourly_consumption_kg") or 0.0)
            kg = float(b["current_weight_kg"])
            hours = round(kg / rate, 1) if rate > 0 else 999.0
            entry = {
                "store_id": store_id,
                "store": short_store_name(name),
                "region": region,
                "item_key": item_key,
                "item_name": b["item_name"],
                "category": b["category"],
                "bin_id": b["bin_id"],
                "level": level,
                "kg": round(kg, 1),
                "max_kg": float(b["max_capacity_kg"]),
                "rate_kg_h": rate,
                "hours_left": hours,
                "temp_c": round(float(b["temp_celsius"]), 1),
                "pressure_bar": round(float(b["pressure_bar"]), 2),
                "status": level_status(level),
                "price": float(b.get("unit_price_usd") or 0.0),
                "supplier": b.get("supplier_name", ""),
                "reorder_qty_kg": float(b.get("reorder_qty_kg") or 0.0),
            }
            bins.append(entry)
            anomalies.extend(_equipment_findings(store_id, name, b))
        budget = float(store.get("monthly_budget_usd") or 0.0)
        mtd = float(store.get("month_to_date_spend_usd") or 0.0)
        status = "OPTIMAL"
        if any(x["status"] == "CRITICAL" for x in bins):
            status = "CRITICAL"
        elif any(x["status"] == "WARNING" for x in bins):
            status = "WARNING"
        stores.append(
            {
                "store_id": store_id,
                "name": short_store_name(name),
                "label": f"{short_store_name(name)} (#{store_number(name)})" if store_number(name) else short_store_name(name),
                "full_name": name,
                "number": store_number(name),
                "region": region,
                "city": store.get("city", ""),
                "manager": store.get("store_manager") or "Store Manager",
                "budget": budget,
                "mtd": mtd,
                "pct_used": round(100.0 * mtd / budget, 1) if budget else 0.0,
                "remaining": round(budget - mtd, 2),
                "status": status,
                "bins": bins,
                "min_level": min((x["level"] for x in bins), default=100.0),
                "avg_temp_cold": _avg(
                    [x["temp_c"] for x in bins if x["category"] in COLD_CHAIN_CATEGORIES]
                ),
                "inventory_value": float(store.get("total_inventory_value_usd") or 0.0),
            }
        )
    all_bins = [b for s in stores for b in s["bins"]]
    pos = _safe_pos()
    regions = _build_region_rollups(stores)
    snapshot = {
        "stores": stores,
        "regions": regions,
        "bins": all_bins,
        "critical": sorted((b for b in all_bins if b["status"] == "CRITICAL"), key=lambda b: b["level"]),
        "warning": sorted((b for b in all_bins if b["status"] == "WARNING"), key=lambda b: b["level"]),
        "anomalies": anomalies,
        "pos": pos,
        "budget_total": round(sum(s["budget"] for s in stores), 2),
        "mtd_total": round(sum(s["mtd"] for s in stores), 2),
        "simulation": _safe_sim(),
        "theme_mode": get_theme_mode(),
    }
    snapshot["low"] = sorted(
        (b for b in all_bins if b["status"] != "OPTIMAL"), key=lambda b: b["level"]
    )
    return snapshot


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 1) if values else 0.0


def _safe_pos() -> list[dict[str, Any]]:
    try:
        return get_purchase_orders()
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug("Purchase orders unavailable: %s", exc)
        return []


def _build_region_rollups(stores: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_region: dict[str, list[dict[str, Any]]] = {}
    for st in stores:
        by_region.setdefault(st.get("region", "US West"), []).append(st)
    ordered = [r for r in REGION_ORDER if r in by_region] + [
        r for r in by_region if r not in REGION_ORDER
    ]
    rollups: list[dict[str, Any]] = []
    for reg in ordered:
        reg_stores = by_region[reg]
        reg_bins = [b for s in reg_stores for b in s["bins"]]
        crit = sum(1 for b in reg_bins if b["status"] == "CRITICAL")
        low = sum(1 for b in reg_bins if b["status"] == "WARNING")
        mtd = round(sum(s["mtd"] for s in reg_stores), 2)
        budget = round(sum(s["budget"] for s in reg_stores), 2)
        status = "CRITICAL" if crit else ("WARNING" if low else "OPTIMAL")
        rollups.append(
            {
                "region": reg,
                "hub_count": len(reg_stores),
                "bin_count": len(reg_bins),
                "critical": crit,
                "low": low,
                "mtd": mtd,
                "budget": budget,
                "pct_used": round(100.0 * mtd / budget, 1) if budget else 0.0,
                "status": status,
            }
        )
    return rollups


def find_region(ref: str | None) -> str | None:
    """Resolve a region name or city/region keyword to one of REGION_ORDER."""
    if not ref:
        return None
    text = ref.lower().strip()
    for reg in REGION_ORDER:
        if reg.lower() in text:
            return reg
    for reg, aliases in _REGION_ALIASES.items():
        if any(a in text for a in aliases):
            return reg
    return None


def get_theme_mode() -> str:
    """Return persisted UI color mode ('light' or 'dark')."""
    try:
        val = get_ui_pref("theme_mode", "dark").lower().strip()
        return "light" if val == "light" else "dark"
    except Exception:
        return "dark"


def set_theme_mode(mode: str) -> str:
    """Persist UI color mode ('light' or 'dark') in SQLite."""
    normalized = "light" if str(mode).lower().strip() == "light" else "dark"
    set_ui_pref("theme_mode", normalized)
    return normalized


def _safe_sim() -> dict[str, Any]:
    try:
        from app.tools.telemetry import get_simulation_status

        st = get_simulation_status()
        return {
            "is_active": bool(st.get("is_active")),
            "manually_paused": bool(st.get("manually_paused")),
            "idle_timeout_minutes": int(st.get("idle_timeout_minutes") or 15),
            "orders": len(st.get("simulated_orders") or []),
            "total_orders_processed": int(st.get("total_orders_processed") or 0),
            "dashboard_url": str(st.get("dashboard_url") or ""),
        }
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug("Simulation status unavailable: %s", exc)
        return {
            "is_active": False,
            "manually_paused": False,
            "idle_timeout_minutes": 15,
            "orders": 0,
            "total_orders_processed": 0,
            "dashboard_url": "",
        }


def find_store(snapshot: dict[str, Any], ref: str | None) -> dict[str, Any] | None:
    """Fuzzy-resolve a store id / display name / number to a snapshot store."""
    if not ref:
        return None
    text = ref.lower().strip()
    for store in snapshot["stores"]:
        if text in (store["store_id"], store["name"].lower(), store["full_name"].lower()):
            return store
    for store in snapshot["stores"]:
        aliases = _STORE_ALIASES.get(store["store_id"], ())
        words = set(re.findall(r"[a-z0-9]+", text))
        if any(a in words or (len(a) > 3 and a in text) for a in aliases):
            return store
    return None


def find_bin(store: dict[str, Any], ref: str | None) -> dict[str, Any] | None:
    """Fuzzy-resolve an item key or display name inside one store."""
    if not ref:
        return None
    text = ref.lower().strip()
    for b in store["bins"]:
        if text in (b["item_key"], b["item_name"].lower()):
            return b
    keywords = (
        ("oat", "oat-milk"),
        ("whole", "whole-milk"),
        ("almond", "almond-milk"),
        ("dairy", "whole-milk"),
        ("milk", "oat-milk"),
        ("espresso", "espresso-blend"),
        ("dark", "dark-roast-beans"),
        ("ethiopian", "ethiopian-single-origin"),
        ("colombian", "colombian-medium-roast"),
        ("cold brew", "cold-brew-concentrate"),
        ("syrup", "vanilla-syrup"),
        ("vanilla", "vanilla-syrup"),
        ("bean", "dark-roast-beans"),
    )
    for word, key in keywords:
        if word in text:
            for b in store["bins"]:
                if b["item_key"] == key:
                    return b
    return None


def lowest_bin(store: dict[str, Any]) -> dict[str, Any] | None:
    return min(store["bins"], key=lambda b: b["level"], default=None)


def money(value: float) -> str:
    return f"${value:,.2f}"


def money0(value: float) -> str:
    return f"${value:,.0f}"


def po_total(po: dict[str, Any]) -> float:
    """Best-effort total cost for a persisted purchase order row."""
    total = float(po.get("total_cost_usd") or 0.0)
    if total > 0:
        return total
    match = re.search(r"Total Cost:\s*\$([\d,]+(?:\.\d+)?)", str(po.get("notes") or ""))
    if match:
        return float(match.group(1).replace(",", ""))
    return round(float(po.get("quantity_kg") or 0.0) * float(po.get("unit_price_usd") or 0.0), 2)


__all__ = [
    "CATEGORY_LABELS",
    "REGION_ORDER",
    "advance_store_onboarding",
    "build_snapshot",
    "dispatch_maintenance_tech",
    "find_bin",
    "find_region",
    "find_store",
    "get_daily_consumption_history",
    "get_equipment_maintenance",
    "get_monthly_spend_history",
    "get_store_onboarding",
    "get_subscription_accounts",
    "get_supplier_metrics",
    "get_theme_mode",
    "level_status",
    "lowest_bin",
    "money",
    "money0",
    "po_total",
    "set_theme_mode",
    "short_store_name",
    "store_number",
    "update_subscription_csm_status",
]
