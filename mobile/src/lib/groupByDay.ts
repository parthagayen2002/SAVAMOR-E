import type { Expense } from '@/api/types';

export type DaySection = { day: string; total: number; data: Expense[] };

/** Expenses arrive newest-first; group consecutive rows by their server-provided local_date. */
export function groupByDay(expenses: Expense[]): DaySection[] {
  const sections: DaySection[] = [];
  for (const e of expenses) {
    const last = sections[sections.length - 1];
    if (last && last.day === e.local_date) {
      last.data.push(e);
      last.total += e.amount_paise;
    } else {
      sections.push({ day: e.local_date, total: e.amount_paise, data: [e] });
    }
  }
  return sections;
}
