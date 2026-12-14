# Copyright 2026 Google LLC

import asyncio
import contextlib
import os
from collections.abc import AsyncIterator

import aiohttp
import google.auth
import google.auth.transport.requests
import google.oauth2.id_token
import vertexai
from a2a.server.tasks import InMemoryTaskStore
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.runners import Runner
from google.cloud import logging as google_cloud_logging
from pydantic import BaseModel

from app.app_utils import services
from app.app_utils.a2a import attach_a2a_routes
from app.app_utils.telemetry import setup_telemetry
from app.app_utils.typing import Feedback
from app.database import get_all_stores_telemetry, get_purchase_orders
from app.tools.operations import (
    get_executive_morning_brief,
    get_preventive_maintenance_queue,
    get_store_onboarding_pipeline,
    get_subscription_churn_risk,
    get_supplier_sla_metrics,
    lookup_equipment_sop_mapping,
)
from app.tools.procurement import create_purchase_order
from app.tools.telemetry import (
    get_simulation_status,
    simulate_sensor_event,
    start_simulation,
    stop_simulation,
)

load_dotenv()
if not os.getenv("GOOGLE_CLOUD_PROJECT"):
    os.environ["GOOGLE_CLOUD_PROJECT"] = "gemini-ent-playground"


def _configured_app_url() -> str | None:
    app_url = os.getenv("APP_URL", "").strip().rstrip("/")
    return app_url if app_url and "0.0.0.0" not in app_url else None


def _backend_agent_url() -> str | None:
    backend_url = os.getenv("BACKEND_AGENT_URL", "").strip().rstrip("/")
    return backend_url or None


def _fetch_backend_id_token(audience: str) -> str | None:
    if os.getenv("MOCK_LLM_FOR_TEST") == "TRUE":
        return None
    auth_req = google.auth.transport.requests.Request()
    return google.oauth2.id_token.fetch_id_token(auth_req, audience)


def _resolve_app_url(request: Request) -> str:
    if app_url := _configured_app_url():
        return app_url

    if os.getenv("K_SERVICE") and os.getenv("K_REVISION"):
        host = request.headers.get("x-forwarded-host") or request.headers.get("host")
        if host:
            scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
            return f"{scheme}://{host}".rstrip("/")

    return str(request.base_url).rstrip("/")

vertexai.init(
    project=os.getenv("GOOGLE_CLOUD_PROJECT", "gemini-ent-playground"),
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "global"),
)

setup_telemetry()
try:
    _, project_id = google.auth.default()
    logging_client = google_cloud_logging.Client()
    logger = logging_client.logger(__name__)
except Exception:
    import logging
    from unittest.mock import MagicMock

    import google.auth.credentials

    mock_creds = MagicMock(spec=google.auth.credentials.Credentials)
    mock_creds.token = "mock-token"
    mock_creds.quota_project_id = None
    google.auth.default = lambda *args, **kwargs: (
        mock_creds,
        os.getenv("GOOGLE_CLOUD_PROJECT", "gemini-ent-playground"),
    )
    logger = logging.getLogger(__name__)

allow_origins = (
    os.getenv("ALLOW_ORIGINS", "").split(",") if os.getenv("ALLOW_ORIGINS") else None
)

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    from app.agent import app as adk_app
    from app.agent import root_agent

    runner = Runner(
        app=adk_app,
        session_service=services.get_session_service(),
        artifact_service=services.get_artifact_service(),
        auto_create_session=True,
    )
    if os.getenv("MOCK_LLM_FOR_TEST") == "TRUE":
        from google.adk.events import Event
        from google.genai.types import Content, Part

        async def mock_run_async(*args, **kwargs):
            yield Event(
                author="app",
                content=Content(
                    parts=[Part.from_text(text="Mock response for integration test")]
                ),
            )

        runner.run_async = mock_run_async

    app.state.runner = runner

    app.state.agent_app_name = adk_app.name
    await attach_a2a_routes(
        app,
        agent=root_agent,
        runner=runner,
        task_store=InMemoryTaskStore(),
        rpc_path=f"/a2a/{adk_app.name}",
        app_url=_configured_app_url(),
    )

    # Start in IDLE / standby mode; operators wake the 60-minute demo session
    # from the dashboard so Cloud Run can scale to zero when inactive.

    yield


