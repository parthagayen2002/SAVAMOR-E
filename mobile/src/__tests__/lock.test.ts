import { GRACE_MS, canUseLock, failureMessage, failureOf, shouldLockOnReturn } from '@/features/lock/rules';

test('locks on return only when on and away for the grace period', () => {
  const left = 1_000_000;
  expect(shouldLockOnReturn(true, left, left + GRACE_MS)).toBe(true);
  expect(shouldLockOnReturn(true, left, left + GRACE_MS - 1)).toBe(false);
  expect(shouldLockOnReturn(false, left, left + 10 * GRACE_MS)).toBe(false);
  expect(shouldLockOnReturn(true, null, left)).toBe(false); // never went to the background
});

test('the lock needs hardware and at least a PIN', () => {
  expect(canUseLock(true, 3)).toBe(true); // strong biometrics
  expect(canUseLock(true, 1)).toBe(true); // PIN / pattern only
  expect(canUseLock(true, 0)).toBe(false);
  expect(canUseLock(false, 3)).toBe(false);
});

test('error codes become plain messages', () => {
  expect(['user_cancel', 'system_cancel', 'app_cancel'].map(failureOf)).toEqual(['cancelled', 'cancelled', 'cancelled']);
  expect(['not_enrolled', 'passcode_not_set', 'not_available'].map(failureOf)).toEqual(['not_set_up', 'not_set_up', 'not_set_up']);
  expect(failureOf('lockout')).toBe('locked_out');
  expect(failureOf('authentication_failed')).toBe('failed');
  expect(failureOf(undefined)).toBe('failed');
  expect(failureMessage('locked_out')).toContain('PIN');
});
