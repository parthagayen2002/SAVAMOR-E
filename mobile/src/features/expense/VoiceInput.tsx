import { Mic, Square } from 'lucide-react-native';
import { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';

import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { useTheme } from '@/theme/ThemeProvider';

import { startListening } from './speech';
import { speechErrorMessage, type SpeechError } from './voice';

/** "Say it": tap the mic, speak, and the words fill the text box; when you stop, they are read. */
export function VoiceInput({ onText, onEnd }: { onText(text: string): void; onEnd(text: string): void }) {
  const { colors, shadow } = useTheme();
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<SpeechError | null>(null);
  const stop = useRef<(() => void) | null>(null);
  const alive = useRef(true);

  // Leaving the screen stops the microphone and ignores anything heard after.
  useEffect(
    () => () => {
      alive.current = false;
      stop.current?.();
    },
    [],
  );

  const toggle = () => {
    if (listening) {
      stop.current?.();
      return;
    }
    setError(null);
    setListening(true);
    stop.current = startListening({
      onText: (text) => alive.current && onText(text),
      onError: (e) => alive.current && setError(e),
      onEnd: (text) => {
        stop.current = null;
        if (!alive.current) return;
        setListening(false);
        onEnd(text);
      },
    });
  };

  const Icon = listening ? Square : Mic;
  return (
    <View className="mb-4 items-center gap-3">
      <PressableScale
        accessibilityRole="button"
        accessibilityLabel={listening ? 'Stop listening' : 'Start listening'}
        accessibilityState={{ busy: listening }}
        scaleTo={0.88}
        haptic
        onPress={toggle}
        className="h-16 w-16 items-center justify-center rounded-2xl border-3 border-outline bg-mint"
        style={shadow.card}>
        <Icon color={colors['on-accent']} size={32} strokeWidth={3} />
      </PressableScale>
      <Text className="text-center text-sm text-muted">
        {listening ? 'Listening… say “chai 20, uber 500”' : 'Tap and say what you spent'}
      </Text>
      {error && <Text className="text-center text-sm leading-5 text-warn">{speechErrorMessage(error)}</Text>}
    </View>
  );
}
