// SPDX-License-Identifier: Apache-2.0
/**
 * Live Microsoft Word (.docx) SOP Recompiler using the MIT-licensed `docx` package.
 * Builds a genuine, valid OOXML .docx buffer straight from the live Clause DB.
 */

import crypto from "node:crypto";
import {
  AlignmentType,
  BorderStyle,
  Document,
  Footer,
  Header,
  HeadingLevel,
  Packer,
  PageNumber,
  Paragraph,
  ShadingType,
  Table,
  TableCell,
  TableRow,
  TextRun,
  WidthType,
} from "docx";
import type {
  AuditLogEntry,
  ComplianceClause,
  DocxExportPayload,
  MasterDefinition,
  SopDocument,
  StagedEdit,
} from "../data/types.js";

const CANOPY_HEX = "1C3C2C";
const MINT_TINT_HEX = "EEF4F0";
const BORDER_HEX = "CBD5CE";
const MUTED_HEX = "4B5563";

function makeCell(
  text: string,
  options: {
    bold?: boolean;
    fill?: string;
    color?: string;
    widthPct?: number;
  } = {},
): TableCell {
  return new TableCell({
    width: options.widthPct
      ? { size: options.widthPct, type: WidthType.PERCENTAGE }
      : undefined,
    shading: options.fill
      ? { fill: options.fill, type: ShadingType.CLEAR, color: "auto" }
      : undefined,
    margins: { top: 100, bottom: 100, left: 140, right: 140 },
    children: [
      new Paragraph({
        children: [
          new TextRun({
            text,
            bold: options.bold ?? false,
            color: options.color ?? "1F2937",
            size: 19,
            font: "Calibri",
          }),
        ],
      }),
    ],
  });
}

function buildHeaderMetadataTable(sop: SopDocument): Table {
  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    borders: {
      top: { style: BorderStyle.SINGLE, size: 6, color: CANOPY_HEX },
      bottom: { style: BorderStyle.SINGLE, size: 6, color: CANOPY_HEX },
      left: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      right: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      insideHorizontal: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      insideVertical: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
    },
    rows: [
      new TableRow({
        children: [
          makeCell("DOCUMENT ID", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 22 }),
          makeCell(sop.sop_id, { bold: true, fill: MINT_TINT_HEX, widthPct: 28 }),
          makeCell("REVISION", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 20 }),
          makeCell(`Rev ${sop.revision} (${sop.status})`, {
            bold: true,
            fill: MINT_TINT_HEX,
            widthPct: 30,
          }),
        ],
      }),
      new TableRow({
        children: [
          makeCell("TITLE", { bold: true, fill: MINT_TINT_HEX }),
          makeCell(sop.title, { bold: true }),
          makeCell("EFFECTIVE DATE", { bold: true, fill: MINT_TINT_HEX }),
          makeCell(sop.effective_date),
        ],
      }),
      new TableRow({
        children: [
          makeCell("DOCUMENT OWNER", { bold: true, fill: MINT_TINT_HEX }),
          makeCell(`${sop.owner} (${sop.department})`),
          makeCell("PARTNER SOPS", { bold: true, fill: MINT_TINT_HEX }),
          makeCell(sop.partner_sop_ids.join(", ") || "None"),
        ],
      }),
    ],
  });
}

