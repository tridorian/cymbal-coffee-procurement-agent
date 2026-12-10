# A2UI over MCP (Cymbal Compliance Workbench)

Three layers, all additive:

1. **Demo 1 – A2A + A2UI v0.9** (Gemini Enterprise chat): the ADK agent emits v0.9 Material cards.
2. **Demo 2 – A2UI v1.0 embedded in the `ui://` MCP App**: a new "A2UI v1.0" tab in the workbench renders v1.0 surfaces
   (`fleet_alerts`, `compliance_brief`, `quick_reorder`) with the Cymbal custom catalog (MetricTile, StatusPill, BinGauge,
   ClauseSummaryRow) paired with basic primitives (Column/Row/Card/Text/Button). Button actions call the MCP tool via ext-apps `callServerTool`.
3. **Native `a2ui://` over MCP** for future hosts: resources `a2ui://cymbal/{catalog,fleet-alerts,compliance-brief,quick-reorder}/v1`
   (`application/a2ui+json`) and tool `render_a2ui_surface` returning a text fallback, an embedded `application/a2ui+json` resource, and
   `structuredContent.a2ui = {specVersion:"1.0", resourceUri, catalogId, messages}`; `_meta["org.a2ui/ui"]` sits beside the existing `_meta.ui`.

## Why our own React adapter, and a local processor
`@a2ui/react@0.17.0` peers `zod ^3.25.76` while `@modelcontextprotocol/*` needs `zod ^4.2.0`, so the React package is not used.
`@a2ui/web_core@0.17.0` ships `./v1_0`, but to keep the single-file Vite bundle risk-free this change uses a tiny local RFC-6901
processor (`src/a2ui/processor.ts`, same JSON contract: createSurface / updateComponents / updateDataModel, `{"@path": "/x"}` bindings).
Swapping in web_core's `MessageProcessor` later only touches `A2uiSurfaceView.tsx`.

## Theming
`src/ui/a2uiTheme.css` defines `--a2ui-*` tokens under `.a2ui-dark` / `.a2ui-light`, driven by the workbench theme.

## Actions
Button `action.event.context` is sent as the arguments of `submit_store_purchase_order` (inline status shown; mocked by `/api/preview-tool` in local preview).

## Preview / test
```bash
npm --prefix mcp_compliance_app run build && npm --prefix mcp_compliance_app test
ENABLE_LOCAL_PREVIEW=true npm --prefix mcp_compliance_app run dev:server   # open the printed URL, click the "A2UI v1.0" tab
```
