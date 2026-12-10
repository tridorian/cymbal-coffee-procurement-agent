// SPDX-License-Identifier: Apache-2.0
/**
 * Shared TypeScript contracts for the Cymbal Coffee Roasters
 * Compliance & Packaging Workbench MCP App (Server + React UI).
 */

export type FlagType =
  | "ambiguity"
  | "editorial"
  | "missing_source"
  | "cross_doc_conflict"
  | "clean";

export type OpenFlagType = Exclude<FlagType, "clean">;

export type MarketCode = "US" | "EU+" | "UK" | "CA" | "BR" | "JP" | "GLOBAL";

export type ChangeChannel =
  | "regulation"
  | "retailer_protocol"
  | "internal_policy";

export type WorkbenchTab = "queue" | "editor" | "impact" | "register";

export type RegisterSubTab =
  | "clauses"
  | "definitions"
  | "test_methods"
  | "audit";

export type AuthMode = "oauth_verified" | "iam_demo";

export interface ComplianceClause {
  clause_id: string;
  sop_id: string;
  section_number: string;
  section_title: string;
  text: string;
  market_scope: MarketCode[];
  product_category: string;
  materials: string[];
  /** External regulatory/standard provenance; "??" indicates missing provenance. */
  external_source: string;
  /** Determinism & clarity confidence score between 0.0 and 1.0. */
  confidence_score: number;
  flag_type: FlagType;
  /** Plain-English explanation of why this clause is flagged (empty when clean). */
  flag_reason: string;
  /** Plain-English deterministic + editorial rewrite suggestion (empty when clean). */
  suggested_rewrite: string;
  /** Linked clause IDs in partner SOPs that may need synchronized updates. */
  partner_clause_ids: string[];
  /** Linked test method IDs from the Test Methods register. */
  test_method_ids: string[];
  last_updated: string;
  last_updated_by: string;
}

export interface SpecTableRow {
  parameter: string;
  threshold: string;
  markets: string;
  test_method: string;
  notes: string;
}

export interface SopRevisionRecord {
  revision: string;
  date: string;
  author: string;
  summary: string;
  clause_ids: string[];
}

export interface SopDocument {
  sop_id: string;
  title: string;
  revision: string;
  status: "Effective" | "Draft" | "In Review";
  effective_date: string;
  owner: string;
  department: string;
  category: string;
  scope: string;
  exemptions: string[];
  partner_sop_ids: string[];
  spec_table: SpecTableRow[];
  revision_history: SopRevisionRecord[];
}

export interface StagedEdit {
  clause_id: string;
  sop_id: string;
  original_text: string;
  proposed_text: string;
  rationale: string;
  proposed_by: string;
  proposed_at: string;
  source_packet_id?: string;
  cascade_partner_ids?: string[];
}

export interface ImpactItem {
  clause_id: string;
  sop_id: string;
  sop_title: string;
  section_number: string;
  section_title: string;
  severity: "high" | "medium" | "low";
  impact_summary: string;
  current_text: string;
  proposed_text: string;
  rationale: string;
  partner_clause_ids: string[];
}

export interface RegulatoryChangePacket {
  packet_id: string;
  title: string;
  channel: ChangeChannel;
  authority: string;
  effective_date: string;
  summary: string;
  raw_excerpt: string;
  impacted_sop_ids: string[];
  impacts: ImpactItem[];
}

export interface MasterDefinition {
  term_id: string;
  term: string;
  definition: string;
  where_used: string[];
  status: "Aligned" | "Drift Detected";
  drift_note?: string;
}

export interface TestMethod {
  method_id: string;
  name: string;
  standard_ref: string;
  equipment: string;
  applicable_sops: string[];
  pass_criteria: string;
}

