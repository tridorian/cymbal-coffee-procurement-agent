// SPDX-License-Identifier: Apache-2.0
/** Cymbal custom A2UI v1.0 catalog: 4 widgets paired with basic-catalog primitives. */
export const CYMBAL_CATALOG_ID = "https://cymbal.example/a2ui/catalogs/cymbal/v1";
export const BASIC_CATALOG_ID = "https://a2ui.org/specification/v1_0/catalogs/basic_catalog.json";

const dyn = (d: string) => ({ description: d, oneOf: [{ type: "string" }, { type: "number" }, { type: "object", properties: { "@path": { type: "string" } }, required: ["@path"] }] });

export const CYMBAL_CATALOG = {
  catalogId: CYMBAL_CATALOG_ID,
  title: "Cymbal Coffee operations widgets",
  extends: BASIC_CATALOG_ID,
  basicPrimitives: ["Column", "Row", "Card", "Text", "Button"],
  components: {
    MetricTile: { description: "KPI tile", properties: { label: dyn("Caption"), value: dyn("Big value"), tone: { enum: ["ok", "warn", "critical", "info"] } }, required: ["label", "value"] },
    StatusPill: { description: "Status chip", properties: { text: dyn("Label"), tone: { enum: ["ok", "warn", "critical", "info"] } }, required: ["text"] },
    BinGauge: { description: "Bin level bar", properties: { label: dyn("Item + store"), percent: dyn("0-100"), detail: dyn("Secondary text") }, required: ["label", "percent"] },
    ClauseSummaryRow: { description: "Compliance clause row", properties: { code: dyn("SOP + section"), title: dyn("Clause title"), flag: dyn("Flag label") }, required: ["code", "title"] },
  },
} as const;

export const CATALOG_WIDGETS = Object.keys(CYMBAL_CATALOG.components);
