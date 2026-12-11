// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  TOOL_NAMES,
  type CymbalStoreInfo,
  type StoreBinTelemetryInfo,
  type StorePurchaseOrderInfo,
  type ToolName,
  type ToolPayload,
  type WorkbenchTab,
} from "../../data/types";

export interface FleetOperationsViewProps {
  invokeTool: (name: ToolName, args: Record<string, unknown>) => Promise<ToolPayload | null>;
  initialStoreId?: string;
  onOpenCompliance: (tab: WorkbenchTab) => void;
  onClose: () => void;
}

const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

const tone = (status: string) =>
  status === "CRITICAL" || status === "FAULT"
    ? "is-critical"
    : status === "WARNING"
      ? "is-warning"
      : "is-healthy";

export function FleetOperationsView({
  invokeTool,
  initialStoreId,
  onOpenCompliance,
  onClose,
}: FleetOperationsViewProps) {
  const [stores, setStores] = useState<CymbalStoreInfo[]>([]);
  const [bins, setBins] = useState<StoreBinTelemetryInfo[]>([]);
  const [orders, setOrders] = useState<StorePurchaseOrderInfo[]>([]);
  const [selected, setSelected] = useState<string>(initialStoreId ?? "downtown-flagship");
  const [regionFilter, setRegionFilter] = useState<string>("All");
  const [alertsOnly, setAlertsOnly] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [s, b] = await Promise.all([
        invokeTool(TOOL_NAMES.LIST_CYMBAL_STORES, {}),
        invokeTool(TOOL_NAMES.GET_STORE_INVENTORY_STATUS, { status: "ALL" }),
      ]);
      setStores((s?.stores ?? []) as CymbalStoreInfo[]);
      setBins((b?.bins ?? []) as StoreBinTelemetryInfo[]);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load fleet telemetry.");
    }
  }, [invokeTool]);

  useEffect(() => {
    void load();
  }, [load]);

  const totals = useMemo(() => {
    const budget = stores.reduce((a, s) => a + (s.monthly_budget_usd ?? 0), 0);
    const mtd = stores.reduce((a, s) => a + (s.mtd_spend_usd ?? 0), 0);
    const critical = bins.filter((b) => b.status === "CRITICAL").length;
    const warning = bins.filter((b) => b.status === "WARNING").length;
    return { budget, mtd, critical, warning };
  }, [stores, bins]);

  const regions = useMemo(() => {
    const uniq = Array.from(
      new Set(stores.map((s) => s.region).filter((r): r is string => Boolean(r))),
    );
    return ["All", ...uniq];
  }, [stores]);

  const storeCritCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const b of bins) {
      if (b.status === "CRITICAL" || b.status === "WARNING") {
        counts[b.store_id] = (counts[b.store_id] || 0) + 1;
      }
    }
    return counts;
  }, [bins]);

  const visibleStores = useMemo(
    () =>
      stores.filter((s) => {
        if (regionFilter !== "All" && s.region !== regionFilter) return false;
        if (alertsOnly && (storeCritCounts[s.store_id] || 0) === 0) return false;
        return true;
      }),
    [stores, regionFilter, alertsOnly, storeCritCounts],
  );

  const store =
    visibleStores.find((s) => s.store_id === selected) ??
    visibleStores[0] ??
    stores.find((s) => s.store_id === selected) ??
    stores[0];
  const storeBins = bins.filter((b) => {
    if (b.store_id !== store?.store_id) return false;
    if (alertsOnly && b.status === "HEALTHY") return false;
    return true;
  });

  const reorder = async (b: StoreBinTelemetryInfo) => {
    setBusy(b.bin_id);
    try {
      const qty = b.category === "Packaging" ? 2 : b.category === "Milk" ? 4 : 2;
      const res = await invokeTool(TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER, {
        store_id: b.store_id,
        sku: b.suggested_sku ?? "SUP-MILK-OAT-20L",
        quantity: qty,
        expedited: b.status === "CRITICAL",
      });
      if (res?.order) setOrders((prev) => [res.order as StorePurchaseOrderInfo, ...prev]);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Purchase order failed.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="wb-fleet" data-testid="fleet-operations" aria-label="Fleet Operations">
      <div className="wb-fleet-head">
        <div>
          <h2 className="wb-focused-h2">Fleet Operations</h2>
          <p className="wb-focused-sub">
            Live telemetry across {stores.length || 12} regional hubs (4 regions)
          </p>
        </div>
        <div className="wb-fleet-head-actions">
          <button type="button" className="wb-btn wb-btn-secondary wb-btn-sm" onClick={() => onOpenCompliance("queue")}>
            Compliance SOP clauses →
          </button>
          <button type="button" className="wb-btn wb-btn-ghost wb-btn-sm" onClick={onClose}>
            Back
          </button>
        </div>
      </div>

      {error && <div className="wb-focused-callout is-warn">{error}</div>}

      <div className="wb-focused-kpi-strip">
        <span><strong>{stores.length}</strong> stores</span>
        <span><strong>{totals.critical}</strong> critical bins</span>
        <span><strong>{totals.warning}</strong> warnings</span>
        <span>
          <strong>{usd(totals.mtd)}</strong> of {usd(totals.budget)} MTD (
          {totals.budget ? Math.round((totals.mtd / totals.budget) * 100) : 0}%)
        </span>
      </div>

      {regions.length > 1 && (
        <div className="wb-fleet-regions" role="group" aria-label="Filter by region">
          {regions.map((reg) => (
            <button
              key={reg}
              type="button"
              className={`wb-fleet-region-pill${regionFilter === reg ? " is-active" : ""}`}
              onClick={() => {
                setRegionFilter(reg);
                const first =
                  reg === "All" ? stores[0] : stores.find((s) => s.region === reg);
                if (first) setSelected(first.store_id);
              }}
            >
              {reg}
            </button>
          ))}
          <button
            type="button"
            className={`wb-fleet-region-pill wb-fleet-alert-toggle${alertsOnly ? " is-active" : ""}`}
            onClick={() => setAlertsOnly((prev) => !prev)}
            aria-pressed={alertsOnly}
          >
            Alerts Only ({totals.critical + totals.warning})
          </button>
        </div>
      )}

      <div className="wb-fleet-strip" role="tablist" aria-label="Regional hubs">
        {visibleStores.map((s) => {
          const alertCount = storeCritCounts[s.store_id] || 0;
          const isAlert = alertCount > 0 || s.status === "Attention Required";
          return (
            <button
              key={s.store_id}
              type="button"
              role="tab"
              aria-selected={s.store_id === store?.store_id}
              className={`wb-fleet-chip${s.store_id === store?.store_id ? " is-active" : ""}`}
              onClick={() => setSelected(s.store_id)}
              title={`${s.name} · ${usd(s.mtd_spend_usd ?? 0)} / ${usd(s.monthly_budget_usd ?? 0)}`}
            >
              <span className={`wb-fleet-dot ${isAlert ? "is-alert" : "is-clean"}`} />
              <span className="wb-fleet-chip-name">#{s.store_number} {s.name.replace(/\s*\(#\d+\)$/, "")}</span>
              <span className={`wb-fleet-chip-badge ${alertCount > 0 ? "is-alert" : "is-clean"}`}>
                {alertCount > 0 ? `${alertCount} alert${alertCount > 1 ? "s" : ""}` : "OK"}
              </span>
            </button>
          );
        })}
      </div>

      {store && (
        <div className="wb-fleet-panel">
          <div className="wb-focused-row-top">
            <span className="wb-focused-row-title">
              #{store.store_number} {store.name} · Manager: {store.manager}
            </span>
            <span className="wb-focused-row-desc">
              MTD {usd(store.mtd_spend_usd ?? 0)} / {usd(store.monthly_budget_usd ?? 0)} (
              {store.monthly_budget_usd ? Math.round(((store.mtd_spend_usd ?? 0) / store.monthly_budget_usd) * 100) : 0}%)
            </span>
          </div>
          <div className="wb-meter-track" aria-label="Budget utilisation">
            <div
              className={`wb-meter-fill ${
                (store.mtd_spend_usd ?? 0) / (store.monthly_budget_usd || 1) > 0.55 ? "is-warning" : "is-healthy"
              }`}
              style={{
                width: `${Math.min(100, ((store.mtd_spend_usd ?? 0) / (store.monthly_budget_usd || 1)) * 100)}%`,
              }}
            />
          </div>

          <div className="wb-focused-box-label" style={{ marginTop: 12 }}>BINS · BURN RATE · TIME TO EMPTY</div>
          <div className="wb-focused-list">
            {storeBins.map((b) => (
              <div key={b.bin_id} className="wb-focused-row">
                <div className="wb-focused-row-main" style={{ width: "100%" }}>
                  <div className="wb-focused-row-top">
                    <span className="wb-focused-row-title">{b.item_name}</span>
                    <span className={`wb-focused-pill ${tone(b.status)}`}>
                      {b.level_percent.toFixed(1)}% · {b.status}
                    </span>
                  </div>
                  <div className="wb-meter-track" aria-hidden="true">
                    <div
                      className={`wb-meter-fill ${tone(b.status)}`}
                      style={{ width: `${Math.max(4, Math.min(100, b.level_percent))}%` }}
                    />
                  </div>
                  <div className="wb-focused-row-desc">
                    {b.unit_summary} · burn {b.hourly_burn}/{b.burn_unit}h · ~{b.hours_to_empty}h left ·{" "}
                    {b.temp_celsius}°C
                  </div>
                </div>
                {b.status !== "HEALTHY" && (
                  <button
                    type="button"
                    className="wb-btn wb-btn-primary wb-btn-sm"
                    disabled={busy !== null}
                    onClick={() => void reorder(b)}
                  >
                    {busy === b.bin_id
                      ? "Ordering…"
                      : `Order ${b.category === "Milk" ? 4 : 2}× ${b.category}`}
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="wb-focused-box-label" style={{ marginTop: 12 }}>EQUIPMENT</div>
          <div className="wb-focused-list">
            {(store.equipment ?? []).map((e) => (
              <div key={e.equipment_id} className="wb-focused-row">
                <div className="wb-focused-row-main">
                  <div className="wb-focused-row-top">
                    <span className="wb-focused-row-title">{e.name}</span>
                    <span className={`wb-focused-pill ${tone(e.status)}`}>{e.status}</span>
                  </div>
                  <div className="wb-focused-row-desc">
                    {e.temp_celsius}°C · {e.note}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {orders.length > 0 && (
        <div className="wb-fleet-panel">
          <div className="wb-focused-box-label">PURCHASE ORDERS THIS SESSION</div>
          {orders.map((o) => (
            <div key={o.po_id} className="wb-focused-row-desc">
              <strong>{o.po_id}</strong> · {o.store_id} · {o.quantity}× {o.item_name} ·{" "}
              {o.expedited ? "Expedited" : "Standard"} · {o.status}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