export interface AuditLogEntry {
  event_id: string;
  timestamp: string;
  actor: string;
  action:
    | "commit_clause_revision"
    | "stage_redline"
    | "export_docx"
    | "reset_demo_data";
  sop_id: string;
  clause_id: string;
  old_revision?: string;
  new_revision?: string;
  before_text: string;
  after_text: string;
  rationale: string;
  cascaded_clause_ids: string[];
}

export interface ImpactJobState {
  job_id: string;
  status: "pending" | "running" | "completed" | "failed";
  packet_id?: string;
  channel?: ChangeChannel;
  query_label: string;
  created_at: string;
  completed_at?: string;
  impacts: ImpactItem[];
  summary: string;
}

export interface WorkbenchKpis {
  active_sops: number;
  total_clauses: number;
  open_flags: number;
  staged_edits: number;
  approved_revisions: number;
  flags_by_type: Record<OpenFlagType, number>;
}

export interface WorkbenchState {
  active_tab: WorkbenchTab;
  selected_sop_id: string;
  selected_clause_id: string | null;
  actor_email: string | null;
  default_actor: string;
  auth_mode: AuthMode;
  kpis: WorkbenchKpis;
  sops: SopDocument[];
  clauses: ComplianceClause[];
  staged_edits: Record<string, StagedEdit>;
  change_packets: RegulatoryChangePacket[];
  active_impact_job: ImpactJobState | null;
  definitions: MasterDefinition[];
  test_methods: TestMethod[];
  audit_log: AuditLogEntry[];
  last_updated: string;
}

export interface RevisionCertificate {
  certificate_id: string;
  sop_id: string;
  sop_title: string;
  revision: string;
  sha256_prefix: string;
  summary: string;
  generated_at: string;
  generated_by: string;
  recent_audit_entries: AuditLogEntry[];
}

export interface DocxExportPayload {
  sop_id: string;
  sop_title: string;
  revision: string;
  filename: string;
  mime_type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  byte_length: number;
  base64_docx: string;
  generated_at: string;
  generated_by: string;
  included_clause_count: number;
  approved_changes_in_doc: number;
  revision_certificate: RevisionCertificate;
}

export interface RegisterSearchResult {
  query: string;
  market?: MarketCode;
  product_category?: string;
  flag_type?: FlagType;
  clauses: ComplianceClause[];
  definitions: MasterDefinition[];
  test_methods: TestMethod[];
}

/**
 * Exact MCP tool names registered by the Cymbal Compliance server.
 * Use these constants in callServerTool() to guarantee 100% alignment.
 */
export const TOOL_NAMES = {
  OPEN_COMPLIANCE_WORKBENCH: "open_compliance_workbench",
  LIST_REVIEW_QUEUE: "list_review_queue",
  OPEN_SOP_DOCUMENT: "open_sop_document",
  ANALYZE_REGULATORY_IMPACT: "analyze_regulatory_impact",
  SEARCH_REQUIREMENTS_REGISTER: "search_requirements_register",
  PROPOSE_CLAUSE_EDIT: "propose_clause_edit",
  COMMIT_CLAUSE_REVISION: "commit_clause_revision",
  EXPORT_RECOMPILED_DOCX: "export_recompiled_docx",
  GET_APP_STATE: "get_app_state",
  RESET_DEMO_DATA: "reset_demo_data",
  LIST_CYMBAL_STORES: "list_cymbal_stores",
  GET_STORE_INVENTORY_STATUS: "get_store_inventory_status",
  LOOKUP_SUPPLIER_CATALOG: "lookup_supplier_catalog",
  SUBMIT_STORE_PURCHASE_ORDER: "submit_store_purchase_order",
  LOOKUP_EQUIPMENT_SOP: "lookup_equipment_sop",
  GET_FLEET_OPERATIONS_BRIEF: "get_fleet_operations_brief",
  CHECK_ONBOARDING_EQUIPMENT_COMPLIANCE: "check_onboarding_equipment_compliance",
  LIST_CYMBAL_SKILLS: "list_cymbal_skills",
  GET_CYMBAL_SKILL: "get_cymbal_skill",
  UPDATE_CYMBAL_SKILL: "update_cymbal_skill",
} as const;

