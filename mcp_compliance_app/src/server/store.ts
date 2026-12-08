// SPDX-License-Identifier: Apache-2.0
/**
 * In-memory (with optional /tmp JSON persistence) compliance state store
 * backing the Cymbal Coffee Roasters Compliance & Packaging Workbench.
 */

import fs from "node:fs";
import path from "node:path";
import {
  createSeedAuditLog,
  createSeedChangePackets,
  createSeedClauses,
  createSeedDefinitions,
  createSeedSops,
  createSeedTestMethods,
} from "../data/corpus.js";
import {
  TOOL_NAMES,
  type AnalyzeRegulatoryImpactArgs,
  type AuditLogEntry,
  type AuthMode,
  type CommitClauseRevisionArgs,
  type ComplianceClause,
  type FlagType,
  type GetAppStateArgs,
  type ImpactItem,
  type ImpactJobState,
  type ListReviewQueueArgs,
  type MasterDefinition,
  type OpenComplianceWorkbenchArgs,
  type OpenFlagType,
  type OpenSopDocumentArgs,
  type ProposeClauseEditArgs,
  type RegulatoryChangePacket,
  type ResetDemoDataArgs,
  type SearchRequirementsRegisterArgs,
  type SopDocument,
  type StagedEdit,
  type TestMethod,
  type ToolPayload,
  type WorkbenchKpis,
  type WorkbenchState,
  type WorkbenchTab,
} from "../data/types.js";

export interface ActorContext {
  actorEmail?: string | null;
  authMode?: AuthMode;
}

const FLAG_PRIORITY: Record<FlagType, number> = {
  cross_doc_conflict: 0,
  ambiguity: 1,
  missing_source: 2,
  editorial: 3,
  clean: 4,
};

function bumpRevision(rev: string): string {
  const parts = rev.split(".");
  if (parts.length === 2) {
    const major = Number.parseInt(parts[0], 10);
    const minor = Number.parseInt(parts[1], 10);
    if (!Number.isNaN(major) && !Number.isNaN(minor)) {
      return `${major}.${minor + 1}`;
    }
  }
  return `${rev}.1`;
}

function todayIsoDate(): string {
  return new Date().toISOString().slice(0, 10);
}

interface PersistedSnapshot {
  sops: SopDocument[];
  clauses: ComplianceClause[];
  stagedEdits: Record<string, StagedEdit>;
  definitions: MasterDefinition[];
  testMethods: TestMethod[];
  auditLog: AuditLogEntry[];
  activeTab: WorkbenchTab;
  selectedSopId: string;
  selectedClauseId: string | null;
  lastUpdated: string;
}

export class ComplianceStore {
  private sops: SopDocument[] = [];
  private clauses: ComplianceClause[] = [];
  private stagedEdits: Record<string, StagedEdit> = {};
  private changePackets: RegulatoryChangePacket[] = [];
  private impactJobs: Map<string, ImpactJobState> = new Map();
  private activeImpactJobId: string | null = null;
  private definitions: MasterDefinition[] = [];
  private testMethods: TestMethod[] = [];
  private auditLog: AuditLogEntry[] = [];
  private activeTab: WorkbenchTab = "queue";
  private selectedSopId = "CSOP-3510";
  private selectedClauseId: string | null = "CSOP-3510-4.2";
  private lastUpdated = new Date().toISOString();
  private readonly persistPath: string | null;

  constructor(persistPath?: string | null) {
    this.persistPath =
      persistPath !== undefined
        ? persistPath
        : process.env.PERSIST_STATE === "true"
          ? process.env.STATE_FILE_PATH ?? "/tmp/cymbal-compliance-state.json"
          : null;

    if (!this.tryLoadFromDisk()) {
      this.seedDefaults();
    }
  }

  private seedDefaults(): void {
    this.sops = createSeedSops();
    this.clauses = createSeedClauses();
    this.stagedEdits = {};
    this.changePackets = createSeedChangePackets();
    this.impactJobs.clear();
    this.activeImpactJobId = null;
    this.definitions = createSeedDefinitions();
    this.testMethods = createSeedTestMethods();
    this.auditLog = createSeedAuditLog();
    this.activeTab = "queue";
    this.selectedSopId = "CSOP-3510";
    this.selectedClauseId = "CSOP-3510-4.2";
    this.lastUpdated = new Date().toISOString();
  }

