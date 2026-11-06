import { categoryVisual, expenseVisual } from '@/lib/visuals';

const pic = (merchant: string, category = 'Other') => expenseVisual({ merchant, category_name: category }).emoji;

it.each([
  ['Tea stall', '🍵'],
  ['Chai Point', '🍵'],
  ['Sharma Dhaba', '🍛'],
  ['Dhaba', '🍛'],
  ['Amazon', '📦'],
  ['Flipkart', '📦'],
  ['Swiggy', '🛵'],
  ['Zomato', '🛵'],
  ['Namma Metro', '🚇'],
  ['Auto', '🛺'],
  ['Uber', '🚕'],
  ['Rapido', '🏍️'],
  ['IRCTC', '🚆'],
  ['IndiGo', '✈️'],
  ['BookMyShow', '🎬'],
  ['PVR INOX', '🎬'],
  ['Netflix', '📺'],
  ['Spotify Student', '🎧'],
  ['Starbucks', '☕'],
  ['Blinkit', '🛒'],
  ['Apollo Pharmacy', '💊'],
  ['Practo', '🩺'],
  ['Sai Krupa PG', '🏠'],
  ['BESCOM', '⚡'],
  ['ACT Fibernet', '📶'],
  ['Jio', '📱'],
  ['Cult.fit', '💪'],
  ['Xerox centre', '🖨️'],
  ['Gaming cafe', '🎮'],
  ['Office cafeteria', '🍱'],
])('%s → %s', (merchant, emoji) => {
  expect(pic(merchant)).toBe(emoji);
});

it('does not match words inside other words', () => {
  expect(pic('Practo')).not.toBe('📶'); // "act" inside Practo is not ACT Fibernet
  expect(pic('Steam')).toBe('🎮'); // "tea" inside Steam is not a tea stall
  expect(pic('Autograph store', 'Shopping')).toBe('🛍️'); // not an auto ride
});

it('falls back to the note, then the category', () => {
  expect(expenseVisual({ merchant: null, note: 'chai with friends', category_name: 'Food' }).emoji).toBe('🍵');
  expect(expenseVisual({ merchant: 'Ramesh', note: null, category_name: 'Transport' }).emoji).toBe('🚌');
  expect(expenseVisual({ category_name: 'Mystery' }).emoji).toBe('🏷️');
});

it('gives every system category its own picture, by name or by icon', () => {
  const names = ['Food', 'Transport', 'Shopping', 'Entertainment', 'Education', 'Bills & subscriptions', 'Healthcare', 'Travel', 'Other'];
  const emojis = names.map((n) => categoryVisual(n).emoji);
  expect(new Set(emojis).size).toBe(names.length);
  expect(categoryVisual(null, 'bus').emoji).toBe(categoryVisual('Transport').emoji);
  expect(categoryVisual('Custom', null).emoji).toBe('🏷️');
});

it('recognises every shop in the demo data (none fall back to the category picture)', () => {
  const demo = [
    'ACT Fibernet', 'Airtel', 'Ajio', 'Amazon', 'Apollo Pharmacy', 'Authorised service centre', 'Auto', 'BESCOM',
    'Barber', 'BigBasket', 'Blinkit', 'BookMyShow', 'Broadband', 'Campus Canteen', 'Chai Point', 'College bookstore',
    'Croma', 'Cult.fit', 'DMart', 'Dhaba', 'Electricity', 'Flipkart', 'Gaming cafe', 'Gym membership', "Haldiram's",
    'IKEA', 'IRCTC', 'IndiGo', 'Jio', 'Kirana store', 'Landlord (NoBroker)', 'Laundry', 'Local restaurant', 'MakeMyTrip',
    'MedPlus', 'Meesho', 'Mess extra', 'Metro', 'Mobile postpaid', 'Mobile recharge', 'Myntra', 'Namma Metro', 'Netflix',
    'Nykaa', 'Office cafeteria', 'Ola', 'PG rent', 'PVR INOX', 'Pepperfry', 'Practo', 'Rapido', 'Rent', 'Sai Krupa PG',
    'Social', 'Spotify', 'Spotify Student', 'Starbucks', 'Stationery shop', 'Steam', 'Swiggy', 'Tata 1mg', 'Tea stall',
    'Third Wave Coffee', 'Toit', 'Uber', 'Urban Company', 'Xerox centre', 'Zepto', 'Zomato', 'redBus',
  ];
  const unmatched = demo.filter((m) => expenseVisual({ merchant: m, category_name: 'Mystery' }).emoji === '🏷️');
  expect(unmatched).toEqual([]);
});
