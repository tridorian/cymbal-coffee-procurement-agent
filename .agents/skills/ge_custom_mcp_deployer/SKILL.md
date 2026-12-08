---
name: ge-custom-mcp-deployer
description: Deploy cymbal-compliance-mcp to Google Cloud Run in gemini-ent-playground, verify GCP Organization Policies, bind Discovery Engine Layer 1 IAM, and register the Custom MCP Server Data Store and Agent in Gemini Enterprise (cymbal-coffee-ge_1795523894616).
---

# Gemini Enterprise Custom MCP App Deployer Skill

Use this skill when deploying `mcp_compliance_app/` to `gemini-ent-playground` (`536372737225`) or wiring it into Gemini Enterprise (`cymbal-coffee-ge_1795523894616`).

## 1. Org Policy & IAM Compliance Pre-Flight

Run the bundled read-only check script:

```bash
./mcp_compliance_app/scripts/check_org_policies.sh gemini-ent-playground
```

Verify:
1. `constraints/discoveryengine.managed.disableCustomMcpServerConnector` is overridden (`enforced: false`).
2. If `constraints/discoveryengine.managed.allowedEgressFqdns` is enforced, it includes `cymbal-compliance-mcp-<hash>-uc.a.run.app` (plus `accounts.google.com` and `oauth2.googleapis.com` when OAuth 2.0 is enabled).
3. If `constraints/discoveryengine.managed.allowedDataSources` is enforced, it includes `custom_mcp`.
4. Discovery Engine service agent `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com` has `roles/run.invoker` on `cymbal-compliance-mcp`.

## 2. Cloud Run Deployment (via WIF CI/CD)

Trigger `.github/workflows/deploy-compliance-mcp.yml` (on merge to `main` or via `gh workflow run deploy-compliance-mcp.yml --ref <branch>`):
- Service name: `cymbal-compliance-mcp` (`us-central1`)
- Required flags: `--no-allow-unauthenticated --no-cpu-throttling --min-instances=1 --max-instances=3 --memory=1Gi --cpu=1`
- Do **not** enable direct Cloud Run IAP on `cymbal-compliance-mcp` (Gemini Enterprise authenticates Layer 1 automatically via `X-Serverless-Authorization` on `.run.app` URLs).

## 3. Gemini Enterprise Registration (`cymbal-coffee-ge_1795523894616`)

1. Open **Gemini Enterprise → Apps → `cymbal-coffee-ge_1795523894616` → Connected data stores → New data store → Custom MCP Server**.
2. **MCP Server URL:** `https://<cymbal-compliance-mcp-url>.run.app/mcp`
3. **Authentication:**
   - **Recommended Production (OAuth 2.0):** Authorization URL `https://accounts.google.com/o/oauth2/v2/auth`, Token URL `https://oauth2.googleapis.com/token`, Client ID/Secret from the `MCP App Test` Google OAuth 2.0 Web Client in `gemini-ent-playground` (redirect `https://vertexaisearch.cloud.google.com/oauth-redirect`), Scopes `openid email profile`, **Enable PKCE Support: Checked**, **Use HTTP Basic Auth: Unchecked**.
   - **Fast Demo Fallback (Layer 1 IAM only):** Select **No authentication** (Cloud Run `--no-allow-unauthenticated` + `X-Serverless-Authorization` still protects the endpoint).
4. **Enable Actions:** Open the new Data Store → **Actions → Reload custom actions** → select all 9 tools → **Enable actions**.
5. **Connect to Default Assistant & Dedicated Agent:**
   - Ensure the Data Store is attached under **Connected data stores** on `cymbal-coffee-ge_1795523894616`.
   - Optionally create a GE **Agent** named **Cymbal Compliance & Packaging Workbench** using the system prompt in [`.agents/skills/cymbal_compliance_workbench/SKILL.md`](../cymbal_compliance_workbench/SKILL.md) and attach the Custom MCP Data Store + starter prompt chips from [`docs/COMPLIANCE_DEMO_SCRIPT.md`](../../../docs/COMPLIANCE_DEMO_SCRIPT.md).
