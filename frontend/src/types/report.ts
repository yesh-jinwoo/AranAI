import type { EvidenceItem } from './evidence';
import type { Provenance } from './incident';

export interface ReportRow {
  field?: string;
  suggestedField?: string;
  label: string;
  value: string;
  provenance: Provenance;
}

export interface ReportSection {
  id: string;
  title: string;
  rows: ReportRow[];
}

export type ReportChoices = Record<string, 'keep' | 'latest'>;
interface ComparisonValue {
  value: string | null;
  suggested: boolean;
}

export interface IncidentReport {
  refresh?: {
    sourceVersion: number;
    attachmentsChanged: boolean;
    differences: Array<{ field: string; label: string; saved: ComparisonValue; latest: ComparisonValue }>;
  };
  sourceChanged?: boolean;
  confirmed: boolean;
  revision: string;
  incidentId: string;
  reference: string;
  generatedAt: string;
  statusLabel: string;
  categoryLabel: string;
  sections: ReportSection[];
  recommendations: string[];
  evidence: EvidenceItem[];
  disclaimer: string;
}

export const REPORT_DISCLAIMER =
  'This document was generated with the assistance of the ARAN AI reporting tool to help the reporter organise information. It is not an official government document and it has not been submitted to any authority. Information marked as an AI suggestion was proposed by the assistant and should be reviewed by the reporter.';

/* ------------------------------------------------------------------ */
/* Phase 6.2 ReportDraft contract (matches backend/app/schemas/report_draft.py) */
/* ------------------------------------------------------------------ */

export type SupportedLanguage = 'en' | 'ta' | 'ta-Latn';

export type GenerationMethod =
  | 'ollama'
  | 'deterministic'
  | 'fallback_timeout'
  | 'fallback_validation'
  | 'fallback_unavailable'
  | 'fallback_busy'
  | 'fallback_language';

export interface DraftMoney {
  amount: string;
  currency: 'INR';
}

export interface DraftReviewedValue {
  key: string;
  value: string | DraftMoney;
  page?: number | null;
  method?: 'ocr' | 'text' | 'pdf-text' | null;
  origin: 'confirmed_evidence';
}

export interface DraftDiscrepancy {
  field: string;
  evidenceId: string;
  evidenceField: string;
  reason: string;
}

export interface ReportDraftMetadata {
  draftId: string;
  incidentId: string;
  schemaVersion: '1';
  sourceRevision: number;
  generatedAt: string;
  language: SupportedLanguage;
  generationMethod: GenerationMethod;
  fallbackReason?: string | null;
  status: 'draft';
}

export interface ReportDraftClassification {
  categoryCode?: string | null;
  categoryLabel?: string | null;
  suggestedCode?: string | null;
  suggestedLabel?: string | null;
  confirmationStatus: 'confirmed' | 'suggested' | 'unclassified';
  method?: 'prototype_ml' | 'ml_family_rule_subtype' | 'deterministic_rules' | 'user' | null;
  confidence?: number | null;
  uncertaintyWording: string;
}

export interface StructuredIncidentDetails {
  description?: string | null;
  occurredAt?: string | null;
  occurredAtPrecision?: 'date' | 'approximate' | 'unspecified' | null;
  timeApprox?: string | null;
  platform?: string | null;
  timeline?: string | null;
  transactionAuthorized?: boolean | null;
  accountAccessible?: boolean | null;
  complaintSubmitted?: boolean | null;
  factProvenance: Record<string, string>;
}

export interface TransactionAmountEntry {
  evidenceId: string;
  amount: DraftMoney;
  page?: number | null;
  method?: 'ocr' | 'text' | 'pdf-text' | null;
  origin: 'confirmed_evidence';
}

export interface FinancialInformation {
  reportedLoss?: DraftMoney | null;
  reportedLossOrigin?: 'user' | 'user_corrected' | 'user_confirmed' | 'inference' | 'unknown' | null;
  confirmedTransactionAmounts: TransactionAmountEntry[];
  hasAmountConflict: boolean;
  conflictNote?: string | null;
}

export interface EvidenceReference {
  attachmentId: string;
  mimeType: string;
  sha256?: string | null;
  confirmationStatus: 'confirmed' | 'partial' | 'unconfirmed' | 'none';
  confirmedFields: DraftReviewedValue[];
  pendingCount: number;
  duplicateOf?: string | null;
}

export interface RecommendedAction {
  action: string;
  sourceId?: string | null;
  priority: 'urgent' | 'standard';
  basis: 'verified_guidance' | 'completeness_gap';
}

export interface MissingAndConflicts {
  essentialMissing: string[];
  optionalMissing: string[];
  unknown: string[];
  skipped: string[];
  unconfirmed: string[];
  conflicts: DraftDiscrepancy[];
  uncertaintyNotes: string[];
  followUpQuestions: string[];
}

export interface OfficialReference {
  sourceId: string;
  sectionId: string;
  title: string;
  publisher: string;
  url: string;
  verified: string;
}

