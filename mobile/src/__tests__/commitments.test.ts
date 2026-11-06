import type { Commitments, Emi, Insurance, SavingsOverview, SavingsPlan } from '@/api/types';
import {
  dueLabel,
  emiLine,
  emiProgress,
  insuranceLine,
  kindInfo,
  lastEmiDate,
  monthlyMap,
  nextYearly,
  planLine,
  valueLine,
} from '@/features/money/present';

test('last EMI date from "EMIs left" (the first one left is the next due date, today counts)', () => {
  // 4 Nov, EMI on the 5th: 5 Nov is the first of 6 → last on 5 Apr
  expect(lastEmiDate('2026-11-04', 5, 6)).toBe('2027-04-05');
  // EMI on the 1st already passed this month → first is 1 Dec
  expect(lastEmiDate('2026-11-04', 1, 1)).toBe('2026-12-01');
  // due today counts as left
  expect(lastEmiDate('2026-11-04', 4, 1)).toBe('2026-11-04');
  // the 31st is clamped to short months
  expect(lastEmiDate('2027-01-10', 31, 2)).toBe('2027-02-28');
});

test('next yearly date', () => {
  expect(nextYearly('2026-11-04', 15, 3)).toBe('2027-03-15');
  expect(nextYearly('2026-11-04', 4, 11)).toBe('2026-11-04');
  expect(nextYearly('2026-11-04', 3, 11)).toBe('2027-11-03');
  expect(nextYearly('2026-11-04', 20, 12)).toBe('2026-12-20');
});

function emi(overrides: Partial<Emi>): Emi {
  return {
    id: 'e',
    name: 'Bike loan',
    provider: 'HDFC',
    amount_paise: 450_000,
    loan_amount_paise: null,
    due_day: 5,
    total: 24,
    done: 18,
    left: 6,
    left_paise: 2_700_000,
    next_due: '2026-11-05',
    last_due: '2027-04-05',
    is_synthetic: false,
    ...overrides,
  };
}

test('EMI wording and progress', () => {
  expect(emiLine(emi({}))).toBe('6 EMIs left · ₹27,000 to pay · last on 5 Apr');
  expect(emiLine(emi({ left: 1, left_paise: 450_000, last_due: '2026-11-05' }))).toBe(
    '1 EMI left · ₹4,500 to pay · last on 5 Nov',
  );
  expect(emiLine(emi({ left: 0, left_paise: 0, last_due: null }))).toBe('All EMIs paid 🎉');
  expect(emiProgress(emi({}))).toBeCloseTo(0.75);
  expect(emiProgress(emi({ total: null, done: null }))).toBeNull();
});

function policy(overrides: Partial<Insurance>): Insurance {
  return {
    id: 'i',
    name: 'Floater',
    provider: null,
    premium_paise: 1_800_000,
    frequency: 'yearly',
    cover_paise: 50_000_000,
    next_due: '2027-03-15',
    yearly_paise: 1_800_000,
    monthly_paise: 150_000,
    end_date: null,
    is_synthetic: false,
    ...overrides,
  };
}

test('insurance wording', () => {
  expect(insuranceLine(policy({}))).toBe('₹18,000 a year · next 15 Mar');
  expect(insuranceLine(policy({ frequency: 'monthly', premium_paise: 120_000, next_due: null }))).toBe('₹1,200 a month');
});

test('the monthly map adds EMIs, spread premiums and regular savings', () => {
  const c = { totals: { emi_monthly_paise: 450_000, insurance_monthly_paise: 150_000 } } as Commitments;
  const s = { totals: { regular_monthly_paise: 500_000 } } as SavingsOverview;
  expect(monthlyMap(c, s)).toEqual({ emis: 450_000, insurance: 150_000, savings: 500_000, total: 1_100_000 });
  expect(monthlyMap(undefined, undefined).total).toBe(0);
});

function plan(overrides: Partial<SavingsPlan>): SavingsPlan {
  return {
    id: 'p',
    name: 'Index SIP',
    kind: 'sip',
    provider: 'UTI',
    amount_paise: 500_000,
    frequency: 'monthly',
    due_day: 10,
    due_month: null,
    start_date: '2026-11-04',
    end_date: null,
    opening_paise: 1_000_000,
    current_value_paise: null,
    value_as_of: null,
    cover_paise: null,
    is_active: true,
    put_in_paise: 1_500_000,
    this_cycle_paise: 500_000,
    this_fy_paise: 500_000,
    monthly_equivalent_paise: 500_000,
    value_change_paise: null,
    due_this_cycle: [],
    recent_entries: [],
    entries_count: 1,
    ...overrides,
  };
}

test('savings plan wording: put in, and a value only if the user typed one', () => {
  expect(planLine(plan({}))).toBe('₹5,000 a month · ₹15,000 put in');
  expect(planLine(plan({ amount_paise: null, frequency: null }))).toBe('₹15,000 put in');
  expect(valueLine(plan({}))).toBeNull();
  expect(valueLine(plan({ current_value_paise: 1_650_000, value_change_paise: 150_000, value_as_of: '2026-11-04' }))).toBe(
    'Value you entered on 4 Nov: ₹16,500 (+₹1,500)',
  );
  expect(valueLine(plan({ current_value_paise: 1_400_000, value_change_paise: -100_000 }))).toBe(
    'Value you entered: ₹14,000 (−₹1,000)',
  );
  expect([dueLabel('saved'), dueLabel('upcoming'), dueLabel('not_marked')]).toEqual(['Saved ✓', 'Due', 'Not marked yet']);
  expect(kindInfo('lic').label).toBe('LIC');
});
