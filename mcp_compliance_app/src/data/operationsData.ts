// SPDX-License-Identifier: Apache-2.0
/**
 * Synthetic Cymbal Coffee Roasters store, inventory telemetry, supplier catalog,
 * and purchase-order store backing the 4 general Cymbal Coffee MCP tools.
 */

export interface CymbalStore {
  store_id: string;
  name: string;
  city: string;
  manager: string;
  status: "Operational" | "Attention Required";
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

const SEED_STORES: CymbalStore[] = [
  {
    store_id: "downtown-flagship",
    name: "Downtown Flagship",
    city: "San Francisco, CA",
    manager: "Sarah Chen",
    status: "Attention Required",
  },
  {
    store_id: "sfo-terminal-2",
    name: "SFO Terminal 2",
    city: "San Francisco, CA",
    manager: "Alex Kim",
    status: "Attention Required",
  },
  {
    store_id: "mission-roastery",
    name: "Mission Roastery",
    city: "San Francisco, CA",
    manager: "Jordan Patel",
    status: "Operational",
  },
  {
    store_id: "airport-express",
    name: "Airport Express",
    city: "Oakland, CA",
    manager: "Maya Lin",
    status: "Operational",
  },
];

const SEED_INVENTORY: StoreBinTelemetry[] = [
  {
    bin_id: "BIN-DT-01",
    store_id: "downtown-flagship",
    store_name: "Downtown Flagship",
    item_name: "Barista Oat Milk",
    category: "Milk",
    level_percent: 6.2,
    status: "CRITICAL",
    unit_summary: "1.2 L remaining (threshold 15%)",
  },
  {
    bin_id: "BIN-DT-02",
    store_id: "downtown-flagship",
    store_name: "Downtown Flagship",
    item_name: "Signature Espresso Beans",
    category: "Beans",
    level_percent: 14.7,
    status: "CRITICAL",
    unit_summary: "2.9 kg remaining (threshold 15%)",
  },
  {
    bin_id: "BIN-SFO-01",
    store_id: "sfo-terminal-2",
    store_name: "SFO Terminal 2",
    item_name: "Organic Dark Roast Beans",
    category: "Beans",
    level_percent: 14.1,
    status: "CRITICAL",
    unit_summary: "2.8 kg remaining (threshold 15%)",
  },
  {
    bin_id: "BIN-DT-03",
    store_id: "downtown-flagship",
    store_name: "Downtown Flagship",
    item_name: "Compostable Single-Serve Pods",
    category: "Packaging",
    level_percent: 23.0,
    status: "WARNING",
    unit_summary: "115 pods remaining (threshold 25%)",
  },
  {
    bin_id: "BIN-MR-01",
    store_id: "mission-roastery",
    store_name: "Mission Roastery",
    item_name: "Whole Milk Reserve",
    category: "Milk",
    level_percent: 88.5,
    status: "HEALTHY",
    unit_summary: "17.7 L remaining",
  },
  {
    bin_id: "BIN-AE-01",
    store_id: "airport-express",
    store_name: "Airport Express",
    item_name: "12-oz RTD Cold Brew Cans",
    category: "Packaging",
    level_percent: 76.0,
    status: "HEALTHY",
    unit_summary: "182 cans remaining",
  },
];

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