  private tryLoadFromDisk(): boolean {
    if (!this.persistPath) return false;
    try {
      if (!fs.existsSync(this.persistPath)) return false;
      const raw = fs.readFileSync(this.persistPath, "utf-8");
      const parsed = JSON.parse(raw) as PersistedSnapshot;
      if (!Array.isArray(parsed.sops) || !Array.isArray(parsed.clauses)) {
        return false;
      }
      this.sops = parsed.sops;
      this.clauses = parsed.clauses;
      this.stagedEdits = parsed.stagedEdits ?? {};
      this.changePackets = createSeedChangePackets();
      this.definitions = parsed.definitions ?? createSeedDefinitions();
      this.testMethods = parsed.testMethods ?? createSeedTestMethods();
      this.auditLog = parsed.auditLog ?? createSeedAuditLog();
      this.activeTab = parsed.activeTab ?? "queue";
      this.selectedSopId = parsed.selectedSopId ?? "CSOP-3510";
      this.selectedClauseId = parsed.selectedClauseId ?? null;
      this.lastUpdated = parsed.lastUpdated ?? new Date().toISOString();
      return true;
    } catch {
      return false;
    }
  }

  private persistIfEnabled(): void {
    if (!this.persistPath) return;
    try {
      const dir = path.dirname(this.persistPath);
      fs.mkdirSync(dir, { recursive: true });
      const snapshot: PersistedSnapshot = {
        sops: this.sops,
        clauses: this.clauses,
        stagedEdits: this.stagedEdits,
        definitions: this.definitions,
        testMethods: this.testMethods,
        auditLog: this.auditLog,
        activeTab: this.activeTab,
        selectedSopId: this.selectedSopId,
        selectedClauseId: this.selectedClauseId,
        lastUpdated: this.lastUpdated,
      };
      fs.writeFileSync(this.persistPath, JSON.stringify(snapshot, null, 2), "utf-8");
    } catch {
      // Non-fatal in ephemeral containers; in-memory state remains authoritative.
    }
  }

  private resolveActor(requestedActor?: string, ctx?: ActorContext): string {
    if (ctx?.actorEmail) return ctx.actorEmail;
    if (requestedActor && requestedActor.trim().length > 0) {
      return requestedActor.trim();
    }
    return "Elena Morales";
  }

  private nextEventId(): string {
    const seq = this.auditLog.length + 1;
    return `AUD-2026-${String(seq).padStart(4, "0")}`;
  }

  private computeKpis(): WorkbenchKpis {
    const flagsByType: Record<OpenFlagType, number> = {
      ambiguity: 0,
      editorial: 0,
      missing_source: 0,
      cross_doc_conflict: 0,
    };
    let openFlags = 0;
    for (const c of this.clauses) {
      if (c.flag_type !== "clean") {
        openFlags += 1;
        flagsByType[c.flag_type] += 1;
      }
    }
    const approvedRevisions = this.auditLog.filter(
      (entry) => entry.action === "commit_clause_revision",
    ).length;

    return {
      active_sops: this.sops.length,
      total_clauses: this.clauses.length,
      open_flags: openFlags,
      staged_edits: Object.keys(this.stagedEdits).length,
      approved_revisions: approvedRevisions,
      flags_by_type: flagsByType,
    };
  }

  private getHydratedChangePackets(): RegulatoryChangePacket[] {
    const clauseMap = new Map(this.clauses.map((c) => [c.clause_id, c]));
    return this.changePackets.map((pkt) => ({
      ...pkt,
      impacts: pkt.impacts.map((imp) => ({
        ...imp,
        current_text: clauseMap.get(imp.clause_id)?.text ?? imp.current_text,
      })),
    }));
  }

