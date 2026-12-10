// SPDX-License-Identifier: Apache-2.0
/**
 * Synthetic Cymbal Coffee Roasters store, inventory telemetry, supplier catalog,
 * and purchase-order store backing the 4 general Cymbal Coffee MCP tools.
 *
 * The 5-store fleet (#101-#105), budgets, month-to-date spend, bin levels,
 * hourly burn rates and equipment telemetry mirror the seed values of the
 * Cymbal procurement agent database (app/database.py) so the MCP App and the
 * A2UI cards tell the same story.
 */

export interface EquipmentStatus {
  equipment_id: string;
  name: string;
  status: "OK" | "WARNING" | "FAULT";
  temp_celsius: number;
  note: string;
}

export interface CymbalStore {
  store_id: string;
  name: string;
  city: string;
  manager: string;
  status: "Operational" | "Attention Required";
  store_number: number;
  monthly_budget_usd: number;
  mtd_spend_usd: number;
  equipment: EquipmentStatus[];
}

export interface StoreBinTelemetry {
  bin_id: string;
  store_id: string;
  store_name: string;
  item_name: string;
  category: "Beans" | "Milk" | "Packaging";
  level_percent: number;
  status: "CRITICAL" | "WARNING" | "HEALTHY";
  unit_summary: string;
  temp_celsius: number;
  hourly_burn: number;
  burn_unit: string;
  hours_to_empty: number;
  suggested_sku: string;
}

export interface SupplierItem {
  sku: string;
  supplier_name: string;
  item_name: string;
  category: "Beans" | "Milk" | "Packaging";
  compliance_cert: string;
  lead_time_hours: number;
  unit_price_usd: number;
}

export interface StorePurchaseOrder {
  po_id: string;
  store_id: string;
  sku: string;
  item_name: string;
  quantity: number;
  expedited: boolean;
  status: "Submitted" | "Confirmed";
  created_at: string;
  created_by: string;
}

interface StoreSeed {
  store_id: string;
  name: string;
  number: number;
  manager: string;
  budget: number;
  mtd: number;
  equipment: EquipmentStatus[];
}

