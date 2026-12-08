# Agent Working Guide (`AGENTS.md`)

This repository is the **Cymbal Coffee Roasters — Gemini Enterprise Showcase** (`tridorian/cymbal-coffee-procurement-agent`), maintained by Tridorian under the `public-oss` (`Apache-2.0`) profile.

It hosts **two independent Gemini Enterprise demos** targeting GCP project `gemini-ent-playground` (`536372737225`, region `us-central1`) and Gemini Enterprise engine `cymbal-coffee-ge_1795523894616` ([App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US)):

| Demo | Directory | Stack | Protocol & GE Integration | Cloud Run Service | Demo Script |
|---|---|---|---|---|---|
| **Demo 1 (Existing): Procurement & Inventory Automation** | `app/` | Python 3.12 · Google ADK · FastAPI | External **A2A Agent** (ID `12250896375263118891`) + **A2UI v0.9** cards (direct IAP enabled) | `cymbal-coffee-procurement-dashboard` | [DEMO_SCRIPT.md](DEMO_SCRIPT.md) |
| **Demo 2 (New): Compliance & Packaging Workbench** | `mcp_compliance_app/` | Node 22 · TypeScript · React 19 · Vite | **MCP App (SEP-1865)** StreamableHTTP (`POST /mcp`) + `ui://` single-file widget via **Custom MCP Server Data Store** | `cymbal-compliance-mcp` | [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) |

> **Important:** Demo 2 (`mcp_compliance_app/`) is added *alongside* Demo 1 (`app/`). Preserve Demo 1 (`app/`, `DEMO_SCRIPT.md`, `.github/workflows/deploy.yml`, and `cymbal-coffee-procurement-dashboard`) completely intact unless a task explicitly targets Demo 1.

---

## Repository Map

- `app/` — **Demo 1 (Existing):** Python ADK/A2A Procurement Agent (`agent.py`, `a2ui_config.py`, `fast_api_app.py`, `tools/`, `static/dashboard.html`).
- `local_tester/` — Local visual A2UI harness for Demo 1.
- `mcp_compliance_app/` — **Demo 2 (New):** TypeScript Compliance & Packaging Workbench MCP App:
  - `src/data/` — Shared TypeScript contracts (`types.ts`) and synthetic Cymbal Coffee Roasters SOP suite (`corpus.ts`: `CSOP-3510`, `CSOP-3030`, `CSOP-3010`, `CSOP-3120`, `CGMP-2135`, `CSOP-3549`, `CSOP-0000`), structured Requirements Register, Master Definitions, Test Methods, and 3 regulatory/retailer/internal change packets.
  - `src/server/` — StreamableHTTP Express MCP server (`index.ts`), `@modelcontextprotocol/ext-apps` tool/resource registry (`mcpServer.ts`), structured clause store & audit log (`store.ts`), and MIT `docx` recompiler (`docxGenerator.ts`).
  - `src/ui/` — React 19 single-file MCP App (`workbench.html` bundled via `vite-plugin-singlefile`) featuring an on-rails Review Queue, live `.docx` preview with inline redlines, partner-document impact flags, regulatory change simulator, and Requirements Register.
  - `scripts/` — Org Policy pre-flight checker (`check_org_policies.sh`) and static `.docx`/CSV seed generator (`generate_seed_files.ts`).
- `tests/` — Python unit, integration, repo-hygiene ([`tests/unit/test_repo_hygiene.py`](tests/unit/test_repo_hygiene.py)), and deployment-contract ([`tests/unit/test_deployment_contract.py`](tests/unit/test_deployment_contract.py)) suites.
- `docs/` — Architecture Decision Records (`docs/adr/ADR-001` through `ADR-004`), dual-service CI/CD guide ([`docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md`](docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md)), and Demo 2 walkthrough ([`docs/COMPLIANCE_DEMO_SCRIPT.md`](docs/COMPLIANCE_DEMO_SCRIPT.md)).
- `.agents/skills/` — Curated repo-specific agent skills (see Skill Routing below).
- `.github/workflows/` — `pr-checks.yml` (CI quality gates), `deploy.yml` (Demo 1 Procurement A2A deploy), `deploy-compliance-mcp.yml` (Demo 2 Compliance MCP App deploy).

