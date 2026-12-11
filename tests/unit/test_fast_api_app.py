import os
from unittest.mock import MagicMock

import aiohttp
import pytest

os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "gemini-ent-playground")
os.environ.setdefault("GCP_PROJECT", "gemini-ent-playground")

from fastapi.testclient import TestClient

from app.fast_api_app import (
    _backend_agent_url,
    _fetch_backend_id_token,
    _resolve_app_url,
    app,
)

client = TestClient(app)


def test_feedback_endpoint():
    """POST /feedback with valid data should return 200 success."""
    response = client.post("/feedback", json={"score": 5, "text": "good"})
    assert response.status_code == 200
    assert response.json() == {"status": "success"}


def test_feedback_endpoint_minimal():
    """POST /feedback with only required field (score) should succeed."""
    response = client.post("/feedback", json={"score": 3})
    assert response.status_code == 200


def test_feedback_endpoint_invalid():
    """POST /feedback with missing required fields should return 422."""
    response = client.post("/feedback", json={"text": "no score"})
    assert response.status_code == 422


def test_dashboard_endpoint():
    """GET / and /dashboard should both serve the Cymbal Coffee HTML dashboard."""
    res1 = client.get("/", follow_redirects=False)
    assert res1.status_code == 200
    assert "Cymbal Coffee Roasters" in res1.text

    res2 = client.get("/dashboard", follow_redirects=False)
    assert res2.status_code == 200
    assert "Cymbal Coffee Roasters" in res2.text


def test_static_architecture_diagrams_served():
    """GET /static/images/*.png must serve both architecture diagrams as PNGs."""
    for name in (
        "cymbal-unified-architecture.png",
        "cymbal-agent-tool-topology.png",
    ):
        res = client.get(f"/static/images/{name}")
        assert res.status_code == 200
        assert res.headers.get("content-type", "").startswith("image/png")
        assert res.content.startswith(b"\x89PNG")


def test_flow_api_endpoints_and_static_assets():
    """GET /api/flow, POST /api/flow/event, and flow static assets must serve cleanly."""
    post_res = client.post(
        "/api/flow/event",
        json={
            "agent": "compliance",
            "prompt": "Check CSOP-3510 review queue",
            "steps": [
                {
                    "kind": "tool",
                    "name": "list_review_queue",
                    "detail": "1 open flag",
                }
            ],
            "answer": "Found 1 open clause.",
            "status": "ok",
            "session_id": "test-flow-sess",
        },
    )
    assert post_res.status_code == 200
    assert post_res.json()["agent"] == "compliance"

    get_res = client.get("/api/flow?agent=compliance")
    assert get_res.status_code == 200
    payload = get_res.json()
    assert payload["agent"] == "compliance"
    assert payload["turn"]["prompt"] == "Check CSOP-3510 review queue"
    assert len(payload["turns"]) >= 1

    js_res = client.get("/static/flow.js")
    assert js_res.status_code == 200
    assert "initCymbalFlow" in js_res.text

    fix_res = client.get("/static/fixtures/cymbal_flow_fixtures.json")
    assert fix_res.status_code == 200
    assert "t_cymbal_act1_brief" in fix_res.text


def test_dashboard_api_endpoints():
    """Test dashboard data, health, and 60m default simulation API routes."""
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "healthy"

    res_data = client.get("/api/dashboard/data")
    assert res_data.status_code == 200
    assert "stores" in res_data.json()

    res_default_start = client.post("/api/dashboard/simulation/start")
    assert res_default_start.status_code == 200
    assert res_default_start.json()["status"] == "SIMULATION_STARTED"
    assert res_default_start.json()["duration_minutes"] == 60

    res_start = client.post(
        "/api/dashboard/simulation/start", json={"duration_minutes": 10}
    )
    assert res_start.status_code == 200
    assert res_start.json()["status"] == "SIMULATION_STARTED"

    res_stop = client.post("/api/dashboard/simulation/stop")
    assert res_stop.status_code == 200
    assert res_stop.json()["status"] == "SIMULATION_STOPPED"

    res_sim = client.post(
        "/api/dashboard/simulate",
        json={
            "store_id": "downtown-flagship",
            "item_key": "dark-roast-beans",
            "level_percent": 10.0,
        },
    )
    assert res_sim.status_code == 200
    assert res_sim.json()["new_level_percent"] == 10.0

    res_po = client.post("/api/dashboard/create-po")
    assert res_po.status_code == 200
    assert res_po.json()["success"] is True

    res_reset = client.post("/api/dashboard/reset")
    assert res_reset.status_code == 200
    assert res_reset.json()["status"] == "reset"


