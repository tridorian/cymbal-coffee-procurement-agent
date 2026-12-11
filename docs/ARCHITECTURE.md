# System Architecture & Capability Matrix

Deep-dive technical reference for **Cymbal Coffee Roasters** — a synthetic Coffee-as-a-Service enterprise supplying **650+ coffee shops across 4 regions and 12 regional hubs** (`US West`, `Canada & Northeast`, `US Central`, `LATAM`).

![Cymbal Coffee Roasters — Multi-Agent & Composable Tool Topology](images/cymbal-agent-tool-topology.png)

---

## Capability Inventory (45 Live + 12 Phase 2 Blueprint)

Every live tool, REST route, MCP action, and skill shares a single **1-Company Entity Spine** (`4 regions`, `12 regional hubs`, `7 strategic suppliers`, `6 franchise accounts`, `PO-CYMBAL-*`, and `CSOP`/`CGMP` SOP IDs):

| Layer | Runtime & Auth | UI Surface | Count | Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| **Act 1: Procurement & Ops (ADK)** | Cloud Run (`--no-iap` IAM-only A2A) | A2UI v0.9 + Canvas | **14** | Telemetry, Vega charts, anomaly scan, burn velocity, PO creation, manager alerts, morning brief, onboarding, supplier SLA, PM queue, churn risk, equipment SOPs |
| **Act 1: Operations REST API** | Cloud Run (proxied via IAP Portal) | JSON / Showcase Portal | **6** | `/api/operations/{brief,onboarding,suppliers,maintenance,churn,equipment-sops}` plus `/api/flow` trace endpoint |
| **Act 2: Compliance & Skills (MCP)** | Cloud Run (`--no-iap` StreamableHTTP `/mcp`) | SEP-1865 Cards & 4-Tab Workbench | **21** | Clause DB review queue, regulatory impact scan, `.docx` redlines & export, 12-hub lookup, equipment SOPs (`CSOP-3010`/`3549`/`CGMP-2135`), live `skill://cymbal/*` patching, A2UI v1.0 |
| **GE Skills Catalog** | Uploaded `skills/*/SKILL.md` | Gemini Enterprise Skills | **4** | `cymbal-compliance-redline-loop`, `cymbal-equipment-sop-triage`, `cymbal-expedite-margin-guard`, `cymbal-onboarding-qa-gate` |
| **Act 3: Finance & AR** *(Phase 2 Blueprint)* | Vertex AI Agent Engine + BigQuery | Call-and-Return `AgentTool` | **12** | `Executive Insights` orchestrator + 11 read-only BigQuery tools + `ar.approver`-guarded `issue_credit_memo -> stg_credit_memos` |

---

## Key Concepts & Glossary

- **A2UI `v0.9` vs. `v1.0` over MCP:** Act 1 serves A2UI `v0.9` Material cards and the `Canvas` side panel over A2A (what Gemini Enterprise's native A2A chat renderer expects). Act 2 serves focused SEP-1865 HTML/React cards plus A2UI `v1.0` surfaces inside the sandboxed MCP iframe. See [A2UI_COMPATIBILITY.md](A2UI_COMPATIBILITY.md) and [A2UI_OVER_MCP.md](A2UI_OVER_MCP.md).
- **Three "Skills" Surfaces in This Repo:**
  1. `skills/` — Uploadable Gemini Enterprise `SKILL.md` playbooks packaged via `scripts/package_gemini_skills.py`.
  2. `skill://cymbal/*` — Live MCP resources managed at runtime by `list_cymbal_skills`, `get_cymbal_skill`, and `update_cymbal_skill` (zero redeploy). See [SKILLS_DEMO_GUIDE.md](SKILLS_DEMO_GUIDE.md).
  3. `.agents/skills/` — Developer workflow skills used by coding agents working in this repository.
- **Auto-Wake Synthetic Simulation:** Rather than keeping background load generators running 24/7, Act 1 simulates coffee sales and bin consumption only while an interactive demo session is active, then spins down cleanly after **15 minutes idle**.
- **Two "Tab" UIs:**
  - **Showcase Portal (`app/static/dashboard.html`, 5 Tabs):** `1. Meet Cymbal Coffee`, `2. Infrastructure & Topology`, `3. Agent, Tool & Skill Explorer`, `4. Presenter Prompts & Controls`, `5. Live Agent Flow`.
  - **Compliance Workbench (`mcp_compliance_app/`, 4 Tabs + Fleet Ops):** `Review Queue`, `Document Editor`, `Rule Changes`, `Register`, plus `A2UI v1.0` and `Fleet Ops` (12 hubs, region filters).

---

## Further Reading

- **Architecture Decision Records:** [ADR-001 (A2UI)](adr/ADR-001-A2UI-Schema-Compatibility-and-Renderer-Design.md) · [ADR-002 (Health & Charts)](adr/ADR-002-Cloud-Run-Health-Probing-and-Custom-Catalog-Visualizations.md) · [ADR-003 (WIF CI/CD)](adr/ADR-003-Automated-CI-CD-Deployment-via-GitHub-Actions.md) · [ADR-004 (Compliance MCP App)](adr/ADR-004-Compliance-Workbench-MCP-App-Architecture.md)
- **Specs & Plans:** [A2UI_COMPATIBILITY.md](A2UI_COMPATIBILITY.md) · [A2UI_OVER_MCP.md](A2UI_OVER_MCP.md) · [AGENT_FLOW_VISUALIZER_PLAN.md](AGENT_FLOW_VISUALIZER_PLAN.md)
