// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import type {
  CommitClauseRevisionArgs,
  ComplianceClause,
  DocxExportPayload,
  FlagType,
  MasterDefinition,
  ProposeClauseEditArgs,
  SopDocument,
  WorkbenchState,
} from "../../data/types";

export interface DocxViewerEditorProps {
  state: WorkbenchState;
  activeActor: string;
  onSelectSop: (sopId: string) => void;
  onSelectClause: (clauseId: string) => void;
  onOpenClause: (sopId: string, clauseId: string) => void;
  onStageRedline: (args: ProposeClauseEditArgs) => Promise<void>;
  onApproveRevision: (args: CommitClauseRevisionArgs) => Promise<void>;
  onAskAssistant: (
    clause: ComplianceClause,
    sop: SopDocument,
    draftText: string,
  ) => Promise<void>;
  onExportDocx: (sopId: string) => Promise<DocxExportPayload | null>;
  lastExport: DocxExportPayload | null;
  onDismissExport: () => void;
  busyAction: string | null;
}

type DocSectionTab = "clauses" | "overview" | "specs" | "history";

const FLAG_LABELS: Record<FlagType, string> = {
  ambiguity: "Ambiguity",
  editorial: "Editorial",
  missing_source: "Missing Source",
  cross_doc_conflict: "Conflict",
  clean: "Approved",
};

interface DiffToken {
  kind: "same" | "del" | "ins";
  text: string;
}

/**
 * Computes a readable word-level diff (LCS) for inline Word-style tracked redlines.
 */
function computeWordDiff(original: string, proposed: string): DiffToken[] {
  const oldWords = original.trim().split(/\s+/).filter(Boolean);
  const newWords = proposed.trim().split(/\s+/).filter(Boolean);

  if (oldWords.length === 0 && newWords.length === 0) return [];
  if (oldWords.length > 220 || newWords.length > 220) {
    return [
      { kind: "del", text: original },
      { kind: "ins", text: proposed },
    ];
  }

  const m = oldWords.length;
  const n = newWords.length;
  const dp: number[][] = Array.from({ length: m + 1 }, () =>
    new Array<number>(n + 1).fill(0),
  );

  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      if (oldWords[i] === newWords[j]) {
        dp[i][j] = dp[i + 1][j + 1] + 1;
      } else {
        dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }
  }

  const raw: DiffToken[] = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (oldWords[i] === newWords[j]) {
      raw.push({ kind: "same", text: oldWords[i] });
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      raw.push({ kind: "del", text: oldWords[i] });
      i++;
    } else {
      raw.push({ kind: "ins", text: newWords[j] });
      j++;
    }
  }
  while (i < m) {
    raw.push({ kind: "del", text: oldWords[i++] });
  }
  while (j < n) {
    raw.push({ kind: "ins", text: newWords[j++] });
  }

  const merged: DiffToken[] = [];
  for (const token of raw) {
    const prev = merged[merged.length - 1];
    if (prev && prev.kind === token.kind) {
      prev.text = `${prev.text} ${token.text}`;
    } else {
      merged.push({ ...token });
    }
  }
  return merged;
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function renderTextWithDefinitions(
  text: string,
  definitions: MasterDefinition[],
  keyPrefix: string,
): ReactNode {
  if (!text || definitions.length === 0) return text;

  const sorted = [...definitions].sort((a, b) => b.term.length - a.term.length);
  const pattern = sorted.map((d) => escapeRegExp(d.term)).join("|");
  if (!pattern) return text;

  const regex = new RegExp(`(${pattern})`, "gi");
  const byLower = new Map<string, MasterDefinition>();
  for (const d of sorted) {
    byLower.set(d.term.toLowerCase(), d);
  }

  const parts = text.split(regex);
  return parts.map((part, idx) => {
    const match = byLower.get(part.toLowerCase());
    if (!match) {
      return <span key={`${keyPrefix}-${idx}`}>{part}</span>;
    }
    const drifted = match.status === "Drift Detected";
    return (
      <span
        key={`${keyPrefix}-${idx}`}
        className={`def-term${drifted ? " is-drifted" : ""}`}
        tabIndex={0}
      >
        {part}
        <span className="def-tooltip" role="tooltip">
          <strong>{match.term}</strong> ({match.status})
          <br />
          {match.definition}
          {match.drift_note ? (
            <>
              <br />
              <em>Note: {match.drift_note}</em>
            </>
          ) : null}
        </span>
      </span>
    );
  });
}

