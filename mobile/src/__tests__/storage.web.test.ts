import { getItem, removeItem, setItem } from '@/lib/storage';

// The browser build: the same functions the app calls, on the web backend.
jest.mock('react-native', () => ({ Platform: { OS: 'web' } }));
jest.mock('expo-secure-store', () => ({})); // phone-only; the web build never touches it

const local = new Map<string, string>();
const fakeLocalStorage = {
  getItem: (k: string) => local.get(k) ?? null,
  setItem: (k: string, v: string) => void local.set(k, v),
  removeItem: (k: string) => void local.delete(k),
};

function useLocalStorage(value: unknown) {
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, get: () => value });
}

function blockLocalStorage() {
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    get: () => {
      throw new Error('SecurityError: site data is blocked');
    },
  });
}

beforeEach(() => {
  local.clear();
  useLocalStorage(fakeLocalStorage);
});

it('keeps the sign-in in localStorage, so the home-screen app stays signed in after it closes', async () => {
  await setItem('refreshToken', 'R1');
  expect(local.get('sa.refresh_token')).toBe('R1');
  expect(await getItem('refreshToken')).toBe('R1');
  await removeItem('refreshToken');
  expect(local.has('sa.refresh_token')).toBe(false);
  expect(await getItem('refreshToken')).toBeNull();
});

it('keeps preferences in localStorage so they survive a reload', async () => {
  await setItem('theme', 'light');
  expect(local.get('sa.theme')).toBe('light');
  expect(await getItem('theme')).toBe('light');
  await removeItem('theme');
  expect(local.has('sa.theme')).toBe(false);
});

it('still signs in for this visit when the browser blocks site data', async () => {
  blockLocalStorage();
  await setItem('refreshToken', 'R2');
  expect(await getItem('refreshToken')).toBe('R2');
  await removeItem('refreshToken');
  expect(await getItem('refreshToken')).toBeNull();
});
