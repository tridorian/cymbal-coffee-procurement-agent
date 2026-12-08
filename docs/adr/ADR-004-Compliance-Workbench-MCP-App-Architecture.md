# ADR-004: Cymbal Compliance & Packaging Workbench as a Dedicated SEP-1865 MCP App

## Status
Accepted

## Context
The Cymbal Coffee Roasters showcase needs an interactive document-compliance demonstration inside **Gemini Enterprise** (`cymbal-coffee-ge_1795523894616`) showing how compliance teams convert unstructured Quality Standard Operating Procedures (`.docx`) into a governed structured database, review ambiguous clauses and cross-document impacts in a live `.docx` side-panel editor, and export updated `.docx` files with full audit trails.

Two integration patterns exist in Gemini Enterprise:
1. **External A2A ADK Agent (`app/`):** Renders static markdown or A2UI cards via an external agent card; does **not** invoke Gemini Enterprise's native **AppBridge** `ui://` MCP Apps iframe sandbox.
2. **Custom MCP Server Data Store (SEP-1865 MCP Apps):** Connects Gemini Enterprise's Default Assistant (and Agent Designer custom agents) directly to a remote **StreamableHTTP** MCP Server (`POST /mcp`) that registers tools with `_meta.ui.resourceUri` and serves a bundled single-file `ui://` HTML workspace (`text/html;profile=mcp-app`).

Furthermore, the existing `cymbal-coffee-procurement-dashboard` Cloud Run service runs Python FastAPI with Cloud Run direct IAP enabled, whereas Gemini Enterprise's Custom MCP Server connector requires default `.run.app` Cloud Run IAM (`X-Serverless-Authorization` ID token from `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com`) without direct IAP intercepting `POST /mcp`.

## Decision
We implement the **Compliance & Packaging Workbench** as a dedicated, self-contained **Node 22 / TypeScript / React 19 MCP App service** under `mcp_compliance_app/`, deployed to its own Cloud Run service (`cymbal-compliance-mcp`) in `gemini-ent-playground` (`us-central1`).

### Key Architectural Choices
1. **Official `@modelcontextprotocol/ext-apps` 2.x SDK:** Uses `registerAppTool`, `registerAppResource`, `RESOURCE_MIME_TYPE`, `createMcpExpressApp`, `NodeStreamableHTTPServerTransport` (stateless per-request mode), and `useApp` / `useHostStyleVariables` / `useDocumentTheme` with `vite-plugin-singlefile`.
2. **Zero Proprietary Components:** UI UX is inspired by live `.docx` preview/redline workflows, built strictly with permissive open-source packages (`react`, `docx` MIT library for real `.docx` generation, native HTML `<dialog>` and `<details>`).
3. **Zero External CDN Dependencies in UI Bundle:** All CSS, icons, and scripts inline into `dist/workbench.html` so strict Gemini Enterprise iframe CSP never blocks rendering.
4. **Smooth Gemini Enterprise UX (`readOnlyHint`):** Read, queue, document-inspection, impact-analysis, redline-staging, and `.docx`-export tools declare `annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false }` to skip confirmation prompts; `commit_clause_revision` keeps `readOnlyHint: false` for governed human-in-the-loop sign-off.
5. **Two-Layer Security Posture:**
   - **Layer 1 (Cloud Run IAM):** `--no-allow-unauthenticated`, `--no-cpu-throttling`, `--min-instances=1`, with `roles/run.invoker` granted to `service-536372737225@gcp-sa-discoveryengine.iam.gserviceaccount.com`.
   - **Layer 2 (Optional OAuth 2.0 PKCE):** Validates `Authorization: Bearer` tokens when configured (`MCP App Test` Web OAuth client) to attribute audit events, while supporting `DEMO_ALLOW_NO_OAUTH=true` when connected with Layer-2 `No authentication` for fast demos.
6. **100% Synthetic Cymbal Coffee Roasters Corpus:** All 7 SOPs (`CSOP-3510`, `CSOP-3030`, `CSOP-3010`, `CSOP-3120`, `CGMP-2135`, `CSOP-3549`, `CSOP-0000`), a multi-market structured Requirements Register, and 3 regulatory/retailer/internal change packets belong strictly to the synthetic Cymbal Coffee Roasters brand to maintain `public-oss` compliance.

## Consequences

### Positive
- Zero impact on the existing Procurement A2A/A2UI service or its IAP configuration.
- Native side-panel and fullscreen `ui://` rendering inside Gemini Enterprise with instant local edits via `callServerTool` and synchronized model context via `updateModelContext`.
- Independently buildable, testable (`vitest`), containerized, and deployable via `.github/workflows/deploy-compliance-mcp.yml`.

### Negative / Trade-offs
- Adds a Node/TypeScript toolchain alongside Python `uv` in CI (`pr-checks.yml`), isolated cleanly to `mcp_compliance_app/`.
- Demo state is stored in memory + `/tmp` JSON on a single warm Cloud Run instance (`--min-instances=1`); moving to multi-instance production requires migrating `store.ts` to Cloud SQL for PostgreSQL (tracked in [TODO.md](../../TODO.md)).
