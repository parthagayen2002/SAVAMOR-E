import type { MorningSummary, Occurrence, WishlistItem } from '@/api/types';
import {
  DEFAULT_REMINDER_SETTINGS,
  morningDay,
  MAX_REMINDERS,
  hourLabel,
  parseSettings,
  planReminders,
  planSignature,
} from '@/features/reminders/plan';

// Device-local times: the plan uses the phone's clock and timezone.
const NOW = new Date(2026, 10, 4, 12, 0); // Wed 4 Nov 2026, 12:00

function bill(overrides: Partial<Occurrence>): Occurrence {
  return {
    recurring_expense_id: 'rent',
    name: 'Rent',
    category_id: 'bills',
    amount_paise: 1_200_000,
    due_date: '2026-11-10',
    status: 'unpaid',
    bill_type: 'bill',
    expense_id: null,
    paid_amount_paise: null,
    paid_at: null,
    ...overrides,
  };
}

function wish(overrides: Partial<WishlistItem>): WishlistItem {
  return {
    id: 'w1',
    name: 'Headphones',
    price_paise: 249_900,
    category_id: null,
    category_name: null,
    note: null,
    origin: 'manual',
    state: 'cooling',
    hours_left: 30,
    created_at: new Date(2026, 10, 3, 18, 0).toISOString(),
    cooling_until: new Date(2026, 10, 5, 18, 0).toISOString(),
    decided_at: null,
    expense_id: null,
    fit: null,
    ...overrides,
  };
}

const ON = { bills: true, wishlist: true, hour: 9, morning: false, morningHour: 8 };

test('a bill is reminded the day before it is due, at the chosen hour', () => {
  const [r] = planReminders({ bills: [bill({})], wishlist: [], settings: ON, now: NOW });
  expect(r.at).toEqual(new Date(2026, 10, 9, 9, 0));
  expect(r.title).toBe('Rent is due tomorrow');
  expect(r.body).toBe("₹12,000 due on Tue 10 Nov. Mark it paid in Savamore once it's done.");
  expect(r.id).toBe('bill-rent-2026-11-10');
});

test('EMIs and premiums say what they are', () => {
  const plan = planReminders({
    bills: [bill({ bill_type: 'emi', name: 'Bike loan' }), bill({ bill_type: 'insurance', name: 'Floater', recurring_expense_id: 'ins' })],
    wishlist: [],
    settings: ON,
    now: NOW,
  });
  expect(plan.map((r) => r.title)).toEqual(['EMI due tomorrow: Bike loan', 'Premium due tomorrow: Floater']);
});

test('paid bills, and reminders whose time has passed, are skipped', () => {
  const plan = planReminders({
    bills: [
      bill({ status: 'paid' }),
      bill({ due_date: '2026-11-05', recurring_expense_id: 'wifi' }), // reminder was today 9:00, already past
      bill({ due_date: '2026-11-06', recurring_expense_id: 'gym' }), // tomorrow 9:00
      bill({ due_date: '2026-11-01', status: 'overdue', recurring_expense_id: 'old' }),
    ],
    wishlist: [],
    settings: ON,
    now: NOW,
  });
  expect(plan.map((r) => r.id)).toEqual(['bill-gym-2026-11-06']);
});

test('wishlist: at the moment the wait ends, only for items still cooling', () => {
  const plan = planReminders({
    bills: [],
    wishlist: [wish({}), wish({ id: 'w2', state: 'ready', hours_left: null }), wish({ id: 'w3', state: 'dropped' })],
    settings: ON,
    now: NOW,
  });
  expect(plan).toHaveLength(1);
  expect(plan[0].at).toEqual(new Date(2026, 10, 5, 18, 0));
  expect(plan[0].body).toBe('Still want Headphones (₹2,499)? Buy it, wait a bit longer, or drop it.');
});

