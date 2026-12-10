# Contributing to Cymbal Coffee Roasters (Gemini Enterprise Showcase)

Thank you for contributing to `tridorian/cymbal-coffee-procurement-agent`. This repository is maintained by Tridorian under the **Apache-2.0** license as a public reference showcase hosting **multiple independent Gemini Enterprise demos** under the synthetic Cymbal Coffee Roasters brand.

AI coding agents should also read [AGENTS.md](AGENTS.md) and [GEMINI.md](GEMINI.md) before making changes.

---

## 1. Branching & Pull Request Workflow

1. **Branch from `main`** using a descriptive prefix:
   - `feat/<short-topic>` — new demo capabilities, MCP App tools, or agent flows
   - `fix/<short-topic>` — bug fixes, CI repairs, or deployment hardening
   - `docs/<short-topic>` — documentation, demo scripts, or ADR updates
2. **Never push directly to `main`.** Always open a **Draft Pull Request** (`gh pr create --draft --body-file ...`) first so `.github/CODEOWNERS` and reviewers are not paged prematurely.
3. **Full, Untruncated PR Descriptions (Mandatory):** Follow [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md) and always pass `--body-file` (never inline double-quoted `--body` strings containing backticks, which shells can mangle or truncate).
4. **Keep commits focused** using Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`).
5. **CI Self-Heal to 100% Green:** Watch `.github/workflows/pr-checks.yml` on your Draft PR and fix/re-push any failing check until every required check is 100% green before marking the PR ready for review.

---

## 2. What Never Goes in This Repo

- **No customer or prospect data:** Zero client names, figures, incident details, or client-specific file IDs in code, tests, docs, or skills.
- **No secrets or credentials:** Zero API keys, OAuth client secrets, tokens, or service-account JSONs.
- **No internal hostnames or private IPs:** Keep 100% of configs and scripts generic and public-OSS clean.

---

## 3. Local vs. PR CI Pre-Flight Split (Zero-Theater Guardrails)

| Layer | Where It Runs | What It Checks (Non-Overlapping) |
| --- | --- | --- |
| **Fast Inner Loop** | **Local** (`python3 scripts/preflight_local.py` + `ruff check .`) | Dynamic behavior-contract tests, 50/50 GE composite JSON schema validation, `skills/*/SKILL.md` frontmatter, and targeted `capture_studio.py --themes dark,light` SVG/contrast QA. |
| **Clean-Room Runtime** | **PR CI** (`PR Checks/test`) | Locked Python 3.12 `uv.lock` runtime (`google-adk`, `a2a-sdk`, `a2ui-agent-sdk`), `gitleaks`, `actionlint`, and `package_gemini_skills.py --check`. |
| **Live Container E2E** | **PR CI** (`container-smoke` & `compliance-mcp-checks`) | Path-filtered Docker builds + real `POST /a2a/app` (`message/send` -> A2UI `v0.9`), `/api/operations/brief`, `POST /mcp` (`tools/list` + `tools/call`), and zero-CDN CSP bundle check. |

Run the checks relevant to the demo(s) you touched before pushing:

### Unified Local Preflight + Lint (Required for Every PR)
```bash
python3 scripts/preflight_local.py
ruff check .
```
`scripts/preflight_local.py` runs unit tests, validates all 50 A2UI surfaces against the Gemini Enterprise composite catalog, checks `app/static/dashboard.html` container-smoke markers, and validates `skills/*/SKILL.md` frontmatter.

### Visual Dark + Light QA (Required When Changing A2UI Cards)
```bash
python3 local_tester/capture_studio.py --viewports 760 --themes dark,light --only <surface>
```
Confirm 0 console/page errors and inspect the Dark and Light PNGs before pushing.

### Demo 1 Full Coverage (`app/` — Python 3.12 + `uv`)
```bash
uv sync --all-groups
uv run ruff check .
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
```

### Demo 2: Compliance MCP App (`mcp_compliance_app/`)
```bash
cd mcp_compliance_app
npm ci
npm test
npm run build
```

### Gemini Enterprise Skills Standards & Packaging (`skills/`)
- Each skill lives in `skills/<skill-name>/SKILL.md` with YAML frontmatter where `name` matches the folder name and `description` is `<= 300` characters (concise so it does not crowd the shared context budget).
- Optional supporting notes go under `references/` (Gemini Enterprise loads `references/`).
- Validate and package uploadable ZIPs with:
```bash
python3 scripts/package_gemini_skills.py --check   # CI / preflight check
python3 scripts/package_gemini_skills.py           # writes dist/gemini-enterprise/*.zip
```

### Repository-Wide Security & Hygiene
- **Secrets scan:** `gitleaks dir . --no-banner --redact`
- **Workflow lint:** `actionlint`
- **Docs, links & OSS hygiene:** Covered by `tests/unit/test_repo_hygiene.py` (no workstation-local file URIs, no broken relative Markdown links, zero personal handles or non-public customer leaks).
- **Deployment contracts:** Covered by `tests/unit/test_deployment_contract.py` (no `--allow-unauthenticated`, no legacy project IDs, required Cloud Run and Dockerfile hardening flags).

---

## 3. Adding a New Demo to Cymbal Coffee (Demo 3+)

Follow this blueprint whenever adding a new showcase demo alongside Demo 1 (`app/`) and Demo 2 (`mcp_compliance_app/`):

1. **Isolate Code in a Self-Contained Directory:** Create a dedicated top-level folder (for example, `mcp_<domain>_app/` or `<domain>_agent/`) with its own `Dockerfile`, dependency manifest, unit/protocol tests, and synthetic Cymbal Coffee seed data. **Do not modify existing demos** (`app/`, `mcp_compliance_app/`, `DEMO_SCRIPT.md`, or their deploy workflows) so live demos remain rock-solid.
2. **Provision an Isolated Cloud Run Service & WIF Workflow:**
   - Add a dedicated `.github/workflows/deploy-<demo>.yml` workflow targeting `gemini-ent-playground` (`us-central1`) via keyless Workload Identity Federation (`vars.GCP_WORKLOAD_IDENTITY_PROVIDER`, `vars.GCP_SERVICE_ACCOUNT`), deploying with `--no-allow-unauthenticated`, `ubuntu-24.04`, 40-char SHA-pinned actions, and least-privilege `permissions`.
   - Add an independent CI test + Docker smoke job in `.github/workflows/pr-checks.yml` and matching security assertions in `tests/unit/test_deployment_contract.py`.
3. **Document & Register the Demo Cleanly:**
   - Write a standalone presenter walkthrough in `docs/<DEMO_NAME>_DEMO_SCRIPT.md` with plain-English prompts and zero jargon in talking points.
   - Add a crisp **Demo Catalog** entry in [README.md](README.md) (1-line "When to use this demo", Gemini Enterprise launch link, and 3-step quick-start).
   - Record the architectural decision in `docs/adr/ADR-00X-<Topic>.md` and add a service metadata block to `deployment_metadata.json`.
4. **Enforce `public-oss` Synthetic Data Hygiene:**
   - Keep 100% of personas, documents, SKUs, and sample datasets under **Cymbal Coffee Roasters** (zero customer names, client personnel, proprietary terms, internal pricing, or credentials).
   - Use only permissive open-source dependencies (MIT, Apache-2.0, BSD, ISC) and add `SPDX-License-Identifier: Apache-2.0` headers to new source files.
5. **Ship via Draft PR & CI Gate:** Open a Draft PR (`gh pr create --draft`), drive `.github/workflows/pr-checks.yml` to 100% green, validate live deployment via `workflow_dispatch` if needed, and request peer review before merging to `main`.

---

## 4. Public-OSS & Security Standards

- **Zero Customer / Confidential Data:** Keep 100% of sample data, personas (`Elena Morales`, `Marcus Chen`), SOP documents, and screenshots strictly under the synthetic **Cymbal Coffee Roasters** brand and generic **Enterprise Document Vault** terminology.
- **License Compatibility:** This repo is `Apache-2.0`. Only add dependencies with permissive open-source licenses (MIT, Apache-2.0, BSD, ISC). Do not vendor proprietary SDKs or Pro components. Add `SPDX-License-Identifier: Apache-2.0` headers to new source files.
- **GitHub Actions Hardening:** All third-party actions in `.github/workflows/` must be pinned to full 40-character commit SHAs, run on `ubuntu-24.04`, declare minimal `permissions`, and authenticate to GCP via keyless Workload Identity Federation (WIF).
- **Cloud Run Security:** Every Cloud Run service (`cymbal-coffee-procurement-dashboard`, `cymbal-compliance-mcp`, and future demos) must deploy with `--no-allow-unauthenticated`.

---

## 5. Deployments & Architecture Decisions

- Production deployments run exclusively via GitHub Actions WIF workflows targeting `gemini-ent-playground` (`us-central1`) and Gemini Enterprise engine `cymbal-coffee-ge_1795523894616` (see [docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md](docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md)):
  - `.github/workflows/deploy.yml` -> Demo 1 Procurement Agent (`cymbal-coffee-procurement-dashboard`)
  - `.github/workflows/deploy-compliance-mcp.yml` -> Demo 2 Compliance MCP App (`cymbal-compliance-mcp`)
- Significant architectural changes require an ADR under `docs/adr/` (see [ADR-003](docs/adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md) and [ADR-004](docs/adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md)).

For vulnerability reporting, see [SECURITY.md](SECURITY.md).
