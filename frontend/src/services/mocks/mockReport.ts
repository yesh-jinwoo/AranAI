import { buildReport, redactReportValue } from '@/lib/report';
import { ApiError } from '@/lib/errors';
import type {
  EvidenceItemSummary,
  EvidenceSummaryResponse,
  IncidentReport,
  IncidentTimeline,
  ReportApproveRequest,
  ReportDraft,
  ReportDraftRequest,
  ReportListResponse,
  ReportRegenerateRequest,
  ReportReviewCreateRequest,
  ReportReviewResponse,
  ReportReviewUpdateRequest,
  ReportValidationResult,
  SupportedLanguage,
  TimelineEvent,
} from '@/types/report';
import { mockStore } from './mockStore';

const { reports } = mockStore;
const reviews = new Map<string, ReportReviewResponse>();

export function mockGetReport(id: string): IncidentReport {
  mockStore.getIncident(id);
  const report = reports.get(id);
  if (!report) throw new Error('Report unavailable');
  return report;
}

export function mockGenerateReport(id: string) {
  const incident = mockStore.getIncident(id);
  if (!reports.has(id)) reports.set(id, buildReport(incident));
  return mockGetReport(id);
}

export function mockGenerateDraft(id: string, options?: ReportDraftRequest): ReportDraft {
  const incident = mockStore.getIncident(id);
  if (options?.expectedRevision != null && options.expectedRevision !== incident.version) {
    throw new Error('Incident was updated; reload and regenerate the draft.');
  }
  const categoryLabel = incident.category.value?.label ?? 'Unclassified cyber incident';
  const confirmed = incident.category.provenance !== 'ai_suggested';
  const loss = incident.financialLoss.value;
  const essentialMissing = incident.completeness.required.filter(
    (k) => !incident.completeness.completed.includes(k),
  );
  const description = incident.description.value?.trim() || 'No description provided yet.';
  const platform = incident.platform.value ?? null;
  const occurredAt = incident.occurredAt.value ?? null;

  return {
    metadata: {
      draftId: crypto.randomUUID(),
      incidentId: incident.id,
      schemaVersion: '1',
      sourceRevision: incident.version,
      generatedAt: new Date().toISOString(),
      language: options?.language ?? 'en',
      generationMethod: 'deterministic',
      fallbackReason: null,
      status: 'draft',
    },
    title: `Draft: ${categoryLabel}`,
    classification: {
      categoryCode: confirmed ? (incident.category.value?.code ?? null) : null,
      categoryLabel: confirmed ? categoryLabel : null,
      suggestedCode: !confirmed ? (incident.category.value?.code ?? null) : null,
      suggestedLabel: !confirmed ? categoryLabel : null,
      confirmationStatus: incident.category.value
        ? confirmed
          ? 'confirmed'
          : 'suggested'
        : 'unclassified',
      method: confirmed ? 'user' : 'deterministic_rules',
      confidence: incident.category.confidence ?? null,
      uncertaintyWording: confirmed
        ? `User-confirmed category: ${categoryLabel}.`
        : `Provisional classification (${categoryLabel}) awaiting user confirmation.`,
    },
    executiveSummary: `${categoryLabel} draft prepared from ${incident.completeness.completed.length} of ${incident.completeness.required.length} required details.`,
    detailedNarrative: redactReportValue(description),
    structuredDetails: {
      description: redactReportValue(description),
      occurredAt,
      occurredAtPrecision: occurredAt ? 'date' : 'unspecified',
      timeApprox: incident.timeApprox.value ?? null,
      platform,
      timeline: null,
      transactionAuthorized: null,
      accountAccessible: null,
      complaintSubmitted: null,
      factProvenance: {
        category: incident.category.provenance,
        description: incident.description.provenance,
      },
    },
    financialInformation: {
      reportedLoss: loss ? { amount: loss.amount.toFixed(2), currency: 'INR' } : null,
      reportedLossOrigin: loss ? 'user' : null,
      confirmedTransactionAmounts: [],
      hasAmountConflict: false,
      conflictNote: null,
    },
    preliminaryEvidenceReferences: incident.evidence.map((e) => ({
      attachmentId: e.id,
      mimeType: e.mimeType,
      sha256: null,
      confirmationStatus: e.fields?.some((f) => f.confirmed) ? 'confirmed' : 'unconfirmed',
      confirmedFields: [],
      pendingCount: e.fields?.filter((f) => !f.confirmed).length ?? 0,
      duplicateOf: null,
    })),
    actionsTaken: incident.actionsTaken.value ?? [],
    recommendedNextActions: [
      {
        action: 'Report financial cyber fraud immediately by calling 1930 or filing on cybercrime.gov.in.',
        sourceId: '1930-helpline',
        priority: 'urgent',
        basis: 'verified_guidance',
      },
    ],
    missingAndConflicts: {
      essentialMissing,
      optionalMissing: [],
      unknown: [],
      skipped: [],
      unconfirmed: [],
      conflicts: [],
      uncertaintyNotes: confirmed ? [] : ['Incident category has not been confirmed by the reporter.'],
      followUpQuestions: [],
    },
    officialReferences: [
      {
        sourceId: 'ncrp',
        sectionId: 'reporting',
        title: 'National Cyber Crime Reporting Portal',
        publisher: 'Ministry of Home Affairs',
        url: 'https://cybercrime.gov.in',
        verified: '2026-01-01',
      },
    ],
    timeline: mockGetTimeline(id),
    evidenceSummary: mockGetEvidenceSummary(id, options?.language ?? 'en'),
    disclaimer:
      'This is an AI-assisted draft prepared to help organise your details. It is not an officially registered complaint and has not been submitted to any authority.',
    reviewRequired: true,
    stale: false,
  };
}

