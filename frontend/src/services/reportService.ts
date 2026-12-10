import { env } from '@/lib/env';
import { apiClient } from './apiClient';
import { endpoints } from './endpoints';
import {
  mockApproveReview,
  mockCreateOrGetReview,
  mockDeleteReport,
  mockGenerateDraft,
  mockGenerateReport,
  mockGetEvidenceSummary,
  mockGetReport,
  mockGetReview,
  mockGetTimeline,
  mockRegenerateReview,
  mockReview,
  mockUpdateReview,
  mockValidateReview,
} from './mocks/mockReport';
import type {
  EvidenceSummaryResponse,
  IncidentReport,
  IncidentTimeline,
  ReportApproveRequest,
  ReportDraft,
  ReportDraftRequest,
  ReportRegenerateRequest,
  ReportReviewCreateRequest,
  ReportReviewResponse,
  ReportReviewUpdateRequest,
  ReportValidationResult,
  SupportedLanguage,
} from '@/types/report';

export const reportService = {
  async generateDraft(incidentId: string, options?: ReportDraftRequest): Promise<ReportDraft> {
    if (env.isMock) return mockGenerateDraft(incidentId, options);
    const body: ReportDraftRequest = {};
    if (options?.language !== undefined) body.language = options.language;
    if (options?.expectedRevision !== undefined) body.expectedRevision = options.expectedRevision;
    if (options?.idempotencyKey !== undefined) body.idempotencyKey = options.idempotencyKey;
    return apiClient.post<ReportDraft>(endpoints.incidents.reportsDraft(incidentId), body, {
      timeoutMs: 130000,
    });
  },

  async getTimeline(incidentId: string, tz?: string): Promise<IncidentTimeline> {
    if (env.isMock) return mockGetTimeline(incidentId);
    const query = tz ? `?tz=${encodeURIComponent(tz)}` : '';
    return apiClient.get<IncidentTimeline>(`${endpoints.incidents.timeline(incidentId)}${query}`);
  },

  async getEvidenceSummary(
    incidentId: string,
    lang?: SupportedLanguage,
  ): Promise<EvidenceSummaryResponse> {
    if (env.isMock) return mockGetEvidenceSummary(incidentId, lang);
    const query = lang ? `?lang=${encodeURIComponent(lang)}` : '';
    return apiClient.get<EvidenceSummaryResponse>(
      `${endpoints.incidents.evidenceSummary(incidentId)}${query}`,
    );
  },

  async createOrGetReview(
    incidentId: string,
    options?: ReportReviewCreateRequest,
  ): Promise<ReportReviewResponse> {
    if (env.isMock) return mockCreateOrGetReview(incidentId, options);
    return apiClient.post<ReportReviewResponse>(
      endpoints.incidents.reportsReview(incidentId),
      options ?? {},
      { timeoutMs: 130000 },
    );
  },

  async getReview(incidentId: string, reportId: string): Promise<ReportReviewResponse> {
    if (env.isMock) return mockGetReview(incidentId, reportId);
    return apiClient.get<ReportReviewResponse>(
      endpoints.incidents.reportReviewItem(incidentId, reportId),
    );
  },

  async updateReview(
    incidentId: string,
    reportId: string,
    body: ReportReviewUpdateRequest,
  ): Promise<ReportReviewResponse> {
    if (env.isMock) return mockUpdateReview(incidentId, reportId, body);
    return apiClient.patch<ReportReviewResponse>(
      endpoints.incidents.reportReviewItem(incidentId, reportId),
      body,
    );
  },

  async validateReview(incidentId: string, reportId: string): Promise<ReportValidationResult> {
    if (env.isMock) return mockValidateReview(incidentId, reportId);
    return apiClient.post<ReportValidationResult>(
      endpoints.incidents.reportReviewValidate(incidentId, reportId),
      {},
    );
  },

  async regenerateReview(
    incidentId: string,
    reportId: string,
    body: ReportRegenerateRequest,
  ): Promise<ReportReviewResponse> {
    if (env.isMock) return mockRegenerateReview(incidentId, reportId, body);
    return apiClient.post<ReportReviewResponse>(
      endpoints.incidents.reportReviewRegenerate(incidentId, reportId),
      body,
      { timeoutMs: 130000 },
    );
  },

  async approveReview(
    incidentId: string,
    reportId: string,
    body: ReportApproveRequest,
  ): Promise<ReportReviewResponse> {
    if (env.isMock) return mockApproveReview(incidentId, reportId, body);
    return apiClient.post<ReportReviewResponse>(
      endpoints.incidents.reportReviewApprove(incidentId, reportId),
      body,
    );
  },
  async save(report: IncidentReport, changes: Record<string, string>) {
    if (env.isMock) return mockReview(report.incidentId, report.revision, changes);
    return apiClient.patch<IncidentReport>(endpoints.incidents.report(report.incidentId), {
      revision: report.revision, changes,
    });
  },

  async confirm(report: IncidentReport) {
    if (env.isMock) return mockReview(report.incidentId, report.revision);
    return apiClient.post<IncidentReport>(endpoints.incidents.report(report.incidentId) + '/confirm', {
      revision: report.revision, confirmed: true,
    });
  },

  async remove(id: string) {
    if (env.isMock) return mockDeleteReport(id);
    return apiClient.delete<void>(endpoints.incidents.report(id));
  },

  async get(incidentId: string): Promise<IncidentReport> {
    if (env.isMock) return mockGetReport(incidentId);
    return apiClient.get<IncidentReport>(endpoints.incidents.report(incidentId));
  },

  async generate(incidentId: string): Promise<IncidentReport> {
    if (env.isMock) return mockGenerateReport(incidentId);
    return apiClient.post<IncidentReport>(endpoints.incidents.report(incidentId), {
      acknowledgeDisclaimer: true,
    });
  },
};
