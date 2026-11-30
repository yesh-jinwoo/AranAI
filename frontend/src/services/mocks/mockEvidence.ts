import { nowIso } from '@/lib/incident';
import { ApiError } from '@/lib/errors';
import type { EvidenceItem } from '@/types/evidence';
import { mockStore, uid } from './mockStore';

const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

export async function mockUploadEvidence(incidentId: string, file: File): Promise<EvidenceItem> {
  await wait(750);

  if (file.size === 0) {
    throw new ApiError('The file is empty.', { code: 'empty_file', status: 422 });
  }

  const canPreview = file.type.startsWith('image/') || file.type === 'application/pdf';

  const item: EvidenceItem = {
    id: uid('ev'),
    fileName: file.name,
    mimeType: file.type || 'application/octet-stream',
    sizeBytes: file.size,
    uploadedAt: nowIso(),
    // The demo cannot run a malware scan. This is explicitly a synthetic result.
    scanStatus: 'clean',
    previewUrl: canPreview ? URL.createObjectURL(file) : undefined,
  };

  mockStore.addEvidence(incidentId, item);
  return item;
}

export async function mockRemoveEvidence(incidentId: string, evidenceId: string): Promise<void> {
  await wait(250);
  const incident = mockStore.getIncident(incidentId);
  const item = incident.evidence.find((entry) => entry.id === evidenceId);
  if (item?.previewUrl?.startsWith('blob:')) {
    URL.revokeObjectURL(item.previewUrl);
  }
  mockStore.removeEvidence(incidentId, evidenceId);
}
