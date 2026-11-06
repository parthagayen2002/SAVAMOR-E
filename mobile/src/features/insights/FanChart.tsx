import { Path, Skia } from '@shopify/react-native-skia';
import { View } from 'react-native';
import { CartesianChart, Line } from 'victory-native';

import type { Forecast } from '@/api/types';
import { Text } from '@/components/Text';
import { formatShortDate } from '@/lib/dates';
import { formatCompactINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { fanRows } from './present';

// Days without a value (e.g. no budget) are left out of a line.
const finite = <P extends { y: number | null | undefined }>(pts: P[]) =>
  pts.filter((p) => typeof p.y === 'number' && Number.isFinite(p.y));

/**
 * The rest of the cycle, cumulative: a shaded band from the low case (P10) to the high case
 * (P90), the likely path (P50) and the budget as a red line. Starts at what is spent so far.
 */
export function FanChart({ data }: { data: Forecast }) {
  const { colors, alpha } = useTheme();
  const rows = fanRows(data);
  if (rows.length === 0) return null;
  const last = rows[rows.length - 1];
  const maxY = Math.max(1, last.p90, data.budget_paise ?? 0) * 1.05;

  return (
    <View
      accessible
      accessibilityLabel={`Forecast for the rest of the cycle: likely ${formatCompactINR(last.p50)}, between ${formatCompactINR(last.p10)} and ${formatCompactINR(last.p90)}${data.budget_paise ? `, budget ${formatCompactINR(data.budget_paise)}` : ''}.`}>
      <View className="flex-row justify-between">
        <Text className="text-xs text-faint">{formatCompactINR(maxY)}</Text>
        <View className="flex-row gap-3">
          <Legend swatch={<View style={{ width: 12, height: 8, borderRadius: 2, backgroundColor: alpha('accent', 0.3) }} />} label="Likely range" />
          <Legend swatch={<View style={{ width: 12, height: 3, borderRadius: 2, backgroundColor: colors.accent }} />} label="Likely" />
          {data.budget_paise !== null && (
            <Legend swatch={<View style={{ width: 12, height: 3, borderRadius: 2, backgroundColor: colors.danger }} />} label="Budget" />
          )}
        </View>
      </View>
      <View style={{ height: 190 }}>
        <CartesianChart data={rows} xKey="i" yKeys={['p10', 'p50', 'p90', 'budget']} domain={{ y: [0, maxY] }} domainPadding={{ top: 6 }}>
          {({ points }) => {
            const hi = finite(points.p90);
            const lo = finite(points.p10);
            // Band: along the high case, back along the low case (Skia 2: build, then draw).
            const b = Skia.PathBuilder.Make();
            hi.forEach((p, i) => (i === 0 ? b.moveTo(p.x, p.y as number) : b.lineTo(p.x, p.y as number)));
            [...lo].reverse().forEach((p) => b.lineTo(p.x, p.y as number));
            const band = b.close().build();
            return (
              <>
                <Path path={band} color={alpha('accent', 0.25)} />
                <Line points={finite(points.budget)} color={colors.danger} strokeWidth={2} />
                <Line points={finite(points.p50)} color={colors.accent} strokeWidth={3} />
              </>
            );
          }}
        </CartesianChart>
      </View>
      <View className="flex-row justify-between">
        <Text className="text-xs text-faint">Today</Text>
        <Text className="text-xs text-faint">{formatShortDate(last.date)}</Text>
      </View>
    </View>
  );
}

function Legend({ swatch, label }: { swatch: React.ReactNode; label: string }) {
  return (
    <View className="flex-row items-center gap-1.5">
      {swatch}
      <Text className="text-xs text-muted">{label}</Text>
    </View>
  );
}
