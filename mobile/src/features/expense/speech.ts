/** Phone builds: no listening inside the app yet; the keyboard's own mic does it (see voice.ts). */
import type { SpeechHandlers } from './voice';

export type { SpeechError } from './voice';

export function speechSupported(): boolean {
  return false;
}

export function startListening({ onEnd, onError }: SpeechHandlers): () => void {
  onError('unsupported');
  onEnd('');
  return () => undefined;
}