test('switches are respected, results are sorted and capped', () => {
  const both = { bills: [bill({})], wishlist: [wish({})], now: NOW };
  expect(planReminders({ ...both, settings: DEFAULT_REMINDER_SETTINGS })).toEqual([]);
  expect(planReminders({ ...both, settings: { ...ON, wishlist: false } }).map((r) => r.id)).toEqual(['bill-rent-2026-11-10']);
  expect(planReminders({ ...both, settings: ON }).map((r) => r.id[0])).toEqual(['w', 'b']); // 5 Nov before 9 Nov

  const many = Array.from({ length: 60 }, (_, i) =>
    bill({ recurring_expense_id: `b${i}`, due_date: `2026-12-${String((i % 28) + 1).padStart(2, '0')}` }),
  );
  const capped = planReminders({ bills: many, wishlist: [], settings: ON, now: NOW });
  expect(capped).toHaveLength(MAX_REMINDERS);
  expect(capped.every((r, i) => i === 0 || capped[i - 1].at <= r.at)).toBe(true);
});

test('signature changes only when the schedule does', () => {
  const a = planReminders({ bills: [bill({})], wishlist: [], settings: ON, now: NOW });
  const b = planReminders({ bills: [bill({})], wishlist: [], settings: ON, now: new Date(2026, 10, 4, 13, 0) });
  const c = planReminders({ bills: [bill({})], wishlist: [], settings: { ...ON, hour: 20 }, now: NOW });
  expect(planSignature(a)).toBe(planSignature(b));
  expect(planSignature(a)).not.toBe(planSignature(c));
});

test('saved settings are read defensively', () => {
  expect(parseSettings(null)).toEqual(DEFAULT_REMINDER_SETTINGS);
  expect(parseSettings('not json')).toEqual(DEFAULT_REMINDER_SETTINGS);
  expect(parseSettings('{"bills":true,"hour":20}')).toEqual({ bills: true, wishlist: false, hour: 20, morning: false, morningHour: 8 });
  expect(parseSettings('{"morning":true,"morningHour":7}')).toMatchObject({ morning: true, morningHour: 7 });
  expect(parseSettings('{"bills":"yes","hour":99}')).toEqual(DEFAULT_REMINDER_SETTINGS);
});

test('hour labels', () => {
  expect([0, 8, 12, 18].map(hourLabel)).toEqual(['12 AM', '8 AM', '12 PM', '6 PM']);
});

function summary(for_date: string): MorningSummary {
  return {
    for_date,
    title: '☀️ ₹612 is safe to spend today',
    body: 'Rent (₹12,000) is due today.',
    has_budget: true,
    safe_to_spend_paise: 61_200,
    deficit_paise: 0,
    days_left: 12,
    bills_due: [],
    wishlist_ready: 0,
    facts: {},
    rephrased: false,
  };
}

test('the next morning summary: today before its hour, tomorrow after', () => {
  expect(morningDay(new Date(2026, 10, 4, 6, 59), 7)).toBe('today');
  expect(morningDay(new Date(2026, 10, 4, 7, 0), 7)).toBe('tomorrow');
  expect(morningDay(NOW, 8)).toBe('tomorrow');
});

test('the morning summary is scheduled at the chosen hour with the server wording', () => {
  const settings = { ...ON, bills: false, wishlist: false, morning: true, morningHour: 7 };
  const [r] = planReminders({ bills: [], wishlist: [], settings, now: NOW, morning: summary('2026-11-05') });
  expect(r).toEqual({
    id: 'morning-2026-11-05',
    at: new Date(2026, 10, 5, 7, 0),
    title: '☀️ ₹612 is safe to spend today',
    body: 'Rent (₹12,000) is due today.',
  });
  // off, missing, or already past: nothing
  expect(planReminders({ bills: [], wishlist: [], settings: { ...settings, morning: false }, now: NOW, morning: summary('2026-11-05') })).toEqual([]);
  expect(planReminders({ bills: [], wishlist: [], settings, now: NOW, morning: null })).toEqual([]);
  expect(planReminders({ bills: [], wishlist: [], settings, now: NOW, morning: summary('2026-11-04') })).toEqual([]);
});
