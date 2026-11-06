/** App lock timing (pure; tested in lock.test.ts). */

/** Coming back within this long doesn't ask again (switching apps to copy an OTP, say). */
export const GRACE_MS = 30_000;

/** Lock when the app returns from the background after the grace period. */
export function shouldLockOnReturn(enabled: boolean, backgroundedAt: number | null, now: number, graceMs = GRACE_MS): boolean {
  if (!enabled || backgroundedAt === null) return false;
  return now - backgroundedAt >= graceMs;
}

/** Turning the lock on needs a phone that can check it's you: biometrics or at least a PIN. */
export function canUseLock(hasHardware: boolean, securityLevel: number): boolean {
  return hasHardware && securityLevel > 0;
}

export type UnlockFailure = 'cancelled' | 'not_set_up' | 'locked_out' | 'failed';

/** expo-local-authentication error code → what to tell the user. */
export function failureOf(error: string | undefined): UnlockFailure {
  switch (error) {
    case 'user_cancel':
    case 'system_cancel':
    case 'app_cancel':
      return 'cancelled';
    case 'not_enrolled':
    case 'not_available':
    case 'passcode_not_set':
      return 'not_set_up';
    case 'lockout':
      return 'locked_out';
    default:
      return 'failed';
  }
}

export function failureMessage(f: UnlockFailure): string {
  return {
    cancelled: 'Unlock cancelled.',
    not_set_up: 'Set up a fingerprint, face or screen lock on your phone first.',
    locked_out: 'Too many tries. Unlock your phone with its PIN, then try again.',
    failed: "That didn't match. Try again.",
  }[f];
}
