import type { Forecast, Insight, Leaderboard } from '@/api/types';
import {
  boardIntro,
  boardRows,
  chance,
  fanRows,
  forecastSummary,
  insightLook,
  sourcesNote,
  whyLabel,
} from '@/features/insights/present';

const META = {
  tier: 2,
  label: 'Forecast · best of 9 models',
  model: 'sarima',
  model_display_name: 'SARIMA (weekly)',
  allowed_badges: ['forecast', 'backtested', 'range', 'overrun_probability', 'leaderboard'],
  history_days: 180,
  unlock_in_days: null,
  as_of: '2026-11-05',
  note: null,
} as Forecast['meta'];

/** The demo account's forecast on 6 Nov 2026 (numbers from the API). */
function forecast(overrides: Partial<Forecast> = {}): Forecast {
  return {
    meta: META,
    cycle_start: '2026-11-01',
    cycle_end: '2026-11-30',
    today: '2026-11-06',
    days_left: 25,
    budget_paise: 4_500_000,
    spent_paise: 1_000_000,
    bills_remaining_paise: 0,
    variable_forecast_paise: 3_154_973,
    projected_total_paise: 4_154_973,
    projected_vs_budget_paise: -345_027,
    daily: [],
    range: {
      p10_total_paise: 3_651_481,
      p50_total_paise: 4_113_042,
      p90_total_paise: 4_756_994,
      overrun_probability: 0.2,
      runway: { early: '2026-11-26', median: null, late: null },
      fan: [
        { date: '2026-11-06', p10_paise: 1_050_000, p50_paise: 1_100_000, p90_paise: 1_200_000 },
        { date: '2026-11-07', p10_paise: 1_100_000, p50_paise: 1_250_000, p90_paise: 1_400_000 },
      ],
      simulations: 1000,
      coverage: 0.7333,
      note: '8 in 10 simulated outcomes end between the low and high case.',
    },
    disclaimer: 'Estimated from your past spending. It is not a guarantee.',
    ...overrides,
  };
}

test('forecast summary: the model centre, the range, the chance and the runway', () => {
  const s = forecastSummary(forecast());
  expect(s).toEqual({
    headline: '₹41,550',
    sub: '₹3,450 under your ₹45,000 budget',
    range: '₹36,515 – ₹47,570',
    chance: { value: 0.2, text: '20%', tone: 'accent' },
    runway: 'If it happens, the earliest is around 26 Nov.',
    locked: null,
  });
});

test('forecast summary when going over is likely', () => {
  const base = forecast();
  const s = forecastSummary(
    forecast({
      projected_vs_budget_paise: 150_000,
      range: { ...base.range!, overrun_probability: 0.62, runway: { early: '2026-11-20', median: '2026-11-27', late: null } },
    }),
  );
  expect(s.sub).toBe('₹1,500 over your ₹45,000 budget');
  expect(s.chance).toEqual({ value: 0.62, text: '62%', tone: 'danger' });
  expect(s.runway).toBe('Likely over budget by 27 Nov (as early as 20 Nov).');
});

test('tier 0: no range, no chance, and it says when they unlock', () => {
  const s = forecastSummary(
    forecast({
      range: null,
      meta: { ...META, tier: 0, label: 'Rough estimate · based on 10 days', unlock_in_days: 4, allowed_badges: ['rough_estimate'] },
    }),
  );
  expect(s.range).toBeNull();
  expect(s.chance).toBeNull();
  expect(s.locked).toBe('The likely range and the chance of going over unlock after 4 more days of history.');
  expect(fanRows(forecast({ range: null }))).toEqual([]);
});

test('fan rows carry the budget line, or NaN without a budget', () => {
  expect(fanRows(forecast())[1]).toEqual({ i: 1, date: '2026-11-07', p10: 1_100_000, p50: 1_250_000, p90: 1_400_000, budget: 4_500_000 });
  expect(Number.isNaN(fanRows(forecast({ budget_paise: null }))[0].budget)).toBe(true);
});

test('chance never rounds a real possibility to 0% or 100%', () => {
  expect([chance(0), chance(0.004), chance(0.25), chance(0.996), chance(1)]).toEqual(['0%', '<1%', '25%', '>99%', '100%']);
});

