/**
 * Reminder settings (saved on this phone) and the sync that keeps the phone's schedule in step
 * with the latest bills and wishlist.
 */
import { useEffect, useRef, useSyncExternalStore } from 'react';

import { useReminderBills, useWishlistQuery } from '@/api/queries';
import { addDays, toISODate } from '@/lib/dates';
import * as storage from '@/lib/storage';

import { BILL_DAYS_AHEAD, DEFAULT_REMINDER_SETTINGS, parseSettings, planReminders, planSignature, type ReminderSettings } from './plan';
import { applySchedule, clearSchedule } from './scheduler';

// A tiny shared store, so Settings and the sync hook see the same values.
let current: ReminderSettings = DEFAULT_REMINDER_SETTINGS;
let loaded = false;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());

storage
  .getItem('reminders')
  .then((raw) => {
    current = parseSettings(raw);
  })
  .catch(() => undefined)
  .finally(() => {
    loaded = true;
    emit();
  });

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useReminderSettings(): [ReminderSettings, (patch: Partial<ReminderSettings>) => void, boolean] {
  const settings = useSyncExternalStore(subscribe, () => current);
  const isLoaded = useSyncExternalStore(subscribe, () => loaded);
  const update = (patch: Partial<ReminderSettings>) => {
    current = { ...current, ...patch };
    storage.setItem('reminders', JSON.stringify(current)).catch(() => undefined);
    emit();
  };
  return [settings, update, isLoaded];
}

/** Mounted once while signed in. Signing out unmounts it, which clears the schedule. */
export function useReminderSync() {
  const [settings, , isLoaded] = useReminderSettings();
  const through = addDays(toISODate(new Date()), BILL_DAYS_AHEAD);
  const bills = useReminderBills(through, settings.bills);
  const wishlist = useWishlistQuery(settings.wishlist);
  const lastSignature = useRef<string | null>(null);

  const ready =
    isLoaded && (!settings.bills || bills.data !== undefined) && (!settings.wishlist || wishlist.data !== undefined);

  useEffect(() => {
    if (!ready) return;
    const plan = planReminders({
      bills: settings.bills ? (bills.data?.items ?? []) : [],
      wishlist: settings.wishlist ? (wishlist.data?.items ?? []) : [],
      settings,
      now: new Date(),
    });
    const signature = planSignature(plan);
    if (signature === lastSignature.current) return;
    lastSignature.current = signature;
    applySchedule(plan).catch(() => {
      lastSignature.current = null; // try again on the next change
    });
  }, [ready, settings, bills.data, wishlist.data]);

  useEffect(() => () => void clearSchedule().catch(() => undefined), []);
}