  public getState(ctx?: ActorContext): WorkbenchState {
    const activeJob = this.activeImpactJobId
      ? this.impactJobs.get(this.activeImpactJobId) ?? null
      : null;

    return {
      active_tab: this.activeTab,
      selected_sop_id: this.selectedSopId,
      selected_clause_id: this.selectedClauseId,
      actor_email: ctx?.actorEmail ?? null,
      default_actor: ctx?.actorEmail ?? "Elena Morales",
      auth_mode: ctx?.authMode ?? (ctx?.actorEmail ? "oauth_verified" : "iam_demo"),
      kpis: this.computeKpis(),
      sops: this.sops.map((s) => ({
        ...s,
        exemptions: [...s.exemptions],
        partner_sop_ids: [...s.partner_sop_ids],
        spec_table: s.spec_table.map((row) => ({ ...row })),
        revision_history: s.revision_history.map((rec) => ({
          ...rec,
          clause_ids: [...rec.clause_ids],
        })),
      })),
      clauses: this.clauses.map((c) => ({
        ...c,
        market_scope: [...c.market_scope],
        materials: [...c.materials],
        partner_clause_ids: [...c.partner_clause_ids],
        test_method_ids: [...c.test_method_ids],
      })),
      staged_edits: { ...this.stagedEdits },
      change_packets: this.getHydratedChangePackets(),
      active_impact_job: activeJob ? { ...activeJob, impacts: [...activeJob.impacts] } : null,
      definitions: this.definitions.map((d) => ({
        ...d,
        where_used: [...d.where_used],
      })),
      test_methods: this.testMethods.map((tm) => ({
        ...tm,
        applicable_sops: [...tm.applicable_sops],
      })),
      audit_log: [...this.auditLog],
      last_updated: this.lastUpdated,
    };
  }

  public getSopById(sopId: string): SopDocument | undefined {
    return this.sops.find((s) => s.sop_id.toUpperCase() === sopId.toUpperCase());
  }

  public getClauseById(clauseId: string): ComplianceClause | undefined {
    return this.clauses.find(
      (c) => c.clause_id.toUpperCase() === clauseId.toUpperCase(),
    );
  }

  public getClausesForSop(sopId: string): ComplianceClause[] {
    return this.clauses.filter(
      (c) => c.sop_id.toUpperCase() === sopId.toUpperCase(),
    );
  }

  public getPartnerClausesForSop(
    sopId: string,
    specificClauseId?: string | null,
  ): ComplianceClause[] {
    const partnerIds = new Set<string>();
    const sourceClauses = specificClauseId
      ? this.clauses.filter(
          (c) => c.clause_id.toUpperCase() === specificClauseId.toUpperCase(),
        )
      : this.getClausesForSop(sopId);

    for (const clause of sourceClauses) {
      for (const pid of clause.partner_clause_ids) {
        partnerIds.add(pid);
      }
    }

    return this.clauses.filter((c) => partnerIds.has(c.clause_id));
  }

  public openWorkbench(
    args: OpenComplianceWorkbenchArgs = {},
    ctx?: ActorContext,
  ): ToolPayload {
    if (args.tab) {
      this.activeTab = args.tab;
    }
    if (args.sop_id) {
      const sop = this.getSopById(args.sop_id);
      if (sop) {
        this.selectedSopId = sop.sop_id;
        const sopClauses = this.getClausesForSop(sop.sop_id);
        this.selectedClauseId =
          args.clause_id ??
          sopClauses.find((c) => c.flag_type !== "clean")?.clause_id ??
          sopClauses[0]?.clause_id ??
          null;
      }
    }
    if (args.clause_id) {
      const clause = this.getClauseById(args.clause_id);
      if (clause) {
        this.selectedSopId = clause.sop_id;
        this.selectedClauseId = clause.clause_id;
        if (!args.tab) {
          this.activeTab = "editor";
        }
      }
    }

    const state = this.getState(ctx);
    const activeSop = this.getSopById(this.selectedSopId);
    const activeClauses = this.getClausesForSop(this.selectedSopId);
    const partnerClauses = this.getPartnerClausesForSop(
      this.selectedSopId,
      this.selectedClauseId,
    );

    return {
      tool_name: TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH,
      summary: `Opened Cymbal Coffee Compliance Workbench (${state.kpis.active_sops} SOPs, ${state.kpis.total_clauses} structured clauses, ${state.kpis.open_flags} open review flags).`,
      state,
      active_sop: activeSop,
      active_clauses: activeClauses,
      partner_clauses: partnerClauses,
    };
  }

