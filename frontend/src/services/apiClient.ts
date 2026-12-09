import { env } from '@/lib/env';
import { ApiError } from '@/lib/errors';
import type { ApiErrorBody } from '@/types/api';

/**
 * Single HTTP entry point for the FastAPI backend.
 *
 * - Access token lives in memory only (never localStorage).
 * - Refresh token is expected as an HttpOnly cookie set by the backend.
 * - One silent refresh-and-retry on 401.
 * - All failures are normalised to ApiError so UI code can map them safely.
 */

let accessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  skipAuth?: boolean;
  retryOn401?: boolean;
  timeoutMs?: number;
  signal?: AbortSignal;
}

async function parseError(response: Response): Promise<ApiError> {
  let body: ApiErrorBody | null = null;
  try {
    body = (await response.json()) as ApiErrorBody;
  } catch {
    body = null;
  }
  return new ApiError(body?.error?.message ?? response.statusText ?? 'Request failed', {
    code: body?.error?.code ?? `http_${response.status}`,
    status: response.status,
    details: body?.error?.details,
  });
}

async function refreshAccessToken(): Promise<boolean> {
  try {
    const response = await fetch(`${env.apiBaseUrl}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return false;
    const data = (await response.json()) as { accessToken?: string };
    if (!data.accessToken) return false;
    accessToken = data.accessToken;
    return true;
  } catch {
    return false;
  }
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, skipAuth = false, retryOn401 = true, timeoutMs = 15000, signal } = options;

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  if (signal) {
    signal.addEventListener('abort', () => controller.abort(), { once: true });
  }

  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (!isFormData && body !== undefined) headers['Content-Type'] = 'application/json';
  if (!skipAuth && accessToken) headers.Authorization = `Bearer ${accessToken}`;

  try {
    const response = await fetch(`${env.apiBaseUrl}${path}`, {
      method,
      headers,
      body: isFormData ? (body as FormData) : body !== undefined ? JSON.stringify(body) : undefined,
      credentials: 'include',
      signal: controller.signal,
    });

    if (response.status === 401 && !skipAuth && retryOn401) {
      const refreshed = await refreshAccessToken();
      if (refreshed) {
        return request<T>(path, { ...options, retryOn401: false });
      }
    }

    if (!response.ok) throw await parseError(response);
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError('The request timed out.', { code: 'timeout', status: 0 });
    }
    throw new ApiError('Network request failed.', { code: 'network_error', status: 0 });
  } finally {
    window.clearTimeout(timeout);
  }
}

async function requestBlob(path: string, timeoutMs = 60000): Promise<Blob> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${env.apiBaseUrl}${path}`, {
      credentials: 'include',
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : undefined,
      signal: controller.signal,
    });
    if (!response.ok) throw await parseError(response);
    return await response.blob();
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError('The file could not be downloaded.', { code: 'download_failed', status: 0 });
  } finally {
    window.clearTimeout(timeout);
  }
}

/** XHR provides real byte progress for local multipart uploads. */
function uploadWithProgress<T>(path: string, form: FormData, progress: (percent: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', env.apiBaseUrl + path);
    xhr.withCredentials = true;
    xhr.timeout = 30000;
    xhr.responseType = 'json';
    xhr.upload.onprogress = event => {
      if (event.lengthComputable) progress(Math.round(100 * event.loaded / event.total));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve(xhr.response as T);
      else reject(new ApiError(xhr.response?.error?.message ?? 'Upload failed.', {status:xhr.status,code:'upload_failed'}));
    };
    xhr.onerror = xhr.ontimeout = () => reject(new ApiError('Upload failed or timed out.', {status:0,code:'upload_failed'}));
    xhr.send(form);
  });
}

export const apiClient = {
  uploadWithProgress,
  get: <T>(path: string, options?: RequestOptions) => request<T>(path, { ...options, method: 'GET' }),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'POST', body }),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'PATCH', body }),
  delete: <T>(path: string, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'DELETE' }),
  upload: <T>(path: string, formData: FormData, options?: RequestOptions) =>
    request<T>(path, { ...options, method: 'POST', body: formData, timeoutMs: 30000 }),
  download: requestBlob,
};
