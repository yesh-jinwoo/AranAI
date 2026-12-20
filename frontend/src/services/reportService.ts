import { env } from '@/lib/env';
import { ApiError } from '@/lib/errors';
import { apiClient, getAccessToken } from './apiClient';
import { endpoints } from './endpoints';
import type { ApiErrorBody } from '@/types/api';
import {
  mockApproveReview,
  mockCreateOrGetReview,
  mockDeleteReport,
  mockDeleteReview,
  mockDownloadReportPdf,
  mockGenerateDraft,
  mockGenerateReport,
  mockGetEvidenceSummary,
  mockGetReport,
  mockGetReview,
  mockGetTimeline,
  mockListReviews,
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
  ReportChoices,
  ReportDraft,
  ReportDraftRequest,
  ReportListResponse,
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

  async listReviews(incidentId: string): Promise<ReportListResponse> {
    if (env.isMock) return mockListReviews(incidentId);
    return apiClient.get<ReportListResponse>(endpoints.incidents.reportsList(incidentId));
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

  async downloadReportPdf(
    incidentId: string,
    reportId: string,
  ): Promise<{ filename: string; sizeBytes: number }> {
    let blob: Blob;
    let filename = 'ARAN_AI_Incident_Report.pdf';

    if (env.isMock) {
      const mocked = mockDownloadReportPdf(incidentId, reportId);
      blob = mocked.blob;
      filename = mocked.filename;
    } else {
      const headers: Record<string, string> = { Accept: 'application/pdf' };
      const token = getAccessToken();
      if (token) headers.Authorization = `Bearer ${token}`;

      const response = await fetch(
        `${env.apiBaseUrl}${endpoints.incidents.reportReviewPdf(incidentId, reportId)}`,
        {
          method: 'GET',
          credentials: 'include',
          headers,
        },
      );

      if (!response.ok) {
        let parsed: ApiErrorBody | null = null;
        try {
          parsed = (await response.json()) as ApiErrorBody;
        } catch {
          parsed = null;
        }
        throw new ApiError(
          parsed?.error?.message ?? (response.statusText || 'Could not download PDF.'),
          {
            code: parsed?.error?.code ?? `http_${response.status}`,
            status: response.status,
            details: parsed?.error?.details,
          },
        );
      }

      const disposition = response.headers.get('Content-Disposition') ?? '';
      const match = /filename="?([^";]+)"?/i.exec(disposition);
      if (match?.[1]) {
        const clean = match[1].replace(/[/\\]/g, '').trim();
        if (clean) filename = clean;
      }
      blob = await response.blob();
    }

    const url = URL.createObjectURL(blob);
    try {
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      anchor.rel = 'noopener';
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
    } finally {
      URL.revokeObjectURL(url);
    }

    return { filename, sizeBytes: blob.size };
  },
  async save(report: IncidentReport, changes: Record<string, string>) {
    if (env.isMock) return mockReview(report.incidentId, report.revision, changes);
    return apiClient.patch<IncidentReport>(endpoints.incidents.report(report.incidentId), {
      revision: report.revision, changes,
    });
  },

  async refresh(report: IncidentReport, choices: ReportChoices) {
    if (!report.refresh || env.isMock) throw new Error('Current incident required');
    return apiClient.patch<IncidentReport>(endpoints.incidents.report(report.incidentId), {
      revision: report.revision, sourceVersion: report.refresh.sourceVersion, choices,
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
  async deleteReview(incidentId: string, reportId: string): Promise<void> {
    if (env.isMock) return mockDeleteReview(incidentId, reportId);
    await apiClient.delete<void>(endpoints.incidents.reportReviewDelete(incidentId, reportId));
  },
};