export interface ReportDraft {
  metadata: ReportDraftMetadata;
  title: string;
  classification: ReportDraftClassification;
  executiveSummary: string;
  detailedNarrative: string;
  structuredDetails: StructuredIncidentDetails;
  financialInformation: FinancialInformation;
  preliminaryEvidenceReferences: EvidenceReference[];
  actionsTaken: string[];
  recommendedNextActions: RecommendedAction[];
  missingAndConflicts: MissingAndConflicts;
  officialReferences: OfficialReference[];
  timeline?: IncidentTimeline | null;
  evidenceSummary?: EvidenceSummaryResponse | null;
  disclaimer: string;
  reviewRequired: boolean;
  stale: boolean;
}

export interface ReportDraftRequest {
  language?: SupportedLanguage | null;
  expectedRevision?: number | null;
  idempotencyKey?: string | null;
}

/* ------------------------------------------------------------------ */
/* Phase 6.3 IncidentTimeline contract (matches backend/app/schemas/timeline.py) */
/* ------------------------------------------------------------------ */

export type TemporalPrecision =
  | 'exact_datetime'
  | 'exact_date'
  | 'approximate_datetime'
  | 'approximate_date'
  | 'date_range'
  | 'relative_sequence'
  | 'unknown';

export type EventRelation =
  | 'before'
  | 'after'
  | 'approximately_after'
  | 'same_period'
  | 'unknown_order';

export interface TimelineRelationship {
  targetEventId: string;
  relation: EventRelation;
  expression?: string | null;
}

export interface TimelineEvent {
  eventId: string;
  incidentId: string;
  eventType: string;
  title: string;
  description: string;
  occurredDate?: string | null;
  occurredTime?: string | null;
  timezone?: string | null;
  earliestAt?: string | null;
  latestAt?: string | null;
  originalExpression?: string | null;
  timeDescription?: string | null;
  precision: TemporalPrecision;
  relationships: TimelineRelationship[];
  amount?: DraftMoney | null;
  platform?: string | null;
  sourceType: 'consolidated_fact' | 'user_message' | 'confirmed_evidence' | 'llm_extracted';
  sourceId?: string | null;
  evidenceId?: string | null;
  evidenceReferences?: string[];
  confirmationStatus: 'confirmed' | 'user_reported' | 'unconfirmed' | 'conflicting';
  uncertain: boolean;
  conflictReason?: string | null;
  reviewRequired: boolean;
}

export interface TimelineConflict {
  eventId?: string | null;
  field: string;
  evidenceId?: string | null;
  reason: string;
  values: string[];
}

export interface MetadataTimestamps {
  incidentCreatedAt?: string | null;
  incidentUpdatedAt?: string | null;
  evidenceUploadedAt: string[];
  reportGeneratedAt?: string | null;
}

export interface IncidentTimeline {
  schemaVersion: '1';
  incidentId: string;
  sourceRevision: number;
  generatedAt: string;
  events: TimelineEvent[];
  undatedEvents: TimelineEvent[];
  uncertainOrderEvents: TimelineEvent[];
  conflicts: TimelineConflict[];
  missingTemporalInfo: string[];
  extractionMethod: 'deterministic' | 'ollama_assisted';
  metadataTimestamps: MetadataTimestamps;
}

/* ------------------------------------------------------------------ */
/* Phase 6.4 EvidenceSummary contract (matches backend/app/schemas/evidence_summary.py) */
/* ------------------------------------------------------------------ */

export type EvidenceCategory =
  | 'transaction_receipt'
  | 'payment_confirmation'
  | 'bank_statement_excerpt'
  | 'suspicious_message'
  | 'email_screenshot'
  | 'chat_screenshot'
  | 'account_security_notification'
  | 'suspicious_website_screenshot'
  | 'order_confirmation'
  | 'harassment_message'
  | 'identity_misuse_document'
  | 'device_security_notification'
  | 'complaint_acknowledgement'
  | 'other_supporting_document'
  | 'unknown';

export type EvidenceLifecycleState =
  | 'uploaded'
  | 'processing'
  | 'processed'
  | 'awaiting_confirmation'
  | 'partially_confirmed'
  | 'confirmed'
  | 'rejected'
  | 'unreadable'
  | 'processing_failed';

export type FactRelationship =
  | 'supports'
  | 'corroborates'
  | 'provides_context'
  | 'potentially_relates_to'
  | 'conflicts_with'
  | 'requires_clarification';

export interface EvidenceIntegrity {
  algorithm: 'SHA-256';
  sha256?: string | null;
  sizeBytes: number;
  note: string;
}

export interface FactLink {
  factKey: string;
  relationship: FactRelationship;
  note?: string | null;
}

export interface TimelineLink {
  eventId: string;
  relationship: string;
  uncertain: boolean;
}

export interface PotentialDuplicate {
  evidenceId: string;
  referenceCode: string;
  reason: string;
}

export interface EvidenceConflict {
  field: string;
  evidenceId: string;
  referenceCode: string;
  reason: string;
}

