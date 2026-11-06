/**
 * Small motion helpers. Every animation respects the phone's "Reduce motion" setting:
 * Reanimated animations jump straight to their end state, and the count-up shows the final number.
 */
import { useEffect, useRef, useState } from 'react';
import { Pressable, type PressableProps, type StyleProp, type ViewStyle } from 'react-native';
import Animated, {
  FadeInDown,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withSpring,
} from 'react-native-reanimated';

const PRESS_SPRING = { damping: 15, stiffness: 320, mass: 0.6 };

/** A Pressable that shrinks slightly while pressed and springs back: tactile one-handed taps. */
export function PressableScale({
  children,
  className,
  containerStyle,
  scaleTo = 0.94,
  onPressIn,
  onPressOut,
  ...rest
}: PressableProps & { className?: string; containerStyle?: StyleProp<ViewStyle>; scaleTo?: number }) {
  const scale = useSharedValue(1);
  const reduce = useReducedMotion();
  const animated = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }] }));
  return (
    <Animated.View style={[containerStyle, animated]}>
      <Pressable
        {...rest}
        className={className}
        onPressIn={(e) => {
          if (!reduce) scale.set(withSpring(scaleTo, PRESS_SPRING));
          onPressIn?.(e);
        }}
        onPressOut={(e) => {
          scale.set(withSpring(1, PRESS_SPRING));
          onPressOut?.(e);
        }}>
        {children}
      </Pressable>
    </Animated.View>
  );
}

/** Fades and slides content up into place when it first appears; `order` staggers siblings. */
export function Reveal({ order = 0, children, style }: { order?: number; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <Animated.View entering={FadeInDown.duration(380).delay(Math.min(order, 8) * 70)} style={style}>
      {children}
    </Animated.View>
  );
}

/** Animates a number from its previous value to `target` (ease-out), e.g. the Safe to Spend hero. */
export function useCountUp(target: number, duration = 750): number {
  const reduce = useReducedMotion();
  const [value, setValue] = useState(0);
  const from = useRef(0);

  useEffect(() => {
    if (reduce) return;
    const start = from.current;
    const began = Date.now();
    let frame = 0;
    const tick = () => {
      const p = Math.min(1, (Date.now() - began) / duration);
      const eased = 1 - (1 - p) ** 3;
      const next = Math.round(start + (target - start) * eased);
      from.current = next;
      setValue(next);
      if (p < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target, duration, reduce]);

  return reduce ? target : value;
}
