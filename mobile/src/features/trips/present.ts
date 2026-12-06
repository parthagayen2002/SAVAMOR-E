/** Trip plan: what the Trips tab and a trip's page say (pure; tested in trips.test.ts). */
import type { Trip, TripCreate, TripExpense, TripExpenseCreate, TripKind, TripSection } from '@/api/types';
import { formatShortDate, fromISODate } from '@/lib/dates';
import { formatINR, parseRupees } from '@/lib/money';
import { TINT, type Visual } from '@/lib/visuals';

export type TripStatus = 'now' | 'upcoming' | 'past';

/** On now (today is inside the trip), coming up, or past. Dates are YYYY-MM-DD. */
export function tripStatus(trip: { start_date: string; end_date: string }, today: string): TripStatus {
  if (today < trip.start_date) return 'upcoming';
  if (today > trip.end_date) return 'past';
  return 'now';
}

const TITLES = { now: 'On now', upcoming: 'Coming up', past: 'Past' } as const;
export type TripGroup = { title: (typeof TITLES)[TripStatus]; trips: Trip[] };

/** The Trips tab's groups. Current and coming trips soonest first; past trips latest first. */
export function groupTrips(trips: Trip[], today: string): TripGroup[] {
  const by: Record<TripStatus, Trip[]> = { now: [], upcoming: [], past: [] };
  for (const t of trips) by[tripStatus(t, today)].push(t);
  by.now.sort((a, b) => a.start_date.localeCompare(b.start_date));
  by.upcoming.sort((a, b) => a.start_date.localeCompare(b.start_date));
  by.past.sort((a, b) => b.end_date.localeCompare(a.end_date));
  return (['now', 'upcoming', 'past'] as const)
    .filter((k) => by[k].length > 0)
    .map((k) => ({ title: TITLES[k], trips: by[k] }));
}

/** "2–6 Nov", "30 Oct – 2 Nov", "30 Dec 2026 – 2 Jan 2027" (years only when needed). */
export function tripDates(start: string, end: string, currentYear: number): string {
  if (start === end) return formatShortDate(start, currentYear);
  const [s, e] = [fromISODate(start), fromISODate(end)];
  if (s.getFullYear() !== e.getFullYear()) {
    return `${formatShortDate(start)} ${s.getFullYear()} – ${formatShortDate(end)} ${e.getFullYear()}`;
  }
  if (s.getMonth() === e.getMonth()) return `${s.getDate()}–${formatShortDate(end, currentYear)}`;
  return `${formatShortDate(start, currentYear)} – ${formatShortDate(end, currentYear)}`;
}

/** "₹2,600 left", or "₹600 over" when the trip is over budget. */
export function leftLabel(leftPaise: number): string {
  return leftPaise < 0 ? `${formatINR(-leftPaise)} over` : `${formatINR(leftPaise)} left`;
}

/** While the trip is on and money is left: what that is per remaining day (today included),
 * in whole rupees, rounded down so following it never overspends. */
export function dailyLeftLine(trip: Trip, today: string): string | null {
  if (tripStatus(trip, today) !== 'now' || trip.left_paise <= 0) return null;
  const daysLeft = Math.round((fromISODate(trip.end_date).getTime() - fromISODate(today).getTime()) / 86_400_000) + 1;
  if (daysLeft === 1) return `${formatINR(trip.left_paise)} left for the last day`;
  const perDay = Math.floor(trip.left_paise / daysLeft / 100) * 100;
  return `About ${formatINR(perDay, { decimals: 0 })} a day for the ${daysLeft} days left`;
}

/** At this share of the budget spent the bar turns amber; past the budget it turns red. */
const NEAR_BUDGET = 0.8;

export function barTone(trip: Pick<Trip, 'spent_paise' | 'budget_paise' | 'left_paise'>): 'accent' | 'warn' | 'danger' {
  if (trip.left_paise < 0) return 'danger';
  return trip.spent_paise / trip.budget_paise >= NEAR_BUDGET ? 'warn' : 'accent';
}