export type ToolName = (typeof TOOL_NAMES)[keyof typeof TOOL_NAMES];

export interface OpenComplianceWorkbenchArgs {
  tab?: WorkbenchTab;
  sop_id?: string;
  clause_id?: string;
}

export interface ListReviewQueueArgs {
  flag_type?: FlagType | "all";
  sop_id?: string;
  market?: MarketCode;
}

export interface OpenSopDocumentArgs {
  sop_id: string;
  clause_id?: string;
}

export interface AnalyzeRegulatoryImpactArgs {
  packet_id?: string;
  policy_text?: string;
  policy_title?: string;
  channel?: ChangeChannel;
}

export interface SearchRequirementsRegisterArgs {
  query?: string;
  market?: MarketCode;
  product_category?: string;
  flag_type?: FlagType | "all";
  sub_tab?: RegisterSubTab;
}

export interface ProposeClauseEditArgs {
  clause_id: string;
  proposed_text: string;
  rationale: string;
  actor?: string;
  source_packet_id?: string;
  cascade_partner_ids?: string[];
}

export interface CommitClauseRevisionArgs {
  clause_id: string;
  new_text?: string;
  rationale?: string;
  actor?: string;
  cascade_partner_clauses?: boolean;
  partner_clause_ids?: string[];
  external_source?: string;
}

export interface ExportRecompiledDocxArgs {
  sop_id: string;
  actor?: string;
}

export interface GetAppStateArgs {
  job_id?: string;
  sop_id?: string;
  clause_id?: string;
}

export interface ResetDemoDataArgs {
  actor?: string;
}

export interface CymbalStoreInfo {
  store_id: string;
  name: string;
  region?: string;
  city: string;
  manager: string;
  status: "Operational" | "Attention Required";
  store_number?: number;
  monthly_budget_usd?: number;
  mtd_spend_usd?: number;
  equipment?: EquipmentStatusInfo[];
}

export interface EquipmentStatusInfo {
  equipment_id: string;
  name: string;
  status: "OK" | "WARNING" | "FAULT";
  temp_celsius: number;
  note: string;
}

export interface StoreBinTelemetryInfo {
  bin_id: string;
  store_id: string;
  store_name: string;
  item_name: string;
  category: "Beans" | "Milk" | "Packaging";
  level_percent: number;
  status: "CRITICAL" | "WARNING" | "HEALTHY";
  unit_summary: string;
  temp_celsius?: number;
  hourly_burn?: number;
  burn_unit?: string;
  hours_to_empty?: number;
  suggested_sku?: string;
}

export interface SupplierItemInfo {
  sku: string;
  supplier_name: string;
  item_name: string;
  category: "Beans" | "Milk" | "Packaging";
  compliance_cert: string;
  lead_time_hours: number;
  unit_price_usd: number;
}

export interface StorePurchaseOrderInfo {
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

/**
 * Canonical structuredContent payload returned by every MCP tool.
 * Always includes the latest WorkbenchState snapshot so the UI stays in sync.
 */
export interface ToolPayload {
  tool_name: ToolName;
  summary: string;
  state: WorkbenchState;
  queue_items?: ComplianceClause[];
  active_sop?: SopDocument;
  active_clauses?: ComplianceClause[];
  partner_clauses?: ComplianceClause[];
  staged_edit?: StagedEdit;
  audit_entry?: AuditLogEntry;
  cascaded_entries?: AuditLogEntry[];
  impact_job?: ImpactJobState;
  matched_packet?: RegulatoryChangePacket;
  search_results?: RegisterSearchResult;
  docx_export?: DocxExportPayload;
  stores?: CymbalStoreInfo[];
  bins?: StoreBinTelemetryInfo[];
  items?: SupplierItemInfo[];
  order?: StorePurchaseOrderInfo;
  [key: string]: unknown;
}