  public listReviewQueue(
    args: ListReviewQueueArgs = {},
    ctx?: ActorContext,
  ): ToolPayload {
    this.activeTab = "queue";

    let items = this.clauses.filter((c) => {
      if (args.flag_type && args.flag_type !== "all") {
        if (c.flag_type !== args.flag_type) return false;
      } else {
        if (c.flag_type === "clean") return false;
      }
      if (args.sop_id && c.sop_id.toUpperCase() !== args.sop_id.toUpperCase()) {
        return false;
      }
      if (args.market && !c.market_scope.includes(args.market)) {
        return false;
      }
      return true;
    });

    items = items.sort((a, b) => {
      const pDiff = FLAG_PRIORITY[a.flag_type] - FLAG_PRIORITY[b.flag_type];
      if (pDiff !== 0) return pDiff;
      return a.confidence_score - b.confidence_score;
    });

    const state = this.getState(ctx);
    return {
      tool_name: TOOL_NAMES.LIST_REVIEW_QUEUE,
      summary: `Found ${items.length} review queue item(s) across Cymbal Coffee SOPs (${state.kpis.flags_by_type.cross_doc_conflict} conflicts, ${state.kpis.flags_by_type.ambiguity} ambiguities, ${state.kpis.flags_by_type.missing_source} missing sources, ${state.kpis.flags_by_type.editorial} editorial).`,
      state,
      queue_items: items,
    };
  }

  public openSopDocument(
    args: OpenSopDocumentArgs,
    ctx?: ActorContext,
  ): ToolPayload {
    const sop = this.getSopById(args.sop_id);
    if (!sop) {
      throw new Error(
        `SOP '${args.sop_id}' not found. Available SOPs: ${this.sops.map((s) => s.sop_id).join(", ")}.`,
      );
    }

    this.activeTab = "editor";
    this.selectedSopId = sop.sop_id;
    const sopClauses = this.getClausesForSop(sop.sop_id);

    if (args.clause_id) {
      const target = sopClauses.find(
        (c) => c.clause_id.toUpperCase() === args.clause_id!.toUpperCase(),
      );
      this.selectedClauseId = target ? target.clause_id : sopClauses[0]?.clause_id ?? null;
    } else {
      const firstFlagged = sopClauses.find((c) => c.flag_type !== "clean");
      this.selectedClauseId = firstFlagged?.clause_id ?? sopClauses[0]?.clause_id ?? null;
    }

    const partnerClauses = this.getPartnerClausesForSop(
      sop.sop_id,
      this.selectedClauseId,
    );
    const openInSop = sopClauses.filter((c) => c.flag_type !== "clean").length;

    return {
      tool_name: TOOL_NAMES.OPEN_SOP_DOCUMENT,
      summary: `Opened ${sop.sop_id} (${sop.title}, Rev ${sop.revision}) with ${sopClauses.length} clauses (${openInSop} flagged) and ${partnerClauses.length} linked partner clause(s).`,
      state: this.getState(ctx),
      active_sop: sop,
      active_clauses: sopClauses,
      partner_clauses: partnerClauses,
    };
  }

  public proposeClauseEdit(
    args: ProposeClauseEditArgs,
    ctx?: ActorContext,
  ): ToolPayload {
    const clause = this.getClauseById(args.clause_id);
    if (!clause) {
      throw new Error(`Clause '${args.clause_id}' not found.`);
    }

    const actor = this.resolveActor(args.actor, ctx);
    const now = new Date().toISOString();

    const staged: StagedEdit = {
      clause_id: clause.clause_id,
      sop_id: clause.sop_id,
      original_text: clause.text,
      proposed_text: args.proposed_text.trim(),
      rationale: args.rationale.trim(),
      proposed_by: actor,
      proposed_at: now,
      source_packet_id: args.source_packet_id,
      cascade_partner_ids: args.cascade_partner_ids ?? [...clause.partner_clause_ids],
    };

    this.stagedEdits[clause.clause_id] = staged;
    this.activeTab = "editor";
    this.selectedSopId = clause.sop_id;
    this.selectedClauseId = clause.clause_id;
    this.lastUpdated = now;

    this.auditLog.unshift({
      event_id: this.nextEventId(),
      timestamp: now,
      actor,
      action: "stage_redline",
      sop_id: clause.sop_id,
      clause_id: clause.clause_id,
      before_text: clause.text,
      after_text: staged.proposed_text,
      rationale: staged.rationale,
      cascaded_clause_ids: [],
    });

    this.persistIfEnabled();

    const activeSop = this.getSopById(clause.sop_id);
    const activeClauses = this.getClausesForSop(clause.sop_id);
    const partnerClauses = this.getPartnerClausesForSop(
      clause.sop_id,
      clause.clause_id,
    );

    return {
      tool_name: TOOL_NAMES.PROPOSE_CLAUSE_EDIT,
      summary: `Staged non-destructive redline for ${clause.clause_id} (${clause.sop_id} Sec ${clause.section_number}). Review tracked changes in Document Editor and approve when ready.`,
      state: this.getState(ctx),
      active_sop: activeSop,
      active_clauses: activeClauses,
      partner_clauses: partnerClauses,
      staged_edit: staged,
    };
  }

