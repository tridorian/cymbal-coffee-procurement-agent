# Cymbal Coffee — Intelligent Procurement & Inventory Automation
## Act 1: Live Gemini Enterprise Demo & Presentation Script

> **Two-Act Cymbal Coffee Roasters Story (Act 1 of 2):** Cymbal Coffee Roasters is a high-growth **"Coffee-as-a-Service"** provider supplying premium coffee, commercial equipment, and managed IoT inventory to **650+ independent and franchise coffee shops across North & South America**.
> - **Act 1 (This Guide — Procurement & IoT Automation):** Shows how the agent closes the **Sense -> Stream -> Reason -> Replenish -> Order -> Notify** loop across **12 monitored regional hubs in 4 regions** (`US West`, `Canada & Northeast`, `US Central`, `LATAM`) representing all **650+ shops**, with 6-month historical data, **auto-wake coffee-sales simulation (15-min idle spin-down)**, and a user-toggleable **Light / Dark Color Mode** without adding procurement headcount.
> - **Act 2 ([docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md) — Governed Compliance & Operations Workbench):** Shows how the same company breaks manual Word SOPs and spreadsheets into a governed Clause DB with human-in-the-loop redlines, `CSOP-3510` / compostable-pod impact scans, and audit-ready `.docx` exports.

---

## Quick Access Demo Links & Resources

