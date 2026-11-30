export interface FieldErrorDetail {
  field: string;
  message: string;
}

/**
 * Normalised error type for every service call. UI code should never display
 * raw server messages for 5xx responses — use `toUserMessage`.
 */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: FieldErrorDetail[];

  constructor(
    message: string,
    options: { code?: string; status?: number; details?: FieldErrorDetail[] } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.code = options.code ?? 'unknown_error';
    this.status = options.status ?? 0;
    this.details = options.details ?? [];
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function toUserMessage(error: unknown): string {
  if (!isApiError(error)) {
    return 'Something went wrong. Please try again.';
  }

  if (error.code === 'network_error') {
    return "We couldn't reach the server. Check your connection and try again.";
  }

  if (error.code === 'timeout') {
    return 'The request took too long. Please try again.';
  }

  switch (error.status) {
    case 401:
      return 'Your session has expired. Please sign in again.';
    case 403:
      return "You don't have access to this item.";
    case 404:
      return 'We could not find that item. It may have been removed.';
    case 409:
      return 'This item changed since you opened it. Reload and try again.';
    case 413:
      return 'That file is too large. Please choose a smaller file.';
    case 415:
      return 'That file type is not supported.';
    case 422:
      return 'Some details need attention. Please review the highlighted fields.';
    case 429:
      return 'Too many attempts. Please wait a moment and try again.';
    default:
      if (error.status >= 500) {
        return 'The service is temporarily unavailable. Please try again shortly.';
      }
      return error.message || 'Something went wrong. Please try again.';
  }
}

export function fieldErrorsToMap(details: FieldErrorDetail[]): Record<string, string> {
  const map: Record<string, string> = {};
  for (const detail of details) {
    if (!map[detail.field]) map[detail.field] = detail.message;
  }
  return map;
}
