/**
 * The one place that talks to the backend.
 *
 * - The access token lives only in memory (never in localStorage), so injected scripts
 *   can't steal it from storage.
 * - The refresh token is an httpOnly cookie that JavaScript can't read at all.
 * - When a request gets 401, we refresh ONCE (even if many requests fail at the same time)
 *   and retry. If refreshing fails, the session is over.
 */

import type { TokenResponse } from "./api-types";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly retryAfterSeconds: number | null;

  constructor(status: number, message: string, retryAfterSeconds: number | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

let accessToken: string | null = null;
let refreshing: Promise<string | null> | null = null;
let onSessionExpired: () => void = () => {};

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function setSessionExpiredHandler(handler: () => void): void {
  onSessionExpired = handler;
}

/** Turn an error body into a readable message (FastAPI sends {"detail": ...}). */
export function errorFromBody(status: number, text: string, retryAfter: string | null): ApiError {
  let message = `Request failed (${status})`;
  try {
    const detail = (JSON.parse(text) as { detail?: unknown }).detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail) && detail.length > 0) {
      message = (detail[0] as { msg?: string }).msg ?? message;
    }
  } catch {
    // not JSON: keep the generic message
  }
  const seconds = retryAfter === null ? NaN : Number(retryAfter);
  return new ApiError(status, message, Number.isFinite(seconds) ? seconds : null);
}

async function toApiError(response: Response): Promise<ApiError> {
  return errorFromBody(response.status, await response.text(), response.headers.get("Retry-After"));
}

/** Get a new access token using the refresh cookie. Concurrent callers share one request. */
export function refreshAccessToken(): Promise<string | null> {
  refreshing ??= (async () => {
    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "same-origin",
      });
      if (!response.ok) {
        accessToken = null;
        return null;
      }
      const tokens = (await response.json()) as TokenResponse;
      accessToken = tokens.access_token;
      return accessToken;
    } catch {
      accessToken = null;
      return null;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  json?: unknown;
  body?: BodyInit;
  /** Public endpoints (login, signup) don't send a token or retry on 401. */
  anonymous?: boolean;
}

function buildRequest(options: RequestOptions): RequestInit {
  const { json, anonymous, headers, ...rest } = options;
  const finalHeaders = new Headers(headers);
  if (json !== undefined) finalHeaders.set("Content-Type", "application/json");
  if (!anonymous && accessToken) finalHeaders.set("Authorization", `Bearer ${accessToken}`);
  return {
    ...rest,
    headers: finalHeaders,
    credentials: "same-origin",
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  };
}

/** The raw Response (for streaming). Handles the token and one refresh-and-retry. */
export async function apiFetch(path: string, options: RequestOptions = {}): Promise<Response> {
  let response = await fetch(`${API_BASE}${path}`, buildRequest(options));
  if (response.status === 401 && !options.anonymous) {
    const token = await refreshAccessToken();
    if (!token) {
      onSessionExpired();
      throw new ApiError(401, "Your session has expired. Please sign in again.");
    }
    response = await fetch(`${API_BASE}${path}`, buildRequest(options));
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

/** JSON in, JSON out. Returns undefined for "204 No Content". */
export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await apiFetch(path, options);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

interface UploadResult {
  status: number;
  text: string;
  retryAfter: string | null;
}

function sendUpload(
  path: string,
  form: FormData,
  token: string | null,
  onProgress: (fraction: number) => void,
): Promise<UploadResult> {
  // XMLHttpRequest (not fetch) because it reports upload progress
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `${API_BASE}${path}`);
    if (token) request.setRequestHeader("Authorization", `Bearer ${token}`);
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    request.onload = () =>
      resolve({
        status: request.status,
        text: request.responseText,
        retryAfter: request.getResponseHeader("Retry-After"),
      });
    request.onerror = () => reject(new ApiError(0, "Upload failed. Check your connection."));
    request.send(form);
  });
}

/** Upload a file with progress, using the same token and refresh rules as api(). */
export async function apiUpload<T>(
  path: string,
  form: FormData,
  onProgress: (fraction: number) => void,
): Promise<T> {
  let result = await sendUpload(path, form, accessToken, onProgress);
  if (result.status === 401) {
    const token = await refreshAccessToken();
    if (!token) {
      onSessionExpired();
      throw new ApiError(401, "Your session has expired. Please sign in again.");
    }
    result = await sendUpload(path, form, token, onProgress);
  }
  if (result.status < 200 || result.status >= 300) {
    throw errorFromBody(result.status, result.text, result.retryAfter);
  }
  return JSON.parse(result.text) as T;
}
