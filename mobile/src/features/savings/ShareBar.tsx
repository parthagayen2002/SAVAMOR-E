import { View } from 'react-native';

import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { percentages, type GroupKey, type SavingsGroup } from './present';

/**
 * Where your savings are, by type: one outlined stacked bar (2 px surface gaps between
 * segments) and a legend that doubles as the table (name, amount, %) and as a filter.
 * Colours follow the group, never its rank; "Other" is neutral.
 */
export function ShareBar({
  groups,
  selected,
  onSelect,
}: {
  groups: SavingsGroup[];
  selected: GroupKey | null;
  onSelect: (key: GroupKey | null) => void;
}) {
  const { chart, colors } = useTheme();
  const fill = (g: SavingsGroup) => (g.color === null ? colors.line : chart[g.color]);
  const pct = percentages(groups.map((g) => g.share));
  const withMoney = groups.filter((g) => g.putIn > 0);

  return (
    <View>
      {withMoney.length > 0 && (
        <View
          className="h-6 flex-row overflow-hidden rounded-full border-3 border-outline bg-surface"
          accessible
          accessibilityLabel={`Share by type: ${groups.map((g, i) => `${g.label} ${pct[i]}%`).join(', ')}`}>
          {withMoney.map((g, i) => (
            <View
              key={g.key}
              style={{
                flex: g.share,
                backgroundColor: fill(g),
                marginLeft: i === 0 ? 0 : 2,
                opacity: selected === null || selected === g.key ? 1 : 0.35,
              }}
            />
          ))}
        </View>
      )}
      <View className="mt-3">
        {groups.map((g, i) => {
          const active = selected === g.key;
          return (
            <PressableScale
              key={g.key}
              scaleTo={0.97}
              onPress={() => onSelect(active ? null : g.key)}
              accessibilityRole="button"
              accessibilityState={{ selected: active }}
              accessibilityLabel={`${g.label}: ${formatINR(g.putIn, { decimals: 0 })}, ${pct[i]}%. ${active ? 'Showing only these' : 'Show only these'}`}
              className={`min-h-[44px] flex-row items-center gap-3 rounded-xl px-2 py-1 ${active ? 'bg-accent-soft' : ''}`}>
              <View className="h-4 w-4 rounded border-2 border-outline" style={{ backgroundColor: fill(g) }} />
              <Text className="flex-1 text-[15px] text-ink">
                {g.emoji} {g.label}
                <Text className="text-sm text-muted"> · {g.plans.length}</Text>
              </Text>
              <Text className="text-[15px] font-semibold text-ink">{formatINR(g.putIn, { decimals: 0 })}</Text>
              <Text className="w-10 text-right text-sm text-muted">{pct[i]}%</Text>
            </PressableScale>
          );
        })}
      </View>
    </View>
  );
}
