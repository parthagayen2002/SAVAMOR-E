/**
 * Words and shapes for the Insights tab. Pure and unit tested; every number comes from the API,
 * which also decides what the app may claim (meta.label, meta.allowed_badges).
 */
import type { Forecast, Insight, Leaderboard, LeaderboardRow } from '@/api/types';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';

const rupees = (paise: number) => formatINR(paise, { decimals: 0 });

export function chance(p: number): string {
  if (p > 0 && p < 0.01) return '<1%';
  if (p < 1 && p > 0.99) return '>99%';
  return `${Math.round(p * 100)}%`;
}

// ---------- insight cards ----------

export type CardLook = { emoji: string; badge: string; tone: 'danger' | 'warn' | 'ok' };

export function insightLook(i: Insight): CardLook {
  if (i.type === 'category_overrun') {
    return i.severity === 'alert'
      ? { emoji: '🚨', badge: 'Over limit', tone: 'danger' }
      : { emoji: '⚠️', badge: 'On pace to pass', tone: 'warn' };
  }
  if (i.type === 'anomaly') return { emoji: '🔎', badge: 'Unusual', tone: 'warn' };
  return i.severity === 'good'
    ? { emoji: '📉', badge: 'Down', tone: 'ok' }
    : { emoji: '📈', badge: 'Up', tone: 'warn' };
}

export function whyLabel(i: Insight): string {
  return i.sources_total === 1 ? 'Why? · 1 expense' : `Why? · ${i.sources_total} expenses`;
}

export function sourcesNote(i: Insight): string | null {
  return i.sources_total > i.sources.length
    ? `Showing the ${i.sources.length} biggest of ${i.sources_total}.`
    : null;
}

// ---------- forecast ----------

export type ForecastSummary = {
  headline: string; // the central number, labelled
  sub: string | null;
  range: string | null; // "₹36,500 – ₹47,600"
  chance: { value: number; text: string; tone: 'accent' | 'warn' | 'danger' } | null;
  runway: string | null;
  locked: string | null; // why the range is missing (tier 0)
};

export function forecastSummary(f: Forecast): ForecastSummary {
  const r = f.range;
  const budget = f.budget_paise;
  let sub: string | null = null;
  if (budget !== null && f.projected_vs_budget_paise !== null) {
    sub =
      f.projected_vs_budget_paise > 0
        ? `${rupees(f.projected_vs_budget_paise)} over your ${rupees(budget)} budget`
        : `${rupees(-f.projected_vs_budget_paise)} under your ${rupees(budget)} budget`;
  }
  let runway: string | null = null;
  if (r?.runway) {
    const { early, median } = r.runway;
    runway = median
      ? `Likely over budget by ${formatShortDate(median)} (as early as ${formatShortDate(early!)}).`
      : early
        ? `If it happens, the earliest is around ${formatShortDate(early)}.`
        : 'Not over budget this cycle in 9 of 10 simulations.';
  }
  const p = r?.overrun_probability;
  const days = f.meta.unlock_in_days;
  return {
    headline: rupees(f.projected_total_paise),
    sub,
    range: r ? `${rupees(r.p10_total_paise)} – ${rupees(r.p90_total_paise)}` : null,
    chance:
      p === null || p === undefined
        ? null
        : { value: p, text: chance(p), tone: p >= 0.5 ? 'danger' : p >= 0.25 ? 'warn' : 'accent' },
    runway,
    locked:
      !r && f.meta.tier === 0 && days
        ? `The likely range and the chance of going over unlock after ${days} more ${days === 1 ? 'day' : 'days'} of history.`
        : null,
  };
}

/** Chart rows: one per remaining day, plus the budget as a flat line. */
export function fanRows(f: Forecast) {
  if (!f.range) return [];
  return f.range.fan.map((p, i) => ({
    i,
    date: p.date,
    p10: p.p10_paise,
    p50: p.p50_paise,
    p90: p.p90_paise,
    budget: f.budget_paise ?? Number.NaN,
  }));
}

// ---------- leaderboard ----------

export type BoardRow = {
  key: string;
  rank: string;
  name: string;
  description: string;
  error: string;
  /** Bar length: this model's error ÷ the worst working model's error (0–1). */
  bar: number;
  tags: string[];
  selected: boolean;
  failed: boolean;
};

export function boardRows(b: Leaderboard): BoardRow[] {
  const worst = Math.max(1, ...b.models.map((m) => m.cum_mae_paise ?? 0));
  return b.models.map((m: LeaderboardRow) => {
    const tags: string[] = [];
    if (m.selected) tags.push('Used for you');
    if (m.is_baseline) tags.push('Simple baseline');
    else if (m.skill_vs_baseline !== null && Math.abs(m.skill_vs_baseline) >= 0.005) {
      const pct = Math.round(Math.abs(m.skill_vs_baseline) * 100);
      tags.push(m.skill_vs_baseline > 0 ? `${pct}% better than simple` : `${pct}% worse than simple`);
    }
    if (m.coverage !== null) tags.push(`Range held ${Math.round(m.coverage * 100)}%`);
    return {
      key: m.name,
      rank: m.rank === null ? '–' : `#${m.rank}`,
      name: m.display_name,
      description: m.description,
      error: m.cum_mae_paise === null ? 'Could not fit' : `±${rupees(m.cum_mae_paise)}`,
      bar: m.cum_mae_paise === null ? 0 : m.cum_mae_paise / worst,
      tags,
      selected: m.selected,
      failed: m.failed,
    };
  });
}

export function boardIntro(b: Leaderboard): string {
  if (b.status === 'locked') {
    const days = b.meta.unlock_in_days ?? 0;
    return `Models are compared once you have 14 days of spending history: ${days} more ${days === 1 ? 'day' : 'days'} to go.`;
  }
  const bt = b.backtest!;
  return (
    `Each model forecast your ${bt.horizon_days}-day spending from past data only, ${bt.n_origins} times, ` +
    'and was checked against what really happened. Lower error is better.'
  );
}
