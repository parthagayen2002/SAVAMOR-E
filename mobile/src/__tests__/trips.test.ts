import type { Trip, TripExpense } from '@/api/types';
import {
  barTone,
  dailyLeftLine,
  deleteTripQuestion,
  expenseToEdit,
  groupTrips,
  kindChoice,
  kindVisual,
  leftLabel,
  sameKind,
  sectionKey,
  readTripForm,
  tripDates,
  tripExpenseBody,
  tripStatus,
} from '@/features/trips/present';

const trip = (over: Partial<Trip> = {}): Trip => ({
  id: 't',
  name: 'Goa',
  destination: null,
  note: null,
  start_date: '2026-11-02',
  end_date: '2026-11-06',
  budget_paise: 800_000,
  days: 5,
  spent_paise: 540_000,
  left_paise: 260_000,
  expense_count: 4,
  ...over,
});

test('status by dates', () => {
  expect(['2026-11-01', '2026-11-02', '2026-11-06', '2026-11-07'].map((d) => tripStatus(trip(), d))).toEqual([
    'upcoming',
    'now',
    'now',
    'past',
  ]);
});

test('groups in order, empty groups left out', () => {
  const past = trip({ id: 'p', start_date: '2026-10-01', end_date: '2026-10-03' });
  const oldest = trip({ id: 'o', start_date: '2026-09-01', end_date: '2026-09-02' });
  const soon = trip({ id: 's', start_date: '2026-12-20', end_date: '2026-12-22' });
  const sooner = trip({ id: 'n', start_date: '2026-11-10', end_date: '2026-11-12' });
  expect(groupTrips([oldest, past, soon, sooner, trip()], '2026-11-04').map((g) => [g.title, g.trips.map((t) => t.id)])).toEqual([
    ['On now', ['t']],
    ['Coming up', ['n', 's']],
    ['Past', ['p', 'o']],
  ]);
  expect(groupTrips([], '2026-11-04')).toEqual([]);
});

test('dates', () => {
  expect(tripDates('2026-11-02', '2026-11-06', 2026)).toBe('2–6 Nov');
  expect(tripDates('2026-11-02', '2026-11-02', 2026)).toBe('2 Nov');
  expect(tripDates('2026-10-30', '2026-11-02', 2026)).toBe('30 Oct – 2 Nov');
  expect(tripDates('2026-12-30', '2027-01-02', 2026)).toBe('30 Dec 2026 – 2 Jan 2027');
});

test('left and over', () => {
  expect(leftLabel(260_000)).toBe('₹2,600 left');
  expect(leftLabel(0)).toBe('₹0 left');
  expect(leftLabel(-60_000)).toBe('₹600 over');
});

test('a day left, only while the trip is on', () => {
  expect(dailyLeftLine(trip(), '2026-11-04')).toBe('About ₹866 a day for the 3 days left');
  expect(dailyLeftLine(trip(), '2026-11-06')).toBe('₹2,600 left for the last day');
  expect(dailyLeftLine(trip({ left_paise: -100 }), '2026-11-04')).toBeNull();
  expect(dailyLeftLine(trip({ left_paise: 0 }), '2026-11-04')).toBeNull();
  expect(dailyLeftLine(trip(), '2026-11-01')).toBeNull();
});

test('kind pictures', () => {
  expect(kindVisual({ kind_id: 'train', emoji: '🚆', name: 'Train' }).emoji).toBe('🚆');
  const id = '5b1f3c3e-0000-4000-8000-000000000001';
  const custom = kindVisual({ id, emoji: '🏄', name: 'Surfing' });
  expect(custom.emoji).toBe('🏄');
  expect(custom.tint).toBeGreaterThanOrEqual(0);
  expect(custom.tint).toBeLessThanOrEqual(5);
  expect(kindVisual({ id, emoji: '🏄', name: 'Surfing' }).tint).toBe(custom.tint); // stable
});

test('bar colour: amber from 80% spent, red over budget', () => {
  expect(barTone(trip({ spent_paise: 100_000, left_paise: 700_000 }))).toBe('accent');
  expect(barTone(trip({ spent_paise: 640_000, left_paise: 160_000 }))).toBe('warn');
  expect(barTone(trip({ spent_paise: 800_000, left_paise: 0 }))).toBe('warn');
  expect(barTone(trip({ spent_paise: 860_000, left_paise: -60_000 }))).toBe('danger');
});

