"""Deployment, workflow, Dockerfile, and dashboard contract regression tests."""

import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_dockerfile_uses_no_sync_and_port_8080():
    """Dockerfile must not re-sync packages at container startup and must listen on 8080."""
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "--no-sync" in dockerfile, "Dockerfile CMD must pass --no-sync to uv run"
    assert "8080" in dockerfile


def test_dockerfile_caches_dependencies_before_app_copy():
    """Dockerfile must install third-party deps before copying app/ and ignore non-runtime dirs."""
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    idx_dep_sync = dockerfile.index("uv sync --frozen --no-dev --no-install-project")
    idx_app_copy = dockerfile.index("COPY ./app ./app")
    assert idx_dep_sync < idx_app_copy, (
        "Dockerfile must install dependencies before COPY ./app ./app for layer caching"
    )
    dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert "!README.md" in dockerignore
    assert "docs" in dockerignore
    assert (REPO_ROOT / "mcp_compliance_app" / ".dockerignore").exists()


def test_deploy_workflow_contract():
    """deploy.yml must enforce memory limits, scale-to-zero, IAP-safe auth, and WIF."""
    deploy_path = REPO_ROOT / ".github" / "workflows" / "deploy.yml"
    raw = deploy_path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(raw)

    assert "deploy" in parsed["jobs"]
    on_block = parsed.get("on", parsed.get(True, {}))
    assert "app/**" in on_block["push"]["paths"]
    assert parsed["concurrency"]["cancel-in-progress"] is True
    assert "--memory 2Gi" in raw or "--memory 1Gi" in raw
    assert "--min-instances 0" in raw
    assert "--no-allow-unauthenticated" in raw
    assert "--allow-unauthenticated" not in raw
    assert "IAP_ENABLED" in raw
    assert "DEPLOYED_IMAGE" in raw
    assert "--include-email" in raw
    assert "GCP_CREDENTIALS" not in raw
    assert "credentials_json" not in raw
    assert "CLOUD_RUN_RUNTIME_SA" in raw
    assert "invoker-iam-disabled" in raw
    assert "allUsers" in raw
    assert "hackathon-y26" not in raw
    assert "922201496337" not in raw


def test_dockerfile_runs_non_root_and_readonly_code():
    """Root Dockerfile must run as non-root USER and lock /code read-only."""
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "chmod -R a-w /code" in dockerfile
    user_lines = re.findall(r"^\s*USER\s+(\S+)", dockerfile, flags=re.MULTILINE)
    assert user_lines, "Dockerfile must declare a non-root USER"
    assert user_lines[-1].lower() not in {"root", "0", "0:0"}, (
        f"Dockerfile final USER must be non-root, got: {user_lines[-1]}"
    )


def test_dashboard_html_uses_idle_aware_polling():
    """Dashboard HTML must not run an unconditional top-level setInterval poll."""
    html = (REPO_ROOT / "app" / "static" / "dashboard.html").read_text(encoding="utf-8")
    assert "startDemoSession" in html
    assert "stopDemoSession" in html
    assert "visibilitychange" in html
    assert "setInterval(fetchTelemetry, 4000)" not in html.splitlines()[-10:]


def test_no_stale_legacy_project_ids():
    """Prevent legacy hackathon-y26 / 922201496337 references from creeping back in."""
    checked_paths = [
        REPO_ROOT / "DEMO_SCRIPT.md",
        REPO_ROOT / "deployment_metadata.json",
        REPO_ROOT / "app" / "fast_api_app.py",
        REPO_ROOT / "local_tester" / "server.py",
        REPO_ROOT / ".github" / "workflows" / "deploy.yml",
        REPO_ROOT / ".github" / "workflows" / "pr-checks.yml",
    ]
    for path in checked_paths:
        content = path.read_text(encoding="utf-8")
        assert "hackathon-y26" not in content, f"Stale hackathon-y26 in {path.name}"
        assert "922201496337" not in content, f"Stale 922201496337 in {path.name}"


