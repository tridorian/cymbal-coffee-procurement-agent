// SPDX-License-Identifier: Apache-2.0
/**
 * Generates static synthetic Cymbal Coffee Roasters .docx SOP samples and
 * Cymbal_Requirements_Register.csv under mcp_compliance_app/samples/.
 */

import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { generateRecompiledDocx } from "../src/server/docxGenerator.js";
import { ComplianceStore } from "../src/server/store.js";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const SAMPLES_DIR = path.resolve(SCRIPT_DIR, "..", "samples");

function csvEscape(value: string): string {
  const normalized = value.replace(/\r?\n/g, " ");
  if (/[",]/.test(normalized)) {
    return `"${normalized.replace(/"/g, '""')}"`;
  }
  return normalized;
}

async function main(): Promise<void> {
  await fs.mkdir(SAMPLES_DIR, { recursive: true });
  const store = new ComplianceStore(null);
  const state = store.getState();

  for (const sop of state.sops) {
    const clauses = store.getClausesForSop(sop.sop_id);
    const { buffer, payload } = await generateRecompiledDocx({
      sop,
      clauses,
      definitions: state.definitions,
      auditLog: state.audit_log,
      stagedEdits: {},
      actor: sop.owner,
    });
    const outPath = path.join(SAMPLES_DIR, payload.filename);
    await fs.writeFile(outPath, buffer);
    console.log(
      `Generated ${payload.filename} (${buffer.byteLength} bytes, ${clauses.length} clauses)`,
    );
  }

  const header = [
    "Clause ID",
    "SOP ID",
    "Section",
    "Section Title",
    "Markets",
    "Product Category",
    "Materials",
    "External Source",
    "Confidence Score",
    "Flag Type",
    "Flag Reason",
    "Partner Clause IDs",
    "Test Methods",
    "Clause Text",
  ];

  const rows = state.clauses.map((c) =>
    [
      c.clause_id,
      c.sop_id,
      c.section_number,
      c.section_title,
      c.market_scope.join("; "),
      c.product_category,
      c.materials.join("; "),
      c.external_source,
      c.confidence_score.toFixed(2),
      c.flag_type,
      c.flag_reason,
      c.partner_clause_ids.join("; "),
      c.test_method_ids.join("; "),
      c.text,
    ]
      .map(csvEscape)
      .join(","),
  );

  const csvPath = path.join(SAMPLES_DIR, "Cymbal_Requirements_Register.csv");
  await fs.writeFile(csvPath, `${header.map(csvEscape).join(",")}\n${rows.join("\n")}\n`, "utf-8");
  console.log(
    `Generated Cymbal_Requirements_Register.csv (${state.clauses.length} clauses)`,
  );
}

main().catch((err) => {
  console.error("Failed to generate sample files:", err);
  process.exit(1);
});
