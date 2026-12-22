// Copies what the browser needs to read a bill photo on the phone (Tesseract.js: its worker, the
// WebAssembly reader and the English text model) into public/ocr, so the web app serves them
// itself: its Content-Security-Policy allows only its own files (finish-web-pages.mjs).
// Runs on `npm install` (postinstall). Usage: node scripts/copy-ocr-files.mjs <public/ocr dir>
import { copyFileSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';

const out = process.argv[2];
if (!out) {
  console.error('Usage: node scripts/copy-ocr-files.mjs <output dir>');
  process.exit(2);
}
const require = createRequire(import.meta.url);
const pkg = (name) => dirname(require.resolve(`${name}/package.json`));

const files = [
  [join(pkg('tesseract.js'), 'dist', 'worker.min.js'), 'worker.min.js'],
  // Only the LSTM readers: the app asks for OEM.LSTM_ONLY, and the worker picks one of these
  // three by what the phone's WebAssembly supports.
  ...['lstm', 'simd-lstm', 'relaxedsimd-lstm'].map((v) => [
    join(pkg('tesseract.js-core'), `tesseract-core-${v}.wasm.js`),
    `core/tesseract-core-${v}.wasm.js`,
  ]),
  [join(pkg('@tesseract.js-data/eng'), '4.0.0_best_int', 'eng.traineddata.gz'), 'lang/eng.traineddata.gz'],
];

for (const [from, to] of files) {
  mkdirSync(dirname(join(out, to)), { recursive: true });
  copyFileSync(from, join(out, to));
}
console.log(`Copied ${files.length} bill-reading files to ${out}`);
