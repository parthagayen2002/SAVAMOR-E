/** Saying expenses out loud: the shared types and the words the person sees (no browser code). */

export type SpeechError = 'not-allowed' | 'no-speech' | 'network' | 'unsupported' | 'other';

export type SpeechHandlers = {
  /** Everything heard so far, updated as the person talks. */
  onText(text: string): void;
  /** Once, when listening stops for any reason, with the final words (maybe empty). */
  onEnd(text: string): void;
  onError(error: SpeechError): void;
};

export const KEYBOARD_MIC_HINT = 'Tap the 🎤 on your keyboard and say what you spent.';

const MESSAGES: Record<SpeechError, string> = {
  'not-allowed':
    'The microphone is blocked. Allow it for this site in your browser settings, or tap the 🎤 on your keyboard.',
  'no-speech': "I didn't catch that. Tap the mic and try again.",
  network: 'Turning speech into text needs the internet. Check your connection and try again.',
  unsupported: "This phone can't listen inside the app. Tap the 🎤 on your keyboard and say what you spent.",
  other: 'Listening stopped. Tap the mic to try again, or use the 🎤 on your keyboard.',
};

export function speechErrorMessage(error: SpeechError): string {
  return MESSAGES[error];
}
