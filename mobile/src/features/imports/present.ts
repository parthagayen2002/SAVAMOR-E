/** Grouping and wording for typed shorthand and SMS/CSV/bill-photo import review. Pure and unit tested. */
import type { Draft, ExpenseCreate, ImportBatch, ImportRow } from '@/api/types';

import type { ReadingStage } from './billPhoto';

export type Section = { key: ImportRow['status']; title: string; hint: string | null; rows: ImportRow[] };

const SECTIONS: { key: ImportRow['status']; title: string; hint: string | null }[] = [
  { key: 'needs_review', title: 'Needs a look', hint: 'Add what is missing to import these.' },
  { key: 'ready', title: 'Ready to import', hint: null },
  { key: 'duplicate', title: 'Possible duplicates', hint: 'These look like expenses you already have.' },
  { key: 'imported', title: 'Imported', hint: null },
  { key: 'skipped', title: 'Not imported', hint: 'Not expenses (or skipped). Tap one to import it anyway.' },
];

export function rowSections(batch: ImportBatch): Section[] {
  return SECTIONS.map((s) => ({ ...s, rows: batch.rows.filter((r) => r.status === s.key) })).filter(
    (s) => s.rows.length > 0,
  );
}

export function confirmLabel(batch: ImportBatch): string {
  const n = batch.counts.ready ?? 0;
  if (n === 0) return batch.status === 'confirmed' ? 'All done' : 'Nothing ready to import';
  return `Import ${n} ${n === 1 ? 'expense' : 'expenses'}`;
}

export function rowTitle(row: ImportRow): string {
  if (row.merchant) return row.merchant;
  if (row.kind === 'debit') return 'Unknown shop';
  const text = row.raw_text.replace(/\s+/g, ' ').trim();
  return text.length > 48 ? `${text.slice(0, 47)}…` : text;
}

/** A small note under the category so the user knows how sure it is. */
export function categoryHint(source: ImportRow['category_source'] | Draft['category_source']): string | null {
  return { rule: 'Your usual', guess: 'Guessed', none: 'Pick a category', user: null }[source];
}

export function batchTitle(batch: Pick<ImportBatch, 'source' | 'filename'>): string {
  if (batch.source === 'csv') return batch.filename ?? 'Bank statement';
  return batch.source === 'bill' ? 'Bill photo' : 'Pasted SMS';
}

// ---------- bill photo ----------

export const BILL_NO_TEXT = 'No writing was found in that photo. Try again with the whole bill in good light.';
export const BILL_READ_FAILED =
  "Couldn't read that photo. The first scan needs the internet to get the reader: check it and try again.";

/** The line under the bill card's buttons while the phone reads a photo. */
export function billStatus(stage: ReadingStage | null): string | null {
  if (!stage) return null;
  return stage.stage === 'preparing'
    ? 'Getting the reader ready…'
    : `Reading the bill… ${Math.round(stage.progress * 100)}%`;
}

// ---------- typed shorthand ----------

export type EditableDraft = Draft & { key: string; removed?: boolean };

/** Drafts that can be saved, as expenses; drafts missing an amount or category are left out. */
export function draftsToSave(drafts: EditableDraft[]): ExpenseCreate[] {
  return drafts
    .filter((d) => !d.removed && d.amount_paise !== null && d.category_id !== null)
    .map((d) => ({
      amount_paise: d.amount_paise!,
      category_id: d.category_id!,
      merchant: d.merchant,
      note: d.note,
      spent_on: d.spent_on,
      tags: [],
      kind: 'variable' as const,
    }));
}

export function draftsBlocked(drafts: EditableDraft[]): number {
  return drafts.filter((d) => !d.removed && (d.amount_paise === null || d.category_id === null)).length;
}
