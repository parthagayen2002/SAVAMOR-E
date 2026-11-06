import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import Animated, { FadeInDown, FadeOutDown } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { useTheme } from '@/theme/ThemeProvider';

type Tone = 'neutral' | 'success' | 'error';
type ToastInput = {
  message: string;
  tone?: Tone;
  actionLabel?: string;
  onAction?: () => void;
  durationMs?: number;
};
type ToastState = ToastInput & { id: number };

const ToastContext = createContext<((t: ToastInput) => void) | null>(null);

const toneEmoji: Record<Tone, string> = { neutral: '💬', success: '✅', error: '⚠️' };

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toast, setToast] = useState<ToastState | null>(null);
  const counter = useRef(0);
  const insets = useSafeAreaInsets();
  const { shadow } = useTheme();

  const show = useCallback((t: ToastInput) => {
    counter.current += 1;
    setToast({ ...t, id: counter.current });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), toast.durationMs ?? (toast.onAction ? 5000 : 3000));
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <ToastContext.Provider value={show}>
      {children}
      {toast && (
        <Animated.View
          key={toast.id}
          entering={FadeInDown.duration(180)}
          exiting={FadeOutDown.duration(150)}
          pointerEvents="box-none"
          style={{ position: 'absolute', left: 16, right: 16, bottom: insets.bottom + 88 }}>
          <View
            accessibilityRole="alert"
            accessibilityLiveRegion="polite"
            className={`flex-row items-center gap-2.5 rounded-2xl border-3 border-outline px-4 py-3 ${
              toast.tone === 'error' ? 'bg-danger-fill' : 'bg-surface'
            }`}
            style={shadow.card}>
            <Text allowFontScaling={false} style={{ fontSize: 18 }} accessibilityElementsHidden>
              {toneEmoji[toast.tone ?? 'neutral']}
            </Text>
            <Text className="flex-1 text-[15px] font-semibold text-ink">{toast.message}</Text>
            {toast.actionLabel && toast.onAction && (
              <PressableScale scaleTo={0.85} haptic
                hitSlop={12}
                accessibilityRole="button"
                onPress={() => {
                  toast.onAction?.();
                  setToast(null);
                }}
                className="ml-3 min-h-[40px] justify-center rounded-full border-2 border-outline bg-sun px-3">
                <Text className="font-bold text-on-accent">{toast.actionLabel}</Text>
              </PressableScale>
            )}
          </View>
        </Animated.View>
      )}
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside ToastProvider');
  return ctx;
}
