// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { useMemo } from "react";
import {
  TOOL_NAMES,
  type ComplianceClause,
  type CymbalStoreInfo,
  type DocxExportPayload,
  type ImpactItem,
  type RegulatoryChangePacket,
  type StoreBinTelemetryInfo,
  type StorePurchaseOrderInfo,
  type SupplierItemInfo,
  type ToolName,
  type ToolPayload,
  type WorkbenchState,
} from "../../data/types";

export interface FocusedTaskCardProps {
  toolName: ToolName;
  state: WorkbenchState;
  latestPayload: ToolPayload | null;
  activeActor: string;
  lastExport: DocxExportPayload | null;
  busyAction: string | null;
  onOpenFullWorkbench: (tab?: WorkbenchState["active_tab"]) => void;
  onToggleFullscreen: () => void;
  onOpenClause: (sopId: string, clauseId: string) => void;
  onStageRedline: (
    clauseId: string,
    proposedText: string,
    rationale: string,
    partnerIds?: string[],
    sourcePacketId?: string,
  ) => void;
  onApproveRevision: (
    clauseId: string,
    newText: string,
    rationale: string,
    cascadePartners: boolean,
    partnerIds: string[],
  ) => void;
  onExportDocx: (sopId: string) => void;
  onOpenAndStageImpact: (impact: ImpactItem, packetId?: string) => void;
  onInvokeOpsTool: (name: ToolName, args: Record<string, unknown>) => void;
  onOpenFleetOperations?: (storeId?: string) => void;
}

const FLAG_LABELS: Record<ComplianceClause["flag_type"], string> = {
  cross_doc_conflict: "Conflict",
  missing_source: "Missing Citation",
  ambiguity: "Ambiguity",
  editorial: "Editorial",
  clean: "Approved",
};

interface DiffToken {
  type: "equal" | "add" | "remove";
  text: string;
}

function computeWordDiff(originalText: string, proposedText: string): DiffToken[] {
  const a = originalText.split(/(\s+)/);
  const b = proposedText.split(/(\s+)/);
  const m = a.length;
  const n = b.length;

  const dp: number[][] = Array.from({ length: m + 1 }, () =>
    new Array<number>(n + 1).fill(0),
  );
  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      dp[i][j] =
        a[i] === b[j]
          ? 1 + dp[i + 1][j + 1]
          : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  const tokens: DiffToken[] = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      tokens.push({ type: "equal", text: a[i] });
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      tokens.push({ type: "remove", text: a[i] });
      i++;
    } else {
      tokens.push({ type: "add", text: b[j] });
      j++;
    }
  }
  while (i < m) tokens.push({ type: "remove", text: a[i++] });
  while (j < n) tokens.push({ type: "add", text: b[j++] });
  return tokens;
}

