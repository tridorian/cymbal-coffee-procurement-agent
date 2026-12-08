# Development & Deployment Flow Guide

This document defines the standardized development, testing, pull request (PR), and automated deployment workflow for both Gemini Enterprise experiences in `tridorian/cymbal-coffee-procurement-agent`:

1. **Demo 1 (Existing) — Procurement & Inventory Agent (`app/`)** — Python ADK/A2A/A2UI two-service Cloud Run split from one image: IAM-only A2A backend (`cymbal-coffee-procurement-agent`) for Gemini Enterprise Chat & Workflow Builder + Direct-IAP browser Control Panel (`cymbal-coffee-procurement-dashboard`) proxying `/api/*` via OIDC.
2. **Demo 2 (New) — Compliance & Packaging Workbench (`mcp_compliance_app/`)** — TypeScript/React SEP-1865 MCP App Cloud Run service (`cymbal-compliance-mcp`), added alongside Demo 1.

---

## Workflow Overview Architecture

```mermaid
graph TD
    A["Developer Workstation"] -->|1. Feature Branch| B["git checkout -b feat/topic"]
    B -->|2. Local Verify| C["Python pytest+ruff / Node npm test+build"]
    C -->|3. Draft PR to main| D[".github/workflows/pr-checks.yml"]
    D -->|gitleaks + actionlint + unit tests + Docker smoke| E["PR Approved & Merged to main"]
    E -->|app/ changes| F[".github/workflows/deploy.yml"]
    E -->|mcp_compliance_app/ changes| G[".github/workflows/deploy-compliance-mcp.yml"]
    F -->|WIF Cloud Run + Discovery Engine REST API| H["cymbal-coffee-procurement-agent (IAM A2A) + dashboard (IAP)"]
    G -->|WIF Cloud Run + Discovery Engine Invoker IAM| I["cymbal-compliance-mcp + GE Custom MCP Data Store"]
```

---

## Phase 1: Local Development & Verification

### 1.1 Branch Naming
- Feature branches: `feat/<short-description>`
- Bugfix branches: `fix/<short-description>`
- Docs/governance: `docs/<short-description>`

### 1.2 Compliance MCP App (`mcp_compliance_app/`)
```bash
cd mcp_compliance_app
npm ci
npm run build        # Typecheck + single-file UI bundle + server compile
npm test             # Vitest protocol, redline, partner cascade, audit & .docx tests
npm run dev          # Live watch server on http://localhost:8080/mcp
```

### 1.3 Procurement Agent (`app/`)
```bash
uv sync --all-groups
uv run ruff check --fix .
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
uv run python local_tester/server.py   # A2UI visual harness at http://localhost:8001
```

---

## Phase 2: Pull Request Quality Gate (`pr-checks.yml`)

Open a **Draft PR** (`gh pr create --draft`) targeting `main`. `.github/workflows/pr-checks.yml` automatically executes:

1. **Security & Workflow Lint:** Checksum-verified `gitleaks` secret scan + `actionlint` validation.
2. **Python Quality Gate (`test`):** `ruff check .` + `pytest tests/unit/ --cov=app --cov-fail-under=80` (including `test_repo_hygiene.py` and `test_deployment_contract.py`).
3. **Procurement Container Smoke (`container-smoke`):** Builds root `Dockerfile`, verifies `/health`, `/`, `/dashboard`, idle mode, and `/.well-known/agent-card.json`.
4. **Compliance MCP App Quality & Container Smoke (`compliance-mcp-checks`):** Runs `npm ci`, `npm run build`, `npm test`, builds `mcp_compliance_app/Dockerfile`, and probes `/health` and StreamableHTTP `POST /mcp` (`initialize` + `tools/list`).

---

## Phase 3: Automated WIF Deployment (`gemini-ent-playground`)

Both deployment workflows authenticate via keyless **Workload Identity Federation (WIF)** using repository variables (`GCP_PROJECT_ID=gemini-ent-playground`, `GCP_PROJECT_NUMBER=536372737225`, `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`):

### A. Procurement Agent (`.github/workflows/deploy.yml`)
1. Builds one image and deploys the **IAM-only A2A backend** `cymbal-coffee-procurement-agent` (`--no-allow-unauthenticated --no-iap --min-instances 0 --max-instances 3 --memory 2Gi --cpu 2`) to `us-central1`, granting `roles/run.invoker` to `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` (for GE Chat & Workflow Builder) and the dashboard runtime service account.
2. Deploys the **Direct-IAP browser Control Panel** `cymbal-coffee-procurement-dashboard` (`--no-allow-unauthenticated`, preserving `--iap` for `@tridorian.com` zero-CLI SSO) with `BACKEND_AGENT_URL` pointed at `cymbal-coffee-procurement-agent` so `/api/*` requests proxy cleanly using a Google OIDC ID token.
3. Verifies `cymbal-coffee-procurement-agent` `/health`, extracts the live A2A agent card from `/a2a/app/.well-known/agent-card.json` using an audience-scoped identity token, and registers/patches the A2A agent (`12250896375263118891`) in Gemini Enterprise (`cymbal-coffee-ge_1795523894616`) via the Discovery Engine `v1alpha` REST API with `"sharingConfig": { "scope": "ALL_USERS" }`.

### B. Compliance MCP App (`.github/workflows/deploy-compliance-mcp.yml`)
1. Runs `npm ci && npm run build && npm test`.
2. Deploys `cymbal-compliance-mcp` (`--no-allow-unauthenticated --no-cpu-throttling --min-instances=1 --max-instances=3 --memory=1Gi`) to `us-central1`.
3. Grants `roles/run.invoker` to `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` (Layer 1 IAM).
4. Verifies authenticated `GET /health` and StreamableHTTP `POST /mcp` (`tools/list`).
5. Also supports `workflow_dispatch` so feature-branch demo deployments can be tested prior to merging a Draft PR.

---

## Related Architecture Decision Records
- [ADR-001: A2UI Schema Compatibility & Renderer Design](adr/ADR-001-A2UI-Schema-Compatibility-and-Renderer-Design.md)
- [ADR-002: Cloud Run Health Probing & Custom Catalog Visualizations](adr/ADR-002-Cloud-Run-Health-Probing-and-Custom-Catalog-Visualizations.md)
- [ADR-003: Automated CI/CD Deployment via GitHub Actions](adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md)
- [ADR-004: Compliance Workbench MCP App Architecture](adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md)
