# Copyright 2026 Google LLC

"""Unit tests for 12-hub / 4-region DB, auto-wake simulation, Light/Dark Mode, composable ops tools & 5 business cards."""

from __future__ import annotations

import datetime
import json

import pytest

from app import database as db
from app.a2ui_cockpit import build_fleet_canvas_cockpit_card
from app.a2ui_config import validate_a2ui_messages
from app.a2ui_data import get_theme_mode, set_theme_mode
from app.a2ui_generator import (
    build_budget_spend_card,
    build_exec_morning_brief_card,
    build_fleet_inventory_card,
    build_preventive_maintenance_card,
    build_store_onboarding_card,
    build_subscription_churn_card,
    build_supplier_sla_card,
    build_visual_chart_card,
    get_scenario_card,
    route_action,
)
from app.tools import operations as ops
from app.tools import telemetry as tel


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    p = str(tmp_path / "test_cymbal_business.db")
    monkeypatch.setattr(db, "DB_PATH", p)
    monkeypatch.setattr(db, "randomize_telemetry_jitter", lambda: None)
    tel.SIMULATION_STATE["auto_wake"] = False
    tel.SIMULATION_STATE["manually_paused"] = False
    tel.SIMULATION_STATE["is_active"] = False
    db.init_db()
    return p


def _all_charts(messages: list[dict]) -> dict[str, dict]:
    for m in messages:
        if "updateDataModel" in m:
            return m["updateDataModel"].get("value", {}).get("charts", {})
    return {}


def _check_no_xoffset_in_layer(spec: dict) -> None:
    if "layer" in spec:
        for layer_item in spec["layer"]:
            enc = layer_item.get("encoding", {})
            assert "xOffset" not in enc, f"xOffset inside layer breaks GE VegaChart: {spec}"
            assert "yOffset" not in enc
            mark = layer_item.get("mark")
            mark_type = mark.get("type") if isinstance(mark, dict) else mark
            if mark_type == "bar":
                # Unbound datum-only bar tracks produce MNaN SVG paths in Studio/Vega
                for axis in ("x", "y"):
                    if axis in enc and isinstance(enc[axis], dict):
                        assert "datum" not in enc[axis], f"Bar encoding uses unbound datum on {axis}: {spec}"


def test_12_stores_4_regions_and_historical_tables(isolated_db):
    stores = db.get_all_stores_telemetry()
    assert len(stores) == 12
    regions = {s["region"] for s in stores.values()}
    assert regions == {"US West", "Canada & Northeast", "US Central", "LATAM"}
    assert len(db.get_monthly_spend_history()) == 24
    assert len(db.get_daily_consumption_history()) == 56
    assert len(db.get_store_onboarding()) == 5
    assert len(db.get_supplier_metrics()) == 7
    assert len(db.get_equipment_maintenance()) == 6
    assert len(db.get_subscription_accounts()) == 6


def test_auto_wake_and_15min_idle_spindown(isolated_db):
    tel.SIMULATION_STATE["auto_wake"] = True
    tel.SIMULATION_STATE["manually_paused"] = False
    tel.SIMULATION_STATE["is_active"] = False

    assert tel.touch_simulation_session() is True
    assert tel.SIMULATION_STATE["is_active"] is True

    # Simulate 20 minutes of inactivity -> auto spin-down
    tel.SIMULATION_STATE["last_activity_at"] = (
        datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=20)
    )
    assert tel.check_simulation_timeout() is False
    assert tel.SIMULATION_STATE["is_active"] is False

    # Manual pause shows standby banner and disables auto-wake until resumed
    tel.pause_simulation()
    assert tel.touch_simulation_session() is False
    card = build_fleet_inventory_card()
    assert "sim_banner" in {c["id"] for m in card if "updateComponents" in m for c in m["updateComponents"]["components"]}
    tel.resume_simulation()
    assert tel.SIMULATION_STATE["is_active"] is True


def test_light_dark_theme_toggle_and_canvas_autoopen(isolated_db):
    assert get_theme_mode() == "dark"
    set_theme_mode("light")
    assert get_theme_mode() == "light"

    cockpit_light = build_fleet_canvas_cockpit_card()
    root = next(c for m in cockpit_light if "updateComponents" in m for c in m["updateComponents"]["components"] if c["id"] == "root")
    assert root["autoOpen"] is True
    assert cockpit_light[0]["createSurface"]["theme"]["primaryColor"] == "#00695C"
    charts = _all_charts(cockpit_light)
    assert charts["fleet_bars"]["config"]["background"] == "#FFFFFF"

    msgs = get_scenario_card("dark mode please")
    assert get_theme_mode() == "dark"
    assert msgs[0]["createSurface"]["surfaceId"] == "fleet_inventory"

    route_action("fleet_menu", {"choice": "toggle_theme"})
    assert get_theme_mode() == "light"


def test_all_5_business_cards_valid_and_no_xoffset_in_layer(isolated_db):
    builders = [
        ("exec_morning_brief", build_exec_morning_brief_card()),
        ("store_onboarding", build_store_onboarding_card()),
        ("supplier_sla", build_supplier_sla_card()),
        ("preventive_maintenance", build_preventive_maintenance_card()),
        ("subscription_churn", build_subscription_churn_card()),
        ("budget_spend", build_budget_spend_card()),
        ("visual_chart", build_visual_chart_card("all")),
        ("fleet_command_center", build_fleet_canvas_cockpit_card()),
    ]
    for expected_sid, msgs in builders:
        assert msgs[0]["createSurface"]["surfaceId"] == expected_sid
        validate_a2ui_messages(msgs)
        raw = json.dumps(msgs)
        assert raw.isascii()
        for spec in _all_charts(msgs).values():
            _check_no_xoffset_in_layer(spec)
    set_theme_mode("light")
    for fn in (
        build_exec_morning_brief_card,
        build_store_onboarding_card,
        build_supplier_sla_card,
        build_preventive_maintenance_card,
        build_subscription_churn_card,
        build_budget_spend_card,
    ):
        msgs = fn()
        validate_a2ui_messages(msgs)
        for spec in _all_charts(msgs).values():
            assert spec["config"]["background"] == "#FFFFFF"


def test_live_mutations_and_composable_ops_tools(isolated_db):
    # Onboarding advance
    route_action("advance_onboarding_ROLL-204", {})
    roll = next(r for r in db.get_store_onboarding() if r["rollout_id"] == "ROLL-204")
    assert roll["pct_complete"] == 75

    # Preventive maintenance dispatch + Equipment SOP citations
    maint_card = build_preventive_maintenance_card()
    assert "CSOP-3010-4.3" in json.dumps(maint_card)
    route_action("dispatch_tech_PM-102", {})
    t102 = next(t for t in db.get_equipment_maintenance() if t["ticket_id"] == "PM-102")
    assert t102["status"] == "DISPATCHED"

    # Churn outreach
    route_action("csm_outreach_ACCT-NE-14", {})
    acct = next(a for a in db.get_subscription_accounts() if a["account_id"] == "ACCT-NE-14")
    assert acct["csm_status"] == "OUTREACH_SCHEDULED"

    # Composable ADK / REST tools
    assert ops.get_executive_morning_brief("Canada & Northeast")["regions"][0]["hubs"] == 3
    assert ops.get_supplier_sla_metrics()["below_target_count"] >= 2
    assert ops.lookup_equipment_sop_mapping("grinder")["matched_sops"][0]["clause_id"] == "CSOP-3010-4.3"
    assert ops.get_subscription_churn_risk()["at_risk_count"] >= 2
    assert ops.get_store_onboarding_pipeline()["total_rollouts"] == 5
