/**
 * Reminder settings (saved on this phone) and the sync that keeps the phone's schedule in step
 * with the latest bills and wishlist.
 */
import { useEffect, useRef, useSyncExternalStore } from 'react';

import { api } from '@/api/endpoints';
import { useMorningSummary, useReminderBills, useWishlistQuery } from '@/api/queries';
import { onBeforeSignOut } from '@/auth/signOutHooks';
import { addDays, toISODate } from '@/lib/dates';
import * as storage from '@/lib/storage';

import {
  BILL_DAYS_AHEAD,
  DEFAULT_REMINDER_SETTINGS,
  morningDay,
  parseSettings,
  planReminders,
  planSignature,
  type ReminderSettings,
} from './plan';
import { pushRegistration } from './push';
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
  const now = new Date();
  const through = addDays(toISODate(now), BILL_DAYS_AHEAD);
  const day = morningDay(now, settings.morningHour);
  const bills = useReminderBills(through, settings.bills);
  const wishlist = useWishlistQuery(settings.wishlist);
  const morning = useMorningSummary(day, settings.morning);
  const lastSignature = useRef<string | null>(null);
  const lastDevice = useRef<string | null>(null);
  const pushToken = useRef<string | null>(null);

  const ready =
    isLoaded &&
    (!settings.bills || bills.data !== undefined) &&
    (!settings.wishlist || wishlist.data !== undefined) &&
    (!settings.morning || morning.data !== undefined);

  useEffect(() => {
    if (!ready) return;
    const plan = planReminders({
      bills: settings.bills ? (bills.data?.items ?? []) : [],
      wishlist: settings.wishlist ? (wishlist.data?.items ?? []) : [],
      settings,
      now: new Date(),
      morning: settings.morning ? morning.data : null,
    });
    const signature = planSignature(plan);
    if (signature !== lastSignature.current) {
      lastSignature.current = signature;
      applySchedule(plan).catch(() => {
        lastSignature.current = null; // try again on the next change
      });
    }

    // Installed builds: tell the server which morning the phone already covers, so its
    // generic backup push only goes out on days the app wasn't opened.
    const covered = plan.find((r) => r.id.startsWith('morning-'))?.id.slice('morning-'.length) ?? null;
    const wanted = `${settings.morning ? settings.morningHour : 'off'}|${covered}`;
    if (wanted === lastDevice.current) return;
    lastDevice.current = wanted;
    pushRegistration()
      .then((reg) => {
        if (!reg) return;
        pushToken.current = reg.token;
        return api.devices.register({
          token: reg.token,
          platform: reg.platform,
          morning_hour: settings.morning ? settings.morningHour : null,
          local_until: covered,
        });
      })
      .catch(() => {
        lastDevice.current = null;
      });
  }, [ready, settings, bills.data, wishlist.data, morning.data]);

  // Before signing out: stop pushes to this phone (needs the session, so it runs first).
  useEffect(
    () =>
      onBeforeSignOut(async () => {
        if (pushToken.current) await api.devices.unregister(pushToken.current);
      }),
    [],
  );

  useEffect(() => () => void clearSchedule().catch(() => undefined), []);
}
