# Cymbal Coffee Roasters: Gemini Enterprise Showcase

[![Google ADK](https://img.shields.io/badge/Google-ADK%20Agent-blue)](https://adk.dev/)
[![A2A Protocol](https://img.shields.io/badge/Protocol-A2A-green)](https://a2a-protocol.org/)
[![A2UI Enabled](https://img.shields.io/badge/A2UI-Enabled-orange)](https://github.com/a2ui-project/a2ui)
[![MCP Apps SEP-1865](https://img.shields.io/badge/MCP%20Apps-SEP--1865-26D07B)](https://apps.extensions.modelcontextprotocol.io/api/documents/Overview.html)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-informational)](LICENSE)

**Cymbal Coffee Roasters** is a synthetic Coffee-as-a-Service enterprise supplying 650+ coffee shops across 4 regions and 12 regional hubs (`US West`, `Canada & Northeast`, `US Central`, `LATAM`). This repository showcases how custom Google Cloud agents, interactive chat UIs, governed document workflows, and live execution tracing work together inside **Gemini Enterprise**.

![Cymbal Coffee Roasters Unified Enterprise Architecture](docs/images/cymbal-unified-architecture.png)

---

## What You Can See Live

Every live tool, REST route, MCP action, and skill shares one company data spine (`4 regions`, `12 regional hubs`, `7 suppliers`, `6 franchise accounts`).

| Surface | What It Demonstrates | Live Launch | Guide |
| :--- | :--- | :--- | :--- |
| **Act 1: Procurement & Fleet Ops** | Live IoT bin telemetry, 6-month spend trends, 5 business cards, PO creation, and the Canvas Command Center over A2A + A2UI v0.9 (`14` ADK tools, `6` REST routes) | [Open Agent Chat](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) | [DEMO_SCRIPT.md](DEMO_SCRIPT.md) |
| **Act 2: Compliance & Skills Workbench** | Governed `.docx` SOP redlines (`CSOP-3510`), Equipment SOP lookups (`CSOP-3010`), `.docx` export, and dynamic Canvas sizing over SEP-1865 MCP (`21` MCP tools) | [Open GE App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) | [COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) |
| **GE Skills Catalog** | Four packaged `SKILL.md` playbooks plus live `skill://cymbal/*` hot-patching over MCP with zero redeploy | [skills/](skills) | [SKILLS_DEMO_GUIDE.md](docs/SKILLS_DEMO_GUIDE.md) |
| **5-Tab Enterprise Showcase Portal** | Company brief KPIs, zoomable architecture diagrams, 57-item capability explorer (45 live + 12 planned), presenter prompts, and **Tab 5 Live Agent Flow** | [Open Portal (`/dashboard`)](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) | [LINKS.md](docs/LINKS.md) |

> **Access & Roadmap:** Live Cloud Run and Gemini Enterprise links require Google Cloud org IAP access, or you can run every UI and flow replay offline below. **Act 3 (Finance & AR Multi-Agent Suite, 12 tools)** is a Phase 2 blueprint documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [TODO.md](TODO.md).

---

## Visual Tour

| Act 1: A2UI Cards & Fleet Command Center | Act 2: Compliance Workbench & .docx Export |
| :---: | :---: |
| ![Act 1 A2UI Cards and Command Center](docs/images/act1-a2ui-showcase.png) | ![Act 2 Compliance Workbench Walkthrough](docs/images/compliance-workbench-walkthrough.gif) |
| **5-Tab Enterprise Showcase Portal** | **Live Agent Flow Visualizer (Replay & Trace)** |
| ![5-Tab Enterprise Showcase Portal](docs/images/showcase-portal-overview.png) | ![Live Agent Flow Visualizer Replay](docs/images/live-agent-flow.gif) |

<details>
<summary>More visuals: Dynamic 12-Hub MCP Canvas & Multi-Agent Tool Topology</summary>

| MCP Fleet Operations Canvas (540px) | Multi-Agent & Composable Tool Topology |
| :---: | :---: |
| ![MCP Fleet Operations Canvas](docs/images/mcp-fleet-canvas.png) | ![Multi-Agent and Composable Tool Topology](docs/images/cymbal-agent-tool-topology.png) |

</details>

---

## Quick Start (Zero Cloud Credentials Needed)

Run offline tests, inspect all 50 A2UI v0.9 card schemas, and preview the local Studio UI:

```bash
python3 scripts/preflight_local.py
python3 local_tester/studio.py --port 8010
```

Build and test the Act 2 SEP-1865 Compliance MCP App:

```bash
cd mcp_compliance_app && npm ci && npm run build && npm test
```

For prerequisites, `adk web`, persona evals, diagram regeneration, and the full repository tree, see [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md).

---

## Documentation Index

| Audience | Start Here | Deep Reference |
| :--- | :--- | :--- |
| **Demo Presenters** | [DEMO_SCRIPT.md](DEMO_SCRIPT.md) · [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) | [docs/SKILLS_DEMO_GUIDE.md](docs/SKILLS_DEMO_GUIDE.md) · [docs/LINKS.md](docs/LINKS.md) |
| **Architects** | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | [docs/A2UI_COMPATIBILITY.md](docs/A2UI_COMPATIBILITY.md) · [docs/A2UI_OVER_MCP.md](docs/A2UI_OVER_MCP.md) · [docs/adr/](docs/adr) |
| **Developers & CI** | [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) · [CONTRIBUTING.md](CONTRIBUTING.md) | [GEMINI.md](GEMINI.md) · [AGENTS.md](AGENTS.md) · [docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md](docs/DEVELOPMENT_AND_DEPLOYMENT_FLOW.md) |
| **Security & Roadmap** | [SECURITY.md](SECURITY.md) | [TODO.md](TODO.md) · [CHANGELOG.md](CHANGELOG.md) |
