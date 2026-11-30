import { env } from '@/lib/env';
import { apiClient } from './apiClient';
import { endpoints } from './endpoints';
import { mockGenerateReport, mockGetReport } from './mocks/mockReport';
import type { IncidentReport } from '@/types/report';

export const reportService = {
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
