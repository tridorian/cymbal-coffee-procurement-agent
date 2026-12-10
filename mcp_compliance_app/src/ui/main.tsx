// Copyright 2026 Tridorian, Inc.
// SPDX-License-Identifier: Apache-2.0

import { StrictMode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import type { App, McpUiHostContext } from "@modelcontextprotocol/ext-apps";
import {
  useApp,
  useDocumentTheme,
  useHostStyleVariables,
} from "@modelcontextprotocol/ext-apps/react";
import type { CallToolResult } from "@modelcontextprotocol/client";
import {
  TOOL_NAMES,
  type ChangeChannel,
  type CommitClauseRevisionArgs,
  type ComplianceClause,
  type DocxExportPayload,
  type ImpactItem,
  type ProposeClauseEditArgs,
  type RegisterSubTab,
  type RegulatoryChangePacket,
  type SopDocument,
  type ToolName,
  type ToolPayload,
  type WorkbenchState,
  type WorkbenchTab,
} from "../data/types";
import { ReviewQueueView } from "./components/ReviewQueueView";
import { DocxViewerEditor } from "./components/DocxViewerEditor";
import { RegulatoryImpactView } from "./components/RegulatoryImpactView";
import { RequirementsRegisterView } from "./components/RequirementsRegisterView";
import { A2uiSurfaceView } from "./components/A2uiSurfaceView";
import { FocusedTaskCard } from "./components/FocusedTaskCard";
import { FleetOperationsView } from "./components/FleetOperationsView";
import "./styles.css";

const WORKBENCH_DEFAULT_TOOLS = new Set<ToolName>([
  TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH,
  TOOL_NAMES.RESET_DEMO_DATA,
  TOOL_NAMES.GET_APP_STATE,
]);

function getPreviewQueryParams(): {
  view: "card" | "workbench" | null;
  tool: ToolName | null;
  sopId: string | null;
  clauseId: string | null;
} {
  if (typeof window === "undefined") {
    return { view: null, tool: null, sopId: null, clauseId: null };
  }
  const params = new URLSearchParams(window.location.search);
  const viewParam = params.get("view");
  const toolParam = params.get("tool") as ToolName | null;
  const validTools = new Set<string>(Object.values(TOOL_NAMES));
  return {
    view:
      viewParam === "card" || viewParam === "workbench" ? viewParam : null,
    tool: toolParam && validTools.has(toolParam) ? toolParam : null,
    sopId: params.get("sop_id"),
    clauseId: params.get("clause_id"),
  };
}

interface ReviewerPersona {
  id: string;
  label: string;
  displayName: string;
  initials: string;
}

const REVIEWER_PERSONAS: ReviewerPersona[] = [
  {
    id: "elena",
    label: "Elena Morales (Compliance Lead)",
    displayName: "Elena Morales",
    initials: "EM",
  },
  {
    id: "marcus",
    label: "Marcus Chen (Quality SME)",
    displayName: "Marcus Chen",
    initials: "MC",
  },
];

function extractToolPayload(result: CallToolResult | null | undefined): ToolPayload | null {
  if (!result) return null;
  const structured = result.structuredContent as Partial<ToolPayload> | undefined;
  if (structured && structured.state && typeof structured.tool_name === "string") {
    return structured as ToolPayload;
  }
  const textBlock = result.content?.find((c) => c.type === "text");
  if (textBlock && "text" in textBlock && typeof textBlock.text === "string") {
    try {
      const parsed = JSON.parse(textBlock.text) as Partial<ToolPayload>;
      if (parsed && parsed.state) {
        return parsed as ToolPayload;
      }
    } catch {
      // Plain-English fallback text; ignore JSON parse failure
    }
  }
  return null;
}

function getInitials(name: string): string {
  const parts = name
    .replace(/@.*/, "")
    .split(/[\s._-]+/)
    .filter(Boolean);
  if (parts.length === 0) return "CR";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

/**
 * Minimal offline fallback state used only when the standalone preview HTML
 * is opened directly without a running backend server.
 */
function createOfflineFallbackState(): WorkbenchState {
  const now = new Date().toISOString();
  return {
    active_tab: "queue",
    selected_sop_id: "CSOP-3510",
    selected_clause_id: "CL-3510-01",
    actor_email: null,
    default_actor: "Elena Morales",
    auth_mode: "iam_demo",
    kpis: {
      active_sops: 2,
      total_clauses: 2,
      open_flags: 1,
      staged_edits: 0,
      approved_revisions: 0,
      flags_by_type: {
        ambiguity: 1,
        editorial: 0,
        missing_source: 0,
        cross_doc_conflict: 0,
      },
    },
    sops: [
      {
        sop_id: "CSOP-3510",
        title: "Package Labeling & Copy Requirements",
        revision: "14.0",
        status: "Effective",
        effective_date: "2026-01-15",
        owner: "Global Packaging Compliance",
        department: "Quality & Regulatory Affairs",
        category: "QUALITY SAFETY OPERATING PROCEDURE",
        scope:
          "Applies to all Cymbal Coffee Roasters whole-bean bags, compostable pods, and RTD cans displaying a Principal Display Panel (PDP) across US, EU+, UK, and Canada.",
        exemptions: [
          "Promotional tasting sleeves under 15 g distributed exclusively inside Cymbal cafes.",
        ],
        partner_sop_ids: ["CSOP-3030"],
        spec_table: [
          {
            parameter: "Allergen Statement x-height",
            threshold: ">= 1.2 mm (EU+ FIC)",
            markets: "EU+, UK",
            test_method: "TM-LAB-01",
            notes: "Bold contrast ratio >= 4.5:1",
          },
        ],
        revision_history: [
          {
            revision: "14.0",
            date: "2026-01-15",
            author: "Elena Morales",
            summary: "Annual multi-market labeling baseline review.",
            clause_ids: ["CL-3510-01"],
          },
        ],
      },
    ],
    clauses: [
      {
        clause_id: "CL-3510-01",
        sop_id: "CSOP-3510",
        section_number: "3.1",
        section_title: "Allergen Callout Legibility",
        text: "Allergen disclosures for oat-milk RTD cans must be printed in a clearly legible font size on the Principal Display Panel.",
        market_scope: ["US", "EU+", "UK"],
        product_category: "RTD Cold-Brew Cans",
        materials: ["Aluminum Can", "Matte Label Film"],
        external_source: "EU FIC 1169/2011; FDA FALCPA",
        confidence_score: 0.62,
        flag_type: "ambiguity",
        flag_reason:
          "'Clearly legible font size' is subjective and cannot be verified objectively during print-proof inspection.",
        suggested_rewrite:
          "Allergen disclosures for oat-milk RTD cans shall be printed in bold sans-serif type with a minimum x-height of 1.2 mm (minimum 6 pt) and >= 4.5:1 visual contrast on the Principal Display Panel.",
        partner_clause_ids: [],
        test_method_ids: ["TM-LAB-01"],
        last_updated: now,
        last_updated_by: "Elena Morales",
      },
    ],
    staged_edits: {},
    change_packets: [],
    active_impact_job: null,
    definitions: [
      {
        term_id: "DEF-001",
        term: "Principal Display Panel",
        definition:
          "The primary consumer-facing surface of a retail coffee package most likely to be displayed under customary conditions of sale.",
        where_used: ["CSOP-3510"],
        status: "Aligned",
      },
    ],
    test_methods: [
      {
        method_id: "TM-LAB-01",
        name: "Optical Typeface & Contrast Verification",
        standard_ref: "ISO 2859 / EU FIC Annex IV",
        equipment: "Calibrated 10x optical loupe and densitometer",
        applicable_sops: ["CSOP-3510"],
        pass_criteria: "x-height >= 1.2 mm and contrast ratio >= 4.5:1",
      },
    ],
    audit_log: [],
    last_updated: now,
  };
}

interface WorkbenchSurfaceProps {
  app: App | null;
  hostContext?: McpUiHostContext;
  initialPayload?: ToolPayload | null;
  standaloneMode: boolean;
}

function WorkbenchSurface({
  app,
  hostContext,
  initialPayload,
  standaloneMode,
}: WorkbenchSurfaceProps) {
  const hostTheme = useDocumentTheme();
  const [themeOverride, setThemeOverride] = useState<"light" | "dark" | null>(null);
  const theme = themeOverride ?? hostTheme;

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setThemeOverride((prev) => ((prev ?? hostTheme) === "dark" ? "light" : "dark"));
  }, [hostTheme]);

  const previewParams = useMemo(() => getPreviewQueryParams(), []);

  const [state, setState] = useState<WorkbenchState | null>(
    initialPayload?.state ?? null,
  );
  const [latestPayloadState, setLatestPayloadState] = useState<ToolPayload | null>(
    initialPayload ?? null,
  );
  const [activeToolName, setActiveToolName] = useState<ToolName>(
    initialPayload?.tool_name ??
      previewParams.tool ??
      TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH,
  );
  const [viewMode, setViewMode] = useState<"card" | "workbench">(() => {
    if (previewParams.view) return previewParams.view;
    if (
      initialPayload?.tool_name &&
      !WORKBENCH_DEFAULT_TOOLS.has(initialPayload.tool_name)
    ) {
      return "card";
    }
    if (
      previewParams.tool &&
      !WORKBENCH_DEFAULT_TOOLS.has(previewParams.tool)
    ) {
      return "card";
    }
    return "workbench";
  });
  const [activeTab, setActiveTab] = useState<WorkbenchTab>(
    initialPayload?.state.active_tab ?? "queue",
  );
  const [fleetOpen, setFleetOpen] = useState<boolean>(false);
  const [fleetStoreId, setFleetStoreId] = useState<string | undefined>(undefined);
  const [a2uiOpen, setA2uiOpen] = useState<boolean>(false);
  const [registerSubTab, setRegisterSubTab] =
    useState<RegisterSubTab>("clauses");
  const [selectedPersonaId, setSelectedPersonaId] = useState<string>("elena");
  const [banner, setBanner] = useState<{ text: string; isError?: boolean } | null>(
    null,
  );
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [lastExport, setLastExport] = useState<DocxExportPayload | null>(
    initialPayload?.docx_export ?? null,
  );
  const [isFullscreen, setIsFullscreen] = useState<boolean>(
    hostContext?.displayMode === "fullscreen",
  );
  const initializedRef = useRef(false);
  const shellRef = useRef<HTMLDivElement | null>(null);

  // Sync displayMode changes from host context
  useEffect(() => {
    if (hostContext?.displayMode) {
      setIsFullscreen(hostContext.displayMode === "fullscreen");
    }
  }, [hostContext?.displayMode]);

  const containerDims = hostContext?.containerDimensions;
  const fixedHeight =
    containerDims && "height" in containerDims ? containerDims.height : undefined;
  const maxHeight =
    containerDims && "maxHeight" in containerDims ? containerDims.maxHeight : undefined;
  const fixedWidth =
    containerDims && "width" in containerDims ? containerDims.width : undefined;
  const maxWidth =
    containerDims && "maxWidth" in containerDims ? containerDims.maxWidth : undefined;
  const constrainedHeight = fixedHeight ?? maxHeight;
  const isConstrained = isFullscreen || typeof constrainedHeight === "number";

  // Report dynamic inline height to the MCP Apps host whenever layout changes
  useEffect(() => {
    const el = shellRef.current;
    if (!el || standaloneMode || !app || typeof fixedHeight === "number") return;
    if (typeof ResizeObserver === "undefined") return;

    let rafId = 0;
    const reportSize = () => {
      try {
        const rect = el.getBoundingClientRect();
        const rawHeight = Math.ceil(rect.height);
        const height =
          typeof maxHeight === "number" ? Math.min(rawHeight, maxHeight) : rawHeight;
        if (height > 0 && typeof app.sendSizeChanged === "function") {
          void app.sendSizeChanged({ height });
        }
      } catch {
        // Ignore host resize errors if host does not implement sendSizeChanged
      }
    };

    reportSize();
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(reportSize);
    });
    observer.observe(el);

    return () => {
      cancelAnimationFrame(rafId);
      observer.disconnect();
    };
  }, [app, standaloneMode, fixedHeight, maxHeight, activeTab, state, viewMode, latestPayloadState, fleetOpen]);

  // Apply incoming host tool results whenever initialPayload updates
  const applyPayload = useCallback(
    (payload: ToolPayload, forceViewMode?: "card" | "workbench") => {
      setState(payload.state);
      setLatestPayloadState(payload);
      setActiveToolName(payload.tool_name);

      if (forceViewMode) {
        setViewMode(forceViewMode);
      } else if (WORKBENCH_DEFAULT_TOOLS.has(payload.tool_name)) {
        setViewMode("workbench");
      } else {
        setViewMode("card");
      }

      if (payload.tool_name === TOOL_NAMES.OPEN_SOP_DOCUMENT) {
        setActiveTab("editor");
      } else if (payload.tool_name === TOOL_NAMES.LIST_REVIEW_QUEUE) {
        setActiveTab("queue");
      } else if (payload.tool_name === TOOL_NAMES.ANALYZE_REGULATORY_IMPACT) {
        setActiveTab("impact");
      } else if (payload.tool_name === TOOL_NAMES.SEARCH_REQUIREMENTS_REGISTER) {
        setActiveTab("register");
      } else if (payload.tool_name === TOOL_NAMES.OPEN_COMPLIANCE_WORKBENCH) {
        setActiveTab(payload.state.active_tab);
      }

      if (payload.docx_export) {
        setLastExport(payload.docx_export);
      }
      if (payload.summary) {
        setBanner({ text: payload.summary });
      }
    },
    [],
  );

  useEffect(() => {
    if (initialPayload) {
      applyPayload(initialPayload);
    }
  }, [initialPayload, applyPayload]);

  // Invoke a server tool via connected host or standalone preview API
  const invokeTool = useCallback(
    async (
      name: ToolName,
      args: Record<string, unknown>,
    ): Promise<ToolPayload | null> => {
      if (app && !standaloneMode) {
        const result = await app.callServerTool({ name, arguments: args });
        if (result.isError) {
          const textPart = result.content?.find((c) => c.type === "text");
          const errMsg =
            textPart && "text" in textPart
              ? textPart.text
              : "Unable to complete the requested action.";
          throw new Error(errMsg);
        }
        return extractToolPayload(result);
      }

      const response = await fetch("/api/preview-tool", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, arguments: args }),
      });
      if (!response.ok) {
        throw new Error(`Preview service returned status ${response.status}`);
      }
      return (await response.json()) as ToolPayload;
    },
    [app, standaloneMode],
  );

  // Load initial state once connected or in standalone preview
  useEffect(() => {
    if (initializedRef.current) return;
    if (!standaloneMode && !app) return;

    initializedRef.current = true;
    let cancelled = false;

    async function loadInitialState() {
      try {
        if (app && !standaloneMode) {
          const payload = await invokeTool(TOOL_NAMES.GET_APP_STATE, {});
          if (!cancelled && payload) {
            setState((prev) => prev ?? payload.state);
          }
          return;
        }

        if (previewParams.tool) {
          const defaultArgs: Record<string, unknown> = {};
          if (previewParams.tool === TOOL_NAMES.OPEN_SOP_DOCUMENT) {
            defaultArgs.sop_id = previewParams.sopId ?? "CSOP-3510";
            defaultArgs.clause_id = previewParams.clauseId ?? "CSOP-3510-4.4";
          } else if (previewParams.tool === TOOL_NAMES.PROPOSE_CLAUSE_EDIT) {
            defaultArgs.clause_id = previewParams.clauseId ?? "CSOP-3510-4.4";
            defaultArgs.proposed_text =
              "Single-serve coffee pods constructed with certified Compostable Barrier Film sold across EU+ markets shall display the harmonized EU sorting pictogram, certification ID (EN 13432 / TUV OK Compost), and explicit 'Industrially Compostable Only' wording verified per CTM-410 with >= 90% disintegration within 84 days.";
            defaultArgs.rationale =
              "Align CSOP-3510 §4.4 with CSOP-0000-2.2 and EU PPWR compostable pod labeling.";
          } else if (previewParams.tool === TOOL_NAMES.ANALYZE_REGULATORY_IMPACT) {
            defaultArgs.packet_id = "REG-EU-PPWR-2026";
          } else if (previewParams.tool === TOOL_NAMES.EXPORT_RECOMPILED_DOCX) {
            defaultArgs.sop_id = previewParams.sopId ?? "CSOP-3510";
          } else if (previewParams.tool === TOOL_NAMES.SUBMIT_STORE_PURCHASE_ORDER) {
            defaultArgs.store_id = "downtown-flagship";
            defaultArgs.sku = "SUP-MILK-OAT-20L";
            defaultArgs.quantity = 20;
            defaultArgs.expedited = true;
          }
          const payload = await invokeTool(previewParams.tool, defaultArgs);
          if (!cancelled && payload) {
            applyPayload(payload, previewParams.view ?? undefined);
          }
          return;
        }

        const resp = await fetch("/api/preview-state");
        if (resp.ok) {
          const loaded = (await resp.json()) as WorkbenchState;
          if (!cancelled) {
            setState(loaded);
            setActiveTab(loaded.active_tab);
          }
          return;
        }
        throw new Error("Preview state endpoint unavailable");
      } catch {
        if (!cancelled) {
          setState((prev) => prev ?? createOfflineFallbackState());
        }
      }
    }

    void loadInitialState();
    return () => {
      cancelled = true;
    };
  }, [app, standaloneMode, invokeTool]);

  // Poll get_app_state if an async impact analysis job is still running
  useEffect(() => {
    const job = state?.active_impact_job;
    if (!job || (job.status !== "pending" && job.status !== "running")) {
      return;
    }
    const timer = window.setTimeout(async () => {
      try {
        const payload = await invokeTool(TOOL_NAMES.GET_APP_STATE, {
          job_id: job.job_id,
        });
        if (payload) {
          setState(payload.state);
        }
      } catch {
        // Ignore transient poll errors
      }
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [state?.active_impact_job, invokeTool]);

  const activePersona =
    REVIEWER_PERSONAS.find((p) => p.id === selectedPersonaId) ??
    REVIEWER_PERSONAS[0];

  const isVerifiedAuth =
    state?.auth_mode === "oauth_verified" && Boolean(state.actor_email);

  const activeActor = isVerifiedAuth
    ? (state?.actor_email as string)
    : activePersona.displayName;

  const syncContextToAssistant = useCallback(
    async (summaryText: string) => {
      if (!app || standaloneMode) return;
      try {
        await app.updateModelContext({
          content: [{ type: "text", text: summaryText }],
        });
      } catch {
        // Non-blocking context sync
      }
    },
    [app, standaloneMode],
  );

  const handleOpenClause = useCallback(
    async (sopId: string, clauseId: string) => {
      setState((prev) =>
        prev
          ? {
              ...prev,
              active_tab: "editor",
              selected_sop_id: sopId,
              selected_clause_id: clauseId,
            }
          : prev,
      );
      setActiveTab("editor");
      try {
        setBusyAction("open-doc");
        const payload = await invokeTool(TOOL_NAMES.OPEN_SOP_DOCUMENT, {
          sop_id: sopId,
          clause_id: clauseId,
        });
        if (payload) {
          setState(payload.state);
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not open the selected SOP document.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool],
  );

  const handleSelectSop = useCallback(
    async (sopId: string) => {
      setState((prev) =>
        prev
          ? {
              ...prev,
              selected_sop_id: sopId,
              selected_clause_id: null,
            }
          : prev,
      );
      try {
        setBusyAction("open-doc");
        const payload = await invokeTool(TOOL_NAMES.OPEN_SOP_DOCUMENT, {
          sop_id: sopId,
        });
        if (payload) {
          setState(payload.state);
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not switch SOP document.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool],
  );

  const handleSelectClause = useCallback((clauseId: string) => {
    setState((prev) =>
      prev ? { ...prev, selected_clause_id: clauseId } : prev,
    );
  }, []);

  const handleStageRedline = useCallback(
    async (args: ProposeClauseEditArgs) => {
      try {
        setBusyAction("stage");
        const payload = await invokeTool(
          TOOL_NAMES.PROPOSE_CLAUSE_EDIT,
          args as unknown as Record<string, unknown>,
        );
        if (payload) {
          setState(payload.state);
          setBanner({
            text:
              payload.summary ||
              `Staged tracked redline on ${args.clause_id}. Review inline changes and click Approve & Save when ready.`,
          });
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not stage redline edit.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool],
  );

  const handleApproveRevision = useCallback(
    async (args: CommitClauseRevisionArgs) => {
      try {
        setBusyAction("commit");
        const payload = await invokeTool(
          TOOL_NAMES.COMMIT_CLAUSE_REVISION,
          args as unknown as Record<string, unknown>,
        );
        if (payload) {
          setState(payload.state);
          const cascadedCount = payload.cascaded_entries?.length ?? 0;
          const summaryMsg =
            payload.summary ||
            `Approved revision for ${args.clause_id}${
              cascadedCount > 0
                ? ` and synchronized ${cascadedCount} partner SOP clause${
                    cascadedCount === 1 ? "" : "s"
                  }`
                : ""
            }.`;
          setBanner({ text: summaryMsg });

          const contextLines = [
            `Cymbal Compliance Workbench update approved by ${activeActor}:`,
            `- Clause: ${args.clause_id} in ${payload.active_sop?.sop_id ?? payload.state.selected_sop_id} (now Rev ${payload.active_sop?.revision ?? "updated"})`,
            `- Approved wording: "${args.new_text ?? ""}"`,
            `- Rationale: ${args.rationale ?? "Deterministic compliance refinement"}`,
            `- Cascaded partner clauses: ${
              payload.cascaded_entries?.map((e) => `${e.sop_id}/${e.clause_id}`).join(", ") || "None"
            }`,
            `- Remaining open review flags: ${payload.state.kpis.open_flags}`,
          ].join("\n");

          await syncContextToAssistant(contextLines);
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not approve and save clause revision.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool, activeActor, syncContextToAssistant],
  );

  const handleAskAssistant = useCallback(
    async (clause: ComplianceClause, sop: SopDocument, draftText: string) => {
      const prompt = [
        `Please tighten and polish clause ${clause.clause_id} (§${clause.section_number} ${clause.section_title}) in ${sop.sop_id} (${sop.title}) so it is concise, unambiguous, and objectively testable.`,
        clause.flag_reason ? `Current review finding: ${clause.flag_reason}` : "",
        `Current draft wording: "${draftText}"`,
        `Markets: ${clause.market_scope.join(", ")}. Please return a single drop-in replacement sentence and briefly explain any editorial improvements.`,
      ]
        .filter(Boolean)
        .join("\n");

      if (!app || standaloneMode) {
        setBanner({
          text: "Assistant message prepared. Open this workbench inside your workspace assistant chat to send wording requests directly.",
        });
        return;
      }

      try {
        setBusyAction("ask-assistant");
        await syncContextToAssistant(
          `Reviewer ${activeActor} is editing ${sop.sop_id} ${clause.clause_id} (§${clause.section_number} ${clause.section_title}). Draft text: "${draftText}"`,
        );
        const { isError } = await app.sendMessage({
          role: "user",
          content: [{ type: "text", text: prompt }],
        });
        setBanner({
          text: isError
            ? "Unable to send message to the chat assistant right now."
            : `Sent wording polish request for ${clause.clause_id} to the assistant.`,
          isError: Boolean(isError),
        });
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Unable to send request to assistant.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [app, standaloneMode, activeActor, syncContextToAssistant],
  );

  const handleExportDocx = useCallback(
    async (sopId: string): Promise<DocxExportPayload | null> => {
      try {
        setBusyAction("export");
        const payload = await invokeTool(TOOL_NAMES.EXPORT_RECOMPILED_DOCX, {
          sop_id: sopId,
          actor: activeActor,
        });
        if (payload) {
          setState(payload.state);
          if (payload.docx_export) {
            setLastExport(payload.docx_export);
            setBanner({
              text: `Compiled ${payload.docx_export.filename} (Rev ${payload.docx_export.revision}) — ready for download and document vault upload.`,
            });
            await syncContextToAssistant(
              `Reviewer ${activeActor} compiled updated Word document ${payload.docx_export.filename} (${payload.docx_export.sop_id} Rev ${payload.docx_export.revision}, ${payload.docx_export.approved_changes_in_doc} approved changes).`,
            );
            return payload.docx_export;
          }
        }
        return null;
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not compile updated Word (.docx) document.",
          isError: true,
        });
        return null;
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool, activeActor, syncContextToAssistant],
  );

  const handleRunPacketScan = useCallback(
    async (packet: RegulatoryChangePacket) => {
      try {
        setBusyAction(`impact-${packet.packet_id}`);
        const payload = await invokeTool(TOOL_NAMES.ANALYZE_REGULATORY_IMPACT, {
          packet_id: packet.packet_id,
          channel: packet.channel,
        });
        if (payload) {
          setState(payload.state);
          setBanner({
            text:
              payload.summary ||
              `Completed regulatory impact assessment for ${packet.title}.`,
          });
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not complete regulatory impact scan.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool],
  );

  const handleRunCustomScan = useCallback(
    async (
      policyTitle: string,
      policyText: string,
      channel: ChangeChannel,
    ) => {
      try {
        setBusyAction("impact-custom");
        const payload = await invokeTool(TOOL_NAMES.ANALYZE_REGULATORY_IMPACT, {
          policy_title: policyTitle,
          policy_text: policyText,
          channel,
        });
        if (payload) {
          setState(payload.state);
          setBanner({
            text:
              payload.summary ||
              `Completed impact assessment for "${policyTitle}".`,
          });
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not analyze pasted policy text.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool],
  );

  const handleOpenAndStageImpact = useCallback(
    async (impact: ImpactItem, packetId?: string) => {
      try {
        setBusyAction(`stage-${impact.clause_id}`);
        const payload = await invokeTool(TOOL_NAMES.PROPOSE_CLAUSE_EDIT, {
          clause_id: impact.clause_id,
          proposed_text: impact.proposed_text,
          rationale: impact.rationale,
          actor: activeActor,
          source_packet_id: packetId,
          cascade_partner_ids: impact.partner_clause_ids,
        });
        if (payload) {
          setState({
            ...payload.state,
            active_tab: "editor",
            selected_sop_id: impact.sop_id,
            selected_clause_id: impact.clause_id,
          });
          setActiveTab("editor");
          setBanner({
            text: `Staged regulatory redline in ${impact.sop_id} (§${impact.section_number}) and opened Document Editor.`,
          });
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not stage regulatory redline.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool, activeActor],
  );

  const handleToggleFullscreen = useCallback(async () => {
    const nextMode = isFullscreen ? "inline" : "fullscreen";
    if (app && !standaloneMode) {
      try {
        const result = await app.requestDisplayMode({ mode: nextMode });
        setIsFullscreen(result.mode === "fullscreen");
        return;
      } catch {
        // Fallback to local state toggle if host denies mode switch
      }
    } else if (typeof document !== "undefined") {
      try {
        if (!document.fullscreenElement && nextMode === "fullscreen") {
          await document.documentElement.requestFullscreen();
        } else if (document.fullscreenElement && nextMode === "inline") {
          await document.exitFullscreen();
        }
      } catch {
        // Ignore fullscreen API restrictions in headless browsers
      }
    }
    setIsFullscreen(nextMode === "fullscreen");
  }, [app, standaloneMode, isFullscreen]);

  const handleResetDemo = useCallback(async () => {
    try {
      setBusyAction("reset");
      const payload = await invokeTool(TOOL_NAMES.RESET_DEMO_DATA, {
        actor: activeActor,
      });
      if (payload) {
        setState(payload.state);
        setActiveTab("queue");
        setLastExport(null);
        setBanner({ text: "Workspace reset to initial Cymbal Coffee Roasters baseline." });
      }
    } catch (err) {
      setBanner({
        text:
          err instanceof Error ? err.message : "Unable to reset workspace data.",
        isError: true,
      });
    } finally {
      setBusyAction(null);
    }
  }, [invokeTool, activeActor]);

  const handleInvokeOpsTool = useCallback(
    async (name: ToolName, args: Record<string, unknown>) => {
      try {
        setBusyAction("ops");
        const payload = await invokeTool(name, args);
        if (payload) {
          applyPayload(payload, "card");
        }
      } catch (err) {
        setBanner({
          text:
            err instanceof Error
              ? err.message
              : "Could not complete operational request.",
          isError: true,
        });
      } finally {
        setBusyAction(null);
      }
    },
    [invokeTool, applyPayload],
  );

  const safeInsets = hostContext?.safeAreaInsets;
  const shellStyle = {
    paddingTop: safeInsets?.top,
    paddingRight: safeInsets?.right,
    paddingBottom: safeInsets?.bottom,
    paddingLeft: safeInsets?.left,
    ...(typeof fixedHeight === "number" ? { height: `${fixedHeight}px` } : {}),
    ...(typeof maxHeight === "number" ? { maxHeight: `${maxHeight}px` } : {}),
    ...(typeof fixedWidth === "number"
      ? { width: `${fixedWidth}px` }
      : typeof maxWidth === "number"
        ? { maxWidth: `${maxWidth}px` }
        : {}),
  };
  const shellClass = `wb-shell${isFullscreen ? " is-fullscreen" : ""}${isConstrained ? " is-constrained" : ""}`;

  if (fleetOpen) {
    return (
      <div
        ref={shellRef}
        className={shellClass}
        data-theme-active={theme}
        style={shellStyle}
      >
        <FleetOperationsView
          invokeTool={invokeTool}
          initialStoreId={fleetStoreId}
          onOpenCompliance={(tab) => {
            setActiveTab(tab);
            setViewMode("workbench");
            setFleetOpen(false);
          }}
          onClose={() => setFleetOpen(false)}
        />
      </div>
    );
  }

  if (viewMode === "card" && !isFullscreen && state) {
    return (
      <div
        ref={shellRef}
        className="wb-shell wb-shell-compact"
        data-theme-active={theme}
        style={{
          paddingTop: safeInsets?.top,
          paddingRight: safeInsets?.right,
          paddingBottom: safeInsets?.bottom,
          paddingLeft: safeInsets?.left,
        }}
      >
        <FocusedTaskCard
          toolName={activeToolName}
          state={state}
          latestPayload={latestPayloadState}
          activeActor={activeActor}
          lastExport={lastExport}
          busyAction={busyAction}
          onOpenFullWorkbench={(tab) => {
            if (tab) setActiveTab(tab);
            setViewMode("workbench");
          }}
          onToggleFullscreen={handleToggleFullscreen}
          onOpenClause={(sopId, clauseId) => {
            setActiveToolName(TOOL_NAMES.OPEN_SOP_DOCUMENT);
            void handleOpenClause(sopId, clauseId);
          }}
          onStageRedline={(clauseId, proposedText, rationale, partnerIds, packetId) => {
            setActiveToolName(TOOL_NAMES.PROPOSE_CLAUSE_EDIT);
            void handleStageRedline({
              clause_id: clauseId,
              proposed_text: proposedText,
              rationale,
              actor: activeActor,
              cascade_partner_ids: partnerIds,
              source_packet_id: packetId,
            });
          }}
          onApproveRevision={(clauseId, newText, rationale, cascade, partnerIds) => {
            setActiveToolName(TOOL_NAMES.COMMIT_CLAUSE_REVISION);
            void handleApproveRevision({
              clause_id: clauseId,
              new_text: newText,
              rationale,
              actor: activeActor,
              cascade_partner_clauses: cascade,
              partner_clause_ids: partnerIds,
            });
          }}
          onExportDocx={(sopId) => {
            setActiveToolName(TOOL_NAMES.EXPORT_RECOMPILED_DOCX);
            void handleExportDocx(sopId);
          }}
          onOpenAndStageImpact={(impact, packetId) => {
            setActiveToolName(TOOL_NAMES.PROPOSE_CLAUSE_EDIT);
            void handleOpenAndStageImpact(impact, packetId);
          }}
          onInvokeOpsTool={(name, args) => {
            void handleInvokeOpsTool(name, args);
          }}
          onOpenFleetOperations={(storeId) => {
            setFleetStoreId(storeId);
            setFleetOpen(true);
          }}
        />
      </div>
    );
  }

  return (
    <div
      ref={shellRef}
      className={shellClass}
      data-theme-active={theme}
      style={shellStyle}
    >
      {/* Clean Neutral Header */}
      <header className="wb-topbar">
        <div className="wb-brand">
          <span className="wb-brand-title">Compliance Workbench</span>
        </div>

        <div className="wb-topbar-controls">
          <button
            type="button"
            className="wb-topbar-btn"
            onClick={toggleTheme}
            title="Toggle Light or Dark mode"
            aria-label="Toggle Light or Dark theme"
          >
            {theme === "dark" ? "Light Mode" : "Dark Mode"}
          </button>
          <div className="wb-reviewer-pill" title="Active Compliance Reviewer">
            <span className="wb-reviewer-avatar" aria-hidden="true">
              {isVerifiedAuth ? getInitials(activeActor) : activePersona.initials}
            </span>
            {isVerifiedAuth ? (
              <>
                <span style={{ fontWeight: 600 }}>{activeActor}</span>
                <span className="wb-verified-tag">Verified</span>
              </>
            ) : (
              <select
                className="wb-reviewer-select"
                aria-label="Select compliance reviewer"
                value={selectedPersonaId}
                onChange={(e) => setSelectedPersonaId(e.target.value)}
              >
                {REVIEWER_PERSONAS.map((persona) => (
                  <option key={persona.id} value={persona.id}>
                    {persona.label}
                  </option>
                ))}
              </select>
            )}
          </div>

          {!WORKBENCH_DEFAULT_TOOLS.has(activeToolName) && !isFullscreen && (
            <button
              type="button"
              className="wb-topbar-btn"
              onClick={() => setViewMode("card")}
              title="Return to compact focused task card"
            >
              Compact Card
            </button>
          )}

          <button
            type="button"
            className="wb-topbar-btn"
            disabled={busyAction !== null}
            onClick={handleResetDemo}
            title="Reset workspace clauses and audit trail to baseline"
          >
            Reset
          </button>

          <button
            type="button"
            className="wb-topbar-btn"
            onClick={handleToggleFullscreen}
            aria-pressed={isFullscreen}
          >
            {isFullscreen ? "Compact View" : "Fullscreen"}
          </button>
        </div>
      </header>

      {/* 4 Crisp Navigation Tabs */}
      <nav className="wb-nav" role="tablist" aria-label="Workbench sections">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "queue"}
          className={`wb-tab${activeTab === "queue" ? " is-active" : ""}`}
          onClick={() => setActiveTab("queue")}
        >
          <span>Review Queue</span>
          {state && (
            <span
              className={`wb-tab-badge${state.kpis.open_flags > 0 ? " is-alert" : ""}`}
            >
              {state.kpis.open_flags}
            </span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "editor"}
          className={`wb-tab${activeTab === "editor" ? " is-active" : ""}`}
          onClick={() => setActiveTab("editor")}
        >
          <span>Document Editor</span>
          {state && state.kpis.staged_edits > 0 && (
            <span className="wb-tab-badge">{state.kpis.staged_edits}</span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "impact"}
          className={`wb-tab${activeTab === "impact" ? " is-active" : ""}`}
          onClick={() => setActiveTab("impact")}
        >
          <span>Rule Changes</span>
          {state && (
            <span className="wb-tab-badge">{state.change_packets.length}</span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "register"}
          className={`wb-tab${activeTab === "register" ? " is-active" : ""}`}
          onClick={() => {
            setRegisterSubTab("clauses");
            setActiveTab("register");
          }}
        >
          <span>Register</span>
          {state && (
            <span className="wb-tab-badge">{state.kpis.total_clauses}</span>
          )}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={a2uiOpen}
          className="wb-tab"
          data-testid="open-a2ui-v10"
          onClick={() => setA2uiOpen((x) => !x)}
        >
          <span>A2UI v1.0</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={false}
          className="wb-tab"
          data-testid="open-fleet-ops"
          onClick={() => setFleetOpen(true)}
        >
          <span>Fleet Ops</span>
          <span className="wb-tab-badge">12</span>
        </button>
      </nav>

      {/* Dismissible Status Banner */}
      {banner && (
        <div
          className={`wb-banner${banner.isError ? " is-error" : ""}`}
          role="status"
          aria-live="polite"
        >
          <span>{banner.text}</span>
          <button
            type="button"
            className="wb-banner-close"
            onClick={() => setBanner(null)}
            aria-label="Dismiss status message"
          >
            ×
          </button>
        </div>
      )}

      {/* Active Tab Content */}
      <main className="wb-main">
        {a2uiOpen ? (
          <A2uiSurfaceView invokeTool={invokeTool} dark={theme === "dark"} />
        ) : !state ? (
          <div className="wb-loading">
            <div className="wb-spinner" aria-hidden="true" />
            <div>Loading Cymbal Coffee Roasters compliance workspace...</div>
          </div>
        ) : activeTab === "queue" ? (
          <ReviewQueueView
            state={state}
            onOpenClause={handleOpenClause}
            busy={busyAction !== null}
          />
        ) : activeTab === "editor" ? (
          <DocxViewerEditor
            state={state}
            activeActor={activeActor}
            onSelectSop={handleSelectSop}
            onSelectClause={handleSelectClause}
            onOpenClause={handleOpenClause}
            onStageRedline={handleStageRedline}
            onApproveRevision={handleApproveRevision}
            onAskAssistant={handleAskAssistant}
            onExportDocx={handleExportDocx}
            lastExport={lastExport}
            onDismissExport={() => setLastExport(null)}
            busyAction={busyAction}
          />
        ) : activeTab === "impact" ? (
          <RegulatoryImpactView
            state={state}
            onRunPacketScan={handleRunPacketScan}
            onRunCustomScan={handleRunCustomScan}
            onOpenAndStageImpact={handleOpenAndStageImpact}
            busyAction={busyAction}
          />
        ) : (
          <RequirementsRegisterView
            state={state}
            initialSubTab={registerSubTab}
            onOpenClause={handleOpenClause}
          />
        )}
      </main>
    </div>
  );
}

/**
 * Embedded host runtime: registers ALL lifecycle handlers in onAppCreated
 * BEFORE connect() and automatically applies host theme & style variables.
 */
function HostConnectedWorkbench() {
  const [hostContext, setHostContext] = useState<McpUiHostContext | undefined>();
  const [latestPayload, setLatestPayload] = useState<ToolPayload | null>(null);

  const { app, error } = useApp({
    appInfo: {
      name: "Cymbal Compliance & Packaging Workbench",
      version: "1.0.0",
    },
    capabilities: {},
    onAppCreated: (createdApp) => {
      createdApp.onteardown = async () => {
        return {};
      };

      createdApp.ontoolinput = () => {
        // Tool arguments received from host; state updates arrive on tool result
      };

      createdApp.ontoolresult = (result) => {
        const parsed = extractToolPayload(result);
        if (parsed) {
          setLatestPayload(parsed);
        }
      };

      createdApp.ontoolcancelled = () => {
        // Host cancelled an in-flight tool call
      };

      createdApp.onerror = (err) => {
        console.error("Workbench host channel error:", err);
      };

      createdApp.onhostcontextchanged = (params) => {
        setHostContext((prev) => ({ ...prev, ...params }));
      };
    },
  });

  useEffect(() => {
    if (app) {
      setHostContext(app.getHostContext());
    }
  }, [app]);

  useHostStyleVariables(app, hostContext);

  // If opened in a non-host iframe where handshake fails, degrade gracefully to preview mode
  if (error) {
    return (
      <WorkbenchSurface
        app={null}
        standaloneMode={true}
        initialPayload={latestPayload}
      />
    );
  }

  return (
    <WorkbenchSurface
      app={app}
      hostContext={hostContext}
      initialPayload={latestPayload}
      standaloneMode={false}
    />
  );
}

function WorkbenchBootstrap() {
  const isEmbedded =
    typeof window !== "undefined" && window.parent !== window;

  if (isEmbedded) {
    return <HostConnectedWorkbench />;
  }
  return <WorkbenchSurface app={null} standaloneMode={true} />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <WorkbenchBootstrap />
  </StrictMode>,
);
