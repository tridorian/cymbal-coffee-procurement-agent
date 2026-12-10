# Copyright 2026 Google LLC

from unittest.mock import AsyncMock, MagicMock

import pytest
from a2a import types

import app.database as database
from app.app_utils.a2a import (
    _A2UI_V08_EXTENSION_URI,
    _A2UI_V09_EXTENSION_URI,
    _ADK_AGENT_EXECUTOR_EXTENSION_URI,
    CustomA2aAgentExecutor,
    _activate_a2ui_version,
    _default_capabilities,
    _has_complete_a2ui_surface,
    _scope_a2ui_surface_ids,
    action_to_query,
    extract_a2ui_action,
    parse_a2ui_action,
    route_a2ui_action,
)
from app.app_utils.telemetry import setup_telemetry

_GE_CATALOG = (
    "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/"
    "gemini_enterprise_composite_catalog.json"
)


@pytest.fixture
def healthy_db(monkeypatch, tmp_path):
    """Isolated, jitter-free, fully healthy database."""
    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "a2a.db"))
    monkeypatch.setattr(database, "randomize_telemetry_jitter", lambda: None)
    database.init_db()
    with database.get_connection() as conn:
        conn.execute(
            "UPDATE inventory_items SET level_percent = 70, "
            "current_weight_kg = max_capacity_kg * 0.7, status = 'OPTIMAL'"
        )
        conn.commit()
    return database


def test_default_capabilities():
    """Test _default_capabilities builds valid AgentCapabilities with A2UI extensions."""
    caps = _default_capabilities()
    assert caps.streaming is False
    assert len(caps.extensions) > 0
    uris = [ext.uri for ext in caps.extensions]
    assert _ADK_AGENT_EXECUTOR_EXTENSION_URI in uris
    # v0.9 ONLY (like Google's official GE sample); advertising v0.8 made
    # clients negotiate v0.8 and downgrade Material cards to plain text.
    assert uris.count(_A2UI_V08_EXTENSION_URI) == 0
    assert uris.count(_A2UI_V09_EXTENSION_URI) == 1
    a2ui_extension = next(ext for ext in caps.extensions if "a2ui/v0.9" in ext.uri)
    assert a2ui_extension.params == {"supportedCatalogIds": [_GE_CATALOG]}


def test_setup_telemetry():
    """Test setup_telemetry executes without throwing errors."""
    setup_telemetry()


def test_has_complete_a2ui_surface_requires_create_and_update():
    create = types.Part(
        root=types.DataPart(data={"version": "v0.9", "createSurface": {}})
    )
    update = types.Part(
        root=types.DataPart(data={"version": "v0.9", "updateComponents": {}})
    )

    assert not _has_complete_a2ui_surface([])
    assert not _has_complete_a2ui_surface([create])
    assert _has_complete_a2ui_surface([create, update])


def _context(requested=()):
    context = MagicMock()
    context.requested_extensions = set(requested)
    context.message = None
    return context


def _card():
    card = MagicMock()
    card.capabilities.extensions = [types.AgentExtension(uri=_A2UI_V09_EXTENSION_URI)]
    return card


def test_activate_a2ui_version_defaults_to_v09():
    context = _context()
    assert _activate_a2ui_version(context, _card()) == "0.9"
    context.add_activated_extension.assert_called_once_with(_A2UI_V09_EXTENSION_URI)


def test_activate_a2ui_version_honors_explicit_v08_only():
    context = _context({_A2UI_V08_EXTENSION_URI})
    assert _activate_a2ui_version(context, _card()) == "0.8"
    context.add_activated_extension.assert_called_once_with(_A2UI_V08_EXTENSION_URI)
    both = _context({_A2UI_V08_EXTENSION_URI, _A2UI_V09_EXTENSION_URI})
    assert _activate_a2ui_version(both, _card()) == "0.9"


def test_parse_a2ui_action_v09_first_then_v08():
    v09 = {
        "version": "v0.9",
        "action": {"name": "reorder_form_airport-express_oat-milk", "context": {"prompt": "x", "qty": 4}},
    }
    assert parse_a2ui_action(v09) == {
        "name": "reorder_form_airport-express_oat-milk",
        "context": {"prompt": "x", "qty": 4},
    }
    v08 = {
        "userAction": {
            "name": "track_delivery",
            "context": [{"key": "message", "value": {"literalString": "Track PO-1"}}],
        }
    }
    assert parse_a2ui_action(v08) == {
        "name": "track_delivery",
        "context": {"message": "Track PO-1"},
    }
    both = {"version": "v0.9", "action": {"name": "a"}, "userAction": {"name": "b"}}
    assert parse_a2ui_action(both)["name"] == "a"
    for junk in (None, "text", {}, {"action": "nope"}, {"action": {"name": 3}}, {"userAction": []}):
        assert parse_a2ui_action(junk) is None


