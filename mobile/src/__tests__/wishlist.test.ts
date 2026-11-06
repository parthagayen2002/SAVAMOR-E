import type { WishlistItem } from '@/api/types';
import {
  coolingProgress,
  countdownLabel,
  fitBadge,
  fitTone,
  savedLine,
  shouldOfferWishlist,
  simulatorItemName,
  wishlistSections,
} from '@/features/wishlist/present';

function item(overrides: Partial<WishlistItem>): WishlistItem {
  return {
    id: Math.random().toString(36),
    name: 'Headphones',
    price_paise: 249_900,
    category_id: null,
    category_name: null,
    note: null,
    origin: 'manual',
    state: 'cooling',
    hours_left: 48,
    created_at: '2026-11-04T06:30:00Z',
    cooling_until: '2026-11-06T06:30:00Z',
    decided_at: null,
    expense_id: null,
    fit: null,
    ...overrides,
  };
}

test('sections: decide first, then cooling, then decided; empty ones hidden', () => {
  const s = wishlistSections([
    item({ state: 'dropped' }),
    item({ state: 'cooling' }),
    item({ state: 'ready' }),
    item({ state: 'bought' }),
  ]);
  expect(s.map((x) => [x.key, x.items.length])).toEqual([
    ['ready', 1],
    ['cooling', 1],
    ['decided', 2],
  ]);
  expect(wishlistSections([item({ state: 'cooling' })]).map((x) => x.key)).toEqual(['cooling']);
});

test('cooling progress follows the item’s own window', () => {
  const it = item({});
  expect(coolingProgress(it, new Date('2026-11-04T06:30:00Z'))).toBe(0);
  expect(coolingProgress(it, new Date('2026-11-05T06:30:00Z'))).toBeCloseTo(0.5);
  expect(coolingProgress(it, new Date('2026-11-09T00:00:00Z'))).toBe(1);
  expect(coolingProgress(item({ state: 'ready' }), new Date('2026-11-04T06:30:00Z'))).toBe(1);
});

test('countdown wording', () => {
  expect(countdownLabel(31)).toBe('Unlocks in 31 h');
  expect(countdownLabel(1)).toBe('Unlocks within the hour');
  expect(countdownLabel(null)).toBe('Wait is over');
});

test('saved by waiting counts only what was skipped', () => {
  const base = { cooling: 1, ready: 0, bought: 1, bought_paise: 100_000 };
  expect(savedLine({ ...base, dropped: 0, dropped_paise: 0 })).toBeNull();
  expect(savedLine({ ...base, dropped: 1, dropped_paise: 300_000 })).toBe(
    '₹3,000 not spent: 1 item you decided to skip after waiting.',
  );
  expect(savedLine({ ...base, dropped: 2, dropped_paise: 450_000 })).toContain('2 items');
});

test('fit badges and tones', () => {
  expect([fitBadge('fits_now'), fitTone('fits_now')]).toEqual(['Fits now', 'ok']);
  expect([fitBadge('fits_later'), fitTone('fits_later')]).toEqual(['Fits later', 'warn']);
  expect([fitBadge('not_within_horizon'), fitTone('not_within_horizon')]).toEqual(['Not in 3 months', 'danger']);
  expect([fitBadge('already_short'), fitTone('already_short')]).toEqual(["Doesn't fit", 'danger']);
  expect([fitBadge('no_plan'), fitTone('no_plan')]).toEqual(['Needs a budget', 'neutral']);
});

test('the Simulator offers the wishlist only when it is tight or over', () => {
  expect(shouldOfferWishlist({ verdict: 'tight' })).toBe(true);
  expect(shouldOfferWishlist({ verdict: 'over_budget' })).toBe(true);
  expect(shouldOfferWishlist({ verdict: 'fits' })).toBe(false);
  expect(shouldOfferWishlist({ verdict: 'no_budget' })).toBe(false);
  expect(simulatorItemName('Shopping')).toBe('Shopping purchase');
  expect(simulatorItemName(null)).toBe('');
});
