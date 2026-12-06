/** Heatmap levels, legend and calendar layout (pure; tested in heatmap.test.ts). */
import type { CalendarDay, HeatCell } from '@/api/types';
import { formatINR } from '@/lib/money';

export const LEVELS = 4; // 1..4 above "nothing"
export const WEEKDAYS_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const WEEKDAYS_LETTER = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const WEEKDAYS_LONG = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/**
 * Cut points between levels, from the non-zero values: quartiles, so each level holds about a
 * quarter of the spending days/slots. One huge day can't wash everything else out (it would with
 * "fraction of the maximum").
 */
export function thresholds(values: number[]): number[] {
  const sorted = values.filter((v) => v > 0).sort((a, b) => a - b);
  if (sorted.length === 0) return [];
  const q = (p: number) => sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))];
  return [q(0.25), q(0.5), q(0.75)];
}

/** 0 = nothing; 1..4 by which quarter the amount falls in. */
export function levelOf(value: number, cuts: number[]): number {
  if (value <= 0) return 0;
  return 1 + cuts.filter((c) => value > c).length;
}

/** Legend text per level, e.g. ["₹0", "up to ₹120", "₹120–₹300", …]. */
export function legendRanges(cuts: number[], max: number): string[] {
  const r = (p: number) => formatINR(p, { decimals: 0 });
  if (cuts.length === 0) return ['₹0'];
  const [a, b, c] = cuts;
  return ['₹0', `up to ${r(a)}`, `${r(a)}–${r(b)}`, `${r(b)}–${r(c)}`, `${r(c)}–${r(max)}`];
}

/** A face per level, 0 = nothing spent … 4 = way over. */
export const FACES = ['😎', '😄', '🙂', '😬', '😱'] as const;
const FACE_WORDS = [
  'nothing spent',
  'well under your daily budget',
  'within your daily budget',
  'a bit over your daily budget',
  'way over your daily budget',
];

/**
 * Which face a day gets. Against the cycle's daily budget when it has one: up to half of it,
 * up to all of it, up to 1½ times it, more. Without a budget, by the quarter levels above.
 */
export function faceLevel(total: number, dailyBudget: number | null | undefined, cuts: number[]): number {
  if (total <= 0) return 0;
  if (dailyBudget == null) return levelOf(total, cuts);
  if (dailyBudget <= 0) return 4;
  const r = total / dailyBudget;
  return r <= 0.5 ? 1 : r <= 1 ? 2 : r <= 1.5 ? 3 : 4;
}

/** One entry of the Days key: a face, the rupees it stands for, and its words for screen readers. */
export type FaceKeyEntry = { level: number; range: string; words: string | null };

/**
 * The Days key, e.g. ₹0 · up to ₹400 · ₹400–₹800 · ₹800–₹1,200 · over ₹1,200 for an ₹800 day.
 * When bills leave no daily budget (0), any spending is way over, so only two faces can show.
 * Without a budget, the quarter ranges of the Hours key.
 */
export function faceKey(dailyBudget: number | null | undefined, cuts: number[], max: number): FaceKeyEntry[] {
  if (dailyBudget == null) return legendRanges(cuts, max).map((range, level) => ({ level, range, words: null }));
  if (dailyBudget <= 0) {
    return [
      { level: 0, range: '₹0', words: FACE_WORDS[0] },
      { level: 4, range: 'any spending', words: FACE_WORDS[4] },
    ];
  }
  const r = (p: number) => formatINR(p, { decimals: 0 });
  const [half, full, more] = [dailyBudget / 2, dailyBudget, dailyBudget * 1.5];
  const ranges = ['₹0', `up to ${r(half)}`, `${r(half)}–${r(full)}`, `${r(full)}–${r(more)}`, `over ${r(more)}`];
  return ranges.map((range, level) => ({ level, range, words: FACE_WORDS[level] }));
}

/** Words for a face, for screen readers; only when it is measured against a budget. */
export function faceWords(level: number, dailyBudget: number | null | undefined): string | null {
  return dailyBudget == null ? null : FACE_WORDS[level];
}

export function hourShort(hour: number): string {
  const h = hour % 12 || 12;
  return `${h}${hour < 12 ? 'a' : 'p'}`;
}

function hourLong(hour: number): string {
  const h = hour % 12 || 12;
  return `${h} ${hour < 12 ? 'am' : 'pm'}`;
}

export function cellLabel(weekday: number, hour: number, cell: HeatCell | undefined): string {
  const slot = `${WEEKDAYS_LONG[weekday]} ${hourLong(hour)}–${hourLong((hour + 1) % 24)}`;
  if (!cell) return `${slot}: nothing spent`;
  const times = cell.count === 1 ? '1 purchase' : `${cell.count} purchases`;
  return `${slot}: ${formatINR(cell.total_paise, { decimals: 0 })} · ${times}`;
}

/** Grid lookup by "weekday-hour". */
export function cellMap(cells: HeatCell[]): Map<string, HeatCell> {
  return new Map(cells.map((c) => [`${c.weekday}-${c.hour}`, c]));
}

/** Which cell a touch at (x, y) inside a grid of `cols` × `rows` cells lands on; null if unknown. */
export function cellAt(x: number, y: number, width: number, height: number, cols = 24, rows = 7) {
  if (![x, y, width, height].every(Number.isFinite) || width <= 0 || height <= 0) return null;
  const col = Math.min(cols - 1, Math.max(0, Math.floor((x / width) * cols)));
  const row = Math.min(rows - 1, Math.max(0, Math.floor((y / height) * rows)));
  return { weekday: row, hour: col };
}

/** Monday-first weeks for the calendar; `null` pads the first and last week. */
export function calendarWeeks(days: CalendarDay[]): (CalendarDay | null)[][] {
  if (days.length === 0) return [];
  const [y, m, d] = days[0].date.split('-').map(Number);
  const lead = (new Date(y, m - 1, d).getDay() + 6) % 7; // Mon = 0
  const cells: (CalendarDay | null)[] = [...Array(lead).fill(null), ...days];
  while (cells.length % 7) cells.push(null);
  const weeks = [];
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
  return weeks;
}

export function dayNumber(iso: string): number {
  return Number(iso.slice(8, 10));
}

export function dayLabel(day: CalendarDay): string {
  const [y, m, d] = day.date.split('-').map(Number);
  const wd = WEEKDAYS_SHORT[(new Date(y, m - 1, d).getDay() + 6) % 7];
  const date = `${wd} ${d} ${MONTHS[m - 1]}`;
  if (day.future) return `${date}: still to come`;
  if (day.count === 0) return `${date}: no spending 🎉`;
  const times = day.count === 1 ? '1 purchase' : `${day.count} purchases`;
  return `${date}: ${formatINR(day.total_paise, { decimals: 0 })} · ${times}`;
}

export function cycleTitle(start: string, end: string): string {
  const [, sm, sd] = start.split('-').map(Number);
  const [ey, em, ed] = end.split('-').map(Number);
  return `${sd} ${MONTHS[sm - 1]} – ${ed} ${MONTHS[em - 1]} ${ey}`;
}
