/**
 * Proposed REST paths. The FastAPI service does not implement these yet —
 * they are the contract the frontend is being built against.
 */
export const endpoints = {
  auth: {
    login: '/auth/login',
    register: '/auth/register',
    refresh: '/auth/refresh',
    logout: '/auth/logout',
    me: '/auth/me',
    forgotPassword: '/auth/forgot-password',
    resetPassword: '/auth/reset-password',
  },
  users: {
    me: '/users/me',
  },
  incidents: {
    list: '/incidents',
    create: '/incidents',
    detail: (id: string) => `/incidents/${id}`,
    consolidated: (id: string) => `/incidents/${id}/consolidated`,
    messages: (id: string) => `/incidents/${id}/messages`,
    confirmCategory: (id: string) => `/incidents/${id}/classification/confirm`,
    evidence: (id: string) => `/incidents/${id}/evidence`,
    evidenceItem: (id: string, evidenceId: string) => `/incidents/${id}/evidence/${evidenceId}`,
    report: (id: string) => `/incidents/${id}/report`,
    reportsDraft: (id: string) => `/incidents/${id}/reports/draft`,
    reportsList: (id: string) => `/incidents/${id}/reports`,
    reportsReview: (id: string) => `/incidents/${id}/reports/review`,
    reportReviewItem: (id: string, reportId: string) => `/incidents/${id}/reports/${reportId}`,
    reportReviewDelete: (id: string, reportId: string) => `/incidents/${id}/reports/${reportId}`,
    reportReviewValidate: (id: string, reportId: string) =>
      `/incidents/${id}/reports/${reportId}/validate`,
    reportReviewRegenerate: (id: string, reportId: string) =>
      `/incidents/${id}/reports/${reportId}/regenerate`,
    reportReviewApprove: (id: string, reportId: string) =>
      `/incidents/${id}/reports/${reportId}/approve`,
    reportReviewPdf: (id: string, reportId: string) =>
      `/incidents/${id}/reports/${reportId}/pdf`,
    timeline: (id: string) => `/incidents/${id}/timeline`,
    evidenceSummary: (id: string) => `/incidents/${id}/evidence-summary`,
    reportPdf: (id: string) => `/incidents/${id}/report.pdf`,
  },
  meta: {
    categories: '/meta/categories',
    guidance: '/meta/guidance',
  },
} as const;
