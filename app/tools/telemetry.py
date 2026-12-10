# Copyright 2026 Google LLC

import datetime
import os
from typing import Any

from app.database import (
    get_all_stores_telemetry,
    reset_demo_database,
    update_sensor_level,
)

STORE_TELEMETRY = get_all_stores_telemetry()


SIMULATION_STATE: dict[str, Any] = {
    "is_active": False,
    "auto_wake": True,
    "manually_paused": False,
    "started_at": None,
    "expires_at": None,
    "last_activity_at": None,
    "idle_timeout_seconds": 900,  # 15-minute idle spin-down
    "max_duration_seconds": 7200,  # 2 hours max
    "simulated_start_time": "06:30:00",
    "simulated_orders": [],
    "total_orders_processed": 0,
}


def check_simulation_timeout() -> bool:
    """Check if the simulation session has exceeded idle (15m) or max (2h) timeout and tick."""
    if not SIMULATION_STATE["is_active"]:
        return False

    now = datetime.datetime.now(datetime.UTC)
    expires_at = SIMULATION_STATE.get("expires_at")
    last_activity = SIMULATION_STATE.get("last_activity_at")
    idle_limit = int(SIMULATION_STATE.get("idle_timeout_seconds") or 900)

    if (expires_at and now > expires_at) or (
        last_activity and (now - last_activity).total_seconds() > idle_limit
    ):
        SIMULATION_STATE["is_active"] = False
        SIMULATION_STATE["started_at"] = None
        SIMULATION_STATE["expires_at"] = None
        SIMULATION_STATE["last_activity_at"] = None
        return False

    # Tick dynamic order simulation if active
    tick_simulation()
    return SIMULATION_STATE["is_active"]


def touch_simulation_session() -> bool:
    """Auto-wake coffee-sales simulation on active chat turns and refresh idle timer."""
    now = datetime.datetime.now(datetime.UTC)
    if SIMULATION_STATE.get("is_active"):
        if not check_simulation_timeout():
            if SIMULATION_STATE.get("auto_wake") and not SIMULATION_STATE.get("manually_paused"):
                start_simulation(duration_minutes=60)
                return True
            return False
        SIMULATION_STATE["last_activity_at"] = now
        return True

    if SIMULATION_STATE.get("auto_wake") and not SIMULATION_STATE.get("manually_paused"):
        start_simulation(duration_minutes=60)
        return True
    return False


