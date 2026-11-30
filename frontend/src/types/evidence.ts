export type EvidenceScanStatus = 'pending' | 'clean' | 'rejected';

export interface EvidenceItem {
  id: string;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  uploadedAt: string;
  scanStatus: EvidenceScanStatus;
  /** Object URL (demo mode) or a short-lived signed URL issued by the backend. */
  previewUrl?: string;
}

export interface UploadEvidenceResult {
  evidence: EvidenceItem;
}
