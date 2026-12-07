/**
 * Typed access to build-time environment variables.
 *
 * IMPORTANT: every `VITE_*` value is embedded in the public bundle. Never put
 * secrets, API keys or credentials here.
 */

export type DataSource = 'api' | 'mock';

function readNumber(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

const rawSource = import.meta.env.VITE_DATA_SOURCE;
const dataSource: DataSource = rawSource === 'mock' ? 'mock' : 'api';

export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1').replace(/\/+$/, ''),
  dataSource,
  isMock: dataSource === 'mock',
  maxUploadMb: readNumber(import.meta.env.VITE_MAX_UPLOAD_MB, 5),
  maxUploadFiles: readNumber(import.meta.env.VITE_MAX_UPLOAD_FILES, 10),
} as const;
