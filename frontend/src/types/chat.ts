import type { CategoryRef, Incident, IncidentFieldKey } from './incident';

export type ChatRole = 'user' | 'assistant' | 'system';
export type ChatMessageKind = 'text' | 'safety' | 'notice';

export interface ChatMessage {
  id: string;
  role: ChatRole;
  kind: ChatMessageKind;
  content: string;
  createdAt: string;
  /** True for demo-mode sample replies so the UI can label them honestly. */
  demo?: boolean;
  guidance?: boolean;
  /** Local generation outcome, when the optional provider is enabled. */
  generation?: string;
  /** Set by the client when a send fails; cleared on retry. */
  failed?: boolean;
}

export type ClassificationStatus = 'proposed' | 'confirmed' | 'uncertain';

export interface ClassificationProposal {
  category: CategoryRef;
  /** 0–1. Rendered as a labelled band, never as a precise probability. */
  confidence: number | null;
  status: ClassificationStatus;
  rationale: string[];
  alternatives: Array<{ code: string; label: string; confidence: number }>;
}

export type SafetySeverity = 'info' | 'warning' | 'critical';

export interface SafetyTip {
  id: string;
  severity: SafetySeverity;
  text: string;
}

export interface ExtractedField {
  field: IncidentFieldKey;
  value: unknown;
  confidence: number;
}

export type ChatStage = 'describe' | 'classify' | 'collect' | 'evidence' | 'review';

export interface ChatProgress {
  stage: ChatStage;
  percent: number;
  completed: IncidentFieldKey[];
  required: IncidentFieldKey[];
}

export type ConversationState = 'collecting' | 'awaiting_confirmation' | 'ready_for_review';

export interface SendMessageRequest {
  clientMessageId: string;
  content: string;
  pendingField: IncidentFieldKey | null;
}

export interface ChatTurnResult {
  userMessage?: { id: string; content: string };
  messages: ChatMessage[];
  incidentPatch: Partial<Incident>;
  classification: ClassificationProposal | null;
  extracted: ExtractedField[];
  suggestions: string[];
  progress: ChatProgress;
  conversationState: ConversationState;
  nextField: IncidentFieldKey | null;
  reportDraft?: import('./report').ReportDraft | null;
  timeline?: import('./report').IncidentTimeline | null;
  evidenceSummary?: import('./report').EvidenceSummaryResponse | null;
  reportReview?: import('./report').ReportReviewResponse | null;
}

export interface ChatSessionData {
  incident: Incident;
  messages: ChatMessage[];
  classification: ClassificationProposal | null;
  nextField: IncidentFieldKey | null;
  conversationState: ConversationState;
}
