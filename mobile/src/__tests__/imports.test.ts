import type { ImportBatch, ImportRow } from '@/api/types';
import {
  BILL_NO_TEXT,
  batchTitle,
  billStatus,
  categoryHint,
  confirmLabel,
  draftsBlocked,
  draftsToSave,
  rowSections,
  rowTitle,
  type EditableDraft,
} from '@/features/imports/present';

function row(overrides: Partial<ImportRow>): ImportRow {
  return {
    id: Math.random().toString(36),
    position: 0,
    raw_text: 'Sent Rs.250.00 From HDFC Bank A/C *1234 To SWIGGY On 05/11/26',
    kind: 'debit',
    reason: null,
    explanation: null,
    amount_paise: 25_000,
    spent_on: '2026-11-05',
    merchant: 'Swiggy',
    account: '1234',
    reference: '631012345678',
    category_id: 'food',
    category_name: 'Food',
    category_source: 'guess',
    confidence: 1,
    status: 'ready',
    duplicate_of_expense_id: null,
    expense_id: null,
    ...overrides,
  };
}

function batch(rows: ImportRow[], status: ImportBatch['status'] = 'open'): ImportBatch {
  const counts: Record<string, number> = { ready: 0, needs_review: 0, duplicate: 0, skipped: 0, imported: 0 };
  rows.forEach((r) => (counts[r.status] += 1));
  return { id: 'b', source: 'sms', filename: null, status, created_at: '2026-11-06T06:30:00Z', counts, rows };
}

test('sections: what needs attention first, empty groups hidden', () => {
  const b = batch([
    row({ status: 'ready' }),
    row({ status: 'skipped', kind: 'not_transaction', reason: 'otp' }),
    row({ status: 'needs_review', amount_paise: null }),
    row({ status: 'duplicate' }),
  ]);
  expect(rowSections(b).map((s) => [s.key, s.rows.length])).toEqual([
    ['needs_review', 1],
    ['ready', 1],
    ['duplicate', 1],
    ['skipped', 1],
  ]);
});

test('confirm button label', () => {
  expect(confirmLabel(batch([row({}), row({})]))).toBe('Import 2 expenses');
  expect(confirmLabel(batch([row({})]))).toBe('Import 1 expense');
  expect(confirmLabel(batch([row({ status: 'skipped' })]))).toBe('Nothing ready to import');
  expect(confirmLabel(batch([row({ status: 'imported' })], 'confirmed'))).toBe('All done');
});

test('row titles fall back sensibly', () => {
  expect(rowTitle(row({}))).toBe('Swiggy');
  expect(rowTitle(row({ merchant: null }))).toBe('Unknown shop');
  const otp = rowTitle(row({ merchant: null, kind: 'not_transaction', raw_text: '123456 is your OTP for txn of INR 1,299.00 at AMAZON on HDFC Bank card 5678.' }));
  expect(otp).toBe('123456 is your OTP for txn of INR 1,299.00 at A…');
});

test('category hints and batch titles', () => {
  expect([categoryHint('rule'), categoryHint('guess'), categoryHint('none'), categoryHint('user')]).toEqual([
    'Your usual',
    'Guessed',
    'Pick a category',
    null,
  ]);
  expect(batchTitle({ source: 'sms', filename: null })).toBe('Pasted SMS');
  expect(batchTitle({ source: 'csv', filename: 'nov.csv' })).toBe('nov.csv');
  expect(batchTitle({ source: 'csv', filename: null })).toBe('Bank statement');
  expect(batchTitle({ source: 'bill', filename: null })).toBe('Bill photo');
});

test('bill photo: what the card says while it reads, and when it finds nothing', () => {
  expect(billStatus(null)).toBeNull();
  expect(billStatus({ stage: 'preparing', progress: 0 })).toBe('Getting the reader ready…');
  expect(billStatus({ stage: 'reading', progress: 0.374 })).toBe('Reading the bill… 37%');
  expect(BILL_NO_TEXT).toBe('No writing was found in that photo. Try again with the whole bill in good light.');
});

function draft(overrides: Partial<EditableDraft>): EditableDraft {
  return {
    key: Math.random().toString(36),
    text: 'chai 20',
    amount_paise: 2_000,
    spent_on: '2026-11-06',
    merchant: null,
    note: 'chai',
    category_id: 'food',
    category_name: 'Food',
    category_source: 'guess',
    confidence: 1,
    problems: [],
    ...overrides,
  };
}

test('only complete, kept drafts are saved', () => {
  const drafts = [
    draft({}),
    draft({ text: 'netflix', amount_paise: null, problems: ['No amount found.'] }),
    draft({ text: 'gift 300', amount_paise: 30_000, category_id: null }),
    draft({ text: 'auto 80', amount_paise: 8_000, removed: true }),
    draft({ text: 'lunch 150 at canteen', amount_paise: 15_000, merchant: 'Canteen', note: 'lunch', spent_on: '2026-11-05' }),
  ];
  expect(draftsToSave(drafts)).toEqual([
    { amount_paise: 2_000, category_id: 'food', merchant: null, note: 'chai', spent_on: '2026-11-06', tags: [], kind: 'variable' },
    { amount_paise: 15_000, category_id: 'food', merchant: 'Canteen', note: 'lunch', spent_on: '2026-11-05', tags: [], kind: 'variable' },
  ]);
  expect(draftsBlocked(drafts)).toBe(2);
});
