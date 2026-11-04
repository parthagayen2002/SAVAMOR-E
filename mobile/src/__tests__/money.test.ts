import { formatCompactINR, formatINR, paiseToInput, parseRupees } from '@/lib/money';

describe('formatINR', () => {
  it.each([
    [0, '₹0'],
    [18000, '₹180'],
    [18050, '₹180.50'],
    [100_000, '₹1,000'],
    [10_000_000, '₹1,00,000'],
    [12_345_678_900, '₹12,34,56,789'],
    [-150_050, '-₹1,500.50'],
  ])('%i paise → %s (Indian grouping, paise only when non-zero)', (paise, text) => {
    expect(formatINR(paise)).toBe(text);
  });

  it('supports fixed decimals and signs', () => {
    expect(formatINR(18000, { decimals: 2 })).toBe('₹180.00');
    expect(formatINR(18050, { decimals: 0 })).toBe('₹181');
    expect(formatINR(500, { signed: true })).toBe('+₹5');
    expect(formatINR(0, { signed: true })).toBe('₹0');
  });
});

describe('parseRupees', () => {
  it.each([
    ['180', 18000],
    ['180.5', 18050],
    ['180.05', 18005],
    ['1,200.50', 120050],
    ['₹ 99', 9900],
    ['0.01', 1],
    ['.5', null],
    ['', null],
    ['0', null],
    ['-5', null],
    ['12.345', null],
    ['abc', null],
    ['100000001', null], // over ₹10 crore
  ])('%p → %p', (input, paise) => {
    expect(parseRupees(input)).toBe(paise);
  });

  it('round-trips with paiseToInput', () => {
    for (const paise of [1, 99, 100, 18050, 123456789]) {
      expect(parseRupees(paiseToInput(paise))).toBe(paise);
    }
  });
});

it('formats compact chart labels', () => {
  expect(formatCompactINR(95_000)).toBe('₹950');
  expect(formatCompactINR(1_250_000)).toBe('₹12.5k');
  expect(formatCompactINR(12_000_000)).toBe('₹1.2L');
  expect(formatCompactINR(3_400_000_000)).toBe('₹3.4Cr');
});
