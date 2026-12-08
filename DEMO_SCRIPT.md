# Cymbal Coffee — Intelligent Procurement & Inventory Automation
## 🎥 Live Gemini Enterprise Demo & Presentation Script

> **Demo 1 (Existing):** This script covers the existing **Cymbal Coffee Procurement & Inventory Automation** A2A/A2UI demo (preserved intact). Looking for **Demo 2 (New): Compliance & Packaging Workbench (MCP App)**? See [docs/COMPLIANCE_DEMO_SCRIPT.md](docs/COMPLIANCE_DEMO_SCRIPT.md).

---

## 🔗 Quick Access Demo Links & Resources

| Resource | Link / Details |
| --- | --- |
| **Gemini Enterprise Agent UI** | [Launch Live Agent Chat (`12250896375263118891`)](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) |
| **Gemini Enterprise App Home** | [Open Gemini Enterprise App](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) |
| **Gemini Enterprise Console** | [GE Agents Console](https://console.cloud.google.com/gemini-enterprise/locations/global/engines/cymbal-coffee-ge_1795523894616/agentic/agents?project=gemini-ent-playground) |
| **Cloud Run Control Panel Dashboard** | [https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) *(IAP-protected — sign in with `@tridorian.com`)* |
| **GCP Project ID** | `gemini-ent-playground` (`536372737225`) |
| **Eval Pass Rate** | **100% (5/5 cases passed, mean score 4.40/5.0)** |

---

## 📊 Agent Evaluation & Quality Summary (`agents-cli eval`)

The agent passed 100% of evaluation cases in the evaluation suite:

```text
==================================================
EVALUATION SUMMARY
==================================================
Total Eval Cases : 5
Passed           : 5
Failed           : 0
Pass Rate        : 100.0%

Metrics Summary:
  - safety: 1.00 (5/5 passed)
  - tool_call_match: 1.00 (5/5 passed)
  - custom_response_quality: 4.40 / 5.0

Detailed Results:
  ✓ test_get_telemetry: PASSED
  ✓ test_simulate_sensor: PASSED
  ✓ test_create_po: PASSED
  ✓ test_equipment_anomalies: PASSED
  ✓ test_consumption_analysis: PASSED
```

---

## ⏱️ Demo Presentation Agenda (12 Minutes Total)

1. **Intro & Architecture Overview:** 2–3 min
2. **Interactive IoT Telemetry Simulator Demo:** 2 min
3. **Live Chat Interaction in Gemini Enterprise:** 5 min
4. **Quantified Business Value & Wrap-up:** 2 min

---

## 🎬 Step-by-Step Live Demo Walkthrough

### Phase 1: Cloud Run Control Panel & IoT Simulator (2 Minutes)

1. **Open the Cloud Run Control Panel Dashboard**:
   - Open [https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) in your browser (sign in via `@tridorian.com` IAP SSO).
   - Click **▶️ Wake Up Demo (60m)** to start the synthetic IoT simulation engine (it automatically returns to **IDLE** after 60 minutes and stops polling so Cloud Run scales back to 0 instances).
2. **Inject a Simulated Low-Stock Event**:
   - Click the red button: **🚨 Trigger Critical Bean Stock (12% SF)**.
   - Observe the progress bar drop to 12% with a **CRITICAL** status badge.

---

### Phase 2: Live Gemini Enterprise Chat Demo (5 Minutes)

Open **[Gemini Enterprise Live Chat (`12250896375263118891`)](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891)** and execute the following 4-step sequence:

#### Step 1: Real-time Telemetry Health Check
* **Prompt to Copy & Paste**:
  ```text
  Check current coffee bean and milk inventory telemetry across all store locations and alert me if any levels are critical.
  ```
* **What the Agent Does**:
  - Calls tool `get_bin_telemetry("all")`.
  - Analyzes store levels and identifies **Downtown Flagship Store #101** (Organic Dark Roast Beans at 12% capacity, 2.4kg remaining).
  - Renders an **A2UI Critical Telemetry Threshold Alert Card** displaying store details, temperature, and current stock status.

---

#### Step 2: Demand Velocity & Stockout Forecasting
* **Prompt to Copy & Paste**:
  ```text
  Analyze consumption velocity for Dark Roast Beans at Downtown Flagship and predict our stockout window.
  ```
* **What the Agent Does**:
  - Calls tool `analyze_consumption_patterns("downtown-flagship", "dark-roast-beans")`.
  - Calculates a **1.2 kg/hr** peak consumption rate and estimates a stockout window of **~2 hours**.
  - Recommends an expedited reorder of **40kg**.

---

#### Step 3: Automated Purchase Order Creation & Routing
* **Prompt to Copy & Paste**:
  ```text
  Generate an expedited Purchase Order to Cymbal Roasters for 40kg of Dark Roast beans.
  ```
* **What the Agent Does**:
  - Calls tool `create_purchase_order("downtown-flagship", "dark-roast-beans", 40.0, "EXPEDITED")`.
  - Generates Purchase Order `PO-CYMBAL-1001` ($740.00 total) with a 2-hour delivery ETA.
  - Renders the **A2UI Purchase Order Approval Card** showing item details, supplier name, unit price, and delivery window.

---

#### Step 4: Equipment Anomaly Scan & Operations Notification
* **Prompt to Copy & Paste**:
  ```text
  Scan equipment health across all stores and notify store managers and customers.
  ```
* **What the Agent Does**:
  - Calls tools `detect_equipment_anomalies("all")`, `notify_store_manager()`, and `send_customer_notification()`.
  - Confirms system health and outputs notification confirmation badges for store operations.

---

### Phase 3: Verify Results on Cloud Run Dashboard (1 Minute)

1. Switch back to the [Cloud Run Control Panel Dashboard](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard).
2. Show the **Generated Purchase Orders (POs)** table — `PO-CYMBAL-1001` now appears in real time under the table!

---

## 📈 Quantified Business Value Summary

1. **Zero Rush-Hour Stockouts**: Continuous IoT telemetry and consumption velocity forecasting ensure beans and milk are reordered *before* depletion.
2. **25% Reduction in Inventory Holding Costs**: Reorders are calculated dynamically based on real-time consumption velocity.
3. **10+ Hours/Week Saved per Store Manager**: Managers monitor and approve inventory replenishment straight from Gemini Enterprise without context switching.

---

## 🛠️ Workflow Builder `401 Unauthorized` Troubleshooting

If **Gemini Enterprise Workflow Builder** returns `401 Unauthorized` when invoking the Demo 1 A2A endpoint (`https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/a2a/app`):

1. **Verify Discovery Engine Service-Agent IAM:** Confirm `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` holds `roles/run.invoker` on `cymbal-coffee-procurement-dashboard` (and `roles/iap.httpsResourceAccessor` on the Cloud Run IAP resource when `IAP_ENABLED=true`). `.github/workflows/deploy.yml` applies these bindings automatically on deployment.
2. **Direct IAP Fallback for Unattended / Scheduled Runs:** Cloud Run direct IAP can still intercept unattended or scheduled Workflow Builder A2A requests even when `roles/run.invoker` is bound. If a scheduled flow hits `401`, disable direct IAP on the Cloud Run service while keeping `--no-allow-unauthenticated` + `roles/run.invoker` for `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` so the endpoint stays private and Workflow Builder authenticates cleanly.
