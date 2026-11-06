import { APP_NAME, DEVELOPER_CREDIT, INSTAGRAM_HANDLE, INSTAGRAM_URL, TAGLINE } from '@/constants/brand';
import { openInstagram } from '@/lib/instagram';

test('brand strings live in one place and agree with each other', () => {
  expect(APP_NAME).toBe('Savamore');
  expect(TAGLINE).toBe('Spend smart. Save more.');
  expect(DEVELOPER_CREDIT).toBe('Developed by PPG');
  expect(INSTAGRAM_HANDLE).toBe('p.p.g07');
  expect(INSTAGRAM_URL).toBe('https://instagram.com/p.p.g07');
});

test('opening Instagram reports success, and failure instead of throwing', async () => {
  const opened: string[] = [];
  await expect(openInstagram(async (url) => opened.push(url))).resolves.toBe(true);
  expect(opened).toEqual([INSTAGRAM_URL]);
  await expect(openInstagram(() => Promise.reject(new Error('no app')))).resolves.toBe(false);
});
