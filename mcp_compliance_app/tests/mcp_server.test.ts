// SPDX-License-Identifier: Apache-2.0
/**
 * End-to-end Vitest suite for the Cymbal Coffee Roasters Compliance & Packaging
 * Workbench MCP App Server (StreamableHTTP JSON-RPC, SEP-1865 UI Resource + CSP,
 * tool annotations, redline staging, partner cascade, audit trail, and live .docx).
 */

import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import zlib from "node:zlib";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { RESOURCE_MIME_TYPE } from "@modelcontextprotocol/ext-apps/server";
import {
  TOOL_NAMES,
  type ToolPayload,
} from "../src/data/types.js";
import { createComplianceExpressApp } from "../src/server/index.js";
import { WORKBENCH_RESOURCE_URI } from "../src/server/mcpServer.js";
import { ComplianceStore } from "../src/server/store.js";
import { operationsStore } from "../src/data/operationsData.js";

interface JsonRpcResponse {
  jsonrpc: "2.0";
  id: number | string | null;
  result?: Record<string, unknown>;
  error?: { code: number; message: string };
}

/**
 * Minimal zero-dependency ZIP reader to verify genuine OOXML .docx entries
 * and extract `word/document.xml` for text assertions.
 */
function extractZipEntryText(zipBuffer: Buffer, targetFileName: string): string | null {
  // Verify PK\x03\x04 local file header signature
  if (
    zipBuffer.length < 4 ||
    zipBuffer[0] !== 0x50 ||
    zipBuffer[1] !== 0x4b ||
    zipBuffer[2] !== 0x03 ||
    zipBuffer[3] !== 0x04
  ) {
    return null;
  }

  // Locate End of Central Directory (EOCD) record (PK\x05\x06)
  let eocdOffset = -1;
  for (let i = zipBuffer.length - 22; i >= Math.max(0, zipBuffer.length - 65558); i -= 1) {
    if (
      zipBuffer[i] === 0x50 &&
      zipBuffer[i + 1] === 0x4b &&
      zipBuffer[i + 2] === 0x05 &&
      zipBuffer[i + 3] === 0x06
    ) {
      eocdOffset = i;
      break;
    }
  }
  if (eocdOffset === -1) return null;

  const centralDirSize = zipBuffer.readUInt32LE(eocdOffset + 12);
  const centralDirOffset = zipBuffer.readUInt32LE(eocdOffset + 16);

  let cursor = centralDirOffset;
  const end = centralDirOffset + centralDirSize;

  while (cursor < end) {
    if (zipBuffer.readUInt32LE(cursor) !== 0x02014b50) break;
    const compressionMethod = zipBuffer.readUInt16LE(cursor + 10);
    const compressedSize = zipBuffer.readUInt32LE(cursor + 20);
    const fileNameLen = zipBuffer.readUInt16LE(cursor + 28);
    const extraLen = zipBuffer.readUInt16LE(cursor + 30);
    const commentLen = zipBuffer.readUInt16LE(cursor + 32);
    const localHeaderOffset = zipBuffer.readUInt32LE(cursor + 42);
    const fileName = zipBuffer.toString("utf-8", cursor + 46, cursor + 46 + fileNameLen);

    if (fileName === targetFileName) {
      const localNameLen = zipBuffer.readUInt16LE(localHeaderOffset + 26);
      const localExtraLen = zipBuffer.readUInt16LE(localHeaderOffset + 28);
      const dataStart = localHeaderOffset + 30 + localNameLen + localExtraLen;
      const compressedData = zipBuffer.subarray(dataStart, dataStart + compressedSize);
      if (compressionMethod === 0) {
        return compressedData.toString("utf-8");
      }
      if (compressionMethod === 8) {
        return zlib.inflateRawSync(compressedData).toString("utf-8");
      }
      return null;
    }

    cursor += 46 + fileNameLen + extraLen + commentLen;
  }

  return null;
}

/**
 * Parses either JSON or SSE (`data: {...}`) responses returned by MCP StreamableHTTP.
 */
