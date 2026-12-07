/**
 * Where the browser build finds Skia's files (canvaskit.wasm, copied to public/ on npm install).
 * On GitHub Pages the site lives under a sub-path (EXPO_BASE_URL, from experiments.baseUrl), so a
 * bare `/canvaskit.wasm` would miss it.
 */
export function locateSkiaFile(file: string): string {
  const base = (process.env.EXPO_BASE_URL ?? '').replace(/\/+$/, '');
  return `${base}/${file}`;
}
