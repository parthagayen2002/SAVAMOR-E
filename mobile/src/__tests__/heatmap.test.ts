import type { CalendarDay, HeatCell } from '@/api/types';
import {
  calendarWeeks,
  cellAt,
  cellLabel,
  cellMap,
  cycleTitle,
  dayLabel,
  hourShort,
  legendRanges,
  levelOf,
  thresholds,
} from '@/features/heatmap/present';
import { heatRamps, heatText } from '@/theme/tokens';

test('levels come from quartiles of the non-zero values, so one huge day cannot wash out the rest', () => {
  const values = [0, 100, 200, 300, 400, 500, 600, 700, 800, 100_000];
  const cuts = thresholds(values);
  expect(cuts).toEqual([300, 500, 700]);
  expect(values.map((v) => levelOf(v, cuts))).toEqual([0, 1, 1, 1, 2, 2, 3, 3, 4, 4]);
  expect(thresholds([0, 0])).toEqual([]);
  expect(levelOf(5, [])).toBe(1);
});

test('legend ranges', () => {
  expect(legendRanges([30_000, 50_000, 70_000], 1_000_000)).toEqual([
    '₹0',
    'up to ₹300',
    '₹300–₹500',
    '₹500–₹700',
    '₹700–₹10,000',
  ]);
  expect(legendRanges([], 0)).toEqual(['₹0']);
});

test('ramps have five levels and a text colour for each, in both themes', () => {
  for (const scheme of ['light', 'dark'] as const) {
    expect(heatRamps[scheme]).toHaveLength(5);
    expect(heatText[scheme]).toHaveLength(5);
  }
});

test('touch position → cell', () => {
  expect(cellAt(0, 0, 240, 70)).toEqual({ weekday: 0, hour: 0 });
  expect(cellAt(239, 69, 240, 70)).toEqual({ weekday: 6, hour: 23 });
  expect(cellAt(105, 35, 240, 70)).toEqual({ weekday: 3, hour: 10 });
  expect(cellAt(-5, 500, 240, 70)).toEqual({ weekday: 6, hour: 0 }); // clamped
  expect(cellAt(Number.NaN, 10, 240, 70)).toBeNull();
  expect(cellAt(10, 10, 0, 70)).toBeNull();
});

test('cell labels', () => {
  const cells: HeatCell[] = [{ weekday: 4, hour: 19, total_paise: 40_000, count: 1 }];
  const map = cellMap(cells);
  expect(cellLabel(4, 19, map.get('4-19'))).toBe('Friday 7 pm–8 pm: ₹400 · 1 purchase');
  expect(cellLabel(0, 11, map.get('0-11'))).toBe('Monday 11 am–12 pm: nothing spent');
  expect([0, 6, 12, 18].map(hourShort)).toEqual(['12a', '6a', '12p', '6p']);
});

function day(date: string, overrides: Partial<CalendarDay> = {}): CalendarDay {
  return { date, total_paise: 0, count: 0, future: false, ...overrides };
}

test('calendar weeks start on Monday and are padded', () => {
  // 1 Nov 2026 is a Sunday
  const days = Array.from({ length: 30 }, (_, i) => day(`2026-11-${String(i + 1).padStart(2, '0')}`));
  const weeks = calendarWeeks(days);
  expect(weeks).toHaveLength(6);
  expect(weeks.every((w) => w.length === 7)).toBe(true);
  expect(weeks[0].slice(0, 6)).toEqual([null, null, null, null, null, null]);
  expect(weeks[0][6]?.date).toBe('2026-11-01');
  expect(weeks[5][0]?.date).toBe('2026-11-30');
  expect(weeks[5].slice(1)).toEqual([null, null, null, null, null, null]);
  expect(calendarWeeks([])).toEqual([]);
});

test('day labels and the cycle title', () => {
  expect(dayLabel(day('2026-11-03', { total_paise: 50_000, count: 2 }))).toBe('Tue 3 Nov: ₹500 · 2 purchases');
  expect(dayLabel(day('2026-11-01'))).toBe('Sun 1 Nov: no spending 🎉');
  expect(dayLabel(day('2026-11-20', { future: true }))).toBe('Fri 20 Nov: still to come');
  expect(cycleTitle('2026-10-25', '2026-11-24')).toBe('25 Oct – 24 Nov 2026');
});