/** "Delete Goa and its 4 expenses?": deleting a trip takes its expenses with it. */
export function deleteTripQuestion(trip: Pick<Trip, 'name' | 'expense_count'>): string {
  const n = trip.expense_count;
  return n === 0 ? `Delete ${trip.name}?` : `Delete ${trip.name} and its ${n} ${n === 1 ? 'expense' : 'expenses'}?`;
}

export type TripFormFields = { name: string; destination: string; start: string; end: string; budget: string; note: string };
export type TripFormErrors = { name?: string; budget?: string; dates?: string };

/** The trip form's text as a request body, or what to fix (one message per field). */
export function readTripForm(f: TripFormFields): { body: TripCreate | null; errors: TripFormErrors } {
  const errors: TripFormErrors = {};
  const name = f.name.trim();
  const budget = parseRupees(f.budget);
  if (!name) errors.name = 'Give the trip a name';
  if (budget === null) errors.budget = "Enter the trip's budget";
  if (f.end < f.start) errors.dates = "The trip can't end before it starts";
  if (!name || budget === null || errors.dates) return { body: null, errors };
  return {
    body: {
      name,
      destination: f.destination.trim() || null,
      start_date: f.start,
      end_date: f.end,
      budget_paise: budget,
      note: f.note.trim() || null,
    },
    errors,
  };
}

/** A list key for a day section: the API's `key` is only before / day / after. */
/** The expense the editor shows: the fresh copy when the trip has it, else the one already
 *  loaded. Deleting refreshes the trip before the editor has closed, and the screen sliding
 *  away must not say "This expense is gone". */
export function expenseToEdit(
  sections: Pick<TripSection, 'expenses'>[] | undefined,
  id: string,
  kept: TripExpense | undefined,
): TripExpense | undefined {
  return sections?.flatMap((s) => s.expenses).find((e) => e.id === id) ?? kept;
}

export function sectionKey(s: Pick<TripSection, 'key' | 'day_number'>): string {
  return s.day_number == null ? s.key : `${s.key}-${s.day_number}`;
}

export type BuiltInKind = NonNullable<TripExpenseCreate['kind']>;
/** What an expense's kind is sent as: a built-in key, or your own kind's id (with kind Other). */
export type KindChoice = { kind: BuiltInKind; custom_kind_id: string | null };

/** What the editor sends. The day always goes with it: abroad, the phone's today can differ
 *  from the profile's time zone, and the day the user tapped is the one they meant. */
export function tripExpenseBody(f: { paise: number; choice: KindChoice; note: string; day: string }): TripExpenseCreate {
  return {
    amount_paise: f.paise,
    kind: f.choice.kind,
    custom_kind_id: f.choice.custom_kind_id,
    note: f.note.trim() || null,
    day: f.day,
  };
}

export function kindChoice(k: TripKind): KindChoice {
  return k.custom ? { kind: 'other', custom_kind_id: k.id } : { kind: k.id as BuiltInKind, custom_kind_id: null };
}

export function sameKind(choice: KindChoice | null, k: TripKind): boolean {
  if (!choice) return false;
  return k.custom ? choice.custom_kind_id === k.id : !choice.custom_kind_id && choice.kind === k.id;
}

const BUILT_IN_TINT: Record<string, number> = {
  train: TINT.BLUE,
  bus: TINT.BLUE,
  flight: TINT.BLUE,
  cab: TINT.AMBER,
  hotel: TINT.VIOLET,
  food: TINT.ORANGE,
  tickets: TINT.PINK,
  shopping: TINT.PINK,
  other: TINT.MINT,
};

/** Picture tile for a kind: built-in kinds have fixed colours; a custom kind gets a stable one
 * from its id. Pass `kind_id` (totals, expenses) or `id` (the kinds list). */
export function kindVisual(k: { kind_id?: string | null; id?: string | null; emoji: string; name: string }): Visual {
  const key = k.kind_id ?? k.id ?? '';
  let tint = BUILT_IN_TINT[key];
  if (tint === undefined) {
    let hash = 0;
    for (let i = 0; i < key.length; i++) hash = (hash * 31 + key.charCodeAt(i)) % 6;
    tint = hash;
  }
  return { emoji: k.emoji, tint, scene: k.name };
}
