import { locateSkiaFile } from '@/features/insights/skiaWeb';

const saved = process.env.EXPO_BASE_URL;
afterEach(() => {
  if (saved === undefined) delete process.env.EXPO_BASE_URL;
  else process.env.EXPO_BASE_URL = saved;
});

it('finds canvaskit.wasm under the GitHub Pages sub-path', () => {
  process.env.EXPO_BASE_URL = '/SAVAMOR-E';
  expect(locateSkiaFile('canvaskit.wasm')).toBe('/SAVAMOR-E/canvaskit.wasm');
  process.env.EXPO_BASE_URL = '/SAVAMOR-E/';
  expect(locateSkiaFile('canvaskit.wasm')).toBe('/SAVAMOR-E/canvaskit.wasm');
});

it('finds canvaskit.wasm at the site root when there is no sub-path (localhost)', () => {
  delete process.env.EXPO_BASE_URL;
  expect(locateSkiaFile('canvaskit.wasm')).toBe('/canvaskit.wasm');
  process.env.EXPO_BASE_URL = '';
  expect(locateSkiaFile('canvaskit.wasm')).toBe('/canvaskit.wasm');
});
