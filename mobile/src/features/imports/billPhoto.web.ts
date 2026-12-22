/**
 * Web: photograph a bill and read its text on the phone (D34). Tesseract.js runs in a Web Worker;
 * its files are served by this site (public/ocr, copied on npm install) because the page's
 * Content-Security-Policy allows only its own scripts. Only the text leaves the phone; the photo is
 * never uploaded or kept. The first scan downloads about 7 MB; the browser keeps it after that.
 * The library imported here is small: the worker, the reader and the text model load on first use.
 */
import { createWorker, OEM, PSM } from 'tesseract.js';

export type BillPhotoSource = 'camera' | 'gallery';
export type ReadingStage = { stage: 'preparing' | 'reading'; progress: number };

const LONGEST_SIDE = 2000; // enough for receipt print; phone photos are often 4000 px or more

export function billPhotoSupported(): boolean {
  return typeof window !== 'undefined' && 'Worker' in window && 'WebAssembly' in window;
}

/** An absolute URL under the site's sub-path: the reader runs in a blob: worker, which can't
 * resolve relative paths. */
export function ocrFileUrl(path: string): string {
  const base = (process.env.EXPO_BASE_URL ?? '').replace(/\/+$/, '');
  return `${window.location.origin}${base}/ocr/${path}`;
}

export function fitWithin(width: number, height: number, max = LONGEST_SIDE): { width: number; height: number } {
  const scale = Math.min(1, max / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

/**
 * Opens the camera (or the photo gallery) through a file input. Call it straight from the
 * button press: browsers open the camera only in answer to a tap. Resolves null if the person
 * backs out (browsers that don't report that simply never resolve, which is harmless).
 */
export function pickBillPhoto(source: BillPhotoSource): Promise<Blob | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/*';
    if (source === 'camera') input.setAttribute('capture', 'environment');
    input.style.display = 'none';
    const done = (photo: Blob | null) => {
      input.remove();
      resolve(photo);
    };
    input.addEventListener('change', () => done(input.files?.[0] ?? null));
    input.addEventListener('cancel', () => done(null));
    document.body.appendChild(input);
    input.click();
  });
}

async function shrink(photo: Blob): Promise<HTMLCanvasElement | Blob> {
  if (typeof createImageBitmap !== 'function') return photo;
  const bitmap = await createImageBitmap(photo); // applies the photo's rotation
  const size = fitWithin(bitmap.width, bitmap.height);
  const canvas = document.createElement('canvas');
  canvas.width = size.width;
  canvas.height = size.height;
  canvas.getContext('2d')?.drawImage(bitmap, 0, 0, size.width, size.height);
  bitmap.close?.();
  return canvas;
}

export async function readBillPhoto(photo: Blob, onStage: (stage: ReadingStage) => void = () => {}): Promise<string> {
  onStage({ stage: 'preparing', progress: 0 });
  const image = await shrink(photo);
  const worker = await createWorker('eng', OEM.LSTM_ONLY, {
    workerPath: ocrFileUrl('worker.min.js'),
    corePath: ocrFileUrl('core'),
    langPath: ocrFileUrl('lang'),
    logger: (m) => {
      if (m.status === 'recognizing text') onStage({ stage: 'reading', progress: m.progress });
    },
  });
  try {
    // Bills are one column of lines; keep the gaps between item names and prices.
    await worker.setParameters({ tessedit_pageseg_mode: PSM.SINGLE_COLUMN, preserve_interword_spaces: '1' });
    const { data } = await worker.recognize(image);
    return data.text;
  } finally {
    await worker.terminate();
  }
}