  private reconcileDefinitionsAfterCommit(clauseId: string): void {
    if (clauseId === "CSOP-3510-4.4" || clauseId === "CSOP-0000-2.2") {
      const c3510 = this.getClauseById("CSOP-3510-4.4");
      const c0000 = this.getClauseById("CSOP-0000-2.2");
      if (c3510?.flag_type === "clean" && c0000?.flag_type === "clean") {
        const def = this.definitions.find((d) => d.term_id === "DEF-002");
        if (def) {
          def.status = "Aligned";
          def.drift_note = undefined;
        }
      }
    }
    if (clauseId === "CSOP-3030-3.4") {
      const def = this.definitions.find((d) => d.term_id === "DEF-006");
      if (def) {
        def.status = "Aligned";
        def.drift_note = undefined;
      }
    }
  }

  public commitClauseRevision(
    args: CommitClauseRevisionArgs,
    ctx?: ActorContext,
  ): ToolPayload {
    const clause = this.getClauseById(args.clause_id);
    if (!clause) {
      throw new Error(`Clause '${args.clause_id}' not found.`);
    }
    const sop = this.getSopById(clause.sop_id);
    if (!sop) {
      throw new Error(`Parent SOP '${clause.sop_id}' not found.`);
    }

    const existingStaged = this.stagedEdits[clause.clause_id];
    const resolvedText = (
      args.new_text ??
      existingStaged?.proposed_text ??
      clause.suggested_rewrite
    ).trim();

    if (!resolvedText) {
      throw new Error(
        `No updated clause text provided or staged for '${clause.clause_id}'.`,
      );
    }

    const actor = this.resolveActor(args.actor, ctx);
    const now = new Date().toISOString();
    const rationale = (
      args.rationale ??
      existingStaged?.rationale ??
      "SME compliance revision approved in Cymbal Workbench."
    ).trim();

    const beforeText = clause.text;
    const oldRev = sop.revision;
    const newRev = bumpRevision(oldRev);

    // Apply primary revision
    clause.text = resolvedText;
    clause.flag_type = "clean";
    clause.flag_reason = "";
    clause.suggested_rewrite = "";
    clause.confidence_score = 0.99;
    clause.last_updated = now;
    clause.last_updated_by = actor;

    if (args.external_source && args.external_source.trim()) {
      clause.external_source = args.external_source.trim();
    } else if (clause.external_source === "??") {
      clause.external_source = `SME Verified Citation (${todayIsoDate()})`;
    }

    delete this.stagedEdits[clause.clause_id];

    sop.revision = newRev;
    sop.effective_date = todayIsoDate();
    sop.revision_history.unshift({
      revision: newRev,
      date: todayIsoDate(),
      author: actor,
      summary: `Updated Sec ${clause.section_number} (${clause.section_title}): ${rationale}`,
      clause_ids: [clause.clause_id],
    });

    this.reconcileDefinitionsAfterCommit(clause.clause_id);

    // Optional partner-clause cascade
    const cascadedEntries: AuditLogEntry[] = [];
    const cascadedIds: string[] = [];

    if (args.cascade_partner_clauses) {
      const targetPartnerIds =
        args.partner_clause_ids && args.partner_clause_ids.length > 0
          ? args.partner_clause_ids
          : clause.partner_clause_ids;

      for (const pid of targetPartnerIds) {
        const partner = this.getClauseById(pid);
        if (!partner || partner.clause_id === clause.clause_id) continue;
        const partnerSop = this.getSopById(partner.sop_id);
        if (!partnerSop) continue;

        const partnerStaged = this.stagedEdits[partner.clause_id];
        const partnerBefore = partner.text;
        let partnerAfter = partner.text;

        if (partnerStaged?.proposed_text) {
          partnerAfter = partnerStaged.proposed_text.trim();
        } else if (partner.suggested_rewrite) {
          partnerAfter = partner.suggested_rewrite.trim();
        } else if (!partner.text.includes(`Synced with ${clause.clause_id}`)) {
          partnerAfter = `${partner.text} [Aligned with ${clause.clause_id} Rev ${newRev}]`;
        }

        const partnerOldRev = partnerSop.revision;
        const partnerNewRev = bumpRevision(partnerOldRev);

        partner.text = partnerAfter;
        partner.flag_type = "clean";
        partner.flag_reason = "";
        partner.suggested_rewrite = "";
        partner.confidence_score = 0.98;
        partner.last_updated = now;
        partner.last_updated_by = actor;
        if (partner.external_source === "??") {
          partner.external_source = `Harmonized via ${clause.clause_id} (${todayIsoDate()})`;
        }
        delete this.stagedEdits[partner.clause_id];

        partnerSop.revision = partnerNewRev;
        partnerSop.effective_date = todayIsoDate();
        partnerSop.revision_history.unshift({
          revision: partnerNewRev,
          date: todayIsoDate(),
          author: actor,
          summary: `Partner cascade from ${clause.clause_id} (Rev ${newRev}): ${rationale}`,
          clause_ids: [partner.clause_id],
        });

        this.reconcileDefinitionsAfterCommit(partner.clause_id);

        const partnerAudit: AuditLogEntry = {
          event_id: this.nextEventId(),
          timestamp: now,
          actor,
          action: "commit_clause_revision",
          sop_id: partner.sop_id,
          clause_id: partner.clause_id,
          old_revision: partnerOldRev,
          new_revision: partnerNewRev,
          before_text: partnerBefore,
          after_text: partnerAfter,
          rationale: `Partner SOP cascade from ${clause.clause_id}: ${rationale}`,
          cascaded_clause_ids: [],
        };
        this.auditLog.unshift(partnerAudit);
        cascadedEntries.push(partnerAudit);
        cascadedIds.push(partner.clause_id);
      }
    }

    const primaryAudit: AuditLogEntry = {
      event_id: this.nextEventId(),
      timestamp: now,
      actor,
      action: "commit_clause_revision",
      sop_id: sop.sop_id,
      clause_id: clause.clause_id,
      old_revision: oldRev,
      new_revision: newRev,
      before_text: beforeText,
      after_text: resolvedText,
      rationale,
      cascaded_clause_ids: cascadedIds,
    };
    this.auditLog.unshift(primaryAudit);

    this.activeTab = "editor";
    this.selectedSopId = sop.sop_id;
    this.selectedClauseId = clause.clause_id;
    this.lastUpdated = now;
    this.persistIfEnabled();

    const cascadeSummary =
      cascadedIds.length > 0
        ? ` Also synchronized ${cascadedIds.length} partner clause(s): ${cascadedIds.join(", ")}.`
        : "";

    return {
      tool_name: TOOL_NAMES.COMMIT_CLAUSE_REVISION,
      summary: `Approved revision to ${clause.clause_id} (${sop.sop_id} bumped from Rev ${oldRev} to Rev ${newRev}) by ${actor}.${cascadeSummary}`,
      state: this.getState(ctx),
      active_sop: sop,
      active_clauses: this.getClausesForSop(sop.sop_id),
      partner_clauses: this.getPartnerClausesForSop(sop.sop_id, clause.clause_id),
      audit_entry: primaryAudit,
      cascaded_entries: cascadedEntries,
    };
  }

