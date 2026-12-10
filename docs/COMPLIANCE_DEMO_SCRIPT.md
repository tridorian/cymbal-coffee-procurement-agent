# Cymbal Coffee Roasters — Compliance & Packaging Workbench
## Act 2: Governed Back-Office Operations & Compliance (15-Minute Walkthrough)

> **Two-Act Cymbal Coffee Roasters Story (Act 2 of 2):** In **Act 1** ([DEMO_SCRIPT.md](../DEMO_SCRIPT.md)), **Cymbal Coffee Roasters** ("Coffee-as-a-Service", **650+ coffee shops across North & South America**) automated front-of-house IoT procurement and live fleet telemetry.
> **Act 2 (This Guide)** tackles the **back-office scaling bottleneck**: as Cymbal launches retail club-store multipacks (`ClubMart`) and adapts to EU compostable pod rules across oat milk and pod lines, manual Word SOPs and 40-tab spreadsheets create compliance risk.
> **Core Thesis — *Who gets the answers vs. Who has to sign it off*:** AI accelerates triage and cross-document impact scans, while human reviewers (**Elena Morales**, Compliance Lead, and **Marcus Chen**, Quality SME) explicitly inspect redlines, approve changes, and own an immutable audit trail before exporting clean `.docx` files.

---

## 1. Quick Reference & Environment