const ROW = {
  description: 'd',
  rank: 1,
  selected: false,
  is_baseline: false,
  daily_mae_paise: 1,
  bias_paise: 0,
  skill_vs_baseline: null,
  coverage: null,
  failed: false,
} as const;

function board(overrides: Partial<Leaderboard> = {}): Leaderboard {
  return {
    meta: META,
    status: 'ok',
    selection_reason: 'lowest_error',
    backtest: { horizon_days: 14, min_train_days: 28, step_days: 2, n_origins: 30, reliable: true, metric: 'm', coverage_target: 0.8, computed_at: 'x' },
    models: [
      { ...ROW, name: 'sarima', display_name: 'SARIMA (weekly)', rank: 1, selected: true, cum_mae_paise: 221_300, skill_vs_baseline: 0.083, coverage: 0.73 },
      { ...ROW, name: 'naive_mean_28', display_name: 'Simple average (28 days)', rank: 2, is_baseline: true, cum_mae_paise: 245_400, skill_vs_baseline: 0, coverage: 0.65 },
      { ...ROW, name: 'ma_7', display_name: '7-day average', rank: 3, cum_mae_paise: 342_100, skill_vs_baseline: -0.394 },
      { ...ROW, name: 'holt_winters_7', display_name: 'Holt-Winters', rank: null, cum_mae_paise: null, failed: true },
    ],
    ...overrides,
  } as Leaderboard;
}

test('leaderboard rows: rank, error, relative bar and plain-language tags', () => {
  const rows = boardRows(board());
  expect(rows.map((r) => [r.rank, r.error, Number(r.bar.toFixed(2)), r.tags])).toEqual([
    ['#1', '±₹2,213', 0.65, ['Used for you', '8% better than simple', 'Range held 73%']],
    ['#2', '±₹2,454', 0.72, ['Simple baseline', 'Range held 65%']],
    ['#3', '±₹3,421', 1, ['39% worse than simple']],
    ['–', 'Could not fit', 0, []],
  ]);
  expect(boardIntro(board())).toBe(
    'Each model forecast your 14-day spending from past data only, 30 times, and was checked against what really happened. Lower error is better.',
  );
});

test('locked leaderboard says how long until models are compared', () => {
  const b = board({ status: 'locked', backtest: null, models: [], meta: { ...META, tier: 0, unlock_in_days: 1 } });
  expect(boardIntro(b)).toBe('Models are compared once you have 14 days of spending history: 1 more day to go.');
});

function insight(overrides: Partial<Insight>): Insight {
  return {
    id: 'x',
    type: 'anomaly',
    severity: 'warn',
    title: 't',
    body: 'b',
    body_source: 'template',
    facts: {},
    category: null,
    counterfactual: null,
    sources_label: 'The purchase',
    sources: [],
    sources_total: 1,
    dismissed: false,
    ...overrides,
  };
}

test('each kind of insight has its own picture and badge', () => {
  expect(insightLook(insight({ type: 'category_overrun', severity: 'alert' }))).toEqual({ emoji: '🚨', badge: 'Over limit', tone: 'danger' });
  expect(insightLook(insight({ type: 'category_overrun', severity: 'warn' })).badge).toBe('On pace to pass');
  expect(insightLook(insight({ type: 'anomaly' })).emoji).toBe('🔎');
  expect(insightLook(insight({ type: 'trend', severity: 'warn' })).emoji).toBe('📈');
  expect(insightLook(insight({ type: 'trend', severity: 'good' }))).toEqual({ emoji: '📉', badge: 'Down', tone: 'ok' });
});

test('Why? labels and the capped-list note', () => {
  expect(whyLabel(insight({ sources_total: 1 }))).toBe('Why? · 1 expense');
  expect(whyLabel(insight({ sources_total: 45 }))).toBe('Why? · 45 expenses');
  const capped = insight({ sources_total: 45, sources: new Array(30).fill(null) as Insight['sources'] });
  expect(sourcesNote(capped)).toBe('Showing the 30 biggest of 45.');
  expect(sourcesNote(insight({ sources_total: 0 }))).toBeNull();
});
