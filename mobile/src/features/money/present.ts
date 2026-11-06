/** EMIs, insurance and savings: wording and small calculations (pure; tested in money.test.ts). */
import type { Commitments, Emi, Insurance, PlanKind, SavingsOverview, SavingsPlan } from '@/api/types';
import { formatShortDate, toISODate } from '@/lib/dates';
import { formatINR } from '@/lib/money';

const rupees = (p: number) => formatINR(p, { decimals: 0 });

function clampedDay(year: number, month: number, day: number): Date {
  const last = new Date(year, month + 1, 0).getDate();
  return new Date(year, month, Math.min(day, last));
}

/**
 * Date of the last EMI, from "N EMIs left" and the due day. The first one left is the next due
 * date from today (today counts), then one per month.
 */
export function lastEmiDate(today: string, dueDay: number, left: number): string {
  const [y, m, d] = today.split('-').map(Number);
  let first = clampedDay(y, m - 1, dueDay);
  if (first.getDate() < d) first = clampedDay(y, m, dueDay);
  return toISODate(clampedDay(first.getFullYear(), first.getMonth() + left - 1, dueDay));
}

/** Next date with this day and month, from today (today counts). */
export function nextYearly(today: string, dueDay: number, dueMonth: number): string {
  const [y, m, d] = today.split('-').map(Number);
  const thisYear = clampedDay(y, dueMonth - 1, dueDay);
  const passed = dueMonth < m || (dueMonth === m && thisYear.getDate() < d);
  return toISODate(passed ? clampedDay(y + 1, dueMonth - 1, dueDay) : thisYear);
}

export function emiLine(e: Emi): string {
  if (e.left === 0) return 'All EMIs paid 🎉';
  const left = e.left === 1 ? '1 EMI left' : `${e.left} EMIs left`;
  return `${left} · ${rupees(e.left_paise)} to pay · last on ${formatShortDate(e.last_due!)}`;
}

/** 0..1 when the loan's total is known, else null (no bar). */
export function emiProgress(e: Emi): number | null {
  if (e.total === null || e.done === null || e.total === 0) return null;
  return e.done / e.total;
}

export function insuranceLine(i: Insurance): string {
  const premium = i.frequency === 'yearly' ? `${rupees(i.premium_paise)} a year` : `${rupees(i.premium_paise)} a month`;
  return i.next_due ? `${premium} · next ${formatShortDate(i.next_due)}` : premium;
}

/** "Each month": EMIs + insurance (spread) + regular savings, from both endpoints. */
export function monthlyMap(c: Commitments | undefined, s: SavingsOverview | undefined) {
  const emis = c?.totals.emi_monthly_paise ?? 0;
  const insurance = c?.totals.insurance_monthly_paise ?? 0;
  const savings = s?.totals.regular_monthly_paise ?? 0;
  return { emis, insurance, savings, total: emis + insurance + savings };
}

export const PLAN_KINDS: { value: PlanKind; label: string; emoji: string }[] = [
  { value: 'sip', label: 'SIP', emoji: '📈' },
  { value: 'mutual_fund', label: 'Mutual fund', emoji: '🧺' },
  { value: 'stocks', label: 'Stocks', emoji: '📊' },
  { value: 'lic', label: 'LIC', emoji: '🛡️' },
  { value: 'fd', label: 'FD', emoji: '🏦' },
  { value: 'rd', label: 'RD', emoji: '🪙' },
  { value: 'ppf', label: 'PPF', emoji: '🏛️' },
  { value: 'nps', label: 'NPS', emoji: '👵' },
  { value: 'gold', label: 'Gold', emoji: '🥇' },
  { value: 'other', label: 'Other', emoji: '💰' },
];

export function kindInfo(kind: PlanKind) {
  return PLAN_KINDS.find((k) => k.value === kind) ?? PLAN_KINDS[PLAN_KINDS.length - 1];
}

export function planLine(p: SavingsPlan): string {
  const parts: string[] = [];
  if (p.amount_paise && p.frequency) parts.push(`${rupees(p.amount_paise)} ${p.frequency === 'monthly' ? 'a month' : 'a year'}`);
  parts.push(`${rupees(p.put_in_paise)} put in`);
  return parts.join(' · ');
}

/** "Value you entered: ₹11,000 (+₹1,000)", only when the user typed a value. */
export function valueLine(p: SavingsPlan): string | null {
  if (p.current_value_paise === null || p.value_change_paise === null) return null;
  const sign = p.value_change_paise >= 0 ? '+' : '−';
  const change = `${sign}${rupees(Math.abs(p.value_change_paise))}`;
  const asOf = p.value_as_of ? ` on ${formatShortDate(p.value_as_of)}` : '';
  return `Value you entered${asOf}: ${rupees(p.current_value_paise)} (${change})`;
}

export function dueLabel(status: SavingsPlan['due_this_cycle'][number]['status']): string {
  return { saved: 'Saved ✓', upcoming: 'Due', not_marked: 'Not marked yet' }[status];
}

export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
