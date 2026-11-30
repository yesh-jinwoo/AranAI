import { env } from '@/lib/env';

export interface AllowedEvidenceType {
  mime: string;
  extension: string;
  label: string;
}

export const ALLOWED_EVIDENCE_TYPES: AllowedEvidenceType[] = [
  { mime: 'image/png', extension: 'png', label: 'PNG image' },
  { mime: 'image/jpeg', extension: 'jpg', label: 'JPEG image' },
  { mime: 'image/webp', extension: 'webp', label: 'WebP image' },
  { mime: 'application/pdf', extension: 'pdf', label: 'PDF document' },
];

export const ACCEPT_ATTRIBUTE = ALLOWED_EVIDENCE_TYPES.map((type) => type.mime).join(',');

const ALLOWED_MIME = new Set(ALLOWED_EVIDENCE_TYPES.map((type) => type.mime));

export interface FileValidationResult {
  valid: File[];
  errors: string[];
}

/**
 * Client-side guard rails. These improve the experience; the server must
 * re-validate MIME type, magic bytes, size and malware status.
 */
export function validateEvidenceFiles(files: File[], existingCount: number): FileValidationResult {
  const errors: string[] = [];
  const valid: File[] = [];
  let slots = Math.max(0, env.maxUploadFiles - existingCount);

  for (const file of files) {
    if (!ALLOWED_MIME.has(file.type)) {
      errors.push(`${file.name}: only PNG, JPEG, WebP or PDF files are accepted.`);
      continue;
    }
    if (file.size === 0) {
      errors.push(`${file.name}: the file is empty.`);
      continue;
    }
    if (file.size > env.maxUploadMb * 1024 * 1024) {
      errors.push(`${file.name}: larger than ${env.maxUploadMb} MB.`);
      continue;
    }
    if (slots <= 0) {
      errors.push(`You can attach up to ${env.maxUploadFiles} files per report.`);
      continue;
    }
    valid.push(file);
    slots -= 1;
  }

  return { valid, errors };
}

export const UPLOAD_HINT = `PNG, JPG, WebP or PDF · up to ${env.maxUploadMb} MB each · ${env.maxUploadFiles} files max`;
