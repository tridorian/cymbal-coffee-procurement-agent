# ADR-003: Automated CI/CD Deployment via GitHub Actions over Manual Scripting

## Status
Accepted (Updated Dec 2026 for WIF, Direct IAP & Discovery Engine REST API)

## Context
Previously, agent deployments to Vertex AI Agent Engine and Cloud Run were initiated manually from developer workstations using local Python scripts (`deploy_ae.py`).

Manual script execution suffered from key operational issues:
1. **Environment Variance**: Local Python virtual environments (`.venv`), SDK dependencies, and environment variables differed between workstations.
2. **Endpoint & Protocol Mismatch**: Local deployment scripts created standalone Reasoning Engine instances that required custom GCP IAM authentication headers, causing `401/403` transport errors when invoked by Gemini Enterprise.
3. **Lack of Audit Trail & Security Risks**: Manual deployments bypassed pull request reviews, automated CI test suites (`pr-checks.yml`), and keyless WIF credential management.

## Decision
We deprecate manual local deployment script execution (`deploy_ae.py`). We adopt **GitHub Actions CI/CD with Workload Identity Federation (WIF)** (`.github/workflows/deploy.yml` for the Procurement Agent, and `.github/workflows/deploy-compliance-mcp.yml` for the Compliance MCP App per [ADR-004](ADR-004-Compliance-Workbench-MCP-App-Architecture.md)) as the authoritative deployment pipelines.

### Key Architectural Rules
1. **Private Cloud Run Services (`--no-allow-unauthenticated`)**: All production deployments build and ship containerized services to Google Cloud Run in `gemini-ent-playground` (`us-central1`) with `--no-allow-unauthenticated`. The Procurement dashboard service (`cymbal-coffee-procurement-dashboard`) additionally uses Cloud Run direct IAP for browser access.
2. **Automated Quality & Security Gates**: Code must pass `.github/workflows/pr-checks.yml` (`gitleaks`, `actionlint`, `ruff`, `pytest --cov=app --cov-fail-under=80`, `npm test`, and Docker smoke probes) before PR merge.
3. **Automated Deployment Triggers**: Merges to `main` trigger WIF deployment workflows via `google-github-actions/auth` (pinned to 40-char SHAs).
4. **Automatic Gemini Enterprise A2A Registration**: Following Cloud Run deployment of `cymbal-coffee-procurement-dashboard`, `.github/workflows/deploy.yml` verifies the Cloud Run Ready condition, extracts `/a2a/app/.well-known/agent-card.json` (IAP-aware), and registers/patches the agent directly through the Discovery Engine `v1alpha` REST API (`.../assistants/default_assistant/agents`).
5. **Mandatory `ALL_USERS` Sharing Scope**: The deployment workflow enforces `"sharingConfig": { "scope": "ALL_USERS" }` via Discovery Engine PATCH so the agent appears immediately in end-user agent pickers.
6. **Required CI/CD IAM Roles**: The WIF CI/CD Service Account (`ge-demo-deployer@gemini-ent-playground.iam.gserviceaccount.com`) holds Cloud Run, Artifact Registry, IAM Service Account User, and `roles/discoveryengine.admin` permissions on `gemini-ent-playground`.

## Consequences

### Positive
- **Zero Local Deployment Keys**: No static service-account JSON keys or workstation admin creds required.
- **Strict Quality & Security Gates**: Prevents regressions, leaked secrets, or unauthenticated Cloud Run exposure from reaching `gemini-ent-playground`.
- **Auditability**: Every cloud release links directly to an audited Git commit SHA and GitHub Actions run log.

### Negative / Trade-offs
- Production rollouts go through GitHub Actions (`main` merge or explicit `workflow_dispatch` for pre-merge demo validation) rather than ad-hoc local deploys.
