// SPDX-License-Identifier: Apache-2.0
/**
 * Cymbal Coffee Roasters Compliance & Packaging Workbench MCP Server (SEP-1865).
 * Registers ui://cymbal-compliance/workbench.html and 10 annotated tools
 * using @modelcontextprotocol/ext-apps/server.
 */

import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  registerAppResource,
  registerAppTool,
  RESOURCE_MIME_TYPE,
} from "@modelcontextprotocol/ext-apps/server";
import {
  McpServer,
  type CallToolResult,
  type ReadResourceResult,
} from "@modelcontextprotocol/server";
import { z } from "zod";
import {
  TOOL_NAMES,
  type AnalyzeRegulatoryImpactArgs,
  type CommitClauseRevisionArgs,
  type ExportRecompiledDocxArgs,
  type GetAppStateArgs,
  type ListReviewQueueArgs,
  type OpenComplianceWorkbenchArgs,
  type OpenSopDocumentArgs,
  type ProposeClauseEditArgs,
  type ResetDemoDataArgs,
  type SearchRequirementsRegisterArgs,
  type ToolName,
  type ToolPayload,
} from "../data/types.js";
import { generateRecompiledDocx } from "./docxGenerator.js";
import { operationsStore } from "../data/operationsData.js";
import { CYMBAL_CATALOG, CYMBAL_CATALOG_ID } from "../a2ui/catalog.js";
import { SURFACES, RESOURCE_URIS, CATALOG_URI, buildSurface, type SurfaceName } from "../a2ui/surfaces.js";
import {
  complianceStore,
  type ActorContext,
  type ComplianceStore,
} from "./store.js";

export const WORKBENCH_RESOURCE_URI = "ui://cymbal-compliance/workbench.html";
export const SKILL_RESOURCE_URI = "skill://cymbal-compliance/sop-review-playbook";

const SOP_REVIEW_PLAYBOOK_MARKDOWN = `# Cymbal Coffee SOP Review Playbook

1. **Prioritize Cross-Doc Conflicts First**: Resolve terminology or numerical mismatches between linked SOPs before cosmetic edits.
2. **Replace Subjective Language with Testable Limits**: Convert phrases like "clearly legible", "humid room", or "no noticeable sharp edges" into measurable acceptance criteria paired with a test method (e.g., ASTM, ISO, CTM).
3. **Verify External Source Citations**: Never approve a requirement with a missing or \`??\` citation; cite the governing FDA, EU, UK, Canada, or ANSI/ISTA standard.
4. **Cascade Linked Partner Clauses**: Whenever editing a clause with partner SOP links, review and update linked documents together so revisions stay synchronized.
5. **Recompile Controlled .docx**: Export the updated Word document after approval to generate a traceable Revision Certificate.
`;

const READ_ONLY_ANNOTATIONS = {
  readOnlyHint: true,
  destructiveHint: false,
  openWorldHint: false,
} as const;

const WRITE_ANNOTATIONS = {
  readOnlyHint: false,
  destructiveHint: false,
  openWorldHint: false,
} as const;

const WORKBENCH_CSP = {
  connectDomains: [] as string[],
  resourceDomains: [] as string[],
};

const MARKET_ENUM = z.enum(["US", "EU+", "UK", "CA", "BR", "JP", "GLOBAL"]);
const FLAG_ENUM = z.enum([
  "ambiguity",
  "editorial",
  "missing_source",
  "cross_doc_conflict",
  "clean",
]);
const FLAG_FILTER_ENUM = z.enum([
  "all",
  "ambiguity",
  "editorial",
  "missing_source",
  "cross_doc_conflict",
  "clean",
]);
const TAB_ENUM = z.enum(["queue", "editor", "impact", "register"]);
const CHANNEL_ENUM = z.enum([
  "regulation",
  "retailer_protocol",
  "internal_policy",
]);
const SUB_TAB_ENUM = z.enum(["clauses", "definitions", "test_methods", "audit"]);

const SERVER_FILE = fileURLToPath(import.meta.url);
const SERVER_DIR = path.dirname(SERVER_FILE);

export async function loadWorkbenchHtml(): Promise<string> {
  const candidates = [
    // Compiled layout: dist/server/mcpServer.js -> dist/workbench.html
    path.resolve(SERVER_DIR, "..", "workbench.html"),
    // Source / Vitest layout: src/server/mcpServer.ts -> dist/workbench.html
    path.resolve(SERVER_DIR, "..", "..", "dist", "workbench.html"),
  ];

  for (const candidate of candidates) {
    try {
      return await fs.readFile(candidate, "utf-8");
    } catch {
      // Try next candidate
    }
  }

  return `<!doctype html>
<html lang="en">
<head><meta charset="utf-8" /><title>Cymbal Coffee Compliance Workbench</title></head>
<body>
  <main style="font-family: system-ui, sans-serif; padding: 24px;">
    <h1>Cymbal Coffee Compliance &amp; Packaging Workbench</h1>
    <p>UI bundle has not been compiled yet. Run <code>npm run build</code> in <code>mcp_compliance_app/</code>.</p>
  </main>
</body>
</html>`;
}

