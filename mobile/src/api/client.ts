/**
 * HTTP client for the Savamore API.
 *
 * - Base URL: user override (Settings) → EXPO_PUBLIC_API_URL → http://localhost:8000.
 * - Access token lives in memory only; the refresh token lives in expo-secure-store.
 * - On a 401 "token_invalid" the client refreshes ONCE and retries the request. Refreshes are
 *   single-flight: concurrent 401s share one refresh call. This matters because the server
 *   treats reuse of a rotated refresh token as theft and signs out every session.
 * - Every failure becomes an `ApiError` with the server's stable `code`.
 */
import * as storage from '@/lib/storage';

const DEFAULT_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';
const API_PREFIX = '/api/v1';
/**
 * The free hosted server sleeps when idle and takes up to about a minute to wake, so a slow answer
 * is waited for. An unreachable server or no internet still fails at once (fetch rejects).
 */
const TIMEOUT_MS = 60_000;

export type FieldError = { loc: string[]; message: string; type: string };

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields?: FieldError[],
    public data?: Record<string, unknown>,
  ) {
    super(message);
    this.name = 'ApiError';
  }

  /** A user-facing message; validation errors name the first bad field. */
  get friendly(): string {
    if (this.code === 'validation_error' && this.fields?.length) {
      const f = this.fields[0];
      const field = f.loc[f.loc.length - 1];
      return `${field.replace(/_/g, ' ')}: ${f.message.replace(/^Value error, /, '')}`;
    }
    return this.message;
  }
}

type TokenPair = { access_token: string; refresh_token: string };

let baseUrl = DEFAULT_URL;
let accessToken: string | null = null;
let refreshInFlight: Promise<boolean> | null = null;
let onSessionExpired: (() => void) | null = null;

export function getBaseUrl() {
  return baseUrl;
}

export function getDefaultBaseUrl() {
  return DEFAULT_URL;
}

export async function loadBaseUrl(): Promise<string> {
  baseUrl = (await storage.getItem('apiUrl')) || DEFAULT_URL;
  return baseUrl;
}

export async function setBaseUrl(url: string | null): Promise<void> {
  const cleaned = url?.trim().replace(/\/+$/, '');
  if (cleaned) {
    await storage.setItem('apiUrl', cleaned);
    baseUrl = cleaned;
  } else {
    await storage.removeItem('apiUrl');
    baseUrl = DEFAULT_URL;
  }
}

/** Called by the auth layer when refreshing fails for good (user must sign in again). */
export function setSessionExpiredHandler(handler: (() => void) | null) {
  onSessionExpired = handler;
}

export async function saveTokens(tokens: TokenPair): Promise<void> {
  accessToken = tokens.access_token;
  await storage.setItem('refreshToken', tokens.refresh_token);
}

export async function clearTokens(): Promise<void> {
  accessToken = null;
  await storage.removeItem('refreshToken');
}

export function hasAccessToken() {
  return accessToken !== null;
}

type Query = Record<string, string | number | boolean | null | undefined | (string | number)[]>;

function buildUrl(path: string, query?: Query): string {
  const params: string[] = [];
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === '') continue;
    const values = Array.isArray(value) ? value : [value];
    for (const v of values) params.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(v))}`);
  }
  return `${baseUrl}${API_PREFIX}${path}${params.length ? `?${params.join('&')}` : ''}`;
}

async function send(method: string, url: string, body: unknown, token: string | null) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    return await fetch(url, {
      method,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    const aborted = (err as Error)?.name === 'AbortError';
    throw new ApiError(
      0,
      aborted ? 'timeout' : 'network',
      aborted
        ? 'The server took too long to answer. If it was asleep it should be awake now, so try again.'
        : `Can't reach the server at ${baseUrl}. Check Wi-Fi and the server address.`,
    );
  } finally {
    clearTimeout(timer);
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body = await response.json();
    const e = body?.error;
    if (e?.code) return new ApiError(response.status, e.code, e.message, e.fields, e.data);
  } catch {
    // not JSON
  }
  return new ApiError(response.status, 'http_error', `Request failed (${response.status})`);
}

/** Exchanges the stored refresh token for a new pair. Single-flight. */
export function refreshSession(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const refresh = await storage.getItem('refreshToken');
      if (!refresh) return false;
      const response = await send('POST', buildUrl('/auth/refresh'), { refresh_token: refresh }, null);
      if (response.ok) {
        await saveTokens((await response.json()) as TokenPair);
        return true;
      }
      if (response.status === 401) {
        await clearTokens();
        onSessionExpired?.();
        return false;
      }
      throw await toApiError(response);
    })().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

type RequestOptions = { body?: unknown; query?: Query; auth?: boolean };

export async function request<T>(method: string, path: string, opts: RequestOptions = {}): Promise<T> {
  const { body, query, auth = true } = opts;
  const url = buildUrl(path, query);

  if (auth && !accessToken) await refreshSession();
  let response = await send(method, url, body, auth ? accessToken : null);

  if (auth && response.status === 401) {
    const err = await toApiError(response);
    if (err.code !== 'token_invalid' && err.code !== 'unauthorized') throw err;
    if (!(await refreshSession())) throw err;
    response = await send(method, url, body, accessToken);
  }
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  const type = response.headers.get('content-type') ?? '';
  return (type.includes('application/json') ? response.json() : response.text()) as Promise<T>;
}

export const http = {
  get: <T>(path: string, query?: Query) => request<T>('GET', path, { query }),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, { body }),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, { body }),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, { body }),
  delete: <T = void>(path: string) => request<T>('DELETE', path),
};

/** For tests only. */
export function __resetClientForTests() {
  accessToken = null;
  refreshInFlight = null;
  onSessionExpired = null;
  baseUrl = DEFAULT_URL;
}