def test_app_title():
    """App title must match the agent name."""
    assert app.title == "cymbal-coffee-procurement-agent"


def test_app_description():
    """App description should reference the agent."""
    assert "cymbal-coffee-procurement-agent" in app.description


def test_resolve_app_url_prefers_environment(monkeypatch):
    request = MagicMock()
    monkeypatch.setenv("APP_URL", "https://configured.example/")

    assert _resolve_app_url(request) == "https://configured.example"


def test_resolve_app_url_uses_cloud_run_request_host(monkeypatch):
    request = MagicMock()
    request.headers = {
        "host": "service-hash-uc.a.run.app",
        "x-forwarded-proto": "https",
    }
    request.url.scheme = "http"
    monkeypatch.delenv("APP_URL", raising=False)
    monkeypatch.setenv("K_SERVICE", "service")
    monkeypatch.setenv("K_REVISION", "service-00001-abc")

    assert _resolve_app_url(request) == "https://service-hash-uc.a.run.app"


def test_resolve_app_url_uses_request_base_url(monkeypatch):
    request = MagicMock()
    request.base_url = "http://localhost:8000/"
    monkeypatch.delenv("APP_URL", raising=False)
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.delenv("K_REVISION", raising=False)

    assert _resolve_app_url(request) == "http://localhost:8000"


@pytest.mark.asyncio
async def test_app_lifespan(monkeypatch):
    """Lifespan should boot in IDLE mode, initialize runner, and attach A2A routes."""
    monkeypatch.setenv("MOCK_LLM_FOR_TEST", "TRUE")
    from app.fast_api_app import lifespan
    from app.tools.telemetry import get_simulation_status, stop_simulation

    stop_simulation()
    async with lifespan(app):
        assert hasattr(app.state, "runner")
        assert app.state.agent_app_name == "app"
        assert get_simulation_status()["is_active"] is False
        # Test mock_run_async
        events = []
        async for event in app.state.runner.run_async():
            events.append(event)
        assert len(events) == 1


class _FakeUpstreamResponse:
    def __init__(self, status: int, body: bytes, content_type: str = "application/json"):
        self.status = status
        self._body = body
        self.headers = {"Content-Type": content_type}

    async def read(self) -> bytes:
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


def test_backend_agent_url_helper(monkeypatch):
    monkeypatch.delenv("BACKEND_AGENT_URL", raising=False)
    assert _backend_agent_url() is None

    monkeypatch.setenv("BACKEND_AGENT_URL", "   ")
    assert _backend_agent_url() is None

    monkeypatch.setenv(
        "BACKEND_AGENT_URL",
        "https://cymbal-coffee-procurement-agent.run.app/",
    )
    assert _backend_agent_url() == "https://cymbal-coffee-procurement-agent.run.app"


def test_fetch_backend_id_token_skips_in_mock_mode(monkeypatch):
    called = False

    def fake_fetch(_req, _aud):
        nonlocal called
        called = True
        return "real-oidc-token"

    monkeypatch.setattr("app.fast_api_app.google.oauth2.id_token.fetch_id_token", fake_fetch)
    monkeypatch.setenv("MOCK_LLM_FOR_TEST", "TRUE")
    assert _fetch_backend_id_token("https://backend.example") is None
    assert called is False

    monkeypatch.delenv("MOCK_LLM_FOR_TEST", raising=False)
    assert _fetch_backend_id_token("https://backend.example") == "real-oidc-token"
    assert called is True


