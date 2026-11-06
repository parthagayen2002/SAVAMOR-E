import { webBackend } from '@/lib/storage';

const local = new Map<string, string>();

beforeAll(() => {
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => local.get(k) ?? null,
      setItem: (k: string, v: string) => void local.set(k, v),
      removeItem: (k: string) => void local.delete(k),
    },
  });
});

beforeEach(() => local.clear());

it('never writes secrets (the refresh token) to browser storage', async () => {
  await webBackend.set('sa.refresh_token', 'R1', true);
  expect(local.size).toBe(0);
  expect(await webBackend.get('sa.refresh_token', true)).toBe('R1');
  await webBackend.remove('sa.refresh_token', true);
  expect(await webBackend.get('sa.refresh_token', true)).toBeNull();
});

it('keeps preferences in localStorage so they survive a reload', async () => {
  await webBackend.set('sa.theme', 'light', false);
  expect(local.get('sa.theme')).toBe('light');
  expect(await webBackend.get('sa.theme', false)).toBe('light');
  await webBackend.remove('sa.theme', false);
  expect(local.has('sa.theme')).toBe(false);
});