function formatPlainTextFallback(payload: ToolPayload): string {
  const lines: string[] = [payload.summary];

  if (payload.queue_items && payload.queue_items.length > 0) {
    lines.push("", "Top Priority Flags:");
    for (const item of payload.queue_items.slice(0, 3)) {
      lines.push(
        `- [${item.flag_type.toUpperCase()}] ${item.clause_id} (${item.sop_id} §${item.section_number} - ${item.section_title}): ${item.flag_reason || "Clean"}`,
      );
    }
    lines.push(
      "",
      "Interactive Compliance Workbench rendered below — use it to filter the queue, inspect clauses one-by-one, stage redlines, and export updated .docx files.",
    );
  }

  if (payload.active_sop && payload.active_clauses && !payload.docx_export) {
    lines.push(
      "",
      `SOP: ${payload.active_sop.sop_id} — ${payload.active_sop.title} (Rev ${payload.active_sop.revision}, ${payload.active_sop.status})`,
      `Clauses: ${payload.active_clauses.length} | Partner SOPs: ${payload.active_sop.partner_sop_ids.join(", ") || "None"}`,
    );
  }

  if (payload.staged_edit) {
    lines.push(
      "",
      `Staged Redline on ${payload.staged_edit.clause_id}:`,
      `Before: ${payload.staged_edit.original_text}`,
      `Proposed: ${payload.staged_edit.proposed_text}`,
      `Rationale: ${payload.staged_edit.rationale}`,
    );
  }

  if (payload.audit_entry) {
    lines.push(
      "",
      `Audit Event: ${payload.audit_entry.event_id} (${payload.audit_entry.actor})`,
      `Revision: ${payload.audit_entry.old_revision ?? "-"} -> ${payload.audit_entry.new_revision ?? "-"}`,
    );
  }

  if (payload.impact_job) {
    lines.push(
      "",
      `Impact Analysis (${payload.impact_job.job_id} — ${payload.impact_job.status}):`,
    );
    for (const imp of payload.impact_job.impacts) {
      lines.push(
        `- [${imp.severity.toUpperCase()}] ${imp.clause_id} (${imp.sop_id}): ${imp.impact_summary}`,
      );
    }
  }

  if (payload.docx_export) {
    lines.push(
      "",
      `Exported File: ${payload.docx_export.filename} (${payload.docx_export.byte_length} bytes)`,
      `Revision Certificate: ${payload.docx_export.revision_certificate.certificate_id} (SHA-256: ${payload.docx_export.revision_certificate.sha256_prefix})`,
    );
  }

  return lines.join("\n");
}

function toToolResult(payload: ToolPayload): CallToolResult {
  return {
    content: [{ type: "text", text: formatPlainTextFallback(payload) }],
    structuredContent: payload,
  };
}

/**
 * Shared tool dispatcher used by both the MCP server and local preview endpoints.
 */