function buildSpecTable(sop: SopDocument): Table {
  const headerRow = new TableRow({
    tableHeader: true,
    children: [
      makeCell("Parameter", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 24 }),
      makeCell("Pass / Fail Threshold", {
        bold: true,
        fill: CANOPY_HEX,
        color: "FFFFFF",
        widthPct: 28,
      }),
      makeCell("Markets", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 14 }),
      makeCell("Test Method", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 12 }),
      makeCell("Notes", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 22 }),
    ],
  });

  const dataRows = sop.spec_table.map(
    (row, idx) =>
      new TableRow({
        children: [
          makeCell(row.parameter, {
            bold: true,
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
          makeCell(row.threshold, {
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
          makeCell(row.markets, {
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
          makeCell(row.test_method, {
            bold: true,
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
          makeCell(row.notes, {
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
        ],
      }),
  );

  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    borders: {
      top: { style: BorderStyle.SINGLE, size: 6, color: CANOPY_HEX },
      bottom: { style: BorderStyle.SINGLE, size: 6, color: CANOPY_HEX },
      left: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      right: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      insideHorizontal: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      insideVertical: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
    },
    rows: [headerRow, ...dataRows],
  });
}

function buildRevisionHistoryTable(
  sop: SopDocument,
  sopAuditEntries: AuditLogEntry[],
): Table {
  const headerRow = new TableRow({
    tableHeader: true,
    children: [
      makeCell("Rev", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 10 }),
      makeCell("Date", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 16 }),
      makeCell("Actor / Author", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 20 }),
      makeCell("Clauses", { bold: true, fill: CANOPY_HEX, color: "FFFFFF", widthPct: 18 }),
      makeCell("Summary & Rationale", {
        bold: true,
        fill: CANOPY_HEX,
        color: "FFFFFF",
        widthPct: 36,
      }),
    ],
  });

  const rows: TableRow[] = sop.revision_history.map(
    (rec, idx) =>
      new TableRow({
        children: [
          makeCell(rec.revision, {
            bold: true,
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
          makeCell(rec.date, { fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined }),
          makeCell(rec.author, { fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined }),
          makeCell(rec.clause_ids.join(", "), {
            fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined,
          }),
          makeCell(rec.summary, { fill: idx % 2 === 1 ? MINT_TINT_HEX : undefined }),
        ],
      }),
  );

  if (rows.length === 0 && sopAuditEntries.length > 0) {
    for (const entry of sopAuditEntries.slice(0, 5)) {
      rows.push(
        new TableRow({
          children: [
            makeCell(entry.new_revision ?? sop.revision, { bold: true }),
            makeCell(entry.timestamp.slice(0, 10)),
            makeCell(entry.actor),
            makeCell(entry.clause_id),
            makeCell(entry.rationale),
          ],
        }),
      );
    }
  }

  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    borders: {
      top: { style: BorderStyle.SINGLE, size: 6, color: CANOPY_HEX },
      bottom: { style: BorderStyle.SINGLE, size: 6, color: CANOPY_HEX },
      left: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      right: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      insideHorizontal: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
      insideVertical: { style: BorderStyle.SINGLE, size: 4, color: BORDER_HEX },
    },
    rows: [headerRow, ...rows],
  });
}

export async function generateRecompiledDocx(params: {
  sop: SopDocument;
  clauses: ComplianceClause[];
  definitions: MasterDefinition[];
  auditLog: AuditLogEntry[];
  stagedEdits: Record<string, StagedEdit>;
  actor: string;
}): Promise<{ buffer: Buffer; payload: DocxExportPayload }> {
  const { sop, clauses, definitions, auditLog, stagedEdits, actor } = params;
  const generatedAt = new Date().toISOString();

  const relevantDefs = definitions.filter((d) =>
    d.where_used.includes(sop.sop_id),
  );
  const sopAuditEntries = auditLog.filter((a) => a.sop_id === sop.sop_id);
  const approvedChangesCount = sopAuditEntries.filter(
    (a) => a.action === "commit_clause_revision",
  ).length;

  const children: Array<Paragraph | Table> = [
    new Paragraph({
      alignment: AlignmentType.LEFT,
      spacing: { after: 120 },
      children: [
        new TextRun({
          text: "CYMBAL COFFEE ROASTERS — GLOBAL QUALITY & PACKAGING STANDARDS",
          bold: true,
          color: CANOPY_HEX,
          size: 22,
          font: "Calibri",
        }),
      ],
    }),
    new Paragraph({
      heading: HeadingLevel.TITLE,
      spacing: { after: 200 },
      children: [
        new TextRun({
          text: `${sop.sop_id}: ${sop.title}`,
          bold: true,
          color: "111827",
          size: 32,
          font: "Calibri",
        }),
      ],
    }),
    buildHeaderMetadataTable(sop),

    // Section 1: Scope & Exemptions
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      spacing: { before: 280, after: 100 },
      children: [
        new TextRun({
          text: "1. Scope & Exemptions",
          bold: true,
          color: CANOPY_HEX,
          size: 26,
          font: "Calibri",
        }),
      ],
    }),
    new Paragraph({
      spacing: { after: 120 },
      children: [
        new TextRun({
          text: sop.scope,
          size: 21,
          font: "Calibri",
        }),
      ],
    }),
    new Paragraph({
      spacing: { after: 60 },
      children: [
        new TextRun({
          text: "Exemptions:",
          bold: true,
          size: 21,
          font: "Calibri",
        }),
      ],
    }),
    ...sop.exemptions.map(
      (ex) =>
        new Paragraph({
          bullet: { level: 0 },
          spacing: { after: 60 },
          children: [
            new TextRun({
              text: ex,
              size: 20,
              font: "Calibri",
            }),
          ],
        }),
    ),

    // Section 2: Master Definitions
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      spacing: { before: 260, after: 100 },
      children: [
        new TextRun({
          text: "2. Applicable Master Definitions (CSOP-0000)",
          bold: true,
          color: CANOPY_HEX,
          size: 26,
          font: "Calibri",
        }),
      ],
    }),
    ...(relevantDefs.length > 0
      ? relevantDefs.map(
          (def) =>
            new Paragraph({
              spacing: { after: 90 },
              children: [
                new TextRun({
                  text: `${def.term}: `,
                  bold: true,
                  italics: true,
                  color: CANOPY_HEX,
                  size: 20,
                  font: "Calibri",
                }),
                new TextRun({
                  text: def.definition,
                  size: 20,
                  font: "Calibri",
                }),
              ],
            }),
        )
      : [
          new Paragraph({
            spacing: { after: 90 },
            children: [
              new TextRun({
                text: "Refer to CSOP-0000 (Master Definitions List) for all bold-italic controlled compliance terms.",
                italics: true,
                size: 20,
                font: "Calibri",
              }),
            ],
          }),
        ]),

    // Section 3: Requirements Clauses
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      spacing: { before: 260, after: 120 },
      children: [
        new TextRun({
          text: "3. Controlled Compliance Requirements",
          bold: true,
          color: CANOPY_HEX,
          size: 26,
          font: "Calibri",
        }),
      ],
    }),
  ];

  for (const clause of clauses) {
    const hasStaged = Boolean(stagedEdits[clause.clause_id]);
    children.push(
      new Paragraph({
        heading: HeadingLevel.HEADING_2,
        spacing: { before: 160, after: 60 },
        children: [
          new TextRun({
            text: `${clause.section_number} ${clause.section_title} [${clause.clause_id}]`,
            bold: true,
            color: "111827",
            size: 22,
            font: "Calibri",
          }),
        ],
      }),
      new Paragraph({
        spacing: { after: 60 },
        children: [
          new TextRun({
            text: clause.text,
            size: 21,
            font: "Calibri",
          }),
        ],
      }),
      new Paragraph({
        spacing: { after: 100 },
        children: [
          new TextRun({
            text: `Markets: ${clause.market_scope.join(", ")}  |  Category: ${clause.product_category}  |  Source: ${clause.external_source}  |  Tests: ${clause.test_method_ids.join(", ") || "N/A"}  |  Status: ${clause.flag_type === "clean" ? "Approved / Clean" : `Flagged (${clause.flag_type})`}${hasStaged ? " [Uncommitted Redline Pending]" : ""}`,
            size: 17,
            color: MUTED_HEX,
            italics: true,
            font: "Calibri",
          }),
        ],
      }),
    );
  }

  // Section 4: Spec Table
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      spacing: { before: 260, after: 120 },
      children: [
        new TextRun({
          text: "4. Quantitative Specification Thresholds",
          bold: true,
          color: CANOPY_HEX,
          size: 26,
          font: "Calibri",
        }),
      ],
    }),
    buildSpecTable(sop),

    // Appendix A: Live Revision History
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      spacing: { before: 280, after: 120 },
      children: [
        new TextRun({
          text: "Appendix A. Live Revision History & Governance Audit Trail",
          bold: true,
          color: CANOPY_HEX,
          size: 26,
          font: "Calibri",
        }),
      ],
    }),
    buildRevisionHistoryTable(sop, sopAuditEntries),
    new Paragraph({
      spacing: { before: 180 },
      children: [
        new TextRun({
          text: `Recompiled from Cymbal Coffee Compliance Clause DB on ${generatedAt} by ${actor}. Ready for controlled document vault upload.`,
          size: 18,
          italics: true,
          color: MUTED_HEX,
          font: "Calibri",
        }),
      ],
    }),
  );

  const doc = new Document({
    creator: "Cymbal Coffee Roasters Compliance Workbench",
    title: `${sop.sop_id} - ${sop.title} (Rev ${sop.revision})`,
    description: `Controlled compliance SOP recompiled from live Clause DB (${clauses.length} clauses).`,
    sections: [
      {
        headers: {
          default: new Header({
            children: [
              new Paragraph({
                alignment: AlignmentType.RIGHT,
                children: [
                  new TextRun({
                    text: `CYMBAL COFFEE ROASTERS  |  ${sop.sop_id} Rev ${sop.revision}`,
                    size: 17,
                    color: MUTED_HEX,
                    font: "Calibri",
                  }),
                ],
              }),
            ],
          }),
        },
        footers: {
          default: new Footer({
            children: [
              new Paragraph({
                alignment: AlignmentType.CENTER,
                children: [
                  new TextRun({
                    text: "Controlled Document — Generated from Live Cymbal Compliance Clause DB  |  Page ",
                    size: 17,
                    color: MUTED_HEX,
                    font: "Calibri",
                  }),
                  new TextRun({
                    children: [PageNumber.CURRENT],
                    size: 17,
                    color: MUTED_HEX,
                    font: "Calibri",
                  }),
                  new TextRun({
                    text: " of ",
                    size: 17,
                    color: MUTED_HEX,
                    font: "Calibri",
                  }),
                  new TextRun({
                    children: [PageNumber.TOTAL_PAGES],
                    size: 17,
                    color: MUTED_HEX,
                    font: "Calibri",
                  }),
                ],
              }),
            ],
          }),
        },
        children,
      },
    ],
  });

  const buffer = await Packer.toBuffer(doc);
  const sha256Prefix = crypto
    .createHash("sha256")
    .update(buffer)
    .digest("hex")
    .slice(0, 12)
    .toUpperCase();

  const safeRev = sop.revision.replace(/[^a-zA-Z0-9]+/g, "_");
  const filename = `${sop.sop_id}_Rev_${safeRev}.docx`;

  const payload: DocxExportPayload = {
    sop_id: sop.sop_id,
    sop_title: sop.title,
    revision: sop.revision,
    filename,
    mime_type:
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    byte_length: buffer.byteLength,
    base64_docx: buffer.toString("base64"),
    generated_at: generatedAt,
    generated_by: actor,
    included_clause_count: clauses.length,
    approved_changes_in_doc: approvedChangesCount,
    revision_certificate: {
      certificate_id: `CERT-${sop.sop_id}-${sha256Prefix.slice(0, 6)}`,
      sop_id: sop.sop_id,
      sop_title: sop.title,
      revision: sop.revision,
      sha256_prefix: sha256Prefix,
      summary: `Recompiled ${sop.sop_id} (${sop.title}) Rev ${sop.revision} with ${clauses.length} structured clauses and ${approvedChangesCount} recorded revision(s).`,
      generated_at: generatedAt,
      generated_by: actor,
      recent_audit_entries: sopAuditEntries.slice(0, 5),
    },
  };

  return { buffer, payload };
}
