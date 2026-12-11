# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Attach A2A (Agent2Agent) endpoints to the FastAPI app.

func:`attach_a2a_routes` registers the dynamic
agent-card endpoint and the JSON-RPC endpoint so the same app serves A2A
alongside the adk_api routes, reachable by A2A clients and Gemini Enterprise A2A
registration.
"""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

from a2a import types, utils
from a2a.server import agent_execution, events, tasks
from a2a.server.apps import A2AFastAPIApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import TaskStore
from a2a.types import AgentCapabilities, AgentExtension
from a2a.utils import errors as a2a_errors
from a2a.utils.constants import (
    AGENT_CARD_WELL_KNOWN_PATH,
    EXTENDED_AGENT_CARD_PATH,
)
from a2ui.a2a.extension import try_activate_a2ui_extension
from a2ui.schema.constants import VERSION_0_8, VERSION_0_9
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.genai import types as genai_types
from jsonschema import ValidationError

if TYPE_CHECKING:
    from fastapi import FastAPI
    from google.adk.agents import BaseAgent
    from google.adk.runners import Runner

# URI advertised on the agent card describing the executor extension shipped
# by ADK. Kept as a module-level constant so callers can override or extend
# the capabilities list when needed.
_ADK_AGENT_EXECUTOR_EXTENSION_URI = (
    "https://google.github.io/adk-docs/a2a/a2a-extension/"
)
_A2UI_V08_EXTENSION_URI = "https://a2ui.org/a2a-extension/a2ui/v0.8"
_A2UI_V09_EXTENSION_URI = "https://a2ui.org/a2a-extension/a2ui/v0.9"


def _default_capabilities() -> AgentCapabilities:
    """Returns the default A2A capabilities used by scaffolded projects."""
    # Import A2UI extensions to advertise declarative UI support
    from app.a2ui_config import get_a2ui_extensions

    return AgentCapabilities(
        # The A2A endpoint currently returns JSON-RPC responses, not SSE.
        # Advertising streaming=True causes Gemini Enterprise / Agentspace to
        # call it as an SSE endpoint and fail with:
        # "Expected response header Content-Type to contain 'text/event-stream', got 'application/json'".
        streaming=False,
        extensions=[
            AgentExtension(
                uri=_ADK_AGENT_EXECUTOR_EXTENSION_URI,
                description=("Ability to use the new agent executor implementation"),
            ),
            *get_a2ui_extensions(),
        ],
    )


logger = logging.getLogger(__name__)


def _activate_a2ui_version(
    context: agent_execution.RequestContext,
    agent_card: types.AgentCard,
) -> str:
    """Return the A2UI version to emit; v0.9 unless v0.8 is explicitly requested.

    The agent card advertises v0.9 only (like Google's official Gemini
    Enterprise sample). Clients that send no extension header still get v0.9
    Material cards. v0.8 is only used when a client explicitly asks for it
    without also accepting v0.9.
    """
    requested = set(getattr(context, "requested_extensions", None) or ())
    version = _negotiate_a2ui_version(context, agent_card, requested)
    logger.info(
        "Incoming A2A requested_extensions=%s activated_a2ui=%s", sorted(requested), version
    )
    if any("a2ui/v1.0" in uri or "a2ui/v1_0" in uri for uri in requested):
        logger.info(
            "Host advertised A2UI v1.0; agent currently serves v0.9 - "
            "see docs/A2UI_COMPATIBILITY.md"
        )
    return version


def _negotiate_a2ui_version(context, agent_card, requested: set) -> str:
    active_version = try_activate_a2ui_extension(context, agent_card)
    if active_version:
        return active_version

    if _A2UI_V08_EXTENSION_URI in requested and _A2UI_V09_EXTENSION_URI not in requested:
        context.add_activated_extension(_A2UI_V08_EXTENSION_URI)
        logger.info("Client explicitly requested A2UI v0.8; using the v0.8 downgrade.")
        return VERSION_0_8

    context.add_activated_extension(_A2UI_V09_EXTENSION_URI)
    logger.info("No A2UI extension negotiated; defaulting to A2UI v0.9.")
    return VERSION_0_9


def _literal(value):
    if isinstance(value, dict):
        for key in ("literalString", "literalNumber", "literalBoolean"):
            if key in value:
                return value[key]
    return value


def _context_to_dict(raw_context) -> dict:
    """Normalize a v0.9 dict context or a v0.8 key/value list into a dict."""
    if isinstance(raw_context, dict):
        return {k: _literal(v) for k, v in raw_context.items()}
    if isinstance(raw_context, list):
        return {
            item["key"]: _literal(item.get("value"))
            for item in raw_context
            if isinstance(item, dict) and "key" in item
        }
    return {}


def parse_a2ui_action(data) -> dict | None:
    """Extract ``{"name", "context"}`` from a client action DataPart payload.

    v0.9 clients send ``{"version": "v0.9", "action": {"name", "context"}}``;
    v0.8 clients send ``{"userAction": {"name", "context"}}``. v0.9 is tried
    first, then v0.8.
    """
    if not isinstance(data, dict):
        return None
    action = data.get("action")
    if isinstance(action, dict) and isinstance(action.get("name"), str):
        return {"name": action["name"], "context": _context_to_dict(action.get("context"))}
    event = action.get("event") if isinstance(action, dict) else None
    if isinstance(event, dict) and isinstance(event.get("name"), str):
        return {"name": event["name"], "context": _context_to_dict(event.get("context"))}
    user_action = data.get("userAction")
    if isinstance(user_action, dict):
        name = user_action.get("name") or user_action.get("actionName")
        if isinstance(name, str):
            return {"name": name, "context": _context_to_dict(user_action.get("context"))}
    return None


def extract_a2ui_action(message) -> dict | None:
    """Return the first A2UI action found in an A2A message's parts."""
    for part in getattr(message, "parts", None) or []:
        data_part = getattr(part, "root", part)
        action = parse_a2ui_action(getattr(data_part, "data", None))
        if action:
            return action
    return None