  public analyzeRegulatoryImpact(
    args: AnalyzeRegulatoryImpactArgs = {},
    ctx?: ActorContext,
  ): ToolPayload {
    this.activeTab = "impact";
    const now = new Date().toISOString();
    const jobId = `JOB-${Date.now().toString(36).toUpperCase()}`;

    const packets = this.getHydratedChangePackets();
    let matchedPacket: RegulatoryChangePacket | undefined;

    if (args.packet_id) {
      matchedPacket = packets.find(
        (p) => p.packet_id.toUpperCase() === args.packet_id!.toUpperCase(),
      );
    }

    if (!matchedPacket && !args.policy_text) {
      matchedPacket = packets[0];
    }

    let impacts: ImpactItem[] = [];
    let queryLabel = "";
    let summary = "";
    let channel = args.channel;

    if (matchedPacket) {
      impacts = matchedPacket.impacts;
      queryLabel = matchedPacket.title;
      channel = matchedPacket.channel;
      summary = `Analyzed ${matchedPacket.packet_id} (${matchedPacket.authority}): ${impacts.length} impacted clauses across ${matchedPacket.impacted_sop_ids.length} Cymbal SOPs (${matchedPacket.impacted_sop_ids.join(", ")}).`;
    } else {
      const policyText = (args.policy_text ?? "").trim();
      const policyTitle =
        args.policy_title?.trim() || "Custom Incoming Policy / Rule Change";
      queryLabel = policyTitle;
      channel = args.channel ?? "internal_policy";

      const lower = `${policyTitle} ${policyText}`.toLowerCase();
      const tokens = lower
        .split(/[^a-z0-9]+/)
        .filter((t) => t.length >= 4);

      const sopMap = new Map(this.sops.map((s) => [s.sop_id, s]));

      const scored = this.clauses
        .map((c) => {
          const haystack = `${c.section_title} ${c.text} ${c.product_category} ${c.materials.join(" ")} ${c.market_scope.join(" ")} ${c.external_source}`.toLowerCase();
          let score = 0;
          for (const tok of tokens) {
            if (haystack.includes(tok)) score += 1;
          }
          if (c.flag_type !== "clean") score += 0.5;
          return { clause: c, score };
        })
        .filter((item) => item.score >= 1.5)
        .sort((a, b) => b.score - a.score)
        .slice(0, 4);

      const selected =
        scored.length > 0
          ? scored.map((s) => s.clause)
          : [this.clauses[1], this.clauses[6]].filter(Boolean);

      impacts = selected.map((c, idx) => {
        const sop = sopMap.get(c.sop_id);
        const condensedPolicy =
          policyText.length > 160 ? `${policyText.slice(0, 157)}...` : policyText;
        const proposed = c.suggested_rewrite
          ? `${c.suggested_rewrite} [Aligned with ${policyTitle}]`
          : `${c.text} In accordance with ${policyTitle}, compliance shall be verified against updated criteria: ${condensedPolicy}`;

        return {
          clause_id: c.clause_id,
          sop_id: c.sop_id,
          sop_title: sop?.title ?? c.sop_id,
          section_number: c.section_number,
          section_title: c.section_title,
          severity: idx === 0 ? "high" : "medium",
          impact_summary: `Matches incoming policy scope for ${c.product_category} (${c.market_scope.join(", ")}).`,
          current_text: c.text,
          proposed_text: proposed,
          rationale: `Aligned with incoming rule update: ${policyTitle}.`,
          partner_clause_ids: [...c.partner_clause_ids],
        };
      });

      const impactedSops = Array.from(new Set(impacts.map((i) => i.sop_id)));
      summary = `Scanned custom policy '${policyTitle}' against ${this.clauses.length} Cymbal clauses: ${impacts.length} clause(s) impacted across ${impactedSops.join(", ")}.`;
    }

    const job: ImpactJobState = {
      job_id: jobId,
      status: "completed",
      packet_id: matchedPacket?.packet_id,
      channel,
      query_label: queryLabel,
      created_at: now,
      completed_at: now,
      impacts,
      summary,
    };

    this.impactJobs.set(jobId, job);
    this.activeImpactJobId = jobId;
    this.lastUpdated = now;

    return {
      tool_name: TOOL_NAMES.ANALYZE_REGULATORY_IMPACT,
      summary,
      state: this.getState(ctx),
      impact_job: job,
      matched_packet: matchedPacket,
    };
  }