export async function dispatchComplianceTool(
  name: ToolName,
  rawArgs: Record<string, unknown>,
  store: ComplianceStore = complianceStore,
  actorCtx?: ActorContext,
): Promise<ToolPayload> {
  switch (name) {
    case TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH:
      return store.openWorkbench(
        rawArgs as OpenComplianceWorkbenchArgs,
        actorCtx,
      );

    case TOOL_NAMES.LIST_REVIEW_QUEUE:
      return store.listReviewQueue(rawArgs as ListReviewQueueArgs, actorCtx);

    case TOOL_NAMES.OPEN_SOP_DOCUMENT:
      return store.openSopDocument(
        rawArgs as unknown as OpenSopDocumentArgs,
        actorCtx,
      );

    case TOOL_NAMES.ANALYZE_REGULATORY_IMPACT:
      return store.analyzeRegulatoryImpact(
        rawArgs as AnalyzeRegulatoryImpactArgs,
        actorCtx,
      );

    case TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER:
      return store.searchRequirementsRegister(
        rawArgs as SearchRequirementsRegisterArgs,
        actorCtx,
      );

    case TOOL_NAMES.PROPOSE_CLAUSE_EDIT:
      return store.proposeClauseEdit(
        rawArgs as unknown as ProposeClauseEditArgs,
        actorCtx,
      );

    case TOOL_NAMES.COMMIT_CLAUSE_REVISION:
      return store.commitClauseRevision(
        rawArgs as unknown as CommitClauseRevisionArgs,
        actorCtx,
      );

    case TOOL_NAMES.EXPORT_RECOMPILED_DOCX: {
      const args = rawArgs as unknown as ExportRecompiledDocxArgs;
      const sop = store.getSopById(args.sop_id);
      if (!sop) {
        throw new Error(`SOP '${args.sop_id}' not found.`);
      }
      const stateBefore = store.getState(actorCtx);
      const actor = actorCtx?.actorEmail ?? args.actor ?? stateBefore.default_actor;
      const clauses = store.getClausesForSop(sop.sop_id);

      const { payload: docxExport } = await generateRecompiledDocx({
        sop,
        clauses,
        definitions: stateBefore.definitions,
        auditLog: stateBefore.audit_log,
        stagedEdits: stateBefore.staged_edits,
        actor,
      });

      store.recordDocxExport(sop.sop_id, sop.revision, docxExport.filename, actor);
      const updatedState = store.getState(actorCtx);

      return {
        tool_name: TOOL_NAMES.EXPORT_RECOMPILED_DOCX,
        summary: `Recompiled ${docxExport.filename} (${docxExport.included_clause_count} clauses, Rev ${sop.revision}, ${docxExport.byte_length} bytes) ready for download and controlled vault upload.`,
        state: updatedState,
        active_sop: sop,
        active_clauses: clauses,
        docx_export: docxExport,
      };
    }

    case TOOL_NAMES.GET_APP_STATE:
      return store.getAppState(rawArgs as GetAppStateArgs, actorCtx);

    case TOOL_NAMES.RESET_DEMO_DATA:
      operationsStore.reset();
      return store.resetDemoData(rawArgs as ResetDemoDataArgs, actorCtx);

    case TOOL_NAMES.LIST_CYMBAL_STORES: {
      const args = rawArgs as { city?: string };
      const stores = operationsStore.listStores(args.city);
      const summaryLines = stores.map(
        (s) => `- ${s.name} (${s.store_id}) · ${s.city} · Manager: ${s.manager} · ${s.status}`,
      );
      return {
        tool_name: TOOL_NAMES.LIST_CYMBAL_STORES,
        summary: `Found ${stores.length} Cymbal Coffee store(s):\n${summaryLines.join("\n")}`,
        state: store.getState(actorCtx),
        stores,
      };
    }

    case TOOL_NAMES.GET_STORE_INVENTORY_STATUS: {
      const args = rawArgs as { store_id?: string; status?: "CRITICAL" | "WARNING" | "HEALTHY" | "ALL" };
      const bins = operationsStore.getInventoryStatus(args.store_id, args.status);
      const lines = bins.map(
        (b) => `- [${b.status}] ${b.store_name} — ${b.item_name}: ${b.level_percent}% (${b.unit_summary})`,
      );
      return {
        tool_name: TOOL_NAMES.GET_STORE_INVENTORY_STATUS,
        summary: `Inventory telemetry (${bins.length} bin(s)):\n${lines.join("\n")}`,
        state: store.getState(actorCtx),
        bins,
      };
    }

    case TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG: {
      const args = rawArgs as { query?: string; category?: "Beans" | "Milk" | "Packaging" | "ALL" };
      const items = operationsStore.lookupSuppliers(args.query, args.category);
      const lines = items.map(
        (i) => `- ${i.sku} (${i.supplier_name}): ${i.item_name} · $${i.unit_price_usd.toFixed(2)} · Lead: ${i.lead_time_hours}h · ${i.compliance_cert}`,
      );
      return {
        tool_name: TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG,
        summary: `Approved supplier catalog (${items.length} item(s)):\n${lines.join("\n")}`,
        state: store.getState(actorCtx),
        items,
      };
    }

    case TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER: {
      const args = rawArgs as { store_id: string; sku: string; quantity: number; expedited?: boolean; actor?: string };
      const order = operationsStore.submitPurchaseOrder({
        store_id: args.store_id,
        sku: args.sku,
        quantity: args.quantity,
        expedited: args.expedited,
        actor: actorCtx?.actorEmail ?? args.actor,
      });
      return {
        tool_name: TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER,
        summary: `Purchase Order ${order.po_id} confirmed for ${order.store_id}: ${order.quantity}x ${order.item_name} (${order.sku}).`,
        state: store.getState(actorCtx),
        order,
      };
    }

    case TOOL_NAMES.LOOKUP_EQUIPMENT_SOP: {
      const args = rawArgs as { query?: string };
      const mappings = operationsStore.lookupEquipmentSop(args.query);
      const lines = mappings.map((m) => `- ${m.clause_id} (${m.asset_type}): ${m.check_summary}`);
      return {
        tool_name: TOOL_NAMES.LOOKUP_EQUIPMENT_SOP,
        summary: `Matched ${mappings.length} Equipment SOP clause(s):\n${lines.join("\n")}`,
        state: store.getState(actorCtx),
        equipment_sops: mappings,
      } as unknown as ToolPayload;
    }

    case TOOL_NAMES.GET_FLEET_OPERATIONS_BRIEF: {
      const args = rawArgs as { region?: string };
      const brief = operationsStore.getFleetOperationsBrief(args.region);
      return {
        tool_name: TOOL_NAMES.GET_FLEET_OPERATIONS_BRIEF,
        summary: `${brief.network_scope} — ${brief.hub_count} hubs, MTD $${brief.total_mtd_usd.toLocaleString()} / $${brief.total_budget_usd.toLocaleString()}.`,
        state: store.getState(actorCtx),
        brief,
      } as unknown as ToolPayload;
    }

    case TOOL_NAMES.CHECK_ONBOARDING_EQUIPMENT_COMPLIANCE: {
      const args = rawArgs as { store_name?: string };
      const check = operationsStore.checkOnboardingCompliance(args.store_name);
      return {
        tool_name: TOOL_NAMES.CHECK_ONBOARDING_EQUIPMENT_COMPLIANCE,
        summary: `Onboarding SOP check for ${check.store}: ${check.status} (${check.required_sops.length} SOP gates).`,
        state: store.getState(actorCtx),
        onboarding_check: check,
      } as unknown as ToolPayload;
    }

    case TOOL_NAMES.LIST_CYMBAL_SKILLS: {
      const skills = operationsStore.listSkills();
      const lines = skills.map((s) => `- ${s.skill_id} (v${s.version}): ${s.description}`);
      return {
        tool_name: TOOL_NAMES.LIST_CYMBAL_SKILLS,
        summary: `${skills.length} Cymbal Skills available over MCP:\n${lines.join("\n")}`,
        state: store.getState(actorCtx),
        skills,
      } as unknown as ToolPayload;
    }

    case TOOL_NAMES.GET_CYMBAL_SKILL: {
      const args = rawArgs as { skill_id: string };
      const skill = operationsStore.getSkill(args.skill_id);
      if (!skill) {
        throw new Error(`Unknown Cymbal skill '${args.skill_id}'.`);
      }
      return {
        tool_name: TOOL_NAMES.GET_CYMBAL_SKILL,
        summary: `Loaded ${skill.skill_id} v${skill.version} (${skill.changelog.length} live patch(es)).\n\n${skill.markdown}`,
        state: store.getState(actorCtx),
        skill,
      } as unknown as ToolPayload;
    }

    case TOOL_NAMES.UPDATE_CYMBAL_SKILL: {
      const args = rawArgs as { skill_id: string; added_rule: string; reason: string };
      const updated = operationsStore.updateSkill(args.skill_id, args.added_rule, args.reason);
      return {
        tool_name: TOOL_NAMES.UPDATE_CYMBAL_SKILL,
        summary: `Patched ${updated.skill_id} -> v${updated.version} (reason: ${args.reason}).`,
        state: store.getState(actorCtx),
        skill: updated,
      } as unknown as ToolPayload;
    }

    default:
      throw new Error(`Unknown compliance tool: ${String(name)}`);
  }
}

