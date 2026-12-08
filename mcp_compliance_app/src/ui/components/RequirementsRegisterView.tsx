// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { useEffect, useMemo, useState } from "react";
import type {
  AuditLogEntry,
  FlagType,
  MarketCode,
  RegisterSubTab,
  WorkbenchState,
} from "../../data/types";

export interface RequirementsRegisterViewProps {
  state: WorkbenchState;
  initialSubTab?: RegisterSubTab;
  onOpenClause: (sopId: string, clauseId: string) => void;
}

const FLAG_LABELS: Record<FlagType, string> = {
  ambiguity: "Ambiguity",
  editorial: "Editorial",
  missing_source: "Missing Source",
  cross_doc_conflict: "Cross-Doc Conflict",
  clean: "Approved",
};

const ACTION_LABELS: Record<AuditLogEntry["action"], string> = {
  commit_clause_revision: "Revision Approved",
  stage_redline: "Redline Staged",
  export_docx: "Word Document Exported",
  reset_demo_data: "Workspace Reset",
};

const PAGE_SIZE = 5;

const MARKET_OPTIONS: Array<MarketCode | "ALL"> = [
  "ALL",
  "US",
  "EU+",
  "UK",
  "CA",
  "BR",
  "JP",
  "GLOBAL",
];

export function RequirementsRegisterView({
  state,
  initialSubTab = "clauses",
  onOpenClause,
}: RequirementsRegisterViewProps) {
  const [subTab, setSubTab] = useState<RegisterSubTab>(initialSubTab);
  const [searchQuery, setSearchQuery] = useState("");
  const [marketFilter, setMarketFilter] = useState<MarketCode | "ALL">("ALL");
  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [flagFilter, setFlagFilter] = useState<FlagType | "all">("all");
  const [page, setPage] = useState<number>(1);

  useEffect(() => {
    setSubTab(initialSubTab);
  }, [initialSubTab]);

  useEffect(() => {
    setPage(1);
  }, [searchQuery, marketFilter, categoryFilter, flagFilter, subTab]);

  const productCategories = useMemo(() => {
    const set = new Set<string>();
    for (const c of state.clauses) {
      if (c.product_category) set.add(c.product_category);
    }
    return Array.from(set).sort();
  }, [state.clauses]);

  const queryLower = searchQuery.trim().toLowerCase();

  const filteredClauses = useMemo(() => {
    return state.clauses.filter((c) => {
      if (marketFilter !== "ALL" && !c.market_scope.includes(marketFilter)) {
        return false;
      }
      if (categoryFilter !== "ALL" && c.product_category !== categoryFilter) {
        return false;
      }
      if (flagFilter !== "all" && c.flag_type !== flagFilter) {
        return false;
      }
      if (queryLower) {
        const haystack = [
          c.clause_id,
          c.sop_id,
          c.section_number,
          c.section_title,
          c.text,
          c.external_source,
          c.product_category,
          c.materials.join(" "),
        ]
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(queryLower)) return false;
      }
      return true;
    });
  }, [state.clauses, marketFilter, categoryFilter, flagFilter, queryLower]);

  const totalClausePages = Math.max(1, Math.ceil(filteredClauses.length / PAGE_SIZE));
  const safeClausePage = Math.min(page, totalClausePages);
  const clauseStartIdx = (safeClausePage - 1) * PAGE_SIZE;
  const pagedClauses = filteredClauses.slice(clauseStartIdx, clauseStartIdx + PAGE_SIZE);

  const filteredDefinitions = useMemo(() => {
    if (!queryLower) return state.definitions;
    return state.definitions.filter((d) =>
      `${d.term} ${d.definition} ${d.where_used.join(" ")} ${d.drift_note ?? ""}`
        .toLowerCase()
        .includes(queryLower),
    );
  }, [state.definitions, queryLower]);

  const filteredMethods = useMemo(() => {
    if (!queryLower) return state.test_methods;
    return state.test_methods.filter((m) =>
      `${m.method_id} ${m.name} ${m.standard_ref} ${m.equipment} ${m.applicable_sops.join(" ")} ${m.pass_criteria}`
        .toLowerCase()
        .includes(queryLower),
    );
  }, [state.test_methods, queryLower]);

  const filteredAudit = useMemo(() => {
    const ordered = [...state.audit_log].reverse();
    if (!queryLower) return ordered;
    return ordered.filter((a) =>
      `${a.event_id} ${a.actor} ${a.sop_id} ${a.clause_id} ${a.before_text} ${a.after_text} ${a.rationale}`
        .toLowerCase()
        .includes(queryLower),
    );
  }, [state.audit_log, queryLower]);

  return (
    <section
      aria-label="Requirements Register"
      style={{ display: "flex", flexDirection: "column", gap: "12px" }}
    >
      {/* Sub-Tabs */}
      <div className="subtab-bar" role="tablist" aria-label="Register views">
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "clauses"}
          className={`filter-chip${subTab === "clauses" ? " is-active" : ""}`}
          onClick={() => setSubTab("clauses")}
        >
          All Clauses ({state.clauses.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "definitions"}
          className={`filter-chip${subTab === "definitions" ? " is-active" : ""}`}
          onClick={() => setSubTab("definitions")}
        >
          Master Definitions ({state.definitions.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "test_methods"}
          className={`filter-chip${subTab === "test_methods" ? " is-active" : ""}`}
          onClick={() => setSubTab("test_methods")}
        >
          Test Methods &amp; Equipment ({state.test_methods.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "audit"}
          className={`filter-chip${subTab === "audit" ? " is-active" : ""}`}
          onClick={() => setSubTab("audit")}
        >
          Audit Trail ({state.audit_log.length})
        </button>
      </div>

      {/* Search & Filter Controls */}
      <div className="register-controls">
        <input
          type="search"
          className="register-search"
          placeholder={
            subTab === "clauses"
              ? "Search clauses by keyword, SOP ID, material, or standard..."
              : subTab === "definitions"
                ? "Search master definitions and where used..."
                : subTab === "test_methods"
                  ? "Search test methods, equipment, or pass criteria..."
                  : "Search audit trail by reviewer, SOP ID, or rationale..."
          }
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />

        {subTab === "clauses" && (
          <>
            <select
              className="register-select"
              aria-label="Filter by market"
              value={marketFilter}
              onChange={(e) =>
                setMarketFilter(e.target.value as MarketCode | "ALL")
              }
            >
              {MARKET_OPTIONS.map((m) => (
                <option key={m} value={m}>
                  {m === "ALL" ? "All Markets" : m}
                </option>
              ))}
            </select>

            <select
              className="register-select"
              aria-label="Filter by product category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              <option value="ALL">All Product Categories</option>
              {productCategories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            <select
              className="register-select"
              aria-label="Filter by review status"
              value={flagFilter}
              onChange={(e) =>
                setFlagFilter(e.target.value as FlagType | "all")
              }
            >
              <option value="all">All Statuses</option>
              <option value="clean">Approved / Clean</option>
              <option value="ambiguity">Ambiguity</option>
              <option value="editorial">Editorial</option>
              <option value="missing_source">Missing Source</option>
              <option value="cross_doc_conflict">Cross-Doc Conflict</option>
            </select>
          </>
        )}
      </div>

      {/* Sub-Tab 1: All Clauses */}
      {subTab === "clauses" && (
        <>
          <div className="data-table-card">
            <div className="data-table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th style={{ width: "130px" }}>Clause</th>
                    <th>Requirement</th>
                    <th style={{ width: "68px", textAlign: "right" }}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedClauses.length === 0 ? (
                    <tr>
                      <td colSpan={3} style={{ textAlign: "center", padding: "24px" }}>
                        No clauses match the current search and filter criteria.
                      </td>
                    </tr>
                  ) : (
                    pagedClauses.map((clause) => {
                      const staged = Boolean(state.staged_edits[clause.clause_id]);
                      const missingSource =
                        !clause.external_source ||
                        clause.external_source.trim() === "??";

                      return (
                        <tr key={clause.clause_id}>
                          <td>
                            <div className="mono-id">
                              {clause.sop_id} · §{clause.section_number}
                            </div>
                            <div style={{ display: "flex", flexWrap: "wrap", gap: "4px", marginTop: "4px" }}>
                              <span className={`badge badge-${clause.flag_type}`}>
                                {FLAG_LABELS[clause.flag_type]}
                              </span>
                              {staged && (
                                <span className="badge badge-staged">Staged</span>
                              )}
                            </div>
                          </td>
                          <td>
                            <div style={{ fontWeight: 600, marginBottom: "2px", color: "var(--wb-text)" }}>
                              {clause.section_title}
                            </div>
                            <div className="clause-excerpt-clamp">{clause.text}</div>
                            <div
                              style={{
                                marginTop: "5px",
                                display: "flex",
                                flexWrap: "wrap",
                                alignItems: "center",
                                gap: "6px",
                                fontSize: "11.5px",
                                color: "var(--wb-text-muted)",
                              }}
                            >
                              <span>{clause.market_scope.join(", ")}</span>
                              <span>·</span>
                              <span>{clause.product_category}</span>
                              <span>·</span>
                              {missingSource ? (
                                <span className="badge badge-missing_source">
                                  Citation Needed
                                </span>
                              ) : (
                                <span>{clause.external_source}</span>
                              )}
                            </div>
                          </td>
                          <td style={{ textAlign: "right" }}>
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() =>
                                onOpenClause(clause.sop_id, clause.clause_id)
                              }
                            >
                              Edit
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        {filteredClauses.length > PAGE_SIZE && (
          <div className="pager-bar">
            <span>
              Showing {clauseStartIdx + 1}–{Math.min(clauseStartIdx + PAGE_SIZE, filteredClauses.length)} of{" "}
              {filteredClauses.length}
            </span>
            <div className="pager-controls">
              <button
                type="button"
                className="btn btn-sm"
                disabled={safeClausePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Prev
              </button>
              <span>
                Page {safeClausePage} / {totalClausePages}
              </span>
              <button
                type="button"
                className="btn btn-sm"
                disabled={safeClausePage >= totalClausePages}
                onClick={() => setPage((p) => Math.min(totalClausePages, p + 1))}
              >
                Next
              </button>
            </div>
          </div>
        )}
        </>
      )}

      {/* Sub-Tab 2: Master Definitions */}
      {subTab === "definitions" && (
        <div className="data-table-card">
          <div className="data-table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Canonical Term</th>
                  <th>Approved Definition</th>
                  <th>Where Used</th>
                  <th>Alignment Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredDefinitions.length === 0 ? (
                  <tr>
                    <td colSpan={4} style={{ textAlign: "center", padding: "24px" }}>
                      No master definitions match your search.
                    </td>
                  </tr>
                ) : (
                  filteredDefinitions.map((def) => (
                    <tr key={def.term_id}>
                      <td>
                        <strong style={{ fontStyle: "italic" }}>{def.term}</strong>
                        <div className="mono-id" style={{ color: "var(--wb-text-muted)" }}>
                          {def.term_id}
                        </div>
                      </td>
                      <td>{def.definition}</td>
                      <td>
                        <div className="queue-tags">
                          {def.where_used.map((sopId) => (
                            <span key={sopId} className="badge badge-neutral mono-id">
                              {sopId}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            def.status === "Aligned"
                              ? "badge-clean"
                              : "badge-cross_doc_conflict"
                          }`}
                        >
                          {def.status}
                        </span>
                        {def.drift_note && (
                          <div
                            style={{
                              marginTop: "4px",
                              fontSize: "11.5px",
                              color: "var(--flag-conflict-text)",
                            }}
                          >
                            {def.drift_note}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Sub-Tab 3: Test Methods & Equipment */}
      {subTab === "test_methods" && (
        <div className="data-table-card">
          <div className="data-table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Method ID</th>
                  <th>Test Method &amp; Reference</th>
                  <th>Required Equipment</th>
                  <th>Applicable SOPs</th>
                  <th>Pass Criteria</th>
                </tr>
              </thead>
              <tbody>
                {filteredMethods.length === 0 ? (
                  <tr>
                    <td colSpan={5} style={{ textAlign: "center", padding: "24px" }}>
                      No test methods match your search.
                    </td>
                  </tr>
                ) : (
                  filteredMethods.map((method) => (
                    <tr key={method.method_id}>
                      <td className="mono-id">{method.method_id}</td>
                      <td>
                        <strong>{method.name}</strong>
                        <div style={{ fontSize: "11.5px", color: "var(--wb-text-muted)" }}>
                          Ref: {method.standard_ref}
                        </div>
                      </td>
                      <td>{method.equipment}</td>
                      <td>
                        <div className="queue-tags">
                          {method.applicable_sops.map((sopId) => (
                            <span key={sopId} className="badge badge-neutral mono-id">
                              {sopId}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td>{method.pass_criteria}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Sub-Tab 4: Audit Trail */}
      {subTab === "audit" && (
        <div className="data-table-card">
          <div className="data-table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Reviewer</th>
                  <th>Event</th>
                  <th>Document / Clause</th>
                  <th>Change Record</th>
                  <th>Rationale</th>
                </tr>
              </thead>
              <tbody>
                {filteredAudit.length === 0 ? (
                  <tr>
                    <td colSpan={6} style={{ textAlign: "center", padding: "24px" }}>
                      No audit trail entries recorded yet. Approve a clause revision
                      or export a Word document to generate immutable audit records.
                    </td>
                  </tr>
                ) : (
                  filteredAudit.map((entry) => (
                    <tr key={entry.event_id}>
                      <td style={{ whiteSpace: "nowrap" }}>
                        {new Date(entry.timestamp).toLocaleString()}
                      </td>
                      <td>
                        <strong>{entry.actor}</strong>
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            entry.action === "commit_clause_revision"
                              ? "badge-clean"
                              : entry.action === "stage_redline"
                                ? "badge-staged"
                                : "badge-neutral"
                          }`}
                        >
                          {ACTION_LABELS[entry.action]}
                        </span>
                      </td>
                      <td>
                        <div className="mono-id">{entry.sop_id}</div>
                        <div style={{ fontSize: "11.5px", color: "var(--wb-text-muted)" }}>
                          {entry.clause_id}
                          {entry.old_revision && entry.new_revision
                            ? ` · Rev ${entry.old_revision} → ${entry.new_revision}`
                            : ""}
                        </div>
                        {entry.cascaded_clause_ids.length > 0 && (
                          <div style={{ marginTop: "4px" }}>
                            <span className="badge badge-neutral">
                              +{entry.cascaded_clause_ids.length} Partner{" "}
                              {entry.cascaded_clause_ids.length === 1
                                ? "Clause"
                                : "Clauses"}
                            </span>
                          </div>
                        )}
                      </td>
                      <td style={{ maxWidth: "300px" }}>
                        {entry.before_text && entry.after_text && entry.before_text !== entry.after_text ? (
                          <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
                            <span className="diff-del" style={{ fontSize: "11.5px" }}>
                              {entry.before_text}
                            </span>
                            <span className="diff-ins" style={{ fontSize: "11.5px" }}>
                              {entry.after_text}
                            </span>
                          </div>
                        ) : (
                          <span>{entry.after_text || "Document compiled"}</span>
                        )}
                      </td>
                      <td style={{ maxWidth: "240px" }}>{entry.rationale}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
