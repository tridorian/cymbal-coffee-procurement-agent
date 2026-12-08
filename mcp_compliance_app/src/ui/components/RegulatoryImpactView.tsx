// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { useMemo, useState } from "react";
import type {
  ChangeChannel,
  ImpactItem,
  RegulatoryChangePacket,
  WorkbenchState,
} from "../../data/types";

export interface RegulatoryImpactViewProps {
  state: WorkbenchState;
  onRunPacketScan: (packet: RegulatoryChangePacket) => Promise<void>;
  onRunCustomScan: (
    policyTitle: string,
    policyText: string,
    channel: ChangeChannel,
  ) => Promise<void>;
  onOpenAndStageImpact: (
    impact: ImpactItem,
    packetId?: string,
  ) => Promise<void>;
  busyAction: string | null;
}

const CHANNEL_LABELS: Record<ChangeChannel, string> = {
  regulation: "External Regulation",
  retailer_protocol: "Retailer Protocol",
  internal_policy: "Internal Policy",
};

const CHANNEL_BADGE_CLASS: Record<ChangeChannel, string> = {
  regulation: "badge-reg_impact",
  retailer_protocol: "badge-ambiguity",
  internal_policy: "badge-editorial",
};

function getSeverityBadgeClass(severity: ImpactItem["severity"]): string {
  switch (severity) {
    case "high":
      return "badge-cross_doc_conflict";
    case "medium":
      return "badge-ambiguity";
    case "low":
      return "badge-editorial";
  }
}

