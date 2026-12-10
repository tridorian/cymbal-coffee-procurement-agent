# Cymbal Coffee Roasters — Gemini Enterprise Showcase

[![Google ADK](https://img.shields.io/badge/Google-ADK%20Agent-blue)](https://adk.dev/)
[![A2A Protocol](https://img.shields.io/badge/Protocol-A2A-green)](https://a2a-protocol.org/)
[![A2UI Enabled](https://img.shields.io/badge/A2UI-Enabled-orange)](https://github.com/a2ui-project/a2ui)
[![MCP Apps SEP-1865](https://img.shields.io/badge/MCP%20Apps-SEP--1865-26D07B)](https://apps.extensions.modelcontextprotocol.io/api/documents/Overview.html)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-informational)](LICENSE)

Multi-demo **Gemini Enterprise** showcase for **Cymbal Coffee Roasters** (a synthetic **Coffee-as-a-Service** enterprise supplying **650+ coffee shops across North & South America**), deployed to GCP project **`gemini-ent-playground`** (`536372737225`, `us-central1`) and Gemini Enterprise engine **`cymbal-coffee-ge_1795523894616`** ([App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US)).

**Two-Act Story:**
- **Act 1 — [Intelligent Procurement & IoT Automation](DEMO_SCRIPT.md):** 6-step *Sense -> Stream -> Reason -> Replenish -> Order -> Notify* loop across **12 regional hubs in 4 regions** (`US West`, `Canada & Northeast`, `US Central`, `LATAM`) representing **650+ shops**, with 6-month historical trends, user-toggleable Light/Dark mode, auto-wake simulation (15-min idle spin-down), 5 business cards, and the **Live Fleet Command Center** (`Canvas` side panel).
- **Act 2 — [Compliance & Operations Workbench](docs/COMPLIANCE_DEMO_SCRIPT.md):** Governed human-in-the-loop SOP redlines, Equipment SOP lookups (`CSOP-3010`, `CSOP-3549`, `CGMP-2135`), `.docx` export, **A2UI v1.0 over MCP** (`docs/A2UI_OVER_MCP.md`), and **Live Skills over MCP** (`docs/SKILLS_DEMO_GUIDE.md`) — 21 composable MCP tools reusable across Workflow Builder steps and future agents.

---

## Demo Catalog

### Demo 1 (Existing): Procurement & Inventory Automation — A2A / A2UI Agent
- **When to use this demo:** Show retail/operations audiences real-time IoT bean & milk telemetry, stockout velocity forecasting, automated PO approval, and rich **A2UI v0.9 Material + VegaChart** cards (`MaterialCard`, `MaterialProgressBar`, `MaterialTable`, `Stepper`, `VegaChart`) directly inside Gemini Enterprise Chat.
- **Launch in Gemini Enterprise:** [Open Procurement Agent (`12250896375263118891`)](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) · [Backend Simulator & Demo Launcher](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) *(IAP-protected)*
- **Full Walkthrough:** [DEMO_SCRIPT.md](DEMO_SCRIPT.md)
- **Run it yourself (3 steps):**
  1. Open the [Cloud Run Control Panel](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) and click **Wake Up Demo (60m)** -> **Trigger Critical Bean Stock (12% SF)**.
  2. Open the [Procurement Agent Chat](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) and run the 4 copy-paste prompts in [DEMO_SCRIPT.md](DEMO_SCRIPT.md).
  3. Switch back to the Control Panel to show `PO-CYMBAL-1001` generated live.

### Demo 2 (New): Compliance & Packaging Workbench — SEP-1865 MCP App
- **When to use this demo:** Show quality, legal, and compliance teams how unstructured Word SOPs (`.docx`) become a governed Clause DB with **focused single-task inline chat cards** (clause redlines, review queue, rule impacts, store telemetry, PO confirmation) that expand on demand into the full 4-tab Workbench with live `.docx` export inside Gemini Enterprise — plus 12-hub Cymbal Coffee Operations, Equipment SOPs, and **Live Skills over MCP** (`list_cymbal_skills`, `get_cymbal_skill`, `update_cymbal_skill`; 21 tools total).
- **Launch in Gemini Enterprise:** [Open Cymbal Coffee App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) *(select **Cymbal Compliance & Packaging Workbench**)* · [GE Console](https://console.cloud.google.com/gemini-enterprise/locations/global/engines/cymbal-coffee-ge_1795523894616/agentic/agents?project=gemini-ent-playground)
- **Full Walkthrough:** [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md)
- **Run it yourself (3 steps):**
  1. Open [Cymbal Coffee App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) and open the **Cymbal Compliance & Packaging Workbench** connector/agent (backed by Cloud Run `cymbal-compliance-mcp`).
  2. Paste Prompts 1–4 from [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) to walk through Review Queue -> Live `.docx` Redline & Partner Impacts -> Regulatory Impact Scan -> Recompiled `.docx` Export & Audit Trail.
  3. Click **Reset** in the workbench header between dry runs to restore the initial SOP state.

![Cymbal Coffee Compliance Workbench Walkthrough](docs/images/compliance-workbench-walkthrough.gif)

---

## Local Developer Quick Start

### Demo 1 (`app/` — Python 3.11–3.13 + `uv`)
```bash
uv sync --all-groups
uv run ruff check .
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
uv run python local_tester/server.py   # Local A2UI canvas at http://localhost:8001
```

#### Preview cards without deploying (A2UI v0.9 Studio)
```bash
python3 local_tester/studio.py --port 8010   # stdlib only; see local_tester/STUDIO.md
# http://127.0.0.1:8010/?surface=fleet_inventory&state=multi_crisis&theme=dark&vw=390
python3 local_tester/capture_studio.py --quick   # Playwright screenshots, fails on console errors
```

#### Persona prompt evals and local ADK
```bash
python3 tests/eval/run_persona_eval.py   # offline, no credentials; see tests/eval/README.md
uv run adk web      # interactive local agent UI
uv run adk run app  # CLI chat
```

#### Hybrid UI
Inline A2UI v0.9 cards (Material components, `VegaChart`) and a `Canvas` side panel
are served by the A2A agent. The MCP App (`ui://`) serves focused task cards and the
full Fleet Operations view. A2UI version support is tracked in
`docs/A2UI_COMPATIBILITY.md` (`python3 scripts/check_a2ui_compat.py`).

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
├── DEMO_SCRIPT.md                   # Demo 1 (Existing): Procurement Agent walkthrough
├── SECURITY.md                      # Vulnerability reporting & 2-layer security standards
├── TODO.md                          # Active engineering & repo backlog
├── CHANGELOG.md                     # Version history (Keep a Changelog)
├── deployment_metadata.json         # Active GCP & Gemini Enterprise deployment identifiers
├── app/                             # Demo 1: Python ADK/A2A Procurement Agent & FastAPI backend
├── local_tester/                    # Demo 1: Local A2UI visual test harness
├── mcp_compliance_app/              # Demo 2: TypeScript/React SEP-1865 Compliance MCP App
├── docs/
│   ├── COMPLIANCE_DEMO_SCRIPT.md    # Demo 2 (New): 15-minute live Compliance Workbench walkthrough
│   ├── DEVELOPMENT_AND_DEPLOYMENT_FLOW.md
│   └── adr/                         # Architecture Decision Records (ADR-001 through ADR-004)
├── .agents/skills/                  # Curated repo-specific agent skills
├── .github/workflows/               # PR checks + WIF Cloud Run CI/CD for both services
└── tests/                           # Python unit, integration, hygiene & deploy contract tests
```

---

## Documentation & Architecture

- **Contributor & Agent Guides:** [CONTRIBUTING.md](CONTRIBUTING.md) *(includes "Adding a New Demo")* · [AGENTS.md](AGENTS.md) · [GEMINI.md](GEMINI.md) · [SECURITY.md](SECURITY.md)
- **CI/CD & Cloud Run Deployment:** [docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md](docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md) · [`.github/workflows/pr-checks.yml`](.github/workflows/pr-checks.yml) · [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) · [`.github/workflows/deploy-compliance-mcp.yml`](.github/workflows/deploy-compliance-mcp.yml)
- **Architecture Decision Records:** [ADR-001](docs/adr/ADR-001-A2UI-Schema-Compatibility-and-Renderer-Design.md) · [ADR-002](docs/adr/ADR-002-Cloud-Run-Health-Probing-and-Custom-Catalog-Visualizations.md) · [ADR-003 (WIF CI/CD)](docs/adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md) · [ADR-004 (Compliance MCP App)](docs/adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md)
- **Roadmap & History:** [TODO.md](TODO.md) · [CHANGELOG.md](CHANGELOG.md)
