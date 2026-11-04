import type { CategorySpend } from '@/api/types';

export type BudgetSegment = {
  key: string;
  label: string;
  spentPaise: number;
  /** Fraction of the bar's full width, 0..1. */
  width: number;
  overLimit: boolean;
};

export type BudgetBar = {
  segments: BudgetSegment[];
  /** Unspent budget as a fraction of the bar (0 when over budget). */
  remainingWidth: number;
  remainingPaise: number;
  overPaise: number;
  totalSpentPaise: number;
};

/**
 * Splits one horizontal bar into per-category segments. The bar's full width is the budget, or
 * total spending when that is larger (so an overspent bar is full and the overflow is reported
 * separately). The biggest `maxSegments - 1` categories get their own segment; the rest are merged
 * into "Other" so the bar stays readable on a phone.
 */
export function budgetSegments(categories: CategorySpend[], budgetPaise: number, maxSegments = 5): BudgetBar {
  const spending = categories.filter((c) => c.spent_paise > 0).sort((a, b) => b.spent_paise - a.spent_paise);
  const totalSpentPaise = spending.reduce((sum, c) => sum + c.spent_paise, 0);
  const scale = Math.max(budgetPaise, totalSpentPaise, 1);

  const head = spending.length > maxSegments ? spending.slice(0, maxSegments - 1) : spending;
  const tail = spending.slice(head.length);
  const segments: BudgetSegment[] = head.map((c) => ({
    key: c.category_id,
    label: c.name,
    spentPaise: c.spent_paise,
    width: c.spent_paise / scale,
    overLimit: c.over_limit,
  }));
  if (tail.length) {
    const otherPaise = tail.reduce((sum, c) => sum + c.spent_paise, 0);
    segments.push({
      key: 'other',
      label: `Other (${tail.length})`,
      spentPaise: otherPaise,
      width: otherPaise / scale,
      overLimit: tail.some((c) => c.over_limit),
    });
  }

  const remainingPaise = Math.max(0, budgetPaise - totalSpentPaise);
  return {
    segments,
    remainingWidth: remainingPaise / scale,
    remainingPaise,
    overPaise: Math.max(0, totalSpentPaise - budgetPaise),
    totalSpentPaise,
  };
}
