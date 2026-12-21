import { speechSupported, startListening } from '@/features/expense/speech.web';
import { KEYBOARD_MIC_HINT, speechErrorMessage, type SpeechError } from '@/features/expense/voice';

// A stand-in for the browser's speech recognizer: the test plays what it "hears".
type Result = { 0: { transcript: string }; length: 1; isFinal: boolean };
class FakeRecognizer {
  static last: FakeRecognizer;
  lang = '';
  interimResults = false;
  continuous = true;
  onresult: ((e: { results: Result[] }) => void) | null = null;
  onerror: ((e: { error: string }) => void) | null = null;
  onend: (() => void) | null = null;
  start = jest.fn();
  stop = jest.fn();
  constructor() {
    FakeRecognizer.last = this;
  }
  hear(...results: [string, boolean][]) {
    this.onresult?.({ results: results.map(([transcript, isFinal]) => ({ 0: { transcript }, length: 1, isFinal })) });
  }
}

function setWindow(value: object) {
  Object.defineProperty(globalThis, 'window', { configurable: true, value });
}

function listen() {
  const handlers = { onText: jest.fn(), onEnd: jest.fn(), onError: jest.fn() };
  const stop = startListening(handlers);
  return { ...handlers, stop, recognizer: FakeRecognizer.last };
}

describe('speech in the web app', () => {
  beforeEach(() => setWindow({ webkitSpeechRecognition: FakeRecognizer }));

  test('is offered only where the browser has a recognizer', () => {
    setWindow({});
    expect(speechSupported()).toBe(false);
    setWindow({ webkitSpeechRecognition: FakeRecognizer });
    expect(speechSupported()).toBe(true);
    setWindow({ SpeechRecognition: FakeRecognizer });
    expect(speechSupported()).toBe(true);
  });

  test('listens once, in Indian English, showing words as they come', () => {
    const { recognizer } = listen();
    expect(recognizer.lang).toBe('en-IN');
    expect(recognizer.interimResults).toBe(true);
    expect(recognizer.continuous).toBe(false);
    expect(recognizer.start).toHaveBeenCalledTimes(1);
  });

  test('passes on the words heard so far, then the whole sentence once at the end', () => {
    const { recognizer, onText, onEnd, onError } = listen();
    recognizer.hear(['chai 20', false]);
    recognizer.hear(['chai 20 uber 500', true]);
    recognizer.onend?.();
    recognizer.onend?.(); // some browsers send it twice
    expect(onText.mock.calls).toEqual([['chai 20'], ['chai 20 uber 500']]);
    expect(onEnd.mock.calls).toEqual([['chai 20 uber 500']]);
    expect(onError).not.toHaveBeenCalled();
  });

  test.each([
    ['not-allowed', 'not-allowed'],
    ['service-not-allowed', 'not-allowed'], // what an iPhone home-screen app may say
    ['no-speech', 'no-speech'],
    ['network', 'network'],
    ['audio-capture', 'other'],
  ])('a "%s" error is reported as %s, and the words heard so far still end it', (browserError, expected) => {
    const { recognizer, onError, onEnd } = listen();
    recognizer.hear(['chai', false]);
    recognizer.onerror?.({ error: browserError });
    recognizer.onend?.();
    expect(onError).toHaveBeenCalledWith(expected);
    expect(onEnd.mock.calls).toEqual([['chai']]);
  });

  test('stopping it on purpose is not an error', () => {
    const { recognizer, stop, onError, onEnd } = listen();
    stop();
    expect(recognizer.stop).toHaveBeenCalledTimes(1);
    recognizer.onerror?.({ error: 'aborted' });
    recognizer.onend?.();
    expect(onError).not.toHaveBeenCalled();
    expect(onEnd.mock.calls).toEqual([['']]);
  });

  test('without a recognizer it says so and ends at once', () => {
    setWindow({});
    const { onError, onEnd } = listen();
    expect(onError).toHaveBeenCalledWith('unsupported');
    expect(onEnd.mock.calls).toEqual([['']]);
  });
});

describe('what the person is told', () => {
  test('a blocked microphone points to the browser settings and the keyboard mic', () => {
    expect(speechErrorMessage('not-allowed')).toContain('browser settings');
    expect(speechErrorMessage('not-allowed')).toContain('🎤');
  });

  test('every problem has words', () => {
    const all: SpeechError[] = ['not-allowed', 'no-speech', 'network', 'unsupported', 'other'];
    for (const e of all) expect(speechErrorMessage(e).length).toBeGreaterThan(10);
    expect(KEYBOARD_MIC_HINT).toBe('Tap the 🎤 on your keyboard and say what you spent.');
  });
});
