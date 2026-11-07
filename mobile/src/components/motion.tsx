/**
 * Motion helpers. Every animation respects the phone's "Reduce motion" setting: Reanimated
 * animations jump straight to their end state, the count-up shows the final number, and tap
 * effects are skipped (the visual pressed state still shows).
 *
 * Tap feel, used everywhere so the whole app behaves the same:
 *   press  → a quick, firm spring down (shrink, optional sink into the shadow / spin)
 *   release → a bouncy "jelly" spring back that overshoots a little
 */
import * as Haptics from 'expo-haptics';
import { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, View, type GestureResponderEvent, type PressableProps, type StyleProp, type ViewStyle } from 'react-native';
import Animated, {
  FadeInDown,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withSequence,
  withSpring,
  withTiming,
} from 'react-native-reanimated';

import { splitLayoutClasses } from '@/lib/classes';

export const SPRING_PRESS = { damping: 22, stiffness: 700, mass: 0.5 };
export const SPRING_RELEASE = { damping: 8, stiffness: 280, mass: 0.6 };

export type TapOptions = {
  /** Scale while pressed (1 = no shrink). */
  scale?: number;
  /** Pixels to move down while pressed, e.g. sinking into a hard shadow. */
  sink?: number;
  /** Degrees to rotate while pressed (the + button spins). */
  spin?: number;
  /** Light haptic tick on press (phones only; ignored on web). */
  haptic?: boolean;
};

/** Light haptic tick; silently does nothing where haptics aren't available (web, simulators). */
export function tick() {
  try {
    Haptics.selectionAsync().catch(() => undefined);
  } catch {
    // not available
  }
}

/** Animated style + press handlers for the shared tap feel. */
export function useTap({ scale = 0.95, sink = 0, spin = 0, haptic = false }: TapOptions = {}) {
  const pressed = useSharedValue(0);
  const reduce = useReducedMotion();
  const style = useAnimatedStyle(() => ({
    transform: [
      { translateY: pressed.value * sink },
      { scale: 1 - (1 - scale) * pressed.value },
      { rotate: `${pressed.value * spin}deg` },
    ],
  }));
  return {
    style,
    onPressIn: () => {
      if (haptic) tick();
      if (!reduce) pressed.set(withSpring(1, SPRING_PRESS));
    },
    onPressOut: () => {
      pressed.set(reduce ? 0 : withSpring(0, SPRING_RELEASE));
    },
  };
}

type PressEvent = GestureResponderEvent;

const FILL = { flexGrow: 1 } as const;

/**
 * A Pressable with the shared tap feel. `className` styles the pressable itself; layout classes
 * (flex-1, margins, widths) are moved to an outer wrapper automatically.
 */
export function PressableScale({
  children,
  className,
  containerStyle,
  scaleTo = 0.95,
  sink = 0,
  spin = 0,
  haptic = false,
  onPressIn,
  onPressOut,
  ...rest
}: PressableProps & {
  className?: string;
  containerStyle?: StyleProp<ViewStyle>;
  scaleTo?: number;
  sink?: number;
  spin?: number;
  haptic?: boolean;
}) {
  const tap = useTap({ scale: scaleTo, sink, spin, haptic });
  const { layout, look } = splitLayoutClasses(className);
  // Fill the wrapper only when it is meant to stretch (flex-1 / grow, or a flex container style).
  // An unconditional flexGrow let an auto-height wrapper grow on iOS: inside the animated Home
  // card it took the card's previous height on every layout pass, so the card kept growing.
  const fill = /(^|\s)(flex-1|grow)(\s|$)/.test(layout) || StyleSheet.flatten(containerStyle)?.flex != null;
  return (
    <View className={layout} style={containerStyle}>
      <Animated.View style={[fill ? FILL : null, tap.style]}>
        <Pressable
          {...rest}
          className={look}
          onPressIn={(e: PressEvent) => {
            tap.onPressIn();
            onPressIn?.(e);
          }}
          onPressOut={(e: PressEvent) => {
            tap.onPressOut();
            onPressOut?.(e);
          }}>
          {children}
        </Pressable>
      </Animated.View>
    </View>
  );
}

/**
 * Springs its child when `trigger` changes (selection pops, tab pills). With `only`, it pops only
 * when `only` is true, e.g. the tab being switched TO, not the one being left.
 */
export function Pop({
  trigger,
  children,
  wiggle = false,
  only = true,
}: {
  trigger: unknown;
  children: React.ReactNode;
  wiggle?: boolean;
  only?: boolean;
}) {
  const scale = useSharedValue(1);
  const rotate = useSharedValue(0);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (!only) return;
    scale.set(withSequence(withTiming(0.82, { duration: 70 }), withSpring(1, SPRING_RELEASE)));
    if (wiggle) {
      rotate.set(
        withSequence(withTiming(-9, { duration: 70 }), withTiming(9, { duration: 90 }), withSpring(0, SPRING_RELEASE)),
      );
    }
  }, [trigger, wiggle, only, scale, rotate]);
  const style = useAnimatedStyle(() => ({ transform: [{ scale: scale.value }, { rotate: `${rotate.value}deg` }] }));
  return <Animated.View style={style}>{children}</Animated.View>;
}

/** Rotates a chevron open (90°) / closed with a springy swing. */
export function Swing({ open, children }: { open: boolean; children: React.ReactNode }) {
  const angle = useSharedValue(open ? 90 : 0);
  useEffect(() => {
    angle.set(withSpring(open ? 90 : 0, SPRING_RELEASE));
  }, [open, angle]);
  const style = useAnimatedStyle(() => ({ transform: [{ rotate: `${angle.value}deg` }] }));
  return <Animated.View style={style}>{children}</Animated.View>;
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