export function mockReview(id: string, revision: string, changes?: Record<string, string>) {
  const report = structuredClone(mockGetReport(id));
  if (report.revision !== revision) throw new Error('Reopen the current report.');
  for (const row of report.sections.flatMap(section => section.rows)) {
    if (changes && row.field && row.field in changes) {
      const value = redactReportValue(changes[row.field].trim());
      row.value = value || 'Unknown';
      row.provenance = value ? 'user' : 'system';
      if (row.field === 'category') report.categoryLabel = value || 'Incident report';
    }
  }
  report.revision = crypto.randomUUID();
  report.confirmed = changes === undefined;
  report.statusLabel = report.confirmed ? 'Confirmed' : 'Draft';
  reports.set(id, report);
  return report;
}

export function mockDeleteReport(id: string) {
  mockStore.getIncident(id);
  reports.delete(id);
}

export function mockGetTimeline(id: string): IncidentTimeline {
  const incident = mockStore.getIncident(id);
  const occurredDate = incident.occurredAt.value ?? null;
  const events: TimelineEvent[] = [];
  const undatedEvents: TimelineEvent[] = [];

  if (incident.description.value) {
    const ev: TimelineEvent = {
      eventId: `evt_${incident.id}_1`,
      incidentId: incident.id,
      eventType: incident.financialLoss.value ? 'transaction_detected' : 'other_user_reported_event',
      title: incident.category.value?.label ?? 'Incident reported',
      description: redactReportValue(incident.description.value),
      occurredDate,
      occurredTime: null,
      timezone: null,
      earliestAt: null,
      latestAt: null,
      originalExpression: incident.timeApprox.value ?? occurredDate,
      timeDescription: incident.timeApprox.value ?? occurredDate ?? 'Unknown time',
      precision: occurredDate ? 'exact_date' : incident.timeApprox.value ? 'approximate_date' : 'unknown',
      relationships: [],
      amount: incident.financialLoss.value
        ? { amount: incident.financialLoss.value.amount.toFixed(2), currency: 'INR' }
        : null,
      platform: incident.platform.value ?? null,
      sourceType: 'consolidated_fact',
      sourceId: null,
      evidenceId: incident.evidence[0]?.id ?? null,
      evidenceReferences: incident.evidence.map((e, i) => e.referenceCode ?? `EVID-${String(i + 1).padStart(3, '0')}`),
      confirmationStatus: 'user_reported',
      uncertain: !occurredDate,
      conflictReason: null,
      reviewRequired: !occurredDate,
    };
    if (occurredDate) {
      events.push(ev);
    } else {
      undatedEvents.push(ev);
    }
  }

  return {
    schemaVersion: '1',
    incidentId: incident.id,
    sourceRevision: incident.version,
    generatedAt: new Date().toISOString(),
    events,
    undatedEvents,
    uncertainOrderEvents: [],
    conflicts: [],
    missingTemporalInfo: occurredDate ? [] : ['Exact date of incident'],
    extractionMethod: 'deterministic',
    metadataTimestamps: {
      incidentCreatedAt: incident.createdAt,
      incidentUpdatedAt: incident.updatedAt,
      evidenceUploadedAt: [],
      reportGeneratedAt: new Date().toISOString(),
    },
  };
}

