import { env } from '@/lib/env';
import { apiClient } from './apiClient';
import { endpoints } from './endpoints';
import { mockRemoveEvidence, mockUploadEvidence } from './mocks/mockEvidence';
import type { EvidenceItem, UploadEvidenceResult } from '@/types/evidence';

export const evidenceService = {
  async upload(incidentId: string, file: File, progress?: (percent: number) => void): Promise<EvidenceItem> {
    if (env.isMock) return mockUploadEvidence(incidentId, file);

    const formData = new FormData();
    formData.append('file', file);
    const result = progress ? await apiClient.uploadWithProgress<UploadEvidenceResult>(
      endpoints.incidents.evidence(incidentId), formData, progress,
    ) : await apiClient.upload<UploadEvidenceResult>(
      endpoints.incidents.evidence(incidentId),
      formData,
    );
    return result.evidence;
  },

  async review(incidentId: string, evidenceId: string, decision: {index: number; value: string | null; revision: number}) {
    return apiClient.patch<EvidenceItem>(endpoints.incidents.evidenceItem(incidentId, evidenceId), decision);
  },

  async remove(incidentId: string, evidenceId: string): Promise<void> {
    if (env.isMock) return mockRemoveEvidence(incidentId, evidenceId);
    await apiClient.delete<void>(endpoints.incidents.evidenceItem(incidentId, evidenceId));
  },
};