---

## Mandatory Guardrails for Agents

1. **Public-OSS & Client Neutrality:** This repository is public (`Apache-2.0`). Never commit real customer names, client personnel names, proprietary client terms, internal pricing/rates, personal handles, legacy project IDs, or credentials. Keep all demo personas (`Elena Morales`, `Marcus Chen`), SOPs, and vault terminology (`Enterprise Document Vault`) strictly under the synthetic **Cymbal Coffee Roasters** brand.
2. **Draft PRs Only & CI Self-Heal:** Always develop on a feature branch (`feat/*`, `fix/*`, `docs/*`), open a **Draft PR** (`gh pr create --draft`) against `main`, and iterate on `.github/workflows/pr-checks.yml` until 100% green before requesting review. Never push directly to `main`.
3. **Security & Cloud Run Invariants:**
   - Never use `--allow-unauthenticated` on Cloud Run deploy commands.
   - Pin all GitHub Actions to 40-character commit SHAs on `ubuntu-24.04` runners with explicit least-privilege `permissions`.
   - Keep `mcp_compliance_app` single-file UI strictly free of external script/font CDNs so Gemini Enterprise sandbox CSP never breaks.
   - Include `SPDX-License-Identifier: Apache-2.0` headers on new source files.
4. **Preserve Demo 1 Stability:** Do not modify `pyproject.toml` package name (`cymbal-coffee-procurement-agent`), `app/agent.py` default model (`gemini-3.8-flash`), `app/fast_api_app.py` IAP behavior, or `.github/workflows/deploy.yml` unless explicitly requested.
5. **Portable Documentation Links:** Never use workstation-local file URIs or stale project IDs in Markdown docs. Relative links across root docs, `docs/**/*.md`, and `.agents/skills/**/*.md` are enforced by `tests/unit/test_repo_hygiene.py`.

---

## Verification Commands

### Demo 2: Compliance MCP App (`mcp_compliance_app/`)
```bash
cd mcp_compliance_app
npm ci
npm run build        # Typecheck + Vite single-file UI bundle + server compile
npm test             # Vitest protocol, redline, partner-impact, audit & .docx OOXML tests
npm run dev          # Local watch server on http://localhost:8080/mcp
```

### Demo 1: Procurement Agent (`app/`)
```bash
uv sync --all-groups
uv run ruff check .
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
```

### Security & Workflow Checks
```bash
gitleaks dir . --no-banner --redact
actionlint
```

---

## Curated Repo Skill Routing (`.agents/skills/`)

| When Working On | Load Skill |
|---|---|
| Building/editing the Compliance MCP App server or React `ui://` UI | [`.agents/skills/mcp_apps_developer/SKILL.md`](.agents/skills/mcp_apps_developer/SKILL.md) |
| Designing or extending Cymbal SOP workflows, prompts, or starter chips | [`.agents/skills/cymbal_compliance_workbench/SKILL.md`](.agents/skills/cymbal_compliance_workbench/SKILL.md) |
| Deploying `cymbal-compliance-mcp` to Cloud Run or wiring GE Custom MCP Data Store | [`.agents/skills/ge_custom_mcp_deployer/SKILL.md`](.agents/skills/ge_custom_mcp_deployer/SKILL.md) |
| Editing the Demo 1 Python ADK / A2A Procurement Agent | [`.agents/skills/adk_a2a_developer/SKILL.md`](.agents/skills/adk_a2a_developer/SKILL.md) |
| Editing Demo 1 A2UI cards or running the local A2UI canvas | [`.agents/skills/a2ui_developer/SKILL.md`](.agents/skills/a2ui_developer/SKILL.md) and [`.agents/skills/a2ui_local_tester/SKILL.md`](.agents/skills/a2ui_local_tester/SKILL.md) |
| Registering or debugging Gemini Enterprise A2A agents | [`.agents/skills/gemini_enterprise_agent_registrar/SKILL.md`](.agents/skills/gemini_enterprise_agent_registrar/SKILL.md) |

See [CONTRIBUTING.md](CONTRIBUTING.md) for PR review rules and [GEMINI.md](GEMINI.md) for day-to-day execution commands.
