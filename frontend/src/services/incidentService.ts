import { env } from '@/lib/env';
import { apiClient } from './apiClient';
import { endpoints } from './endpoints';
import { mockCreateIncident, mockDeleteIncident, mockGetIncident, mockListIncidents, mockUpdateIncident } from './mocks/mockIncidents';
import type { Paginated } from '@/types/api';
import type { Incident, IncidentEdit } from '@/types/incident';

export const incidentService = {
  async list(): Promise<Incident[]> {
    if (env.isMock) return mockListIncidents();
    const response = await apiClient.get<Paginated<Incident>>(endpoints.incidents.list);
    return response.items;
  },

  async get(id: string): Promise<Incident> {
    if (env.isMock) return mockGetIncident(id);
    return apiClient.get<Incident>(endpoints.incidents.detail(id));
  },

  async create(): Promise<Incident> {
    if (env.isMock) return mockCreateIncident();
    return apiClient.post<Incident>(endpoints.incidents.create, { source: 'web' });
  },

  async update(id: string, edit: IncidentEdit, expectedVersion?: number): Promise<Incident> {
    if (env.isMock) return mockUpdateIncident(id, edit);
    return apiClient.patch<Incident>(endpoints.incidents.detail(id), { ...edit, expectedVersion });
  },

  async remove(id: string): Promise<void> {
    if (env.isMock) return mockDeleteIncident(id);
    await apiClient.delete<unknown>(endpoints.incidents.detail(id));
  },
};