def action_to_query(action: dict) -> str:
    """Best natural-language query for an action the router does not know."""
    ctx = action.get("context") or {}
    for key in ("prompt", "message", "query"):
        value = ctx.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return str(action.get("name", "")).replace("_", " ").strip()


def _is_conversational(query: str) -> bool:
    """Open-ended explanatory asks go to the model; everything else is routed."""
    lowered = query.strip().lower()
    return lowered.startswith(("why ", "how come", "explain", "should i", "what happened", "tell me about"))


def route_a2ui_action(action: dict) -> tuple[str, list[dict] | None]:
    """Resolve an action to ``(query_text, deterministic_card_messages_or_None)``."""
    from app.a2ui_generator import route_action

    messages = route_action(action.get("name", ""), action.get("context") or {})
    return action_to_query(action), messages


def _has_complete_a2ui_surface(parts: list[types.Part]) -> bool:
    """Return whether parts contain both messages required to render a surface."""
    messages = [
        part.root.data
        for part in parts
        if isinstance(part.root, types.DataPart) and isinstance(part.root.data, dict)
    ]
    return any("createSurface" in message for message in messages) and any(
        "updateComponents" in message for message in messages
    )


def _scope_a2ui_surface_ids(
    messages: list[dict],
    scope: str,
) -> None:
    """Make every surface ID unique to one A2A task."""
    scoped_ids: dict[str, str] = {}
    safe_scope = "".join(character for character in scope if character.isalnum())[:12]
    for message in messages:
        for envelope in (
            "createSurface",
            "updateComponents",
            "updateDataModel",
            "deleteSurface",
            "beginRendering",
            "surfaceUpdate",
            "dataModelUpdate",
        ):
            payload = message.get(envelope)
            if not isinstance(payload, dict):
                continue
            surface_id = payload.get("surfaceId")
            if not isinstance(surface_id, str):
                continue
            scoped_ids.setdefault(
                surface_id,
                f"{surface_id}-{safe_scope}" if safe_scope else surface_id,
            )
            payload["surfaceId"] = scoped_ids[surface_id]