export function mockGetEvidenceSummary(
  id: string,
  lang?: SupportedLanguage,
): EvidenceSummaryResponse {
  const incident = mockStore.getIncident(id);
  const inventory: EvidenceItemSummary[] = incident.evidence.map((item, idx) => {
    const refCode = item.referenceCode ?? `EVID-${String(idx + 1).padStart(3, '0')}`;
    const confirmedFields = (item.fields ?? [])
      .filter((f) => f.confirmed && f.value != null)
      .map((f) => ({
        key: f.key,
        value: f.value as string,
        page: f.page,
        method: (f.method === 'ocr' || f.method === 'text' || f.method === 'pdf-text'
          ? f.method
          : 'ocr') as 'ocr' | 'text' | 'pdf-text',
        origin: 'confirmed_evidence' as const,
      }));
    const pendingCount = (item.fields ?? []).filter((f) => !f.confirmed).length;
    const confirmationStatus =
      confirmedFields.length > 0 && pendingCount === 0
        ? 'confirmed'
        : confirmedFields.length > 0
          ? 'partial'
          : pendingCount > 0
            ? 'unconfirmed'
            : 'none';

    return {
      evidenceId: item.id,
      referenceCode: refCode,
      incidentId: incident.id,
      schemaVersion: '1',
      category: 'other_supporting_document',
      categoryConfidence: null,
      displayName: item.fileName,
      mimeType: item.mimeType,
      sizeBytes: item.sizeBytes,
      uploadedAt: item.uploadedAt,
      methods: ['ocr'],
      lifecycleState:
        confirmationStatus === 'confirmed'
          ? 'confirmed'
          : confirmationStatus === 'partial'
            ? 'partially_confirmed'
            : 'awaiting_confirmation',
      confirmedFields,
      pendingCount,
      confirmationStatus,
      revision: item.revision ?? 0,
      integrity: {
        algorithm: 'SHA-256',
        sha256: null,
        sizeBytes: item.sizeBytes,
        note: 'SHA-256 records byte identity at upload; it does not prove authenticity.',
      },
      factLinks: [],
      timelineLinks: [],
      duplicateOf: null,
      potentialDuplicates: [],
      conflicts: [],
      limitations: ['User-provided file; OCR text requires reporter confirmation.'],
      reviewRequired: pendingCount > 0,
      description: `${refCode}: ${item.fileName} (${item.mimeType}).`,
      descriptionMethod: 'deterministic',
    };
  });

  const confirmedCount = inventory.filter((i) => i.confirmationStatus === 'confirmed').length;
  const unresolvedCount = inventory.filter((i) => i.pendingCount > 0).length;

  return {
    schemaVersion: '1',
    incidentId: incident.id,
    sourceRevision: incident.version,
    generatedAt: new Date().toISOString(),
    language: lang ?? 'en',
    generationMethod: 'deterministic',
    inventory,
    conflicts: [],
    completeness: {
      providedCount: inventory.length,
      confirmedCount,
      unresolvedCount,
      potentiallyUseful: [],
      missingNote:
        inventory.length === 0
          ? 'No evidence has been uploaded yet.'
          : `${inventory.length} evidence item(s) attached.`,
    },
    limitationsStatement:
      'Evidence items are user-provided. Extracted fields may contain OCR errors and are not independently authenticated or legally admissible.',
  };
}

