/**
 * Turns a simulation from the API into what the Simulator screen shows. Pure, so it is unit
 * tested. Every number comes from the server; this file only words and formats it.
 */
import type { Simulation } from '@/api/types';
import { addDays, formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';

type Verdict = Simulation['verdict'];

export const VERDICT_STYLE: Record<Verdict, { title: string; emoji: string; bg: string; text: string }> = {
  fits: { title: 'Yes, it fits', emoji: '🎉', bg: 'bg-mint', text: 'text-on-accent' },
  tight: { title: 'It fits, just', emoji: '🤏', bg: 'bg-sun', text: 'text-on-accent' },
  over_budget: { title: 'Over budget', emoji: '🚨', bg: 'bg-pop', text: 'text-on-accent' },
  no_budget: { title: 'Set a budget first', emoji: '📝', bg: 'bg-surface', text: 'text-ink' },
};

export type ImpactRow = {
  key: string;
  emoji: string;
  label: string;
  before: string;
  after: string;
  /** The purchase makes this number worse (shown in the warning colour). */
  worse: boolean;
  note?: string;
};

const rupees = (paise: number) => formatINR(paise, { decimals: 0 });

export function percent(p: number): string {
  if (p > 0 && p < 0.01) return '<1%';
  if (p < 1 && p > 0.99) return '>99%';
  return `${Math.round(p * 100)}%`;
}

/** Before → after rows, most useful first; rows the API left out (no budget, no income) are skipped. */
export function impactRows(s: Simulation): ImpactRow[] {
  const rows: ImpactRow[] = [];
  if (s.safe_to_spend) {
    const { daily_allowance: d, left_today: t } = s.safe_to_spend;
    rows.push({
      key: 'per-day',
      emoji: '💸',
      label: 'Safe to spend per day',
      before: rupees(d.before),
      after: rupees(d.after),
      worse: d.after < d.before,
      note: `For the ${s.safe_to_spend.days_left} days left, today included`,
    });
    rows.push({
      key: 'today',
      emoji: '🌤️',
      label: 'Left for today',
      before: rupees(t.before),
      after: rupees(t.after),
      worse: t.after < t.before,
    });
  }
  if (s.budget) {
    const b = s.budget;
    rows.push({
      key: 'total',
      emoji: '📊',
      label: 'Projected cycle total',
      before: rupees(b.projected_total.before),
      after: rupees(b.projected_total.after),
      worse: b.projected_total.after > b.budget_paise,
      note: `Budget ${rupees(b.budget_paise)}`,
    });
  }
  if (s.probability) {
    const p = s.probability;
    rows.push({
      key: 'chance',
      emoji: '🎲',
      label: 'Chance of going over budget',
      before: percent(p.overrun_probability_before),
      after: percent(p.overrun_probability_after),
      worse: p.overrun_probability_after > p.overrun_probability_before,
      note: `From ${p.simulations.toLocaleString('en-IN')} simulated months, the same ones before and after`,
    });
    const day = (d: string | null) => (d ? formatShortDate(d) : 'Not this cycle');
    if (p.runway_early_before || p.runway_early_after) {
      rows.push({
        key: 'runway',
        emoji: '📅',
        label: 'Could run out by',
        before: day(p.runway_early_before),
        after: day(p.runway_early_after),
        worse: p.runway_early_after !== p.runway_early_before,
        note: 'The early case: 1 in 10 simulations are over budget by then',
      });
    }
  }
  if (s.savings) {
    const t = s.savings.taken_from_savings;
    rows.push({
      key: 'savings',
      emoji: '🐷',
      label: 'Taken from savings goals',
      before: rupees(t.before),
      after: rupees(t.after),
      worse: t.after > t.before,
      note: `Goals need ${rupees(s.savings.contributions_paise)} a month`,
    });
  }
  if (s.category_limit) {
    const c = s.category_limit;
    rows.push({
      key: 'limit',
      emoji: '🏷️',
      label: `${c.name} limit`,
      before: `${rupees(c.spent.before)} of ${rupees(c.limit_paise)}`,
      after: c.over_limit_by_after_paise > 0
        ? `${rupees(c.over_limit_by_after_paise)} over`
        : `${rupees(c.spent.after)} of ${rupees(c.limit_paise)}`,
      worse: c.over_limit_by_after_paise > 0,
    });
  }
  return rows;
}

/** "When?" choices that stay inside the current cycle (the API rejects anything else). */
export function whenOptions(today: string, cycleEnd: string): { value: string; label: string }[] {
  const options = [{ value: today, label: 'Today' }];
  const week = addDays(today, 7);
  if (week < cycleEnd) options.push({ value: week, label: `In a week · ${formatShortDate(week)}` });
  if (cycleEnd > today) options.push({ value: cycleEnd, label: `Cycle end · ${formatShortDate(cycleEnd)}` });
  return options;
}

export function earliestFitTitle(s: Simulation): string {
  const f = s.earliest_fit;
  switch (f.status) {
    case 'fits_now':
      return 'Fits this cycle';
    case 'fits_later':
      return `Earliest: ${formatShortDate(f.date!)}`;
    case 'already_short':
      return 'Already tight without it';
    case 'not_within_horizon':
      return 'Not in the next 3 months';
    default:
      return 'Needs a budget or income';
  }
}

/** Shown instead of the chance row at tier 0, so the missing number is explained, not hidden. */
export function probabilityLockedNote(s: Simulation): string | null {
  if (s.probability || s.verdict === 'no_budget') return null;
  const days = s.meta.unlock_in_days;
  return s.meta.tier === 0 && days
    ? `The chance of going over unlocks after ${days} more ${days === 1 ? 'day' : 'days'} of spending history.`
    : null;
}