const SEED_STORES_RAW: StoreSeed[] = [
  {
    store_id: "downtown-flagship",
    name: "Downtown Flagship",
    number: 101,
    manager: "Sarah Jenkins",
    budget: 18500,
    mtd: 8420.5,
    equipment: [
      { equipment_id: "EQ-101-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 93.1, note: "Group head within spec" },
      { equipment_id: "EQ-101-GRN", name: "Espresso Grinder", status: "WARNING", temp_celsius: 41.5, note: "Burr temperature drift +4 C" },
      { equipment_id: "EQ-101-FRG", name: "Milk Fridge", status: "OK", temp_celsius: 3.8, note: "Cold chain intact" },
    ],
  },
  {
    store_id: "sfo-terminal-2",
    name: "SFO Terminal 2",
    number: 102,
    manager: "Alex Rivera",
    budget: 22000,
    mtd: 12650,
    equipment: [
      { equipment_id: "EQ-102-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 92.8, note: "Group head within spec" },
      { equipment_id: "EQ-102-GRN", name: "Espresso Grinder", status: "OK", temp_celsius: 37.2, note: "Nominal" },
      { equipment_id: "EQ-102-FRG", name: "Milk Fridge", status: "OK", temp_celsius: 3.6, note: "Cold chain intact" },
    ],
  },
  {
    store_id: "financial-district",
    name: "Financial District",
    number: 103,
    manager: "Marcus Chen",
    budget: 15000,
    mtd: 6890,
    equipment: [
      { equipment_id: "EQ-103-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 93.4, note: "Group head within spec" },
      { equipment_id: "EQ-103-GRN", name: "Espresso Grinder", status: "OK", temp_celsius: 36.8, note: "Nominal" },
      { equipment_id: "EQ-103-FRG", name: "Milk Fridge", status: "OK", temp_celsius: 3.5, note: "Cold chain intact" },
    ],
  },
  {
    store_id: "mission-roastery",
    name: "Mission District Roastery",
    number: 104,
    manager: "Elena Rostova",
    budget: 25000,
    mtd: 14120,
    equipment: [
      { equipment_id: "EQ-104-ROS", name: "Drum Roaster", status: "OK", temp_celsius: 201.0, note: "Profile nominal" },
      { equipment_id: "EQ-104-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 93.0, note: "Group head within spec" },
      { equipment_id: "EQ-104-FRG", name: "Milk Fridge", status: "OK", temp_celsius: 3.7, note: "Cold chain intact" },
    ],
  },
  {
    store_id: "union-square",
    name: "Union Square Cafe",
    number: 105,
    manager: "David Vance",
    budget: 17500,
    mtd: 7940,
    equipment: [
      { equipment_id: "EQ-105-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 92.9, note: "Group head within spec" },
      { equipment_id: "EQ-105-GRN", name: "Espresso Grinder", status: "OK", temp_celsius: 37.0, note: "Nominal" },
      { equipment_id: "EQ-105-FRG", name: "Milk Fridge", status: "OK", temp_celsius: 3.9, note: "Cold chain intact" },
    ],
  },
];

interface ItemSpec {
  key: string;
  name: string;
  category: "Beans" | "Milk" | "Packaging";
  capacity: number;
  unit: string;
  burn: number; // units per hour
  base_temp: number;
  sku: string;
}

const ITEM_CATALOG: Record<string, ItemSpec> = {
  oat: { key: "oat", name: "Barista Oat Milk", category: "Milk", capacity: 20, unit: "L", burn: 2.1, base_temp: 3.8, sku: "SUP-MILK-OAT-20L" },
  whole: { key: "whole", name: "Organic Whole Milk", category: "Milk", capacity: 25, unit: "L", burn: 2.5, base_temp: 3.5, sku: "SUP-MILK-OAT-20L" },
  espresso: { key: "espresso", name: "Signature Espresso Beans", category: "Beans", capacity: 20, unit: "kg", burn: 1.8, base_temp: 22.0, sku: "SUP-BEAN-ESP-10KG" },
  dark: { key: "dark", name: "Organic Dark Roast Beans", category: "Beans", capacity: 20, unit: "kg", burn: 1.2, base_temp: 21.5, sku: "SUP-BEAN-DRK-10KG" },
  pods: { key: "pods", name: "Compostable Single-Serve Pods", category: "Packaging", capacity: 500, unit: "pods", burn: 6, base_temp: 20.0, sku: "SUP-PKG-POD-500" },
};

// [item, level%, temp override]
const BIN_LAYOUT: Record<string, Array<[string, number, number?]>> = {
  "downtown-flagship": [
    ["oat", 6.2, 4.1],
    ["espresso", 14.7],
    ["pods", 23.0],
    ["dark", 82.0],
    ["whole", 71.4],
  ],
  "sfo-terminal-2": [
    ["dark", 14.1],
    ["oat", 52.3],
    ["espresso", 61.0],
    ["pods", 44.0],
  ],
  "financial-district": [
    ["espresso", 68.5],
    ["oat", 74.0],
    ["whole", 83.2],
    ["pods", 59.0],
  ],
  "mission-roastery": [
    ["whole", 88.5],
    ["dark", 91.0],
    ["espresso", 77.2],
    ["pods", 66.0],
  ],
  "union-square": [
    ["oat", 63.8],
    ["espresso", 54.1],
    ["dark", 70.6],
    ["pods", 48.0],
  ],
};

const BIN_PREFIX: Record<string, string> = {
  "downtown-flagship": "DT",
  "sfo-terminal-2": "SFO",
  "financial-district": "FD",
  "mission-roastery": "MR",
  "union-square": "US",
};

function binStatus(level: number, category: string): StoreBinTelemetry["status"] {
  if (level <= 15) return "CRITICAL";
  if (level <= (category === "Packaging" ? 25 : 30)) return "WARNING";
  return "HEALTHY";
}

function fmtQty(n: number): string {
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

function buildInventory(): StoreBinTelemetry[] {
  const out: StoreBinTelemetry[] = [];
  for (const store of SEED_STORES_RAW) {
    const layout = BIN_LAYOUT[store.store_id] ?? [];
    layout.forEach(([itemKey, level, tempOverride], idx) => {
      const spec = ITEM_CATALOG[itemKey];
      const status = binStatus(level, spec.category);
      const remaining = spec.unit === "pods" ? Math.round((level / 100) * spec.capacity) : Math.round(((level / 100) * spec.capacity) * 10) / 10;
      const threshold = status === "CRITICAL" ? 15 : spec.category === "Packaging" ? 25 : 30;
      const unit_summary =
        status === "HEALTHY"
          ? `${fmtQty(remaining)} ${spec.unit} remaining`
          : `${fmtQty(remaining)} ${spec.unit} remaining (threshold ${threshold}%)`;
      out.push({
        bin_id: `BIN-${BIN_PREFIX[store.store_id]}-${String(idx + 1).padStart(2, "0")}`,
        store_id: store.store_id,
        store_name: store.name,
        item_name: spec.name,
        category: spec.category,
        level_percent: level,
        status,
        unit_summary,
        temp_celsius: tempOverride ?? spec.base_temp,
        hourly_burn: spec.burn,
        burn_unit: spec.unit,
        hours_to_empty: Math.round((remaining / spec.burn) * 10) / 10,
        suggested_sku: spec.sku,
      });
    });
  }
  return out;
}

const SEED_INVENTORY: StoreBinTelemetry[] = buildInventory();

function buildStores(): CymbalStore[] {
  return SEED_STORES_RAW.map((s) => {
    const bins = SEED_INVENTORY.filter((b) => b.store_id === s.store_id);
    const attention =
      bins.some((b) => b.status !== "HEALTHY") ||
      s.equipment.some((e) => e.status !== "OK");
    return {
      store_id: s.store_id,
      name: s.name,
      city: "San Francisco, CA",
      manager: s.manager,
      status: attention ? "Attention Required" : "Operational",
      store_number: s.number,
      monthly_budget_usd: s.budget,
      mtd_spend_usd: s.mtd,
      equipment: s.equipment,
    };
  });
}

const SEED_STORES: CymbalStore[] = buildStores();

const SEED_SUPPLIERS: SupplierItem[] = [
  {
    sku: "SUP-MILK-OAT-20L",
    supplier_name: "Pacific Dairy & Plant Co.",
    item_name: "Barista Oat Milk (20 L Bag-in-Box)",
    category: "Milk",
    compliance_cert: "FDA 21 CFR 101; EU Allergen Cross-Contact Verified",
    lead_time_hours: 4,
    unit_price_usd: 38.5,
  },
  {
    sku: "SUP-BEAN-ESP-10KG",
    supplier_name: "Sierra Roast Collective",
    item_name: "Signature Espresso Beans (10 kg)",
    category: "Beans",
    compliance_cert: "USDA Organic; Lot Traceable",
    lead_time_hours: 12,
    unit_price_usd: 145.0,
  },
  {
    sku: "SUP-BEAN-DRK-10KG",
    supplier_name: "Sierra Roast Collective",
    item_name: "Organic Dark Roast Beans (10 kg)",
    category: "Beans",
    compliance_cert: "USDA Organic; EU 1169/2011",
    lead_time_hours: 12,
    unit_price_usd: 152.0,
  },
  {
    sku: "SUP-PKG-POD-500",
    supplier_name: "EcoBarrier Packaging Ltd.",
    item_name: "Compostable Coffee Pods (500-pack, Zero-PFAS)",
    category: "Packaging",
    compliance_cert: "EN 13432 Industrial & TUV OK Compost; EU PPWR 2026",
    lead_time_hours: 24,
    unit_price_usd: 89.0,
  },
];

export class OperationsStore {
  private purchaseOrders: StorePurchaseOrder[] = [];

  reset(): void {
    this.purchaseOrders = [];
  }

  listStores(cityFilter?: string): CymbalStore[] {
    if (!cityFilter) return [...SEED_STORES];
    const q = cityFilter.trim().toLowerCase();
    return SEED_STORES.filter(
      (s) => s.city.toLowerCase().includes(q) || s.name.toLowerCase().includes(q),
    );
  }

  getInventoryStatus(
    storeId?: string,
    statusFilter?: "CRITICAL" | "WARNING" | "HEALTHY" | "ALL",
  ): StoreBinTelemetry[] {
    return SEED_INVENTORY.filter((bin) => {
      if (storeId && storeId !== "all" && bin.store_id !== storeId) {
        return false;
      }
      if (statusFilter && statusFilter !== "ALL" && bin.status !== statusFilter) {
        return false;
      }
      return true;
    });
  }

  lookupSuppliers(
    query?: string,
    category?: "Beans" | "Milk" | "Packaging" | "ALL",
  ): SupplierItem[] {
    return SEED_SUPPLIERS.filter((item) => {
      if (category && category !== "ALL" && item.category !== category) {
        return false;
      }
      if (query && query.trim()) {
        const q = query.trim().toLowerCase();
        const hay = `${item.sku} ${item.supplier_name} ${item.item_name} ${item.compliance_cert}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  submitPurchaseOrder(args: {
    store_id: string;
    sku: string;
    quantity: number;
    expedited?: boolean;
    actor?: string;
  }): StorePurchaseOrder {
    const store = SEED_STORES.find((s) => s.store_id === args.store_id);
    if (!store) {
      throw new Error(`Unknown Cymbal Coffee store_id '${args.store_id}'.`);
    }
    const supplier = SEED_SUPPLIERS.find((s) => s.sku === args.sku);
    if (!supplier) {
      throw new Error(`Unknown supplier SKU '${args.sku}'.`);
    }
    const order: StorePurchaseOrder = {
      po_id: `PO-CYMBAL-${1001 + this.purchaseOrders.length}`,
      store_id: store.store_id,
      sku: supplier.sku,
      item_name: supplier.item_name,
      quantity: Math.max(1, Math.round(args.quantity)),
      expedited: Boolean(args.expedited ?? true),
      status: "Confirmed",
      created_at: new Date().toISOString(),
      created_by: args.actor ?? "Store Operations",
    };
    this.purchaseOrders.push(order);
    return order;
  }
}

export const operationsStore = new OperationsStore();