class CustomA2aAgentExecutor(agent_execution.AgentExecutor):
    """Executor that intercepts LLM text and A2UI DataParts and streams them to Gemini Enterprise as A2A Part messages."""

    def __init__(self, agent: BaseAgent, runner: Runner, agent_card: types.AgentCard):
        self._agent = agent
        self._runner = runner
        self._agent_card = agent_card
        self._user_id = "remote_agent"

    async def execute(
        self,
        context: agent_execution.RequestContext,
        event_queue: events.EventQueue,
    ) -> None:
        query = context.get_user_input()
        try:
            from app.tools.telemetry import touch_simulation_session

            touch_simulation_session()
        except Exception as ex:
            logger.debug("Simulation session touch skipped: %s", ex)
        active_a2ui_version = _activate_a2ui_version(context, self._agent_card)
        logger.info("Activated A2UI extension version: %s", active_a2ui_version)

        # Client button clicks: v0.9 {"version","action"} first, then v0.8 userAction.
        action_messages: list[dict] | None = None
        try:
            action = extract_a2ui_action(getattr(context, "message", None))
            if action:
                routed_query, action_messages = route_a2ui_action(action)
                if routed_query:
                    query = routed_query
                logger.info("A2UI action %s routed deterministically=%s", action["name"], action_messages is not None)
        except Exception as ex:
            logger.warning("Failed to route A2UI action: %s", ex)

        # Recognized intents (inventory, spend, reorder, equipment, ...) are
        # answered with the deterministic live-data card without an LLM round
        # trip, so the prose can never contradict the card.
        if action_messages is None and query and not _is_conversational(query):
            try:
                from app.a2ui_generator import match_scenario_card

                action_messages = match_scenario_card(query)
            except Exception as ex:
                logger.warning("Intent routing failed, falling back to the model: %s", ex)

        task = context.current_task

        if not task:
            if not context.message:
                return
            task = utils.new_task(context.message)
            await event_queue.enqueue_event(task)

        updater = tasks.TaskUpdater(event_queue, task.id, task.context_id)
        session_id = task.context_id

        from app.trace import (
            end_step,
            finish_turn,
            reset_active_turn_id,
            set_active_turn_id,
            start_step,
            start_turn,
        )

        trace_turn_id = start_turn("procurement", str(session_id), query)
        trace_token = set_active_turn_id(trace_turn_id)
        trace_state = {"status": "ok", "answer": "", "error": ""}

        try:
            await self._execute_turn(
                updater=updater,
                task=task,
                session_id=str(session_id),
                query=query,
                active_a2ui_version=active_a2ui_version,
                action_messages=action_messages,
                trace_turn_id=trace_turn_id,
                trace_state=trace_state,
                end_step=end_step,
                start_step=start_step,
            )
        finally:
            finish_turn(
                trace_turn_id,
                status=trace_state["status"],
                answer=trace_state["answer"],
                error=trace_state["error"],
            )
            reset_active_turn_id(trace_token)

    async def _execute_turn(
        self,
        *,
        updater: tasks.TaskUpdater,
        task: types.Task,
        session_id: str,
        query: str,
        active_a2ui_version: str,
        action_messages: list[dict] | None,
        trace_turn_id: str,
        trace_state: dict[str, str],
        end_step,
        start_step,
    ) -> None:

        session = await self._runner.session_service.get_session(
            app_name=self._agent.name,
            user_id=self._user_id,
            session_id=session_id,
        )
        if session is None:
            session = await self._runner.session_service.create_session(
                app_name=self._agent.name,
                user_id=self._user_id,
                state={},
                session_id=session_id,
            )

        await updater.start_work()

        content = genai_types.Content(role="user", parts=[{"text": query}])

        text_chunks: list[str] = []
        data_parts: list[types.Part] = []

        async def _run_llm():
            if action_messages is not None:
                for msg in action_messages:
                    for env in ("createSurface", "beginRendering"):
                        sid = (
                            (msg.get(env) or {}).get("surfaceId")
                            if isinstance(msg.get(env), dict)
                            else None
                        )
                        if isinstance(sid, str):
                            step_seq = start_step(
                                trace_turn_id,
                                kind="tool",
                                name=sid,
                                detail=f"Deterministic A2UI card: {sid}",
                            )
                            end_step(trace_turn_id, step_seq, status="done")
                            break
                return
            async for event in self._runner.run_async(
                user_id=self._user_id, session_id=session.id, new_message=content
            ):
                yield event

        try:
            async for event in _run_llm():
                if hasattr(event, "content") and event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            t = part.text.strip()
                            if t and t != "\u200b" and t not in text_chunks:
                                text_chunks.append(t)
                        elif hasattr(part, "inline_data") and part.inline_data:
                            blob = part.inline_data.data
                            if isinstance(blob, bytes):
                                blob_str = blob.decode("utf-8", errors="ignore")
                                import json
                                import re
                                matches = re.findall(
                                    r"<a2a_datapart_json>(.*?)</a2a_datapart_json>",
                                    blob_str,
                                    re.DOTALL,
                                )
                                for match_str in matches:
                                    try:
                                        raw_data = json.loads(match_str)
                                        a2ui_msg = raw_data.get("data", raw_data)
                                        mime_type = raw_data.get("metadata", {}).get(
                                            "mimeType", "application/json+a2ui"
                                        )
                                        data_parts.append(
                                            types.Part(
                                                root=types.DataPart(
                                                    data=a2ui_msg,
                                                    metadata={"mimeType": mime_type},
                                                )
                                            )
                                        )
                                    except Exception as ex:
                                        logger.warning(
                                            "Failed to parse A2UI DataPart blob in A2A executor: %s",
                                            ex,
                                        )
        except Exception as e:
            trace_state["status"] = "error"
            trace_state["error"] = str(e)
            await updater.failed(
                message=utils.new_agent_text_message(
                    f"Task failed with error: {e!s}"
                )
            )
            return

        a2a_parts: list[types.Part] = []

        import re

        from app.a2ui_config import (
            convert_v09_messages_to_v08,
            normalize_a2ui_messages,
            validate_a2ui_messages,
            validate_a2ui_v08_messages,
        )
        from app.a2ui_generator import card_summary, get_scenario_card

        llm_text = ""
        if text_chunks:
            llm_text = "\n\n".join(text_chunks)
            llm_text = re.sub(r"</?a2a_datapart_json>", "", llm_text)
            llm_text = re.sub(r"<a2ui-json>.*?</a2ui-json>", "", llm_text, flags=re.DOTALL)
            llm_text = re.sub(r"```(?:json)?.*", "", llm_text, flags=re.DOTALL).strip()

        # Prefer (1) the deterministic card for a routed button click or a
        # recognized intent, then (2) a complete, schema-valid model-authored surface for novel asks,
        # else the default live fleet card. Whenever the card is
        # deterministic the prose is derived from the card itself so text and
        # card can never contradict each other.
        a2ui_messages: list[dict] | None = None
        deterministic = False
        if action_messages is not None:
            a2ui_messages = action_messages
            deterministic = True
        elif _has_complete_a2ui_surface(data_parts):
            candidate = [
                part.root.data
                for part in data_parts
                if isinstance(part.root, types.DataPart) and isinstance(part.root.data, dict)
            ]
            try:
                candidate = normalize_a2ui_messages(candidate)
                validate_a2ui_messages(candidate)
                a2ui_messages = candidate
            except (ValidationError, KeyError, TypeError) as ex:
                logger.warning("Model A2UI surface failed validation; using live card: %s", ex)
        if a2ui_messages is None:
            a2ui_messages = get_scenario_card(query=query, text=llm_text)
            deterministic = True
        a2ui_messages = normalize_a2ui_messages(a2ui_messages)

        if deterministic:
            summary = card_summary(a2ui_messages)
            trace_state["answer"] = summary
            a2a_parts.append(types.Part(root=types.TextPart(text=summary)))
        elif llm_text:
            trace_state["answer"] = llm_text
            a2a_parts.append(types.Part(root=types.TextPart(text=llm_text)))

        try:
            if active_a2ui_version == VERSION_0_8:
                a2ui_messages = convert_v09_messages_to_v08(a2ui_messages)
                validate_a2ui_v08_messages(a2ui_messages)
            else:
                validate_a2ui_messages(a2ui_messages)
        except Exception as ex:
            logger.exception("A2UI card failed validation")
            await updater.failed(
                message=utils.new_agent_text_message(f"Could not render card: {ex!s}"[:300])
            )
            return
        _scope_a2ui_surface_ids(a2ui_messages, task.id)
        data_parts = [
            types.Part(
                root=types.DataPart(
                    data=message,
                    metadata={"mimeType": "application/json+a2ui"},
                )
            )
            for message in a2ui_messages
        ]
        a2a_parts.extend(data_parts)

        if not a2a_parts:
            await updater.failed(
                message=utils.new_agent_text_message("No response generated.")
            )
            return

        response_message = utils.new_agent_parts_message(a2a_parts)
        await updater.complete(message=response_message)

    async def cancel(
        self,
        context: agent_execution.RequestContext,
        event_queue: events.EventQueue,
    ) -> None:
        raise a2a_errors.ServerError(error=types.UnsupportedOperationError())


