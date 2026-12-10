# Cymbal Coffee Roasters — Gemini Enterprise Showcase

[![Google ADK](https://img.shields.io/badge/Google-ADK%20Agent-blue)](https://adk.dev/)
[![A2A Protocol](https://img.shields.io/badge/Protocol-A2A-green)](https://a2a-protocol.org/)
[![A2UI Enabled](https://img.shields.io/badge/A2UI-Enabled-orange)](https://github.com/a2ui-project/a2ui)
[![MCP Apps SEP-1865](https://img.shields.io/badge/MCP%20Apps-SEP--1865-26D07B)](https://apps.extensions.modelcontextprotocol.io/api/documents/Overview.html)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-informational)](LICENSE)

Unified **Gemini Enterprise** showcase for **Cymbal Coffee Roasters** — a synthetic **Coffee-as-a-Service** enterprise supplying **650+ coffee shops across 4 regions and 12 regional hubs** (`US West`, `Canada & Northeast`, `US Central`, `LATAM`), deployed to GCP project **`gemini-ent-playground`** (`536372737225`, `us-central1`) and Gemini Enterprise engine **`cymbal-coffee-ge_1795523894616`** ([App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US)).

![Cymbal Coffee Roasters — Unified Enterprise Architecture](docs/images/cymbal-unified-architecture.png)

---

## Meet Cymbal Coffee Roasters (Three Connected Acts)

Every agent, MCP tool, REST route, and Gemini Enterprise skill shares a single **1-Company Entity Spine** (`4 regions`, `12 regional hubs`, `7 strategic suppliers`, `6 franchise accounts`, `PO-CYMBAL-*`, and `CSOP`/`CGMP` SOP IDs):

- **Act 1 (Live) — [Procurement & Fleet Operations](DEMO_SCRIPT.md):** ADK + A2A agent (`14` ADK tools + `6` `/api/operations/*` routes) running the *Sense -> Stream -> Reason -> Replenish -> Order -> Notify* loop with 6-month historical trends, user-toggleable Light/Dark mode, auto-wake simulation (15-min idle spin-down), 5 business cards (`Executive Morning Brief`, `Store Onboarding`, `Supplier SLA`, `Preventive Maintenance`, `Subscription Churn`), and the **Live Fleet Command Center** (`Canvas` side panel).
- **Act 2 (Live) — [Compliance, Equipment SOPs & Live Skills Workbench](docs/COMPLIANCE_DEMO_SCRIPT.md):** SEP-1865 MCP App (`21` composable tools) powering governed `.docx` Clause DB redlines (`CSOP-3510`), Equipment SOP lookups (`CSOP-3010`, `CSOP-3549`, `CGMP-2135`), `.docx` export, **A2UI v1.0 over MCP** (`docs/A2UI_OVER_MCP.md`), and **Live Skills over MCP** (`docs/SKILLS_DEMO_GUIDE.md`).
- **Act 3 (Phase 2 Blueprint) — Enterprise Finance & AR Suite:** Multi-agent `AgentTool` orchestration on Vertex AI Agent Engine (`Executive Insights` -> `AR & Collections`, `Invoice & Billing Audit` with `ar.approver`-guarded `issue_credit_memo -> stg_credit_memos`, `Finance Reporting`) backed by BigQuery `cymbal_finance`.

---

## Multi-Agent & Composable Tool Topology

![Cymbal Coffee Roasters — Multi-Agent & Composable Tool Topology](docs/images/cymbal-agent-tool-topology.png)

### Agent, Tool & Workflow Builder Matrix

| Act | Runtime & Auth | Surface | Capabilities | Workflow Builder Reusability |
| :--- | :--- | :--- | :--- | :--- |
| **Act 1: Procurement & Ops** | Cloud Run (`--no-iap` IAM-only A2A) | A2UI v0.9 + Canvas | `14` ADK tools + `6` `/api/operations/*` REST routes | Telemetry, burn velocity, PO creation, onboarding, supplier SLA, PM & equipment SOP chains |
| **Act 2: Compliance & Skills** | Cloud Run (`--no-iap` StreamableHTTP `/mcp`) | SEP-1865 Cards & 4-Tab Workbench | `21` MCP tools + `skill://cymbal/*` resources | Clause queue, regulatory impact, `.docx` export, 12-hub lookup, equipment SOPs, live skill patching |
| **GE Skills Catalog** | Uploaded `skills/*/SKILL.md` + MCP | Gemini Enterprise Skills | `4` packaged playbooks (`scripts/package_gemini_skills.py`) | Enforces redline loops, CSOP lockout verification, expedite margin guards & onboarding QA gates |
| **Act 3: Finance & AR** *(Phase 2)* | Vertex AI Agent Engine + BigQuery | Call-and-Return `AgentTool` | `11` read-only BigQuery tools + `1` guarded write (`stg_credit_memos`) | Cross-act AR aging vs. franchise churn & 3-way `PO-CYMBAL-*` invoice reconciliation |

---

## Showcase Portal & Live Demo Catalog

Open the **4-Tab Enterprise Showcase Portal** at [cymbal-coffee-procurement-dashboard (`IAP-protected`)](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) to explore live KPIs, interactive zoomable architecture diagrams, all `57` registered tools/routes/skills, and 1-click presenter prompts.

### Demo 1 (Live): Procurement & Fleet Operations — A2A / A2UI Agent
- **Launch in Gemini Enterprise:** [Open Procurement Agent (`12250896375263118891`)](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) · [Enterprise Showcase Portal](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard)
- **Full Walkthrough:** [DEMO_SCRIPT.md](DEMO_SCRIPT.md)
- **Run it yourself:**
  1. Open the Procurement Agent Chat (auto-wakes the 60-minute session; spins down cleanly after 15 minutes idle) or optionally seed a critical SF drop from Tab 4 of the Showcase Portal.
  2. Run the copy-paste prompts in [DEMO_SCRIPT.md](DEMO_SCRIPT.md) or the Showcase Portal (`Morning Brief`, `Command Center`, `Supplier SLA`, `Preventive Maintenance`, `Onboarding`).
  3. Toggle Light / Dark mode from the `⋮` menu, Canvas action bar, or prompt (`"Switch to light mode"`).

### Demo 2 (Live): Compliance, Equipment SOPs & Live Skills — SEP-1865 MCP App
- **Launch in Gemini Enterprise:** [Open Cymbal Coffee App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) *(select **Cymbal Compliance & Packaging Workbench**)* · [GE Console](https://console.cloud.google.com/gemini-enterprise/locations/global/engines/cymbal-coffee-ge_1795523894616/agentic/agents?project=gemini-ent-playground)
- **Full Walkthroughs:** [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) · [docs/SKILLS_DEMO_GUIDE.md](docs/SKILLS_DEMO_GUIDE.md)
- **Run it yourself:**
  1. Open **Cymbal Compliance & Packaging Workbench** in Gemini Enterprise.
  2. Paste Prompts 1–4 from [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) to walk through Review Queue -> Live `.docx` Redline & Partner Impacts -> Regulatory Impact Scan -> Recompiled `.docx` Export & Audit Trail.
  3. Demo live skill patching using `list_cymbal_skills`, `get_cymbal_skill`, and `update_cymbal_skill` per [docs/SKILLS_DEMO_GUIDE.md](docs/SKILLS_DEMO_GUIDE.md).

![Cymbal Coffee Compliance Workbench Walkthrough](docs/images/compliance-workbench-walkthrough.gif)

---

## Local Developer Quick Start & CI Parity

### Fast Local Preflight & Diagram Generation (Zero Cloud Credentials Required)
```bash
python3 scripts/preflight_local.py                  # Unit suites + Studio 50/50 schemas + PNG & skill checks
python3 scripts/package_gemini_skills.py --check    # Validate skills/*/SKILL.md bundles
python3 scripts/generate_architecture_diagrams.py   # Regenerate docs/images/* and app/static/images/* PNGs
ruff check .
```

### Demo 1 (`app/` — Python 3.11–3.13 + `uv`)
```bash
uv sync --all-groups
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
uv run python local_tester/server.py   # Local A2UI canvas at http://localhost:8001
```

#### Preview Cards Without Deploying (A2UI v0.9 Studio)
```bash
python3 local_tester/studio.py --port 8010   # stdlib only; see local_tester/STUDIO.md
# http://127.0.0.1:8010/?surface=fleet_inventory&state=multi_crisis&theme=dark&vw=390
python3 local_tester/capture_studio.py --quick   # Playwright screenshots, fails on console errors
```

#### Persona Prompt Evals and Local ADK
```bash
python3 tests/eval/run_persona_eval.py   # offline, no credentials; see tests/eval/README.md
uv run adk web      # interactive local agent UI
uv run adk run app  # CLI chat
```

#### Hybrid UI & Upstream Compatibility
Inline A2UI v0.9 cards (Material components, `VegaChart`) and a `Canvas` side panel are served by the A2A agent. The MCP App (`ui://`) serves focused task cards, the full 4-tab Workbench, and A2UI v1.0 over MCP. Version tracking lives in [docs/A2UI_COMPATIBILITY.md](docs/A2UI_COMPATIBILITY.md) (`python3 scripts/check_a2ui_compat.py`).

### Demo 2 (`mcp_compliance_app/` — Node.js 20+ + `npm`)
```bash
cd mcp_compliance_app
npm ci
npm run build
npm test
npm run dev          # StreamableHTTP MCP server on http://localhost:8080/mcp
```

---

## Repository Layout

```text
cymbal-coffee-procurement-agent/
├── AGENTS.md                        # Cross-harness AI agent navigation & guardrails
├── CONTRIBUTING.md                  # PR workflow, CI gates & adding Demo 3+
├── GEMINI.md                        # Dual-demo ADK + MCP Apps developer quickstart
├── DEMO_SCRIPT.md                   # Act 1 (Live): Procurement Agent walkthrough
├── SECURITY.md                      # Vulnerability reporting & 2-layer security standards
├── TODO.md                          # Active engineering & repo backlog
├── CHANGELOG.md                     # Version history (Keep a Changelog)
├── deployment_metadata.json         # Active GCP & Gemini Enterprise deployment identifiers
├── app/                             # Act 1: Python ADK/A2A Agent, FastAPI & Showcase Portal
├── local_tester/                    # Act 1: Local A2UI Studio & Playwright visual test harness
├── mcp_compliance_app/              # Act 2: TypeScript/React SEP-1865 Compliance & Skills MCP App
├── skills/                          # Uploadable Gemini Enterprise SKILL.md playbooks (4 skills)
├── scripts/                         # Preflight runner, skill packager & diagram generator
├── docs/
│   ├── images/                      # Retina architecture PNGs & Compliance Walkthrough GIF
│   ├── COMPLIANCE_DEMO_SCRIPT.md    # Act 2 (Live): Compliance Workbench walkthrough
│   ├── SKILLS_DEMO_GUIDE.md         # Live Skills & Skills-over-MCP demo guide
│   ├── A2UI_COMPATIBILITY.md        # Upstream A2UI v0.9 / v1.0 tracking
│   ├── A2UI_OVER_MCP.md             # Dual-surface A2UI inside SEP-1865 MCP guide
│   ├── DEVELOPMENT_AND_DEPLOYMENT_FLOW.md
│   └── adr/                         # Architecture Decision Records (ADR-001 through ADR-004)
├── .agents/skills/                  # Curated repo-specific agent skills
├── .github/workflows/               # PR checks + WIF Cloud Run CI/CD for both services
└── tests/                           # Python unit, integration, hygiene & deploy contract tests
```

---

## Documentation & Architecture

- **Contributor & Agent Guides:** [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) · [GEMINI.md](GEMINI.md) · [SECURITY.md](SECURITY.md)
- **Demo Guides & Skills:** [DEMO_SCRIPT.md](DEMO_SCRIPT.md) · [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) · [docs/SKILLS_DEMO_GUIDE.md](docs/SKILLS_DEMO_GUIDE.md)
- **A2UI & MCP Specs:** [docs/A2UI_COMPATIBILITY.md](docs/A2UI_COMPATIBILITY.md) · [docs/A2UI_OVER_MCP.md](docs/A2UI_OVER_MCP.md)
- **CI/CD & Cloud Run Deployment:** [docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md](docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md) · [`.github/workflows/pr-checks.yml`](.github/workflows/pr-checks.yml) · [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) · [`.github/workflows/deploy-compliance-mcp.yml`](.github/workflows/deploy-compliance-mcp.yml)
- **Architecture Decision Records:** [ADR-001](docs/adr/ADR-001-A2UI-Schema-Compatibility-and-Renderer-Design.md) · [ADR-002](docs/adr/ADR-002-Cloud-Run-Health-Probing-and-Custom-Catalog-Visualizations.md) · [ADR-003 (WIF CI/CD)](docs/adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md) · [ADR-004 (Compliance MCP App)](docs/adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md)
- **Roadmap & History:** [TODO.md](TODO.md) · [CHANGELOG.md](CHANGELOG.md)
