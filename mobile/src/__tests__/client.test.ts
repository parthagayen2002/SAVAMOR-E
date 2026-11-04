/**
 * The API client's auth behaviour: one refresh for many concurrent 401s (the server signs out
 * every session if a rotated refresh token is reused), retry once, sign out when refresh fails.
 */
import {
  __resetClientForTests,
  ApiError,
  http,
  refreshSession,
  saveTokens,
  setSessionExpiredHandler,
} from '@/api/client';
import * as storage from '@/lib/storage';

jest.mock('@/lib/storage', () => {
  const store = new Map<string, string>();
  return {
    getItem: jest.fn(async (k: string) => store.get(k) ?? null),
    setItem: jest.fn(async (k: string, v: string) => void store.set(k, v)),
    removeItem: jest.fn(async (k: string) => void store.delete(k)),
    __store: store,
  };
});

const store = (storage as unknown as { __store: Map<string, string> }).__store;

function json(status: number, body: unknown) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
    text: async () => JSON.stringify(body),
  } as unknown as Response;
}

/** Awaits a promise that must reject and returns the error it rejected with. */
async function rejection(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error('expected the request to fail');
}

const fetchMock = jest.fn();
globalThis.fetch = fetchMock as unknown as typeof fetch;

beforeEach(() => {
  __resetClientForTests();
  fetchMock.mockReset();
  store.clear();
});

it('wraps the server error envelope in ApiError with a friendly message', async () => {
  await saveTokens({ access_token: 'A', refresh_token: 'R' });
  fetchMock.mockResolvedValueOnce(
    json(422, {
      error: {
        code: 'validation_error',
        message: 'Request is invalid',
        fields: [{ loc: ['body', 'amount_paise'], message: 'Input should be greater than 0', type: 'x' }],
      },
    }),
  );
  const err = await rejection(http.post('/expenses', {}));
  expect(err).toBeInstanceOf(ApiError);
  expect(err.code).toBe('validation_error');
  expect(err.friendly).toBe('amount paise: Input should be greater than 0');
});

it('turns network failures into a readable error', async () => {
  await saveTokens({ access_token: 'A', refresh_token: 'R' });
  fetchMock.mockRejectedValueOnce(new TypeError('Network request failed'));
  const err = await rejection(http.get('/dashboard'));
  expect(err.code).toBe('network');
  expect(err.status).toBe(0);
});

it('refreshes once for many concurrent 401s and retries each request', async () => {
  await saveTokens({ access_token: 'old', refresh_token: 'R1' });
  let refreshCalls = 0;
  fetchMock.mockImplementation(async (url: string, init: RequestInit) => {
    const auth = (init.headers as Record<string, string>).Authorization;
    if (url.endsWith('/auth/refresh')) {
      refreshCalls += 1;
      await new Promise((r) => setTimeout(r, 10));
      return json(200, { access_token: 'new', refresh_token: 'R2' });
    }
    if (auth === 'Bearer old') return json(401, { error: { code: 'token_invalid', message: 'expired' } });
    return json(200, { ok: url });
  });

  const results = await Promise.all([http.get('/a'), http.get('/b'), http.get('/c')]);
  expect(refreshCalls).toBe(1);
  expect(results).toHaveLength(3);
  expect(store.get('refreshToken')).toBe('R2');
});

it('signs out when the refresh token is rejected', async () => {
  await saveTokens({ access_token: 'old', refresh_token: 'stale' });
  const expired = jest.fn();
  setSessionExpiredHandler(expired);
  fetchMock.mockImplementation(async (url: string) =>
    url.endsWith('/auth/refresh')
      ? json(401, { error: { code: 'refresh_reused', message: 'reused' } })
      : json(401, { error: { code: 'token_invalid', message: 'expired' } }),
  );
  const err = await rejection(http.get('/dashboard'));
  expect(err.code).toBe('token_invalid');
  expect(expired).toHaveBeenCalledTimes(1);
  expect(store.has('refreshToken')).toBe(false);
});

it('does not retry non-auth 401s such as wrong password', async () => {
  await saveTokens({ access_token: 'A', refresh_token: 'R' });
  fetchMock.mockResolvedValueOnce(json(401, { error: { code: 'invalid_credentials', message: 'nope' } }));
  const err = await rejection(http.post('/me/delete', { password: 'x' }));
  expect(err.code).toBe('invalid_credentials');
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('reports no session when nothing is stored', async () => {
  expect(await refreshSession()).toBe(false);
  expect(fetchMock).not.toHaveBeenCalled();
});

it('encodes repeated query params', async () => {
  await saveTokens({ access_token: 'A', refresh_token: 'R' });
  fetchMock.mockResolvedValueOnce(json(200, {}));
  await http.get('/expenses', { category_id: ['x', 'y'], q: 'chai & snacks', kind: undefined });
  expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/expenses\?category_id=x&category_id=y&q=chai%20%26%20snacks$/);
});
