/** Fingerprint / face / phone PIN check (expo-local-authentication; works in Expo Go on Android). */
import * as LocalAuthentication from 'expo-local-authentication';

import { canUseLock, failureOf, type UnlockFailure } from './rules';

export const lockSupported = true;

export async function lockAvailable(): Promise<boolean> {
  const [hardware, level] = await Promise.all([
    LocalAuthentication.hasHardwareAsync(),
    LocalAuthentication.getEnrolledLevelAsync(),
  ]);
  return canUseLock(hardware, level);
}

/** Asks the phone to confirm it's you. Falls back to the phone's PIN/pattern if needed. */
export async function confirmIdentity(reason: string): Promise<{ ok: true } | { ok: false; failure: UnlockFailure }> {
  const result = await LocalAuthentication.authenticateAsync({
    promptMessage: reason,
    cancelLabel: 'Cancel',
    disableDeviceFallback: false,
  });
  return result.success ? { ok: true } : { ok: false, failure: failureOf(result.error) };
}
