import { View } from 'react-native';
import { CartesianChart, Line } from 'victory-native';

import type { Compare } from '@/api/types';
import { formatCompactINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

type Row = { day: number; current: number; previous: number };

/**
 * Cumulative spend by day-of-cycle: this cycle (solid, up to today) vs the previous one (faint).
 * No Skia font needed: axis text is plain RN text around the canvas.
 */
export function CompareChart({ data }: { data: Compare }) {
  const { colors, alpha } = useTheme();
  const rows: Row[] = data.cumulative.map((p) => ({
    day: p.day,
    current: p.current_paise ?? Number.NaN,
    previous: p.previous_paise ?? Number.NaN,
  }));
  const maxY = Math.max(
    1,
    ...data.cumulative.map((p) => Math.max(p.current_paise ?? 0, p.previous_paise ?? 0)),
  );
  // Days without a value (future days / past the previous cycle's end) are left out of each line.
  const finite = <P extends { y: number | null | undefined }>(pts: P[]) =>
    pts.filter((p) => typeof p.y === 'number' && Number.isFinite(p.y));

  return (
    <View accessible accessibilityLabel={`Spending so far ${formatCompactINR(data.current_paise)}, versus ${formatCompactINR(data.previous_paise)} by the same day last cycle`}>
      <View className="flex-row justify-between">
        <Text className="text-xs text-faint">{formatCompactINR(maxY)}</Text>
        <View className="flex-row gap-4">
          <Legend color={colors.accent} label="This cycle" />
          <Legend color={alpha('muted', 0.7)} label="Last cycle" />
        </View>
      </View>
      <View style={{ height: 180 }}>
        <CartesianChart data={rows} xKey="day" yKeys={['current', 'previous']} domain={{ y: [0, maxY] }} domainPadding={{ top: 8 }}>
          {({ points }) => (
            <>
              <Line points={finite(points.previous)} color={alpha('muted', 0.6)} strokeWidth={2} />
              <Line points={finite(points.current)} color={colors.accent} strokeWidth={3} />
            </>
          )}
        </CartesianChart>
      </View>
      <View className="flex-row justify-between">
        <Text className="text-xs text-faint">Day 1</Text>
        <Text className="text-xs text-faint">Day {rows.length}</Text>
      </View>
    </View>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <View className="flex-row items-center gap-1.5">
      <View style={{ width: 12, height: 3, borderRadius: 2, backgroundColor: color }} />
      <Text className="text-xs text-muted">{label}</Text>
    </View>
  );
}
