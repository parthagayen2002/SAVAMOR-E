/**
 * Small persistent key/value store on top of expo-secure-store (Android Keystore-encrypted).
 * Tokens MUST live here, never in AsyncStorage. Preferences use it too so the app needs no
 * second storage library.
 */
import * as SecureStore from 'expo-secure-store';

const KEYS = {
  refreshToken: 'sa.refresh_token',
  theme: 'sa.theme',
  apiUrl: 'sa.api_url',
} as const;

export type StorageKey = keyof typeof KEYS;

export async function getItem(key: StorageKey): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(KEYS[key]);
  } catch {
    return null; // e.g. Keystore reset after OS restore: behave as "not stored"
  }
}

export async function setItem(key: StorageKey, value: string): Promise<void> {
  await SecureStore.setItemAsync(KEYS[key], value);
}

export async function removeItem(key: StorageKey): Promise<void> {
  try {
    await SecureStore.deleteItemAsync(KEYS[key]);
  } catch {
    // already gone
  }
}
