/** The browser build has no fingerprint check: App lock is phone-only. */
import type { UnlockFailure } from './rules';

export const lockSupported = false;

export async function lockAvailable(): Promise<boolean> {
  return false;
}

export async function confirmIdentity(_reason: string): Promise<{ ok: true } | { ok: false; failure: UnlockFailure }> {
  return { ok: false, failure: 'not_set_up' };
}
