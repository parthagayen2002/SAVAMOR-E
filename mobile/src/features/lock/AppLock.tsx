/**
 * App lock: when on, the app asks for your fingerprint / face / phone PIN when it opens and when
 * you come back after 30 seconds away. The screens stay mounted underneath, so nothing is lost.
 * The login token is already in the phone's secure store; this protects an unlocked phone that
 * someone else is holding.
 */
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { AppState, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/auth/AuthProvider';
import { BrandHeader } from '@/components/brand';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui/primitives';
import { APP_NAME } from '@/constants/brand';
import * as storage from '@/lib/storage';

import { confirmIdentity, lockSupported } from './auth';
import { failureMessage, shouldLockOnReturn } from './rules';

// Shared state: the on/off setting (this phone only) and whether this session is unlocked.
let enabled = false;
let loaded = false;
let unlocked = false;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
storage
  .getItem('appLock')
  .then((v) => {
    enabled = lockSupported && v === 'on';
  })
  .catch(() => undefined)
  .finally(() => {
    loaded = true;
    emit();
  });

function subscribe(l: () => void) {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useAppLockSetting(): [boolean, (on: boolean) => void, boolean] {
  const on = useSyncExternalStore(subscribe, () => enabled);
  const isLoaded = useSyncExternalStore(subscribe, () => loaded);
  const set = (next: boolean) => {
    enabled = next;
    if (next) unlocked = true; // they just proved it's them
    storage.setItem('appLock', next ? 'on' : 'off').catch(() => undefined);
    emit();
  };
  return [on, set, isLoaded];
}

function setUnlocked(value: boolean) {
  unlocked = value;
  emit();
}

/** Wraps the signed-in app. Locked on open (if on) and after 30 s in the background. */
export function AppLockGate({ children }: { children: React.ReactNode }) {
  const [on, , isLoaded] = useAppLockSetting();
  const isUnlocked = useSyncExternalStore(subscribe, () => unlocked);
  const backgroundedAt = useRef<number | null>(null);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'background') backgroundedAt.current = Date.now();
      if (state === 'active') {
        if (shouldLockOnReturn(enabled, backgroundedAt.current, Date.now())) setUnlocked(false);
        backgroundedAt.current = null;
      }
    });
    return () => sub.remove();
  }, []);

  // Until the setting is read, cover the app (no flash of private numbers); then lock if on.
  const cover = !isLoaded || (on && !isUnlocked);
  return (
    <View style={{ flex: 1 }}>
      {children}
      {cover && (
        <View style={StyleSheet.absoluteFill}>
          {isLoaded ? <LockScreen onUnlock={() => setUnlocked(true)} /> : <View className="flex-1 bg-bg" />}
        </View>
      )}
    </View>
  );
}

function LockScreen({ onUnlock }: { onUnlock: () => void }) {
  const { signOut } = useAuth();
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const unlock = useCallback(async () => {
    setBusy(true);
    setMessage(null);
    try {
      const r = await confirmIdentity(`Unlock ${APP_NAME}`);
      if (r.ok) onUnlock();
      else setMessage(failureMessage(r.failure));
    } finally {
      setBusy(false);
    }
  }, [onUnlock]);

  useEffect(() => {
    const t = setTimeout(unlock, 250); // ask straight away; the button is there if they cancel
    return () => clearTimeout(t);
  }, [unlock]);

  return (
    <SafeAreaView className="flex-1 items-center justify-center bg-bg px-6" accessibilityViewIsModal>
      <BrandHeader logoSize={88} wordmarkSize={40} />
      <Text className="mt-8 text-center text-lg font-bold text-ink">🔒 {APP_NAME} is locked</Text>
      <Text className="mt-1 text-center text-[15px] text-muted">Use your fingerprint, face or phone PIN.</Text>
      {message && (
        <Text accessibilityRole="alert" className="mt-3 text-center text-[15px] text-danger">
          {message}
        </Text>
      )}
      <View className="mt-6 w-full gap-2">
        <Button title="Unlock" loading={busy} onPress={unlock} />
        <Button title="Sign out instead" variant="ghost" onPress={signOut} />
      </View>
    </SafeAreaView>
  );
}