async function postMcpRpc(
  baseUrl: string,
  body: Record<string, unknown>,
  headers: Record<string, string> = {},
): Promise<{ status: number; json: JsonRpcResponse }> {
  const res = await fetch(`${baseUrl}/mcp`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      ...headers,
    },
    body: JSON.stringify(body),
  });

  const text = await res.text();
  const contentType = res.headers.get("content-type") ?? "";
  if (contentType.includes("text/event-stream")) {
    const dataLines = text
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trim())
      .filter(Boolean);
    const parsed = JSON.parse(dataLines[dataLines.length - 1] ?? "{}") as JsonRpcResponse;
    return { status: res.status, json: parsed };
  }

  return { status: res.status, json: JSON.parse(text) as JsonRpcResponse };
}

describe("Cymbal Coffee Compliance Workbench MCP Server", () => {
  let store: ComplianceStore;
  let httpServer: Server;
  let baseUrl: string;
  let rpcId = 1;

  beforeAll(async () => {
    process.env.DEMO_ALLOW_NO_OAUTH = "true";
    store = new ComplianceStore(null);
    const app = createComplianceExpressApp({ store, enableLocalPreview: true });

    await new Promise<void>((resolve) => {
      httpServer = app.listen(0, "127.0.0.1", () => resolve());
    });
    const addr = httpServer.address() as AddressInfo;
    baseUrl = `http://127.0.0.1:${addr.port}`;
  });

  afterAll(async () => {
    await new Promise<void>((resolve, reject) => {
      httpServer.close((err) => (err ? reject(err) : resolve()));
    });
  });

  beforeEach(() => {
    process.env.DEMO_ALLOW_NO_OAUTH = "true";
    store.resetDemoData({ actor: "Test Harness" });
  });

  it("serves GET /health with live SOP and clause counts", async () => {
    const res = await fetch(`${baseUrl}/health`);
    expect(res.status).toBe(200);
    const body = (await res.json()) as Record<string, unknown>;
    expect(body.status).toBe("healthy");
    expect(body.service).toBe("cymbal-compliance-mcp");
    expect(body.sopCount).toBe(7);
    expect(body.clauseCount).toBe(34);
    expect(body.openFlags).toBeGreaterThanOrEqual(12);
  });

  it("handles MCP JSON-RPC initialize and exposes all registered tools in tools/list", async () => {
    const init = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "initialize",
      params: {
        protocolVersion: "2025-03-26",
        capabilities: {},
        clientInfo: { name: "vitest-client", version: "1.0.0" },
      },
    });
    expect(init.status).toBe(200);
    expect(init.json.error).toBeUndefined();
    expect(init.json.result?.serverInfo).toMatchObject({
      name: "Cymbal Coffee Compliance & Packaging Workbench",
    });

    const listResp = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/list",
      params: {},
    });
    expect(listResp.status).toBe(200);

    const tools = (listResp.json.result?.tools ?? []) as Array<{
      name: string;
      annotations?: { readOnlyHint?: boolean; destructiveHint?: boolean };
      _meta?: { ui?: { resourceUri?: string; visibility?: string[] } };
    }>;

    const expectedTools = [...Object.values(TOOL_NAMES), "render_a2ui_surface"];
    expect(tools.map((t) => t.name).sort()).toEqual([...expectedTools].sort());
    const toolMap = new Map(tools.map((t) => [t.name, t]));

    const expectedReadOnly = [
      TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH,
      TOOL_NAMES.LIST_REVIEW_QUEUE,
      TOOL_NAMES.OPEN_SOP_DOCUMENT,
      TOOL_NAMES.ANALYZE_REGULATORY_IMPACT,
      TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER,
      TOOL_NAMES.PROPOSE_CLAUSE_EDIT,
      TOOL_NAMES.EXPORT_RECOMPILED_DOCX,
      TOOL_NAMES.GET_APP_STATE,
    ];

    for (const name of expectedReadOnly) {
      const t = toolMap.get(name);
      expect(t, `Tool ${name} should be registered`).toBeDefined();
      expect(t?.annotations?.readOnlyHint).toBe(true);
      expect(t?.annotations?.destructiveHint).toBe(false);
      expect(t?._meta?.ui?.resourceUri).toBe(WORKBENCH_RESOURCE_URI);
    }

    for (const name of [
      TOOL_NAMES.LIST_CYMBAL_STORES,
      TOOL_NAMES.GET_STORE_INVENTORY_STATUS,
      TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG,
    ]) {
      const t = toolMap.get(name);
      expect(t, `Operations tool ${name} should be registered`).toBeDefined();
      expect(t?.annotations?.readOnlyHint).toBe(true);
      expect(t?.annotations?.destructiveHint).toBe(false);
    }
    const submitPoTool = toolMap.get(TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER);
    expect(submitPoTool?.annotations?.readOnlyHint).toBe(false);

    const commitTool = toolMap.get(TOOL_NAMES.COMMIT_CLAUSE_REVISION);
    expect(commitTool?.annotations?.readOnlyHint).toBe(false);
    expect(commitTool?._meta?.ui?.resourceUri).toBe(WORKBENCH_RESOURCE_URI);

    const resetTool = toolMap.get(TOOL_NAMES.RESET_DEMO_DATA);
    expect(resetTool?._meta?.ui?.visibility).toEqual(["app"]);
  });

  it("serves ui://cymbal-compliance/workbench.html with MCP App MIME type and strict CSP on contents[]", async () => {
    const readResp = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "resources/read",
      params: { uri: WORKBENCH_RESOURCE_URI },
    });

    expect(readResp.status).toBe(200);
    const contents = (readResp.json.result?.contents ?? []) as Array<{
      uri: string;
      mimeType: string;
      text: string;
      _meta?: { ui?: { csp?: { connectDomains?: string[]; resourceDomains?: string[] } } };
    }>;

    expect(contents).toHaveLength(1);
    expect(contents[0].uri).toBe(WORKBENCH_RESOURCE_URI);
    expect(contents[0].mimeType).toBe(RESOURCE_MIME_TYPE);
    expect(contents[0].mimeType).toBe("text/html;profile=mcp-app");
    expect(contents[0].text.toLowerCase()).toContain("<!doctype html>");
    expect(contents[0]._meta?.ui?.csp).toEqual({
      connectDomains: [],
      resourceDomains: [],
    });
  });

  it("runs the full E2E compliance workflow: queue -> redline -> partner cascade commit -> audit -> valid .docx export", async () => {
    // 1. List Review Queue
    const queueRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.LIST_REVIEW_QUEUE,
        arguments: { flag_type: "all" },
      },
    });
    const queuePayload = queueRes.json.result?.structuredContent as ToolPayload;
    expect(queuePayload.queue_items?.length).toBeGreaterThanOrEqual(12);
    expect(queuePayload.queue_items?.[0].flag_type).toBe("cross_doc_conflict");

    // 2. Open CSOP-3510
    const openRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.OPEN_SOP_DOCUMENT,
        arguments: { sop_id: "CSOP-3510", clause_id: "CSOP-3510-4.4" },
      },
    });
    const openPayload = openRes.json.result?.structuredContent as ToolPayload;
    expect(openPayload.active_sop?.sop_id).toBe("CSOP-3510");
    expect(openPayload.active_sop?.revision).toBe("14.0");
    expect(openPayload.partner_clauses?.some((c) => c.clause_id === "CSOP-0000-2.2")).toBe(true);

    // 3. Stage non-destructive redline on CSOP-3510-4.4
    const updatedClauseText =
      "Single-serve Cymbal pods built with certified Compostable Barrier Film for EU+ markets shall display the harmonized EU PPWR 2026 sorting pictogram and EN 13432 certification ID verified per CTM-410 (>= 90% disintegration in 84 days, < 25 ppb TOF).";

    const stageRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.PROPOSE_CLAUSE_EDIT,
        arguments: {
          clause_id: "CSOP-3510-4.4",
          proposed_text: updatedClauseText,
          rationale: "EU PPWR 2026 compostable pod labeling & PFAS alignment",
          actor: "Elena Morales",
        },
      },
    });
    const stagePayload = stageRes.json.result?.structuredContent as ToolPayload;
    expect(stagePayload.staged_edit?.proposed_text).toBe(updatedClauseText);
    // Baseline SOP revision MUST NOT change during non-destructive staging
    expect(stagePayload.active_sop?.revision).toBe("14.0");

    // 4. Commit with partner-clause cascade (CSOP-3510-4.4 -> CSOP-0000-2.2)
    const commitRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.COMMIT_CLAUSE_REVISION,
        arguments: {
          clause_id: "CSOP-3510-4.4",
          actor: "Elena Morales",
          rationale: "Approved EU PPWR 2026 pod standard with Master Definitions sync",
          cascade_partner_clauses: true,
          partner_clause_ids: ["CSOP-0000-2.2"],
        },
      },
    });
    const commitPayload = commitRes.json.result?.structuredContent as ToolPayload;
    expect(commitPayload.active_sop?.revision).toBe("14.1");
    expect(commitPayload.audit_entry?.event_id).toMatch(/^AUD-2026-/);
    expect(commitPayload.audit_entry?.cascaded_clause_ids).toEqual(["CSOP-0000-2.2"]);
    expect(commitPayload.cascaded_entries).toHaveLength(1);

    const updatedMasterDefSop = commitPayload.state.sops.find((s) => s.sop_id === "CSOP-0000");
    expect(updatedMasterDefSop?.revision).toBe("0.25");
    const def002 = commitPayload.state.definitions.find((d) => d.term_id === "DEF-002");
    expect(def002?.status).toBe("Aligned");

    // 5. Export live recompiled .docx and verify real OOXML ZIP contents
    const exportRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.EXPORT_RECOMPILED_DOCX,
        arguments: { sop_id: "CSOP-3510", actor: "Elena Morales" },
      },
    });
    const exportPayload = exportRes.json.result?.structuredContent as ToolPayload;
    const docxExport = exportPayload.docx_export!;
    expect(docxExport.filename).toBe("CSOP-3510_Rev_14_1.docx");
    expect(docxExport.byte_length).toBeGreaterThan(5000);

    const zipBuf = Buffer.from(docxExport.base64_docx, "base64");
    expect(zipBuf.subarray(0, 4).toString("hex")).toBe("504b0304");

    const documentXml = extractZipEntryText(zipBuf, "word/document.xml");
    expect(documentXml).not.toBeNull();
    expect(documentXml).toContain("CSOP-3510");
    expect(documentXml).toContain("Rev 14.1");
    expect(documentXml).toContain("harmonized EU PPWR 2026 sorting pictogram");
    expect(documentXml).toContain("Appendix A. Live Revision History");
  });

  it("analyzes regulatory packets + custom policy text, polls get_app_state, and searches the register", async () => {
    // Seeded packet analysis
    const impactRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.ANALYZE_REGULATORY_IMPACT,
        arguments: { packet_id: "RET-CLUBMART-42" },
      },
    });
    const impactPayload = impactRes.json.result?.structuredContent as ToolPayload;
    expect(impactPayload.impact_job?.status).toBe("completed");
    expect(impactPayload.impact_job?.impacts.length).toBe(3);

    // Poll get_app_state with job_id
    const pollRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.GET_APP_STATE,
        arguments: { job_id: impactPayload.impact_job?.job_id },
      },
    });
    const pollPayload = pollRes.json.result?.structuredContent as ToolPayload;
    expect(pollPayload.impact_job?.job_id).toBe(impactPayload.impact_job?.job_id);

    // Custom policy paste analysis
    const customRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.ANALYZE_REGULATORY_IMPACT,
        arguments: {
          policy_title: "Japan RTD Cold-Brew Allergen Update",
          policy_text: "All RTD oat-milk and cold-brew aluminum cans sold in Japan must bold allergens and maintain >= 7:1 contrast.",
          channel: "regulation",
        },
      },
    });
    const customPayload = customRes.json.result?.structuredContent as ToolPayload;
    expect(customPayload.impact_job?.impacts.length).toBeGreaterThan(0);

    // Register search for missing sources ("??")
    const searchRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER,
        arguments: { flag_type: "missing_source" },
      },
    });
    const searchPayload = searchRes.json.result?.structuredContent as ToolPayload;
    expect(searchPayload.search_results?.clauses.length).toBe(3);
    expect(
      searchPayload.search_results?.clauses.every((c) => c.external_source === "??"),
    ).toBe(true);
  });

  it("enforces Layer 2 OAuth when DEMO_ALLOW_NO_OAUTH=false and resets cleanly via reset_demo_data", async () => {
    process.env.DEMO_ALLOW_NO_OAUTH = "false";
    const blocked = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/list",
      params: {},
    });
    expect(blocked.status).toBe(401);

    process.env.DEMO_ALLOW_NO_OAUTH = "true";
    const resetRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.RESET_DEMO_DATA,
        arguments: { actor: "Elena Morales" },
      },
    });
    expect(resetRes.status).toBe(200);
    const resetPayload = resetRes.json.result?.structuredContent as ToolPayload;
    expect(resetPayload.state.kpis.open_flags).toBe(15);
    expect(
      resetPayload.state.sops.find((s) => s.sop_id === "CSOP-3510")?.revision,
    ).toBe("14.0");
  });

  it("supports general Cymbal Coffee store, inventory telemetry, supplier lookup, and PO tools", async () => {
    const storesRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: { name: TOOL_NAMES.LIST_CYMBAL_STORES, arguments: {} },
    });
    expect(storesRes.status).toBe(200);
    const storesContent = storesRes.json.result?.structuredContent as ToolPayload;
    expect(storesContent.tool_name).toBe(TOOL_NAMES.LIST_CYMBAL_STORES);
    expect(storesContent.stores?.length).toBeGreaterThanOrEqual(4);

    const invRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.GET_STORE_INVENTORY_STATUS,
        arguments: { status: "CRITICAL" },
      },
    });
    expect(invRes.status).toBe(200);
    const invContent = invRes.json.result?.structuredContent as { bins?: Array<{ status: string }> };
    expect(invContent.bins?.length).toBeGreaterThanOrEqual(1);
    expect(invContent.bins?.every((b) => b.status === "CRITICAL")).toBe(true);

    const supRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG,
        arguments: { category: "Milk" },
      },
    });
    expect(supRes.status).toBe(200);
    const supContent = supRes.json.result?.structuredContent as { items?: Array<{ sku: string }> };
    expect(supContent.items?.[0]?.sku).toBe("SUP-MILK-OAT-20L");

    const poRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER,
        arguments: {
          store_id: "downtown-flagship",
          sku: "SUP-MILK-OAT-20L",
          quantity: 4,
        },
      },
    });
    expect(poRes.status).toBe(200);
    const poContent = poRes.json.result?.structuredContent as { order?: { po_id: string; status: string } };
    expect(poContent.order?.po_id).toMatch(/^PO-CYMBAL-/);
    expect(poContent.order?.status).toBe("Confirmed");

    // Verify regional hubs, Equipment SOP lookup, and Skills over MCP live patch
    expect(storesContent.stores?.length).toBe(operationsStore.listStores().length);
    expect(new Set(storesContent.stores?.map((s) => s.region)).size).toBeGreaterThanOrEqual(4);

    const sopRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: { name: TOOL_NAMES.LOOKUP_EQUIPMENT_SOP, arguments: { query: "grinder" } },
    });
    expect(sopRes.status).toBe(200);
    const sopContent = sopRes.json.result?.structuredContent as { equipment_sops?: Array<{ clause_id: string }> };
    expect(sopContent.equipment_sops?.[0]?.clause_id).toBe("CSOP-3010-4.3");

    const briefRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: { name: TOOL_NAMES.GET_FLEET_OPERATIONS_BRIEF, arguments: { region: "Canada" } },
    });
    expect(briefRes.status).toBe(200);
    const briefContent = briefRes.json.result?.structuredContent as { brief?: { hub_count: number } };
    expect(briefContent.brief?.hub_count).toBe(3);

    const skillPatchRes = await postMcpRpc(baseUrl, {
      jsonrpc: "2.0",
      id: rpcId++,
      method: "tools/call",
      params: {
        name: TOOL_NAMES.UPDATE_CYMBAL_SKILL,
        arguments: {
          skill_id: "cymbal-equipment-sop-triage",
          added_rule: "Always require CSOP-3010-4.3 lockout photo before clearing burr jam.",
          reason: "Agent missed lockout step on PM-102.",
        },
      },
    });
    expect(skillPatchRes.status).toBe(200);
    const skillPatchContent = skillPatchRes.json.result?.structuredContent as { skill?: { version: string } };
    expect(skillPatchContent.skill?.version).toBe("1.1.0");
  });
});
