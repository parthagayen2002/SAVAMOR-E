import { useEffect } from 'react';
import { View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';

import type { CategorySpend } from '@/api/types';
import { formatINR } from '@/lib/money';
import { categoryVisual } from '@/lib/visuals';
import { useTheme } from '@/theme/ThemeProvider';

import { budgetSegments } from './budgetSegments';
import { Text } from '@/components/Text';

/**
 * One bar for the whole cycle budget, split by category, with the unspent part left empty.
 * The legend underneath gives exact amounts so colour is never the only cue.
 */
export function BudgetBar({
  categories,
  budgetPaise,
  daysLeft,
}: {
  categories: CategorySpend[];
  budgetPaise: number;
  daysLeft: number;
}) {
  const { chart, colors } = useTheme();
  const bar = budgetSegments(categories, budgetPaise);
  const color = (i: number) => chart[i % chart.length];
  // The coloured part sweeps in from the left on first show.
  const grow = useSharedValue(0);
  useEffect(() => {
    grow.set(withTiming(100, { duration: 900, easing: Easing.out(Easing.cubic) }));
  }, [grow]);
  const sweep = useAnimatedStyle(() => ({ width: `${grow.value}%` }));

  return (
    <View>
      <View className="flex-row items-end justify-between">
        <View>
          <Text className="text-sm text-muted">Spent this cycle</Text>
          <Text className="mt-0.5 text-xl font-bold text-ink">
            {formatINR(bar.totalSpentPaise, { decimals: 0 })}
            <Text className="text-base font-normal text-muted"> of {formatINR(budgetPaise, { decimals: 0 })}</Text>
          </Text>
        </View>
        <Text className="text-sm text-muted">
          {daysLeft} {daysLeft === 1 ? 'day' : 'days'} left
        </Text>
      </View>

      <View
        className="mt-3 h-5 flex-row overflow-hidden rounded-full border-3 border-outline bg-raised"
        accessibilityRole="progressbar"
        accessibilityLabel={`Spent ${formatINR(bar.totalSpentPaise, { decimals: 0 })} of ${formatINR(budgetPaise, { decimals: 0 })}`}>
        <Animated.View style={[{ flexDirection: 'row', height: '100%', overflow: 'hidden' }, sweep]}>
          {bar.segments.map((s, i) => (
            <View
              key={s.key}
              style={{
                width: `${s.width * 100}%`,
                backgroundColor: color(i),
                // A hairline gap keeps adjacent segments distinguishable.
                borderRightWidth: i < bar.segments.length - 1 || bar.remainingWidth > 0 ? 2 : 0,
                borderRightColor: colors.outline,
              }}
            />
          ))}
        </Animated.View>
      </View>

      {bar.overPaise > 0 ? (
        <Text className="mt-2 text-sm font-medium text-danger">
          {formatINR(bar.overPaise, { decimals: 0 })} over budget
        </Text>
      ) : (
        <Text className="mt-2 text-sm text-muted">{formatINR(bar.remainingPaise, { decimals: 0 })} unspent</Text>
      )}

      {bar.segments.length > 0 && (
        <View className="mt-3 gap-2">
          {bar.segments.map((s, i) => (
            <View key={s.key} className="min-h-[24px] flex-row items-center gap-2.5">
              <View className="h-3 w-3 rounded-full border-2 border-outline" style={{ backgroundColor: color(i) }} />
              <Text allowFontScaling={false} style={{ fontSize: 15 }} accessibilityElementsHidden>
                {s.key === 'other' ? '🗂️' : categoryVisual(s.label).emoji}
              </Text>
              <Text className="flex-1 text-[15px] font-semibold text-ink" numberOfLines={1}>
                {s.label}
              </Text>
              {s.overLimit && <Text className="text-xs font-semibold text-danger">Over limit</Text>}
              <Text className="text-[15px] font-bold text-ink">{formatINR(s.spentPaise, { decimals: 0 })}</Text>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}
