import { useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import {
  ApiError,
  clearTokens,
  loadBaseUrl,
  refreshSession,
  saveTokens,
  setSessionExpiredHandler,
} from '@/api/client';
import { api } from '@/api/endpoints';
import type { User } from '@/api/types';
import * as storage from '@/lib/storage';
import { runBeforeSignOut } from './signOutHooks';

type Status = 'loading' | 'signedOut' | 'signedIn';
/** Why a recovery key is waiting to be shown: a first key, or one that replaced an older key. */
type KeyReason = 'new' | 'replaced';

type AuthContextValue = {
  status: Status;
  user: User | null;
  /** True right after registration, until onboarding has been shown once. */
  isNewUser: boolean;
  markOnboarded: () => void;
  /** A recovery key waiting to be shown once. Kept only in memory, never stored. */
  recoveryKey: string | null;
  recoveryKeyReason: KeyReason | null;
  showRecoveryKey: (key: string) => void;
  clearRecoveryKey: () => void;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, name?: string) => Promise<void>;
  /** Forgot password: signs in with a new password and leaves a new key waiting. */
  recover: (email: string, key: string, newPassword: string) => Promise<void>;
  /** The server signs out other devices; this one keeps the new tokens. */
  changePassword: (current: string, next: string) => Promise<void>;
  /** On success the session ends here without calling the server again: the account is gone. */
  deleteAccount: (password: string) => Promise<void>;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<Status>('loading');
  const [user, setUser] = useState<User | null>(null);
  const [isNewUser, setIsNewUser] = useState(false);
  const [pendingKey, setPendingKey] = useState<{ key: string; reason: KeyReason } | null>(null);

  const resetToSignedOut = useCallback(() => {
    setUser(null);
    setPendingKey(null);
    setStatus('signedOut');
    queryClient.clear();
  }, [queryClient]);

  // Restore the session on launch: refresh token from secure storage → new access token.
  useEffect(() => {
    setSessionExpiredHandler(resetToSignedOut);
    (async () => {
      await loadBaseUrl();
      try {
        if (await refreshSession()) {
          setUser(await api.me.get());
          setStatus('signedIn');
          return;
        }
      } catch (err) {
        // Offline at launch with a stored session: let the user in; screens show retry states.
        if (err instanceof ApiError && err.status === 0 && (await storage.getItem('refreshToken'))) {
          setStatus('signedIn');
          return;
        }
      }
      setStatus('signedOut');
    })();
    return () => setSessionExpiredHandler(null);
  }, [resetToSignedOut]);

  const signIn = useCallback(async (email: string, password: string) => {
    const res = await api.auth.login(email.trim(), password);
    await saveTokens(res);
    setUser(res.user);
    setStatus('signedIn');
  }, []);

  const signUp = useCallback(async (email: string, password: string, name?: string) => {
    const res = await api.auth.register(email.trim(), password, name?.trim());
    await saveTokens(res);
    setUser(res.user);
    setPendingKey({ key: res.recovery_key, reason: 'new' });
    setIsNewUser(true);
    setStatus('signedIn');
  }, []);

  const recover = useCallback(async (email: string, key: string, newPassword: string) => {
    const res = await api.auth.recover(email.trim(), key, newPassword);
    await saveTokens(res);
    setUser(res.user);
    setPendingKey({ key: res.recovery_key, reason: 'replaced' });
    setIsNewUser(false);
    setStatus('signedIn');
  }, []);

  const changePassword = useCallback(async (current: string, next: string) => {
    await saveTokens(await api.me.changePassword(current, next));
  }, []);

  const deleteAccount = useCallback(
    async (password: string) => {
      await api.me.delete(password);
      // No logout call and no sign-out hooks: the server already deleted the account, its
      // sessions and this phone's push registration.
      await clearTokens();
      resetToSignedOut();
    },
    [resetToSignedOut],
  );

  const signOut = useCallback(async () => {
    await runBeforeSignOut(); // e.g. unregister this phone from push while still signed in
    const refresh = await storage.getItem('refreshToken');
    if (refresh) api.auth.logout(refresh).catch(() => undefined); // best effort
    await clearTokens();
    resetToSignedOut();
  }, [resetToSignedOut]);

  const value = useMemo(
    () => ({
      status,
      user,
      isNewUser,
      markOnboarded: () => setIsNewUser(false),
      recoveryKey: pendingKey?.key ?? null,
      recoveryKeyReason: pendingKey?.reason ?? null,
      showRecoveryKey: (key: string) => setPendingKey({ key, reason: 'replaced' }),
      clearRecoveryKey: () => setPendingKey(null),
      signIn,
      signUp,
      recover,
      changePassword,
      deleteAccount,
      signOut,
    }),
    [status, user, isNewUser, pendingKey, signIn, signUp, recover, changePassword, deleteAccount, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