  public searchRequirementsRegister(
    args: SearchRequirementsRegisterArgs = {},
    ctx?: ActorContext,
  ): ToolPayload {
    this.activeTab = "register";
    const q = (args.query ?? "").trim().toLowerCase();

    const matchedClauses = this.clauses.filter((c) => {
      if (args.market && !c.market_scope.includes(args.market)) return false;
      if (
        args.product_category &&
        !c.product_category
          .toLowerCase()
          .includes(args.product_category.toLowerCase())
      ) {
        return false;
      }
      if (args.flag_type && args.flag_type !== "all" && c.flag_type !== args.flag_type) {
        return false;
      }
      if (!q) return true;
      const blob = `${c.clause_id} ${c.sop_id} ${c.section_title} ${c.text} ${c.product_category} ${c.materials.join(" ")} ${c.external_source} ${c.flag_reason}`.toLowerCase();
      return blob.includes(q);
    });

    const matchedDefinitions = this.definitions.filter((d) => {
      if (!q) return true;
      return `${d.term_id} ${d.term} ${d.definition} ${d.where_used.join(" ")}`
        .toLowerCase()
        .includes(q);
    });

    const matchedMethods = this.testMethods.filter((tm) => {
      if (!q) return true;
      return `${tm.method_id} ${tm.name} ${tm.standard_ref} ${tm.equipment} ${tm.pass_criteria}`
        .toLowerCase()
        .includes(q);
    });

    return {
      tool_name: TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER,
      summary: `Register search matched ${matchedClauses.length} clause(s), ${matchedDefinitions.length} definition(s), and ${matchedMethods.length} test method(s).`,
      state: this.getState(ctx),
      search_results: {
        query: args.query ?? "",
        market: args.market,
        product_category: args.product_category,
        flag_type:
          args.flag_type && args.flag_type !== "all" ? args.flag_type : undefined,
        clauses: matchedClauses,
        definitions: matchedDefinitions,
        test_methods: matchedMethods,
      },
    };
  }

