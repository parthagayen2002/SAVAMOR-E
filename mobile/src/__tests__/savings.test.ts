import type { Commitments, SavingsGoal, SavingsPlan } from '@/api/types';
import { SAVINGS_GROUPS, goalsSummary, groupOf, groupSavings, percentages, protection } from '@/features/savings/present';

function plan(overrides: Partial<SavingsPlan>): SavingsPlan {
  return {
    id: Math.random().toString(36),
    name: 'Plan',
    kind: 'sip',
    provider: null,
    amount_paise: null,
    frequency: null,
    due_day: null,
    due_month: null,
    start_date: '2026-11-04',
    end_date: null,
    opening_paise: 0,
    current_value_paise: null,
    value_as_of: null,
    cover_paise: null,
    is_active: true,
    put_in_paise: 0,
    this_cycle_paise: 0,
    this_fy_paise: 0,
    monthly_equivalent_paise: 0,
    value_change_paise: null,
    due_this_cycle: [],
    recent_entries: [],
    entries_count: 0,
    ...overrides,
  };
}

test('every plan kind belongs to exactly one group; colours are fixed and Other is neutral', () => {
  const kinds = SAVINGS_GROUPS.flatMap((g) => g.kinds);
  expect(new Set(kinds).size).toBe(kinds.length);
  expect(kinds.sort()).toEqual(['fd', 'gold', 'lic', 'mutual_fund', 'nps', 'other', 'ppf', 'rd', 'sip', 'stocks']);
  expect(SAVINGS_GROUPS.map((g) => g.color)).toEqual([0, 1, 2, 3, 4, 5, null]);
  expect([groupOf('sip'), groupOf('mutual_fund'), groupOf('rd'), groupOf('nps')]).toEqual(['funds', 'funds', 'deposits', 'retirement']);
});

test('groups: only those with plans, in fixed order, with totals and shares', () => {
  const groups = groupSavings([
    plan({ kind: 'gold', put_in_paise: 100_000 }),
    plan({ kind: 'sip', put_in_paise: 500_000, this_cycle_paise: 50_000 }),
    plan({ kind: 'mutual_fund', put_in_paise: 200_000 }),
    plan({ kind: 'stocks', put_in_paise: 200_000 }),
  ]);
  expect(groups.map((g) => [g.key, g.plans.length, g.putIn])).toEqual([
    ['stocks', 1, 200_000],
    ['funds', 2, 700_000],
    ['gold', 1, 100_000],
  ]);
  expect(groups.map((g) => g.share)).toEqual([0.2, 0.7, 0.1]);
  expect(groups[1].thisCycle).toBe(50_000);
  // a group keeps its colour even when others are missing
  expect(groups.map((g) => g.color)).toEqual([0, 1, 5]);
});

test('a plan with nothing put in yet still shows, with a 0 share', () => {
  const [g] = groupSavings([plan({ kind: 'ppf' })]);
  expect([g.key, g.share, g.putIn]).toEqual(['retirement', 0, 0]);
});

test('percentages always add up to 100', () => {
  expect(percentages([1 / 3, 1 / 3, 1 / 3])).toEqual([34, 33, 33]);
  expect(percentages([0.2, 0.7, 0.1])).toEqual([20, 70, 10]);
  expect(percentages([0.996, 0.004])).toEqual([100, 0]);
  expect(percentages([0])).toEqual([0]);
});

test('protection: policies from insurance, life cover from active plans', () => {
  const c = {
    insurance: [{}, {}],
    totals: { cover_paise: 50_000_000, insurance_yearly_paise: 3_000_000 },
  } as unknown as Commitments;
  const plans = [plan({ kind: 'lic', cover_paise: 10_000_000 }), plan({ kind: 'lic', cover_paise: 5_000_000, is_active: false })];
  expect(protection(c, plans)).toEqual({ policies: 2, insuranceCover: 50_000_000, premiumsYearly: 3_000_000, lifeCover: 10_000_000 });
  expect(protection(undefined, [])).toEqual({ policies: 0, insuranceCover: 0, premiumsYearly: 0, lifeCover: 0 });
});

test('goals summary counts active goals only', () => {
  const goals = [
    { is_active: true, saved_paise: 100, target_paise: 1_000 },
    { is_active: false, saved_paise: 900, target_paise: 900 },
  ] as SavingsGoal[];
  expect(goalsSummary(goals)).toEqual({ count: 1, saved: 100, target: 1_000 });
});
