/** Sign-in rules the app checks before asking the server. */

/** bcrypt on the server only uses the first 72 bytes, so the API rejects longer passwords. */
export function newPasswordError(password: string): string | null {
  if (password.length === 0) return null;
  if (password.length < 8) return 'At least 8 characters';
  if (new TextEncoder().encode(password).length > 72) return 'Too long (max 72 bytes)';
  return null;
}

/** Where Home sends the user when it comes into view. A waiting recovery key comes first, so the
 *  key is always seen before onboarding. */
export function homeRedirect(s: { recoveryKey: string | null; isNewUser: boolean }): '/recovery-key' | '/onboarding' | null {
  if (s.recoveryKey) return '/recovery-key';
  if (s.isNewUser) return '/onboarding';
  return null;
}
