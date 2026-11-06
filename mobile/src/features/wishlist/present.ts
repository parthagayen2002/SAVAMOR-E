/** Wishlist wording and grouping (pure; tested in __tests__/wishlist.test.ts). */
import type { Simulation, Wishlist, WishlistItem } from '@/api/types';
import { formatINR } from '@/lib/money';

export type Section = { key: 'ready' | 'cooling' | 'decided'; title: string; items: WishlistItem[] };

/** Ready to decide first, then still cooling, then what you've decided. Empty groups hidden. */
export function wishlistSections(items: WishlistItem[]): Section[] {
  const sections: Section[] = [
    { key: 'ready', title: 'Time to decide', items: items.filter((i) => i.state === 'ready') },
    { key: 'cooling', title: 'Cooling off', items: items.filter((i) => i.state === 'cooling') },
    { key: 'decided', title: 'Decided', items: items.filter((i) => i.state === 'bought' || i.state === 'dropped') },
  ];
  return sections.filter((s) => s.items.length > 0);
}

/** 0 → just added, 1 → wait over. Uses the item's own window (longer after "still thinking"). */
export function coolingProgress(item: Pick<WishlistItem, 'created_at' | 'cooling_until' | 'state'>, now: Date): number {
  if (item.state !== 'cooling') return 1;
  const start = new Date(item.created_at).getTime();
  const end = new Date(item.cooling_until).getTime();
  if (end <= start) return 1;
  return Math.min(1, Math.max(0, (now.getTime() - start) / (end - start)));
}

export function countdownLabel(hoursLeft: number | null): string {
  if (hoursLeft === null) return 'Wait is over';
  if (hoursLeft <= 1) return 'Unlocks within the hour';
  return `Unlocks in ${hoursLeft} h`;
}

export function decidedLabel(item: WishlistItem): string {
  return item.state === 'bought' ? 'Bought' : 'Not bought';
}

/** "Saved by waiting": only what the user actually decided not to buy. */
export function savedLine(summary: Wishlist['summary']): string | null {
  if (summary.dropped === 0) return null;
  const items = summary.dropped === 1 ? '1 item' : `${summary.dropped} items`;
  return `${formatINR(summary.dropped_paise, { decimals: 0 })} not spent: ${items} you decided to skip after waiting.`;
}

export type FitTone = 'ok' | 'warn' | 'danger' | 'neutral';

export function fitTone(status: NonNullable<WishlistItem['fit']>['status']): FitTone {
  switch (status) {
    case 'fits_now':
      return 'ok';
    case 'fits_later':
      return 'warn';
    case 'not_within_horizon':
    case 'already_short':
      return 'danger';
    default:
      return 'neutral';
  }
}

export function fitBadge(status: NonNullable<WishlistItem['fit']>['status']): string {
  switch (status) {
    case 'fits_now':
      return 'Fits now';
    case 'fits_later':
      return 'Fits later';
    case 'not_within_horizon':
      return 'Not in 3 months';
    case 'already_short':
      return "Doesn't fit";
    default:
      return 'Needs a budget';
  }
}

/** Suggested name when saving from the Simulator: the category if one was picked. */
export function simulatorItemName(categoryName: string | null | undefined): string {
  return categoryName ? `${categoryName} purchase` : '';
}

/** The Simulator offers "Add to wishlist instead" only when the answer is tight or over budget. */
export function shouldOfferWishlist(sim: Pick<Simulation, 'verdict'>): boolean {
  return sim.verdict === 'tight' || sim.verdict === 'over_budget';
}
