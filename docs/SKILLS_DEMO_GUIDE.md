# Cymbal Coffee — Gemini Enterprise Skills & Skills Over MCP Demo Guide

This guide shows how **Cymbal Coffee Roasters** improves agent accuracy in seconds without redeploying code or fine-tuning a model — using both **native Gemini Enterprise Skills** (`skills/*/SKILL.md`) and **live Skills over MCP** (`mcp_compliance_app/`).

---

## 1. Uploadable Gemini Enterprise Skills (`skills/*/SKILL.md`)

Upload any folder under `skills/` directly into Gemini Enterprise **Skills** (`Assistant -> Skills -> Upload Skill`):

| Skill Folder | Purpose | Key Tools / SOPs |
| --- | --- | --- |
| `skills/cymbal-equipment-sop-triage/SKILL.md` | Triage chiller, grinder, boiler & RO filtration drift + lost-cup revenue before tech dispatch | `get_preventive_maintenance_queue`, `lookup_equipment_sop_mapping`, `CSOP-3010-4.3`, `CSOP-3549-4.3`, `CGMP-2135-6.1` |
| `skills/cymbal-expedite-margin-guard/SKILL.md` | Check supplier on-time SLA % & regional MTD budget before approving rush POs | `get_supplier_sla_metrics`, `get_executive_morning_brief` |
| `skills/cymbal-onboarding-qa-gate/SKILL.md` | Enforce 4-stage franchise store go-live readiness & equipment SOP gates | `get_store_onboarding_pipeline`, `CSOP-3120-5.2`, `CSOP-3030-3.4`, `CSOP-3010-4.4` |
| `skills/cymbal-compliance-redline-loop/SKILL.md` | Human-in-the-loop CSOP redline triage, rewrite proposal & explicit sign-off | `list_review_queue`, `propose_clause_edit`, `commit_clause_revision` |

---

## 2. Live "Miss -> Patch Skill -> Re-Run" Loop (Skills Over MCP)

The **Compliance & Operations Workbench MCP Server** exposes 3 live MCP tools + `skill://cymbal/<skill-id>` resources so any agent or Workflow Builder step reads the latest rules dynamically:

- `list_cymbal_skills` — list active skills, current version (`v1.0.0` -> `v1.1.0`), and patch count
- `get_cymbal_skill` — fetch the live markdown rules for a skill
- `update_cymbal_skill` — patch a rule in-session with a documented reason, bumping its version immediately

### Demo Beat A: CFIA Bilingual Check Missing for Canada & NE Hubs

1. **Before (Miss):** Ask the assistant to run an allergen & grinder lockout compliance check for `Montreal Old Port (#202)` or `Toronto King West (#201)`. Notice `v1.0.0` of `cymbal-equipment-sop-triage` cites US FDA/OSHA lockout steps (`CSOP-3010-4.3`) but **misses CFIA bilingual French/English lockout signage and allergen verification**.
2. **Patch Live (Audited):** Call `update_cymbal_skill` (logs reviewer reason & semantic version bump for auditability):
   - `skill_id`: `"cymbal-equipment-sop-triage"`
   - `added_rule`: `"For Canada & Northeast hubs (Toronto #201, Montreal #202), verify CFIA bilingual French/English lockout signage and allergen label verification under CSOP-3510."`
   - `reason`: `"Added missing CFIA bilingual verification rule caught during Canada & NE rollout review."`
3. **Re-Run (Fixed):** Re-run `get_cymbal_skill` + `lookup_equipment_sop` (`"grinder"`). Version is now `v1.1.0` and the response includes both `CSOP-3010-4.3` lockout and the CFIA bilingual verification step — zero redeploy required.

### Demo Beat B: Califia Farms Expedite Margin Miss

1. **Before (Miss):** Ask for an expedited oat/almond milk rush order when Califia Farms is at `85.9%` SLA and `$1,690/mo` expedite fees.
2. **Patch Live:** Call `update_cymbal_skill`:
   - `skill_id`: `"cymbal-expedite-margin-guard"`
   - `added_rule`: `"Cap rush quantity to a 24h bridge order whenever vendor SLA < 88% and monthly expedite > $1,500."`
   - `reason`: `"Agent approved full rush PO instead of a split bridge order."`
3. **Re-Run (Fixed):** Next turn immediately proposes a 24h bridge order and flags finance variance.
