# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Added **Demo 2 — Cymbal Coffee Roasters Compliance & Packaging Workbench (`mcp_compliance_app/`)**: a SEP-1865 MCP App (`@modelcontextprotocol/ext-apps` 2.x) deployed to Cloud Run (`cymbal-compliance-mcp`) for Gemini Enterprise (`cymbal-coffee-ge_1795523894616`), featuring a 7-SOP synthetic coffee-packaging corpus, structured Requirements Register, live `.docx` preview with inline redlines, partner-document impact flagging, multi-channel regulatory change simulator, immutable audit trail, and live `.docx` recompilation/export.
- Added cross-harness governance and developer docs (`AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `TODO.md`, `CHANGELOG.md`, `docs/COMPLIANCE_DEMO_SCRIPT.md`, and `docs/adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md`).
- Added curated repository skills under `.agents/skills/` (`mcp_apps_developer`, `cymbal_compliance_workbench`, `ge_custom_mcp_deployer`).
- Added automated Compliance MCP App WIF deployment workflow (`.github/workflows/deploy-compliance-mcp.yml`), GCP Organization Policy pre-flight checker (`mcp_compliance_app/scripts/check_org_policies.sh`), canonical Apache License 2.0 (`LICENSE`), `.repo-hub.json` (`public-oss` profile), and expanded `tests/unit/test_repo_hygiene.py` & `tests/unit/test_deployment_contract.py`.

### Changed

- Completed post-org-migration documentation alignment for `tridorian/cymbal-coffee-procurement-agent` across `README.md`, `GEMINI.md`, `SECURITY.md`, `TODO.md`, `DEMO_SCRIPT.md`, `deployment_metadata.json`, `docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md`, and `docs/adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md`, clearly distinguishing Demo 1 (Existing Procurement Agent) and Demo 2 (New Compliance Workbench MCP App).
- Upgraded default `GEMINI_MODEL` in `app/agent.py` from deprecated `gemini-3.5-flash` to `gemini-3.8-flash` ahead of Dec 1, 2026 Gemini 4 pricing transition (and documented `GEMINI_MODEL` in `.env.example`).
- Updated `pyproject.toml` with `Apache-2.0` license, `README.md`, project description, and non-placeholder maintainer metadata, and replaced workstation-local file URI ADR links in `docs/` with portable repo-relative Markdown links.

### Removed

- Pruned redundant/dead scaffold files (`tests/unit/test_dummy.py`, `docs/PROJECT_STATUS_AND_TODO.md`, `app/replay.json`, unused `deployment/terraform/cicd/` Cloud Build template, and 17 unused boilerplate `.agents/skills/*`).

### Security

- Added explicit least-privilege top-level `permissions: { contents: read }` and `concurrency` blocks to `.github/workflows/pr-checks.yml`, `.github/workflows/deploy.yml`, and `.github/workflows/deploy-compliance-mcp.yml`.
- Pinned all GitHub Actions to verified 40-character commit SHAs on `ubuntu-24.04` runners, standardized keyless Workload Identity Federation (`vars.GCP_WORKLOAD_IDENTITY_PROVIDER`), and added checksum-verified `gitleaks` secret scanning and `actionlint` validation to `pr-checks.yml`.
- Enforced `--no-allow-unauthenticated` across both Cloud Run services (`cymbal-coffee-procurement-dashboard` with direct IAP and `cymbal-compliance-mcp` with Discovery Engine Layer 1 IAM + optional Layer 2 OAuth 2.0 PKCE + sandboxed iframe CSP).

## [0.1.0] - 2026-07-31

### Added

- Built the Cymbal Coffee Intelligent Procurement & Inventory Automation Agent on Google ADK with FastAPI, A2A protocol support, and A2UI visual cards.
- Added real-time IoT bin telemetry, consumption velocity forecasting, purchase order creation, anomaly detection, and notification/delivery A2UI cards (`app/tools/`, `app/a2ui_config.py`).
- Added SVG progress bar image rendering with Cloud Run URLs and scenario-matched A2UI 0.8/0.9 card generation for Gemini Enterprise.
- Added automated GitHub Actions workflows for PR unit tests/linting (`.github/workflows/pr-checks.yml`) and Cloud Run deployment + Gemini Enterprise registration (`.github/workflows/deploy.yml`).
- Added unit, integration, and evaluation test suites (`tests/`), interactive local tester (`local_tester/`), Terraform deployment scaffolding (`deployment/`), and architecture decision records (`docs/adr/`).

### Fixed

- Hardened A2A/A2UI wire-protocol serialization, `userAction` extraction, and Gemini Enterprise card rendering.
- Removed vendored `gh` CLI binaries and man pages to keep the repository clean and fix GitHub language detection.
