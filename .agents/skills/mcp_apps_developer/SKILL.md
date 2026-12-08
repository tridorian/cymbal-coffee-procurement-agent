---
name: mcp-apps-developer
description: Build, modify, and verify SEP-1865 MCP Apps in mcp_compliance_app/ using @modelcontextprotocol/ext-apps 2.x, StreamableHTTP, Vite single-file bundling, and Gemini Enterprise AppBridge best practices.
---

# MCP Apps Developer Skill (`mcp_compliance_app/`)

Use this skill whenever adding tools, editing the React `ui://` workbench, or debugging protocol behavior in `mcp_compliance_app/`.

## Core SDK Architecture (2.x)

- **Server packages:** `@modelcontextprotocol/ext-apps/server` (`registerAppTool`, `registerAppResource`, `RESOURCE_MIME_TYPE`), `@modelcontextprotocol/server`, `@modelcontextprotocol/node` (`NodeStreamableHTTPServerTransport`), `@modelcontextprotocol/express` (`createMcpExpressApp`).
- **Client packages:** `@modelcontextprotocol/ext-apps/react` (`useApp`, `useHostStyleVariables`, `useHostFonts`, `useDocumentTheme`) and `@modelcontextprotocol/ext-apps` (`App`, `McpUiHostContext`).
- **Stateless StreamableHTTP on Cloud Run:** Construct a fresh `McpServer` + `NodeStreamableHTTPServerTransport({ sessionIdGenerator: undefined })` per `POST /mcp` request so Cloud Run scaling never breaks session affinity.

## Non-Negotiable MCP Apps Rules

1. **Register handlers before connect:** Use `useApp({ appInfo, capabilities, onAppCreated })` and attach `ontoolinput`, `ontoolresult`, `ontoolcancelled`, `onhostcontextchanged`, and `onteardown` inside `onAppCreated`.
2. **Single-file self-contained bundle:** Build `workbench.html` via `vite-plugin-singlefile` into `dist/workbench.html`. Never reference external CDNs (Google Fonts, external scripts, remote CSS) inside the UI—Gemini Enterprise enforces strict iframe CSP.
3. **CSP metadata placement:** Place `_meta.ui.csp` on the object inside `contents[]` returned by `registerAppResource()`, not on the outer config object.
4. **Always return plain-text fallback `content`:** Every tool must return concise human-readable `content: [{ type: "text", text }]` alongside `structuredContent` so non-UI hosts degrade gracefully.
5. **Gemini Enterprise tool annotations:**
   - Set `annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false }` on read, inspection, search, diff, redline-staging, and export tools to skip confirmation popups.
   - Keep `annotations: { readOnlyHint: false, destructiveHint: false }` on `commit_clause_revision` for explicit human-in-the-loop approval.
6. **Synchronize host & model:** After UI-triggered mutations (`app.callServerTool`), call `app.updateModelContext(...)` so Gemini immediately sees the updated SOP revision without requiring an extra chat turn.

## Build & Verification

```bash
cd mcp_compliance_app
npm ci
npm run build
npm test
```