function buildValidation(draft: ReportDraft, stale: boolean): ReportValidationResult {
  const conflictsRemaining =
    draft.financialInformation.hasAmountConflict ||
    draft.missingAndConflicts.conflicts.length > 0;
  const errors: string[] = [];
  if (stale) errors.push('Report draft is stale and must be regenerated.');
  return {
    valid: errors.length === 0,
    errors,
    warnings: draft.missingAndConflicts.essentialMissing.map(
      (f) => `Missing essential detail: ${f}`,
    ),
    inconsistencies: [],
    conflictsRemaining,
    approvalEligible: errors.length === 0,
  };
}

export function mockCreateOrGetReview(
  id: string,
  options?: ReportReviewCreateRequest,
): ReportReviewResponse {
  const incident = mockStore.getIncident(id);
  const existing = reviews.get(id);
  if (existing && !options?.forceNew && existing.sourceIncidentRevision === incident.version) {
    return existing;
  }
  const draft = mockGenerateDraft(id, { language: options?.language ?? 'en' });
  const now = new Date().toISOString();
  const year = new Date().getFullYear();
  const review: ReportReviewResponse = {
    reportId: draft.metadata.draftId,
    reportReference: `ARAN-RPT-${year}-${draft.metadata.draftId.replace(/-/g, '').slice(0, 6).toUpperCase()}`,
    incidentId: id,
    schemaVersion: '1',
    reportRevision: 1,
    sourceIncidentRevision: incident.version,
    evidenceRevisions: Object.fromEntries(incident.evidence.map((e) => [e.id, e.revision ?? 0])),
    language: draft.metadata.language,
    lifecycleState: 'review_required',
    stale: false,
    exportEligible: false,
    stalenessReasons: [],
    manualEdits: [],
    validation: buildValidation(draft, false),
    content: draft,
    approvedSnapshot: null,
    editableFields: [
      'title',
      'executiveSummary',
      'detailedNarrative',
      'uncertaintyNotes',
      'language',
      'description',
      'occurredAt',
      'timeApprox',
      'platform',
      'financialLoss',
      'actionsTaken',
    ],
    protectedFields: ['owner_id', 'session_id', 'incident_id', 'approved', 'sha256'],
    updatedAt: now,
    approvedAt: null,
  };
  reviews.set(id, review);
  return review;
}

export function mockGetReview(id: string, reportId: string): ReportReviewResponse {
  const incident = mockStore.getIncident(id);
  const existing = reviews.get(id);
  if (!existing || existing.reportId !== reportId) {
    throw new ApiError('Report review not found.', { code: 'not_found', status: 404 });
  }
  const stale = existing.sourceIncidentRevision !== incident.version;
  const validation = buildValidation(existing.content, stale);
  return {
    ...existing,
    stale,
    stalenessReasons: stale ? ['Incident details changed since draft generation.'] : [],
    lifecycleState: stale ? 'stale' : existing.lifecycleState,
    validation,
  };
}

export function mockValidateReview(id: string, reportId: string): ReportValidationResult {
  return mockGetReview(id, reportId).validation;
}

