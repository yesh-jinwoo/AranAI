import { buildReport } from '@/lib/report';
import type { IncidentReport } from '@/types/report';
import { mockStore } from './mockStore';

const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

export async function mockGetReport(incidentId: string): Promise<IncidentReport> {
  await wait(300);
  return buildReport(mockStore.getIncident(incidentId));
}

export async function mockGenerateReport(incidentId: string): Promise<IncidentReport> {
  await wait(700);
  const incident = mockStore.patchIncident(incidentId, { status: 'report_generated' });
  return buildReport(incident);
}
