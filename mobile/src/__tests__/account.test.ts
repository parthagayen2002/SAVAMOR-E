import { homeRedirect, newPasswordError } from '@/features/account/rules';

test('a new password needs 8 characters and at most 72 bytes', () => {
  expect(newPasswordError('')).toBeNull();
  expect(newPasswordError('1234567')).toBe('At least 8 characters');
  expect(newPasswordError('12345678')).toBeNull();
  expect(newPasswordError('€'.repeat(25))).toBe('Too long (max 72 bytes)'); // 75 bytes
});

test('Home shows a waiting recovery key before onboarding', () => {
  const key = 'K7QF-2MXD-9PLA';
  expect(homeRedirect({ recoveryKey: key, isNewUser: true })).toBe('/recovery-key');
  expect(homeRedirect({ recoveryKey: null, isNewUser: true })).toBe('/onboarding');
  expect(homeRedirect({ recoveryKey: key, isNewUser: false })).toBe('/recovery-key');
  expect(homeRedirect({ recoveryKey: null, isNewUser: false })).toBeNull();
});
