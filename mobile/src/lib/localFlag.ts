/** A small on/off preference kept on this phone, shared by every component that reads it. */
import { useSyncExternalStore } from 'react';

import * as storage from '@/lib/storage';

export function makeLocalFlag(key: storage.StorageKey) {
  let value = false;
  const listeners = new Set<() => void>();
  const emit = () => listeners.forEach((l) => l());
  storage
    .getItem(key)
    .then((v) => {
      value = v === 'on';
      emit();
    })
    .catch(() => undefined);

  return {
    get: () => value,
    set: (next: boolean) => {
      value = next;
      storage.setItem(key, next ? 'on' : 'off').catch(() => undefined);
      emit();
    },
    subscribe: (l: () => void) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
  };
}

/** "Friendlier wording (AI)": ask the server to reword insights and the morning summary. */
export const aiWording = makeLocalFlag('aiWording');

/**
 * A real hook name (use + Capital). A method called `.use()` would be mistaken by the React
 * Compiler for React's own `use()` API, which may run conditionally, and break hook order.
 */
export function useAiWording(): [boolean, (next: boolean) => void] {
  return [useSyncExternalStore(aiWording.subscribe, aiWording.get), aiWording.set];
}