test('the delete question names how many expenses go with the trip', () => {
  expect(deleteTripQuestion(trip())).toBe('Delete Goa and its 4 expenses?');
  expect(deleteTripQuestion(trip({ expense_count: 1 }))).toBe('Delete Goa and its 1 expense?');
  expect(deleteTripQuestion(trip({ expense_count: 0 }))).toBe('Delete Goa?');
});

test('reading the trip form', () => {
  const form = { name: ' Goa ', destination: ' ', start: '2026-11-02', end: '2026-11-06', budget: '8,000', note: '' };
  expect(readTripForm(form)).toEqual({
    body: {
      name: 'Goa',
      destination: null,
      start_date: '2026-11-02',
      end_date: '2026-11-06',
      budget_paise: 800_000,
      note: null,
    },
    errors: {},
  });
  expect(readTripForm({ ...form, start: '2026-11-06', end: '2026-11-06' }).body?.start_date).toBe('2026-11-06');
  expect(readTripForm({ ...form, name: '  ', budget: '0', start: '2026-11-07' })).toEqual({
    body: null,
    errors: {
      name: 'Give the trip a name',
      budget: "Enter the trip's budget",
      dates: "The trip can't end before it starts",
    },
  });
});

test('picking a kind: built-in kinds by key, your own by id (sent as Other)', () => {
  const train = { id: 'train', name: 'Train', emoji: '🚆', custom: false };
  const surf = { id: '5b1f3c3e-0000-4000-8000-000000000001', name: 'Surfing', emoji: '🏄', custom: true };
  expect(kindChoice(train)).toEqual({ kind: 'train', custom_kind_id: null });
  expect(kindChoice(surf)).toEqual({ kind: 'other', custom_kind_id: surf.id });
  expect(sameKind(kindChoice(surf), surf)).toBe(true);
  expect(sameKind(kindChoice(surf), { ...train, id: 'other', name: 'Other' })).toBe(false);
  expect(sameKind({ kind: 'other', custom_kind_id: null }, { ...train, id: 'other', name: 'Other' })).toBe(true);
  expect(sameKind(null, train)).toBe(false);
});

test('each section has its own key (the API key is only before / day / after)', () => {
  const keys = [
    { key: 'before' as const, day_number: null },
    { key: 'day' as const, day_number: 2 },
    { key: 'day' as const, day_number: 3 },
    { key: 'after' as const, day_number: null },
  ].map(sectionKey);
  expect(new Set(keys).size).toBe(4);
});

test('a trip expense always carries the day picked on the phone', () => {
  // Abroad, the phone's today can differ from the profile's, so the server is never left to guess.
  const surf = { kind: 'other' as const, custom_kind_id: 'k1' };
  expect(tripExpenseBody({ paise: 90_000, choice: surf, note: '  Lesson ', day: '2026-11-04' })).toEqual({
    amount_paise: 90_000,
    kind: 'other',
    custom_kind_id: 'k1',
    note: 'Lesson',
    day: '2026-11-04',
  });
  expect(
    tripExpenseBody({ paise: 100, choice: { kind: 'food', custom_kind_id: null }, note: ' ', day: '2026-11-05' }),
  ).toMatchObject({ note: null, day: '2026-11-05' });
});

test('an expense deleted from its editor stays on screen while the editor closes', () => {
  // The delete refreshes the trip before the editor has slid away; "This expense is gone"
  // must not flash on the way out.
  const food = { id: 'e1', amount_paise: 25_000 } as TripExpense;
  const edited = { ...food, amount_paise: 30_000 };
  expect(expenseToEdit([{ expenses: [food] }], 'e1', undefined)).toBe(food);
  expect(expenseToEdit([{ expenses: [] }], 'e1', food)).toBe(food);
  expect(expenseToEdit([{ expenses: [edited] }], 'e1', food)).toBe(edited);
  expect(expenseToEdit([{ expenses: [] }], 'e1', undefined)).toBeUndefined();
  expect(expenseToEdit(undefined, 'e1', undefined)).toBeUndefined();
});