  public recordDocxExport(
    sopId: string,
    revision: string,
    filename: string,
    actor: string,
  ): void {
    const now = new Date().toISOString();
    this.auditLog.unshift({
      event_id: this.nextEventId(),
      timestamp: now,
      actor,
      action: "export_docx",
      sop_id: sopId,
      clause_id: `${sopId}-FULL`,
      new_revision: revision,
      before_text: "",
      after_text: `Recompiled Microsoft Word SOP (${filename}) from live Clause DB.`,
      rationale: "Generated controlled Word (.docx) export for regulated document vault upload.",
      cascaded_clause_ids: [],
    });
    this.lastUpdated = now;
    this.persistIfEnabled();
  }

  public getAppState(
    args: GetAppStateArgs = {},
    ctx?: ActorContext,
  ): ToolPayload {
    const sopId = args.sop_id ?? this.selectedSopId;
    const activeSop = this.getSopById(sopId);
    const activeClauses = activeSop ? this.getClausesForSop(activeSop.sop_id) : [];
    const partnerClauses = activeSop
      ? this.getPartnerClausesForSop(
          activeSop.sop_id,
          args.clause_id ?? this.selectedClauseId,
        )
      : [];
    const job = args.job_id
      ? this.impactJobs.get(args.job_id)
      : this.activeImpactJobId
        ? this.impactJobs.get(this.activeImpactJobId)
        : undefined;

    const state = this.getState(ctx);
    return {
      tool_name: TOOL_NAMES.GET_APP_STATE,
      summary: `Current Cymbal Compliance Workbench state: ${state.kpis.open_flags} open flags, ${state.kpis.staged_edits} staged redlines, ${state.kpis.approved_revisions} approved revisions.`,
      state,
      active_sop: activeSop,
      active_clauses: activeClauses,
      partner_clauses: partnerClauses,
      impact_job: job,
    };
  }

  public resetDemoData(
    args: ResetDemoDataArgs = {},
    ctx?: ActorContext,
  ): ToolPayload {
    const actor = this.resolveActor(args.actor, ctx);
    this.seedDefaults();
    this.persistIfEnabled();

    return {
      tool_name: TOOL_NAMES.RESET_DEMO_DATA,
      summary: `Reset Cymbal Coffee Compliance Workbench to pristine baseline (7 SOPs, 34 clauses, 15 open flags) by ${actor}.`,
      state: this.getState(ctx),
    };
  }
}

export const complianceStore = new ComplianceStore();
