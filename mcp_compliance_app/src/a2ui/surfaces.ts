// SPDX-License-Identifier: Apache-2.0
import { operationsStore } from "../data/operationsData.js";
import { complianceStore } from "../server/store.js";
import { CYMBAL_CATALOG_ID } from "./catalog.js";
import type { A2uiMessage, A2uiComponent } from "./processor.js";

export const SURFACES = ["fleet_alerts", "compliance_brief", "quick_reorder"] as const;
export type SurfaceName = (typeof SURFACES)[number];
export const RESOURCE_URIS: Record<SurfaceName, string> = {
  fleet_alerts: "a2ui://cymbal/fleet-alerts/v1",
  compliance_brief: "a2ui://cymbal/compliance-brief/v1",
  quick_reorder: "a2ui://cymbal/quick-reorder/v1",
};
export const CATALOG_URI = "a2ui://cymbal/catalog/v1";

const wrap = (id: string, components: A2uiComponent[], data: unknown): A2uiMessage[] => [
  { version: "v1.0", createSurface: { surfaceId: id, catalogId: CYMBAL_CATALOG_ID } },
  { version: "v1.0", updateComponents: { surfaceId: id, components } },
  { version: "v1.0", updateDataModel: { surfaceId: id, path: "/", value: data } },
];
const tone = (s: string) => (s === "CRITICAL" ? "critical" : s === "WARNING" ? "warn" : "ok");

export function buildSurface(name: SurfaceName, opts: { storeId?: string; documentId?: string } = {}): A2uiMessage[] {
  if (name === "fleet_alerts") {
    const bins = operationsStore.getInventoryStatus(opts.storeId, "ALL").filter((b) => b.status !== "HEALTHY").sort((a, b) => a.level_percent - b.level_percent).slice(0, 6);
    const stores = operationsStore.listStores();
    const comps: A2uiComponent[] = [
      { id: "root", component: "Card", children: ["col"] },
      { id: "col", component: "Column", children: ["title", "kpis", ...bins.map((_, i) => `bin${i}`)] },
      { id: "title", component: "Text", text: "Fleet alerts" },
      { id: "kpis", component: "Row", children: ["k1", "k2"] },
      { id: "k1", component: "MetricTile", label: "Stores", value: { "@path": "/stores" } },
      { id: "k2", component: "MetricTile", label: "Open alerts", value: { "@path": "/alerts" }, tone: "critical" },
      ...bins.map((_, i) => ({ id: `bin${i}`, component: "BinGauge", label: { "@path": `/bins/${i}/label` }, percent: { "@path": `/bins/${i}/percent` }, detail: { "@path": `/bins/${i}/detail` } })),
    ];
    return wrap("fleet_alerts", comps, { stores: stores.length, alerts: bins.length, bins: bins.map((b) => ({ label: `${b.item_name} · ${b.store_name}`, percent: b.level_percent, detail: `${b.status} · ~${b.hours_to_empty}h left`, tone: tone(b.status) })) });
  }
  if (name === "compliance_brief") {
    const st = complianceStore.getState();
    const clauses = st.clauses.filter((c) => c.flag_type !== "clean").slice(0, 4);
    const comps: A2uiComponent[] = [
      { id: "root", component: "Card", children: ["col"] },
      { id: "col", component: "Column", children: ["title", "pill", ...clauses.map((_, i) => `cl${i}`)] },
      { id: "title", component: "Text", text: "Compliance brief" },
      { id: "pill", component: "StatusPill", text: { "@path": "/headline" }, tone: "warn" },
      ...clauses.map((_, i) => ({ id: `cl${i}`, component: "ClauseSummaryRow", code: { "@path": `/clauses/${i}/code` }, title: { "@path": `/clauses/${i}/title` }, flag: { "@path": `/clauses/${i}/flag` } })),
    ];
    return wrap("compliance_brief", comps, { headline: `${st.kpis.open_flags} open flags`, clauses: clauses.map((c) => ({ code: `${c.sop_id} §${c.section_number}`, title: c.section_title, flag: c.flag_type })) });
  }
  const store = opts.storeId ?? "downtown-flagship";
  const bin = operationsStore.getInventoryStatus(store, "ALL").sort((a, b) => a.level_percent - b.level_percent)[0];
  const comps: A2uiComponent[] = [
    { id: "root", component: "Card", children: ["col"] },
    { id: "col", component: "Column", children: ["g", "btn"] },
    { id: "g", component: "BinGauge", label: { "@path": "/label" }, percent: { "@path": "/percent" }, detail: { "@path": "/detail" } },
    { id: "btn", component: "Button", label: "Reorder now", action: { event: { name: "submit_store_purchase_order", context: { store_id: store, sku: bin?.suggested_sku ?? "SUP-MILK-OAT-20L", quantity: 4, expedited: true } } } },
  ];
  return wrap("quick_reorder", comps, { label: `${bin?.item_name} · ${bin?.store_name}`, percent: bin?.level_percent ?? 0, detail: `${bin?.status} · ${bin?.unit_summary}` });
}