async def attach_a2a_routes(
    app: FastAPI,
    *,
    agent: BaseAgent,
    runner: Runner,
    task_store: TaskStore,
    rpc_path: str,
    capabilities: AgentCapabilities | None = None,
    agent_version: str | None = None,
    app_url: str | None = None,
) -> None:
    """Register A2A routes (JSON-RPC + agent-card endpoints) under ``rpc_path``."""
    resolved_app_url = app_url or os.getenv("APP_URL", "").strip().rstrip("/")
    dynamic_app_url = not resolved_app_url or "0.0.0.0" in resolved_app_url
    if dynamic_app_url:
        resolved_app_url = "http://localhost"
    resolved_agent_version = agent_version or os.getenv("AGENT_VERSION", "0.1.0")
    resolved_capabilities = capabilities or _default_capabilities()

    agent_card = await AgentCardBuilder(
        agent=agent,
        capabilities=resolved_capabilities,
        rpc_url=f"{resolved_app_url}{rpc_path}",
        agent_version=resolved_agent_version,
    ).build()

    from a2a.types import AgentSkill

    agent_card.description = "Intelligent procurement and inventory agent for Cymbal Coffee Roasters."
    agent_card.default_output_modes = ["text/plain", "application/json+a2ui"]
    agent_card.skills = [
        AgentSkill(
            id="check_inventory",
            name="Check Store Inventory",
            description="Monitor real-time coffee bean and milk bin telemetry levels across Cymbal Coffee store locations.",
            tags=["inventory", "telemetry"],
        ),
        AgentSkill(
            id="detect_anomalies",
            name="Detect Equipment Anomalies",
            description="Identify hopper jam anomalies, temperature spikes, and equipment maintenance issues.",
            tags=["anomalies", "equipment"],
        ),
        AgentSkill(
            id="create_purchase_order",
            name="Create Purchase Order",
            description="Automatically generate and submit Purchase Orders to suppliers when inventory drops below safety thresholds.",
            tags=["procurement", "purchase_order"],
        ),
        AgentSkill(
            id="notify_manager",
            name="Notify Store Manager",
            description="Send instant alerts to store managers regarding critical stockouts or equipment failures.",
            tags=["notifications"],
        ),
    ]
    app.state.a2a_agent_card = agent_card
    app.state.a2a_rpc_path = rpc_path
    app.state.a2a_dynamic_app_url = dynamic_app_url

    request_handler = DefaultRequestHandler(
        agent_executor=CustomA2aAgentExecutor(
            agent=agent,
            runner=runner,
            agent_card=agent_card,
        ),
        task_store=task_store,
    )

    a2a_app = A2AFastAPIApplication(agent_card=agent_card, http_handler=request_handler)
    a2a_app.add_routes_to_app(
        app,
        agent_card_url=f"{rpc_path}{AGENT_CARD_WELL_KNOWN_PATH}",
        rpc_url=rpc_path,
        extended_agent_card_url=f"{rpc_path}{EXTENDED_AGENT_CARD_PATH}",
    )
