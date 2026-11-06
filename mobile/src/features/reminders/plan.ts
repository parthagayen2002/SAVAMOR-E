/**
 * Which reminders to schedule, as a pure function (tested in __tests__/reminders.test.ts).
 * The phone schedules them locally (expo-notifications); nothing is sent from a server.
 *
 * - Bills: the day before each unpaid bill is due, at the chosen hour.
 * - Wishlist: the moment an item's cooling-off ends.
 */
import type { Occurrence, WishlistItem } from '@/api/types';
import { APP_NAME } from '@/constants/brand';
import { fromISODate } from '@/lib/dates';
import { formatINR } from '@/lib/money';

export type ReminderSettings = { bills: boolean; wishlist: boolean; hour: number };
export const DEFAULT_REMINDER_SETTINGS: ReminderSettings = { bills: false, wishlist: false, hour: 9 };
export const REMINDER_HOURS = [8, 9, 12, 18, 20] as const;
/** Android and iOS cap pending local notifications (iOS at 64); stay well under. */
export const MAX_REMINDERS = 40;
/** How far ahead bills are scheduled. Re-planned whenever the app opens. */
export const BILL_DAYS_AHEAD = 35;

export type PlannedReminder = { id: string; at: Date; title: string; body: string };

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function hourLabel(hour: number): string {
  if (hour === 0) return '12 AM';
  if (hour === 12) return '12 PM';
  return hour < 12 ? `${hour} AM` : `${hour - 12} PM`;
}

export function planReminders({
  bills,
  wishlist,
  settings,
  now,
}: {
  bills: Occurrence[];
  wishlist: WishlistItem[];
  settings: ReminderSettings;
  now: Date;
}): PlannedReminder[] {
  const out: PlannedReminder[] = [];
  if (settings.bills) {
    for (const b of bills) {
      if (b.status === 'paid') continue;
      const due = fromISODate(b.due_date);
      const at = new Date(due.getFullYear(), due.getMonth(), due.getDate() - 1, settings.hour, 0, 0);
      if (at <= now) continue;
      out.push({
        id: `bill-${b.recurring_expense_id}-${b.due_date}`,
        at,
        title: b.bill_type === 'emi' ? `EMI due tomorrow: ${b.name}` : b.bill_type === 'insurance' ? `Premium due tomorrow: ${b.name}` : `${b.name} is due tomorrow`,
        body: `${formatINR(b.amount_paise)} due on ${WEEKDAYS[due.getDay()]} ${due.getDate()} ${MONTHS[due.getMonth()]}. Mark it paid in ${APP_NAME} once it's done.`,
      });
    }
  }
  if (settings.wishlist) {
    for (const w of wishlist) {
      if (w.state !== 'cooling') continue;
      const at = new Date(w.cooling_until);
      if (at <= now) continue;
      out.push({
        id: `wish-${w.id}-${at.getTime()}`,
        at,
        title: 'Your wait is over ⏳',
        body: `Still want ${w.name} (${formatINR(w.price_paise)})? Buy it, wait a bit longer, or drop it.`,
      });
    }
  }
  return out.sort((a, b) => a.at.getTime() - b.at.getTime()).slice(0, MAX_REMINDERS);
}

/** Same plan → same signature, so a refetch with no real change doesn't reschedule. */
export function planSignature(plan: PlannedReminder[]): string {
  return plan.map((r) => `${r.id}@${r.at.getTime()}`).join('|');
}

export function parseSettings(raw: string | null): ReminderSettings {
  if (!raw) return DEFAULT_REMINDER_SETTINGS;
  try {
    const v = JSON.parse(raw) as Partial<ReminderSettings>;
    return {
      bills: v.bills === true,
      wishlist: v.wishlist === true,
      hour: typeof v.hour === 'number' && v.hour >= 0 && v.hour <= 23 ? Math.floor(v.hour) : DEFAULT_REMINDER_SETTINGS.hour,
    };
  } catch {
    return DEFAULT_REMINDER_SETTINGS;
  }
}