export function RegulatoryImpactView({
  state,
  onRunPacketScan,
  onRunCustomScan,
  onOpenAndStageImpact,
  busyAction,
}: RegulatoryImpactViewProps) {
  const [policyTitle, setPolicyTitle] = useState("");
  const [policyText, setPolicyText] = useState("");
  const [policyChannel, setPolicyChannel] =
    useState<ChangeChannel>("regulation");

  const activeJob = state.active_impact_job;

  const activePacketId = activeJob?.packet_id;

  const displayedImpacts = useMemo<ImpactItem[]>(() => {
    if (activeJob && activeJob.impacts.length > 0) {
      return activeJob.impacts;
    }
    if (state.change_packets.length > 0) {
      return state.change_packets[0].impacts;
    }
    return [];
  }, [activeJob, state.change_packets]);

  const displayedHeader = useMemo(() => {
    if (activeJob) {
      return {
        label: activeJob.query_label,
        summary: activeJob.summary,
        packetId: activeJob.packet_id,
        status: activeJob.status,
      };
    }
    const first = state.change_packets[0];
    if (first) {
      return {
        label: first.title,
        summary: first.summary,
        packetId: first.packet_id,
        status: "completed" as const,
      };
    }
    return null;
  }, [activeJob, state.change_packets]);

  const impactedSopCount = useMemo(() => {
    return new Set(displayedImpacts.map((item) => item.sop_id)).size;
  }, [displayedImpacts]);

  const handleAnalyzeCustom = async () => {
    if (!policyText.trim()) return;
    await onRunCustomScan(
      policyTitle.trim() || "Custom Policy Update",
      policyText.trim(),
      policyChannel,
    );
  };

  return (
    <section aria-label="Regulatory Impact and Rule Changes">
      {/* 3 One-Click Incoming Change Cards */}
      <div className="packet-grid">
        {state.change_packets.map((packet) => {
          const isActive =
            activePacketId === packet.packet_id ||
            (!activeJob && state.change_packets[0]?.packet_id === packet.packet_id);

          return (
            <article
              key={packet.packet_id}
              className={`packet-card${isActive ? " is-active" : ""}`}
            >
              <div>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: "6px",
                    flexWrap: "wrap",
                  }}
                >
                  <span className={`badge ${CHANNEL_BADGE_CLASS[packet.channel]}`}>
                    {CHANNEL_LABELS[packet.channel]}
                  </span>
                  <span className="mono-id" style={{ color: "var(--wb-text-muted)" }}>
                    {packet.effective_date}
                  </span>
                </div>

                <h3 className="packet-title">{packet.title}</h3>
                <div className="packet-meta">{packet.authority}</div>
                <p className="packet-summary">{packet.summary}</p>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                <div className="queue-tags">
                  {packet.impacted_sop_ids.map((sopId) => (
                    <span key={sopId} className="badge badge-neutral mono-id">
                      {sopId}
                    </span>
                  ))}
                </div>
                <button
                  type="button"
                  className={`btn btn-sm ${isActive ? "btn-primary" : "btn-tint"}`}
                  disabled={busyAction !== null}
                  onClick={() => onRunPacketScan(packet)}
                >
                  {busyAction === `impact-${packet.packet_id}`
                    ? "Scanning SOPs..."
                    : `Scan ${packet.impacted_sop_ids.length} Impacted SOPs`}
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Custom Pasted Policy Input */}
      <div className="custom-policy-box">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "8px",
          }}
        >
          <div>
            <h3 style={{ margin: 0, fontSize: "14px", fontWeight: 700 }}>
              Analyze a New Regulatory Notice, Retailer Protocol, or Internal Policy
            </h3>
            <div style={{ fontSize: "12px", color: "var(--wb-text-muted)" }}>
              Paste policy text below to identify affected Cymbal SOPs and draft redlines.
            </div>
          </div>
          <select
            className="register-select"
            aria-label="Policy change channel"
            value={policyChannel}
            onChange={(e) => setPolicyChannel(e.target.value as ChangeChannel)}
          >
            <option value="regulation">External Regulation</option>
            <option value="retailer_protocol">Retailer Protocol</option>
            <option value="internal_policy">Internal Policy</option>
          </select>
        </div>

        <input
          type="text"
          className="field-input"
          placeholder="Policy or notice title (e.g., California SB-54 Compostable Pod Labeling Update)"
          value={policyTitle}
          onChange={(e) => setPolicyTitle(e.target.value)}
        />

        <textarea
          className="field-textarea"
          rows={3}
          placeholder="Paste requirement text (e.g., 'All RTD cold-brew aluminum cans sold in EU+ must include bilingual allergen font height >= 1.5 mm and validated pull-tab smooth edge force <= 12 N...')"
          value={policyText}
          onChange={(e) => setPolicyText(e.target.value)}
        />

        <div style={{ display: "flex", justifyContent: "flex-end" }}>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={busyAction !== null || !policyText.trim()}
            onClick={handleAnalyzeCustom}
          >
            {busyAction === "impact-custom"
              ? "Analyzing Policy Impact..."
              : "Scan Policy Impact"}
          </button>
        </div>
      </div>

      {/* Impact Results & Side-by-Side Redline Diffs */}
      {displayedHeader && (
        <div className="impact-results">
          <div
            className="kpi-card is-tinted"
            style={{
              flexDirection: "row",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "10px",
            }}
          >
            <div>
              <div className="kpi-label">Active Regulatory Impact Assessment</div>
              <div style={{ fontSize: "15px", fontWeight: 800, marginTop: "2px" }}>
                {displayedHeader.label}
              </div>
              <div style={{ fontSize: "12.5px", color: "var(--wb-text-secondary)", marginTop: "2px" }}>
                {displayedHeader.summary}
              </div>
            </div>
            <div className="queue-tags">
              <span className="badge badge-reg_impact">
                {impactedSopCount} Impacted {impactedSopCount === 1 ? "SOP" : "SOPs"}
              </span>
              <span className="badge badge-neutral">
                {displayedImpacts.length} Proposed{" "}
                {displayedImpacts.length === 1 ? "Redline" : "Redlines"}
              </span>
            </div>
          </div>

          {displayedImpacts.length === 0 ? (
            <div className="empty-state">
              No direct clause conflicts were detected for this policy excerpt.
            </div>
          ) : (
            displayedImpacts.map((impact) => {
              const alreadyStaged = Boolean(state.staged_edits[impact.clause_id]);

              return (
                <article
                  key={`${impact.sop_id}-${impact.clause_id}`}
                  className="impact-diff-card"
                >
                  <div className="queue-card-header">
                    <div className="queue-card-meta">
                      <span className="mono-id">
                        {impact.sop_id} · §{impact.section_number}
                      </span>
                      <span className={`badge ${getSeverityBadgeClass(impact.severity)}`}>
                        {impact.severity === "high"
                          ? "High Impact"
                          : impact.severity === "medium"
                            ? "Medium Impact"
                            : "Low Impact"}
                      </span>
                      {alreadyStaged && (
                        <span className="badge badge-staged">Staged in Document</span>
                      )}
                      {impact.partner_clause_ids.length > 0 && (
                        <span className="badge badge-neutral">
                          {impact.partner_clause_ids.length} Partner SOP{" "}
                          {impact.partner_clause_ids.length === 1 ? "Link" : "Links"}
                        </span>
                      )}
                    </div>

                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={busyAction !== null}
                      onClick={() =>
                        onOpenAndStageImpact(impact, displayedHeader.packetId)
                      }
                    >
                      {busyAction === `stage-${impact.clause_id}`
                        ? "Opening & Staging..."
                        : "Open & Stage in Document"}
                    </button>
                  </div>

                  <div>
                    <h4 style={{ margin: 0, fontSize: "14px", fontWeight: 700 }}>
                      {impact.section_title}{" "}
                      <span
                        style={{
                          fontWeight: 500,
                          fontSize: "12.5px",
                          color: "var(--wb-text-muted)",
                        }}
                      >
                        — {impact.sop_title}
                      </span>
                    </h4>
                    <p
                      style={{
                        margin: "4px 0 0",
                        fontSize: "12.5px",
                        color: "var(--wb-text-secondary)",
                      }}
                    >
                      {impact.impact_summary}
                    </p>
                  </div>

                  <div className="diff-columns">
                    <div className="diff-pane is-before">
                      <span className="diff-pane-label">Current Clause Text</span>
                      <span className="diff-del">{impact.current_text}</span>
                    </div>
                    <div className="diff-pane is-after">
                      <span className="diff-pane-label">Proposed Redline Update</span>
                      <span className="diff-ins">{impact.proposed_text}</span>
                    </div>
                  </div>

                  <div
                    style={{
                      fontSize: "12px",
                      color: "var(--wb-text-muted)",
                    }}
                  >
                    <strong>Rationale:</strong> {impact.rationale}
                  </div>
                </article>
              );
            })
          )}
        </div>
      )}
    </section>
  );
}