export interface CreateServerOptions {
  store?: ComplianceStore;
  actorContext?: ActorContext;
}

export function createComplianceMcpServer(
  options: CreateServerOptions = {},
): McpServer {
  const store = options.store ?? complianceStore;
  const actorCtx = options.actorContext;

  const server = new McpServer({
    name: "Cymbal Coffee Compliance & Packaging Workbench",
    version: "1.0.0",
  });

  // 1. open_compliance_workbench (read-only)
  registerAppTool(
    server,
    TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH,
    {
      title: "Open Compliance Workbench",
      description:
        "Opens the Cymbal Coffee Roasters Compliance & Packaging Workbench showing SOP review queues, live document editor, rule-change impact analysis, and requirements register.",
      inputSchema: z.object({
        tab: TAB_ENUM.optional().describe(
          "Initial workbench view: queue, editor, impact, or register.",
        ),
        sop_id: z
          .string()
          .optional()
          .describe("Optional SOP ID to focus (e.g. CSOP-3510, CSOP-3030)."),
        clause_id: z
          .string()
          .optional()
          .describe("Optional clause ID to select (e.g. CSOP-3510-4.2)."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 2. list_review_queue (read-only)
  registerAppTool(
    server,
    TOOL_NAMES.LIST_REVIEW_QUEUE,
    {
      title: "List Compliance Review Queue",
      description:
        "Lists prioritized SOP compliance clauses needing SME review (cross-document conflicts, ambiguities, missing external sources, and editorial polish).",
      inputSchema: z.object({
        flag_type: FLAG_FILTER_ENUM.optional().describe(
          "Filter by flag type (all, ambiguity, editorial, missing_source, cross_doc_conflict, clean).",
        ),
        sop_id: z
          .string()
          .optional()
          .describe("Filter queue to a specific SOP ID."),
        market: MARKET_ENUM.optional().describe(
          "Filter queue by target market (US, EU+, UK, CA, BR, JP, GLOBAL).",
        ),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.LIST_REVIEW_QUEUE,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 3. open_sop_document (read-only)
  registerAppTool(
    server,
    TOOL_NAMES.OPEN_SOP_DOCUMENT,
    {
      title: "Open SOP Document",
      description:
        "Opens a specific Cymbal Coffee SOP document in the live Word preview editor with flagged clauses, Master Definitions, spec table, and impacted partner SOP links.",
      inputSchema: z.object({
        sop_id: z
          .string()
          .describe(
            "SOP identifier (CSOP-3510, CSOP-3030, CSOP-3010, CSOP-3120, CGMP-2135, CSOP-3549, or CSOP-0000).",
          ),
        clause_id: z
          .string()
          .optional()
          .describe("Optional clause ID to highlight inside the SOP."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.OPEN_SOP_DOCUMENT,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 4. analyze_regulatory_impact (read-only)
  registerAppTool(
    server,
    TOOL_NAMES.ANALYZE_REGULATORY_IMPACT,
    {
      title: "Analyze Rule & Regulatory Impact",
      description:
        "Analyzes an incoming regulation (REG-EU-PPWR-2026), retailer protocol (RET-CLUBMART-42), internal policy (INT-CYMBAL-STEAM-01), or custom pasted policy text across all Cymbal SOPs to produce clause-level redline proposals.",
      inputSchema: z.object({
        packet_id: z
          .string()
          .optional()
          .describe(
            "Seeded change packet ID: REG-EU-PPWR-2026, RET-CLUBMART-42, or INT-CYMBAL-STEAM-01.",
          ),
        policy_text: z
          .string()
          .optional()
          .describe("Custom incoming regulation, retailer protocol, or internal policy excerpt."),
        policy_title: z
          .string()
          .optional()
          .describe("Optional short title for a custom policy excerpt."),
        channel: CHANNEL_ENUM.optional().describe(
          "Rule source channel: regulation, retailer_protocol, or internal_policy.",
        ),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.ANALYZE_REGULATORY_IMPACT,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 5. search_requirements_register (read-only)
  registerAppTool(
    server,
    TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER,
    {
      title: "Search Requirements Register",
      description:
        "Searches the structured Cymbal Coffee Requirements Register across clauses, Master Definitions, and Test Methods by keyword, market, product category, or flag status.",
      inputSchema: z.object({
        query: z.string().optional().describe("Keyword search string."),
        market: MARKET_ENUM.optional().describe("Target market filter."),
        product_category: z
          .string()
          .optional()
          .describe(
            "Product category filter (e.g. Whole Bean Bags, RTD Cold Brew Cans, Compostable Pods, Flavor Syrups, Countertop Brewers).",
          ),
        flag_type: FLAG_FILTER_ENUM.optional().describe("Flag status filter."),
        sub_tab: SUB_TAB_ENUM.optional().describe(
          "Register sub-tab to focus (clauses, definitions, test_methods, audit).",
        ),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 6. propose_clause_edit (read-only non-destructive staging)
  registerAppTool(
    server,
    TOOL_NAMES.PROPOSE_CLAUSE_EDIT,
    {
      title: "Stage Non-Destructive Clause Redline",
      description:
        "Stages a non-destructive tracked redline diff on a compliance clause for side-by-side SME review in the Document Editor without committing changes to the controlled SOP.",
      inputSchema: z.object({
        clause_id: z.string().describe("Target clause ID (e.g. CSOP-3510-4.2)."),
        proposed_text: z
          .string()
          .min(10)
          .describe("Proposed deterministic and editorially clear clause text."),
        rationale: z
          .string()
          .min(3)
          .describe("Plain-English compliance rationale for the proposed change."),
        actor: z.string().optional().describe("Optional reviewer display name."),
        source_packet_id: z
          .string()
          .optional()
          .describe("Optional originating regulatory change packet ID."),
        cascade_partner_ids: z
          .array(z.string())
          .optional()
          .describe("Optional linked partner clause IDs to evaluate alongside this redline."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.PROPOSE_CLAUSE_EDIT,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 7. commit_clause_revision (governed write)
  registerAppTool(
    server,
    TOOL_NAMES.COMMIT_CLAUSE_REVISION,
    {
      title: "Approve & Commit Clause Revision",
      description:
        "Approves and persists a governed revision to a compliance clause, bumps the SOP revision number, records an immutable audit trail entry, and optionally cascades aligned updates to linked partner SOP clauses.",
      inputSchema: z.object({
        clause_id: z.string().describe("Target clause ID to commit."),
        new_text: z
          .string()
          .optional()
          .describe("Approved clause text (falls back to staged redline if omitted)."),
        rationale: z
          .string()
          .optional()
          .describe("Audit trail rationale for this controlled revision."),
        actor: z.string().optional().describe("Reviewer name (overridden by OAuth email when verified)."),
        cascade_partner_clauses: z
          .boolean()
          .optional()
          .describe("When true, also updates linked partner SOP clauses in the same governed transaction."),
        partner_clause_ids: z
          .array(z.string())
          .optional()
          .describe("Specific partner clause IDs to cascade when cascade_partner_clauses is true."),
        external_source: z
          .string()
          .optional()
          .describe("Optional verified regulatory/standard citation to resolve missing provenance ('??')."),
      }),
      annotations: WRITE_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.COMMIT_CLAUSE_REVISION,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 8. export_recompiled_docx (read-only export)
  registerAppTool(
    server,
    TOOL_NAMES.EXPORT_RECOMPILED_DOCX,
    {
      title: "Export Recompiled Word (.docx) SOP",
      description:
        "Recompiles a Cymbal Coffee SOP straight from the live Compliance Clause Database into a genuine Microsoft Word (.docx) file with updated revision number, spec table, and live Revision History Appendix.",
      inputSchema: z.object({
        sop_id: z.string().describe("SOP ID to recompile (e.g. CSOP-3510)."),
        actor: z.string().optional().describe("Reviewer requesting the controlled export."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.EXPORT_RECOMPILED_DOCX,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 9. get_app_state (read-only polling & sync)
  registerAppTool(
    server,
    TOOL_NAMES.GET_APP_STATE,
    {
      title: "Get Compliance Workbench State",
      description:
        "Returns the latest synchronized state of the Cymbal Compliance Workbench, including live KPIs, staged edits, audit trail, and impact analysis job results.",
      inputSchema: z.object({
        job_id: z
          .string()
          .optional()
          .describe("Optional regulatory impact analysis job ID to poll."),
        sop_id: z.string().optional().describe("Optional SOP ID context."),
        clause_id: z.string().optional().describe("Optional clause ID context."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.GET_APP_STATE,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 10. reset_demo_data (app-only utility)
  registerAppTool(
    server,
    TOOL_NAMES.RESET_DEMO_DATA,
    {
      title: "Reset Demo Dataset",
      description:
        "Resets the Cymbal Coffee Compliance Workbench dataset back to its initial synthetic baseline for clean showcase rehearsals.",
      inputSchema: z.object({
        actor: z.string().optional().describe("Reviewer initiating demo reset."),
      }),
      annotations: WRITE_ANNOTATIONS,
      _meta: {
        ui: {
          resourceUri: WORKBENCH_RESOURCE_URI,
          visibility: ["app"],
        },
      },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.RESET_DEMO_DATA,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 11. list_cymbal_stores (read-only general operations tool + compact UI card)
  registerAppTool(
    server,
    TOOL_NAMES.LIST_CYMBAL_STORES,
    {
      title: "List Cymbal Coffee Stores",
      description:
        "Lists Cymbal Coffee Roasters retail stores, managers, cities, and current operational status.",
      inputSchema: z.object({
        city: z
          .string()
          .optional()
          .describe("Optional city or store name filter (e.g., San Francisco)."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.LIST_CYMBAL_STORES,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 12. get_store_inventory_status (read-only general operations tool + compact UI card)
  registerAppTool(
    server,
    TOOL_NAMES.GET_STORE_INVENTORY_STATUS,
    {
      title: "Get Store Inventory Status",
      description:
        "Checks live coffee bean, oat milk, and packaging bin telemetry across Cymbal Coffee stores.",
      inputSchema: z.object({
        store_id: z
          .string()
          .optional()
          .describe("Optional store ID (e.g., downtown-flagship, sfo-terminal-2, or all)."),
        status: z
          .enum(["CRITICAL", "WARNING", "HEALTHY", "ALL"])
          .optional()
          .describe("Optional telemetry severity filter."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.GET_STORE_INVENTORY_STATUS,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 13. lookup_supplier_catalog (read-only general operations tool + compact UI card)
  registerAppTool(
    server,
    TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG,
    {
      title: "Lookup Supplier Catalog",
      description:
        "Searches approved Cymbal Coffee suppliers for beans, oat milk, and compliant packaging materials.",
      inputSchema: z.object({
        query: z.string().optional().describe("Optional SKU, item, or standard keyword."),
        category: z
          .enum(["Beans", "Milk", "Packaging", "ALL"])
          .optional()
          .describe("Optional product category filter."),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 14. submit_store_purchase_order (governed write general operations tool + compact UI card)
  registerAppTool(
    server,
    TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER,
    {
      title: "Submit Store Purchase Order",
      description:
        "Submits a confirmed replenishment purchase order for a Cymbal Coffee retail store from the approved supplier catalog.",
      inputSchema: z.object({
        store_id: z.string().describe("Target store ID (e.g., downtown-flagship)."),
        sku: z.string().describe("Approved supplier SKU (e.g., SUP-MILK-OAT-20L)."),
        quantity: z.number().int().min(1).describe("Order quantity in units."),
        expedited: z.boolean().optional().describe("Expedite courier delivery (default true)."),
        actor: z.string().optional().describe("Requesting manager or operator."),
      }),
      annotations: WRITE_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => {
      const payload = await dispatchComplianceTool(
        TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER,
        args,
        store,
        actorCtx,
      );
      return toToolResult(payload);
    },
  );

  // 15. lookup_equipment_sop
  registerAppTool(
    server,
    TOOL_NAMES.LOOKUP_EQUIPMENT_SOP,
    {
      title: "Lookup Equipment Safety SOP",
      description: "Maps commercial coffee equipment (grinder, chiller, boiler, steam wand, brewer) to governing CSOP/CGMP clauses.",
      inputSchema: z.object({ query: z.string().optional().describe("Asset, issue, or SOP clause ID (e.g., grinder, chiller, CSOP-3010-4.3).") }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => toToolResult(await dispatchComplianceTool(TOOL_NAMES.LOOKUP_EQUIPMENT_SOP, args, store, actorCtx)),
  );

  // 16. get_fleet_operations_brief
  registerAppTool(
    server,
    TOOL_NAMES.GET_FLEET_OPERATIONS_BRIEF,
    {
      title: "Get Fleet Operations Brief",
      description: "Returns unified Cymbal Coffee Roasters 4-region / 12-hub operations and Equipment SOP summary.",
      inputSchema: z.object({ region: z.string().optional().describe("Optional region filter (US West, Canada & Northeast, US Central, LATAM).") }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => toToolResult(await dispatchComplianceTool(TOOL_NAMES.GET_FLEET_OPERATIONS_BRIEF, args, store, actorCtx)),
  );

  // 17. check_onboarding_equipment_compliance
  registerAppTool(
    server,
    TOOL_NAMES.CHECK_ONBOARDING_EQUIPMENT_COMPLIANCE,
    {
      title: "Check Onboarding Equipment Compliance",
      description: "Verifies CSOP/CGMP equipment and cold-chain gates for a new Coffee-as-a-Service store rollout.",
      inputSchema: z.object({ store_name: z.string().optional().describe("Store name (e.g., Toronto Harbourfront (#204)).") }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => toToolResult(await dispatchComplianceTool(TOOL_NAMES.CHECK_ONBOARDING_EQUIPMENT_COMPLIANCE, args, store, actorCtx)),
  );

  // 18. list_cymbal_skills
  registerAppTool(
    server,
    TOOL_NAMES.LIST_CYMBAL_SKILLS,
    {
      title: "List Cymbal Skills",
      description: "Lists live versioned Cymbal Coffee operational skills served over MCP.",
      inputSchema: z.object({}),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => toToolResult(await dispatchComplianceTool(TOOL_NAMES.LIST_CYMBAL_SKILLS, args, store, actorCtx)),
  );

  // 19. get_cymbal_skill
  registerAppTool(
    server,
    TOOL_NAMES.GET_CYMBAL_SKILL,
    {
      title: "Get Cymbal Skill",
      description: "Reads the live instructions for a Cymbal operational skill so agents always use the latest rules.",
      inputSchema: z.object({ skill_id: z.string().describe("Skill ID (e.g., cymbal-equipment-sop-triage).") }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => toToolResult(await dispatchComplianceTool(TOOL_NAMES.GET_CYMBAL_SKILL, args, store, actorCtx)),
  );

  // 20. update_cymbal_skill
  registerAppTool(
    server,
    TOOL_NAMES.UPDATE_CYMBAL_SKILL,
    {
      title: "Update Cymbal Skill (Live Patch)",
      description: "Patches a Cymbal skill in-session when an agent misses a requirement, bumping its version immediately.",
      inputSchema: z.object({
        skill_id: z.string().describe("Target skill ID (e.g., cymbal-equipment-sop-triage)."),
        added_rule: z.string().describe("New rule to append to the skill."),
        reason: z.string().describe("What the agent missed and why this rule fixes it."),
      }),
      annotations: WRITE_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI } },
    },
    async (args): Promise<CallToolResult> => toToolResult(await dispatchComplianceTool(TOOL_NAMES.UPDATE_CYMBAL_SKILL, args, store, actorCtx)),
  );

  for (const sk of operationsStore.listSkills()) {
    server.registerResource(
      `Skill: ${sk.skill_id}`,
      `skill://cymbal/${sk.skill_id}`,
      { mimeType: "text/markdown", description: sk.description },
      async (): Promise<ReadResourceResult> => {
        const current = operationsStore.getSkill(sk.skill_id) ?? sk;
        return {
          contents: [{ uri: `skill://cymbal/${current.skill_id}`, mimeType: "text/markdown", text: current.markdown }],
        };
      },
    );
  }

  // Register interactive SEP-1865 UI Resource with strict CSP on BOTH listing and contents[]
  registerAppResource(
    server,
    "Cymbal Compliance & Packaging Workbench",
    WORKBENCH_RESOURCE_URI,
    {
      description:
        "Single-file interactive compliance review queue, live Word (.docx) preview editor, regulatory impact analyzer, and requirements register.",
      mimeType: RESOURCE_MIME_TYPE,
      _meta: {
        ui: {
          csp: WORKBENCH_CSP,
          prefersBorder: true,
        },
      },
    },
    async (): Promise<ReadResourceResult> => {
      const html = await loadWorkbenchHtml();
      return {
        contents: [
          {
            uri: WORKBENCH_RESOURCE_URI,
            mimeType: RESOURCE_MIME_TYPE,
            text: html,
            _meta: {
              ui: {
                csp: WORKBENCH_CSP,
                prefersBorder: true,
              },
            },
          },
        ],
      };
    },
  );

  // Expose SOP Review Playbook over MCP Resource & Prompt for skill-capable clients
  server.registerResource(
    "Cymbal SOP Review Playbook",
    SKILL_RESOURCE_URI,
    {
      description:
        "Procedural SKILL.md playbook for prioritizing flagged SOP clauses, resolving cross-doc conflicts, and exporting controlled .docx revisions.",
      mimeType: "text/markdown",
    },
    async (): Promise<ReadResourceResult> => ({
      contents: [
        {
          uri: SKILL_RESOURCE_URI,
          mimeType: "text/markdown",
          text: SOP_REVIEW_PLAYBOOK_MARKDOWN,
        },
      ],
    }),
  );

  server.registerPrompt(
    "sop_review_playbook",
    {
      title: "SOP Review Playbook",
      description:
        "Load the Cymbal Coffee SOP review checklist and redline guidelines into the assistant context.",
    },
    async () => ({
      messages: [
        {
          role: "user",
          content: {
            type: "text",
            text: SOP_REVIEW_PLAYBOOK_MARKDOWN,
          },
        },
      ],
    }),
  );

  // ---- Additive A2UI v1.0 over MCP (a2ui:// resources + render_a2ui_surface tool) ----
  const A2UI_MIME = "application/a2ui+json";
  server.registerResource("Cymbal A2UI catalog v1", CATALOG_URI, { mimeType: A2UI_MIME, description: "Cymbal custom A2UI v1.0 catalog (MetricTile, StatusPill, BinGauge, ClauseSummaryRow)." }, async (): Promise<ReadResourceResult> => ({
    contents: [{ uri: CATALOG_URI, mimeType: A2UI_MIME, text: JSON.stringify(CYMBAL_CATALOG) }],
  }));
  for (const name of SURFACES) {
    server.registerResource(`A2UI surface ${name}`, RESOURCE_URIS[name], { mimeType: A2UI_MIME, description: `A2UI v1.0 surface: ${name}` }, async (): Promise<ReadResourceResult> => ({
      contents: [{ uri: RESOURCE_URIS[name], mimeType: A2UI_MIME, text: JSON.stringify(buildSurface(name)) }],
    }));
  }
  registerAppTool(
    server,
    "render_a2ui_surface",
    {
      title: "Render A2UI v1.0 Surface",
      description: "Returns an A2UI v1.0 surface (fleet_alerts, compliance_brief, quick_reorder) as an application/a2ui+json embedded resource plus text fallback.",
      inputSchema: z.object({
        surface: z.enum(SURFACES),
        storeId: z.string().optional(),
        documentId: z.string().optional(),
      }),
      annotations: READ_ONLY_ANNOTATIONS,
      _meta: { ui: { resourceUri: WORKBENCH_RESOURCE_URI }, "org.a2ui/ui": { specVersion: "1.0", catalogId: CYMBAL_CATALOG_ID } },
    },
    async (args: { surface: SurfaceName; storeId?: string; documentId?: string }): Promise<CallToolResult> => {
      const messages = buildSurface(args.surface, args);
      const uri = RESOURCE_URIS[args.surface];
      return {
        content: [
          { type: "text", text: `A2UI v1.0 surface '${args.surface}' (${messages.length} messages, catalog ${CYMBAL_CATALOG_ID}).` },
          { type: "resource", resource: { uri, mimeType: A2UI_MIME, text: JSON.stringify(messages) } },
        ],
        structuredContent: { tool_name: "render_a2ui_surface", summary: `A2UI v1.0 surface ${args.surface}`, a2ui: { specVersion: "1.0", resourceUri: uri, catalogId: CYMBAL_CATALOG_ID, messages } },
      } as CallToolResult;
    },
  );

  return server;
}

// Keep unused schema export available for test introspection if needed
export const SCHEMAS = {
  MARKET_ENUM,
  FLAG_ENUM,
  FLAG_FILTER_ENUM,
  TAB_ENUM,
  CHANNEL_ENUM,
  SUB_TAB_ENUM,
};
