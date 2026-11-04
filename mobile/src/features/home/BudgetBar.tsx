import { Text, View } from 'react-native';

import type { CategorySpend } from '@/api/types';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { budgetSegments } from './budgetSegments';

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

  return (
    <View>
      <View className="flex-row items-end justify-between">
        <View>
          <Text className="text-sm text-muted">Spent this cycle</Text>
          <Text className="mt-0.5 text-xl font-semibold text-ink">
            {formatINR(bar.totalSpentPaise, { decimals: 0 })}
            <Text className="text-base font-normal text-muted"> of {formatINR(budgetPaise, { decimals: 0 })}</Text>
          </Text>
        </View>
        <Text className="text-sm text-muted">
          {daysLeft} {daysLeft === 1 ? 'day' : 'days'} left
        </Text>
      </View>

      <View
        className="mt-3 h-3.5 flex-row overflow-hidden rounded-full bg-raised"
        accessibilityRole="progressbar"
        accessibilityLabel={`Spent ${formatINR(bar.totalSpentPaise, { decimals: 0 })} of ${formatINR(budgetPaise, { decimals: 0 })}`}>
        {bar.segments.map((s, i) => (
          <View
            key={s.key}
            style={{
              width: `${s.width * 100}%`,
              backgroundColor: color(i),
              // A hairline gap keeps adjacent segments distinguishable.
              borderRightWidth: i < bar.segments.length - 1 || bar.remainingWidth > 0 ? 2 : 0,
              borderRightColor: colors.surface,
            }}
          />
        ))}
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
              <View className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color(i) }} />
              <Text className="flex-1 text-[15px] text-ink" numberOfLines={1}>
                {s.label}
              </Text>
              {s.overLimit && <Text className="text-xs font-semibold text-danger">Over limit</Text>}
              <Text className="text-[15px] font-medium text-ink">{formatINR(s.spentPaise, { decimals: 0 })}</Text>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}