function triggerDocxBlobDownload(exportPayload: DocxExportPayload): boolean {
  try {
    const binaryStr = atob(exportPayload.base64_docx);
    const bytes = new Uint8Array(binaryStr.length);
    for (let i = 0; i < binaryStr.length; i++) {
      bytes[i] = binaryStr.charCodeAt(i);
    }
    const blob = new Blob([bytes], { type: exportPayload.mime_type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = exportPayload.filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 4000);
    return true;
  } catch {
    return false;
  }
}

export function DocxViewerEditor({
  state,
  activeActor,
  onSelectSop,
  onSelectClause,
  onOpenClause,
  onStageRedline,
  onApproveRevision,
  onAskAssistant,
  onExportDocx,
  lastExport,
  onDismissExport,
  busyAction,
}: DocxViewerEditorProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const [docSubTab, setDocSubTab] = useState<DocSectionTab>("clauses");

  const activeSop = useMemo<SopDocument | undefined>(() => {
    return (
      state.sops.find((s) => s.sop_id === state.selected_sop_id) ??
      state.sops[0]
    );
  }, [state.sops, state.selected_sop_id]);

  const sopClauses = useMemo(() => {
    if (!activeSop) return [];
    return state.clauses.filter((c) => c.sop_id === activeSop.sop_id);
  }, [state.clauses, activeSop]);

  const selectedClause = useMemo<ComplianceClause | undefined>(() => {
    if (sopClauses.length === 0) return undefined;
    if (state.selected_clause_id) {
      const exact = sopClauses.find(
        (c) => c.clause_id === state.selected_clause_id,
      );
      if (exact) return exact;
    }
    return sopClauses.find((c) => c.flag_type !== "clean") ?? sopClauses[0];
  }, [sopClauses, state.selected_clause_id]);

  const stagedForSelected = selectedClause
    ? state.staged_edits[selectedClause.clause_id]
    : undefined;

  const [draftText, setDraftText] = useState("");
  const [rationale, setRationale] = useState("");
  const [sourceInput, setSourceInput] = useState("");
  const [cascadePartners, setCascadePartners] = useState(true);
  const [copyStatus, setCopyStatus] = useState<string | null>(null);

  useEffect(() => {
    if (state.selected_clause_id) {
      setDocSubTab("clauses");
    }
  }, [state.selected_sop_id, state.selected_clause_id]);

  useEffect(() => {
    if (!selectedClause) return;
    const staged = state.staged_edits[selectedClause.clause_id];
    setDraftText(
      staged?.proposed_text ??
        (selectedClause.suggested_rewrite || selectedClause.text),
    );
    setRationale(
      staged?.rationale ??
        (selectedClause.flag_type !== "clean"
          ? `Clarify ${selectedClause.section_title.toLowerCase()} with measurable limits.`
          : ""),
    );
    setSourceInput(
      selectedClause.external_source === "??"
        ? ""
        : selectedClause.external_source,
    );
    setCascadePartners(selectedClause.partner_clause_ids.length > 0);
  }, [selectedClause, state.staged_edits]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (lastExport) {
      if (!dialog.open) {
        try {
          dialog.showModal();
        } catch {
          dialog.setAttribute("open", "true");
        }
      }
      setCopyStatus(null);
    } else if (dialog.open) {
      dialog.close();
    }
  }, [lastExport]);

  const partnerClauses = useMemo(() => {
    if (!selectedClause || selectedClause.partner_clause_ids.length === 0) {
      return [];
    }
    const idSet = new Set(selectedClause.partner_clause_ids);
    return state.clauses.filter((c) => idSet.has(c.clause_id));
  }, [selectedClause, state.clauses]);

  const openFlagsBySop = useMemo(() => {
    const counts = new Map<string, number>();
    for (const c of state.clauses) {
      if (c.flag_type !== "clean") {
        counts.set(c.sop_id, (counts.get(c.sop_id) ?? 0) + 1);
      }
    }
    return counts;
  }, [state.clauses]);

  const selectedIndex = sopClauses.findIndex(
    (c) => c.clause_id === selectedClause?.clause_id,
  );

  const handlePrevClause = () => {
    if (sopClauses.length === 0) return;
    const prevIdx =
      selectedIndex <= 0 ? sopClauses.length - 1 : selectedIndex - 1;
    onSelectClause(sopClauses[prevIdx].clause_id);
  };

  const handleNextFlag = () => {
    const flagged = sopClauses.filter((c) => c.flag_type !== "clean");
    if (flagged.length === 0) return;
    const currentIdx = flagged.findIndex(
      (c) => c.clause_id === selectedClause?.clause_id,
    );
    const next = flagged[(currentIdx + 1) % flagged.length];
    onSelectClause(next.clause_id);
  };

  const handleStage = async () => {
    if (!selectedClause || !draftText.trim()) return;
    await onStageRedline({
      clause_id: selectedClause.clause_id,
      proposed_text: draftText.trim(),
      rationale:
        rationale.trim() ||
        "Staged deterministic wording refinement for SME review.",
      actor: activeActor,
      cascade_partner_ids: cascadePartners
        ? selectedClause.partner_clause_ids
        : [],
    });
  };

  const handleApprove = async () => {
    if (!selectedClause || !draftText.trim()) return;
    await onApproveRevision({
      clause_id: selectedClause.clause_id,
      new_text: draftText.trim(),
      rationale:
        rationale.trim() ||
        "Approved updated compliance wording with measurable criteria.",
      actor: activeActor,
      cascade_partner_clauses:
        cascadePartners && selectedClause.partner_clause_ids.length > 0,
      partner_clause_ids: cascadePartners
        ? selectedClause.partner_clause_ids
        : [],
      external_source: sourceInput.trim() || undefined,
    });
  };

  const handleDownloadClick = async () => {
    if (!activeSop) return;
    const exported = await onExportDocx(activeSop.sop_id);
    if (exported) {
      triggerDocxBlobDownload(exported);
    }
  };

  const handleCopyCertificate = async () => {
    if (!lastExport) return;
    const cert = lastExport.revision_certificate;
    const text = [
      `Cymbal Coffee Roasters — Document Revision Certificate`,
      `Certificate ID: ${cert.certificate_id}`,
      `Document: ${cert.sop_id} — ${cert.sop_title} (Rev ${cert.revision})`,
      `File: ${lastExport.filename} (${(lastExport.byte_length / 1024).toFixed(1)} KB)`,
      `Checksum Prefix: ${cert.sha256_prefix}`,
      `Prepared By: ${cert.generated_by} on ${cert.generated_at}`,
      `Summary: ${cert.summary}`,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopyStatus("Revision certificate copied to clipboard.");
    } catch {
      setCopyStatus("Clipboard access restricted — select and copy text above.");
    }
  };

  if (!activeSop) {
    return (
      <div className="empty-state">
        No SOP documents are currently loaded in this workspace.
      </div>
    );
  }

  const flaggedInDocCount = openFlagsBySop.get(activeSop.sop_id) ?? 0;
  const diffTokens =
    selectedClause && stagedForSelected
      ? computeWordDiff(selectedClause.text, stagedForSelected.proposed_text)
      : null;

  return (
    <section
      aria-label="Document Editor"
      style={{ display: "flex", flexDirection: "column", gap: "12px" }}
    >
      {/* Top Document Selector + Export */}
      <div className="doc-toolbar">
        <div className="doc-selector-group">
          <label htmlFor="sop-select" className="field-label">
            Document:
          </label>
          <select
            id="sop-select"
            className="doc-select"
            value={activeSop.sop_id}
            onChange={(e) => onSelectSop(e.target.value)}
          >
            {state.sops.map((sop) => {
              const flagCount = openFlagsBySop.get(sop.sop_id) ?? 0;
              return (
                <option key={sop.sop_id} value={sop.sop_id}>
                  {sop.sop_id} — {sop.title} (Rev {sop.revision})
                  {flagCount > 0 ? ` · ${flagCount} open` : " · Clean"}
                </option>
              );
            })}
          </select>
        </div>

        <div className="doc-toolbar-actions">
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={busyAction !== null}
            onClick={handleDownloadClick}
          >
            {busyAction === "export" ? "Compiling .docx..." : "Export .docx"}
          </button>
        </div>
      </div>

      {/* Document Section Sub-Tabs (Breaks SOP into focused sections) */}
      <div className="doc-subtabs" role="tablist" aria-label="Document sections">
        <button
          type="button"
          role="tab"
          aria-selected={docSubTab === "clauses"}
          className={`filter-chip${docSubTab === "clauses" ? " is-active" : ""}`}
          onClick={() => setDocSubTab("clauses")}
        >
          Clauses ({sopClauses.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={docSubTab === "overview"}
          className={`filter-chip${docSubTab === "overview" ? " is-active" : ""}`}
          onClick={() => setDocSubTab("overview")}
        >
          Overview &amp; Scope
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={docSubTab === "specs"}
          className={`filter-chip${docSubTab === "specs" ? " is-active" : ""}`}
          onClick={() => setDocSubTab("specs")}
        >
          Spec Limits ({activeSop.spec_table.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={docSubTab === "history"}
          className={`filter-chip${docSubTab === "history" ? " is-active" : ""}`}
          onClick={() => setDocSubTab("history")}
        >
          Revision History ({activeSop.revision_history.length})
        </button>
      </div>

      {/* Sub-Tab 1: Focused Clause-by-Clause Review & Redline Editor */}
      {docSubTab === "clauses" && (
        <>
          <div className="clause-pill-strip" aria-label="Document clauses">
            {sopClauses.map((clause) => {
              const isSelected = selectedClause?.clause_id === clause.clause_id;
              return (
                <button
                  key={clause.clause_id}
                  type="button"
                  className={`clause-pill${isSelected ? " is-active" : ""}`}
                  onClick={() => onSelectClause(clause.clause_id)}
                >
                  <span
                    className={`status-dot flag-${clause.flag_type}`}
                    aria-hidden="true"
                  />
                  <span className="mono-id">§{clause.section_number}</span>
                  <span className="clause-pill-label" title={clause.section_title}>
                    {clause.section_title}
                  </span>
                </button>
              );
            })}
          </div>

          {selectedClause ? (
            <article className="clause-focus-card" aria-label="Selected Clause">
              <div className="clause-focus-header">
                <div>
                  <h3 className="clause-focus-title">
                    §{selectedClause.section_number} {selectedClause.section_title}
                  </h3>
                  <div className="clause-meta-line">
                    <span className="mono-id">
                      {selectedClause.sop_id} · {selectedClause.clause_id}
                    </span>
                    <span>Markets: {selectedClause.market_scope.join(", ")}</span>
                    <span>
                      Clarity {Math.round(selectedClause.confidence_score * 100)}%
                    </span>
                  </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                  <span className={`badge badge-${selectedClause.flag_type}`}>
                    {FLAG_LABELS[selectedClause.flag_type]}
                  </span>
                  {stagedForSelected && (
                    <span className="badge badge-staged">Redline Staged</span>
                  )}
                  {sopClauses.length > 1 && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={handlePrevClause}
                    >
                      ← Prev
                    </button>
                  )}
                  {flaggedInDocCount > 0 && (
                    <button
                      type="button"
                      className="btn btn-tint btn-sm"
                      onClick={handleNextFlag}
                    >
                      Next Flagged ({flaggedInDocCount}) →
                    </button>
                  )}
                </div>
              </div>

              {/* Current Text or Tracked Redline Diff */}
              {diffTokens ? (
                <div className="redline-box">
                  <span className="redline-label">
                    Staged Tracked Changes · {stagedForSelected?.proposed_by}
                  </span>
                  <div>
                    {diffTokens.map((tok, idx) => {
                      if (tok.kind === "del") {
                        return (
                          <span key={idx}>
                            <del className="diff-del">{tok.text}</del>{" "}
                          </span>
                        );
                      }
                      if (tok.kind === "ins") {
                        return (
                          <span key={idx}>
                            <ins className="diff-ins">{tok.text}</ins>{" "}
                          </span>
                        );
                      }
                      return <span key={idx}>{tok.text} </span>;
                    })}
                  </div>
                </div>
              ) : (
                <div className="clause-text-box">
                  {renderTextWithDefinitions(
                    selectedClause.text,
                    state.definitions,
                    selectedClause.clause_id,
                  )}
                </div>
              )}

              {/* Finding Callout */}
              <div
                className={`inspector-callout ${
                  selectedClause.flag_type === "clean"
                    ? "is-clean"
                    : selectedClause.flag_type === "cross_doc_conflict"
                      ? "is-conflict"
                      : "is-flag"
                }`}
              >
                {selectedClause.flag_type === "clean" ? (
                  <>
                    <strong>Approved:</strong> Meets clarity and provenance
                    standards. Last updated by {selectedClause.last_updated_by}.
                  </>
                ) : (
                  <>
                    <strong>Finding:</strong> {selectedClause.flag_reason}
                  </>
                )}
              </div>

              {/* Source Citation */}
              <div className="field-group">
                <label htmlFor="source-input" className="field-label">
                  Source Citation
                </label>
                <input
                  id="source-input"
                  type="text"
                  className="field-input"
                  placeholder="e.g., ISTA-3A / FDA 21 CFR 101 / EU PPWR"
                  value={sourceInput}
                  onChange={(e) => setSourceInput(e.target.value)}
                />
              </div>

              {/* Editable Clause Text */}
              <div className="field-group">
                <div className="field-label-row">
                  <label htmlFor="clause-editor" className="field-label">
                    Proposed Clause Wording
                  </label>
                  {selectedClause.suggested_rewrite &&
                    draftText !== selectedClause.suggested_rewrite && (
                      <button
                        type="button"
                        className="btn btn-tint btn-sm"
                        onClick={() =>
                          setDraftText(selectedClause.suggested_rewrite)
                        }
                      >
                        Use Suggested Fix
                      </button>
                    )}
                </div>
                <textarea
                  id="clause-editor"
                  className="field-textarea"
                  rows={4}
                  value={draftText}
                  onChange={(e) => setDraftText(e.target.value)}
                />
              </div>

              {/* Rationale */}
              <div className="field-group">
                <label htmlFor="rationale-input" className="field-label">
                  Revision Rationale (Audit Trail)
                </label>
                <input
                  id="rationale-input"
                  type="text"
                  className="field-input"
                  placeholder="Briefly explain why this change is needed..."
                  value={rationale}
                  onChange={(e) => setRationale(e.target.value)}
                />
              </div>

              {/* Partner Documents Impacted */}
              {partnerClauses.length > 0 && (
                <div className="partner-card">
                  <h4 className="partner-card-title">
                    Linked Partner Clauses ({partnerClauses.length})
                  </h4>
                  <div className="partner-list">
                    {partnerClauses.map((partner) => (
                      <div key={partner.clause_id} className="partner-item">
                        <div>
                          <div className="mono-id">
                            {partner.sop_id} · §{partner.section_number}
                          </div>
                          <div style={{ color: "var(--wb-text-secondary)" }}>
                            {partner.section_title}
                          </div>
                        </div>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            onOpenClause(partner.sop_id, partner.clause_id)
                          }
                        >
                          Open
                        </button>
                      </div>
                    ))}
                  </div>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={cascadePartners}
                      onChange={(e) => setCascadePartners(e.target.checked)}
                    />
                    <span>
                      Update linked partner clauses together when approving
                    </span>
                  </label>
                </div>
              )}

              {/* Actions */}
              <div className="inspector-actions">
                <button
                  type="button"
                  className="btn btn-tint"
                  disabled={busyAction !== null}
                  onClick={() =>
                    onAskAssistant(selectedClause, activeSop, draftText)
                  }
                >
                  Ask Assistant to Polish
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={busyAction !== null || !draftText.trim()}
                  onClick={handleStage}
                >
                  {busyAction === "stage"
                    ? "Staging..."
                    : stagedForSelected
                      ? "Update Redline"
                      : "Stage Redline"}
                </button>
                <button
                  type="button"
                  className="btn btn-approve"
                  disabled={busyAction !== null || !draftText.trim()}
                  onClick={handleApprove}
                >
                  {busyAction === "commit" ? "Approving..." : "Approve & Save"}
                </button>
              </div>
            </article>
          ) : (
            <div className="empty-state">
              No clauses are registered for {activeSop.sop_id}.
            </div>
          )}
        </>
      )}

      {/* Sub-Tab 2: Document Overview & Scope */}
      {docSubTab === "overview" && (
        <div className="sop-section-card">
          <div className="sop-meta-grid">
            <div>
              <span className="sop-meta-label">Document ID</span>
              <span className="mono-id">{activeSop.sop_id}</span>
            </div>
            <div>
              <span className="sop-meta-label">Revision &amp; Status</span>
              <span>
                Rev {activeSop.revision} · {activeSop.status}
              </span>
            </div>
            <div>
              <span className="sop-meta-label">Effective Date</span>
              <span>{activeSop.effective_date}</span>
            </div>
            <div>
              <span className="sop-meta-label">Owner</span>
              <span>{activeSop.owner}</span>
            </div>
          </div>

          <div>
            <h3 className="sop-section-heading">1. Scope &amp; Applicability</h3>
            <p style={{ margin: "6px 0 0", color: "var(--wb-text-secondary)" }}>
              {renderTextWithDefinitions(
                activeSop.scope,
                state.definitions,
                `${activeSop.sop_id}-scope`,
              )}
            </p>
          </div>

          {activeSop.exemptions.length > 0 && (
            <div>
              <h3 className="sop-section-heading">2. Exemptions</h3>
              <ul className="sop-exemptions" style={{ marginTop: "6px" }}>
                {activeSop.exemptions.map((exemption, idx) => (
                  <li key={`${activeSop.sop_id}-ex-${idx}`}>
                    {renderTextWithDefinitions(
                      exemption,
                      state.definitions,
                      `${activeSop.sop_id}-ex-${idx}`,
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div>
            <h3 className="sop-section-heading">3. Linked Partner SOPs</h3>
            <div className="queue-tags" style={{ marginTop: "6px" }}>
              {activeSop.partner_sop_ids.length > 0 ? (
                activeSop.partner_sop_ids.map((partnerId) => (
                  <button
                    key={partnerId}
                    type="button"
                    className="btn btn-sm mono-id"
                    onClick={() => onSelectSop(partnerId)}
                  >
                    {partnerId} →
                  </button>
                ))
              ) : (
                <span style={{ color: "var(--wb-text-muted)", fontSize: "13px" }}>
                  No linked partner SOPs.
                </span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Sub-Tab 3: Specification Limits */}
      {docSubTab === "specs" && (
        <div className="data-table-card">
          {activeSop.spec_table.length === 0 ? (
            <div className="empty-state">
              No specification limits recorded for {activeSop.sop_id}.
            </div>
          ) : (
            <div className="data-table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Parameter</th>
                    <th>Acceptance Limit</th>
                    <th>Markets</th>
                    <th>Test Method</th>
                    <th>Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {activeSop.spec_table.map((row, idx) => (
                    <tr key={`${activeSop.sop_id}-spec-${idx}`}>
                      <td>
                        <strong>{row.parameter}</strong>
                      </td>
                      <td>{row.threshold}</td>
                      <td>{row.markets}</td>
                      <td className="mono-id">{row.test_method}</td>
                      <td>{row.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Sub-Tab 4: Revision History */}
      {docSubTab === "history" && (
        <div className="data-table-card">
          {activeSop.revision_history.length === 0 ? (
            <div className="empty-state">
              No revision history entries recorded for {activeSop.sop_id}.
            </div>
          ) : (
            <div className="data-table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Rev</th>
                    <th>Date</th>
                    <th>Author</th>
                    <th>Change Summary</th>
                  </tr>
                </thead>
                <tbody>
                  {activeSop.revision_history.map((rev, idx) => (
                    <tr key={`${activeSop.sop_id}-rev-${idx}`}>
                      <td className="mono-id">{rev.revision}</td>
                      <td>{rev.date}</td>
                      <td>{rev.author}</td>
                      <td>{rev.summary}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Native HTML <dialog> Revision Certificate Fallback */}
      <dialog
        ref={dialogRef}
        className="cert-dialog"
        aria-labelledby="cert-dialog-title"
        onCancel={(e) => {
          e.preventDefault();
          onDismissExport();
        }}
      >
        {lastExport && (
          <>
            <div className="cert-header">
              <div>
                <div
                  style={{
                    fontSize: "11px",
                    textTransform: "uppercase",
                    letterSpacing: "0.05em",
                    color: "var(--wb-accent-text)",
                    fontWeight: 700,
                  }}
                >
                  Word Document Ready
                </div>
                <h3
                  id="cert-dialog-title"
                  style={{ margin: "2px 0 0", fontSize: "15px" }}
                >
                  Revision Certificate — {lastExport.sop_id} (Rev{" "}
                  {lastExport.revision})
                </h3>
              </div>
              <button
                type="button"
                className="wb-topbar-btn"
                onClick={onDismissExport}
                aria-label="Close revision certificate"
              >
                Close
              </button>
            </div>

            <div className="cert-body">
              <div style={{ fontSize: "13px" }}>
                <strong>{lastExport.filename}</strong> (
                {(lastExport.byte_length / 1024).toFixed(1)} KB) ·{" "}
                {lastExport.included_clause_count} clauses ·{" "}
                {lastExport.approved_changes_in_doc} approved revision
                {lastExport.approved_changes_in_doc === 1 ? "" : "s"} included.
              </div>

              <div className="cert-grid">
                <div>
                  <span className="sop-meta-label">Certificate ID</span>
                  <span className="mono-id">
                    {lastExport.revision_certificate.certificate_id}
                  </span>
                </div>
                <div>
                  <span className="sop-meta-label">Checksum</span>
                  <span className="mono-id">
                    {lastExport.revision_certificate.sha256_prefix}
                  </span>
                </div>
                <div>
                  <span className="sop-meta-label">Prepared By</span>
                  <span>{lastExport.generated_by}</span>
                </div>
                <div>
                  <span className="sop-meta-label">Timestamp</span>
                  <span>
                    {new Date(lastExport.generated_at).toLocaleString()}
                  </span>
                </div>
              </div>

              <p
                style={{
                  margin: 0,
                  fontSize: "12.5px",
                  color: "var(--wb-text-secondary)",
                }}
              >
                {lastExport.revision_certificate.summary}
              </p>

              {lastExport.revision_certificate.recent_audit_entries.length >
                0 && (
                <div>
                  <div className="field-label" style={{ marginBottom: "6px" }}>
                    Included Audit Trail Entries
                  </div>
                  <div className="partner-list">
                    {lastExport.revision_certificate.recent_audit_entries
                      .slice(0, 4)
                      .map((entry) => (
                        <div key={entry.event_id} className="partner-item">
                          <div>
                            <div className="mono-id">
                              {entry.clause_id} · {entry.actor}
                            </div>
                            <div style={{ color: "var(--wb-text-secondary)" }}>
                              {entry.rationale}
                            </div>
                          </div>
                        </div>
                      ))}
                  </div>
                </div>
              )}

              {copyStatus && (
                <div
                  style={{
                    fontSize: "12px",
                    fontWeight: 600,
                    color: "var(--wb-accent-text)",
                  }}
                >
                  {copyStatus}
                </div>
              )}

              <div className="cert-actions">
                <button
                  type="button"
                  className="btn"
                  onClick={handleCopyCertificate}
                >
                  Copy Certificate Summary
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => triggerDocxBlobDownload(lastExport)}
                >
                  Download Word (.docx)
                </button>
              </div>
            </div>
          </>
        )}
      </dialog>
    </section>
  );
}
