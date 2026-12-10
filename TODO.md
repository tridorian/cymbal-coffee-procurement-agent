# TODO

Active engineering, governance, and demo roadmap for `tridorian/cymbal-coffee-procurement-agent`.
For completed milestones (including `actionlint`, `vars.*` WIF config, `--no-allow-unauthenticated` + IAP, and Demo 2 Compliance MCP App delivery), see [CHANGELOG.md](CHANGELOG.md).

## Repository Organization & Naming

- [ ] **Consider renaming repository from `tridorian/cymbal-coffee-procurement-agent` to `tridorian/cymbal-coffee` once both demos stabilize** (updating `pyproject.toml`, `README.md`, `SECURITY.md`, and `tests/unit/test_repo_hygiene.py` together).

## Demo 2: Compliance & Packaging Workbench (`mcp_compliance_app/`)

- [ ] **Persistent Backing Database (Cloud SQL / Firestore):** Replace the demo in-memory + `/tmp` JSON state file with Cloud SQL for PostgreSQL (`sop_documents`, `sop_clauses`, `compliance_change_log`) for multi-instance persistence beyond single-instance demo runs.
- [ ] **Mandatory Layer 2 OAuth Enforcement:** Flip `DEMO_ALLOW_NO_OAUTH` to `false` once the Gemini Enterprise Custom MCP Data Store is permanently bound to the `MCP App Test` Google OAuth 2.0 Web Client in `gemini-ent-playground`.
- [ ] **Vertex AI Search Citation Integration:** Connect live Vertex AI Search page-level citations alongside the structured Clause DB.

## Supply-Chain, SBOM & OSS Compliance

- [ ] **Generate and scan SBOMs (`syft` + `grype`)** for Python (`uv.lock`), Node (`mcp_compliance_app/package-lock.json`), and both production Docker images during CI/release builds.
- [ ] **Automate SPDX header verification** (`addlicense -check -l apache` or `reuse lint`) in `.github/workflows/pr-checks.yml`.
- [ ] **Enable Dependabot** for `uv`, `npm`, Docker base images, and GitHub Actions SHA updates.

## Demo 1: Procurement Agent (`app/`)

- [x] **Multi-Tenant Store Telemetry Scaling:** Expanded to **12 regional hubs across 4 regions** (`US West`, `Canada & Northeast`, `US Central`, `LATAM`) representing the 650+ shop network, with 6-month historical spend and 14-day consumption data.
- [x] **New Coffee-as-a-Service A2UI Cards (`app/`):**
  - **Store Onboarding & Equipment Provisioning Card (`store_onboarding`):** Track new franchise shop IoT bin kits, espresso machine setup (`CSOP-3120-5.2`), first roast shipment (`CSOP-3030-3.4`), and barista SOP QA (`CSOP-3010-4.4`).
  - **Supplier SLA & Margin Impact Card (`supplier_sla`):** Compare supplier lead times, unit-cost variance, and expedited reorder surcharges vs. scheduled replenishment.
  - **Preventive Maintenance & Uptime Card (`preventive_maintenance`):** Group chiller temp spikes, grinder RPM drops, and boiler pressure drift into technician dispatch cards with estimated lost-cup revenue and Equipment SOP links.
  - **Subscription Renewal & Churn Risk Card (`subscription_churn`):** Surface Coffee-as-a-Service shops with consumption drops or overdue invoices ahead of renewal.
  - **Executive Morning Brief Card (`exec_morning_brief`):** One-screen daily VP digest using the `MaterialMenu` quick-switch submenu across stockouts, 6-month spend vs. budget, cold chain, open POs, and Light/Dark theme toggle.

## Demo 2 Follow-Ups (`mcp_compliance_app/`)

- [ ] **Wire `@a2ui/web_core` `MessageProcessor` + `v1.0` Schema Validation:** Replace the temporary local RFC-6901 processor in `mcp_compliance_app/src/a2ui/processor.ts` with `@a2ui/web_core`'s validator/processor, and adopt `@a2ui/react` once it supports `zod ^4`.

## Act 3: Multi-Agent Finance & Operations (Rebuild from Code)

- [ ] **Rebuild the 6-Agent Finance & Operations Platform from Code:** Implement the Cymbal Coffee Finance & Operations team (`Accounts Receivable`, `Invoice Processing`, `Contract Compliance`, `Customer Success`, `Finance Reporting`, and `Executive Insights`) as an ADK / Agent Engine codebase with `AgentTool` orchestration, staging-table write guardrails, and native A2UI `v0.9` / `Canvas` executive cards.
- [ ] **Live Agent Flow Visualizer (Showcase Portal Tab 5):** Implement non-blocking `app/trace.py`, `GET /api/flow`, offline `?sim=1` fixtures, and zero-dependency SVG/HTML trace & replay visualizer per [docs/AGENT_FLOW_VISUALIZER_PLAN.md](docs/AGENT_FLOW_VISUALIZER_PLAN.md).