app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    gemini_enterprise_app_name="app",
    web=False,
    artifact_service_uri=services.ARTIFACT_SERVICE_URI,
    allow_origins=allow_origins,
    session_service_uri=services.SESSION_SERVICE_URI,
    otel_to_cloud=False,
    lifespan=lifespan,
)

app.title = "cymbal-coffee-procurement-agent"
app.description = "API for interacting with the Agent cymbal-coffee-procurement-agent"

# Remove ADK's built-in "/" and "/health" routes (so our Showcase Dashboard and
# health endpoint take precedence) and strip all ADK Dev UI / Visual Builder
# routes (/builder*, /dev/*, /dev-ui*) as defense-in-depth against YAML/tool RCE.
_BLOCKED_ADK_PREFIXES = ("/builder", "/dev/", "/dev-ui")
app.router.routes = [
    route
    for route in app.router.routes
    if not (
        (
            getattr(route, "path", None) in ("/", "/health")
            and "GET" in getattr(route, "methods", set())
        )
        or any(
            getattr(route, "path", "").startswith(prefix)
            for prefix in _BLOCKED_ADK_PREFIXES
        )
    )
]


@app.middleware("http")
async def proxy_api_to_backend(request: Request, call_next):
    backend_url = _backend_agent_url()
    if not backend_url or not request.url.path.startswith("/api/"):
        return await call_next(request)

    target_url = f"{backend_url}{request.url.path}"
    if request.url.query:
        target_url = f"{target_url}?{request.url.query}"

    headers: dict[str, str] = {}
    if content_type := request.headers.get("content-type"):
        headers["Content-Type"] = content_type

    id_token = await asyncio.to_thread(_fetch_backend_id_token, backend_url)
    if id_token:
        headers["Authorization"] = f"Bearer {id_token}"

    body = await request.body()
    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        ) as session:
            async with session.request(
                method=request.method,
                url=target_url,
                headers=headers,
                data=body if body else None,
            ) as upstream:
                content = await upstream.read()
                return Response(
                    content=content,
                    status_code=upstream.status,
                    media_type=upstream.headers.get("Content-Type"),
                )
    except aiohttp.ClientError as exc:
        if hasattr(logger, "log_text"):
            logger.log_text(f"Backend proxy error for {target_url}: {exc}", severity="WARNING")
        else:
            logger.warning("Backend proxy error for %s: %s", target_url, exc)
        return Response(
            content='{"detail":"Backend agent unavailable"}',
            status_code=502,
            media_type="application/json",
        )


@app.middleware("http")
async def resolve_app_url(request: Request, call_next):
    resolved_app_url = _resolve_app_url(request)
    app.state.app_url = resolved_app_url

    if getattr(app.state, "a2a_dynamic_app_url", False):
        app.state.a2a_agent_card.url = (
            f"{resolved_app_url}{app.state.a2a_rpc_path}"
        )

    return await call_next(request)


STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health_check() -> dict:
    return {"status": "healthy", "service": "cymbal-coffee-procurement-dashboard"}


