/** Money is integer paise everywhere; these helpers only convert at the edges. */

export const MAX_PAISE = 10_000_000_000; // ₹10 crore, matches the API's sanity bound

function groupIndian(digits: string): string {
  if (digits.length <= 3) return digits;
  const tail = digits.slice(-3);
  let head = digits.slice(0, -3);
  const groups: string[] = [];
  while (head.length > 2) {
    groups.unshift(head.slice(-2));
    head = head.slice(0, -2);
  }
  if (head) groups.unshift(head);
  return `${groups.join(',')},${tail}`;
}

type FormatOptions = {
  /** 'auto' shows paise only when non-zero (₹180 vs ₹180.50). */
  decimals?: 'auto' | 0 | 2;
  /** Prefix + for positive values (for deltas). */
  signed?: boolean;
};

/** 12345678900 → "₹1,23,45,678.00" style Indian grouping. */
export function formatINR(paise: number, { decimals = 'auto', signed = false }: FormatOptions = {}) {
  const negative = paise < 0;
  const abs = Math.abs(Math.round(paise));
  let rupees = Math.floor(abs / 100);
  let rem = abs % 100;
  let showDecimals = decimals === 2 || (decimals === 'auto' && rem !== 0);
  if (decimals === 0) {
    rupees = Math.round(abs / 100);
    rem = 0;
    showDecimals = false;
  }
  const sign = negative ? '-' : signed && abs > 0 ? '+' : '';
  const body = groupIndian(String(rupees)) + (showDecimals ? `.${String(rem).padStart(2, '0')}` : '');
  return `${sign}₹${body}`;
}

/** Short labels for charts: ₹950, ₹12.5k, ₹1.2L, ₹3.4Cr. */
export function formatCompactINR(paise: number): string {
  const rupees = Math.abs(paise) / 100;
  const sign = paise < 0 ? '-' : '';
  const trim = (n: number) => (n >= 100 ? n.toFixed(0) : n.toFixed(1).replace(/\.0$/, ''));
  if (rupees >= 1e7) return `${sign}₹${trim(rupees / 1e7)}Cr`;
  if (rupees >= 1e5) return `${sign}₹${trim(rupees / 1e5)}L`;
  if (rupees >= 1e3) return `${sign}₹${trim(rupees / 1e3)}k`;
  return `${sign}₹${Math.round(rupees)}`;
}

/**
 * Parses what a user types into an amount field → paise, or null if it isn't a valid positive
 * amount. Accepts "180", "180.5", "1,200.50", "₹ 99". Rejects more than 2 decimals.
 */
export function parseRupees(input: string): number | null {
  const cleaned = input.replace(/[₹,\s]/g, '');
  if (!/^\d+(\.\d{0,2})?$/.test(cleaned)) return null;
  const [whole, frac = ''] = cleaned.split('.');
  const paise = Number(whole) * 100 + Number(frac.padEnd(2, '0') || '0');
  if (!Number.isSafeInteger(paise) || paise <= 0 || paise > MAX_PAISE) return null;
  return paise;
}

/** Paise → editable text for an input: 18050 → "180.50", 18000 → "180". */
export function paiseToInput(paise: number): string {
  const rupees = Math.floor(paise / 100);
  const rem = paise % 100;
  return rem === 0 ? String(rupees) : `${rupees}.${String(rem).padStart(2, '0')}`;
}