export interface EvidenceItemSummary {
  evidenceId: string;
  referenceCode: string;
  incidentId: string;
  schemaVersion: '1';
  category: EvidenceCategory;
  categoryConfidence?: number | null;
  displayName: string;
  mimeType: string;
  sizeBytes: number;
  uploadedAt: string;
  methods: string[];
  lifecycleState: EvidenceLifecycleState;
  confirmedFields: DraftReviewedValue[];
  pendingCount: number;
  confirmationStatus: 'confirmed' | 'partial' | 'unconfirmed' | 'none';
  revision: number;
  integrity: EvidenceIntegrity;
  factLinks: FactLink[];
  timelineLinks: TimelineLink[];
  duplicateOf?: string | null;
  potentialDuplicates: PotentialDuplicate[];
  conflicts: EvidenceConflict[];
  limitations: string[];
  reviewRequired: boolean;
  description: string;
  descriptionMethod: GenerationMethod;
}

export interface EvidenceCompleteness {
  providedCount: number;
  confirmedCount: number;
  unresolvedCount: number;
  potentiallyUseful: string[];
  missingNote: string;
}

export interface EvidenceSummaryResponse {
  schemaVersion: '1';
  incidentId: string;
  sourceRevision: number;
  generatedAt: string;
  language: SupportedLanguage;
  generationMethod: GenerationMethod;
  inventory: EvidenceItemSummary[];
  conflicts: EvidenceConflict[];
  completeness: EvidenceCompleteness;
  limitationsStatement: string;
}

/* ------------------------------------------------------------------ */
/* Phase 6.5 ReportReview contract (matches backend/app/schemas/report_review.py) */
/* ------------------------------------------------------------------ */

export type ReportLifecycleState =
  | 'not_generated'
  | 'draft'
  | 'review_required'
  | 'editing'
  | 'validation_failed'
  | 'stale'
  | 'approved'
  | 'superseded';

export type RegenerableSection = 'summary' | 'narrative' | 'timeline' | 'evidence' | 'all';

export interface EditableNarrativePatch {
  title?: string | null;
  executiveSummary?: string | null;
  detailedNarrative?: string | null;
  uncertaintyNotes?: string | null;
  language?: SupportedLanguage | null;
}

export interface StructuredFactPatch {
  description?: string | null;
  occurredAt?: string | null;
  timeApprox?: string | null;
  platform?: string | null;
  financialLoss?: { amount: number; currency: 'INR'; method?: string } | null;
  transactionAuthorized?: boolean | null;
  accountAccessible?: boolean | null;
  actionsTaken?: string[] | null;
  category?: { code: string; label: string } | null;
}

export interface ReportReviewCreateRequest {
  language?: SupportedLanguage | null;
  forceNew?: boolean;
}

export interface ReportReviewUpdateRequest {
  expectedReportRevision: number;
  expectedIncidentRevision: number;
  narrative?: EditableNarrativePatch | null;
  facts?: StructuredFactPatch | null;
  acknowledgeConflicts?: boolean | null;
}

export interface ReportRegenerateRequest {
  expectedReportRevision: number;
  sections?: RegenerableSection[];
  overwriteManualEdits?: boolean;
  language?: SupportedLanguage | null;
}

export interface ReportApproveRequest {
  expectedReportRevision: number;
  expectedIncidentRevision: number;
  acknowledgeReview: boolean;
  acknowledgeConflicts?: boolean;
}

export interface ReportValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
  inconsistencies: string[];
  conflictsRemaining: boolean;
  approvalEligible: boolean;
}

export interface ApprovedReportSnapshot {
  approvedReportId: string;
  incidentId: string;
  reportRevision: number;
  sourceIncidentRevision: number;
  evidenceRevisions: Record<string, number>;
  language: SupportedLanguage;
  content: ReportDraft;
  approvedAt: string;
  status: 'approved';
  contentFingerprint: string;
  fingerprintNote: string;
  validation: ReportValidationResult;
}

export interface ReportReviewResponse {
  reportId: string;
  reportReference?: string | null;
  incidentId: string;
  schemaVersion: '1';
  reportRevision: number;
  sourceIncidentRevision: number;
  evidenceRevisions: Record<string, number>;
  language: SupportedLanguage;
  lifecycleState: ReportLifecycleState;
  stale: boolean;
  exportEligible?: boolean;
  stalenessReasons: string[];
  manualEdits: string[];
  validation: ReportValidationResult;
  content: ReportDraft;
  approvedSnapshot?: ApprovedReportSnapshot | null;
  editableFields: string[];
  protectedFields: string[];
  createdAt?: string | null;
  updatedAt: string;
  approvedAt?: string | null;
}

export interface ReportListItem {
  reportId: string;
  reportReference: string;
  reportRevision: number;
  sourceIncidentRevision: number;
  category?: string | null;
  language: SupportedLanguage;
  lifecycleState: ReportLifecycleState;
  stale: boolean;
  exportEligible: boolean;
  createdAt: string;
  updatedAt: string;
  approvedAt?: string | null;
}

export interface ReportListResponse {
  items: ReportListItem[];
  total: number;
}
