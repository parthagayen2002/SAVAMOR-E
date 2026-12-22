import { billPhotoSupported, fitWithin, ocrFileUrl, pickBillPhoto, readBillPhoto } from '@/features/imports/billPhoto.web';

// Tesseract.js is replaced by a stand-in worker: the test decides what it "reads".
const mockWorker = {
  setParameters: jest.fn(async () => ({})),
  recognize: jest.fn(async () => ({ data: { text: 'CHAI POINT\nTotal 85.00' } })),
  terminate: jest.fn(async () => ({})),
};
let mockLogger: ((m: { status: string; progress: number }) => void) | undefined;
const mockCreateWorker = jest.fn(async (_langs: string, _oem: number, options: { logger?: typeof mockLogger }) => {
  mockLogger = options.logger;
  return mockWorker;
});
jest.mock('tesseract.js', () => ({
  createWorker: (...args: unknown[]) => (mockCreateWorker as (...a: unknown[]) => unknown)(...args),
  OEM: { LSTM_ONLY: 1 },
  PSM: { SINGLE_COLUMN: '4' },
}));

function setGlobal(name: string, value: unknown) {
  Object.defineProperty(globalThis, name, { configurable: true, writable: true, value });
}

// A stand-in for the page: a body that keeps what is added, and file inputs the test can answer.
class FakeInput {
  static last: FakeInput;
  type = '';
  accept = '';
  style: Record<string, string> = {};
  files: Blob[] | null = null;
  attributes: Record<string, string> = {};
  listeners: Record<string, () => void> = {};
  click = jest.fn();
  remove = jest.fn();
  constructor() {
    FakeInput.last = this;
  }
  setAttribute(name: string, value: string) {
    this.attributes[name] = value;
  }
  addEventListener(name: string, fn: () => void) {
    this.listeners[name] = fn;
  }
}
const canvas = { width: 0, height: 0, getContext: () => ({ drawImage: jest.fn() }) };

beforeEach(() => {
  jest.clearAllMocks();
  delete process.env.EXPO_BASE_URL;
  setGlobal('window', { location: { origin: 'https://example.github.io' }, Worker: class {}, WebAssembly: {} });
  setGlobal('document', {
    body: { appendChild: jest.fn() },
    createElement: (tag: string) => (tag === 'input' ? new FakeInput() : canvas),
  });
  setGlobal('createImageBitmap', async () => ({ width: 4000, height: 3000, close: jest.fn() }));
});

test('is offered only where the browser can run the reader', () => {
  expect(billPhotoSupported()).toBe(true);
  setGlobal('window', { location: { origin: 'https://example.github.io' } });
  expect(billPhotoSupported()).toBe(false);
});

test('the reader files are fetched from the site itself, under its sub-path', () => {
  expect(ocrFileUrl('worker.min.js')).toBe('https://example.github.io/ocr/worker.min.js');
  process.env.EXPO_BASE_URL = '/SAVAMOR-E/';
  expect(ocrFileUrl('lang')).toBe('https://example.github.io/SAVAMOR-E/ocr/lang');
});

test('big photos are shrunk to at most 2000 pixels on the long side', () => {
  expect(fitWithin(4000, 3000)).toEqual({ width: 2000, height: 1500 });
  expect(fitWithin(1500, 4500)).toEqual({ width: 667, height: 2000 });
  expect(fitWithin(800, 600)).toEqual({ width: 800, height: 600 });
});

test('the camera button opens the back camera; the gallery button does not ask for the camera', async () => {
  const photo = new Blob(['jpeg']);
  const fromCamera = pickBillPhoto('camera');
  const input = FakeInput.last;
  expect([input.type, input.accept, input.attributes.capture]).toEqual(['file', 'image/*', 'environment']);
  expect(input.click).toHaveBeenCalled();
  input.files = [photo];
  input.listeners.change();
  await expect(fromCamera).resolves.toBe(photo);
  expect(input.remove).toHaveBeenCalled();

  const fromGallery = pickBillPhoto('gallery');
  expect(FakeInput.last.attributes.capture).toBeUndefined();
  FakeInput.last.listeners.cancel();
  await expect(fromGallery).resolves.toBeNull();
});

test('reads the text on the phone, reports progress, and always closes the reader', async () => {
  process.env.EXPO_BASE_URL = '/SAVAMOR-E';
  const stages: { stage: string; progress: number }[] = [];
  mockWorker.recognize.mockImplementationOnce(async () => {
    mockLogger?.({ status: 'loading language traineddata', progress: 1 });
    mockLogger?.({ status: 'recognizing text', progress: 0.5 });
    return { data: { text: 'CHAI POINT\nTotal 85.00' } };
  });

  const text = await readBillPhoto(new Blob(['jpeg']), (s) => stages.push(s));

  expect(text).toBe('CHAI POINT\nTotal 85.00');
  expect(mockCreateWorker).toHaveBeenCalledWith(
    'eng',
    1,
    expect.objectContaining({
      workerPath: 'https://example.github.io/SAVAMOR-E/ocr/worker.min.js',
      corePath: 'https://example.github.io/SAVAMOR-E/ocr/core',
      langPath: 'https://example.github.io/SAVAMOR-E/ocr/lang',
    }),
  );
  expect(mockWorker.recognize).toHaveBeenCalledWith(expect.objectContaining({ width: 2000, height: 1500 }));
  expect(stages).toEqual([
    { stage: 'preparing', progress: 0 },
    { stage: 'reading', progress: 0.5 },
  ]);
  expect(mockWorker.terminate).toHaveBeenCalledTimes(1);

  mockWorker.recognize.mockRejectedValueOnce(new Error('out of memory'));
  await expect(readBillPhoto(new Blob(['jpeg']))).rejects.toThrow('out of memory');
  expect(mockWorker.terminate).toHaveBeenCalledTimes(2);
});
