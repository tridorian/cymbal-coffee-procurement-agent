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
  region: string;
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
  region: string;
  city?: string;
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
    region: "US West",
    number: 101,
    manager: "Peppermint Patty",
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
    region: "US West",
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
    region: "US West",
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
    region: "US West",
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
    region: "US West",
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
  {
    store_id: "toronto-king-west",
    name: "Toronto King West",
    region: "Canada & Northeast",
    city: "Toronto, ON",
    number: 201,
    manager: "Priya Nair",
    budget: 21000,
    mtd: 14280,
    equipment: [
      { equipment_id: "EQ-201-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 93.0, note: "Group head within spec" },
      { equipment_id: "EQ-201-FRG", name: "Oat Milk Chiller #2", status: "WARNING", temp_celsius: 6.4, note: "Compressor drift above 5.0 C cap (CGMP-2135-6.1)" },
    ],
  },
  {
    store_id: "montreal-old-port",
    name: "Montreal Old Port",
    region: "Canada & Northeast",
    city: "Montreal, QC",
    number: 202,
    manager: "Marc-Andre Pelletier",
    budget: 17500,
    mtd: 11900,
    equipment: [
      { equipment_id: "EQ-202-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 93.2, note: "Nominal" },
    ],
  },
  {
    store_id: "nyc-soho-flagship",
    name: "NYC SoHo Flagship",
    region: "Canada & Northeast",
    city: "New York, NY",
    number: 203,
    manager: "Jordan Ellis",
    budget: 26000,
    mtd: 21840,
    equipment: [
      { equipment_id: "EQ-203-GRN", name: "Mazzer Burr Grinder #1", status: "FAULT", temp_celsius: 46.2, note: "RPM drop -18% under rush load (CSOP-3010-4.3)" },
    ],
  },
  {
    store_id: "chicago-loop",
    name: "Chicago Loop",
    region: "US Central",
    city: "Chicago, IL",
    number: 301,
    manager: "Devon Brooks",
    budget: 19500,
    mtd: 13650,
    equipment: [
      { equipment_id: "EQ-301-WND", name: "Steam Wand Assembly #3", status: "WARNING", temp_celsius: 99.5, note: "Articulation seal wear (CSOP-3010-4.4)" },
    ],
  },
  {
    store_id: "austin-domain",
    name: "Austin Domain",
    region: "US Central",
    city: "Austin, TX",
    number: 302,
    manager: "Sofia Alvarez",
    budget: 18000,
    mtd: 10440,
    equipment: [
      { equipment_id: "EQ-302-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 93.0, note: "Nominal" },
    ],
  },
  {
    store_id: "mexico-city-roma",
    name: "Mexico City Roma",
    region: "LATAM",
    city: "Mexico City, MX",
    number: 401,
    manager: "Mateo Cruz",
    budget: 16500,
    mtd: 12705,
    equipment: [
      { equipment_id: "EQ-401-FIL", name: "RO Water Filtration Skid", status: "WARNING", temp_celsius: 19.2, note: "TDS 134 ppm near 140 ppm limit (CGMP-2135-6.1)" },
    ],
  },
  {
    store_id: "bogota-zona-t",
    name: "Bogota Zona T",
    region: "LATAM",
    city: "Bogota, CO",
    number: 402,
    manager: "Camila Rojas",
    budget: 15000,
    mtd: 9600,
    equipment: [
      { equipment_id: "EQ-402-ESP", name: "Espresso Machine", status: "OK", temp_celsius: 92.7, note: "Nominal" },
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
      region: s.region,
      city: s.city ?? "San Francisco, CA",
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

export interface EquipmentSopMapping {
  clause_id: string;
  sop_id: string;
  title: string;
  asset_type: string;
  check_summary: string;
}

export interface CymbalSkillRecord {
  skill_id: string;
  name: string;
  version: string;
  description: string;
  markdown: string;
  changelog: Array<{ version: string; reason: string; added_rule: string; updated_at: string }>;
}

export const EQUIPMENT_SOP_MAPPINGS: EquipmentSopMapping[] = [
  {
    clause_id: "CSOP-3010-4.3",
    sop_id: "CSOP-3010",
    title: "Bean Hopper Finger Guard Over Grinder Burrs",
    asset_type: "Commercial Grinder / Hopper Sensor",
    check_summary: "Lock out grinder power, verify hopper finger guard and thermal cutoff before clearing burr jam.",
  },
  {
    clause_id: "CSOP-3010-4.4",
    sop_id: "CSOP-3010",
    title: "Steam-Wand Articulation & Hand Clearance Envelope",
    asset_type: "Steam Wand Assembly",
    check_summary: "Verify 25 mm clearance envelope, inspect articulation O-ring, and run pressure purge test.",
  },
  {
    clause_id: "CSOP-3030-3.4",
    sop_id: "CSOP-3030",
    title: "Countertop Brewer Drip-Tray & Steam Bezel Edges",
    asset_type: "Countertop Brewer / First Roast QA",
    check_summary: "Inspect drip-tray edges and steam bezel tolerances before store barista QA sign-off.",
  },
  {
    clause_id: "CSOP-3120-5.2",
    sop_id: "CSOP-3120",
    title: "Countertop Brewer 10-Degree Tilt & Tip-Over Stability",
    asset_type: "Commercial Espresso & Brewer Install",
    check_summary: "Verify 10-degree tilt stability and counter anchoring during store equipment installation.",
  },
  {
    clause_id: "CSOP-3549-4.3",
    sop_id: "CSOP-3549",
    title: "Pressurized Steam-Wand Purge Warning & Auto-Shutoff",
    asset_type: "Espresso Boiler Line",
    check_summary: "Confirm boiler relief valve <= 1.15 bar and pressurized purge auto-shutoff warning label.",
  },
  {
    clause_id: "CGMP-2135-6.1",
    sop_id: "CGMP-2135",
    title: "Aseptic Factory Qualification & Water Filtration Baseline",
    asset_type: "Cold-Chain Chiller & RO Water Filtration",
    check_summary: "Maintain refrigerated milk/concentrate <= 5.0 C and RO water TDS within food-safety baseline.",
  },
];

const INITIAL_CYMBAL_SKILLS: CymbalSkillRecord[] = [
  {
    skill_id: "cymbal-equipment-sop-triage",
    name: "cymbal-equipment-sop-triage",
    version: "1.0.0",
    description: "Triage equipment anomalies, quantify lost-cup revenue, and verify Equipment SOPs before tech dispatch.",
    markdown:
      "# Cymbal Equipment & Cold-Chain SOP Triage\n\n" +
      "1. Check open maintenance ticket and lost-cup revenue/day.\n" +
      "2. Map asset to governing SOP (CSOP-3010-4.3 grinder, CSOP-3010-4.4 steam wand, CSOP-3549-4.3 boiler, CGMP-2135-6.1 chiller/RO).\n" +
      "3. Cite the SOP clause ID in technician dispatch notes.",
    changelog: [],
  },
  {
    skill_id: "cymbal-expedite-margin-guard",
    name: "cymbal-expedite-margin-guard",
    version: "1.0.0",
    description: "Check supplier SLA %, expedite surcharge $, and regional MTD budget before approving rush POs.",
    markdown:
      "# Cymbal Expedite & Supplier Margin Guard\n\n" +
      "1. Verify vendor on-time SLA vs 95% target.\n" +
      "2. Check regional MTD spend % before approving expedited courier fees.\n" +
      "3. Recommend split bridge order if expedite > $1,500/mo.",
    changelog: [],
  },
  {
    skill_id: "cymbal-onboarding-qa-gate",
    name: "cymbal-onboarding-qa-gate",
    version: "1.0.0",
    description: "Verify 4-stage franchise store onboarding and equipment/cold-chain SOP QA gates before go-live.",
    markdown:
      "# Cymbal Store Onboarding & Equipment QA Gate\n\n" +
      "1. IoT Kit Staging (CGMP-2135-6.1)\n2. Espresso Install (CSOP-3120-5.2)\n" +
      "3. First Roast Shipment (CSOP-3030-3.4)\n4. Barista & SOP QA (CSOP-3010-4.4)",
    changelog: [],
  },
];

export class OperationsStore {
  private purchaseOrders: StorePurchaseOrder[] = [];
  private skills: CymbalSkillRecord[] = INITIAL_CYMBAL_SKILLS.map((s) => ({
    ...s,
    changelog: [...s.changelog],
  }));

  reset(): void {
    this.purchaseOrders = [];
    this.skills = INITIAL_CYMBAL_SKILLS.map((s) => ({
      ...s,
      changelog: [...s.changelog],
    }));
  }

  lookupEquipmentSop(query?: string): EquipmentSopMapping[] {
    const q = (query ?? "").trim().toLowerCase();
    if (!q || q === "all") return [...EQUIPMENT_SOP_MAPPINGS];
    const hits = EQUIPMENT_SOP_MAPPINGS.filter((m) =>
      `${m.clause_id} ${m.sop_id} ${m.title} ${m.asset_type} ${m.check_summary}`
        .toLowerCase()
        .includes(q),
    );
    return hits.length > 0 ? hits : [...EQUIPMENT_SOP_MAPPINGS];
  }

  getFleetOperationsBrief(region?: string) {
    const q = (region ?? "").trim().toLowerCase();
    const stores = q && q !== "all"
      ? SEED_STORES.filter((s) => s.region.toLowerCase().includes(q))
      : SEED_STORES;
    const totalBudget = stores.reduce((acc, s) => acc + s.monthly_budget_usd, 0);
    const totalMtd = stores.reduce((acc, s) => acc + s.mtd_spend_usd, 0);
    return {
      company: "Cymbal Coffee Roasters",
      network_scope: "650+ Coffee-as-a-Service shops (12 regional hubs across 4 regions)",
      hub_count: stores.length,
      total_budget_usd: totalBudget,
      total_mtd_usd: totalMtd,
      stores,
      equipment_sops: EQUIPMENT_SOP_MAPPINGS,
    };
  }

  checkOnboardingCompliance(rolloutStore?: string) {
    return {
      store: rolloutStore ?? "Toronto Harbourfront (#204)",
      status: "READY_FOR_QA_SIGN_OFF",
      required_sops: EQUIPMENT_SOP_MAPPINGS.filter((m) =>
        ["CGMP-2135-6.1", "CSOP-3120-5.2", "CSOP-3030-3.4", "CSOP-3010-4.4"].includes(
          m.clause_id,
        ),
      ),
    };
  }

  listSkills(): CymbalSkillRecord[] {
    return this.skills.map((s) => ({ ...s, changelog: [...s.changelog] }));
  }

  getSkill(skillId: string): CymbalSkillRecord | undefined {
    return this.skills.find((s) => s.skill_id === skillId || s.name === skillId);
  }

  updateSkill(skillId: string, addedRule: string, reason: string): CymbalSkillRecord {
    const skill = this.getSkill(skillId);
    if (!skill) {
      throw new Error(`Unknown skill '${skillId}'.`);
    }
    const parts = skill.version.split(".").map((n) => Number.parseInt(n, 10) || 0);
    const nextVersion = `${parts[0] ?? 1}.${(parts[1] ?? 0) + 1}.0`;
    skill.version = nextVersion;
    skill.markdown = `${skill.markdown}\n- [v${nextVersion}] ${addedRule}`;
    skill.changelog.push({
      version: nextVersion,
      reason,
      added_rule: addedRule,
      updated_at: new Date().toISOString(),
    });
    return { ...skill, changelog: [...skill.changelog] };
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
