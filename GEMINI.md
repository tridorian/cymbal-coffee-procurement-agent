# Coding Agent Guide (`GEMINI.md`)

> Start with [AGENTS.md](AGENTS.md) for the full repository map, skill routing table, and public-OSS security guardrails. This file captures day-to-day build, test, and deployment rules for both demos in this repository.

---

## Dual-Demo Development Quickstart

### Demo 1 (Existing): Procurement & Inventory Automation Agent (`app/`)

Python 3.12 + Google ADK + FastAPI + A2A + A2UI (`cymbal-coffee-procurement-dashboard`, GE Agent ID `12250896375263118891`):

```bash
uv sync --all-groups
uv run ruff check .
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
uv run python local_tester/server.py   # A2UI local canvas on http://localhost:8001
```

Key rules for `app/`:
- **Code preservation:** Demo 1 is live and preserved completely intact. Only modify code explicitly targeted by the task; keep `pyproject.toml` name `cymbal-coffee-procurement-agent`, `GEMINI_MODEL` (`gemini-3.8-flash`), IAP behavior, and idle-aware dashboard polling untouched.
- **Model 404 errors:** Check `GOOGLE_CLOUD_LOCATION=global` before changing model names.
- **ADK tool imports:** Import tool instances, not modules (e.g., `from google.adk.tools.load_web_page import load_web_page`).
- **Deploy via CI/CD:** All production deployments run through `.github/workflows/deploy.yml` using WIF and the Discovery Engine REST API (never ad-hoc local deploy scripts; see [ADR-003](docs/adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md)).

### Demo 2 (New): Compliance & Packaging Workbench MCP App (`mcp_compliance_app/`)

Node 22 + TypeScript + React 19 + Vite (`vite-plugin-singlefile`) + `@modelcontextprotocol/ext-apps` (SEP-1865, Cloud Run service `cymbal-compliance-mcp`):

```bash
cd mcp_compliance_app
npm ci
npm run build        # typecheck + bundle dist/workbench.html + compile dist/server
npm test             # run Vitest protocol, redline, cascade, audit, and .docx tests
npm run dev          # watch Vite UI bundle + StreamableHTTP MCP server on :8080/mcp
```

Key rules for `mcp_compliance_app/`:
- Register ALL `app.on*` handlers (`ontoolinput`, `ontoolresult`, `onhostcontextchanged`, `onteardown`) inside `useApp({ onAppCreated })` **before** connecting.
- Keep `dist/workbench.html` completely self-contained (zero external `<script>`, `<link>`, or font CDNs) and return CSP metadata on the `contents[]` array inside `registerAppResource()`.
- Annotate read-only / non-destructive tools with `annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false }` so Gemini Enterprise renders the UI without confirmation popups.
- Keep `commit_clause_revision` explicitly governed (`readOnlyHint: false`) for human-in-the-loop sign-off.
- Deploy via `.github/workflows/deploy-compliance-mcp.yml` (WIF -> Cloud Run `--no-allow-unauthenticated --no-cpu-throttling --min-instances=1`; see [ADR-004](docs/adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md)).

---

## Pre-PR Verification Gate

Before opening or updating a Draft PR (`.github/workflows/pr-checks.yml`), ensure:
1. `gitleaks dir . --no-banner --redact` reports 0 leaks.
2. `actionlint` reports 0 workflow errors.
3. `uv run ruff check .` and `uv run pytest tests/unit/ --cov=app --cov-fail-under=80` pass.
4. `cd mcp_compliance_app && npm run build && npm test` passes.
5. All relative Markdown links, public-OSS hygiene checks, and deployment contracts pass (`test_repo_hygiene.py` and `test_deployment_contract.py`).