def test_deploy_compliance_mcp_workflow_contract():
    """deploy-compliance-mcp.yml must enforce WIF, IAM, keep-warm Cloud Run, and SHA pinning."""
    workflow_path = REPO_ROOT / ".github" / "workflows" / "deploy-compliance-mcp.yml"
    raw = workflow_path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(raw)

    assert parsed["permissions"] == {"contents": "read"}
    assert "deploy" in parsed["jobs"]
    deploy_job = parsed["jobs"]["deploy"]
    assert deploy_job["runs-on"] == "ubuntu-24.04"
    assert deploy_job["permissions"]["contents"] == "read"
    assert deploy_job["permissions"]["id-token"] == "write"

    assert "GCP_WORKLOAD_IDENTITY_PROVIDER" in raw
    assert "google-github-actions/auth@" in raw
    assert "cymbal-compliance-mcp" in raw
    assert "--no-allow-unauthenticated" in raw
    assert "--allow-unauthenticated" not in raw
    assert "--no-iap" in raw
    assert "--no-cpu-throttling" in raw
    assert "--min-instances 1" in raw
    assert "gcp-sa-discoveryengine.iam.gserviceaccount.com" in raw
    assert "roles/run.invoker" in raw
    assert "GE_APP_ID" in raw
    assert "dataConnector" in raw
    assert "connectors.googleapis.com" in raw
    assert "secretmanager.googleapis.com" in raw
    assert "hackathon-y26" not in raw
    assert "922201496337" not in raw
    assert "GCP_CREDENTIALS" not in raw
    assert "credentials_json" not in raw
    assert "CLOUD_RUN_RUNTIME_SA" in raw
    assert "invoker-iam-disabled" in raw
    assert "allUsers" in raw

    uses_refs = re.findall(r"^\s*uses:\s*([^\s#]+)", raw, flags=re.MULTILINE)
    assert uses_refs, "deploy-compliance-mcp.yml must declare pinned action steps"
    for ref in uses_refs:
        assert re.search(r"@[0-9a-f]{40}$", ref), f"Action not pinned to 40-char SHA: {ref}"


def test_compliance_mcp_dockerfile_contract():
    """mcp_compliance_app/Dockerfile must expose port 8080 and run as a non-root USER."""
    dockerfile = (REPO_ROOT / "mcp_compliance_app" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    assert re.search(r"^\s*EXPOSE\s+8080\b", dockerfile, flags=re.MULTILINE), (
        "mcp_compliance_app/Dockerfile must EXPOSE 8080"
    )
    user_lines = re.findall(r"^\s*USER\s+(\S+)", dockerfile, flags=re.MULTILINE)
    assert user_lines, "mcp_compliance_app/Dockerfile must declare a non-root USER"
    assert user_lines[-1].lower() not in {"root", "0", "0:0"}, (
        f"mcp_compliance_app/Dockerfile final USER must be non-root, got: {user_lines[-1]}"
    )


def test_pr_checks_includes_compliance_mcp_job():
    """pr-checks.yml must keep Python jobs and add compliance-mcp-checks on ubuntu-24.04."""
    pr_checks_path = REPO_ROOT / ".github" / "workflows" / "pr-checks.yml"
    raw = pr_checks_path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(raw)

    assert "test" in parsed["jobs"]
    assert "container-smoke" in parsed["jobs"]
    assert "compliance-mcp-checks" in parsed["jobs"]
    job = parsed["jobs"]["compliance-mcp-checks"]
    assert job["runs-on"] == "ubuntu-24.04"
    assert job["permissions"] == {"contents": "read"}
    assert "hackathon-y26" not in raw
    assert "922201496337" not in raw
    assert "/builder/save" in raw
    assert "/dev/apps/pwn/builder/save" in raw


def test_deploy_workflow_grants_discovery_engine_access():
    """deploy.yml must split IAM-only A2A backend + IAP dashboard portal and bind invoker IAM."""
    raw = (REPO_ROOT / ".github" / "workflows" / "deploy.yml").read_text(
        encoding="utf-8"
    )
    assert "A2A_SERVICE" in raw
    assert "--no-iap" in raw
    assert "BACKEND_AGENT_URL=${A2A_URL}" in raw
    assert "DASHBOARD_SA" in raw
    assert "${A2A_URL}/a2a/app" in raw
    assert "gcp-sa-discoveryengine.iam.gserviceaccount.com" in raw
    assert "roles/run.invoker" in raw
    assert "roles/iap.httpsResourceAccessor" in raw
    assert "--resource-type=cloud-run" in raw


def test_fast_api_app_disables_adk_dev_builder():
    """Production FastAPI app must disable ADK web UI and strip /builder & /dev/ routes."""
    fast_api_raw = (REPO_ROOT / "app" / "fast_api_app.py").read_text(encoding="utf-8")
    assert "web=False" in fast_api_raw
    assert "web=True" not in fast_api_raw
    assert '"/builder"' in fast_api_raw
    assert '"/dev/"' in fast_api_raw
    assert "_BLOCKED_ADK_PREFIXES" in fast_api_raw


def test_local_tester_binds_localhost():
    """Local A2UI tester must default to 127.0.0.1 rather than 0.0.0.0."""
    tester_raw = (REPO_ROOT / "local_tester" / "server.py").read_text(encoding="utf-8")
    assert 'host="0.0.0.0"' not in tester_raw
    assert "127.0.0.1" in tester_raw
