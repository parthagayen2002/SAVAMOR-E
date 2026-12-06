/**
 * A picture (emoji) and colour for an expense, picked from the shop name first and the category
 * second: "Tea stall" → 🍵, "Sharma Dhaba" → 🍛, "Amazon" → 📦, "Namma Metro" → 🚇.
 *
 * Emoji are used instead of brand logos: they render natively on every phone and the web, need no
 * image files, and avoid using trademarks. `tint` indexes the theme's chart palette
 * (0 mint · 1 blue · 2 amber · 3 pink · 4 violet · 5 orange).
 */
export type Visual = { emoji: string; tint: number; scene: string };

type Rule = { match: RegExp; emoji: string; tint: number; scene: string };

const MINT = 0;
const BLUE = 1;
const AMBER = 2;
const PINK = 3;
const VIOLET = 4;
const ORANGE = 5;
/** The palette's names, for pictures made outside this file (trip kinds). */
export const TINT = { MINT, BLUE, AMBER, PINK, VIOLET, ORANGE } as const;

// Order matters: the first match wins, so specific names come before generic words.
const RULES: Rule[] = [
  // Before cafés, so a "Gaming cafe" is games, not coffee.
  { match: /steam|gaming|playstation|xbox/i, emoji: '🎮', tint: VIOLET, scene: 'Games' },
  // Food & drink
  { match: /\b(chai|tea|chaayos)\b/i, emoji: '🍵', tint: AMBER, scene: 'Tea stall' },
  { match: /coffee|starbucks|third wave|blue tokai|\bcafe\b|café/i, emoji: '☕', tint: AMBER, scene: 'Café' },
  { match: /dhaba/i, emoji: '🍛', tint: ORANGE, scene: 'Dhaba' },
  { match: /canteen|\bmess\b|cafeteria|tiffin/i, emoji: '🍱', tint: ORANGE, scene: 'Canteen' },
  { match: /swiggy|zomato|food delivery/i, emoji: '🛵', tint: ORANGE, scene: 'Food delivery' },
  { match: /haldiram|sweet|mithai|bakery/i, emoji: '🍬', tint: PINK, scene: 'Sweets & snacks' },
  { match: /pizza|domino/i, emoji: '🍕', tint: ORANGE, scene: 'Pizza' },
  { match: /burger|mcdonald|kfc/i, emoji: '🍔', tint: ORANGE, scene: 'Fast food' },
  { match: /\b(toit|social|pub|bar|brewery|beer)\b/i, emoji: '🍻', tint: AMBER, scene: 'Night out' },
  { match: /restaurant|biryani|dine|thali/i, emoji: '🍽️', tint: ORANGE, scene: 'Restaurant' },
  { match: /blinkit|zepto|bigbasket|big basket|dmart|kirana|grocer|instamart|jiomart/i, emoji: '🛒', tint: MINT, scene: 'Groceries' },
  // Shopping
  { match: /myntra|ajio|fashion|clothes/i, emoji: '👕', tint: PINK, scene: 'Fashion' },
  { match: /nykaa|beauty|cosmetic/i, emoji: '💄', tint: PINK, scene: 'Beauty' },
  { match: /amazon|flipkart|meesho|online order/i, emoji: '📦', tint: PINK, scene: 'Online shopping' },
  { match: /croma|reliance digital|electronics|laptop/i, emoji: '💻', tint: BLUE, scene: 'Electronics' },
  { match: /service cent(er|re)|repair/i, emoji: '🔧', tint: BLUE, scene: 'Repairs' },
  { match: /ikea|pepperfry|furniture/i, emoji: '🛋️', tint: PINK, scene: 'Home' },
  // Getting around
  { match: /metro/i, emoji: '🚇', tint: BLUE, scene: 'Metro' },
  { match: /rapido|bike taxi/i, emoji: '🏍️', tint: BLUE, scene: 'Bike taxi' },
  { match: /\b(auto|rickshaw)\b/i, emoji: '🛺', tint: AMBER, scene: 'Auto' },
  { match: /\b(uber|ola|cab|taxi)\b/i, emoji: '🚕', tint: AMBER, scene: 'Cab' },
  { match: /redbus|\bbus\b|bmtc|ksrtc|best bus/i, emoji: '🚌', tint: BLUE, scene: 'Bus' },
  { match: /irctc|train|railway/i, emoji: '🚆', tint: BLUE, scene: 'Train' },
  { match: /indigo|air india|akasa|vistara|flight|makemytrip|goibibo/i, emoji: '✈️', tint: BLUE, scene: 'Flight' },
  { match: /petrol|diesel|fuel|indian oil|bharat petroleum/i, emoji: '⛽', tint: ORANGE, scene: 'Fuel' },
  // Fun
  { match: /netflix|prime video|hotstar|disney|jiocinema|youtube premium/i, emoji: '📺', tint: VIOLET, scene: 'Streaming' },
  { match: /spotify|gaana|music/i, emoji: '🎧', tint: VIOLET, scene: 'Music' },
  { match: /bookmyshow|pvr|inox|cinema|movie/i, emoji: '🎬', tint: VIOLET, scene: 'Movies' },
  { match: /cult\.?fit|\bgym\b|fitness/i, emoji: '💪', tint: MINT, scene: 'Fitness' },
  // Health
  { match: /pharmacy|apollo|medplus|1mg|chemist|medic/i, emoji: '💊', tint: MINT, scene: 'Pharmacy' },
  { match: /practo|doctor|clinic|hospital/i, emoji: '🩺', tint: MINT, scene: 'Doctor' },
  // Home & bills
  { match: /\brent\b|\bpg\b|nobroker|landlord|hostel/i, emoji: '🏠', tint: BLUE, scene: 'Rent' },
  { match: /bescom|electricity|power bill/i, emoji: '⚡', tint: AMBER, scene: 'Electricity' },
  { match: /fibernet|broadband|wi-?fi|\bact\b/i, emoji: '📶', tint: BLUE, scene: 'Internet' },
  { match: /airtel|\bjio\b|\bvi\b|recharge|postpaid|prepaid|mobile/i, emoji: '📱', tint: BLUE, scene: 'Mobile' },
  { match: /laundry|dry ?clean/i, emoji: '🧺', tint: MINT, scene: 'Laundry' },
  { match: /barber|salon|haircut|urban company/i, emoji: '💇', tint: PINK, scene: 'Personal care' },
  // Study
  { match: /xerox|print/i, emoji: '🖨️', tint: MINT, scene: 'Printing' },
  { match: /stationery/i, emoji: '✏️', tint: MINT, scene: 'Stationery' },
  { match: /book|course|udemy|coursera|fees|tuition/i, emoji: '📚', tint: MINT, scene: 'Books & courses' },
];

