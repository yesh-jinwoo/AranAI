export type EvidenceScanStatus = 'pending' | 'clean' | 'rejected';

export interface EvidenceItem {
  id: string;
  referenceCode?: string | null;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  uploadedAt: string;
  scanStatus: EvidenceScanStatus;
  /** Object URL (demo mode) or a short-lived signed URL issued by the backend. */
  previewUrl?: string;
  revision?: number;
  readable?: boolean;
  redacted?: boolean;
  fields?: { key: string; value?: string | null; confirmed: boolean; page: number; method: string; confidence?: number | null }[];
}

export interface UploadEvidenceResult {
  evidence: EvidenceItem;
}
