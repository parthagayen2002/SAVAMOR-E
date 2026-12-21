/**
 * Web: the browser's own speech recognition turns the voice into text (Chrome on Android sends
 * it to Google's speech service). Some browsers, such as an iPhone home-screen app, lack it or
 * refuse it; then the person is pointed to the keyboard's mic instead.
 */
import type { SpeechError, SpeechHandlers } from './voice';

export type { SpeechError } from './voice';

type Result = ArrayLike<{ transcript: string }> & { isFinal: boolean };
type Recognizer = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: { results: ArrayLike<Result> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
};
type RecognizerClass = new () => Recognizer;

/** Browser error codes → what the person is told. "aborted" is our own stop: not an error. */
const ERRORS: Record<string, SpeechError | null> = {
  aborted: null,
  'not-allowed': 'not-allowed',
  'service-not-allowed': 'not-allowed',
  'no-speech': 'no-speech',
  network: 'network',
  'language-not-supported': 'unsupported',
};

function recognizerClass(): RecognizerClass | undefined {
  if (typeof window === 'undefined') return undefined;
  const w = window as unknown as { SpeechRecognition?: RecognizerClass; webkitSpeechRecognition?: RecognizerClass };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

export function speechSupported(): boolean {
  return recognizerClass() !== undefined;
}

/** Listens for one sentence. Returns `stop`, which ends it early (onEnd still fires once). */
export function startListening({ onText, onEnd, onError }: SpeechHandlers): () => void {
  let heard = '';
  let ended = false;
  const finish = () => {
    if (ended) return;
    ended = true;
    onEnd(heard);
  };

  const Recognizer = recognizerClass();
  let recognizer: Recognizer;
  try {
    if (!Recognizer) throw new Error('no recognizer');
    recognizer = new Recognizer();
  } catch {
    onError('unsupported');
    finish();
    return () => undefined;
  }

  recognizer.lang = 'en-IN';
  recognizer.interimResults = true;
  recognizer.continuous = false;
  recognizer.onresult = (event) => {
    heard = Array.from(event.results, (r) => r[0]?.transcript ?? '')
      .join(' ')
      .replace(/\s+/g, ' ')
      .trim();
    onText(heard);
  };
  recognizer.onerror = (event) => {
    const error = event.error in ERRORS ? ERRORS[event.error] : 'other';
    if (error) onError(error);
  };
  recognizer.onend = finish;

  try {
    recognizer.start();
  } catch {
    onError('other');
    finish();
  }
  return () => {
    try {
      recognizer.stop();
    } catch {
      // already stopped
    }
  };
}