export function mockUpdateReview(
  id: string,
  reportId: string,
  body: ReportReviewUpdateRequest,
): ReportReviewResponse {
  const incident = mockStore.getIncident(id);
  const current = mockGetReview(id, reportId);
  if (
    body.expectedReportRevision !== current.reportRevision ||
    body.expectedIncidentRevision !== incident.version
  ) {
    throw new ApiError('Report or incident revision is out of date. Reload and try again.', {
      code: 'revision_conflict',
      status: 409,
    });
  }

  const nextContent = structuredClone(current.content);
  const manualEdits = new Set(current.manualEdits);

  if (body.narrative) {
    const n = body.narrative;
    for (const val of [n.title, n.executiveSummary, n.detailedNarrative, n.uncertaintyNotes]) {
      if (val && /<\s*script|javascript\s*:/i.test(val)) {
        throw new ApiError('Unsafe HTML or script content is not allowed.', {
          code: 'validation_error',
          status: 422,
        });
      }
    }
    if (n.title != null) {
      nextContent.title = n.title;
      manualEdits.add('title');
    }
    if (n.executiveSummary != null) {
      nextContent.executiveSummary = n.executiveSummary;
      manualEdits.add('executiveSummary');
    }
    if (n.detailedNarrative != null) {
      nextContent.detailedNarrative = n.detailedNarrative;
      manualEdits.add('detailedNarrative');
    }
    if (n.uncertaintyNotes != null) {
      nextContent.missingAndConflicts.uncertaintyNotes = n.uncertaintyNotes
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);
      manualEdits.add('uncertaintyNotes');
    }
    if (n.language != null) {
      nextContent.metadata.language = n.language;
      manualEdits.add('language');
    }
  }

  let nextIncidentVersion = incident.version;
  if (body.facts) {
    const f = body.facts;
    const now = new Date().toISOString();
    const patch: Partial<import('@/types/incident').Incident> = {};
    if (f.description !== undefined && f.description !== null) {
      patch.description = { value: f.description, provenance: 'user', updatedAt: now };
      nextContent.structuredDetails.description = f.description;
    }
    if (f.occurredAt !== undefined) {
      patch.occurredAt = {
        value: f.occurredAt,
        provenance: f.occurredAt ? 'user' : 'system',
        updatedAt: now,
      };
      nextContent.structuredDetails.occurredAt = f.occurredAt;
    }
    if (f.platform !== undefined) {
      patch.platform = {
        value: f.platform,
        provenance: f.platform ? 'user' : 'system',
        updatedAt: now,
      };
      nextContent.structuredDetails.platform = f.platform;
    }
    if (f.financialLoss !== undefined) {
      patch.financialLoss = {
        value: f.financialLoss,
        provenance: f.financialLoss ? 'user' : 'system',
        updatedAt: now,
      };
      nextContent.financialInformation.reportedLoss = f.financialLoss
        ? { amount: f.financialLoss.amount.toFixed(2), currency: 'INR' }
        : null;
    }
    if (f.actionsTaken !== undefined && f.actionsTaken !== null) {
      patch.actionsTaken = { value: f.actionsTaken, provenance: 'user', updatedAt: now };
      nextContent.actionsTaken = f.actionsTaken;
    }
    const patched = mockStore.patchIncident(id, patch);
    nextIncidentVersion = patched.version;
  }

  const validation = buildValidation(nextContent, false);
  const updated: ReportReviewResponse = {
    ...current,
    reportRevision: current.reportRevision + 1,
    sourceIncidentRevision: nextIncidentVersion,
    language: nextContent.metadata.language,
    lifecycleState: validation.valid ? 'review_required' : 'validation_failed',
    stale: false,
    stalenessReasons: [],
    manualEdits: Array.from(manualEdits),
    validation,
    content: nextContent,
    approvedSnapshot: null,
    approvedAt: null,
    updatedAt: new Date().toISOString(),
  };
  reviews.set(id, updated);
  return updated;
}

export function mockRegenerateReview(
  id: string,
  reportId: string,
  body: ReportRegenerateRequest,
): ReportReviewResponse {
  const incident = mockStore.getIncident(id);
  const current = mockGetReview(id, reportId);
  if (body.expectedReportRevision !== current.reportRevision) {
    throw new ApiError('Report revision mismatch.', { code: 'revision_conflict', status: 409 });
  }
  if (current.manualEdits.length > 0 && !body.overwriteManualEdits) {
    throw new ApiError('Manual edits exist. Confirm overwrite to regenerate edited sections.', {
      code: 'manual_edits_conflict',
      status: 409,
    });
  }
  const freshDraft = mockGenerateDraft(id, { language: body.language ?? current.language });
  const updated: ReportReviewResponse = {
    ...current,
    reportRevision: current.reportRevision + 1,
    sourceIncidentRevision: incident.version,
    language: freshDraft.metadata.language,
    lifecycleState: 'review_required',
    stale: false,
    stalenessReasons: [],
    manualEdits: [],
    validation: buildValidation(freshDraft, false),
    content: freshDraft,
    approvedSnapshot: null,
    approvedAt: null,
    updatedAt: new Date().toISOString(),
  };
  reviews.set(id, updated);
  return updated;
}

