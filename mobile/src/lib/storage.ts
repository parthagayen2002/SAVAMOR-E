/**
 * Small persistent key/value store.
 *
 * - Phone (Android/iOS): expo-secure-store (Android Keystore-encrypted). Tokens MUST live here,
 *   never in AsyncStorage. Preferences use it too so the app needs no second storage library.
 * - Web (the home-screen app on GitHub Pages, and laptop demos): there is no secure store, so
 *   everything, the refresh token included, goes to localStorage. Without it the home-screen app
 *   would sign you out every time the phone closes it. The cost: a script running on the page
 *   could read the token, so the page loads no outside scripts and its Content-Security-Policy
 *   (public/index.html) allows only its own (decision D31). If the browser blocks site data,
 *   values are kept in memory for this visit only.
 */
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

const KEYS = {
  refreshToken: 'sa.refresh_token',
  theme: 'sa.theme',
  apiUrl: 'sa.api_url',
  reminders: 'sa.reminders',
  appLock: 'sa.app_lock',
  aiWording: 'sa.ai_wording',
} as const;

export type StorageKey = keyof typeof KEYS;

type Backend = {
  get(name: string): Promise<string | null>;
  set(name: string, value: string): Promise<void>;
  remove(name: string): Promise<void>;
};

const nativeBackend: Backend = {
  get: (name) => SecureStore.getItemAsync(name),
  set: (name, value) => SecureStore.setItemAsync(name, value),
  remove: (name) => SecureStore.deleteItemAsync(name),
};

/** Used only when the browser blocks localStorage (some private modes). */
const memory = new Map<string, string>();

function browserStorage(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null; // blocked (private mode, disabled site data)
  }
}

const webBackend: Backend = {
  async get(name) {
    const store = browserStorage();
    return store ? store.getItem(name) : (memory.get(name) ?? null);
  },
  async set(name, value) {
    const store = browserStorage();
    if (store) store.setItem(name, value);
    else memory.set(name, value);
  },
  async remove(name) {
    memory.delete(name);
    browserStorage()?.removeItem(name);
  },
};

const backend = Platform.OS === 'web' ? webBackend : nativeBackend;

export async function getItem(key: StorageKey): Promise<string | null> {
  try {
    return await backend.get(KEYS[key]);
  } catch {
    return null; // e.g. Keystore reset after OS restore: behave as "not stored"
  }
}

export async function setItem(key: StorageKey, value: string): Promise<void> {
  await backend.set(KEYS[key], value);
}

export async function removeItem(key: StorageKey): Promise<void> {
  try {
    await backend.remove(KEYS[key]);
  } catch {
    // already gone
  }
}