def test_extract_a2ui_action_and_query_fallbacks():
    message = MagicMock()
    message.parts = [
        types.Part(root=types.TextPart(text="hi")),
        types.Part(root=types.DataPart(data={"version": "v0.9", "action": {"name": "view_budget", "context": {}}})),
    ]
    action = extract_a2ui_action(message)
    assert action["name"] == "view_budget"
    assert extract_a2ui_action(None) is None
    assert action_to_query({"name": "some_unknown_thing", "context": {"prompt": " Show X "}}) == "Show X"
    assert action_to_query({"name": "some_unknown_thing", "context": {}}) == "some unknown thing"


def test_route_a2ui_action_returns_card_or_none(healthy_db):
    query, messages = route_a2ui_action(
        {"name": "view_budget", "context": {"prompt": "Compare spend"}}
    )
    assert query == "Compare spend"
    assert messages[0]["createSurface"]["surfaceId"] == "budget_spend"
    query, messages = route_a2ui_action({"name": "mystery", "context": {"prompt": "hello"}})
    assert messages is None and query == "hello"


def test_scope_a2ui_surface_ids_uses_same_task_suffix():
    messages = [
        {
            "version": "v0.9",
            "createSurface": {"surfaceId": "cardSurface", "catalogId": "catalog"},
        },
        {
            "version": "v0.9",
            "updateComponents": {"surfaceId": "cardSurface", "components": []},
        },
    ]

    _scope_a2ui_surface_ids(messages, "task-1234")

    assert messages[0]["createSurface"]["surfaceId"] == "cardSurface-task1234"
    assert (
        messages[1]["updateComponents"]["surfaceId"]
        == messages[0]["createSurface"]["surfaceId"]
    )


def _executor(run_async=None):
    agent = MagicMock()
    agent.name = "test_agent"
    runner = MagicMock()
    session_service = AsyncMock()
    session = MagicMock()
    session.id = "s1"
    session_service.get_session.return_value = session
    runner.session_service = session_service
    runner.run_async = run_async or MagicMock(side_effect=AssertionError("LLM must not run"))
    return CustomA2aAgentExecutor(agent=agent, runner=runner, agent_card=_card())


def _task_context(user_input, message=None, extensions=(_A2UI_V09_EXTENSION_URI,)):
    context = MagicMock()
    context.get_user_input.return_value = user_input
    context.requested_extensions = set(extensions)
    context.message = message
    task = MagicMock()
    task.id = "t1"
    task.context_id = "c1"
    context.current_task = task
    return context


def _final_parts(event_queue):
    final_event = event_queue.enqueue_event.call_args_list[-1].args[0]
    return final_event.status.message.parts


def _split(parts):
    texts = [p.root.text for p in parts if isinstance(p.root, types.TextPart)]
    data = [p.root.data for p in parts if isinstance(p.root, types.DataPart)]
    return texts, data


@pytest.mark.asyncio
async def test_custom_a2a_executor_recognized_intent_skips_llm(healthy_db):
    """A recognized query gets the live card and card-derived text, no LLM call."""
    executor = _executor()
    context = _task_context("Check status")
    event_queue = AsyncMock()

    await executor.execute(context, event_queue)

    context.add_activated_extension.assert_called_once_with(_A2UI_V09_EXTENSION_URI)
    texts, data = _split(_final_parts(event_queue))
    assert [next(k for k in m if k != "version") for m in data] == [
        "createSurface",
        "updateComponents",
        "updateDataModel",
    ]
    assert data[0]["createSurface"]["catalogId"] == _GE_CATALOG
    assert (
        data[0]["createSurface"]["surfaceId"]
        == data[1]["updateComponents"]["surfaceId"]
        == data[2]["updateDataModel"]["surfaceId"]
        == "fleet_inventory-t1"
    )
    assert len(texts) == 1
    assert "nothing needs action" in texts[0]  # healthy DB -> nominal text


@pytest.mark.asyncio
async def test_custom_a2a_executor_v09_button_click_routes_without_llm(healthy_db):
    click = MagicMock()
    click.parts = [
        types.Part(
            root=types.DataPart(
                data={
                    "version": "v0.9",
                    "action": {
                        "name": "open_canvas_fleet",
                        "context": {"prompt": "Open the full fleet command center"},
                    },
                }
            )
        )
    ]
    executor = _executor()
    context = _task_context("Open the full fleet command center", message=click)
    event_queue = AsyncMock()

    await executor.execute(context, event_queue)

    texts, data = _split(_final_parts(event_queue))
    assert data[0]["createSurface"]["surfaceId"] == "fleet_command_center-t1"
    components = {c["id"]: c for c in data[1]["updateComponents"]["components"]}
    assert components["root"]["component"] == "Canvas"
    assert components["tabs"]["component"] == "MaterialTabs"
    assert all(c["component"] != "IFrameSrcdoc" for c in components.values())
    assert "Live Fleet Command Center" in texts[0]
    executor._runner.run_async.assert_not_called()


