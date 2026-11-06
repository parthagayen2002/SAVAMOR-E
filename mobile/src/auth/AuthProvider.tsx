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

type AuthContextValue = {
  status: Status;
  user: User | null;
  /** True right after registration, until onboarding has been shown once. */
  isNewUser: boolean;
  markOnboarded: () => void;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, name?: string) => Promise<void>;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<Status>('loading');
  const [user, setUser] = useState<User | null>(null);
  const [isNewUser, setIsNewUser] = useState(false);

  const resetToSignedOut = useCallback(() => {
    setUser(null);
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
    setIsNewUser(true);
    setStatus('signedIn');
  }, []);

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
      signIn,
      signUp,
      signOut,
    }),
    [status, user, isNewUser, signIn, signUp, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
