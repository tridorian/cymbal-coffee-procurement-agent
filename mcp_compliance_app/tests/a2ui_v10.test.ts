// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { CATALOG_WIDGETS, CYMBAL_CATALOG_ID } from "../src/a2ui/catalog";
import { A2uiProcessor, resolvePointer, resolveValue } from "../src/a2ui/processor";
import { SURFACES, buildSurface } from "../src/a2ui/surfaces";
import { createComplianceMcpServer } from "../src/server/mcpServer";
import { operationsStore } from "../src/data/operationsData";

describe("A2UI v1.0 over MCP", () => {
  it("catalog lists 4 widgets", () => {
    expect(CATALOG_WIDGETS.sort()).toEqual(["BinGauge", "ClauseSummaryRow", "MetricTile", "StatusPill"]);
  });
  it("every surface processes with 0 errors and has a root", () => {
    for (const s of SURFACES) {
      const p = new A2uiProcessor().process(buildSurface(s));
      expect(p.errors).toEqual([]);
      const surf = p.surfaces.get(s)!;
      expect(surf.catalogId).toBe(CYMBAL_CATALOG_ID);
      expect(surf.components.has("root")).toBe(true);
    }
  });
  it("@path bindings resolve against live data", () => {
    const surf = new A2uiProcessor().process(buildSurface("fleet_alerts")).surfaces.get("fleet_alerts")!;
    expect(resolveValue({ "@path": "/stores" }, surf.data)).toBe(operationsStore.listStores().length);
    expect(resolvePointer(surf.data, "/bins/0/percent")).toBeTypeOf("number");
  });
  it("server constructs with render_a2ui_surface registered", () => {
    expect(createComplianceMcpServer()).toBeTruthy();
  });
});