export function mockApproveReview(
  id: string,
  reportId: string,
  body: ReportApproveRequest,
): ReportReviewResponse {
  const incident = mockStore.getIncident(id);
  const current = mockGetReview(id, reportId);
  if (!body.acknowledgeReview) {
    throw new ApiError('You must confirm the review statement before approving.', {
      code: 'validation_error',
      status: 422,
    });
  }
  if (
    body.expectedReportRevision !== current.reportRevision ||
    body.expectedIncidentRevision !== incident.version ||
    current.stale
  ) {
    throw new ApiError('Report is stale or out of date. Regenerate before approving.', {
      code: 'revision_conflict',
      status: 409,
    });
  }
  if (current.validation.conflictsRemaining && !body.acknowledgeConflicts) {
    throw new ApiError('Unresolved conflicts must be acknowledged before approving.', {
      code: 'validation_error',
      status: 422,
    });
  }
  const approvedAt = new Date().toISOString();
  const approved: ReportReviewResponse = {
    ...current,
    lifecycleState: 'approved',
    exportEligible: true,
    approvedAt,
    updatedAt: approvedAt,
    approvedSnapshot: {
      approvedReportId: crypto.randomUUID(),
      incidentId: id,
      reportRevision: current.reportRevision,
      sourceIncidentRevision: incident.version,
      evidenceRevisions: current.evidenceRevisions,
      language: current.language,
      content: structuredClone(current.content),
      approvedAt,
      status: 'approved',
      contentFingerprint: 'a'.repeat(64),
      fingerprintNote:
        'Local SHA-256 integrity fingerprint of canonical JSON; not a legal or digital signature.',
      validation: current.validation,
    },
  };
  reviews.set(id, approved);
  return approved;
}

export function mockDownloadReportPdf(
  id: string,
  reportId: string,
): { blob: Blob; filename: string } {
  const current = mockGetReview(id, reportId);
  if (current.lifecycleState !== 'approved' || current.stale) {
    throw new ApiError(
      'This report must be approved and up to date before downloading as PDF.',
      { code: 'pdf_not_eligible', status: 409 },
    );
  }
  const datePart = (current.approvedAt ?? new Date().toISOString()).slice(0, 10).replace(/-/g, '');
  const shortId = current.reportId.replace(/-/g, '').slice(0, 4).toUpperCase() || '0000';
  const filename = `ARAN_AI_Incident_Report_${datePart}_${shortId}.pdf`;
  const blob = new Blob(['%PDF-1.4\n%ARAN AI Mock PDF\n%%EOF\n'], { type: 'application/pdf' });
  return { blob, filename };
}

export function mockListReviews(id: string): ReportListResponse {
  const current = reviews.get(id);
  if (!current) return { items: [], total: 0 };
  const ref =
    current.reportReference ??
    `ARAN-RPT-${new Date().getFullYear()}-${current.reportId.replace(/-/g, '').slice(0, 6).toUpperCase()}`;
  return {
    items: [
      {
        reportId: current.reportId,
        reportReference: ref,
        reportRevision: current.reportRevision,
        sourceIncidentRevision: current.sourceIncidentRevision,
        category: current.content.classification.categoryLabel ?? current.content.classification.suggestedLabel,
        language: current.language,
        lifecycleState: current.lifecycleState,
        stale: current.stale,
        exportEligible: current.lifecycleState === 'approved' && !current.stale,
        createdAt: current.createdAt ?? current.updatedAt,
        updatedAt: current.updatedAt,
        approvedAt: current.approvedAt ?? null,
      },
    ],
    total: 1,
  };
}

export function mockDeleteReview(id: string, reportId: string): void {
  const current = reviews.get(id);
  if (!current || current.reportId !== reportId) {
    throw new ApiError('Report not found.', { code: 'not_found', status: 404 });
  }
  reviews.delete(id);
}
