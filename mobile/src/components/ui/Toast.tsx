import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import Animated, { FadeInDown, FadeOutDown } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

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

const toneClass: Record<Tone, string> = {
  neutral: 'bg-raised border-line',
  success: 'bg-raised border-ok/60',
  error: 'bg-raised border-danger/70',
};

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toast, setToast] = useState<ToastState | null>(null);
  const counter = useRef(0);
  const insets = useSafeAreaInsets();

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
            className={`flex-row items-center rounded-xl border px-4 py-3 ${toneClass[toast.tone ?? 'neutral']}`}>
            <Text className="flex-1 text-[15px] text-ink">{toast.message}</Text>
            {toast.actionLabel && toast.onAction && (
              <Pressable
                hitSlop={12}
                accessibilityRole="button"
                onPress={() => {
                  toast.onAction?.();
                  setToast(null);
                }}
                className="ml-3 min-h-[40px] justify-center px-2">
                <Text className="font-semibold text-accent">{toast.actionLabel}</Text>
              </Pressable>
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
