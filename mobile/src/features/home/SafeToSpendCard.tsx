import { ChevronRight, Info } from 'lucide-react-native';
import { useEffect, useState } from 'react';
import { View } from 'react-native';
import Animated, {
  FadeInDown,
  FadeOutUp,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from 'react-native-reanimated';

import type { SafeToSpend } from '@/api/types';
import { PressableScale, Swing, useCountUp } from '@/components/motion';
import { Text } from '@/components/Text';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/**
 * Home hero: Safe to Spend Today (fixed for the day) plus the smaller "left today" line (D8).
 * Bright mint sticker card normally; pale red when spending plus bills already exceed the budget.
 */
export function SafeToSpendCard({ sts }: { sts: SafeToSpend }) {
  const { colors, shadow } = useTheme();
  const [open, setOpen] = useState(false);
  const [held, setHeld] = useState(false);
  const overToday = sts.left_today_paise < 0;
  const amount = formatINR(sts.daily_allowance_paise, { decimals: 0 });
  const shown = formatINR(useCountUp(sts.daily_allowance_paise), { decimals: 0 });
  const mood = sts.is_deficit ? '🚨' : overToday ? '🫣' : '😌';
  // Dark text on the bright mint card in both themes; theme ink on the pale deficit card.
  const ink = sts.is_deficit ? 'text-ink' : 'text-on-accent';

  return (
    <View
      className={`overflow-hidden rounded-3xl border-3 border-outline p-5 ${sts.is_deficit ? 'bg-danger-fill' : 'bg-mint'}`}
      style={shadow.card}>
      {/* Decorative sun blob, peeking in from the corner. */}
      <View
        pointerEvents="none"
        className="absolute -bottom-7 -right-6 h-28 w-28 rounded-full border-3 border-outline bg-sun"
      />
      <View className="flex-row items-start justify-between">
        <Text className={`text-sm font-bold uppercase tracking-widest ${ink}`}>Safe to spend today</Text>
        <Bob>{mood}</Bob>
      </View>
      <Text
        className={`mt-2 text-6xl font-bold ${sts.is_deficit ? 'text-danger' : 'text-on-accent'}`}
        adjustsFontSizeToFit
        numberOfLines={1}
        accessibilityLabel={`Safe to spend today ${amount}`}>
        {shown}
      </Text>
      <Text className={`mt-1 text-lg font-semibold ${overToday ? 'text-danger' : ink}`}>
        {overToday
          ? `${formatINR(-sts.left_today_paise, { decimals: 0 })} over today's amount`
          : `${formatINR(sts.left_today_paise, { decimals: 0 })} left today`}
      </Text>

      {sts.is_deficit && (
        <Text className="mt-3 text-[15px] font-semibold leading-5 text-danger">
          Your spending plus unpaid bills is {formatINR(sts.deficit_paise, { decimals: 0 })} over this
          cycle&apos;s budget.
        </Text>
      )}

      <PressableScale
        onPress={() => setOpen((v) => !v)}
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        sink={3}
        haptic
        onPressIn={() => setHeld(true)}
        onPressOut={() => setHeld(false)}
        className="mt-4 min-h-[44px] flex-row items-center gap-1.5 self-start rounded-full border-3 border-outline bg-surface px-4"
        style={held ? shadow.pressed : shadow.small}>
        <Info size={15} color={colors.ink} />
        <Text className="text-sm font-bold text-ink">Why this amount?</Text>
        <Swing open={open}>
          <ChevronRight size={15} color={colors.ink} />
        </Swing>
      </PressableScale>
      {open && (
        <Animated.View entering={FadeInDown.springify().damping(14)} exiting={FadeOutUp.duration(150)}>
          <View className="mt-3 rounded-2xl border-3 border-outline bg-surface p-3">
            <Line label="Monthly budget" value={formatINR(sts.budget_paise, { decimals: 0 })} />
            <Line label="− Spent before today" value={formatINR(sts.spent_before_today_paise, { decimals: 0 })} />
            <Line label="− Bills still to pay" value={formatINR(sts.bills_reserved_paise, { decimals: 0 })} />
            <Line label="÷ Days left (incl. today)" value={String(sts.days_left)} />
            <Text className="mt-2 text-xs leading-4 text-muted">
              This stays the same all day. Bills you pay today stay counted as reserved until midnight.
            </Text>
          </View>
        </Animated.View>
      )}
    </View>
  );
}

/** A small emoji that floats up and down (still when "Reduce motion" is on). */
function Bob({ children }: { children: string }) {
  const y = useSharedValue(0);
  useEffect(() => {
    y.set(
      withRepeat(withSequence(withTiming(-5, { duration: 900 }), withTiming(0, { duration: 900 })), -1),
    );
  }, [y]);
  const style = useAnimatedStyle(() => ({ transform: [{ translateY: y.value }] }));
  return (
    <Animated.View style={style} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Text allowFontScaling={false} style={{ fontSize: 26, lineHeight: 32 }}>
        {children}
      </Text>
    </Animated.View>
  );
}

function Line({ label, value }: { label: string; value: string }) {
  return (
    <View className="flex-row justify-between py-1">
      <Text className="text-sm text-muted">{label}</Text>
      <Text className="text-sm font-medium text-ink">{value}</Text>
    </View>
  );
}
