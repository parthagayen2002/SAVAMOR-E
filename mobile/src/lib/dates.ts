/**
 * Date helpers. The server sends `local_date` (YYYY-MM-DD in the user's timezone) for grouping,
 * so the app never has to re-derive days from UTC instants.
 */

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

/** Device-local YYYY-MM-DD. */
export function toISODate(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

/** "2026-11-04" → Date at local midnight (no UTC shift). */
export function fromISODate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export function addDays(iso: string, days: number): string {
  const d = fromISODate(iso);
  d.setDate(d.getDate() + days);
  return toISODate(d);
}

/** "4 Nov", or "4 Nov 2025" when not in `currentYear`. */
export function formatShortDate(iso: string, currentYear?: number): string {
  const d = fromISODate(iso);
  const base = `${d.getDate()} ${MONTHS[d.getMonth()]}`;
  return currentYear !== undefined && d.getFullYear() !== currentYear ? `${base} ${d.getFullYear()}` : base;
}

/** Section headers: "Today", "Yesterday", "Mon, 2 Nov". */
export function formatDayHeader(iso: string, todayIso: string): string {
  if (iso === todayIso) return 'Today';
  if (iso === addDays(todayIso, -1)) return 'Yesterday';
  const d = fromISODate(iso);
  return `${WEEKDAYS[d.getDay()]}, ${formatShortDate(iso, fromISODate(todayIso).getFullYear())}`;
}

/** "9:05 pm" in device time for an ISO instant. */
export function formatTime(instant: string): string {
  const d = new Date(instant);
  const h = d.getHours();
  const m = String(d.getMinutes()).padStart(2, '0');
  return `${h % 12 === 0 ? 12 : h % 12}:${m} ${h < 12 ? 'am' : 'pm'}`;
}

export function ordinal(n: number): string {
  const rem100 = n % 100;
  if (rem100 >= 11 && rem100 <= 13) return `${n}th`;
  return `${n}${{ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] ?? 'th'}`;
}

export function greeting(now: Date = new Date()): string {
  const h = now.getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}
