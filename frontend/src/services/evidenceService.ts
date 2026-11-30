import { env } from '@/lib/env';
import { apiClient } from './apiClient';
import { endpoints } from './endpoints';
import { mockRemoveEvidence, mockUploadEvidence } from './mocks/mockEvidence';
import type { EvidenceItem, UploadEvidenceResult } from '@/types/evidence';

export const evidenceService = {
  async upload(incidentId: string, file: File): Promise<EvidenceItem> {
    if (env.isMock) return mockUploadEvidence(incidentId, file);

    const formData = new FormData();
    formData.append('file', file);
    const result = await apiClient.upload<UploadEvidenceResult>(
      endpoints.incidents.evidence(incidentId),
      formData,
    );
    return result.evidence;
  },

  async remove(incidentId: string, evidenceId: string): Promise<void> {
    if (env.isMock) return mockRemoveEvidence(incidentId, evidenceId);
    await apiClient.delete<void>(endpoints.incidents.evidenceItem(incidentId, evidenceId));
  },
};