const BY_CATEGORY: Record<string, Visual> = {
  Food: { emoji: '🍽️', tint: ORANGE, scene: 'Food' },
  Transport: { emoji: '🚌', tint: BLUE, scene: 'Transport' },
  Shopping: { emoji: '🛍️', tint: PINK, scene: 'Shopping' },
  Entertainment: { emoji: '🎉', tint: VIOLET, scene: 'Entertainment' },
  Education: { emoji: '🎓', tint: MINT, scene: 'Education' },
  'Bills & subscriptions': { emoji: '🧾', tint: BLUE, scene: 'Bills' },
  Healthcare: { emoji: '🩺', tint: MINT, scene: 'Healthcare' },
  Travel: { emoji: '🧳', tint: BLUE, scene: 'Travel' },
  Other: { emoji: '✨', tint: AMBER, scene: 'Other' },
};

/** Category icons stored by the backend (lucide names) → the same pictures as above. */
const BY_ICON: Record<string, string> = {
  utensils: 'Food',
  bus: 'Transport',
  'shopping-bag': 'Shopping',
  clapperboard: 'Entertainment',
  'graduation-cap': 'Education',
  receipt: 'Bills & subscriptions',
  'heart-pulse': 'Healthcare',
  plane: 'Travel',
  'circle-ellipsis': 'Other',
};

const FALLBACK: Visual = { emoji: '🏷️', tint: MINT, scene: 'Expense' };

/** Picture for a category on its own (pickers, budget limits, category lists). */
export function categoryVisual(name?: string | null, icon?: string | null): Visual {
  return (name && BY_CATEGORY[name]) || (icon && BY_ICON[icon] && BY_CATEGORY[BY_ICON[icon]]) || FALLBACK;
}

/** Picture for one expense: shop name, then note, then category. */
export function expenseVisual(e: { merchant?: string | null; note?: string | null; category_name?: string | null }): Visual {
  for (const text of [e.merchant, e.note]) {
    if (!text) continue;
    const rule = RULES.find((r) => r.match.test(text));
    if (rule) return { emoji: rule.emoji, tint: rule.tint, scene: rule.scene };
  }
  return categoryVisual(e.category_name);
}
