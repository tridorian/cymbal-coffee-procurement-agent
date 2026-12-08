// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { useMemo, useState } from "react";
import type {
  ComplianceClause,
  FlagType,
  OpenFlagType,
  WorkbenchState,
} from "../../data/types";

export interface ReviewQueueViewProps {
  state: WorkbenchState;
  onOpenClause: (sopId: string, clauseId: string) => void;
  busy: boolean;
}

const FLAG_PRIORITY: Record<OpenFlagType, number> = {
  cross_doc_conflict: 0,
  ambiguity: 1,
  missing_source: 2,
  editorial: 3,
};

const FLAG_LABELS: Record<FlagType, string> = {
  ambiguity: "Ambiguity",
  editorial: "Editorial",
  missing_source: "Missing Source",
  cross_doc_conflict: "Cross-Doc Conflict",
  clean: "Approved",
};

const FILTER_OPTIONS: Array<{ id: OpenFlagType | "all"; label: string }> = [
  { id: "all", label: "All Open Flags" },
  { id: "ambiguity", label: "Ambiguity" },
  { id: "editorial", label: "Editorial" },
  { id: "missing_source", label: "Missing Source" },
  { id: "cross_doc_conflict", label: "Cross-Doc Conflict" },
];

export function ReviewQueueView({
  state,
  onOpenClause,
  busy,
}: ReviewQueueViewProps) {
  const [selectedFlag, setSelectedFlag] = useState<OpenFlagType | "all">("all");
  const [selectedSop, setSelectedSop] = useState<string>("all");

  const sopTitleMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const sop of state.sops) {
      map.set(sop.sop_id, sop.title);
    }
    return map;
  }, [state.sops]);

  const flaggedClauses = useMemo(() => {
    return state.clauses
      .filter((clause) => {
        if (clause.flag_type === "clean") return false;
        if (selectedFlag !== "all" && clause.flag_type !== selectedFlag) {
          return false;
        }
        if (selectedSop !== "all" && clause.sop_id !== selectedSop) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        const pA = FLAG_PRIORITY[a.flag_type as OpenFlagType] ?? 99;
        const pB = FLAG_PRIORITY[b.flag_type as OpenFlagType] ?? 99;
        if (pA !== pB) return pA - pB;
        return a.confidence_score - b.confidence_score;
      });
  }, [state.clauses, selectedFlag, selectedSop]);

  const getChipCount = (id: OpenFlagType | "all"): number => {
    if (id === "all") return state.kpis.open_flags;
    return state.kpis.flags_by_type[id] ?? 0;
  };

  return (
    <section aria-label="Compliance Review Queue">
      <div className="kpi-grid">
        <div className="kpi-card is-tinted">
          <span className="kpi-label">Active SOPs</span>
          <span className="kpi-value">{state.kpis.active_sops}</span>
          <span className="kpi-sub">Controlled procedures</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Structured Clauses</span>
          <span className="kpi-value">{state.kpis.total_clauses}</span>
          <span className="kpi-sub">Tracked in register</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Open Flags</span>
          <span className="kpi-value">{state.kpis.open_flags}</span>
          <span className="kpi-sub">
            {state.kpis.staged_edits > 0
              ? `${state.kpis.staged_edits} redline${state.kpis.staged_edits === 1 ? "" : "s"} staged`
              : "Ready for review"}
          </span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Approved Revisions</span>
          <span className="kpi-value">{state.kpis.approved_revisions}</span>
          <span className="kpi-sub">
            {state.audit_log.length} audit trail{" "}
            {state.audit_log.length === 1 ? "entry" : "entries"}
          </span>
        </div>
      </div>

      <div className="filter-bar">
        <div className="chip-group" role="group" aria-label="Filter by review flag">
          {FILTER_OPTIONS.map((option) => {
            const count = getChipCount(option.id);
            const active = selectedFlag === option.id;
            return (
              <button
                key={option.id}
                type="button"
                className={`filter-chip${active ? " is-active" : ""}`}
                onClick={() => setSelectedFlag(option.id)}
                aria-pressed={active}
              >
                <span>{option.label}</span>
                <span>({count})</span>
              </button>
            );
          })}
        </div>

        <select
          className="register-select"
          aria-label="Filter queue by document"
          value={selectedSop}
          onChange={(e) => setSelectedSop(e.target.value)}
        >
          <option value="all">All SOP Documents ({state.sops.length})</option>
          {state.sops.map((sop) => (
            <option key={sop.sop_id} value={sop.sop_id}>
              {sop.sop_id} — {sop.title}
            </option>
          ))}
        </select>
      </div>

      {flaggedClauses.length === 0 ? (
        <div className="empty-state">
          <strong>No open flags match the current filter.</strong>
          <p style={{ margin: "6px 0 0", fontSize: "13px" }}>
            {state.kpis.open_flags === 0
              ? "Every flagged clause in this workspace has been reviewed and approved."
              : "Try switching back to All Open Flags or selecting another SOP document."}
          </p>
        </div>
      ) : (
        <div className="queue-list">
          {flaggedClauses.map((clause: ComplianceClause) => {
            const staged = state.staged_edits[clause.clause_id];
            const sopTitle = sopTitleMap.get(clause.sop_id) ?? clause.sop_id;
            const clarityPct = Math.round(clause.confidence_score * 100);
            const missingSource =
              !clause.external_source || clause.external_source.trim() === "??";

            return (
              <article
                key={clause.clause_id}
                className={`queue-card flag-${clause.flag_type}`}
              >
                <div className="queue-card-header">
                  <div className="queue-card-meta">
                    <span className="mono-id">
                      {clause.sop_id} · §{clause.section_number}
                    </span>
                    <span className={`badge badge-${clause.flag_type}`}>
                      {FLAG_LABELS[clause.flag_type]}
                    </span>
                    {staged && (
                      <span className="badge badge-staged">Redline Staged</span>
                    )}
                    {clause.partner_clause_ids.length > 0 && (
                      <span className="badge badge-neutral">
                        {clause.partner_clause_ids.length} Partner SOP{" "}
                        {clause.partner_clause_ids.length === 1 ? "Link" : "Links"}
                      </span>
                    )}
                  </div>
                  <span className="badge badge-neutral">
                    Clarity {clarityPct}%
                  </span>
                </div>

                <div>
                  <h3 className="queue-card-title">
                    {clause.section_title}
                    <span
                      style={{
                        fontWeight: 500,
                        color: "var(--wb-text-muted)",
                        fontSize: "12.5px",
                        marginLeft: "8px",
                      }}
                    >
                      {sopTitle}
                    </span>
                  </h3>
                </div>

                <p className="queue-card-excerpt">
                  &ldquo;{staged ? staged.proposed_text : clause.text}&rdquo;
                </p>

                {clause.flag_reason && (
                  <p className="queue-card-reason">
                    <strong>Review Finding:</strong> {clause.flag_reason}
                  </p>
                )}

                <div className="queue-card-footer">
                  <div className="queue-tags">
                    {clause.market_scope.map((market) => (
                      <span key={market} className="badge badge-neutral">
                        {market}
                      </span>
                    ))}
                    <span
                      className={`badge ${missingSource ? "badge-missing_source" : "badge-neutral"}`}
                    >
                      {missingSource
                        ? "Source Citation Needed"
                        : `Source: ${clause.external_source}`}
                    </span>
                  </div>

                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={busy}
                    onClick={() => onOpenClause(clause.sop_id, clause.clause_id)}
                  >
                    Open in Document
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