def test_api_proxy_forwards_get_post_and_oidc_token(monkeypatch):
    """When BACKEND_AGENT_URL is set, /api/* requests proxy via aiohttp with OIDC token."""
    captured: list[dict] = []

    class _FakeSession:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, method, url, headers=None, data=None):
            captured.append(
                {
                    "method": method,
                    "url": url,
                    "headers": dict(headers or {}),
                    "data": data,
                }
            )
            if "progress-bar" in url:
                return _FakeUpstreamResponse(
                    200, b"<svg>proxied</svg>", content_type="image/svg+xml"
                )
            return _FakeUpstreamResponse(
                201,
                b'{"proxied": true, "status": "ok"}',
                content_type="application/json",
            )

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setenv(
        "BACKEND_AGENT_URL",
        "https://cymbal-coffee-procurement-agent-536372737225.us-central1.run.app/",
    )
    monkeypatch.delenv("MOCK_LLM_FOR_TEST", raising=False)
    monkeypatch.setattr(
        "app.fast_api_app.google.oauth2.id_token.fetch_id_token",
        lambda _req, aud: f"oidc-for-{aud}",
    )
    monkeypatch.setattr("app.fast_api_app.aiohttp.ClientSession", _FakeSession)

    # Non-/api route (/health) stays local even when BACKEND_AGENT_URL is set
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert len(captured) == 0

    # GET /api/* forwards query string and preserves upstream Content-Type
    res_svg = client.get("/api/progress-bar?percent=25&status=warning")
    assert res_svg.status_code == 200
    assert res_svg.text == "<svg>proxied</svg>"
    assert "image/svg+xml" in res_svg.headers["content-type"]
    assert (
        captured[0]["url"]
        == "https://cymbal-coffee-procurement-agent-536372737225.us-central1.run.app/api/progress-bar?percent=25&status=warning"
    )
    assert (
        captured[0]["headers"]["Authorization"]
        == "Bearer oidc-for-https://cymbal-coffee-procurement-agent-536372737225.us-central1.run.app"
    )

    # POST /api/* forwards method, body, and Content-Type
    res_post = client.post(
        "/api/dashboard/simulation/start", json={"duration_minutes": 45}
    )
    assert res_post.status_code == 201
    assert res_post.json() == {"proxied": True, "status": "ok"}
    assert captured[1]["method"] == "POST"
    assert b'"duration_minutes": 45' in captured[1]["data"] or b'"duration_minutes":45' in captured[1]["data"]
    assert "application/json" in captured[1]["headers"]["Content-Type"]


def test_api_proxy_skips_auth_header_in_mock_mode_and_handles_502(monkeypatch):
    """In MOCK_LLM_FOR_TEST=TRUE mode no OIDC token is fetched; aiohttp errors return 502."""
    captured_headers: list[dict] = []

    class _MockModeSession:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, method, url, headers=None, data=None):
            captured_headers.append(dict(headers or {}))
            if "fail" in url:
                raise aiohttp.ClientError("upstream connection refused")
            return _FakeUpstreamResponse(200, b'{"mock": true}')

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setenv("BACKEND_AGENT_URL", "https://agent.internal")
    monkeypatch.setenv("MOCK_LLM_FOR_TEST", "TRUE")
    monkeypatch.setattr("app.fast_api_app.aiohttp.ClientSession", _MockModeSession)

    res_ok = client.get("/api/dashboard/data")
    assert res_ok.status_code == 200
    assert res_ok.json() == {"mock": True}
    assert "Authorization" not in captured_headers[0]

    res_err = client.get("/api/dashboard/fail")
    assert res_err.status_code == 502
    assert res_err.json()["detail"] == "Backend agent unavailable"
