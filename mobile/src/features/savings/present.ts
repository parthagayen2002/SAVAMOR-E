/** "My savings": grouping by type and the protection summary (pure; tested in savings.test.ts). */
import type { Commitments, PlanKind, SavingsGoal, SavingsPlan } from '@/api/types';

export type GroupKey = 'stocks' | 'funds' | 'lic' | 'deposits' | 'retirement' | 'gold' | 'other';

/**
 * Fixed order = fixed colour: group i always gets chart colour i, so a group keeps its colour
 * whatever else exists. "Other" has no hue of its own (neutral), never a recycled one.
 */
export const SAVINGS_GROUPS: { key: GroupKey; label: string; emoji: string; kinds: PlanKind[]; color: number | null }[] = [
  { key: 'stocks', label: 'Stocks', emoji: '📊', kinds: ['stocks'], color: 0 },
  { key: 'funds', label: 'Mutual funds & SIP', emoji: '📈', kinds: ['sip', 'mutual_fund'], color: 1 },
  { key: 'lic', label: 'LIC', emoji: '🛡️', kinds: ['lic'], color: 2 },
  { key: 'deposits', label: 'FD & RD', emoji: '🏦', kinds: ['fd', 'rd'], color: 3 },
  { key: 'retirement', label: 'PPF & NPS', emoji: '🏛️', kinds: ['ppf', 'nps'], color: 4 },
  { key: 'gold', label: 'Gold', emoji: '🥇', kinds: ['gold'], color: 5 },
  { key: 'other', label: 'Other', emoji: '💰', kinds: ['other'], color: null },
];

export type SavingsGroup = (typeof SAVINGS_GROUPS)[number] & {
  plans: SavingsPlan[];
  putIn: number;
  thisCycle: number;
  share: number; // of all money put in, 0..1
};

export function groupOf(kind: PlanKind): GroupKey {
  return SAVINGS_GROUPS.find((g) => g.kinds.includes(kind))?.key ?? 'other';
}

/** Groups that have plans, in the fixed order, with what was put in and each one's share. */
export function groupSavings(plans: SavingsPlan[]): SavingsGroup[] {
  const total = plans.reduce((sum, p) => sum + p.put_in_paise, 0);
  return SAVINGS_GROUPS.map((g) => {
    const inGroup = plans.filter((p) => g.kinds.includes(p.kind));
    const putIn = inGroup.reduce((sum, p) => sum + p.put_in_paise, 0);
    return {
      ...g,
      plans: inGroup,
      putIn,
      thisCycle: inGroup.reduce((sum, p) => sum + p.this_cycle_paise, 0),
      share: total > 0 ? putIn / total : 0,
    };
  }).filter((g) => g.plans.length > 0);
}

/** Whole-number percentages that add up to 100 (largest remainder), for the legend. */
export function percentages(shares: number[]): number[] {
  const raw = shares.map((s) => s * 100);
  const floors = raw.map(Math.floor);
  let left = Math.round(raw.reduce((a, b) => a + b, 0)) - floors.reduce((a, b) => a + b, 0);
  const order = raw.map((r, i) => [r - Math.floor(r), i] as const).sort((a, b) => b[0] - a[0]);
  for (const [, i] of order) {
    if (left <= 0) break;
    floors[i] += 1;
    left -= 1;
  }
  return floors;
}

/** Health/term policies (bills) and life cover held in savings plans such as LIC. */
export function protection(c: Commitments | undefined, plans: SavingsPlan[]) {
  const policies = c?.insurance ?? [];
  return {
    policies: policies.length,
    insuranceCover: c?.totals.cover_paise ?? 0,
    premiumsYearly: c?.totals.insurance_yearly_paise ?? 0,
    lifeCover: plans.filter((p) => p.is_active).reduce((sum, p) => sum + (p.cover_paise ?? 0), 0),
  };
}

export function goalsSummary(goals: SavingsGoal[]) {
  const active = goals.filter((g) => g.is_active);
  return {
    count: active.length,
    saved: active.reduce((sum, g) => sum + g.saved_paise, 0),
    target: active.reduce((sum, g) => sum + g.target_paise, 0),
  };
}
