import type { CategorySpend } from '@/api/types';
import { budgetSegments } from '@/features/home/budgetSegments';

function cat(name: string, spent: number, overLimit = false): CategorySpend {
  return {
    category_id: name.toLowerCase(),
    name,
    icon: null,
    color: null,
    spent_paise: spent,
    count: 1,
    limit_paise: null,
    percent_of_limit: null,
    share_of_spent: 0,
    over_limit: overLimit,
  };
}

const widthSum = (bar: ReturnType<typeof budgetSegments>) =>
  bar.segments.reduce((s, x) => s + x.width, 0) + bar.remainingWidth;

it('scales segments to the budget and fills the rest with "left"', () => {
  const bar = budgetSegments([cat('Food', 3000_00), cat('Transport', 1000_00)], 10000_00);
  expect(bar.segments.map((s) => [s.label, s.width])).toEqual([
    ['Food', 0.3],
    ['Transport', 0.1],
  ]);
  expect(bar.remainingWidth).toBeCloseTo(0.6);
  expect(bar.remainingPaise).toBe(6000_00);
  expect(bar.overPaise).toBe(0);
  expect(widthSum(bar)).toBeCloseTo(1);
});

it('sorts by amount and merges the tail into "Other"', () => {
  const cats = [cat('A', 100), cat('B', 600), cat('C', 300), cat('D', 200), cat('E', 500), cat('F', 400)];
  const bar = budgetSegments(cats, 10_000, 4);
  expect(bar.segments.map((s) => s.label)).toEqual(['B', 'E', 'F', 'Other (3)']);
  expect(bar.segments[3].spentPaise).toBe(600); // C + D + A
});

it('does not create "Other" when everything fits', () => {
  const bar = budgetSegments([cat('A', 1), cat('B', 2), cat('C', 3)], 100, 3);
  expect(bar.segments.map((s) => s.label)).toEqual(['C', 'B', 'A']);
});

it('fills the whole bar and reports the overflow when over budget', () => {
  const bar = budgetSegments([cat('Food', 8000), cat('Shopping', 4000, true)], 10_000);
  expect(widthSum(bar)).toBeCloseTo(1);
  expect(bar.remainingWidth).toBe(0);
  expect(bar.overPaise).toBe(2000);
  expect(bar.segments[1].overLimit).toBe(true);
});

it('handles no spending and a zero budget without dividing by zero', () => {
  expect(budgetSegments([cat('Food', 0)], 5000)).toMatchObject({ segments: [], remainingWidth: 1 });
  expect(budgetSegments([], 0)).toMatchObject({ segments: [], remainingWidth: 0, overPaise: 0 });
});