| Resource | Value / Link |
|---|---|
| **GCP Project** | `gemini-ent-playground` (`536372737225`), region `us-central1` |
| **Gemini Enterprise Engine** | `cymbal-coffee-ge_1795523894616` |
| **Gemini Enterprise App Home** | [Open Cymbal Coffee App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) |
| **Gemini Enterprise Console** | [Manage Data Stores & Agents](https://console.cloud.google.com/gemini-enterprise/locations/global/engines/cymbal-coffee-ge_1795523894616/agentic/agents?project=gemini-ent-playground) |
| **Cloud Run Service** | `cymbal-compliance-mcp` (`--no-allow-unauthenticated --no-cpu-throttling --min-instances=1`) |
| **MCP Endpoint** | `https://<cymbal-compliance-mcp-url>.run.app/mcp` |
| **Synthetic Demo Personas** | **Elena Morales** (Compliance Lead) · **Marcus Chen** (Quality SME) |
| **Target Regulated Repository** | **Enterprise Document Vault** (manual upload of recompiled `.docx` exports) |

---

## 2. Pre-Demo Setup: Gemini Enterprise Registration (Admin Only)

Before the live session, verify Org Policies and register the Cloud Run MCP service once in Gemini Enterprise.

### Step A: Verify Org Policies & Cloud Run IAM

```bash
./mcp_compliance_app/scripts/check_org_policies.sh gemini-ent-playground
```

Confirm:
- `constraints/discoveryengine.managed.disableCustomMcpServerConnector` is not enforced.
- `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` holds `roles/run.invoker` on `cymbal-compliance-mcp`.

### Step B: Register Custom MCP Server Data Store

Open **Gemini Enterprise Console -> Apps -> `cymbal-coffee-ge_1795523894616` -> Connected data stores -> New data store -> Custom MCP Server**:

| Field | Setting |
|---|---|
| **Data Store Name** | `Cymbal Compliance & Packaging Workbench` |
| **MCP Server URL** | `https://<cymbal-compliance-mcp-url>.run.app/mcp` |
| **Authentication — Option A (Recommended: OAuth 2.0 PKCE)** | Select **OAuth 2.0** using the **`MCP App Test`** Google OAuth 2.0 Web Client in `gemini-ent-playground`:<br>• Authorization URL: `https://accounts.google.com/o/oauth2/v2/auth`<br>• Token URL: `https://oauth2.googleapis.com/token`<br>• Redirect URI (on OAuth Client): `https://vertexaisearch.cloud.google.com/oauth-redirect`<br>• Scopes: `openid email profile`<br>• **Enable PKCE Support:** Checked<br>• **Use HTTP Basic Auth:** Unchecked |
| **Authentication — Option B (Fast Demo Fallback: Layer 1 IAM Only)** | Select **No authentication** (Cloud Run Layer 1 IAM `--no-allow-unauthenticated` + `X-Serverless-Authorization` still protects every call; the workbench persona switcher attributes actions to **Elena Morales** or **Marcus Chen**). |

After creating the Data Store:
1. Open the Data Store -> **Actions** -> click **Reload custom actions**.
2. Select all 21 tools and click **Enable actions** (including `lookup_equipment_sop`, `get_fleet_operations_brief`, `check_onboarding_equipment_compliance`, and `list_cymbal_skills` / `get_cymbal_skill` / `update_cymbal_skill`).
3. Attach the Data Store under **Connected data stores** on `cymbal-coffee-ge_1795523894616`.
4. *(Optional)* Upload `skills/*/SKILL.md` into Gemini Enterprise **Skills** — see [SKILLS_DEMO_GUIDE.md](SKILLS_DEMO_GUIDE.md) for the live **Miss -> Patch Skill -> Re-run** walkthrough.

> **Focused Task Cards vs. Full Workbench:** Specific task tools (`open_sop_document`, `propose_clause_edit`, `list_review_queue`, `analyze_regulatory_impact`, `search_requirements_register`, `export_recompiled_docx`, and the 4 operations tools) open as compact single-task cards sized for inline chat reading, with a one-click **Open Full Workbench** button when broader context is needed.

### Step C: Configure Agent Designer (Dedicated Agent)

In **Gemini Enterprise Console -> Agents -> Create Agent**:

- **Display Name:** `Cymbal Compliance & Packaging Workbench`
- **Description:** `Helps Cymbal Coffee Roasters compliance and quality reviewers triage SOP flags, tighten ambiguous requirements inside a live Word preview, check partner document impacts, assess incoming rule changes, and export updated Word documents with a full audit trail.`
- **Connected Data Store:** `Cymbal Compliance & Packaging Workbench`
- **Instructions (Copy & Paste):**

```text
You are the Compliance & Packaging Workbench assistant for Cymbal Coffee Roasters.

Tone & Communication Rules:
- Always speak in clear, plain compliance and quality-engineering English (SOPs, clauses, markets, test methods, partner documents, revision history, audit trail).
- Never use software infrastructure or protocol jargon when speaking to reviewers.
- When the interactive workbench opens in the side panel, keep your chat response to 2–4 concise sentences summarizing what is open and the reviewer's next step.

Workflow Guidance:
1. When asked to review open issues or start working through flags, open the prioritized Review Queue so the reviewer sees ambiguity, editorial, missing-source, and cross-document conflict items immediately.
2. When asked to inspect or revise an SOP (CSOP-3510, CSOP-3030, CSOP-3010, CSOP-3120, CGMP-2135, CSOP-3549, or CSOP-0000), open the live Word document preview, stage a proposed redline first, and explicitly list any linked partner SOPs that will also be impacted.
3. Never finalize a clause change silently—let the reviewer inspect the redline and linked partner clauses, then approve & save to record the revision in the immutable audit trail.
4. When evaluating incoming regulatory, retailer, or internal policy changes, map every impacted SOP and offer to stage redlines directly in the affected documents.
5. When asked to export an updated SOP for upload to the Enterprise Document Vault, compile and return the revision-bumped Microsoft Word (.docx) file and summarize the audit trail.
```

- **Recommended Starter Prompt Chips:**
  1. `Show me my compliance review queue so I can start working through open SOP flags.`
  2. `Open CSOP-3510 and help me tighten the ambiguous labeling wording while checking linked partner documents.`
  3. `Assess the impact of the incoming EU packaging and compostable pod regulation across all our SOPs.`
  4. `Export the updated Word document for CSOP-3510 and show me the revision audit trail for vault upload.`

---

## 3. Live 15-Minute Presentation Agenda

| Segment | Duration | Focus |
|---|---|---|
| **Intro & Framing** | 2 min | Breaking static Word SOPs into a governed single source of truth — and putting clean Word documents back together |
| **Prompt 1: On-Rails Review Queue** | 3 min | Answering "What does sitting down to start working on these actually look like?" |
| **Prompt 2: Live `.docx` Redline & Partner Impacts** | 4 min | Fixing ambiguous wording + editorial clarity in a live Word view while catching linked partner SOPs |
| **Prompt 3: Multi-Channel Rule Change Scan** | 3 min | Handling external regulations, retailer updates, and net-new internal policies in one place |
| **Prompt 4: Recompiled `.docx` Export & Audit Trail** | 3 min | Downloading a ready-to-upload Word SOP straight from the updated register with full sign-off history |

> **Presenter Rule (Zero Jargon):** Throughout the 15-minute live walkthrough, stay 100% focused on **how Elena Morales (Compliance Lead) and Marcus Chen (Quality SME) review, edit, approve, and publish Cymbal Coffee SOPs**. Avoid mentioning infrastructure, protocols, or backend wiring unless the audience asks a technical architecture question at the end.

---

## 4. Step-by-Step Live Demo Walkthrough

Open **[Cymbal Coffee App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US)** and select the **Cymbal Compliance & Packaging Workbench** agent (or the Default Assistant with the workbench connected).

### Prompt 1 — Start "On Rails" with the SME Review Queue (3 Minutes)

**Copy & Paste Prompt:**
```text
I am starting my morning compliance review. Show me the prioritized queue of open SOP flags across Cymbal Coffee packaging and safety standards so I can see what needs attention first.
```

**What Happens on Screen:**
- The **Compliance & Packaging Workbench** opens cleanly in the side panel with **zero confirmation popups**.
- The **Review Queue** displays summary counters (Active SOPs, Structured Clauses, Open Flags, Approved Revisions) and filter pills (**Ambiguity**, **Editorial**, **Missing Source**, **Cross-Doc Conflict**).

**Talking Points (Plain English):**
- *"Instead of opening seven Word documents and a 40-tab spreadsheet to figure out where to start, Elena opens one prioritized work queue."*
- *"Every vague requirement, editorial cleanup, missing source citation, and cross-document mismatch is surfaced right up front—ordered by impact."*
- Click the **Expand / Fullscreen** button in the top bar briefly to show how reviewers can switch seamlessly between side-by-side chat and full-screen document editing.

![Review Queue](images/compliance-review-queue.png)

---

### Prompt 2 — Live `.docx` Preview, Inline Redline & Partner Document Impacts (4 Minutes)

**Copy & Paste Prompt:**
```text
Open CSOP-3510 (Package Labeling & Copy) on the ambiguous font-size and allergen callout clauses. Stage a clearer, measurable redline rewrite and show me which partner SOPs are affected.
```

**What Happens on Screen:**
- The workbench switches to the **Document Editor**, rendering **CSOP-3510** in a clean corporate Word page layout (header block, Scope, italicized Master Definitions, numbered Requirements, and spec tables).
- Flagged paragraphs show highlighted side borders and inline Word-style tracked redlines (**red strikethrough** -> **green insertion**).
- The **Partner Documents Impacted** panel lists every linked SOP (such as `CSOP-3549` and `CSOP-0000`) referencing the same requirement.

**Interactive Live Action (In the Workbench Panel):**
1. Show that **Marcus Chen** or **Elena Morales** can polish wording directly inside the clause editor—fixing both measurable compliance rules and editorial clarity in a single pass, without touching a database.
2. Check **"Update linked partner clauses together"** in the Partner Documents Impacted card.
3. Click **Approve & Save**.
4. Point out how the redline resolves immediately in the live document preview, linked partner clauses update in sync, and the top KPI strip increments **Approved Revisions**.

**Talking Points (Plain English):**
- *"Reviewers never have to touch a database or copy-paste between Word files. They work in the familiar document layout they already trust."*
- *"When a rule changes in Packaging Labeling, the workbench immediately flags every linked partner SOP so nothing drifts out of sync."*
- *"Notice that nothing is finalized silently—a human SME explicitly reviews the redline, enters a rationale, and clicks Approve & Save."*

![Document Editor and Staged Redline](images/compliance-clause-redline.png)

---

### Prompt 3 — Multi-Channel Regulatory, Retailer & Internal Policy Impact Scan (3 Minutes)

**Copy & Paste Prompt:**
```text
We just received the incoming EU Packaging and Compostable Pod update (REG-EU-PPWR-2026). Scan our SOP library to show every impacted document and stage proposed redlines for review.
```

**What Happens on Screen:**
- The workbench opens the **Rule Changes** tab showing three distinct incoming change channels:
  1. **External Regulation:** `REG-EU-PPWR-2026` (EU Packaging & Compostable Pods)
  2. **Retailer Protocol:** `RET-CLUBMART-42` (ClubMart Retailer RTD Multipack & Pull-Tab Protocol)
  3. **Net-New Internal Policy:** `INT-CYMBAL-STEAM-01` (Cymbal Barista Steam-Guard Policy)
- Displays a cross-SOP impact matrix with side-by-side redline previews for every affected document.

**Interactive Live Action:**
- Click **Open & Stage in Document** on one impacted SOP to show the proposed regulatory wording staged immediately inside the live `.docx` view.
- Briefly highlight the **ClubMart Retailer Protocol** and **Internal Steam-Guard Policy** cards to show that external laws, retailer specs, and brand-new internal policies all flow through the exact same review process.

**Talking Points (Plain English):**
- *"Whether a change comes from a European regulator, a major retail buyer, or an internal quality decision, the team drops it into one workflow and immediately sees every document and clause affected."*

![Incoming Rule Changes Impact Scan](images/compliance-rule-changes.png)

---

### Prompt 4 — Recompiled `.docx` Export & Immutable Audit Trail (3 Minutes)

**Copy & Paste Prompt:**
```text
Recompile and export the updated Microsoft Word document for CSOP-3510 from our approved register, and summarize the audit trail so I can upload the new revision to our Enterprise Document Vault.
```

**What Happens on Screen:**
- Click **Download Updated .docx** to generate a real, revision-bumped Microsoft Word `.docx` file straight from the structured Requirements Register (complete with updated Cymbal header table, approved clause text, spec tables, and an auto-generated Revision History Appendix).
- Switch to the **Requirements Register -> Audit Trail** tab to show the immutable record (`who approved`, `timestamp`, `before -> after`, `rationale`, and `partner documents updated`).

**Talking Points (Plain English):**
- *"Break the documents down into structured, checkable rules—fix them once with full cross-document visibility—and put a clean, formatted Word document right back together."*
- *"Every approval is logged with who made the change, when, and why, so Elena can drop the final `.docx` straight into the Enterprise Document Vault with complete audit confidence."*

![Requirements Register](images/compliance-register.png)

---

---

## 5. Using in Gemini Enterprise Workflow Builder

The **Cymbal Compliance & Packaging Workbench** Custom MCP Server Data Store works cleanly in **Gemini Enterprise Workflow Builder** (both as dedicated MCP tool steps and as tools attached to a Dynamic Agent step):

- **Layer 1 Cloud Run Auth (Automatic):** `cymbal-compliance-mcp` deploys with `--no-allow-unauthenticated` (and **no** direct Cloud Run IAP) and grants `roles/run.invoker` to `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com`. Both Gemini Enterprise Chat and Workflow Builder authenticate seamlessly via `X-Serverless-Authorization`.
- **Layer 2 Auth for Scheduled / Unattended Workflows:**
  - **OAuth 2.0 with Refresh Tokens:** If using the `MCP App Test` Google OAuth 2.0 Web Client for scheduled or unattended runs, append `&access_type=offline&prompt=consent` to the Authorization URL (`https://accounts.google.com/o/oauth2/v2/auth?access_type=offline&prompt=consent`) so Google issues a refresh token for background workflow executions.
  - **Layer-1-Only Fallback:** Selecting **No authentication** at Layer 2 (with `DEMO_ALLOW_NO_OAUTH=true`) allows immediate unattended Workflow Builder runs while keeping full Layer 1 Cloud Run IAM protection active.
- **Recommended Workflow Builder Pattern:** Chain `analyze_regulatory_impact` (or `list_review_queue`) -> human approval gate -> `commit_clause_revision` -> `export_recompiled_docx` so automated compliance triage feeds straight into governed SME sign-off and vault-ready `.docx` generation.

### General Cymbal Coffee Operations & A2UI v1.0 MCP Tools (`15` total)

Alongside the 10 Compliance Workbench tools, the same MCP server exposes 4 general Cymbal Coffee Operations tools plus 1 dynamic A2UI v1.0 card renderer (`15` total, backed by `a2ui://cymbal/*` resources — see [docs/A2UI_OVER_MCP.md](A2UI_OVER_MCP.md)):
- `list_cymbal_stores` *(read-only)* — List retail locations, managers, and status.
- `get_store_inventory_status` *(read-only)* — Check live bean, oat milk, and compostable pod telemetry bins (`CRITICAL`, `WARNING`, `HEALTHY`).
- `lookup_supplier_catalog` *(read-only)* — Search approved suppliers, unit prices, lead times, and certifications.
- `submit_store_purchase_order` *(governed write)* — Submit a confirmed store replenishment order (`PO-CYMBAL-*`).
- `render_a2ui_surface` *(dynamic A2UI v1.0 over MCP)* — Render focused `fleet_alerts`, `compliance_brief`, or `quick_reorder` A2UI `v1.0` surfaces inside the `ui://` app (and switch into the **Fleet Ops** 5-store view to connect Act 2 back to Act 1).

**Try in Chat (Bridge Back to Act 1):**
```text
List all Cymbal Coffee stores, check which inventory bins are currently CRITICAL, and look up the approved oat milk supplier SKU.
```

---

## 6. Resetting Between Dry Runs

To restore the synthetic Cymbal Coffee SOP corpus to its initial unapproved state before the next presentation, click **Reset Demo Data** inside the workbench header (available in the interactive panel without affecting chat history).
