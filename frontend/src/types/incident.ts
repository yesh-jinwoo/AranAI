import type { EvidenceItem } from './evidence';

export type Provenance = 'user' | 'ai_suggested' | 'ai_confirmed' | 'system';

export interface IncidentField<T> {
  value: T | null;
  provenance: Provenance;
  /** Present only for AI suggestions (0–1). Never presented as a precise probability. */
  confidence?: number;
  updatedAt: string;
}

export type IncidentStatus = 'draft' | 'collecting' | 'ready_for_review' | 'report_generated';

export type IncidentFieldKey =
  | 'category'
  | 'description'
  | 'occurredAt'
  | 'timeApprox'
  | 'platform'
  | 'suspects'
  | 'financialLoss'
  | 'actionsTaken';

export interface CategoryRef {
  code: string;
  label: string;
}

export type SuspectType = 'url' | 'email' | 'phone' | 'account' | 'other';

export interface SuspectIdentifier {
  type: SuspectType;
  value: string;
}

export interface FinancialLoss {
  amount: number;
  currency: 'INR';
  method?: string;
}

export interface Completeness {
  required: IncidentFieldKey[];
  completed: IncidentFieldKey[];
  percent: number;
}

export interface LatestReportSummary {
  reportId: string;
  reportReference: string;
  reportRevision: number;
  lifecycleState: import('./report').ReportLifecycleState;
  stale: boolean;
  exportEligible: boolean;
  updatedAt: string;
  approvedAt?: string | null;
}

export interface Incident {
  capabilities?: { pdf: boolean; uploads: boolean };
  latestReport?: LatestReportSummary | null;
  conversationState?: import('./chat').ConversationState;
  nextField?: IncidentFieldKey | null;
  progress?: import('./chat').ChatProgress;
  classification?: import('./chat').ClassificationProposal | null;
  id: string;
  reference: string;
  status: IncidentStatus;
  version: number;
  createdAt: string;
  updatedAt: string;
  category: IncidentField<CategoryRef>;
  description: IncidentField<string>;
  occurredAt: IncidentField<string>;
  timeApprox: IncidentField<string>;
  platform: IncidentField<string>;
  suspects: IncidentField<SuspectIdentifier[]>;
  financialLoss: IncidentField<FinancialLoss>;
  actionsTaken: IncidentField<string[]>;
  evidence: EvidenceItem[];
  completeness: Completeness;
}

/** User-editable subset used by the review screen. */
export interface IncidentEdit {
  description?: string | null;
  occurredAt?: string | null;
  timeApprox?: string | null;
  platform?: string | null;
  suspects?: SuspectIdentifier[];
  financialLoss?: FinancialLoss | null;
  actionsTaken?: string[];
  category?: CategoryRef | null;
}
