// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { useEffect, useMemo, useState } from "react";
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

const PAGE_SIZE = 5;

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
  cross_doc_conflict: "Conflict",
  clean: "Approved",
};

const FILTER_OPTIONS: Array<{ id: OpenFlagType | "all"; label: string }> = [
  { id: "all", label: "All" },
  { id: "cross_doc_conflict", label: "Conflicts" },
  { id: "ambiguity", label: "Ambiguity" },
  { id: "missing_source", label: "Missing Source" },
  { id: "editorial", label: "Editorial" },
];

export function ReviewQueueView({
  state,
  onOpenClause,
  busy,
}: ReviewQueueViewProps) {
  const [selectedFlag, setSelectedFlag] = useState<OpenFlagType | "all">("all");
  const [selectedSop, setSelectedSop] = useState<string>("all");
  const [page, setPage] = useState<number>(1);

  useEffect(() => {
    setPage(1);
  }, [selectedFlag, selectedSop]);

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

  const totalPages = Math.max(1, Math.ceil(flaggedClauses.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * PAGE_SIZE;
  const pageItems = flaggedClauses.slice(startIdx, startIdx + PAGE_SIZE);

  const getChipCount = (id: OpenFlagType | "all"): number => {
    if (id === "all") return state.kpis.open_flags;
    return state.kpis.flags_by_type[id] ?? 0;
  };

  return (
    <section aria-label="Compliance Review Queue" style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
      {/* Compact Single-Line Summary Strip */}
      <div className="queue-summary-strip">
        <div className="queue-summary-metrics">
          <span>
            <strong>{state.kpis.open_flags}</strong> open
          </span>
          <span>·</span>
          <span>
            <strong>{state.kpis.active_sops}</strong> SOPs
          </span>
          <span>·</span>
          <span>
            <strong>{state.kpis.flags_by_type.cross_doc_conflict ?? 0}</strong> conflicts
          </span>
          <span>·</span>
          <span>
            <strong>{state.kpis.approved_revisions}</strong> approved
          </span>
          {state.kpis.staged_edits > 0 && (
            <>
              <span>·</span>
              <span>
                <strong>{state.kpis.staged_edits}</strong> staged
              </span>
            </>
          )}
        </div>
        <span>
          {state.audit_log.length} audit {state.audit_log.length === 1 ? "entry" : "entries"}
        </span>
      </div>

      {/* Filter Bar */}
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
          <option value="all">All SOPs ({state.sops.length})</option>
          {state.sops.map((sop) => (
            <option key={sop.sop_id} value={sop.sop_id}>
              {sop.sop_id} — {sop.title}
            </option>
          ))}
        </select>
      </div>

      {pageItems.length === 0 ? (
        <div className="empty-state">
          <strong>No open flags match the current filter.</strong>
          <p style={{ margin: "6px 0 0", fontSize: "13px" }}>
            {state.kpis.open_flags === 0
              ? "Every flagged clause in this workspace has been reviewed and approved."
              : "Try switching back to All or selecting another SOP document."}
          </p>
        </div>
      ) : (
        <>
          <div className="queue-list">
            {pageItems.map((clause: ComplianceClause) => {
              const staged = state.staged_edits[clause.clause_id];
              const sopTitle = sopTitleMap.get(clause.sop_id) ?? clause.sop_id;

              return (
                <article
                  key={clause.clause_id}
                  className={`queue-card flag-${clause.flag_type}`}
                >
                  <div className="queue-card-top">
                    <div className="queue-card-meta">
                      <span className="mono-id">
                        {clause.sop_id} · §{clause.section_number}
                      </span>
                      <span className={`badge badge-${clause.flag_type}`}>
                        {FLAG_LABELS[clause.flag_type]}
                      </span>
                      {staged && (
                        <span className="badge badge-staged">Staged</span>
                      )}
                    </div>

                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={busy}
                      onClick={() => onOpenClause(clause.sop_id, clause.clause_id)}
                    >
                      Review →
                    </button>
                  </div>

                  <h3 className="queue-card-title">
                    {clause.section_title}
                    <span className="queue-card-subtitle">{sopTitle}</span>
                  </h3>

                  {clause.flag_reason && (
                    <p className="queue-card-reason">{clause.flag_reason}</p>
                  )}
                </article>
              );
            })}
          </div>

          {flaggedClauses.length > PAGE_SIZE && (
            <div className="pager-bar">
              <span>
                Showing {startIdx + 1}–{Math.min(startIdx + PAGE_SIZE, flaggedClauses.length)} of{" "}
                {flaggedClauses.length}
              </span>
              <div className="pager-controls">
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Prev
                </button>
                <span>
                  Page {safePage} / {totalPages}
                </span>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
