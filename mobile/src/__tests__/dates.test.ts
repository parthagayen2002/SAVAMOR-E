import type { Expense } from '@/api/types';
import { addDays, cycleDays, formatDayHeader, formatTime, fromISODate, ordinal, amountForPeriod, switchBudgetPeriod, toISODate } from '@/lib/dates';
import { groupByDay } from '@/lib/groupByDay';

it('round-trips ISO dates without UTC shifts', () => {
  expect(toISODate(fromISODate('2026-03-01'))).toBe('2026-03-01');
  expect(addDays('2026-03-01', -1)).toBe('2026-02-28');
  expect(addDays('2028-02-28', 1)).toBe('2028-02-29');
});

it('labels section headers', () => {
  expect(formatDayHeader('2026-11-04', '2026-11-04')).toBe('Today');
  expect(formatDayHeader('2026-11-03', '2026-11-04')).toBe('Yesterday');
  expect(formatDayHeader('2026-11-02', '2026-11-04')).toBe('Mon, 2 Nov');
  expect(formatDayHeader('2025-12-31', '2026-01-02')).toBe('Wed, 31 Dec 2025');
});

it('formats 12-hour times', () => {
  const at = (h: number, m: number) => new Date(2026, 10, 4, h, m).toISOString();
  expect(formatTime(at(0, 5))).toBe('12:05 am');
  expect(formatTime(at(12, 0))).toBe('12:00 pm');
  expect(formatTime(at(21, 30))).toBe('9:30 pm');
});

it('makes ordinals', () => {
  expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 31].map(ordinal)).toEqual([
    '1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '31st',
  ]);
});

it('groups newest-first expenses into day sections with totals', () => {
  const e = (id: string, day: string, amount: number) =>
    ({ id, local_date: day, amount_paise: amount }) as Expense;
  const sections = groupByDay([e('a', '2026-11-04', 100), e('b', '2026-11-04', 50), e('c', '2026-11-02', 7)]);
  expect(sections.map((s) => [s.day, s.total, s.data.map((x) => x.id)])).toEqual([
    ['2026-11-04', 150, ['a', 'b']],
    ['2026-11-02', 7, ['c']],
  ]);
  expect(groupByDay([])).toEqual([]);
});

it('counts the days of the current cycle the way the server does', () => {
  expect(cycleDays(1, new Date(2026, 11, 6))).toBe(31); // 1–31 Dec
  expect(cycleDays(15, new Date(2026, 11, 6))).toBe(30); // 15 Nov – 14 Dec
  expect(cycleDays(31, new Date(2027, 1, 10))).toBe(28); // 31 Jan – 27 Feb (28 Feb is the next start)
  expect(cycleDays(30, new Date(2028, 1, 29))).toBe(30); // leap year: 29 Feb – 29 Mar
});

it('restates a budget when the Per month / Per day switch flips', () => {
  expect(switchBudgetPeriod(1_500_000, 'day', 31)).toBe(48_400); // ₹15,000 a month → ₹484 a day
  expect(switchBudgetPeriod(48_400, 'month', 31)).toBe(1_500_400); // ₹484 a day → ₹15,004 a month
  expect(switchBudgetPeriod(1_000, 'day', 30)).toBe(100); // never below ₹1 a day
});

it('gives back what was typed when the switch flips back, so a look at Per day changes nothing', () => {
  const typed = { period: 'month' as const, amount: '15000' };
  expect(amountForPeriod(typed, 'day', 31)).toBe('484');
  expect(amountForPeriod(typed, 'month', 31)).toBe('15000'); // not 15004
  expect(amountForPeriod({ period: 'day', amount: '500' }, 'month', 31)).toBe('15500');
  expect(amountForPeriod({ period: 'month', amount: '' }, 'day', 31)).toBe('');
});
