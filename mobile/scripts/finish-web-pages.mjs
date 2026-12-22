// Finishes `expo export --platform web` for GitHub Pages: home-screen tags, a strict
// Content-Security-Policy (the sign-in lives in localStorage, so the page may run only its own
// scripts), and 404.html so a link into the app, e.g. <base>/trip/3, still opens it.
// Usage: node scripts/finish-web-pages.mjs <dist dir> <base path> <API URL>
import { copyFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [dist, basePath, apiUrl] = process.argv.slice(2);
if (!dist || !basePath || !apiUrl) {
  console.error('Usage: node scripts/finish-web-pages.mjs <dist dir> <base path> <API URL>');
  process.exit(2);
}
const base = basePath.replace(/\/+$/, '');
const apiOrigin = new URL(apiUrl).origin;

const csp = [
  "default-src 'self'",
  "script-src 'self' 'wasm-unsafe-eval'", // Skia's charts run as WebAssembly
  "style-src 'self' 'unsafe-inline'", // react-native-web writes inline styles
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self' ${apiOrigin}`,
  "worker-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ');

const tags = [
  `<meta http-equiv="Content-Security-Policy" content="${csp}" />`,
  `<link rel="manifest" href="${base}/manifest.json" />`,
  `<link rel="apple-touch-icon" href="${base}/apple-touch-icon.png" />`,
  '<meta name="apple-mobile-web-app-capable" content="yes" />',
  '<meta name="mobile-web-app-capable" content="yes" />',
  '<meta name="apple-mobile-web-app-title" content="Savamore" />',
  '<meta name="apple-mobile-web-app-status-bar-style" content="default" />',
  '<meta name="theme-color" media="(prefers-color-scheme: light)" content="#FFF8EC" />',
  '<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#17153B" />',
].join('\n    ');

// The bill-photo reader's files (copied by `npm install`: copy-ocr-files.mjs). Without them the
// site would still build and the card would fail only on someone's phone, so stop here instead.
const ocrFiles = [
  'worker.min.js',
  ...['lstm', 'simd-lstm', 'relaxedsimd-lstm'].map((v) => `core/tesseract-core-${v}.wasm.js`),
  'lang/eng.traineddata.gz',
];
const missing = ocrFiles.filter((f) => !existsSync(join(dist, 'ocr', f)));
if (missing.length) {
  throw new Error(`${dist}/ocr is missing ${missing.join(', ')}: run npm install (it copies them)`);
}

const indexFile = join(dist, 'index.html');
const html = readFileSync(indexFile, 'utf8');
if (html.includes('Content-Security-Policy')) throw new Error(`${indexFile} is already finished`);
const charset = '<meta charset="utf-8" />';
if (!html.includes(charset)) throw new Error(`${indexFile}: no ${charset} to put the tags after`);
// Right after the charset, before any script or style the policy has to cover.
writeFileSync(indexFile, html.replace(charset, `${charset}\n    ${tags}`));
copyFileSync(indexFile, join(dist, '404.html'));
writeFileSync(join(dist, '.nojekyll'), '');
console.log(`Finished ${dist} for ${base}/ (API ${apiOrigin})`);