@pytest.mark.asyncio
async def test_custom_a2a_executor_submit_po_action_creates_po_once(healthy_db):
    def click():
        message = MagicMock()
        message.parts = [
            types.Part(
                root=types.DataPart(
                    data={
                        "version": "v0.9",
                        "action": {
                            "name": "submit_po_union-square_whole-milk",
                            "context": {"prompt": "Place order", "qty": 6, "expedited": True},
                        },
                    }
                )
            )
        ]
        return message

    for _ in range(2):  # double click
        event_queue = AsyncMock()
        await _executor().execute(_task_context("Place order", click()), event_queue)
        texts, data = _split(_final_parts(event_queue))
        assert data[0]["createSurface"]["surfaceId"] == "po_confirmation-t1"
    pos = database.get_purchase_orders("union-square")
    assert len(pos) == 1 and pos[0]["quantity_kg"] == 6.0
    assert pos[0]["po_number"] in texts[0]


@pytest.mark.asyncio
async def test_custom_a2a_executor_v08_user_action_still_routes(healthy_db):
    message = MagicMock()
    message.parts = [
        types.Part(
            root=types.DataPart(
                data={"userAction": {"name": "view_budget", "context": [{"key": "message", "value": {"literalString": "x"}}]}}
            )
        )
    ]
    event_queue = AsyncMock()
    await _executor().execute(
        _task_context("x", message, extensions=(_A2UI_V08_EXTENSION_URI,)), event_queue
    )
    _texts, data = _split(_final_parts(event_queue))
    assert "beginRendering" in data[0]  # explicit v0.8 client gets the downgrade
    assert "surfaceUpdate" in data[1]


@pytest.mark.asyncio
async def test_custom_a2a_executor_uses_valid_model_surface_for_novel_asks(healthy_db):
    """Novel asks keep a schema-valid model card and its prose."""
    model_surface = (
        f'<a2ui-json>[{{"version":"v0.9","createSurface":{{"surfaceId":"x","catalogId":"{_GE_CATALOG}"}}}},'
        '{"version":"v0.9","updateComponents":{"surfaceId":"x","components":['
        '{"id":"root","component":"MaterialCard","children":["t"]},'
        '{"id":"t","component":"MaterialText","text":"Hello"}]}}]</a2ui-json>'
    )
    import json as _json

    blob = (
        b"<a2a_datapart_json>"
        + _json.dumps(
            {
                "kind": "data",
                "metadata": {"mimeType": "application/json+a2ui"},
                "data": msg,
            }
        ).encode()
        + b"</a2a_datapart_json>"
        for msg in _json.loads(model_surface[len("<a2ui-json>") : -len("</a2ui-json>")])
    )
    parts = []
    for item in blob:
        part = MagicMock(spec=["inline_data"])
        part.text = None
        part.inline_data.data = item
        parts.append(part)
    text_part = MagicMock(spec=["text"])
    text_part.text = "Here is a custom view."
    event = MagicMock()
    event.content.parts = [text_part, *parts]

    async def run_async(*args, **kwargs):
        yield event

    executor = _executor(run_async)
    event_queue = AsyncMock()
    await executor.execute(_task_context("zzz qqq novel ask"), event_queue)
    texts, data = _split(_final_parts(event_queue))
    assert texts == ["Here is a custom view."]
    assert data[0]["createSurface"]["surfaceId"] == "x-t1"


@pytest.mark.asyncio
async def test_custom_a2a_executor_invalid_model_surface_falls_back_to_live_card(healthy_db):
    part = MagicMock(spec=["inline_data"])
    part.text = None
    part.inline_data.data = (
        b'<a2a_datapart_json>{"kind":"data","metadata":{"mimeType":"application/json+a2ui"},'
        b'"data":{"version":"v0.9","createSurface":{"surfaceId":"bad","catalogId":"'
        + _GE_CATALOG.encode()
        + b'"}}}</a2a_datapart_json>'
    )
    part2 = MagicMock(spec=["inline_data"])
    part2.text = None
    part2.inline_data.data = (
        b'<a2a_datapart_json>{"kind":"data","metadata":{"mimeType":"application/json+a2ui"},'
        b'"data":{"version":"v0.9","updateComponents":{"surfaceId":"bad","components":['
        b'{"id":"root","component":"MaterialCard","children":["ghost"]}]}}}</a2a_datapart_json>'
    )
    text_part = MagicMock(spec=["text"])
    text_part.text = "All equipment is nominal and 2 warnings are active."
    event = MagicMock()
    event.content.parts = [text_part, part, part2]

    async def run_async(*args, **kwargs):
        yield event

    event_queue = AsyncMock()
    await _executor(run_async).execute(_task_context("zzz qqq novel ask"), event_queue)
    texts, data = _split(_final_parts(event_queue))
    # the model prose mentioned equipment, so the live equipment card answers it
    assert data[0]["createSurface"]["surfaceId"] == "equipment_diagnostic-t1"
    assert "2 warnings" not in texts[0]  # contradictory prose is dropped
    assert "nominal" in texts[0]  # healthy DB -> truthful card-derived text
