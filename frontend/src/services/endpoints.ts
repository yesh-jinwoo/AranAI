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
    messages: (id: string) => `/incidents/${id}/messages`,
    confirmCategory: (id: string) => `/incidents/${id}/classification/confirm`,
    evidence: (id: string) => `/incidents/${id}/evidence`,
    evidenceItem: (id: string, evidenceId: string) => `/incidents/${id}/evidence/${evidenceId}`,
    report: (id: string) => `/incidents/${id}/report`,
    reportPdf: (id: string) => `/incidents/${id}/report.pdf`,
  },
  meta: {
    categories: '/meta/categories',
    guidance: '/meta/guidance',
  },
} as const;