@app.get("/api/progress-bar")
def get_progress_bar(percent: float = 50.0, status: str = "normal") -> Response:
    """Generate a dynamic SVG progress bar image for A2UI cards."""
    p = max(0.0, min(100.0, float(percent)))
    s = status.lower()

    if s in ("critical", "danger") or p < 15.0:
        bar_color = "#dc2626"  # Red
        bg_color = "#fee2e2"
    elif s in ("warning", "warn") or p < 30.0:
        bar_color = "#d97706"  # Amber
        bg_color = "#fef3c7"
    else:
        bar_color = "#16a34a"  # Green
        bg_color = "#dcfce7"

    filled_width = max(4, int(p * 1.6))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="14" viewBox="0 0 160 14">\n'
        f'  <rect width="160" height="14" rx="7" fill="{bg_color}"/>\n'
        f'  <rect width="{filled_width}" height="14" rx="7" fill="{bar_color}"/>\n'
        f'</svg>'
    )
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard() -> HTMLResponse:
    dashboard_path = os.path.join(STATIC_DIR, "dashboard.html")
    if os.path.exists(dashboard_path):
        with open(dashboard_path, encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>Cymbal Coffee Dashboard</h1>")


@app.get("/api/dashboard/data")
def get_dashboard_data() -> dict:
    return {
        "stores": get_all_stores_telemetry(),
        "purchase_orders": get_purchase_orders(),
        "simulation": get_simulation_status(),
    }


class StartSimRequest(BaseModel):
    duration_minutes: int = 60


@app.post("/api/dashboard/simulation/start")
def api_start_simulation(req: StartSimRequest | None = None) -> dict:
    if req is None:
        req = StartSimRequest()
    return start_simulation(duration_minutes=req.duration_minutes)


@app.post("/api/dashboard/simulation/stop")
def api_stop_simulation() -> dict:
    return stop_simulation()


class SimulateRequest(BaseModel):
    store_id: str
    item_key: str
    level_percent: float


@app.post("/api/dashboard/simulate")
def api_simulate_sensor(req: SimulateRequest) -> dict:
    return simulate_sensor_event(
        store_id=req.store_id,
        item_key=req.item_key,
        new_level_percent=req.level_percent,
    )


@app.post("/api/dashboard/create-po")
def api_create_po() -> dict:
    return create_purchase_order(
        store_id="downtown-flagship",
        item_key="dark-roast-beans",
        quantity_kg=40.0,
        urgency="EXPEDITED",
    )


@app.post("/api/dashboard/reset")
def api_reset_telemetry() -> dict:
    from app.tools.telemetry import reset_demo_session

    return {"status": "reset", **reset_demo_session()}


@app.get("/api/operations/brief")
def api_operations_brief(region: str = "all") -> dict:
    return get_executive_morning_brief(region=region)


@app.get("/api/operations/onboarding")
def api_operations_onboarding(rollout_id: str = "all") -> dict:
    return get_store_onboarding_pipeline(rollout_id=rollout_id)


@app.get("/api/operations/suppliers")
def api_operations_suppliers() -> dict:
    return get_supplier_sla_metrics()


@app.get("/api/operations/maintenance")
def api_operations_maintenance(region: str = "all") -> dict:
    return get_preventive_maintenance_queue(region=region)


@app.get("/api/operations/churn")
def api_operations_churn(region: str = "all") -> dict:
    return get_subscription_churn_risk(region=region)


@app.get("/api/operations/equipment-sops")
def api_operations_equipment_sops(query: str = "all") -> dict:
    return lookup_equipment_sop_mapping(asset_or_issue=query)


class FlowEventRequest(BaseModel):
    agent: str = "compliance"
    prompt: str
    steps: list[dict] = []
    answer: str = ""
    status: str = "ok"
    session_id: str = "external"


@app.get("/api/flow")
def api_get_flow(agent: str = "procurement", turn: str = "") -> dict:
    from app.trace import get_flow_payload

    return get_flow_payload(agent=agent, turn_id=turn or None)


@app.post("/api/flow/event")
def api_post_flow_event(req: FlowEventRequest) -> dict:
    from app.trace import record_external_event

    return record_external_event(
        agent=req.agent,
        prompt=req.prompt,
        steps=req.steps,
        answer=req.answer,
        status=req.status,
        session_id=req.session_id,
    )


@app.post("/feedback")
def collect_feedback(feedback: Feedback) -> dict[str, str]:
    if hasattr(logger, "log_struct"):
        logger.log_struct(feedback.model_dump(), severity="INFO")
    else:
        logger.info(f"Feedback: {feedback.model_dump()}")
    return {"status": "success"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