| Resource | Link / Details |
| --- | --- |
| **Gemini Enterprise Agent UI** | [Launch Live Agent Chat (`12250896375263118891`)](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) |
| **Gemini Enterprise App Home** | [Open Gemini Enterprise App](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) |
| **Gemini Enterprise Console** | [GE Agents Console](https://console.cloud.google.com/gemini-enterprise/locations/global/engines/cymbal-coffee-ge_1795523894616/agentic/agents?project=gemini-ent-playground) |
| **Cloud Run Demo Launcher (Browser Portal)** | [https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) *(Direct IAP SSO; proxies `/api/*` to the A2A backend via OIDC)* |
| **Cloud Run A2A Backend Service** | `cymbal-coffee-procurement-agent` (`--no-allow-unauthenticated --no-iap`; IAM-only backend registered in Gemini Enterprise `12250896375263118891`) |
| **GCP Project ID** | `gemini-ent-playground` (`536372737225`) |
| **Local UI Preview & Persona Evals** | `python3 local_tester/studio.py --port 8010` · `python3 tests/eval/run_persona_eval.py` |

---

## The Growth Tension & Cast

- **Business Challenge:** Every new shop Cymbal onboards adds milk, bean, equipment, and supplier complexity. Manual inventory checks cause either **morning rush stockouts** or **cash tied up in over-ordering** — the classic "pilot trap" when teams can't scale headcount linearly.
- **Cast in Live Chat:**
  - **Sarah Jenkins** — Store Manager, **Downtown Flagship (#101)** (needs 1-glance mobile answers and 1-tap replenishment during rush).
  - **Regional Ops VP** — Oversees **12 regional hubs across 4 regions** (`US West` `#101–#105`, `Canada & Northeast` Toronto `#201` / Montreal `#202` / NYC SoHo `#203`, `US Central` Chicago `#301` / Austin `#302`, `LATAM` Mexico City `#401` / Bogota `#402`), 6-month historical spend trends, supplier SLAs, store rollouts, and churn risk.

---

## Presentation Agenda (12 Minutes)

1. **Intro & Growth Framing (2 min):** Cymbal's Coffee-as-a-Service model (650+ shops) -> zooming into the 5 Bay Area flagships.
2. **Backend Wake-Up & Crisis Trigger (1 min):** Seed a live rush-hour depletion event via the Cloud Run launcher.
3. **Live Gemini Enterprise Walkthrough — 6-Step Loop + Executive Canvas (7 min):**
   - **Sense & Stream:** Focused inline **Fleet Inventory** A2UI card (`Alerts`, `Beans`, `Milk`, `Stores`).
   - **Reason & Forecast:** Live consumption velocity (`kg/h`), runway hours, and `VegaChart` stockout curve.
   - **Replenish, Order & Notify:** Interactive reorder -> persisted `PO-CYMBAL-*` -> manager alert.
   - **Executive Zoom-Out:** Persistent **Live Fleet Command Center** (`Canvas` side panel) next to chat.
   - **Bridge to Act 2:** Hand off a `CSOP-3510` packaging compliance check to the Compliance Workbench MCP App.
4. **Quantified Business Outcomes (2 min):** Zero rush-hour stockouts, lower carrying cost, automated procurement without extra headcount.

---

## Step-by-Step Live Demo Walkthrough

### Phase 1: Cloud Run Demo Launcher & Crisis Trigger (1 Minute)

1. Open [https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) and sign in via `@tridorian.com` IAP SSO.
2. Click **Wake Up Demo (60m)** to start the synthetic IoT simulator (auto-idles after 60m so Cloud Run scales back to 0).
3. Click **Trigger Critical Bean Stock (12% SF)** so live telemetry drops below the 15% critical threshold.

---

### Phase 2: Live Gemini Enterprise Chat Demo (7 Minutes)

Open **[Gemini Enterprise Live Chat (`12250896375263118891`)](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891)** and run Beats 1–5:

#### Beat 1 — Sense & Stream (Inline A2UI Card)
- **Prompt:**
  ```text
  Check current bean and milk inventory telemetry across all stores and alert me if any levels are critical.
  ```
- **What Happens:** Calls `get_bin_telemetry("all")` and renders an inline **Fleet Inventory** A2UI `v0.9` card (`Alerts (N)`, `Beans`, `Milk`, `Stores` tabs, circular gauges, item-specific one-tap reorder, and a `⋮` quick-switch submenu). All numbers match live SQLite telemetry; prose and card never disagree.
- **Talking Point:** *"No human has to watch a shelf. Sensors stream bin levels straight into Gemini Enterprise where Sarah sees only what needs action."*

#### Beat 2 — Reason & Forecast (Consumption Velocity + VegaChart)
- **Prompt:**
  ```text
  Analyze consumption velocity for Dark Roast Beans at Downtown Flagship and predict our stockout window.
  ```
- **What Happens:** Renders the **Consumption & Runway** card with live `kg/h` burn rate, hours until the 15% critical threshold, and a `VegaChart` depletion curve.

#### Beat 3 — Replenish, Order & Notify (Interactive Form -> Persisted PO)
- **Prompt (or click Reorder on the card):**
  ```text
  Reorder 40 kg Dark Roast Beans rush for Downtown Flagship
  ```
- **What Happens:** Opens/confirms the expedited Purchase Order (`PO-CYMBAL-xxxx`, idempotent so accidental double-clicks never duplicate orders), provides delivery tracking, and confirms store-manager notification before customers notice a shortage.
- **Optional Business Card Beats (All Connected to Live SQLite + Equipment SOPs):**
  - `"Show executive morning brief"` (`exec_morning_brief` — 4-region rollup + 6-month historical trend + `⋮` submenu)
  - `"Show store onboarding pipeline"` (`store_onboarding` — Toronto Harbourfront `#204`, Sao Paulo `#403`, Seattle `#106` with `CSOP-3120-5.2` & `CSOP-3030-3.4` QA gates)
  - `"Show supplier SLA and margin impact"` (`supplier_sla` — SLA % vs 95% target + expedite surcharge table)
  - `"Show preventive maintenance queue"` (`preventive_maintenance` — chiller/grinder/boiler drift, lost-cup revenue/day, 1-click tech dispatch + `CSOP-3010-4.3` / `CSOP-3549-4.3` / `CGMP-2135-6.1`)
  - `"Show subscription renewal and churn risk"` (`subscription_churn` — 14-day consumption drop + overdue AR + 1-click CSM outreach)
  - `"Switch to light mode"` / `"Switch to dark mode"` (or toggle in the `⋮` menu; **auto-wake coffee-sales sim** spins down automatically after 15 min idle, with Pause/Resume in `⋮`)

#### Beat 4 — Executive Zoom-Out (`Canvas` Side Panel — Live Fleet Command Center)
- **Prompt:**
  ```text
  Open the full fleet command center
  ```
- **What Happens:** Opens the persistent **Live Fleet Command Center** in Gemini Enterprise's right-hand **`Canvas` side panel** (built with native Material 3 + `VegaChart` so it inherits dark/light mode automatically):
  - **KPI Strip:** Critical, Low, Healthy bins (`108` total across `12` hubs), and Fleet MTD Spend.
  - **4 Tabs:** **Overview** (top 6 lowest-hub gauges with `%` + GE-safe horizontal `VegaChart` + lowest-bin table), **Cold Chain** (`5.0 C` limit bars + equipment anomalies), **Spend** (4-region MTD vs. Budget chart + regional table), and **PO Log** (including the PO you just placed in Beat 3!).
- **Talking Point:** *"Single-task questions stay inline in chat; when the Regional VP wants to zoom out across all 4 regions and 12 hubs (in Light or Dark mode) while keeping the conversation going, the Live Fleet Command Center docks right beside chat."*

#### Beat 5 — Bridge to Act 2 & Skills Over MCP (Equipment SOPs + Governance)
- **Prompt:**
  ```text
  Check CSOP-3010-4.3 grinder safety and CSOP-3510 compostable pod compliance before we expand.
  ```
- **What Happens:** Renders the **Compliance Hand-Off** A2UI card linking directly to **Act 2: Compliance & Operations Workbench (`docs/COMPLIANCE_DEMO_SCRIPT.md`)** and the **Live Skills Demo (`docs/SKILLS_DEMO_GUIDE.md`)**, where 21 composable MCP tools handle Equipment SOP checks, live Skill patching, and `.docx` audit trails.

---

## Quantified Business Outcomes

1. **Zero Rush-Hour Stockouts:** Continuous IoT telemetry and velocity forecasting reorder beans and oat milk *before* depletion.
2. **Lower Inventory Carrying Costs:** Dynamic burn-rate replenishment avoids tying up working capital in excess stock.
3. **Scales Without Adding Procurement Headcount:** Store managers and ops leaders approve POs directly inside Gemini Enterprise without context-switching.

---

## Zero-CLI Portal & Workflow Builder Auth Architecture (`401` Prevention)

Demo 1 runs two Cloud Run services built from the same container image via `.github/workflows/deploy.yml` so both browser presenters (zero CLI) and Gemini Enterprise Chat / Workflow Builder authenticate cleanly without `401 Unauthorized` conflicts:

1. **Browser Demo Launcher (`cymbal-coffee-procurement-dashboard`):** Keeps Cloud Run **Direct IAP** enabled for `@tridorian.com` browser SSO. Its `/api/*` requests proxy with a Google OIDC ID token to `BACKEND_AGENT_URL` (`cymbal-coffee-procurement-agent`) so telemetry alerts and generated POs stay in sync.
2. **A2A Backend (`cymbal-coffee-procurement-agent`):** Deploys IAM-only (`--no-allow-unauthenticated --no-iap`) and grants `roles/run.invoker` to `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` (for Gemini Enterprise Chat & Workflow Builder) and the dashboard runtime service account.
3. **If Workflow Builder ever reports `401 Unauthorized`:** Confirm Gemini Enterprise Agent `12250896375263118891` points to the `cymbal-coffee-procurement-agent` `/a2a/app` endpoint (not the IAP-fronted dashboard URL) and re-run `.github/workflows/deploy.yml` to refresh `roles/run.invoker` bindings.