def tick_simulation() -> None:
    """Simulate continuous morning coffee orders depleting stock across regional hubs."""
    if not SIMULATION_STATE["is_active"] or not SIMULATION_STATE.get("started_at"):
        return

    now = datetime.datetime.now(datetime.UTC)
    elapsed_seconds = (now - SIMULATION_STATE["started_at"]).total_seconds()

    # Map 1 real second -> 1.5 simulated minutes of morning rush
    simulated_minutes = int(elapsed_seconds * 1.5)
    if simulated_minutes < 1:
        return
    base_time = datetime.datetime.combine(datetime.date.today(), datetime.time(6, 30))
    sim_time = (base_time + datetime.timedelta(minutes=simulated_minutes)).strftime(
        "%I:%M %p"
    )

    # Gradual morning consumption curve across lead regional hubs
    depletion_amount = min(75.0, round(simulated_minutes * 0.35, 1))

    new_df_beans = max(8.0, round(82.0 - depletion_amount, 1))
    new_df_espresso = max(15.0, round(65.0 - (depletion_amount * 0.8), 1))
    new_df_milk = max(6.0, round(45.0 - (depletion_amount * 0.9), 1))

    update_sensor_level("downtown-flagship", "dark-roast-beans", new_df_beans)
    update_sensor_level("downtown-flagship", "espresso-blend", new_df_espresso)
    update_sensor_level("downtown-flagship", "oat-milk", new_df_milk)
    update_sensor_level("toronto-king-west", "oat-milk", max(10.0, round(22.0 - (depletion_amount * 0.15), 1)))
    update_sensor_level("nyc-soho-flagship", "espresso-blend", max(12.0, round(26.5 - (depletion_amount * 0.18), 1)))

    # Generate synthetic order event log items across all 4 regions
    orders = SIMULATION_STATE.get("simulated_orders", [])
    if len(orders) < min(50, simulated_minutes // 2 + 1):
        order_types = [
            ("16x Oat Milk Lattes", "downtown-flagship", -0.64, "oat-milk", "ORD-USW"),
            ("24x Maple Oat Cortados", "toronto-king-west", -0.72, "oat-milk", "ORD-CAN"),
            ("18x Double Espresso Flights", "nyc-soho-flagship", -0.54, "espresso-blend", "ORD-NE"),
            ("12x Cold Brew Carafes", "chicago-loop", -0.48, "cold-brew-concentrate", "ORD-USC"),
            ("15x Single-Origin Pour Overs", "mexico-city-roma", -0.45, "dark-roast-beans", "ORD-LAT"),
        ]
        item = order_types[len(orders) % len(order_types)]
        orders.insert(
            0,
            {
                "id": f"{item[4]}-{1000 + len(orders)}",
                "time": sim_time,
                "description": item[0],
                "store_id": item[1],
                "impact": f"{item[2]} kg",
                "status": "PROCESSING",
            },
        )
        SIMULATION_STATE["simulated_orders"] = orders[:20]  # Keep latest 20
        SIMULATION_STATE["total_orders_processed"] = len(orders) * 18


def start_simulation(duration_minutes: int = 60) -> dict[str, Any]:
    """Start synthetic demo simulation mode with an auto-timeout (default 60 min, max 2h)."""
    duration_minutes = min(max(1, duration_minutes), 120)  # Cap at 120 mins (2h max)
    now = datetime.datetime.now(datetime.UTC)
    expires_at = now + datetime.timedelta(minutes=duration_minutes)

    SIMULATION_STATE["is_active"] = True
    SIMULATION_STATE["manually_paused"] = False
    SIMULATION_STATE["started_at"] = now
    SIMULATION_STATE["last_activity_at"] = now
    SIMULATION_STATE["expires_at"] = expires_at
    if not SIMULATION_STATE.get("simulated_orders"):
        SIMULATION_STATE["simulated_orders"] = []
        SIMULATION_STATE["total_orders_processed"] = 0

    tick_simulation()

    return {
        "status": "SIMULATION_STARTED",
        "duration_minutes": duration_minutes,
        "expires_at": expires_at.isoformat(),
        "idle_timeout_minutes": int(SIMULATION_STATE.get("idle_timeout_seconds", 900) // 60),
        "max_timeout": "2 hours max",
    }


def stop_simulation() -> dict[str, Any]:
    """Stop/pause synthetic demo simulation mode (disables auto-wake until resumed)."""
    SIMULATION_STATE["is_active"] = False
    SIMULATION_STATE["manually_paused"] = True
    SIMULATION_STATE["started_at"] = None
    SIMULATION_STATE["expires_at"] = None
    SIMULATION_STATE["last_activity_at"] = None
    return {"status": "SIMULATION_STOPPED", "manually_paused": True}


def pause_simulation() -> dict[str, Any]:
    """Alias for stop_simulation() used by in-card presenter controls."""
    return stop_simulation()


def resume_simulation(duration_minutes: int = 60) -> dict[str, Any]:
    """Clear manual pause and resume live coffee-sales simulation."""
    SIMULATION_STATE["manually_paused"] = False
    SIMULATION_STATE["auto_wake"] = True
    return start_simulation(duration_minutes=duration_minutes)


def reset_demo_session() -> dict[str, Any]:
    """Reset SQLite demo data and restart a fresh simulation session."""
    db_res = reset_demo_database()
    SIMULATION_STATE["simulated_orders"] = []
    SIMULATION_STATE["total_orders_processed"] = 0
    sim_res = resume_simulation(duration_minutes=60)
    return {"database": db_res, "simulation": sim_res}


def get_simulation_status() -> dict[str, Any]:
    """Get current simulation status, idle spin-down window, and optional dashboard URL."""
    is_active = check_simulation_timeout()
    remaining_seconds = 0

    if is_active and SIMULATION_STATE.get("expires_at"):
        now = datetime.datetime.now(datetime.UTC)
        diff = (SIMULATION_STATE["expires_at"] - now).total_seconds()
        remaining_seconds = max(0, int(diff))

    return {
        "is_active": is_active,
        "auto_wake": bool(SIMULATION_STATE.get("auto_wake", True)),
        "manually_paused": bool(SIMULATION_STATE.get("manually_paused", False)),
        "idle_timeout_minutes": int(SIMULATION_STATE.get("idle_timeout_seconds", 900) // 60),
        "remaining_seconds": remaining_seconds,
        "expires_at": SIMULATION_STATE["expires_at"].isoformat()
        if is_active and SIMULATION_STATE.get("expires_at")
        else None,
        "dashboard_url": os.getenv("DASHBOARD_URL", "").strip(),
        "simulated_orders": SIMULATION_STATE.get("simulated_orders", []),
        "total_orders_processed": SIMULATION_STATE.get("total_orders_processed", 0),
    }


_STORE_ID_KEYWORDS: dict[str, tuple[str, ...]] = {
    "downtown-flagship": ("downtown", "101", "flagship", "market"),
    "airport-express": ("airport", "sfo", "102", "express", "terminal"),
    "financial-district": ("financial", "california", "103", "fidi"),
    "mission-roastery": ("mission", "roastery", "104"),
    "union-square": ("union", "powell", "105"),
    "toronto-king-west": ("toronto", "king west", "201", "ontario"),
    "montreal-old-port": ("montreal", "old port", "202", "quebec"),
    "nyc-soho-flagship": ("nyc", "soho", "new york", "203", "mercer"),
    "chicago-loop": ("chicago", "loop", "wabash", "301"),
    "austin-domain": ("austin", "domain", "302", "texas"),
    "mexico-city-roma": ("mexico", "roma", "cdmx", "401"),
    "bogota-zona-t": ("bogota", "zona t", "402", "colombia"),
}


def resolve_store_id(store_id: str) -> str | None:
    """Fuzzy-resolve store_id or store name to internal store key across all 12 hubs."""
    if not store_id:
        return "downtown-flagship"
    s = store_id.lower().strip()
    all_stores = get_all_stores_telemetry()
    if s in all_stores:
        return s
    for key, keywords in _STORE_ID_KEYWORDS.items():
        if any(k in s for k in keywords):
            return key
    return None


def get_bin_telemetry(store_id: str = "all") -> dict[str, Any]:
    """Get real-time IoT bin telemetry from SQLite database across all 5 store locations."""
    check_simulation_timeout()
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    all_stores = get_all_stores_telemetry()

    if not store_id or store_id.lower() in ("all", "all-stores", "across all stores"):
        return {
            "mode": "ALL_LOCATIONS",
            "timestamp": timestamp,
            "total_stores": len(all_stores),
            "stores": all_stores,
            "simulation": get_simulation_status(),
        }

    key = resolve_store_id(store_id)
    store = all_stores.get(key) if key else None
    if not store:
        return {"error": f"Store ID '{store_id}' not found."}

    return {
        "store_id": key,
        "store_name": store["store_name"],
        "timestamp": timestamp,
        "bins": store["bins"],
        "simulation": get_simulation_status(),
    }


def simulate_sensor_event(
    store_id: str = "downtown-flagship",
    item_key: str = "dark-roast-beans",
    new_level_percent: float = 12.0,
) -> dict[str, Any]:
    """Simulate an IoT sensor level change and persist in SQLite database."""
    key = resolve_store_id(store_id) or "downtown-flagship"
    result = update_sensor_level(key, item_key, new_level_percent)
    return result


def detect_equipment_anomalies(store_id: str = "all") -> dict[str, Any]:
    """Scan equipment health and detect anomalies for a specific store or all 5 stores."""
    all_stores = get_all_stores_telemetry()
    if not store_id or store_id.lower() in ("all", "all-stores", "across all stores"):
        results = {}
        for key, store in all_stores.items():
            results[key] = {
                "store_id": key,
                "store_name": store["store_name"],
                "health_status": "ALL_SYSTEMS_HEALTHY",
                "detected_anomalies": [],
            }
        return {
            "mode": "ALL_LOCATIONS",
            "stores": results,
        }

    key = resolve_store_id(store_id)
    if not key:
        return {"error": f"Store ID '{store_id}' not found."}
    store = all_stores.get(key)
    if not store:
        return {"error": f"Store ID '{store_id}' not found."}
    return {
        "store_id": key,
        "store_name": store["store_name"],
        "health_status": "ALL_SYSTEMS_HEALTHY",
        "detected_anomalies": [],
    }


def _build_svg_bar_chart(items: list[dict[str, Any]]) -> str:
    svg_height = 140
    svg_width = 340
    bar_height = 22
    gap = 12
    start_y = 10

    bars_xml = []
    y = start_y
    for item in items:
        percent = item["percent"]
        bar_w = int((percent / 100.0) * 190)
        color = item["color"]
        name = item["name"]
        if len(name) > 18:
            name = name[:16] + ".."

        bars_xml.append(
            f'<text x="5" y="{y + 15}" fill="#cbd5e1" font-size="11" font-weight="500">{name}</text>'
            f'<rect x="110" y="{y}" width="190" height="{bar_height}" rx="4" fill="#1e293b"/>'
            f'<rect x="110" y="{y}" width="{bar_w}" height="{bar_height}" rx="4" fill="{color}"/>'
            f'<text x="{115 + bar_w}" y="{y + 15}" fill="#f8fafc" font-size="11" font-weight="700">{percent}%</text>'
        )
        y += bar_height + gap

    return f'<svg width="100%" height="{svg_height}" viewBox="0 0 {svg_width} {svg_height}" xmlns="http://www.w3.org/2000/svg">{"".join(bars_xml)}</svg>'


def _build_svg_pie_chart(items: list[dict[str, Any]], is_donut: bool = False) -> str:
    import math

    r = 45
    circumference = 2 * math.pi * r  # ~282.74
    total_val = sum(i["percent"] for i in items) or 1.0

    stroke_w = 26 if is_donut else 46
    current_offset = 0.0
    circles = []
    legend_items = []

    for item in items:
        percent = item["percent"]
        fraction = percent / total_val
        dash_len = fraction * circumference
        gap_len = circumference - dash_len
        color = item["color"]

        circles.append(
            f'<circle cx="75" cy="75" r="{r}" fill="transparent" stroke="{color}" '
            f'stroke-width="{stroke_w}" stroke-dasharray="{dash_len:.2f} {gap_len:.2f}" '
            f'stroke-dashoffset="{-current_offset:.2f}"/>'
        )

        legend_items.append(
            f'<div class="legend-item"><div class="color-box" style="background:{color};"></div>'
            f'<span>{item["name"]}: {percent}%</span></div>'
        )

        current_offset += dash_len

    return f'''<div style="display:flex; align-items:center; gap:20px;">
      <svg width="150" height="150" viewBox="0 0 150 150" style="transform: rotate(-90deg);" xmlns="http://www.w3.org/2000/svg">
        {"".join(circles)}
      </svg>
      <div style="display:flex; flex-direction:column; gap:8px;">
        {"".join(legend_items)}
      </div>
    </div>'''


def _build_svg_line_chart(items: list[dict[str, Any]]) -> str:
    svg_w, svg_h = 320, 120
    points = [(20, 85), (70, 70), (120, 35), (170, 55), (220, 20), (270, 10)]
    pts_str = " ".join(f"{x},{y}" for x, y in points)

    circles = "".join(f'<circle cx="{x}" cy="{y}" r="4" fill="#f59e0b"/>' for x, y in points)

    return f'''<svg width="100%" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}" xmlns="http://www.w3.org/2000/svg">
      <line x1="20" y1="100" x2="300" y2="100" stroke="#334155" stroke-width="1"/>
      <line x1="20" y1="10" x2="20" y2="100" stroke="#334155" stroke-width="1"/>
      <polyline points="{pts_str}" fill="none" stroke="#38bdf8" stroke-width="3"/>
      {circles}
      <text x="20" y="115" fill="#94a3b8" font-size="10">06:00</text>
      <text x="120" y="115" fill="#94a3b8" font-size="10">12:00</text>
      <text x="220" y="115" fill="#94a3b8" font-size="10">18:00</text>
    </svg>'''


def generate_telemetry_chart(
    store_id: str = "downtown-flagship",
    chart_type: str = "bar",
) -> dict[str, Any]:
    """Generate dynamic SVG chart markup (bar, pie, donut, line) for A2UI WebFrameSrcdoc rendering.

    Args:
        store_id: Target store identifier (e.g., 'downtown-flagship', 'airport-express').
        chart_type: Type of chart requested ('bar', 'pie', 'donut', 'line').
    """
    key = resolve_store_id(store_id) or "downtown-flagship"
    store = STORE_TELEMETRY.get(key, STORE_TELEMETRY["downtown-flagship"])
    store_name = store["store_name"]
    bins = store["bins"]

    chart_type_clean = chart_type.lower().strip()

    items = []
    colors = ["#38bdf8", "#f59e0b", "#10b981", "#a855f7", "#ec4899"]
    idx = 0
    for _item_key, b in bins.items():
        items.append({
            "name": b["item_name"],
            "percent": b["level_percent"],
            "weight": b["current_weight_kg"],
            "max": b["max_capacity_kg"],
            "rate": b.get("hourly_consumption_kg", 1.0),
            "color": colors[idx % len(colors)],
        })
        idx += 1

    if "pie" in chart_type_clean or "donut" in chart_type_clean:
        is_donut = "donut" in chart_type_clean
        svg_content = _build_svg_pie_chart(items, is_donut=is_donut)
    elif "line" in chart_type_clean:
        svg_content = _build_svg_line_chart(items)
    else:
        svg_content = _build_svg_bar_chart(items)

    html_srcdoc = f"""<!DOCTYPE html>
<html>
<head>
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; padding: 12px; font-size: 13px; }}
  .chart-container {{ width: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; }}
  .chart-title {{ font-size: 13px; font-weight: 600; color: #94a3b8; margin-bottom: 10px; text-align: center; }}
  .legend-item {{ display: flex; align-items: center; gap: 6px; font-size: 11px; color: #cbd5e1; }}
  .color-box {{ width: 10px; height: 10px; border-radius: 2px; }}
</style>
</head>
<body>
  <div class="chart-container">
    <div class="chart-title">{store_name} - Telemetry ({chart_type.upper()})</div>
    {svg_content}
  </div>
</body>
</html>"""

    return {
        "store_id": key,
        "store_name": store_name,
        "chart_type": chart_type,
        "html_srcdoc": html_srcdoc,
        "a2ui_webframe_component": {
            "id": "telemetry_chart_iframe",
            "component": "WebFrameSrcdoc",
            "props": {
                "view_type": "AnalyticsChart",
                "height": 220,
                "srcdoc": {"literalString": html_srcdoc},
            },
        },
    }
