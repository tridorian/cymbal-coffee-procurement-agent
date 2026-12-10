# Copyright 2026 Google LLC

import json
import re

import pytest
from google.adk.models import LlmResponse
from google.genai import types

import app.database as database
from app.a2ui_config import GE_COMPOSITE_CATALOG_ID, validate_a2ui_message
from app.agent import a2ui_callback


@pytest.fixture
def healthy_db(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "cb.db"))
    monkeypatch.setattr(database, "randomize_telemetry_jitter", lambda: None)
    database.init_db()
    with database.get_connection() as conn:
        conn.execute(
            "UPDATE inventory_items SET level_percent = 70, "
            "current_weight_kg = max_capacity_kg * 0.7, status = 'OPTIMAL'"
        )
        conn.commit()
    return database


def _messages(res):
    out = []
    for part in res.content.parts[1:]:
        payload = re.search(
            rb"<a2a_datapart_json>(.*?)</a2a_datapart_json>", part.inline_data.data
        )
        out.append(json.loads(payload.group(1))["data"])
    return out


def test_a2ui_callback_with_tag():
    """a2ui_callback with <a2ui-json> tag extracts text summary and A2UI DataParts."""
    resp = LlmResponse(
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    text='Confirmation text:\n<a2ui-json>[{"id":"c1","type":"Text","text":"Hello"}]</a2ui-json>'
                )
            ],
        )
    )
    res = a2ui_callback(None, resp)
    assert res is not None
    assert len(res.content.parts) >= 2
    assert res.content.parts[0].text == "Confirmation text:"
    assert b"<a2a_datapart_json>" in res.content.parts[1].inline_data.data
    payload = re.search(
        rb"<a2a_datapart_json>(.*?)</a2a_datapart_json>",
        res.content.parts[2].inline_data.data,
    )
    assert payload is not None
    message = json.loads(payload.group(1))["data"]
    assert "updateComponents" in message
    validate_a2ui_message(message)


def test_a2ui_callback_without_tag_bare_json():
    """a2ui_callback without tags truncates summary before bare JSON."""
    resp = LlmResponse(
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    text='Purchase order confirmed:{"kind":"data","metadata":{"mimeType":"application/json+a2ui"},"data":{"beginRendering":{"surfaceId":"s1","root":"c1"}}}'
                )
            ],
        )
    )
    res = a2ui_callback(None, resp)
    assert res is not None
    assert res.content.parts[0].text == "Purchase order confirmed:"
    assert "{" not in res.content.parts[0].text


def test_a2ui_callback_no_json():
    """a2ui_callback on plain text response returns None."""
    resp = LlmResponse(
        content=types.Content(
            role="model", parts=[types.Part(text="Just normal response text.")]
        )
    )
    res = a2ui_callback(None, resp)
    assert res is None


def test_a2ui_callback_valid_v09_card_keeps_model_text_and_card():
    card = json.dumps(
        [
            {"version": "v0.9", "createSurface": {"surfaceId": "m", "catalogId": GE_COMPOSITE_CATALOG_ID}},
            {
                "version": "v0.9",
                "updateComponents": {
                    "surfaceId": "m",
                    "components": [
                        {"id": "root", "component": "MaterialCard", "children": ["t"]},
                        {"id": "t", "component": "MaterialText", "text": "Hi"},
                    ],
                },
            },
        ]
    )
    resp = LlmResponse(
        content=types.Content(
            role="model",
            parts=[types.Part(text=f"Custom view.\n<a2ui-json>{card}</a2ui-json>")],
        )
    )
    res = a2ui_callback(None, resp)
    assert res.content.parts[0].text == "Custom view."
    messages = _messages(res)
    assert messages[0]["createSurface"]["surfaceId"] == "m"


def test_a2ui_callback_invalid_model_card_falls_back_to_live_card(healthy_db):
    """A broken model card is replaced by the live card and its prose is dropped."""
    bad = json.dumps(
        [
            {"version": "v0.9", "createSurface": {"surfaceId": "m", "catalogId": GE_COMPOSITE_CATALOG_ID}},
            {
                "version": "v0.9",
                "updateComponents": {
                    "surfaceId": "m",
                    "components": [
                        {"id": "root", "component": "MaterialCard", "children": ["ghost"]}
                    ],
                },
            },
        ]
    )
    resp = LlmResponse(
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    text=f"2 critical bins and equipment warnings!\n<a2ui-json>{bad}</a2ui-json>"
                )
            ],
        )
    )
    res = a2ui_callback(None, resp)
    summary = res.content.parts[0].text
    assert "critical" not in summary.lower() and "warnings" not in summary.lower()
    assert "nominal" in summary  # healthy DB -> equipment card is green
    messages = _messages(res)
    assert [next(k for k in m if k != "version") for m in messages] == [
        "createSurface",
        "updateComponents",
        "updateDataModel",
    ]
    assert messages[0]["createSurface"]["surfaceId"] == "equipment_diagnostic"
