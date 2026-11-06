import type { Simulation } from '@/api/types';
import {
  VERDICT_STYLE,
  earliestFitTitle,
  impactRows,
  percent,
  probabilityLockedNote,
  whenOptions,
} from '@/features/simulator/present';

const META: Simulation['meta'] = {
  tier: 2,
  label: 'Forecast · best of 9 models',
  model: 'sarima',
  model_display_name: 'SARIMA (weekly)',
  allowed_badges: ['forecast', 'backtested', 'range', 'overrun_probability', 'leaderboard'],
  history_days: 180,
  unlock_in_days: null,
  as_of: '2026-11-05',
  note: null,
};

/** The demo account's real answer for ₹15,000 today (from the API, 6 Nov 2026). */
function sim(overrides: Partial<Simulation> = {}): Simulation {
  return {
    price_paise: 1_500_000,
    planned_date: '2026-11-06',
    category_id: null,
    today: '2026-11-06',
    cycle_start: '2026-11-01',
    cycle_end: '2026-11-30',
    meta: META,
    verdict: 'over_budget',
    headline: 'This would take you about ₹11,550 over budget this cycle (estimate).',
    safe_to_spend: {
      daily_allowance: { before: 75_380, after: 15_380 },
      left_today: { before: 75_380, after: -1_424_620 },
      days_left: 25,
    },
    budget: {
      budget_paise: 4_500_000,
      projected_total: { before: 4_154_973, after: 5_654_973 },
      over_budget_by: { before: 0, after: 1_154_973 },
      overspend_caused_paise: 1_154_973,
    },
    savings: {
      income_paise: 6_500_000,
      contributions_paise: 1_300_000,
      taken_from_savings: { before: 0, after: 454_973 },
    },
    probability: {
      overrun_probability_before: 0.2,
      overrun_probability_after: 1,
      runway_early_before: '2026-11-26',
      runway_early_after: '2026-11-10',
      simulations: 1000,
      same_seed: true,
    },
    category_limit: null,
    food_days: { days: 62.6, average_daily_food_paise: 23_943, based_on_days: 30 },
    earliest_fit: {
      status: 'fits_later',
      date: '2026-12-01',
      basis: 'savings',
      horizon_end: '2027-02-04',
      message: 'Earliest it fits without cutting into your savings goals: 1 Dec (estimate).',
    },
    disclaimer: 'Estimated from your past spending. It is not a guarantee.',
    ...overrides,
  };
}

test('before → after rows for a full answer, in order, with the worse ones flagged', () => {
  const rows = impactRows(sim());
  expect(rows.map((r) => [r.key, r.before, r.after, r.worse])).toEqual([
    ['per-day', '₹754', '₹154', true],
    ['today', '₹754', '-₹14,246', true],
    ['total', '₹41,550', '₹56,550', true],
    ['chance', '20%', '100%', true],
    ['runway', '26 Nov', '10 Nov', true],
    ['savings', '₹0', '₹4,550', true],
  ]);
  expect(rows[0].note).toBe('For the 25 days left, today included');
  expect(rows[2].note).toBe('Budget ₹45,000');
  expect(rows[3].note).toContain('1,000 simulated months');
});

test('rows the API left out are skipped', () => {
  const rows = impactRows(
    sim({ safe_to_spend: null, budget: null, savings: null, probability: null, verdict: 'no_budget' }),
  );
  expect(rows).toEqual([]);
});

test('a small purchase that stays under budget is not flagged on the total', () => {
  const s = sim({
    budget: {
      budget_paise: 4_500_000,
      projected_total: { before: 4_154_973, after: 4_204_973 },
      over_budget_by: { before: 0, after: 0 },
      overspend_caused_paise: 0,
    },
  });
  expect(impactRows(s).find((r) => r.key === 'total')?.worse).toBe(false);
});

test('runway row: "Not this cycle" when the early case never goes over', () => {
  const s = sim({
    probability: { ...sim().probability!, runway_early_before: null, runway_early_after: '2026-11-28' },
  });
  const row = impactRows(s).find((r) => r.key === 'runway')!;
  expect([row.before, row.after]).toEqual(['Not this cycle', '28 Nov']);
});

test('category limit row', () => {
  const limit = (after: number, over: number) =>
    impactRows(
      sim({
        category_limit: {
          category_id: 'c',
          name: 'Food',
          limit_paise: 120_000,
          spent: { before: 34_000, after },
          over_limit_by_after_paise: over,
        },
      }),
    ).find((r) => r.key === 'limit')!;
  expect(limit(134_000, 14_000)).toMatchObject({ label: 'Food limit', before: '₹340 of ₹1,200', after: '₹140 over', worse: true });
  expect(limit(44_000, 0)).toMatchObject({ after: '₹440 of ₹1,200', worse: false });
});

test('percent never rounds a real chance to 0% or 100%', () => {
  expect(percent(0)).toBe('0%');
  expect(percent(0.004)).toBe('<1%');
  expect(percent(0.2)).toBe('20%');
  expect(percent(0.996)).toBe('>99%');
  expect(percent(1)).toBe('100%');
});

test('"When?" choices stay inside the cycle', () => {
  expect(whenOptions('2026-11-06', '2026-11-30').map((o) => o.value)).toEqual(['2026-11-06', '2026-11-13', '2026-11-30']);
  expect(whenOptions('2026-11-27', '2026-11-30').map((o) => o.value)).toEqual(['2026-11-27', '2026-11-30']);
  expect(whenOptions('2026-11-30', '2026-11-30')).toEqual([{ value: '2026-11-30', label: 'Today' }]);
});

test('earliest-fit titles', () => {
  const fit = (status: Simulation['earliest_fit']['status'], date: string | null = null) =>
    earliestFitTitle(sim({ earliest_fit: { ...sim().earliest_fit, status, date } }));
  expect(fit('fits_now', '2026-11-06')).toBe('Fits this cycle');
  expect(fit('fits_later', '2026-12-01')).toBe('Earliest: 1 Dec');
  expect(fit('already_short')).toBe('Already tight without it');
  expect(fit('not_within_horizon')).toBe('Not in the next 3 months');
  expect(fit('no_plan')).toBe('Needs a budget or income');
});

test('tier 0 explains why there is no chance yet', () => {
  const tier0 = sim({
    probability: null,
    verdict: 'fits',
    meta: { ...META, tier: 0, label: 'Rough estimate · based on 10 days', unlock_in_days: 4, allowed_badges: ['rough_estimate'] },
  });
  expect(probabilityLockedNote(tier0)).toBe('The chance of going over unlocks after 4 more days of spending history.');
  expect(probabilityLockedNote(sim())).toBeNull();
});

test('every verdict has a style', () => {
  expect(Object.keys(VERDICT_STYLE).sort()).toEqual(['fits', 'no_budget', 'over_budget', 'tight']);
});
