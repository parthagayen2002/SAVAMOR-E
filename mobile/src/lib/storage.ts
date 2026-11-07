/**
 * Small persistent key/value store.
 *
 * - Phone (Android/iOS): expo-secure-store (Android Keystore-encrypted). Tokens MUST live here,
 *   never in AsyncStorage. Preferences use it too so the app needs no second storage library.
 * - Web (Expo web, for laptop demos): there is no secure store. The refresh token is kept in
 *   memory only, never in localStorage where any script on the page could read it, so reloading
 *   the page signs you out. Harmless preferences (theme, server address) go to localStorage.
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

/** Keys that must never touch browser storage. */
const SECRET_KEYS: ReadonlySet<StorageKey> = new Set(['refreshToken']);

type Backend = {
  get(name: string, secret: boolean): Promise<string | null>;
  set(name: string, value: string, secret: boolean): Promise<void>;
  remove(name: string, secret: boolean): Promise<void>;
};

const nativeBackend: Backend = {
  get: (name) => SecureStore.getItemAsync(name),
  set: (name, value) => SecureStore.setItemAsync(name, value),
  remove: (name) => SecureStore.deleteItemAsync(name),
};

const memory = new Map<string, string>();

function browserStorage(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null; // blocked (private mode, disabled site data)
  }
}

export const webBackend: Backend = {
  async get(name, secret) {
    if (secret) return memory.get(name) ?? null;
    return browserStorage()?.getItem(name) ?? null;
  },
  async set(name, value, secret) {
    if (secret) {
      memory.set(name, value);
      return;
    }
    browserStorage()?.setItem(name, value);
  },
  async remove(name, secret) {
    memory.delete(name);
    if (!secret) browserStorage()?.removeItem(name);
  },
};

const backend = Platform.OS === 'web' ? webBackend : nativeBackend;

export async function getItem(key: StorageKey): Promise<string | null> {
  try {
    return await backend.get(KEYS[key], SECRET_KEYS.has(key));
  } catch {
    return null; // e.g. Keystore reset after OS restore: behave as "not stored"
  }
}

export async function setItem(key: StorageKey, value: string): Promise<void> {
  await backend.set(KEYS[key], value, SECRET_KEYS.has(key));
}

export async function removeItem(key: StorageKey): Promise<void> {
  try {
    await backend.remove(KEYS[key], SECRET_KEYS.has(key));
  } catch {
    // already gone
  }
}