function triggerDocxDownload(exp: DocxExportPayload) {
  const bin = atob(exp.base64_docx);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const blob = new Blob([bytes], { type: exp.mime_type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = exp.filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function FocusedTaskCard({
  toolName,
  state,
  latestPayload,
  lastExport,
  busyAction,
  onOpenFullWorkbench,
  onToggleFullscreen,
  onOpenClause,
  onStageRedline,
  onApproveRevision,
  onExportDocx,
  onOpenAndStageImpact,
  onInvokeOpsTool,
  onOpenFleetOperations,
}: FocusedTaskCardProps) {
  const isOpsTool =
    toolName === TOOL_NAMES.GET_STORE_INVENTORY_STATUS ||
    toolName === TOOL_NAMES.LIST_CYMBAL_STORES ||
    toolName === TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG ||
    toolName === TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER;
  const selectedClause = useMemo(() => {
    const fromPayload = latestPayload?.active_clauses?.[0];
    if (state.selected_clause_id) {
      return (
        state.clauses.find((c) => c.clause_id === state.selected_clause_id) ??
        fromPayload ??
        state.clauses[0]
      );
    }
    return fromPayload ?? state.clauses[0];
  }, [state.clauses, state.selected_clause_id, latestPayload?.active_clauses]);

  const selectedSop = useMemo(() => {
    const targetSopId = selectedClause?.sop_id ?? state.selected_sop_id;
    return (
      state.sops.find((s) => s.sop_id === targetSopId) ??
      latestPayload?.active_sop ??
      state.sops[0]
    );
  }, [state.sops, state.selected_sop_id, selectedClause, latestPayload?.active_sop]);

  // Header metadata per tool
  const headerMeta = (() => {
    if (
      toolName === TOOL_NAMES.OPEN_SOP_DOCUMENT ||
      toolName === TOOL_NAMES.PROPOSE_CLAUSE_EDIT ||
      toolName === TOOL_NAMES.COMMIT_CLAUSE_REVISION
    ) {
      return {
        kicker: selectedClause ? `${selectedClause.sop_id} · §${selectedClause.section_number}` : "CLAUSE REVIEW",
        badge: selectedClause ? FLAG_LABELS[selectedClause.flag_type] : "Review",
        badgeTone: selectedClause?.flag_type === "clean" ? "clean" : "alert",
        targetTab: "editor" as const,
      };
    }
    if (toolName === TOOL_NAMES.LIST_REVIEW_QUEUE) {
      return {
        kicker: "COMPLIANCE REVIEW QUEUE",
        badge: `${state.kpis.open_flags} Open`,
        badgeTone: state.kpis.open_flags > 0 ? "alert" : "clean",
        targetTab: "queue" as const,
      };
    }
    if (toolName === TOOL_NAMES.ANALYZE_REGULATORY_IMPACT) {
      return {
        kicker: "RULE CHANGE IMPACT",
        badge: latestPayload?.matched_packet?.authority ?? "Impact Scan",
        badgeTone: "info",
        targetTab: "impact" as const,
      };
    }
    if (toolName === TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER) {
      return {
        kicker: "REQUIREMENTS REGISTER",
        badge: `${latestPayload?.search_results?.clauses.length ?? state.kpis.total_clauses} Matches`,
        badgeTone: "info",
        targetTab: "register" as const,
      };
    }
    if (toolName === TOOL_NAMES.EXPORT_RECOMPILED_DOCX) {
      return {
        kicker: "CONTROLLED .DOCX EXPORT",
        badge: lastExport ? `Rev ${lastExport.revision}` : "Ready",
        badgeTone: "clean",
        targetTab: "editor" as const,
      };
    }
    if (toolName === TOOL_NAMES.GET_STORE_INVENTORY_STATUS) {
      const bins = (latestPayload?.bins ?? []) as StoreBinTelemetryInfo[];
      const critical = bins.filter((b) => b.status === "CRITICAL").length;
      return {
        kicker: "STORE BIN TELEMETRY",
        badge: critical > 0 ? `${critical} Critical` : `${bins.length} Bins`,
        badgeTone: critical > 0 ? "alert" : "clean",
        targetTab: "queue" as const,
      };
    }
    if (toolName === TOOL_NAMES.LIST_CYMBAL_STORES) {
      const stores = (latestPayload?.stores ?? []) as CymbalStoreInfo[];
      return {
        kicker: "CYMBAL STORE DIRECTORY",
        badge: `${stores.length} Stores`,
        badgeTone: "info",
        targetTab: "queue" as const,
      };
    }
    if (toolName === TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG) {
      const items = (latestPayload?.items ?? []) as SupplierItemInfo[];
      return {
        kicker: "APPROVED SUPPLIER CATALOG",
        badge: `${items.length} SKUs`,
        badgeTone: "info",
        targetTab: "queue" as const,
      };
    }
    if (toolName === TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER) {
      const order = latestPayload?.order as StorePurchaseOrderInfo | undefined;
      return {
        kicker: "PURCHASE ORDER CONFIRMED",
        badge: order?.po_id ?? "Confirmed",
        badgeTone: "clean",
        targetTab: "queue" as const,
      };
    }
    return {
      kicker: "FOCUSED TASK",
      badge: "Active",
      badgeTone: "info",
      targetTab: "queue" as const,
    };
  })();

  const staged = selectedClause ? state.staged_edits[selectedClause.clause_id] : undefined;
  const diffTokens = useMemo(() => {
    if (!selectedClause || !staged) return [];
    return computeWordDiff(staged.original_text, staged.proposed_text);
  }, [selectedClause, staged]);

  const queueItems = useMemo(() => {
    const items = latestPayload?.queue_items;
    if (items && items.length > 0) return items.slice(0, 4);
    return state.clauses.filter((c) => c.flag_type !== "clean").slice(0, 4);
  }, [latestPayload?.queue_items, state.clauses]);

  const impactPacket: RegulatoryChangePacket | undefined = useMemo(() => {
    return latestPayload?.matched_packet ?? state.change_packets[0];
  }, [latestPayload?.matched_packet, state.change_packets]);

  const impactItems: ImpactItem[] = useMemo(() => {
    if (latestPayload?.impact_job?.impacts?.length) {
      return latestPayload.impact_job.impacts.slice(0, 3);
    }
    return (impactPacket?.impacts ?? []).slice(0, 3);
  }, [latestPayload?.impact_job?.impacts, impactPacket]);

  const registerMatches = useMemo(() => {
    return (latestPayload?.search_results?.clauses ?? state.clauses).slice(0, 5);
  }, [latestPayload?.search_results?.clauses, state.clauses]);

  return (
    <div className="wb-card-shell">
      <div className="wb-focused-card">
        <header className="wb-focused-header">
          <div className="wb-focused-title-group">
            <span className="wb-focused-kicker">{headerMeta.kicker}</span>
            <span className={`wb-focused-pill is-${headerMeta.badgeTone}`}>
              {headerMeta.badge}
            </span>
          </div>
          <div className="wb-focused-header-actions">
            {isOpsTool && onOpenFleetOperations && (
              <button
                type="button"
                className="wb-btn wb-btn-secondary wb-btn-sm"
                data-testid="open-fleet-from-card"
                onClick={() => onOpenFleetOperations()}
              >
                Fleet Operations
              </button>
            )}
            <button
              type="button"
              className="wb-btn wb-btn-ghost wb-btn-sm"
              onClick={() => onOpenFullWorkbench(headerMeta.targetTab)}
            >
              Open Full Workbench
            </button>
            <button
              type="button"
              className="wb-btn wb-btn-ghost wb-btn-sm"
              onClick={onToggleFullscreen}
            >
              Fullscreen
            </button>
          </div>
        </header>

        {/* 1. Clause Redline / Document Editor Card */}
        {(toolName === TOOL_NAMES.OPEN_SOP_DOCUMENT ||
          toolName === TOOL_NAMES.PROPOSE_CLAUSE_EDIT ||
          toolName === TOOL_NAMES.COMMIT_CLAUSE_REVISION) &&
          selectedClause && (
            <div className="wb-focused-body">
              <div className="wb-focused-heading-row">
                <div>
                  <h2 className="wb-focused-h2">{selectedClause.section_title}</h2>
                  <p className="wb-focused-sub">
                    {selectedSop?.title ?? selectedClause.sop_id} · Rev{" "}
                    {selectedSop?.revision ?? "1.0"} · Markets:{" "}
                    {selectedClause.market_scope.join(", ")}
                  </p>
                </div>
              </div>

              {selectedClause.flag_reason && (
                <div className="wb-focused-callout is-warn">
                  <strong>Finding:</strong> {selectedClause.flag_reason}
                </div>
              )}

              {staged ? (
                <div className="wb-focused-diff-box">
                  <div className="wb-focused-box-label">
                    STAGED TRACKED REDLINE · {staged.proposed_by}
                  </div>
                  <div className="wb-focused-diff-text">
                    {diffTokens.map((tok, idx) =>
                      tok.type === "equal" ? (
                        <span key={idx}>{tok.text}</span>
                      ) : tok.type === "add" ? (
                        <ins key={idx} className="wb-diff-add">
                          {tok.text}
                        </ins>
                      ) : (
                        <del key={idx} className="wb-diff-del">
                          {tok.text}
                        </del>
                      ),
                    )}
                  </div>
                </div>
              ) : (
                <div className="wb-focused-clause-box">
                  <div className="wb-focused-box-label">CURRENT CONTROLLED TEXT</div>
                  <p className="wb-focused-text">{selectedClause.text}</p>
                  {selectedClause.suggested_rewrite && (
                    <>
                      <div className="wb-focused-box-label" style={{ marginTop: 10 }}>
                        SUGGESTED REWRITE
                      </div>
                      <p className="wb-focused-text is-suggested">
                        {selectedClause.suggested_rewrite}
                      </p>
                    </>
                  )}
                </div>
              )}

              <div className="wb-focused-meta-row">
                <span className="wb-focused-chip">
                  Source: {selectedClause.external_source || "Pending citation"}
                </span>
                {selectedClause.partner_clause_ids.length > 0 && (
                  <span className="wb-focused-chip">
                    Cascades to {selectedClause.partner_clause_ids.length} partner clause(s)
                  </span>
                )}
              </div>

              <footer className="wb-focused-actions">
                {!staged && selectedClause.suggested_rewrite && (
                  <button
                    type="button"
                    className="wb-btn wb-btn-secondary"
                    disabled={busyAction !== null}
                    onClick={() =>
                      onStageRedline(
                        selectedClause.clause_id,
                        selectedClause.suggested_rewrite,
                        selectedClause.flag_reason || "Apply recommended compliance update.",
                        selectedClause.partner_clause_ids,
                      )
                    }
                  >
                    {busyAction === "stage" ? "Staging..." : "Stage Suggested Redline"}
                  </button>
                )}

                {(staged || selectedClause.suggested_rewrite) && (
                  <button
                    type="button"
                    className="wb-btn wb-btn-primary"
                    disabled={busyAction !== null}
                    onClick={() =>
                      onApproveRevision(
                        selectedClause.clause_id,
                        staged?.proposed_text ?? selectedClause.suggested_rewrite,
                        staged?.rationale ?? selectedClause.flag_reason ?? "Approved by SME.",
                        selectedClause.partner_clause_ids.length > 0,
                        selectedClause.partner_clause_ids,
                      )
                    }
                  >
                    {busyAction === "commit" ? "Approving..." : "Approve & Commit Revision"}
                  </button>
                )}

                <button
                  type="button"
                  className="wb-btn wb-btn-ghost"
                  disabled={busyAction !== null}
                  onClick={() => onExportDocx(selectedClause.sop_id)}
                >
                  {busyAction === "export" ? "Compiling..." : "Export .docx"}
                </button>
              </footer>
            </div>
          )}

        {/* 2. Review Queue Compact Card */}
        {toolName === TOOL_NAMES.LIST_REVIEW_QUEUE && (
          <div className="wb-focused-body">
            <div className="wb-focused-kpi-strip">
              <span>
                <strong>{state.kpis.open_flags}</strong> open flags
              </span>
              <span>
                <strong>{state.kpis.flags_by_type.cross_doc_conflict}</strong> conflicts
              </span>
              <span>
                <strong>{state.kpis.staged_edits}</strong> staged
              </span>
              <span>
                <strong>{state.kpis.approved_revisions}</strong> approved
              </span>
            </div>

            <div className="wb-focused-list">
              {queueItems.map((c) => (
                <div key={c.clause_id} className="wb-focused-row">
                  <div className="wb-focused-row-main">
                    <div className="wb-focused-row-top">
                      <span className="wb-focused-code">
                        {c.sop_id} · §{c.section_number}
                      </span>
                      <span className="wb-focused-pill is-alert">
                        {FLAG_LABELS[c.flag_type]}
                      </span>
                    </div>
                    <div className="wb-focused-row-title">{c.section_title}</div>
                    <div className="wb-focused-row-desc">{c.flag_reason}</div>
                  </div>
                  <button
                    type="button"
                    className="wb-btn wb-btn-primary wb-btn-sm"
                    disabled={busyAction !== null}
                    onClick={() => onOpenClause(c.sop_id, c.clause_id)}
                  >
                    Review →
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 3. Regulatory Impact Compact Card */}
        {toolName === TOOL_NAMES.ANALYZE_REGULATORY_IMPACT && (
          <div className="wb-focused-body">
            {impactPacket && (
              <div className="wb-focused-callout is-info">
                <strong>{impactPacket.title}</strong> ({impactPacket.effective_date}) —{" "}
                {impactPacket.summary}
              </div>
            )}
            <div className="wb-focused-list">
              {impactItems.map((imp) => (
                <div key={imp.clause_id} className="wb-focused-row">
                  <div className="wb-focused-row-main">
                    <div className="wb-focused-row-top">
                      <span className="wb-focused-code">
                        {imp.sop_id} · §{imp.section_number}
                      </span>
                      <span
                        className={`wb-focused-pill ${
                          imp.severity === "high" ? "is-alert" : "is-info"
                        }`}
                      >
                        {imp.severity.toUpperCase()}
                      </span>
                    </div>
                    <div className="wb-focused-row-title">{imp.section_title}</div>
                    <div className="wb-focused-row-desc">{imp.impact_summary}</div>
                  </div>
                  <button
                    type="button"
                    className="wb-btn wb-btn-primary wb-btn-sm"
                    disabled={busyAction !== null}
                    onClick={() =>
                      onOpenAndStageImpact(imp, impactPacket?.packet_id)
                    }
                  >
                    Stage Redline
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 4. Requirements Register Search Compact Card */}
        {toolName === TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER && (
          <div className="wb-focused-body">
            <div className="wb-focused-list">
              {registerMatches.map((c) => (
                <div key={c.clause_id} className="wb-focused-row">
                  <div className="wb-focused-row-main">
                    <div className="wb-focused-row-top">
                      <span className="wb-focused-code">
                        {c.sop_id} · §{c.section_number}
                      </span>
                      <span className="wb-focused-chip">
                        {c.market_scope.join(", ")}
                      </span>
                    </div>
                    <div className="wb-focused-row-title">{c.section_title}</div>
                    <div className="wb-focused-row-desc">
                      Source: {c.external_source || "Pending citation"}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="wb-btn wb-btn-secondary wb-btn-sm"
                    onClick={() => onOpenClause(c.sop_id, c.clause_id)}
                  >
                    Inspect →
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 5. Controlled .docx Export Card */}
        {toolName === TOOL_NAMES.EXPORT_RECOMPILED_DOCX && lastExport && (
          <div className="wb-focused-body">
            <h2 className="wb-focused-h2">{lastExport.sop_title}</h2>
            <p className="wb-focused-sub">
              {lastExport.filename} · Rev {lastExport.revision} ·{" "}
              {lastExport.included_clause_count} clauses ·{" "}
              {(lastExport.byte_length / 1024).toFixed(1)} KB
            </p>
            <div className="wb-focused-callout is-info">
              <strong>Revision Certificate:</strong>{" "}
              {lastExport.revision_certificate.certificate_id} · SHA-256{" "}
              <code>{lastExport.revision_certificate.sha256_prefix}</code>
            </div>
            <footer className="wb-focused-actions">
              <button
                type="button"
                className="wb-btn wb-btn-primary"
                onClick={() => triggerDocxDownload(lastExport)}
              >
                Download .docx
              </button>
            </footer>
          </div>
        )}

        {/* 6a. Operations: Store Inventory Telemetry Card */}
        {toolName === TOOL_NAMES.GET_STORE_INVENTORY_STATUS && (
          <div className="wb-focused-body">
            <div className="wb-focused-list">
              {((latestPayload?.bins ?? []) as StoreBinTelemetryInfo[]).map((b) => {
                const barTone =
                  b.status === "CRITICAL"
                    ? "is-critical"
                    : b.status === "WARNING"
                      ? "is-warning"
                      : "is-healthy";
                return (
                  <div key={b.bin_id} className="wb-focused-row">
                    <div className="wb-focused-row-main" style={{ width: "100%" }}>
                      <div className="wb-focused-row-top">
                        <span className="wb-focused-row-title">
                          {b.store_name} — {b.item_name}
                        </span>
                        <span className={`wb-focused-pill ${barTone}`}>
                          {b.level_percent.toFixed(1)}% · {b.status}
                        </span>
                      </div>
                      <div className="wb-meter-track" aria-hidden="true">
                        <div
                          className={`wb-meter-fill ${barTone}`}
                          style={{ width: `${Math.max(4, Math.min(100, b.level_percent))}%` }}
                        />
                      </div>
                      <div className="wb-focused-row-desc">{b.unit_summary}</div>
                    </div>
                    {b.status !== "HEALTHY" && (
                      <button
                        type="button"
                        className="wb-btn wb-btn-primary wb-btn-sm"
                        disabled={busyAction !== null}
                        onClick={() =>
                          onInvokeOpsTool(TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER, {
                            store_id: b.store_id,
                            sku: b.suggested_sku ?? "SUP-MILK-OAT-20L",
                            quantity: 20,
                            expedited: true,
                          })
                        }
                      >
                        Reorder
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* 6b. Operations: Cymbal Stores Directory */}
        {toolName === TOOL_NAMES.LIST_CYMBAL_STORES && (
          <div className="wb-focused-body">
            <div className="wb-focused-list">
              {((latestPayload?.stores ?? []) as CymbalStoreInfo[]).map((s) => (
                <div key={s.store_id} className="wb-focused-row">
                  <div className="wb-focused-row-main">
                    <div className="wb-focused-row-top">
                      <span className="wb-focused-row-title">{s.name}</span>
                      <span
                        className={`wb-focused-pill ${
                          s.status === "Attention Required" ? "is-alert" : "is-clean"
                        }`}
                      >
                        {s.status}
                      </span>
                    </div>
                    <div className="wb-focused-row-desc">
                      {s.city} · Manager: {s.manager}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="wb-btn wb-btn-secondary wb-btn-sm"
                    disabled={busyAction !== null}
                    onClick={() =>
                      onInvokeOpsTool(TOOL_NAMES.GET_STORE_INVENTORY_STATUS, {
                        store_id: s.store_id,
                      })
                    }
                  >
                    Check Bins
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 6c. Operations: Approved Supplier Catalog */}
        {toolName === TOOL_NAMES.LOOKUP_SUPPLIER_CATALOG && (
          <div className="wb-focused-body">
            <div className="wb-focused-list">
              {((latestPayload?.items ?? []) as SupplierItemInfo[]).map((item) => (
                <div key={item.sku} className="wb-focused-row">
                  <div className="wb-focused-row-main">
                    <div className="wb-focused-row-top">
                      <span className="wb-focused-code">{item.sku}</span>
                      <span className="wb-focused-chip">{item.compliance_cert}</span>
                    </div>
                    <div className="wb-focused-row-title">{item.item_name}</div>
                    <div className="wb-focused-row-desc">
                      {item.supplier_name} · ${item.unit_price_usd.toFixed(2)} · Lead:{" "}
                      {item.lead_time_hours}h
                    </div>
                  </div>
                  <button
                    type="button"
                    className="wb-btn wb-btn-primary wb-btn-sm"
                    disabled={busyAction !== null}
                    onClick={() =>
                      onInvokeOpsTool(TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER, {
                        store_id: "downtown-flagship",
                        sku: item.sku,
                        quantity: 10,
                        expedited: true,
                      })
                    }
                  >
                    Order 10x
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 6d. Operations: Purchase Order Confirmed */}
        {toolName === TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER &&
          latestPayload?.order && (
            <div className="wb-focused-body">
              <h2 className="wb-focused-h2">
                {latestPayload.order.quantity}× {latestPayload.order.item_name}
              </h2>
              <p className="wb-focused-sub">
                Store: {latestPayload.order.store_id} · SKU: {latestPayload.order.sku} ·{" "}
                {latestPayload.order.expedited ? "Expedited Courier" : "Standard"}
              </p>
              <div className="wb-focused-callout is-info">
                Confirmed by {latestPayload.order.created_by} at{" "}
                {new Date(latestPayload.order.created_at).toLocaleTimeString()}
              </div>
              <footer className="wb-focused-actions">
                <button
                  type="button"
                  className="wb-btn wb-btn-secondary"
                  disabled={busyAction !== null}
                  onClick={() =>
                    onInvokeOpsTool(TOOL_NAMES.GET_STORE_INVENTORY_STATUS, {
                      store_id: latestPayload.order?.store_id,
                    })
                  }
                >
                  Check Store Bins
                </button>
              </footer>
            </div>
          )}
      </div>
    </div>
  );
}
