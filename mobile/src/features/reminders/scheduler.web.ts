/** The browser build (laptop demos) has no local notifications: reminders are phone-only. */
import type { PlannedReminder } from './plan';

export const remindersSupported = false;

export async function ensurePermission(): Promise<boolean> {
  return false;
}

export async function applySchedule(_plan: PlannedReminder[]): Promise<void> {}

export async function clearSchedule(): Promise<void> {}
